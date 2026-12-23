# 科研配图人机协同工作台（SciFigureStudio）· 项目交接总览

本文件是仓库的唯一快速交接入口，记录当前已核验的 `v1.2.0` 代码基线、安全边界与一键验收命令。

## 1. 一句话定位

面向科研与申报书配图的本地桌面绘图协同软件：把 32 种科研形状、离线纯矢量 LaTeX 公式、重合选层与小板块打散零件、0.1 秒瞬时优化、免额外 API 的本机 Antigravity 实时共绘，以及 600 DPI 彩灰稿与原生 PPTX 导出收进同一个清爽窗口。

## 2. 当前实测基线（`v1.2.0` 已核验）

| 维度 | 现行真实状态 | 核验来源 |
| --- | --- | --- |
| **当前版本** | `v1.2.0` | `GET /api/health` |
| **后端模块（8 个）** | `storage_guard.py`、`math_renderer.py`、`learning_memory.py`、`scene_engine.py`、`server.py`、`publisher.py`、`studio_tools.py`、`mcp_server.py`（全部 <= 850 行，0 静默吞错） | `scripts/preflight.py` Layer 1–2 |
| **前端模块（11 个）** | `index.html`、`styles.css`（6 层 `@layer`、0 `!important`、0 裸 `z-index`、0 单侧色边条）+ `js/` 下 11 个 ES 模块（全部 <= 600 行） | `scripts/preflight.py` Layer 1–4 |
| **核心能力** | 32 形状（4 组）、离线矢量 LaTeX 公式、右键重合选层 + `Alt+点击` 穿透、全类型上下层级 + 父子分组图层、复合块打散零件、10 种本机学术字体、0.1 秒本地瞬时优化、Chromium 无损高清 PNG + 600 DPI + 原生 PPTX | `scripts/preflight.py --negative-probes` |
| **安全边界** | 默认仅监听 `127.0.0.1`；校验 `Host`/`Origin`；敏感路由永久锁定回环；路径硬墙拦截 `.env*`/`.git`/`.ssh`/符号链接/保留名/NTFS 流 | `scripts/preflight.py` Layer 5 |
| **文案与视觉** | `human-voice` 扫描全仓 0 命中；1440×900、1024×768、390×844（深色系统）界面实拍图与真实导出的 600 DPI 彩稿（含公式、标点修正与折线箭）已逐张肉眼核验 | `scan_ai_slop.py` + 高分辨率审图 |

## 3. 核心目录结构

- `app/`：`server.py`、`scene_engine.py`、`storage_guard.py`、`math_renderer.py`（矢量公式 + 0.1 秒本地优化）、`learning_memory.py`、`publisher.py`（600 DPI + PPTX + 无损高清 PNG）、`studio_tools.py`、`mcp_server.py`。
- `app/web/`：`index.html`、`styles.css` 与 `js/` 下 11 个模块化源码（`catalogs.js`、`state.js`、`svg-shapes.js`、`svg-render.js`、`wps-commands.js`、`context-menu.js`、`math-modal.js`、`interactions.js`、`inspector.js`、`ai-copilot.js`、`main.js`）。
- `scripts/preflight.py`：一键门禁脚本，涵盖仓库卫生、AST、路由与错误码契约、CSS 闸门、安全单测、三视口 `U1`–`U12` + `v1.2.0` 全功能 Playwright 探针与 5 项负向探针。
- `docs/DEFECT_LEDGER.md`：全量体检与修复台账（`BUG-001`–`BUG-014` 全关闭）。

## 4. 常用命令

```bash
# 启动本机安全模式桌面窗口（默认仅 127.0.0.1）
python app/server.py --port 8788

# 局域网手机同连模式（AI 执行与打开目录仍仅限本机回环）
python app/server.py --port 8788 --lan

# 开发内环极速门禁
python scripts/preflight.py --fast

# 完整验收门禁 + 三视口实拍探针 + 5 项负向探针
python scripts/preflight.py --negative-probes
```

## 5. 剩余需人工决定的项

- 实体手机在同一局域网下打开“局域网手机同连模式”实机触控试跑（当前 390×844 为无头浏览器深色模式仿真通过）。
- 如需分发给未装 Python 的电脑使用，后续可按需接入免安装打包器。
