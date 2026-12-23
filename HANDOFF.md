# 科研图匠（SciFigureStudio）· 项目交接总览

本文件是仓库的唯一快速交接入口，记录当前已核验的 `v3.3.0` 代码基线、设计体系、安全边界与一键验收命令。

## 1. 一句话定位

采用极简中性工作台界面（对标 Figma、Keynote 与 Linear）的本地桌面 + 手机 PWA 科研绘图软件（零外部 API 密钥）：内置真实离线开源专业图库（211 枚 MIT Lucide 线性图标 + 40 幅 Bioicons 顶刊彩色科研插图）、18 套零表格视觉化顶刊模板（支持新建空白画布套用与自定义模板）、12 款高审美学术标题与指标徽章、91 种实测无错科研形状与连线（带实时绘制预览）、6 组精确几何智能图形、**38 类（41 预设）完整吸收 ModelViz 体系的离线纯矢量科研图表**（含意图与数据结构双重智能选图、CSV 与 Excel 直接导入、可复现 Python 代码导出及图像空白质检）、9 分类纯矢量数学公式编辑器、一级同型互换与独立多轮 AI 共绘对话，支持一键导出 600 DPI 彩灰稿与原生可拆改 PPTX。

## 2. 当前实测基线（`v3.3.0` 已核验）

| 维度 | 现行真实状态 | 核验来源 |
| --- | --- | --- |
| **当前版本** | `v3.3.0` | `GET /api/health` |
| **设计文档** | `PRODUCT.md`（产品边界与用户确认方向）、`DESIGN.md`（瑞士极简黑白灰令牌与无套娃面板规范） | 仓库根目录 |
| **后端模块（15 个）** | `storage_guard.py`、`templates_store.py`、`mobile_pairing.py`、`chart_renderer.py` + `chart_advanced.py` + `chart_polar_3d.py` + `chart_modelviz_extra.py`（38 类 41 预设纯矢量科研图表 + 8 套学术色板 + 渲染告警收集）、`chart_recommender.py`（ModelViz 式意图与数据双重选图、负面排除、离线 CSV 与 XLSX 导入、可复现 Python 脚本导出及 PNG 像素方差空白质检）、`math_renderer.py`、`learning_memory.py`、`scene_engine.py`、`server.py`（新增 `/api/chart/recommend`、`/api/chart/import-file`、`/api/chart/export-code`）、`publisher.py`（接入 600 DPI 导出空白图质检）、`studio_tools.py`、`mcp_server.py`（全部 <= 850 行，0 静默吞错） | `scripts/preflight.py` Layer 1–2 |
| **离线专业素材包（3 份）** | `app/web/assets/lucide_pro.json`（211 枚 MIT Lucide）、`app/web/assets/bioicons_pro.json`（40 幅去嵌套净化的 Bioicons 与 Servier 彩色科研插图）、`app/web/assets/templates_pub.json`（18 套非表格视觉化顶刊模板，内置真图 WYSIWYG 缩略图，0 嵌套 `<svg>`） | `scripts/preflight.py` Layer 6 |
| **前端与 PWA（27 模块）** | `index.html`、`styles.css`（6 层 `@layer`、`#18181B` 深墨主色、1px 细线无套娃面板、0 `!important`、0 裸 `z-index`）、`manifest.webmanifest`、`sw.js`（`v330` 缓存清理）+ `js/` 下 27 个模块（新增 `chart-catalog.js`、`chart-catalog-adv.js` 承接 41 预设与智能选图交互，全部 <= 600 行） | `scripts/preflight.py` Layer 1–4 |
| **安全边界** | 默认仅监听 `127.0.0.1`；`--lan` 两级鉴权；`/assets/` 仅允许白名单 JSON 文件名；Bioicons 矢量插入剥离 `<svg>`、`<style>` 与 `<script>` 并按实例前缀隔离内部 `id`；表格导入限制 8MB 且仅解析白名单格式 | `scripts/preflight.py` Layer 5–6 |
| **文案与视觉** | `human-voice` 前端、模板与文档 0 命中；Impeccable 钩子 0 告警；91 种形状与连线、6 组智能图形、全部 38 类 41 预设科研图表（含 22 类 ModelViz 顶刊复合图）及 18 套视觉化模板全部高分辨率审图通过；桌面 1440×900、中屏 1024×768、手机 390×844 及 600 DPI 与 PPTX 真导出核验通过 | `scan_ai_slop.py` + 高分辨率审图 |

## 3. 常用命令

```bash
python app/server.py --port 8788
python app/server.py --port 8788 --lan
python scripts/preflight.py --fast
python scripts/preflight.py --negative-probes
```
