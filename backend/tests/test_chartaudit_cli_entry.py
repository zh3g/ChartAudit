"""End-to-end CLI entry tests (subprocess), offline via --chart-json."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from openpyxl import Workbook

BASE = Path(__file__).resolve().parents[2]


def _run(*args):
    return subprocess.run(
        [sys.executable, "-m", "chartaudit_cli", *map(str, args)],
        cwd=str(BASE), capture_output=True, text=True, encoding="utf-8", errors="replace")


def _chart():
    return {
        "chart_id": "t", "chart_type": "bar",
        "points": [
            {"category": "A", "series": "", "value": 10, "value_source": "printed", "status": "recognized"},
            {"category": "B", "series": "", "value": 20, "value_source": "printed", "status": "recognized"},
        ],
    }


def test_help_lists_commands():
    result = _run("--help")
    assert result.returncode == 0
    for command in ("read", "compare", "audit", "serve-mcp", "skill"):
        assert command in result.stdout


def test_skill_command_prints_markdown():
    result = _run("skill")
    assert result.returncode == 0
    assert "ChartAudit CLI Skill" in result.stdout


def test_compare_cli_offline(tmp_path):
    xlsx = tmp_path / "s.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "S1"
    for row in [["Category", "Value"], ["A", 10], ["B", 20]]:
        sheet.append(row)
    workbook.save(xlsx)
    chart_json = tmp_path / "chart.json"
    chart_json.write_text(json.dumps(_chart()), encoding="utf-8")
    out = tmp_path / "out"
    result = _run("compare", "--chart-json", str(chart_json), str(xlsx), "--out", str(out))
    assert result.returncode == 0, result.stderr
    assert (out / "report.json").exists()
    assert (out / "summary.json").exists()
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["accuracy"] == 1.0


def test_audit_cli_offline(tmp_path):
    xlsx = tmp_path / "s.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "S1"
    for row in [["Category", "Value"], ["A", 10], ["B", 20]]:
        sheet.append(row)
    workbook.save(xlsx)
    chart_json = tmp_path / "chart.json"
    chart_json.write_text(json.dumps(_chart()), encoding="utf-8")
    out = tmp_path / "audit"
    result = _run("audit", "--chart-json", str(chart_json), str(xlsx), "--out", str(out))
    assert result.returncode == 0, result.stderr
    for name in ("report.json", "report.csv", "summary.json", "chart_read.json"):
        assert (out / name).exists(), name


def test_compare_missing_source_exit_code(tmp_path):
    chart_json = tmp_path / "chart.json"
    chart_json.write_text(json.dumps(_chart()), encoding="utf-8")
    result = _run("compare", "--chart-json", str(chart_json), str(tmp_path / "nope.xlsx"))
    assert result.returncode == 2