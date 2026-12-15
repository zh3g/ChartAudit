"""Offline tests for chartaudit_cli.service (no VLM required)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from openpyxl import Workbook

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE))

from chartaudit_cli import service  # noqa: E402


def _make_xlsx(path, rows):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "S1"
    for row in rows:
        sheet.append(row)
    workbook.save(path)


def _chart():
    return {
        "chart_id": "t", "chart_type": "bar",
        "points": [
            {"category": "A", "series": "", "value": 10.0, "value_source": "printed", "status": "recognized"},
            {"category": "B", "series": "", "value": 20.0, "value_source": "printed", "status": "recognized"},
            {"category": "C", "series": "", "value": 30.0, "value_source": "printed", "status": "recognized"},
        ],
    }


def test_compare_offline_perfect(tmp_path):
    xlsx = tmp_path / "src.xlsx"
    _make_xlsx(xlsx, [["Category", "Value"], ["A", 10], ["B", 20], ["C", 30]])
    result = service.compare(None, str(xlsx), chart_json=json.dumps(_chart()), tolerance=0.05)
    assert result["matched"] == 3
    assert result["within"] == 3
    assert result["accuracy"] == 1.0
    assert result["engine"] == "auto_align.auto_compare"


def test_compare_detects_difference(tmp_path):
    xlsx = tmp_path / "src.xlsx"
    _make_xlsx(xlsx, [["Category", "Value"], ["A", 10], ["B", 25], ["C", 30]])
    result = service.compare(None, str(xlsx), chart_json=_chart(), tolerance=0.05)
    assert result["matched"] == 3
    assert result["within"] == 2
    row_b = [r for r in result["rows"] if r["category"] == "B"][0]
    assert row_b["status"] == "差异"


def test_audit_writes_reports(tmp_path):
    xlsx = tmp_path / "src.xlsx"
    _make_xlsx(xlsx, [["Category", "Value"], ["A", 10], ["B", 20], ["C", 30]])
    out = tmp_path / "out"
    service.audit(None, str(xlsx), str(out), chart_json=_chart())
    for name in ("report.json", "report.csv", "summary.json", "chart_read.json", "chart_read.csv"):
        assert (out / name).exists(), name
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["accuracy"] == 1.0


def test_compare_missing_source_raises(tmp_path):
    with pytest.raises(service.ChartAuditError):
        service.compare(None, None, chart_json=_chart())


def test_chart_json_from_file(tmp_path):
    cj = tmp_path / "chart.json"
    cj.write_text(json.dumps(_chart()), encoding="utf-8")
    xlsx = tmp_path / "src.xlsx"
    _make_xlsx(xlsx, [["Category", "Value"], ["A", 10], ["B", 20], ["C", 30]])
    result = service.compare(None, str(xlsx), chart_json=str(cj))
    assert result["accuracy"] == 1.0


def test_summarize_pie_branch():
    res = {"engine": "pie_aggregation.compare_pie", "correct": 3, "total": 4,
           "accuracy": 0.75, "missing": 1, "extra": 0, "tolerance": 0.05}
    summary = service.summarize(res)
    assert summary["correct"] == 3
    assert summary["accuracy"] == 0.75
    assert "matched" not in summary