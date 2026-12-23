# 科研图匠（SciFigureStudio）· 项目交接总览

本文件是仓库的唯一快速交接入口，记录当前已核验的 `v2.0.0` 代码基线、安全边界与一键验收命令。

## 1. 一句话定位

独立学术蓝视觉品牌的本地桌面 + 手机 PWA 科研绘图软件（零外部 API 密钥）：通过严格减法将功能归入 `开始`、`插入`、`同型互换与配色` 三大选项卡，把二级工具与偏好统一收进 `设置` 弹窗，配备独立多轮 `AI 对话` 工作区与一级 `同型互换` 面板；内置 130+ 分类形状与 6 组智能图形、157 枚可搜可改色可收藏图标库、可自定义横竖排文本框与 12 款纯矢量艺术字、6 种矢量效果、9 分类纯矢量公式编辑器（含矩阵与分段函数）、16 类视觉图表画廊、内置与持久化自定义模板库，支持免 API 本机 Antigravity 实时共绘与 600 DPI 彩灰稿及原生 PPTX 导出。

## 2. 当前实测基线（`v2.0.0` 已核验）

| 维度 | 现行真实状态 | 核验来源 |
| --- | --- | --- |
| **当前版本** | `v2.0.0` | `GET /api/health` |
| **后端模块（11 个）** | `storage_guard.py`、`templates_store.py`（自定义模板与图标收藏原子存储）、`mobile_pairing.py`、`chart_renderer.py`（16 类离线纯矢量图表）、`math_renderer.py`（纯矢量矩阵、分段函数与多行公式排版器）、`learning_memory.py`、`scene_engine.py`、`server.py`、`publisher.py`、`studio_tools.py`、`mcp_server.py`（全部 <= 850 行，0 静默吞错） | `scripts/preflight.py` Layer 1–2 |
| **前端与 PWA（25 模块 + 清单与图标）** | `index.html`（独立学术蓝顶栏、三选项卡功能区、左侧图稿与图层栏、标尺画布、右侧格式属性与同型互换两栏、独立 AI 对话窗与设置弹窗）、`styles.css`（6 层 `@layer`、`#1E56C5` / `#1644A1` >= 6.45:1 对比度、0 `!important`、0 裸 `z-index`、0 emoji 图标）、`manifest.webmanifest`、`sw.js` + `js/` 下 25 个 ES 模块（新增 `shapes-extended.js`、`icon-library.js`、`textbox-wordart.js`、`color-dropdown.js`、`template-studio.js`、`inspector-swap.js`，全部 <= 600 行） | `scripts/preflight.py` Layer 1–4 |
| **核心能力** | 三选项卡零重复布局、统一设置弹窗、独立多轮 AI 对话窗（分屏与宽屏切换 + 逐轮撤回）、一级同型组件与样式互换、横竖排自定义文本框与 12 款纯矢量艺术字及 6 种效果、130+ 分类形状与 6 组智能图形、157 枚可搜可改色可收藏矢量图标库、16 类视觉图表画廊、内置 8 套与持久化自定义模板、9 分类公式编辑器、色盲审稿模拟、手机 7 键触控栏与扫码配对 | `scripts/preflight.py --negative-probes` |
| **安全边界** | 默认仅监听 `127.0.0.1`；`--lan` 模式按两级鉴权：OS 级路由永久仅限回环；AI 路由需扫码或限流 6 位码换取的 `HttpOnly; SameSite=Lax` Cookie，刷新口令立即吊销；模板与收藏落盘遵循 `SCIFIGURE_MEMORY_DIR` 隔离 | `scripts/preflight.py` Layer 5 |
| **文案与视觉** | `human-voice` 扫描前端与文档 0 命中；桌面 1440×900 全套核心弹窗与面板、中屏 1024×768、手机 390×844 深色与触控流、600 DPI 真导出彩稿均已逐张高分辨率人工审图 | `scan_ai_slop.py` + 高分辨率审图 |

## 3. 核心目录结构

- `app/`：`server.py`、`templates_store.py`、`math_renderer.py`、`chart_renderer.py`、`mobile_pairing.py`、`scene_engine.py`、`storage_guard.py`、`learning_memory.py`、`publisher.py`、`studio_tools.py`、`mcp_server.py`。
- `app/web/`：`index.html`、`styles.css`、`manifest.webmanifest`、`sw.js`、`icon*.svg/png` 与 `js/` 下 25 个模块化源码。
- `scripts/preflight.py`：一键门禁脚本，涵盖静态、安全、LAN 配对、独立品牌检查、130+ 形状与 6 组智能图形、157+ 图标库、文本框与 12 款艺术字、自定义模板持久化、16 类图表画廊、同型互换面板、多轮 AI 对话、统一设置弹窗、三视口与移动端触控及 5 项负向探针。
- `docs/DEFECT_LEDGER.md`：全量缺陷与修复台账（`BUG-001`–`BUG-019` 全关闭）。

## 4. 常用命令

```bash
python app/server.py --port 8788
python app/server.py --port 8788 --lan
python scripts/preflight.py --fast
python scripts/preflight.py --negative-probes
```

## 5. 剩余需人工真机确认的项

- 实体手机扫码配对与原生系统 `EyeDropper` 跨像素吸管在真机 Windows Edge、Chrome 与手机触控屏上的实际手感。
