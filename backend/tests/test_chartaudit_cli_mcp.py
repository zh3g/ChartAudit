"""Tests for the MCP (stdio JSON-RPC) server, all offline."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

from openpyxl import Workbook

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE))

from chartaudit_cli import mcp_server  # noqa: E402


def _make_xlsx(path):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "S1"
    for row in [["Category", "Value"], ["A", 10], ["B", 20]]:
        sheet.append(row)
    workbook.save(path)


def _chart():
    return {
        "chart_id": "t", "chart_type": "bar",
        "points": [
            {"category": "A", "series": "", "value": 10, "value_source": "printed", "status": "recognized"},
            {"category": "B", "series": "", "value": 20, "value_source": "printed", "status": "recognized"},
        ],
    }


def test_initialize():
    resp = mcp_server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert resp["result"]["protocolVersion"] == mcp_server.PROTOCOL_VERSION
    assert resp["result"]["serverInfo"]["name"] == "chartaudit-cli"


def test_tools_list_contains_three_tools():
    resp = mcp_server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = {tool["name"] for tool in resp["result"]["tools"]}
    assert names == {"chartaudit_read", "chartaudit_compare", "chartaudit_audit"}


def test_ping_and_unknown_method():
    assert mcp_server.handle({"jsonrpc": "2.0", "id": 1, "method": "ping"})["result"] == {}
    err = mcp_server.handle({"jsonrpc": "2.0", "id": 1, "method": "does_not_exist"})
    assert err["error"]["code"] == -32601


def test_notification_returns_none():
    assert mcp_server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_tools_call_compare_offline(tmp_path):
    xlsx = tmp_path / "s.xlsx"
    _make_xlsx(xlsx)
    resp = mcp_server.handle({
        "jsonrpc": "2.0", "id": 5, "method": "tools/call",
        "params": {"name": "chartaudit_compare",
                   "arguments": {"source": str(xlsx), "chart_json": json.dumps(_chart())}},
    })
    assert resp["result"]["isError"] is False
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert payload["accuracy"] == 1.0


def test_tools_call_unknown_tool_is_error(tmp_path):
    resp = mcp_server.handle({
        "jsonrpc": "2.0", "id": 6, "method": "tools/call",
        "params": {"name": "nope", "arguments": {}},
    })
    assert resp["result"]["isError"] is True


def test_serve_roundtrip():
    requests = "\n".join([
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
        json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
    ]) + "\n"
    out = io.StringIO()
    mcp_server.serve(stdin=io.StringIO(requests), stdout=out)
    lines = [line for line in out.getvalue().splitlines() if line.strip()]
    assert len(lines) == 2
    assert json.loads(lines[0])["result"]["serverInfo"]["name"] == "chartaudit-cli"
    assert len(json.loads(lines[1])["result"]["tools"]) == 3