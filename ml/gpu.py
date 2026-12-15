"""Run a separate CUDA experiment without replacing the application checkpoints."""

import argparse
from pathlib import Path

# Import the evaluation dependencies (Arrow) before Torch on Windows.
from .evaluate import evaluate
from .train import DEVICE, train
from .verify import verify_ner
import torch


def smoke_test():
    if DEVICE != "cuda":
        raise RuntimeError(
            f"CUDA unavailable in torch {torch.__version__}. Use the GPU environment."
        )
    print(
        torch.__version__, torch.version.cuda, torch.cuda.get_device_name(0), flush=True
    )
    x = torch.randn(64, 128, device="cuda")
    layer = torch.nn.Linear(128, 16, device="cuda")
    before = layer.weight.detach().clone()
    optimizer = torch.optim.AdamW(layer.parameters())
    loss = layer(x).square().mean()
    loss.backward()
    optimizer.step()
    torch.cuda.synchronize()
    if not loss.isfinite() or torch.equal(before, layer.weight):
        raise RuntimeError("GPU optimizer step failed")
    print("CUDA forward, backward and optimizer step passed.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("artifacts/gpu"))
    parser.add_argument(
        "--stage",
        choices=["check", "train", "evaluate", "verify", "all"],
        default="all",
    )
    args = parser.parse_args()
    models = args.out / "models"
    metrics = args.out / "metrics"
    predictions = args.out / "predictions.json"
    if args.stage != "verify":
        smoke_test()
    if args.stage in ("train", "all"):
        # Require an unused run directory even if a previous run was interrupted.
        args.out.mkdir(parents=True, exist_ok=False)
        metrics.mkdir()
        train(full=True, models=models, out=metrics)
    if args.stage in ("evaluate", "all"):
        evaluate(models=models, out=metrics, predictions_file=predictions)
    if args.stage in ("evaluate", "verify", "all"):
        verify_ner(models=models, out=metrics, predictions_file=predictions)
        print(
            "Verified both checkpoints, split integrity and all four span evaluations."
        )


if __name__ == "__main__":
    main()
