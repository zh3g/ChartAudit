# ChartAudit｜科研论文图表与源数据核验

ChartAudit 用来核对**论文里的图表**和**作者发布的源数据**是否一致：给定论文 PDF（或单张图表图片）与 XLSX/CSV 源表，它会独立读出图上的数值、独立从源表复算，逐项给出「一致 / 有差异 / 待复核」的结论，并保留可追溯的证据锚点（图位置 + 源表单元格 + 计算过程）。

本地运行、准确优先、可审计：模型只做定位与文字识别，不决定数值；歧义一律留「待复核」。

## 功能

- 输入 PDF + XLSX/CSV，核验图表数值与源表是否一致，输出逐项结论与证据。
- 支持柱状/类别图、饼图（含多饼）、折线图、散点图、气泡图与通用图。
- 三种使用方式：
  - **网页工作台**：可视化，点击核验项即可定位 PDF 证据与 Excel 单元格。
  - **命令行 CLI**（`chartaudit_cli`）：脚本化 / 批处理。
  - **MCP 服务器**：供其他程序或 Agent 调用。
- 报告可导出 / 导入 JSON，便于分享与复现。

## 环境要求

- Python 3.12
- Node.js 22+ 与 npm（仅构建前端网页时需要；只用 CLI 可不需要）
- 可选：视觉模型密钥（网页核验与读图需要；纯 `compare --chart-json` 不需要）

## 快速开始（多平台）

### Windows（PowerShell）

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\start-local.ps1
```

### Linux / macOS（bash）

```bash
python3.12 -m venv .venv
./.venv/bin/python -m pip install -r backend/requirements.txt
chmod +x start-local.sh
./start-local.sh
```

启动后浏览器打开 http://127.0.0.1:8872 。

启动参数（两平台一致）：

- 重建前端：`-RebuildFrontend`（PowerShell）/ `--rebuild-frontend`（bash）
- 只启动后端：`-BackendOnly` / `--backend-only`
- 改端口：`-Port 8873` / `--port 8873`

### 配置视觉模型（读图需要，首次运行）

```powershell
# Windows
.\.venv\Scripts\python.exe run_local.py --set-ecloud-key
```

```bash
# Linux / macOS
./.venv/bin/python run_local.py --set-ecloud-key
```

也可设置环境变量 `CHARTAUDIT_AI_KEY`，或在根目录 `.env.local` 配置 `CHARTAUDIT_API_KEY` / `CHARTAUDIT_BASE_URL` / `CHARTAUDIT_MODEL`。

## 命令行 CLI（`chartaudit_cli`）

在已装依赖的虚拟环境中安装为命令（也可直接用 `python -m chartaudit_cli`）：

```powershell
.\.venv\Scripts\python.exe -m pip install -e .
```

```bash
# 单图读数（需视觉模型），导出 chart_read.json/csv
python -m chartaudit_cli read figure.png --type auto --out out/read1

# 图 vs 源表：读图 + 自动对齐逐点核对
python -m chartaudit_cli compare figure.png data.xlsx --tolerance 0.05 --out out/cmp1

# 已有读图结果时跳过视觉模型（纯离线）
python -m chartaudit_cli compare --chart-json chart_read.json data.xlsx --out out/cmp1

# 完整核验并写报告目录（report.json / report.csv / summary.json / chart_read.csv）
python -m chartaudit_cli audit figure.png data.xlsx --out out/audit1
```

- `--type`：`auto` / `bar` / `line` / `general` / `pie` / `pie-multi` / `scatter` / `bubble`
- 判定：相对误差 ≤ `--tolerance` 为「符合」，否则「差异」；明细含读值、源值、误差与状态。

## MCP 与 Skill（供程序 / Agent 调用）

```bash
python -m chartaudit_cli serve-mcp                       # 启动 MCP（stdio，JSON-RPC 2.0）
python -m chartaudit_cli skill --install .claude/skills  # 安装 Agent Skill
```

MCP 暴露 `chartaudit_read` / `chartaudit_compare` / `chartaudit_audit` 三个工具。客户端配置示例：

```json
{
  "mcpServers": {
    "chartaudit": { "command": "python", "args": ["-m", "chartaudit_cli", "serve-mcp"] }
  }
}
```

## 网页工作台

首页提供三个入口：核验论文全篇、演示源表差异、图 2B 对照演示。可查看图、正文与源数据的核对结果，点击核验项定位 PDF 证据与 Excel 单元格；支持导出 / 导入 JSON（含 PDF、源表与证据）。

## 跨平台注意事项

- `.venv` 与操作系统绑定，**不能跨平台复制**；每个平台各自创建并安装依赖。
- `frontend/node_modules`、`frontend/dist` 与平台相关或是构建产物：Linux/macOS 上重新 `npm install` / `npm run build`（均已被 `.gitignore` 忽略）。
- Linux/macOS 用 `start-local.sh`，Windows 用 `start-local.ps1`。
- 仓库已配 `.gitattributes` 统一换行：文本默认 LF，`.ps1/.bat/.cmd` 保持 CRLF，`.sh` 强制 LF。
- 大文件（数据集、视频、PPT）不影响运行，但会拖慢克隆；按需清理或使用 Git LFS。

## 关键目录

| 目录 | 作用 |
|---|---|
| `backend/` | 后端服务与图表读取 / 核验核心（Flask） |
| `chartaudit_cli/` | 命令行 CLI + MCP 服务器 + Agent Skill |
| `frontend/` | Vue 网页前端 |
| `scripts/` | CLI 离线自测运行器 |
| `backend/tests/` | 后端与 CLI 测试 |

## 测试

```powershell
# Windows
.\.venv\Scripts\python.exe -m pytest backend/tests -q
.\.venv\Scripts\python.exe scripts/run_chartaudit_cli_tests.py
```

```bash
# Linux / macOS
./.venv/bin/python -m pytest backend/tests -q
./.venv/bin/python scripts/run_chartaudit_cli_tests.py
```

## 更多

- 后端细节与 API：`backend/README.md`
- CLI 与 MCP 实现：`chartaudit_cli/`
