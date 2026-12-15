"""Compare a frozen encoder with top-block or full fine-tuning."""

import json
import random
import time
import platform
import hashlib
import numpy as np
import torch
import transformers
from transformers import AutoTokenizer, AutoModelForTokenClassification
from backend.app.detection import BIO, predict
from .metrics import sweep
from .prepare_dataset import DIR, OUT, ROOT
from .download import MODEL, BASE

MODELS = ROOT / "models"
CONFIG = dict(seed=42, batch=24, epochs=3, max_length=256, head_lr=0.003, layer_lr=4e-5)
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
torch.set_num_threads(min(8, torch.get_num_threads()))


def load(split):
    path = DIR / (split + ".json")
    manifest = json.loads((OUT / "manifest.json").read_text())
    assert (
        hashlib.sha256(path.read_bytes()).hexdigest()
        == manifest["splits"][split]["sha256"]
    )
    return json.loads(path.read_text(encoding="utf8"))


def labels(offsets, gold):
    result = []
    for a, b in offsets:
        v = -100 if a == b else 0
        for i, j, k in gold:
            if a < j and i < b:
                v = BIO.index(("B-" if a <= i else "I-") + k)
                break
        result.append(v)
    return result


def batches(rows, tok):
    features = tok([r["text"] for r in rows], return_offsets_mapping=True)
    order = sorted(range(len(rows)), key=lambda i: len(features["input_ids"][i]))
    for n in range(0, len(order), CONFIG["batch"]):
        ids = order[n : n + CONFIG["batch"]]
        x = tok.pad(
            {"input_ids": [features["input_ids"][i] for i in ids]}, return_tensors="pt"
        )
        length = x.input_ids.shape[1]
        assert length <= CONFIG["max_length"]
        y = [labels(features["offset_mapping"][i], rows[i]["gold"]) for i in ids]
        yield (
            x.to(DEVICE),
            torch.tensor([a + [-100] * (length - len(a)) for a in y], device=DEVICE),
        )


def train(*, full=False, models=MODELS, out=OUT):
    if full and DEVICE != "cuda":
        raise RuntimeError("Full GPU run requires CUDA-enabled PyTorch.")
    config = CONFIG.copy()
    if full:
        config.update(
            layer_lr=2e-5, full_head_lr=3e-4, encoder="full", precision="float32"
        )
    train, valid = load("train"), load("validation")
    tok = AutoTokenizer.from_pretrained("artifacts/base", local_files_only=True)
    assert tok.is_fast
    batches_list = list(batches(train, tok))
    records = {}
    cache = []
    for name in ["A", "B"]:
        start = time.perf_counter()
        random.seed(42)
        np.random.seed(42)
        torch.manual_seed(42)
        model = AutoModelForTokenClassification.from_pretrained(
            "artifacts/base",
            id2label=dict(enumerate(BIO)),
            label2id={v: i for i, v in enumerate(BIO)},
            use_safetensors=True,
            local_files_only=True,
            attn_implementation="eager",
        ).to(DEVICE)
        tune_all = full and name == "B"
        model.distilbert.requires_grad_(tune_all)
        top = model.distilbert.transformer.layer[-1]
        head_lr = config["full_head_lr"] if tune_all else config["head_lr"]
        groups = [dict(params=model.classifier.parameters(), lr=head_lr)]
        if name == "B":
            encoder = model.distilbert if tune_all else top
            encoder.requires_grad_(True)
            groups.append(dict(params=encoder.parameters(), lr=config["layer_lr"]))
        optim = torch.optim.AdamW(groups)
        model.eval()
        if full:
            torch.cuda.reset_peak_memory_stats()
        if not full and not cache:
            with torch.no_grad():
                for i, (x, y) in enumerate(batches_list):
                    hidden = model.distilbert(
                        **x, output_hidden_states=True
                    ).hidden_states
                    cache.append(
                        (hidden[-2].cpu(), hidden[-1].cpu(), x.attention_mask, y)
                    )
                    if i % 20 == 0:
                        print("encoding", i, len(batches_list), flush=True)
        best = -1
        history = []
        for epoch in range(CONFIG["epochs"]):
            model.train(tune_all)
            model.dropout.train()
            if name == "B" and not full:
                top.train()
            order = list(range(len(batches_list)))
            random.shuffle(order)
            for i in order:
                optim.zero_grad()
                if full:
                    x, y = batches_list[i]
                    logits = model(**x).logits
                else:
                    prev, h, attn, y = cache[i]
                    if name == "B":
                        h = top(prev.to(DEVICE), attn_mask=attn)[0]
                    logits = model.classifier(model.dropout(h.to(DEVICE)))
                loss = torch.nn.functional.cross_entropy(
                    logits.flatten(0, 1), y.flatten()
                )
                loss.backward()
                torch.nn.utils.clip_grad_norm_(
                    model.parameters(), 1.0, error_if_nonfinite=True
                )
                optim.step()
            model.eval()
            pred = predict(model, tok, [r["text"] for r in valid], CONFIG["batch"])
            curve = sweep(valid, pred)
            choice = max(curve, key=lambda x: x["f2"])
            history.append(choice)
            print(name, epoch + 1, choice, flush=True)
            if choice["f2"] > best:
                best = choice["f2"]
                folder = models / name
                model.save_pretrained(folder, safe_serialization=True)
                tok.save_pretrained(folder)
                records[name] = dict(epoch=epoch + 1, curve=curve, choice=choice)
        records[name].update(
            seconds=time.perf_counter() - start,
            history=history,
            sha256=hashlib.sha256(
                (models / name / "model.safetensors").read_bytes()
            ).hexdigest(),
        )
        if full:
            records[name].update(
                trainable_parameters=sum(
                    p.numel() for p in model.parameters() if p.requires_grad
                ),
                peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                cuda=torch.version.cuda,
            )
        del model, optim
    winner = max(records, key=lambda k: records[k]["choice"]["f2"])
    chosen = records[winner]
    meta = dict(
        base=MODEL,
        revision=BASE,
        winner=winner,
        threshold=chosen["choice"]["threshold"],
        review=max(chosen["curve"], key=lambda x: (x["recall"], x["precision"]))[
            "threshold"
        ],
        runs=records,
        config=config,
        torch=torch.__version__,
        transformers=transformers.__version__,
        device=torch.cuda.get_device_name()
        if DEVICE == "cuda"
        else platform.processor(),
        python=platform.python_version(),
    )
    (out / "selection.json").write_text(json.dumps(meta, indent=2))


if __name__ == "__main__":
    train()
