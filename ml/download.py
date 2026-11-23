"""Explicit setup only. Verify large objects against pinned Hub LFS metadata."""

import concurrent.futures as cf
import hashlib
import json
from pathlib import Path
import subprocess

BASE = "45c032ab32cc946ad88a166f7cb282f58c753c2e"
DATA = "7c22e6816b8fc24b7781e9f4e22016c698842dd0"
MODEL = "distilbert/distilbert-base-multilingual-cased"
CORPUS = "ai4privacy/pii-masking-200k"
HOST = "https://huggingface.co/"
CHUNK = 4194304


def get(url, *args):
    return subprocess.check_output(
        [
            "curl",
            "-fsSL",
            "--connect-timeout",
            "15",
            "--max-time",
            "120",
            "--retry",
            "3",
            *args,
            url,
        ]
    )


def fetch(path, url, obj):
    def valid():
        return (
            path.exists()
            and path.stat().st_size == obj["size"]
            and hashlib.sha256(path.read_bytes()).hexdigest() == obj["lfs"]["oid"]
        )

    path.parent.mkdir(exist_ok=True, parents=True)
    if "lfs" not in obj:
        data = get(url)
        assert len(data) == obj["size"]
        path.write_bytes(data)
        return
    if valid():
        return

    def part(start):
        dest = path.with_suffix(".part" + str(start))
        size = min(CHUNK, obj["size"] - start)
        if not dest.exists() or dest.stat().st_size != size:
            data = get(url + "?download=true", "-r", f"{start}-{start + size - 1}")
            if len(data) != size:
                raise ValueError("Range length")
            dest.write_bytes(data)
        return dest

    with cf.ThreadPoolExecutor(5) as pool:
        parts = list(pool.map(part, range(0, obj["size"], CHUNK)))
    with path.open("wb") as f:
        for p in parts:
            f.write(p.read_bytes())
    if not valid():
        raise ValueError("Checksum failed")
    for p in parts:
        p.unlink()
    print("Verified", path, flush=True)


def main():
    for kind, repo, rev, folder, files in [
        (
            "datasets",
            CORPUS,
            DATA,
            "data",
            ["english_pii_43k.jsonl", "french_pii_62k.jsonl"],
        ),
        (
            "models",
            MODEL,
            BASE,
            "base",
            [
                "config.json",
                "tokenizer.json",
                "tokenizer_config.json",
                "vocab.txt",
                "model.safetensors",
            ],
        ),
    ]:
        meta = json.loads(get(f"{HOST}api/{kind}/{repo}/tree/{rev}"))
        for name in files:
            obj = next(x for x in meta if x["path"] == name)
            print(name, obj["size"], flush=True)
            fetch(
                Path("artifacts", folder, name),
                HOST
                + ("datasets/" if kind == "datasets" else "")
                + repo
                + "/resolve/"
                + rev
                + "/"
                + name,
                obj,
            )


if __name__ == "__main__":
    main()
