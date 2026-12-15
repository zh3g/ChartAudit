"""ChartAudit CLI entry point (argparse).

    python -m chartaudit_cli read figure.png --type auto --out out/read1
    python -m chartaudit_cli compare figure.png data.xlsx --tolerance 0.05 --out out/cmp1
    python -m chartaudit_cli compare --chart-json chart_read.json data.xlsx
    python -m chartaudit_cli audit figure.png data.xlsx --out out/audit1
    python -m chartaudit_cli serve-mcp
    python -m chartaudit_cli skill --install .claude/skills
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import service

PROG = "chartaudit-cli"


def _chart_type(value):
    if value not in service.CHART_TYPES:
        raise argparse.ArgumentTypeError(
            f"未知图表类型: {value}（可选: {', '.join(service.CHART_TYPES)}）")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="ChartAudit CLI：科研论文图表与源数据核验（复用当前 backend，非旧版 engine）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    sub = parser.add_subparsers(dest="command")

    r = sub.add_parser("read", help="读取单张图表图片，导出结构化读数")
    r.add_argument("image", help="图片路径（PNG/JPEG）")
    r.add_argument("--type", type=_chart_type, default="auto", help="图表类型")
    r.add_argument("--provider-id", default=None, help="模型供应商 ID")
    r.add_argument("--out", "-o", default=None, help="输出目录（写出 chart_read.json/csv）")
    r.add_argument("--json", action="store_true", help="在控制台打印完整 JSON")

    c = sub.add_parser("compare", help="图表读数与源表逐点核对")
    c.add_argument("image", nargs="?", default=None, help="图片路径（与 --chart-json 二选一）")
    c.add_argument("source", help="源表路径（XLSX/CSV）")
    c.add_argument("--chart-json", default=None, help="已读好的图表 JSON（文件或内联），跳过读图")
    c.add_argument("--type", type=_chart_type, default="auto", help="图表类型")
    c.add_argument("--tolerance", type=float, default=0.05, help="相对误差容差（默认 0.05）")
    c.add_argument("--sheet", default="", help="指定工作表名")
    c.add_argument("--provider-id", default=None, help="模型供应商 ID")
    c.add_argument("--out", "-o", default=None, help="输出目录（写出 report.json/csv、summary.json）")
    c.add_argument("--json", action="store_true", help="在控制台打印完整 JSON")

    a = sub.add_parser("audit", help="核验并写完整报告目录")
    a.add_argument("image", nargs="?", default=None, help="图片路径（与 --chart-json 二选一）")
    a.add_argument("source", help="源表路径（XLSX/CSV）")
    a.add_argument("--chart-json", default=None, help="已读好的图表 JSON，跳过读图")
    a.add_argument("--out", "-o", required=True, help="输出目录")
    a.add_argument("--type", type=_chart_type, default="auto", help="图表类型")
    a.add_argument("--tolerance", type=float, default=0.05, help="相对误差容差")
    a.add_argument("--sheet", default="", help="指定工作表名")
    a.add_argument("--provider-id", default=None, help="模型供应商 ID")
    a.add_argument("--json", action="store_true", help="打印摘要 JSON")

    sub.add_parser("serve-mcp", help="启动 MCP 服务器（stdio JSON-RPC），供程序/Agent 调用")

    sk = sub.add_parser("skill", help="打印或安装 Agent Skill（SKILL.md）")
    sk.add_argument("--install", default=None, help="安装到指定目录（写入 SKILL.md）")

    return parser


def _fmt_summary(summary: dict) -> str:
    if "matched" in summary:
        return (f"engine={summary.get('engine')} total={summary.get('total')} "
                f"matched={summary.get('matched')} within={summary.get('within')} "
                f"unread={summary.get('unread')} unpaired={summary.get('unpaired')} "
                f"accuracy={summary.get('accuracy')} mape={summary.get('mape')}")
    return (f"engine={summary.get('engine')} total={summary.get('total')} "
            f"correct={summary.get('correct')} missing={summary.get('missing')} "
            f"extra={summary.get('extra')} accuracy={summary.get('accuracy')}")


def _cmd_read(args) -> int:
    chart = service.read_chart(args.image, chart_type=args.type, provider_id=args.provider_id)
    if args.out:
        service.write_chart_outputs(chart, args.out)
    points = chart.get("points") or []
    recognized = sum(1 for p in points if isinstance(p, dict) and p.get("status") == "recognized")
    print(f"ChartAudit read <- {args.image}")
    print(f"  chart_type={chart.get('chart_type')} points={len(points)} recognized={recognized}")
    if args.out:
        print(f"  out: {args.out}")
    if args.json:
        print(json.dumps(chart, ensure_ascii=False, indent=2))
    return 0


def _cmd_compare(args) -> int:
    result = service.compare(
        args.image, args.source, chart_type=args.type, tolerance=args.tolerance,
        provider_id=args.provider_id, chart_json=args.chart_json, sheet=args.sheet)
    if args.out:
        written = service.write_outputs(result, None, args.out)
        print(f"ChartAudit compare -> {written['out']}")
    else:
        print("ChartAudit compare")
    print("  " + _fmt_summary(service.summarize(result)))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def _cmd_audit(args) -> int:
    written = service.audit(
        args.image, args.source, args.out, chart_type=args.type, tolerance=args.tolerance,
        provider_id=args.provider_id, chart_json=args.chart_json, sheet=args.sheet)
    print(f"ChartAudit audit -> {written['out']}")
    print("  " + _fmt_summary(written["summary"]))
    if args.json:
        print(json.dumps(written["summary"], ensure_ascii=False, indent=2))
    return 0


def _cmd_serve_mcp(_args) -> int:
    from . import mcp_server
    return mcp_server.main()


def _cmd_skill(args) -> int:
    skill_path = Path(__file__).resolve().parent / "skills" / "chartaudit-cli" / "SKILL.md"
    text = skill_path.read_text(encoding="utf-8")
    if args.install:
        dest = Path(args.install)
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "SKILL.md").write_text(text, encoding="utf-8")
        print(f"Skill installed -> {dest / 'SKILL.md'}")
    else:
        print(text)
    return 0


_HANDLERS = {
    "read": _cmd_read,
    "compare": _cmd_compare,
    "audit": _cmd_audit,
    "serve-mcp": _cmd_serve_mcp,
    "skill": _cmd_skill,
}


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 2
    try:
        return _HANDLERS[args.command](args)
    except service.ChartAuditError as exc:
        print(f"chartaudit-cli: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"chartaudit-cli: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())