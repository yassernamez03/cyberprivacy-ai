from backend.app.detection import BIO, engine, detect
from pathlib import Path
import pytest


@pytest.mark.skipif(
    not Path("artifacts/release/metrics/selection.json").is_file(),
    reason="Run ml.train first",
)
def test_actual_detector():
    model, tok, meta = engine()
    assert model.config.id2label[1] == BIO[1]
    for sentence in [
        "Nora Bellwood sent email to nora@example.org.",
        "Bonjour Léa Mirabel, contact : lea@example.org.",
    ]:
        text = "😀 " + "test " * 239 + sentence + " test" * 280 + sentence
        spans = detect(text)
        assert sum(x["type"] == "EMAIL" for x in spans) >= 2
        assert all(0 <= x["start"] < x["end"] <= len(text) for x in spans)


def test_alignment():
    from ml.train import labels

    assert labels([(0, 0), (0, 3), (4, 7), (8, 10), (0, 0)], [[0, 7, "PERSON"]]) == [
        -100,
        1,
        2,
        0,
        -100,
    ]
