# 科研图匠（SciFigureStudio）· 项目交接总览

本文件是仓库的唯一快速交接入口，记录当前已核验的 `v4.0.0` 代码基线、设计体系、安全边界、盲态真人压测结论与一键验收命令。

## 1. 一句话定位

采用“极简悬浮画布”方向 A 架构的本地桌面与手机 PWA 科研绘图软件（零外部 API 密钥）：46px 单行顶栏、画布底部悬浮单行工具坞与 `76.7%` 默认画布视野，支持浅色画廊与深色画室外壳切换（纸面始终纯白），内置离线专业图库（211 枚 MIT Lucide 线性图标与 40 幅 Bioicons 顶刊彩色科研插图）、**104 套视觉化顶刊与国赛/美赛架构及流程模板**、12 款学术标题与徽章、91 种实测无错科研形状与连线、6 组智能图形、**104 套（74 个纯离线引擎）顶刊与国赛/美赛纯矢量科研图表**（含可视化单元格表格编辑器与 CSV 双向同步、跨 104 套实时检索与意图数据智能选图、Excel 导入及可复现 Python 脚本导出）、9 分类矢量数学公式编辑器、一级同型互换（覆盖原图 SVG 文字真实底框、圆角、边框与阴影）、右侧推让式分屏与宽屏聚焦双模式 AI 共绘（按图稿本地持久化多会话记录）、四分组即改即存设置窗，以及一键导出 600 DPI 彩灰稿与原生可拆改 PPTX。

## 2. 当前实测基线（`v4.0.0` 已核验）

| 维度 | 现行真实状态 | 核验来源 |
| --- | --- | --- |
| **当前版本** | `v4.0.0` | `GET /api/health` |
| **设计契约与治理** | `PRODUCT.md`、`DESIGN.md`、`docs/BENCHMARK_TEARDOWN.md`、`docs/adr/0001-v4-canvas-first-studio-and-subwindows.md`、`docs/tickets/`（01–04 全部关闭）、`.githooks/pre-commit`（已通过 `git config core.hooksPath .githooks` 启用） | 仓库根目录与 `docs/` |
| **后端模块（15 个）** | 全部 `<= 850` 行、零静默吞错；`storage_guard.py` 新增 `SAFE_CSS_NAME_RE`，`server.py` 新增 `/css/` 防穿越路由并清除 `do_GET` 死分支，`scene_engine.py` 补充 AI 上下文实时元件与记忆计数 | `scripts/preflight.py` Layer 1–5 |
| **前端与分层 CSS** | `styles.css`（8 层 `@layer` 声明与工具层）+ `css/tokens.css`、`css/layout.css`、`css/components.css`、`css/modals.css`、`css/mobile.css`（逐文件 `@layer` 校验，零 `!important`、零裸 `z-index`、零棋盘格、`impeccable detect` 0 告警）；`js/` 全部 `<= 600` 行，新增 `ui-dropdown.js`（消灭全部原生 `<select>` 与默认蓝勾选框）与 `chart-sheet.js`（表格与 CSV 双向同步）；`sw.js` 升级至 `scifigure-shell-v400` | `scripts/preflight.py` Layer 1–4 + `impeccable detect` |
| **全视口 `U1`–`U14` 与负向探针** | 桌面 `1440×900`（浅色与深色画室，画布占比 `76.7%`，页签抖动 `0px`）、中宽 `1024×768`、手机 `390×844`（全部输入 `>= 16px`、画布居中、支持形状与文本框及设置）连续两遍全量 E2E 通过，6 项负向探针 6/6 拦截 | `scripts/preflight.py --negative-probes`（2x） |
| **盲态真人压测与独立终审** | `qa_persona_lab/` 建立隔离迷雾实验室并通过 `audit_qa_lab.py --self-test`；无源码迷雾研究生 P01 完成 7 项实操（11 条台账通过防假演员审计）并挖出形状分类误关与箭头搜索漏项；独立只读审查员挖出 1 项 P0 与 7 项 P1，已全部修净并锁入永久门禁 | `qa_persona_lab/runs/p01_ledger.json` + 终审复拍 |
| **独立封装与免环境分发** | 导出器收口至 `app/exporters/` 并自动调用 Windows 内置 Edge 无头渲染（免下载 280 MB Chromium），本机路径全量解耦且纳入 `preflight.py` 静态拦截；Windows 端采用零未签名 EXE 方案（`app/desktop_launcher.pyw` + `app/setup_helper.py` 由 Python 官方签名 `runtime/pythonw.exe` 驱动，含 Windows Job Object 进程回收与纯脚本安装卸载，包内 3 个可执行文件全部通过官方数字签名校验）；Android 端新增离线优先混合 APK（`mobile/android/`，纯 Android SDK 34 零外网 Maven 依赖编译，`apksigner` v2/v3 签名通过，离线可画图、套 104 套模板与导出 SVG 和高清 PNG，连同一 Wi-Fi 电脑解锁 Python 图表、公式、AI 与 PPTX） | `packaging/build_windows_release.py` + `mobile/build_android_apk.py` + `packaging/verify_release_artifacts.py` |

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
