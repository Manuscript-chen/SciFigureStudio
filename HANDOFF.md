# 科研图匠（SciFigureStudio）· 项目交接总览

本文件是仓库的唯一快速交接入口，记录当前已核验的 `v4.0.0` 代码基线、设计体系、安全边界、盲态真人压测结论与一键验收命令。

> **最新进展（2026-12-25）**：工单 05 与代码审查 28 项改进已全部收口并推至 `feat/benchmark-63-ai-studio`，`python scripts/preflight.py --negative-probes`（全 6 层静态/安全/3 视口 Playwright `U1–U14`/7 项负向探针）与 `qa_persona_lab/audit_qa_lab.py --self-test` 全部通过。本次补齐：常驻无头浏览器导出池（`app/browser_pool.py`）、`allowed_roots` 资产路径硬墙与工程载入 SVG 片段二次清洗（`app/svg_sanitizer.py`）、正交绑定连线随端移自动贴合（`scene_inspector.py` + `connector-edit.js`）、模板库 `?summary=1` 摘要懒加载与 `/api/templates/item` 按需补全（含离线端）、多面板复合图网格预设（`1×2` / `2×2` / `1+2` 自动配 `a–d` 角标）、`/api/ops`（`set_canvas`）版本号与 `senderId` 防 `409` 竞态同步，以及 `app/exporters/` 深度模块化拆分（全目录 48 个后端模块 `<= 850` 行且零静默异常，门禁升级为递归全扫描）。详情见 [docs/tickets/05-interaction-fix-batch.md](docs/tickets/05-interaction-fix-batch.md) 与 [docs/DEFECT_LEDGER.md](docs/DEFECT_LEDGER.md)。待办：发版前按需重打包 Windows 安装包与 Android APK。

## 1. 一句话定位

采用“极简悬浮画布”方向 A 架构的本地桌面与手机 PWA 科研绘图软件（零外部 API 密钥）：46px 单行顶栏、画布底部悬浮单行工具坞与 `76.7%` 默认画布视野，支持浅色画廊与深色画室外壳切换（纸面始终纯白），内置离线专业图库（211 枚 MIT Lucide 线性图标与 40 幅 Bioicons 顶刊彩色科研插图）、**104 套视觉化顶刊与国赛/美赛架构及流程模板**、12 款学术标题与徽章、91 种实测无错科研形状与连线、6 组智能图形、**104 套（74 个纯离线引擎）顶刊与国赛/美赛纯矢量科研图表**（含可视化单元格表格编辑器与 CSV 双向同步、跨 104 套实时检索与意图数据智能选图、Excel 导入及可复现 Python 脚本导出）、9 分类矢量数学公式编辑器、一级同型互换（覆盖原图 SVG 文字真实底框、圆角、边框与阴影）、右侧推让式分屏与宽屏聚焦双模式 AI 共绘（按图稿本地持久化多会话记录）、四分组即改即存设置窗，以及一键导出 600 DPI 彩灰稿与原生可拆改 PPTX。

## 2. 当前实测基线（`v4.0.0` 已核验）

