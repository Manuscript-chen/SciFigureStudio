# 科研配图人机协同工作台（SciFigureStudio）· 项目交接总览

本文件是仓库的唯一快速交接入口，记录当前已核验的代码基线、安全边界与一键验收命令。

## 1. 一句话定位

面向科研与申报书配图的本地桌面绘图协同软件：把 WPS 高频画图排版手感、免额外 API 的本机 Antigravity 实时共绘、一键 600 DPI 彩灰稿与原生可拆改 PPTX 导出收进同一个窗口。

## 2. 当前实测基线（已通过全量门禁与三视口实拍核验）

| 维度 | 现行真实状态 | 核验来源 |
| --- | --- | --- |
| **当前版本** | `v1.1.0` | `GET /api/health` |
| **后端模块（7 个）** | `storage_guard.py`、`learning_memory.py`、`scene_engine.py`、`server.py`、`publisher.py`、`studio_tools.py`、`mcp_server.py`（全部 <= 850 行，0 静默吞错） | `scripts/preflight.py` Layer 1–2 |
| **前端模块（9 个）** | `index.html`、`styles.css`（6 层 `@layer`、0 `!important`、0 裸 `z-index`）+ `js/` 下 9 个 ES 模块（全部 <= 600 行，已删旧单文件 `app.js`） | `scripts/preflight.py` Layer 1–4 |
| **安全边界** | 默认仅监听 `127.0.0.1`；校验 `Host`/`Origin`；敏感路由永久锁定回环；路径硬墙拦截 `.env*`/`.git`/`.ssh`/符号链接/保留名/NTFS 流 | `scripts/preflight.py` Layer 5 |
| **自动化验收** | `scripts/preflight.py --negative-probes` 全绿（21.1s，5/5 负向探针全拦截，MCP + SSE + 600 DPI + 原生 PPTX 0 错，页签抖动 `0.0px`） | `scripts/preflight.py --negative-probes` |
| **文案与视觉** | `human-voice` 扫描 14 文件 0 命中；1440×900、1024×768、390×844（深色系统）三视口 6 张实拍图已逐张肉眼核对无裁切与错位 | `scan_ai_slop.py` + 高分辨率审图 |
| **缺陷台账** | `BUG-001` 至 `BUG-012` 全部已修复并附门禁证据 | `docs/DEFECT_LEDGER.md` |

## 3. 核心目录结构

- `app/`：本地 HTTP 与 SSE 服务、画布场景引擎、路径安全与原子落盘层、三层学习记忆层、600 DPI 与 PPTX 出版桥接、AI 命令行工具集与 MCP 服务端。
- `app/web/`：界面骨架 `index.html`、分层令牌样式 `styles.css` 与 `js/` 下 9 个模块化源码文件（`catalogs.js`、`state.js`、`svg-shapes.js`、`svg-render.js`、`wps-commands.js`、`interactions.js`、`inspector.js`、`ai-copilot.js`、`main.js`）。
- `scripts/preflight.py`：一键门禁脚本，涵盖仓库卫生、AST 扫描、路由与错误码契约、CSS 闸门、安全单测、三视口 `U1`–`U12` 探针与 5 项负向探针。
- `docs/DEFECT_LEDGER.md`：全量体检、视觉审图与修复台账。
- `memory/`：个人偏好与 Skill 提案的本机运行数据目录（已写入 `.gitignore`）。

## 4. 常用命令

```bash
# 启动本机安全模式桌面窗口（默认仅 127.0.0.1）
python app/server.py --port 8788

# 如需手机同一局域网同连（仍锁定 AI 执行与打开目录为本机回环）
python app/server.py --port 8788 --lan

# 开发内环极速门禁（语法、AST、CSS、路由契约与安全单测）
python scripts/preflight.py --fast

# 完整验收门禁 + 三视口 Playwright 视觉探针 + 5 项负向探针
python scripts/preflight.py --negative-probes
```

## 5. 剩余需人工决定的项

- 实体手机在同一局域网下打开“局域网手机同连模式”实机触控试跑（本次 390×844 为无头浏览器深色模式仿真通过，尚未在实体手机真机点按）。
- 如需免安装 Python 的独立 `.exe` 分发给其他同学使用，后续可按需接入打包器（当前面向本机已装 Python 与 Edge 的环境，双击 `.bat` 即可直接运行）。
