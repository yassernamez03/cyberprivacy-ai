"""Build the expanded experiment in isolation. See README for stage order."""

import argparse
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "stage",
        choices=["prepare", "train", "evaluate", "acceptance", "prompts", "verify"],
    )
    stage = parser.parse_args().stage
    root = Path("artifacts/release")
    os.environ["ML_ROOT"] = str(root)
    os.environ["NER_RUN"] = str(root.resolve())
    if stage == "prepare":
        from .prepare_dataset import prepare

        prepare(7500, exclude_previous=True)
    elif stage == "train":
        from .gpu import smoke_test
        from .train import train

        smoke_test()
        (root / "models").mkdir(exist_ok=False)
        train(full=True)
    elif stage == "evaluate":
        from .evaluate import evaluate
        from .verify import verify_ner

        evaluate()
        verify_ner()
    elif stage == "acceptance":
        from .acceptance import run

        run()
    elif stage == "prompts":
        import asyncio
        from .evaluate_prompts import main as compare

        asyncio.run(compare())
    else:
        from .verify import verify

        verify()


if __name__ == "__main__":
    main()
