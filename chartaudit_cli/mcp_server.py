"""Minimal MCP (Model Context Protocol) server over stdio.

Implements the JSON-RPC 2.0 subset used by MCP clients — ``initialize``,
``tools/list``, ``tools/call`` and ``ping`` — without any third-party
dependency, so other programs and agents can call the ChartAudit CLI
capabilities directly.

The three tools (``chartaudit_read`` / ``chartaudit_compare`` /
``chartaudit_audit``) all delegate to :mod:`chartaudit_cli.service`, which in
turn reuses the current ``backend/`` implementation.
"""
from __future__ import annotations

import json
import sys

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "chartaudit-cli", "version": "1.0.0"}

_CHART_TYPE_ENUM = ["auto", "bar", "line", "general", "pie", "pie-multi", "scatter", "bubble"]

TOOLS = [
    {
        "name": "chartaudit_read",
        "description": "读取单张科研图表图片（柱状/饼图/散点/气泡/折线/通用），返回结构化数值点。需要视觉模型。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image": {"type": "string", "description": "图片路径（PNG/JPEG）"},
                "chart_type": {"type": "string", "enum": _CHART_TYPE_ENUM, "default": "auto"},
                "provider_id": {"type": "string", "description": "可选的模型供应商 ID"},
            },
            "required": ["image"],
        },
    },
    {
        "name": "chartaudit_compare",
        "description": "将图表读数与源表（XLSX/CSV）自动对齐并逐点核对，返回一致率、差异明细与 CSV。可用 chart_json 传入已读好的读数以跳过读图。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image": {"type": "string", "description": "图片路径（与 chart_json 二选一）"},
                "source": {"type": "string", "description": "源表路径（XLSX/CSV）"},
                "chart_json": {
                    "type": "string",
                    "description": "已读好的图表 JSON（文件路径或内联 JSON），提供时跳过读图",
                },
                "chart_type": {"type": "string", "enum": _CHART_TYPE_ENUM, "default": "auto"},
                "tolerance": {"type": "number", "default": 0.05, "description": "相对误差容差"},
                "sheet": {"type": "string", "description": "指定工作表名（可选）"},
                "provider_id": {"type": "string"},
            },
            "required": ["source"],
        },
    },
    {
        "name": "chartaudit_audit",
        "description": "核验并把 report.json / report.csv / summary.json / chart_read.csv 写入输出目录。可用 chart_json 跳过读图。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image": {"type": "string"},
                "source": {"type": "string"},
                "chart_json": {"type": "string"},
                "out": {"type": "string", "description": "输出目录"},
                "chart_type": {"type": "string", "enum": _CHART_TYPE_ENUM, "default": "auto"},
                "tolerance": {"type": "number", "default": 0.05},
                "sheet": {"type": "string"},
                "provider_id": {"type": "string"},
            },
            "required": ["out"],
        },
    },
]


def _text_result(data):
    return {
        "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}],
        "isError": False,
    }


def _error_result(message):
    return {"content": [{"type": "text", "text": str(message)}], "isError": True}


def call_tool(name, arguments):
    """Execute one MCP tool and return an MCP tool result payload."""
    from . import service

    args = arguments or {}
    try:
        if name == "chartaudit_read":
            data = service.read_chart(
                args["image"],
                chart_type=args.get("chart_type", "auto"),
                provider_id=args.get("provider_id"),
            )
            return _text_result(data)
        if name == "chartaudit_compare":
            data = service.compare(
                args.get("image"),
                args.get("source"),
                chart_type=args.get("chart_type", "auto"),
                tolerance=float(args.get("tolerance", 0.05)),
                sheet=args.get("sheet", ""),
                chart_json=args.get("chart_json"),
                provider_id=args.get("provider_id"),
            )
            return _text_result(data)
        if name == "chartaudit_audit":
            data = service.audit(
                args.get("image"),
                args.get("source"),
                args["out"],
                chart_type=args.get("chart_type", "auto"),
                tolerance=float(args.get("tolerance", 0.05)),
                sheet=args.get("sheet", ""),
                chart_json=args.get("chart_json"),
                provider_id=args.get("provider_id"),
            )
            return _text_result(data)
        return _error_result(f"未知工具: {name}")
    except Exception as exc:  # noqa: BLE001 - surfaced to MCP client
        return _error_result(exc)


def handle(request):
    """Handle a single JSON-RPC request object; return a response dict or None."""
    method = request.get("method")
    rid = request.get("id")

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = request.get("params") or {}
        result = call_tool(params.get("name"), params.get("arguments"))
        return {"jsonrpc": "2.0", "id": rid, "result": result}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    if isinstance(method, str) and method.startswith("notifications/"):
        return None
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve(stdin=None, stdout=None):
    """Read line-delimited JSON-RPC requests from ``stdin`` and reply on ``stdout``."""
    stdin = stdin if stdin is not None else sys.stdin
    stdout = stdout if stdout is not None else sys.stdout
    for raw in stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
        else:
            response = handle(request)
        if response is not None:
            stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            stdout.flush()


def main():
    serve()
    return 0