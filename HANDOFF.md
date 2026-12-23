# 科研图匠（SciFigureStudio）· 项目交接总览

本文件是仓库的唯一快速交接入口，记录当前已核验的 `v3.2.0` 代码基线、设计体系、安全边界与一键验收命令。

## 1. 一句话定位

采用极简中性工作台界面（对标 Figma、Keynote 与 Linear）的本地桌面 + 手机 PWA 科研绘图软件（零外部 API 密钥）：内置真实离线开源专业图库（211 枚 MIT Lucide 线性图标 + 40 幅 Bioicons 顶刊彩色科研插图）、18 套零表格视觉化顶刊模板（覆盖立体架构、辐射机理、桑基流、双轨波、雷达包络、S 型路线、电池剖面、基因环路、临床队列、贝塞尔分类树、帕累托象限与甘特丝带等，支持新建空白画布套用与自定义模板）、12 款高审美学术标题与指标徽章、91 种实测无错科研形状与连线（带实时绘制预览）、6 组精确几何智能图形、16 类（19 预设）Nature 与 GraphPad Prism 级离线纯矢量科研图表、9 分类纯矢量数学公式编辑器、一级同型互换与独立多轮 AI 共绘对话，支持一键导出 600 DPI 彩灰稿与原生可拆改 PPTX。

## 2. 当前实测基线（`v3.2.0` 已核验）

| 维度 | 现行真实状态 | 核验来源 |
| --- | --- | --- |
| **当前版本** | `v3.2.0` | `GET /api/health` |
| **设计文档** | `PRODUCT.md`（产品边界与用户确认方向）、`DESIGN.md`（瑞士极简黑白灰令牌与无套娃面板规范） | 仓库根目录 |
| **后端模块（11 个）** | `storage_guard.py`（含 `SAFE_ASSET_NAME_RE` 与空白图稿持久化）、`templates_store.py`、`mobile_pairing.py`、`chart_renderer.py`（16 类 19 预设 Nature 与 Prism 级纯矢量图表，含单调三次样条平滑、中文误差与阈值列自动识别、梯形漏斗与高对比直标数值）、`math_renderer.py`、`learning_memory.py`、`scene_engine.py`、`server.py`（含 `agy` `--print-timeout 180s` 与 `--mode auto`、`/api/figures/new` 与 `/assets/*.json`）、`publisher.py`、`studio_tools.py`、`mcp_server.py`（全部 <= 850 行，0 静默吞错） | `scripts/preflight.py` Layer 1–2 |
| **离线专业素材包（3 份）** | `app/web/assets/lucide_pro.json`（211 枚 MIT Lucide）、`app/web/assets/bioicons_pro.json`（40 幅去嵌套净化的 Bioicons 与 Servier 彩色科研插图）、`app/web/assets/templates_pub.json`（18 套非表格视觉化顶刊模板，内置真图 WYSIWYG 缩略图，0 嵌套 `<svg>`） | `scripts/preflight.py` Layer 6 |
| **前端与 PWA（25 模块）** | `index.html`、`styles.css`（6 层 `@layer`、`#18181B` 深墨主色、1px 细线无套娃面板、0 `!important`、0 裸 `z-index`）、`manifest.webmanifest`、`sw.js`（`v320` 缓存清理）+ `js/` 下 25 个模块（含 `shapes-extended.js` 6 组精确几何智能图形与 `template-studio.js` 实时分类计数，全部 <= 600 行） | `scripts/preflight.py` Layer 1–4 |
| **安全边界** | 默认仅监听 `127.0.0.1`；`--lan` 两级鉴权；`/assets/` 仅允许白名单 JSON 文件名；Bioicons 矢量插入剥离 `<svg>`、`<style>` 与 `<script>` 并按实例前缀隔离内部 `id` | `scripts/preflight.py` Layer 5–6 |
| **文案与视觉** | `human-voice` 前端、模板与文档 0 命中；Impeccable 钩子 0 告警；91 种形状与连线、6 组智能图形、19 组科研图表及 18 套视觉化模板全部高分辨率审图通过；桌面 1440×900、中屏 1024×768、手机 390×844 及 600 DPI 与 PPTX 真导出核验通过 | `scan_ai_slop.py` + 高分辨率审图 |

## 3. 常用命令

```bash
python app/server.py --port 8788
python app/server.py --port 8788 --lan
python scripts/preflight.py --fast
python scripts/preflight.py --negative-probes
```
