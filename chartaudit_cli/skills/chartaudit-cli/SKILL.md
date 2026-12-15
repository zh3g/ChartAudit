---
name: chartaudit-cli
description: 使用 ChartAudit CLI / MCP 核验科研论文图表与源数据。当任务涉及「核对论文图表数值与 XLSX/CSV 源表是否一致」「从图片读取柱状图/饼图/折线图/散点图数值」「科研数据核对、审稿自查、图表复现」时使用。
---

# ChartAudit CLI Skill

ChartAudit 是一个「科研论文图表 ↔ 源数据」核验工具，准确优先、可审计、本地运行。
本 Skill 指导你通过命令行或 MCP 调用它完成读图与核对。

## 何时使用

- 需要核对论文图片里的数值（柱子高度、饼图占比、折线点、散点）与作者发布的源表（XLSX/CSV）是否一致。
- 需要「一致 / 有差异 / 待复核」的逐项结论与可追溯证据。
- 需要对一张图表图片做结构化读数并导出 CSV/JSON。

## 核心命令

```bash
# 单图读数（需要视觉模型），导出 图读.csv / 图读.json
python -m chartaudit_cli read figure.png --type auto --out out/read1

# 图 vs 源表 自动对齐核对（读图 + 自动匹配源表列）
python -m chartaudit_cli compare figure.png data.xlsx --type auto --tolerance 0.05 --out out/cmp1

# 直接核对（已有读图结果，跳过视觉模型，纯离线）
python -m chartaudit_cli compare --chart-json chart_read.json data.xlsx --out out/cmp1

# 完整核验并写报告目录
python -m chartaudit_cli audit figure.png data.xlsx --out out/audit1
```

`--type` 可取 `auto|bar|line|general|pie|pie-multi|scatter|bubble`。

## 输出

`audit` 会在输出目录生成：
- `report.json` — 完整逐项结果（读值、源值、误差、状态）
- `report.csv` — 逐点比对明细
- `summary.json` — 一致率 / 匹配数 / 容差等摘要
- `chart_read.json` / `chart_read.csv` — 图读中间结果
- （饼图）`source.csv`

## MCP 调用（供程序/Agent）

启动 MCP 服务器（stdio，JSON-RPC）：

```bash
python -m chartaudit_cli serve-mcp
```

暴露的工具：
- `chartaudit_read` — 读图
- `chartaudit_compare` — 读图+源表核对（支持 `chart_json` 跳过读图）
- `chartaudit_audit` — 核验并写报告

Claude Desktop / 兼容 MCP 客户端配置示例：

```json
{
  "mcpServers": {
    "chartaudit": {
      "command": "python",
      "args": ["-m", "chartaudit_cli", "serve-mcp"]
    }
  }
}
```

## 判定与容差

- 相对误差 ≤ `--tolerance`（默认 0.05）判为「符合」，否则「差异」；接近坐标轴原点的小值另有绝对误差下界。
- 读图函数需要视觉模型（`CHARTAUDIT_AI_KEY` 或供应商配置）。仅做 `compare --chart-json` 时不需要模型。

## 注意

- 本工具复用项目当前 `backend/` 的读图与比对能力，不使用旧版 `chartaudit/` engine。
- 歧义或证据不足的项应保留「待复核」，不要强行给出结论。