| 维度 | 现行真实状态 | 核验来源 |
| --- | --- | --- |
| **当前版本** | `v4.0.0` | `GET /api/health` |
| **设计契约与治理** | `PRODUCT.md`、`DESIGN.md`、`docs/BENCHMARK_TEARDOWN.md`、`docs/adr/0001-v4-canvas-first-studio-and-subwindows.md`、`docs/tickets/`（01–05 全部关闭）、`.githooks/pre-commit`（已通过 `git config core.hooksPath .githooks` 启用） | 仓库根目录与 `docs/` |
| **后端模块（48 个，含 `exporters/`）** | 全目录递归满足 `<= 850` 行、零静默吞错；新增 `browser_pool.py`、`svg_sanitizer.py`、`exporters/render_svg_audit.py`、`exporters/pptx_slide_helpers.py`、`exporters/svg_block_parser.py` 与 `exporters/studio_standalone.html`；`storage_guard.py` 强制 `allowed_roots` 硬墙，`templates_store.py` 支持 `?summary=1` 摘要与按需拉取 | `scripts/preflight.py` Layer 1–5 |
| **前端与分层 CSS** | `styles.css`（8 层 `@layer` 声明与工具层）+ `css/tokens.css`、`css/layout.css`、`css/components.css`、`css/modals.css`、`css/mobile.css`（逐文件 `@layer` 校验，零 `!important`、零裸 `z-index`、零棋盘格、`impeccable detect` 0 告警）；`js/` 全部 `<= 600` 行，新增 `onboarding.js`（场景预设与 `1×2`/`2×2`/`1+2` 多面板复合网格）、`studio-collab-ui.js`、`pick-mode.js`、`connector-edit.js`、`template-thumbs.js`（摘要懒加载）与 `ui-dropdown.js` | `scripts/preflight.py` Layer 1–4 + `impeccable detect` |
| **全视口 `U1`–`U14` 与负向探针** | 桌面 `1440×900`（浅色与深色画室，画布占比 `76.1%`，页签抖动 `0px`，含多面板复合网格与 PDF/PNG/PPTX 导出）、中宽 `1024×768`、手机 `390×844`（全部输入 `>= 16px`、画布居中、断网降级轮询）全量 E2E 通过，7 项负向探针 7/7 拦截 | `scripts/preflight.py --negative-probes` |
| **盲态真人压测与独立终审** | `qa_persona_lab/` 建立隔离迷雾实验室并通过 `audit_qa_lab.py --self-test`；无源码迷雾研究生 P01 完成 7 项实操（11 条台账通过防假演员审计）并挖出形状分类误关与箭头搜索漏项；独立只读审查员挖出 1 项 P0 与 7 项 P1，已全部修净并锁入永久门禁 | `qa_persona_lab/runs/p01_ledger.json` + 终审复拍 |
| **独立封装与免环境分发** | 导出器收口至 `app/exporters/` 并自动调用 Windows 内置 Edge 无头渲染（免下载 280 MB Chromium），本机路径全量解耦且纳入 `preflight.py` 静态拦截；重做全端统一圆角超椭圆矢量品牌图标（[make_brand_icons.py](packaging/make_brand_icons.py) 生成透明圆角 `.ico`、Web PNG 与 Android 圆角、正圆、`mipmap-anydpi-v26` 自适应安全区前景与冷启动页）；Windows 端采用双轨交付：① 精绘高分屏安装向导 `SciFigureStudio-Setup-4.0.0-win64.exe`（`PerMonitorV2`、DWM 圆角同色标题栏、4 步进度条、磁盘空间检测、流光进度条、可折叠日志抽屉、Restart Manager 占用检测、图标缓存刷新与 112 KB 轻量卸载器），安装内嵌 Microsoft Edge WebView2 原生桌面壳 `科研图匠 SciFigureStudio.exe`；② 零未签名 EXE 绿色便携包 `SciFigureStudio-4.0.0-win64-portable.zip`（3/3 官方有效数字签名 EXE）；Android 端提供已签名离线混合 APK（2.00 MB，含最新 104 模板、120 图表、98 矢量标本与 16 张 CC0 实拍图，断网可独立画图与导出 SVG 和高清 PNG，连同一 Wi-Fi 电脑解锁 Python 图表、公式、AI 与 PPTX） | `packaging/build_windows_release.py` + `mobile/build_android_apk.py` + `packaging/verify_release_artifacts.py` |

## 3. 常用命令

```bash
python app/server.py --port 8788
python app/server.py --port 8788 --lan
python scripts/preflight.py --fast
python scripts/preflight.py --negative-probes
python qa_persona_lab/audit_qa_lab.py --self-test
python packaging/build_windows_release.py
python mobile/build_android_apk.py
python packaging/verify_release_artifacts.py
```
