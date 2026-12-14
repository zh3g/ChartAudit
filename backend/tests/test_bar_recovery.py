from io import BytesIO
from unittest.mock import patch
import pytest
from PIL import Image, ImageDraw
from backend.bar_recovery import recover_missing
from backend.cwh_integration import read_observation


def word(x, y, t):
    return [
        [(x - 4, y - 3), (x + 4, y - 3), (x + 4, y + 3), (x - 4, y + 3)],
        str(t),
        0.99,
    ]


def sample(horizontal=False):
    im = Image.new("RGB", (240, 240), "white")
    ImageDraw.Draw(im).rectangle(
        (48, 100, 175, 120) if horizontal else (100, 48, 120, 175), fill="#2878ad"
    )
    buf = BytesIO()
    im.save(buf, format="PNG")
    ticks = [
        (0, 48 if horizontal else 176),
        (10, 98 if horizontal else 126),
        (20, 148 if horizontal else 76),
    ]
    words = [word(p, 215, v) if horizontal else word(25, p, v) for v, p in ticks]
    axis = dict(
        scale="linear",
        value_axis="x" if horizontal else "y",
        ticks=[dict(value=v, coordinate=p / 240) for v, p in ticks],
    )
    row = dict(
        category="A",
        series="single",
        axis=axis,
        chart_value=None,
        confidence_level="high",
        status="review",
        chart_type="bar",
        position=dict(x=176 / 240, y=110 / 240)
        if horizontal
        else dict(x=110 / 240, y=0.2),
    )
    return buf.getvalue(), words, row


@pytest.mark.parametrize("horizontal", [True, False])
def test_recovers_bounded_extension_only_for_review(horizontal):
    img, words, row = sample(horizontal)
    with patch("backend.ocr_engine.recognize", return_value=(words, None)):
        recover_missing(img, [row])
    assert row["chart_value"] == pytest.approx(25.6)
    assert row["status"] == "review" and row["tick_extrapolated"]
    assert row["recovery"]["original_position"]


@pytest.mark.parametrize(
    "mode",
    [
        "fewer",
        "misread",
        "log",
        "known",
        "unknown",
        "low",
        "blank",
        "duplicate",
        "too_far",
        "inverted",
    ],
)
def test_abstain_when_not_supported(mode):
    img, words, row = sample()
    if mode == "fewer":
        words.pop()
    if mode == "misread":
        words[1] = word(25, 96, 10)
    if mode == "log":
        row["axis"]["scale"] = "log"
    if mode == "known":
        row["chart_value"] = 88
    if mode == "unknown":
        row["category"] = "未知"
    if mode == "low":
        row["confidence_level"] = "low"
    if mode == "blank":
        words = []
    if mode == "too_far":
        words = [word(25, 176 - 30 * i, 10 * i) for i in range(3)]
    if mode == "inverted":
        row["axis"]["ticks"][0]["coordinate"] = 0.15
    with patch("backend.ocr_engine.recognize", return_value=(words, None)):
        recover_missing(
            img, [row, dict(row, category="B")] if mode == "duplicate" else [row]
        )
    assert row["chart_value"] == (88 if mode == "known" else None)


def test_website_integration_preserves_review_flag():
    img, words, row = sample()
    chart = dict(
        chart_type="bar",
        y_axis=dict(
            scale="linear",
            ticks=[
                dict(value=v, y_ratio=y) for v, y in [(0, 0.8), (10, 0.7), (20, 0.32)]
            ],
        ),
        points=[
            dict(
                category="A",
                series="single",
                position_x_ratio=110 / 240,
                position_y_ratio=0.2,
                review_status="ok",
                confidence="high",
                value_source="axis_position",
            )
        ],
    )
    with patch("backend.ocr_engine.recognize", return_value=(words, None)):
        result = read_observation(img, "example", chart)[0][0]
    assert result["status"] == "review"
    assert result["chart_value"] == pytest.approx(25.6)


def test_fully_outside_stacked_segment_requires_review(tmp_path):
    import csv
    from backend.cwh_reader.chart_reader import chart_json_to_csv

    path = tmp_path / "stack.csv"
    for a, b in [(0.93, 0.95), (0.6, 0.995)]:
        chart_json_to_csv(
            dict(
                chart_type="stacked_bar",
                y_axis=dict(
                    scale="linear",
                    ticks=[dict(value=0, y_ratio=0.9), dict(value=1, y_ratio=0.1)],
                ),
                points=[
                    dict(
                        category="A",
                        series="B",
                        confidence="high",
                        review_status="ok",
                        value_source="axis_position",
                        position_y_ratio=b,
                        segment_start_ratio=a,
                    )
                ],
            ),
            path,
        )
        with path.open(encoding="utf-8-sig") as f:
            row = next(csv.DictReader(f))
        assert row["review_status"] == "review" and not row["value"]


def test_ocr_failure_does_not_abort_reading():
    img, _, row = sample()
    before = dict(row)
    with patch("backend.ocr_engine.recognize", side_effect=RuntimeError("offline")):
        recover_missing(img, [row])
    assert row == before
