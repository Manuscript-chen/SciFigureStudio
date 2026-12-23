# 科研配图人机协同工作台（SciFigureStudio）· 项目交接总览

本文件是仓库的唯一快速交接入口，记录现行架构基线、安全边界与一键验收命令。

## 1. 一句话定位

面向科研与申报书配图的本地桌面绘图协同软件：把 WPS 高频画图排版手感、免额外 API 的本机 Antigravity 实时共绘、一键 600 DPI 彩灰稿与原生可拆改 PPTX 导出收进同一个窗口。

## 2. 当前实测基线（施工中，完成后刷新实测数值）

| 维度 | 现行状态 | 核验来源 |
| --- | --- | --- |
| **当前版本** | `v1.1.0` | `app/server.py` `/api/health` |
| **后端模块** | `storage_guard.py`、`scene_engine.py`、`server.py`、`publisher.py`、`studio_tools.py`、`mcp_server.py` | `scripts/preflight.py` |
| **前端模块** | `index.html`、`styles.css` + `js/` 下 7 个职责清晰模块 | `scripts/preflight.py` |
| **安全边界** | 默认仅监听 `127.0.0.1`；敏感端点永久锁定回环；路径硬墙拦 `.env`/`.git`/`.ssh`/保留名 | `scripts/preflight.py` |
| **自动化验收** | 待运行全量门禁与负向探针后回填 | `scripts/preflight.py --negative-probes` |

## 3. 核心目录结构

- `app/`：本地 HTTP 与 SSE 服务、画布场景引擎、路径安全与原子落盘层、600 DPI 与 PPTX 出版桥接、AI 命令行工具集与 MCP 服务端。
- `app/web/`：界面骨架 `index.html`、分层令牌样式 `styles.css` 与 `js/` 模块化前端源码。
- `scripts/preflight.py`：一键门禁脚本，涵盖语法、路由契约、AST 吞错扫描、CSS 闸门、安全单测、三视口 `U1`–`U12` 探针与负向探针。
- `docs/DEFECT_LEDGER.md`：全量体检与修复台账。
- `memory/`：个人偏好与 Skill 提案的本机运行数据目录（已写入 `.gitignore`）。

## 4. 常用命令

```bash
# 启动本机安全模式桌面窗口（默认仅 127.0.0.1）
python app/server.py --port 8788

# 如需手机同一局域网同连（仍锁定 AI 执行与打开目录为本机回环）
python app/server.py --port 8788 --lan

# 开发内环极速门禁（语法、AST、CSS、路由契约与安全单测）
python scripts/preflight.py --fast

# 完整验收门禁 + 三视口 Playwright 视觉探针 + 负向探针
python scripts/preflight.py --negative-probes
```
