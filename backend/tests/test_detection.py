from fastapi import HTTPException
import pytest
from backend.app.detection import mask, rules, span, combine, decode, automatic
from ml.metrics import measure


def test_mask():
    assert (
        mask("aab", [span(0, 1, "PERSON"), span(1, 2, "PERSON")])
        == "[PERSON_01][PERSON_01]b"
    )
    assert mask("okay", []) == "okay"
    for invalid in [
        [span(-1, 1, "PERSON")],
        [span(0, 4, "PERSON")],
        [span(0, 2, "PERSON"), span(1, 3, "EMAIL")],
    ]:
        with pytest.raises(HTTPException):
            mask("abc", invalid)
    assert all(
        s["score"] is None for s in rules("info@example.org +1 202 555 0142 ID-000000")
    )


def test_overlap():
    p = combine(
        [
            span(0, 5, "PERSON", 0.7),
            span(2, 7, "PERSON", 0.9),
            span(0, 5, "PERSON", 0.7),
            span(3, 10, "EMAIL"),
        ]
    )
    assert len(p) == 2 and p[0]["end"] == 7 and automatic(p)[0]["end"] == 10
    assert decode({(0, 3): (1, 0.6), (4, 6): (2, 0.8)}) == [span(0, 6, "PERSON", 0.7)]


def test_metrics():
    m = measure(
        [
            dict(
                id="toy",
                lang="fr",
                text="xx y z",
                gold=[[0, 2, "PERSON"], [3, 4, "EMAIL"]],
            )
        ],
        [[span(0, 2, "PERSON"), span(5, 6, "PHONE")]],
        True,
    )
    assert m["micro"]["f1"] == 0.5 and m["leakage"]["missed"] == 1
    assert m["matrix"]["EMAIL"]["NONE"] == m["matrix"]["NONE"]["PHONE"] == 1
