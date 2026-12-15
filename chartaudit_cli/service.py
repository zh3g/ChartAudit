"""ChartAudit CLI service layer — a thin adapter over the current ``backend/``.

All figure reading and source-table verification delegates to the existing
``backend/`` implementation (``general_chart_reader``, ``auto_align``,
``pie_aggregation`` …). The legacy ``chartaudit/`` engine is intentionally not
used here.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

CHART_TYPES = ("auto", "bar", "line", "general", "pie", "pie-multi", "scatter", "bubble")

_initialized = False


class ChartAuditError(RuntimeError):
    """User-facing CLI failure."""


def init_backend() -> None:
    """Prepare the backend runtime once: dirs, sqlite schema and model key."""
    global _initialized
    if _initialized:
        return
    from backend import config, db
    config.ensure_dirs()
    db.init_db()
    try:
        from run_local import load_model_key
        load_model_key()
    except Exception:  # noqa: BLE001 - offline compare paths do not need a key
        pass
    _initialized = True


def _read_bytes(path) -> bytes:
    p = Path(path)
    if not p.exists():
        raise ChartAuditError(f"文件不存在: {p}")
    return p.read_bytes()


def read_chart(image_path, *, chart_type="auto", provider_id=None) -> dict:
    """Read one chart image with the current backend readers (needs a VLM)."""
    init_backend()
    blob = _read_bytes(image_path)
    if chart_type == "pie":
        from backend.general_chart_reader import read_pie_chart
        return read_pie_chart(blob, provider_id=provider_id)
    if chart_type == "pie-multi":
        from backend.pie_multi import read_multi_pie
        return read_multi_pie(blob, provider_id=provider_id)
    if chart_type == "scatter":
        from backend.general_chart_reader import read_numeric_scatter
        return read_numeric_scatter(blob, provider_id=provider_id)
    if chart_type == "bubble":
        from backend.general_chart_reader import read_categorical_bubble
        return read_categorical_bubble(blob, provider_id=provider_id)
    from backend.general_chart_reader import read_chart_direct
    return read_chart_direct(blob, provider_id=provider_id)


def _load_chart(chart_json) -> dict:
    if isinstance(chart_json, dict):
        return chart_json
    text_path = Path(str(chart_json))
    text = text_path.read_text(encoding="utf-8") if text_path.exists() else str(chart_json)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ChartAuditError(f"--chart-json 不是有效 JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ChartAuditError("--chart-json 必须是 JSON 对象")
    return data


def _is_pie(chart_type, chart) -> bool:
    if chart_type in ("pie", "pie-multi"):
        return True
    return isinstance(chart, dict) and chart.get("chart_type") == "pie"


def compare(image_path=None, source_path=None, *, chart_type="auto", tolerance=0.05,
            provider_id=None, chart_json=None, sheet="") -> dict:
    """Compare image readings against a source table using the current backend."""
    init_backend()
    if chart_json is not None:
        chart = _load_chart(chart_json)
    else:
        if not image_path:
            raise ChartAuditError("compare 需要图片 <image> 或 --chart-json")
        chart = read_chart(image_path, chart_type=chart_type, provider_id=provider_id)

    source_blob = _read_bytes(source_path) if source_path else None
    source_name = Path(source_path).name if source_path else "source.xlsx"

    if _is_pie(chart_type, chart):
        return _compare_pie(chart, source_blob, source_name, tolerance, sheet)

    from backend.auto_align import auto_compare
    try:
        result = auto_compare(source_blob, source_name, chart, tolerance=tolerance, sheet=sheet)
    except ValueError as exc:
        raise ChartAuditError(str(exc)) from exc
    result["engine"] = "auto_align.auto_compare"
    return result


def _compare_pie(chart, source_blob, source_name, tolerance, sheet):
    from backend.source_adapter import normalize_source
    from backend.pie_aggregation import (
        propose_aggregation_rule,
        aggregate_pie_source,
        compare_pie,
        source_rows_csv,
        comparison_csv,
    )
    xlsx, _ = normalize_source(source_blob, source_name)
    if not xlsx:
        raise ChartAuditError("饼图比对需要源表")
    try:
        rule = propose_aggregation_rule(xlsx, chart, selected_sheet=sheet or None)
        rows = aggregate_pie_source(xlsx, rule)
        result = compare_pie(chart, rows, tolerance)
    except ValueError as exc:
        raise ChartAuditError(str(exc)) from exc
    result["rule"] = rule
    result["source_csv"] = source_rows_csv(rows)
    result["comparison_csv"] = comparison_csv(result)
    result["engine"] = "pie_aggregation.compare_pie"
    return result


def summarize(result) -> dict:
    """Condense a comparison result into a summary dict."""
    if "matched" in result:
        keys = ("engine", "total", "matched", "within", "unread", "unpaired", "accuracy", "mape", "tolerance")
    else:
        keys = ("engine", "correct", "total", "accuracy", "missing", "extra", "tolerance")
    return {key: result.get(key) for key in keys}


def write_outputs(result, chart, out_dir) -> dict:
    """Write report.json / report.csv / source.csv / summary.json (+ chart files)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if result.get("comparison_csv"):
        (out / "report.csv").write_text(result["comparison_csv"], encoding="utf-8-sig")
    if result.get("source_csv"):
        (out / "source.csv").write_text(result["source_csv"], encoding="utf-8-sig")
    summary = summarize(result)
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    if chart is not None:
        write_chart_outputs(chart, out)
    return {"out": str(out), "summary": summary}


def write_chart_outputs(chart, out_dir) -> None:
    """Persist a chart reading as chart_read.json and chart_read.csv."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "chart_read.json").write_text(
        json.dumps(chart, ensure_ascii=False, indent=2), encoding="utf-8")
    from backend.general_chart_reader import chart_points_csv
    try:
        csv_text = chart_points_csv(chart)
    except Exception:  # noqa: BLE001 - CSV export is best-effort
        csv_text = ""
    if csv_text:
        (out / "chart_read.csv").write_text(csv_text, encoding="utf-8-sig")


def audit(image_path=None, source_path=None, out_dir=None, *, chart_type="auto", tolerance=0.05,
          provider_id=None, chart_json=None, sheet="") -> dict:
    """Read + compare + write a full report directory."""
    init_backend()
    if not out_dir:
        raise ChartAuditError("audit 需要 --out 输出目录")
    if chart_json is not None:
        chart = _load_chart(chart_json)
    elif image_path:
        chart = read_chart(image_path, chart_type=chart_type, provider_id=provider_id)
    else:
        raise ChartAuditError("audit 需要图片 <image> 或 --chart-json")
    result = compare(
        image_path=image_path,
        source_path=source_path,
        chart_type=chart_type,
        tolerance=tolerance,
        provider_id=provider_id,
        chart_json=chart,
        sheet=sheet,
    )
    written = write_outputs(result, chart, out_dir)
    written["result"] = result
    return written