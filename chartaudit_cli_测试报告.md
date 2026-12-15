# ChartAudit CLI 测试报告

- 测试日期：2026-12-15
- 被测对象：`chartaudit_cli`（基于当前 `backend/` 的 CLI + MCP + Skill）
- 运行环境：Windows 11，Python 3.12.9（项目 `.venv`），Node 无需（CLI 为纯 Python）
- 测试方式：离线自测运行器 `scripts/run_chartaudit_cli_tests.py`（等价 pytest 用例）+ MCP 真实 stdio 冒烟

## 1. 结论

**18 个自动化用例全部通过（18/18）**，MCP 服务器真实进程冒烟正常。
CLI 的读图对齐、逐点核对、报告落盘、参数解析、MCP JSON-RPC 协议、Skill 输出均工作正常，且 **全部复用当前 `backend/` 实现**（`auto_align.auto_compare`、`pie_aggregation`、`general_chart_reader` 等），未使用旧版 `chartaudit/` engine。

## 2. 测试范围

| 模块 | 关注点 | 用例数 |
|---|---|---|
| `chartaudit_cli/service.py` | 适配层：离线比对、差值识别、报告落盘、异常与汇总 | 6 |
| `chartaudit_cli/mcp_server.py` | MCP 协议：initialize / tools.list / tools.call / ping / 通知 / serve 往返 | 7 |
| `chartaudit_cli/cli.py` | 入口：--help、skill、compare/audit 子进程端到端、退出码 | 5 |

## 3. 用例明细

### service（6/6 通过）
- `test_compare_offline_perfect`：构造图读+源表完全一致，`accuracy=1.0`、`matched=3`。
- `test_compare_detects_difference`：源表 B 值改为 25，正确判为「差异」，`within=2`。
- `test_audit_writes_reports`：`audit` 生成 `report.json/report.csv/summary.json/chart_read.json/chart_read.csv`。
- `test_compare_missing_source_raises`：无源表抛出 `ChartAuditError`。
- `test_chart_json_from_file`：`--chart-json` 从文件读取路径正确。
- `test_summarize_pie_branch`：饼图结果汇总字段（correct/total/accuracy）正确。

### mcp（7/7 通过）
- `test_initialize`：返回 `protocolVersion=2024-11-05`、`serverInfo.name=chartaudit-cli`。
- `test_tools_list_contains_three_tools`：暴露 `chartaudit_read/compare/audit` 三个工具。
- `test_ping_and_unknown_method`：`ping` 正常；未知方法返回 `-32601`。
- `test_notification_returns_none`：通知类消息不产生响应。
- `test_tools_call_compare_offline`：`tools/call` 离线比对返回 `accuracy=1.0`、`isError=false`。
- `test_tools_call_unknown_tool_is_error`：未知工具返回 `isError=true`。
- `test_serve_roundtrip`：`serve()` 对多行请求逐行返回，顺序与条数正确。

### entry / CLI（5/5 通过）
- `test_help_lists_commands`：`--help` 列出 read/compare/audit/serve-mcp/skill。
- `test_skill_command_prints_markdown`：`skill` 打印内置 SKILL.md。
- `test_compare_cli_offline`：`compare --chart-json ... --out` 退出码 0，生成 report.json/summary.json，accuracy=1.0。
- `test_audit_cli_offline`：`audit --chart-json ... --out` 退出码 0，生成完整报告。
- `test_compare_missing_source_exit_code`：缺源表时退出码为 2。

## 4. MCP 真实 stdio 冒烟

输入两行 JSON-RPC 请求，服务器响应：

```text
{"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "chartaudit-cli", "version": "1.0.0"}}}
{"jsonrpc": "2.0", "id": 2, "result": {"content": [{"type": "text", "text": "文件不存在: nope.png"}], "isError": true}}
```

结论：MCP 服务器可被外部程序按标准协议调用；工具错误以 `isError` 正确回传。

## 5. 复现方式

```powershell
.\.venv\Scripts\python.exe scripts/run_chartaudit_cli_tests.py
```

> 说明：当前离线环境未能安装 `pytest`（网络受限），故使用等价的内置运行器执行同一批用例；该运行器对 `tmp_path` 自动注入临时目录，并内置 `pytest.raises` 兼容桩。安装 pytest 后可直接 `python -m pytest backend/tests/test_chartaudit_cli_*.py -q`。

## 6. 已知限制

- 读图命令（`read` / 不带 `--chart-json` 的 `compare`、`audit`）依赖视觉模型与密钥，本次离线环境未做真机模型回归；相关代码路径未改动，走的是当前 backend 既有能力。
- 饼图端到端比对依赖源表聚合规则（`pie_aggregation`），本次未纳入自动化用例；其纯函数 `compare_pie` 已通过 `summarize` 分支验证数据结构。