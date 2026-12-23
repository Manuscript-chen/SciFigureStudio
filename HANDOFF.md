# 科研配图人机协同工作台（SciFigureStudio）· 项目交接总览

本文件是仓库的唯一快速交接入口，记录当前已核验的 `v1.4.0` 代码基线、安全边界与一键验收命令。

## 1. 一句话定位

面向科研论文与申报书配图的本地桌面 + 手机 PWA 伴侣协同绘图软件：集成 10 类离线纯矢量科研数据图表（散点回归、误差棒+显著性、置信带折线、箱线散点、小提琴、热力矩阵、雷达图、ROC、直方 KDE、信号微图）、60 枚形状与科研矢量图标（含三线表/比例尺/子图标号）、离线纯矢量 LaTeX 公式、重合穿选与打散零件、免 API 本机 Antigravity 实时共绘，以及 600 DPI 彩灰稿与原生 PPTX 导出。

## 2. 当前实测基线（`v1.4.0` 已核验）

| 维度 | 现行真实状态 | 核验来源 |
| --- | --- | --- |
| **当前版本** | `v1.4.0` | `GET /api/health` |
| **后端模块（10 个）** | `storage_guard.py`、`mobile_pairing.py`、`chart_renderer.py`（10 类离线纯矢量科研图表，matplotlib+numpy，0 嵌套 SVG）、`math_renderer.py`、`learning_memory.py`、`scene_engine.py`（支持 `add_chart`）、`server.py`（新增 `/api/chart/render`）、`publisher.py`、`studio_tools.py`、`mcp_server.py`（全部 <= 850 行，0 静默吞错） | `scripts/preflight.py` Layer 1–2 |
| **前端与 PWA（15 模块 + 清单/图标）** | `index.html`、`styles.css`、`manifest.webmanifest`、`sw.js`、重绘磨砂玻璃图标 `icon*.png/svg` + `js/` 下 15 个 ES 模块（新增 `chart-modal.js`、`svg-icons.js`，全部 <= 600 行） | `scripts/preflight.py` Layer 1–4 |
| **科研配图与双端能力** | 10 类离线矢量数据图表（支持 Excel/CSV 粘贴、5 套顶刊色盲友好配色、双击重编）、60 枚形状/科研图标/三线表/比例尺/子图标号、8 套全局学术配色、手机 7 键底部触控栏、双指捏合缩放、长按 0.45 秒选层、桌面扫码 + 6 位配对码解锁手机 AI | `scripts/preflight.py --negative-probes` |
| **安全边界** | 默认仅监听 `127.0.0.1`；`--lan` 模式按两级鉴权：OS 级路由（切换工程、打开目录、关机、读取/刷新口令）永久仅限本机回环；AI 路由在局域网必须持有扫码或限流 6 位码换取的 `HttpOnly; SameSite=Lax` Cookie，刷新口令立即吊销 | `scripts/preflight.py` Layer 5 |
| **文案与视觉** | `human-voice` 扫描 0 命中；桌面图表弹窗、60 形状图标栏、1024px 中屏、手机 7 键底栏与图表弹窗、真实导出的 600 DPI 彩稿（同时含矢量公式与矢量散点回归图）及原生 PPTX（0 错）已逐张高分辨率人工审图 | `scan_ai_slop.py` + 高分辨率审图 |

## 3. 核心目录结构

- `app/`：`server.py`、`chart_renderer.py`、`mobile_pairing.py`、`scene_engine.py`、`storage_guard.py`、`math_renderer.py`、`learning_memory.py`、`publisher.py`、`studio_tools.py`、`mcp_server.py`。
- `app/web/`：`index.html`、`styles.css`、`manifest.webmanifest`、`sw.js`、`icon*.svg/png` 与 `js/` 下 15 个模块化源码。
- `scripts/preflight.py`：一键门禁脚本，涵盖静态/AST/契约/CSS、安全与 `--lan` 配对联测、10 类矢量图表与 60 形状图标探针、三视口与移动端触控 Playwright E2E、真实 600 DPI/PPTX 导出校验及 5 项负向探针。
- `docs/DEFECT_LEDGER.md`：全量体检与修复台账（`BUG-001`–`BUG-016` 全关闭）。

## 4. 常用命令

```bash
# 启动本机安全模式桌面窗口（默认仅 127.0.0.1）
python app/server.py --port 8788

# 启动手机伴侣同连模式（打印终端二维码 + 6 位配对码）
python app/server.py --port 8788 --lan

# 开发内环极速门禁
python scripts/preflight.py --fast

# 完整验收门禁 + 全功能/双端实拍探针 + 5 项负向探针
python scripts/preflight.py --negative-probes
```

## 5. 剩余需人工真机确认的项

- 在实体手机（iOS Safari / Android Chrome）连接同一 Wi-Fi 后扫描桌面二维码，实测“添加到主屏幕”后的磨砂新图标效果、手指双指缩放阻尼、长按震动反馈及直接从手机发复杂自然语言指令跑本机 `agy.exe`。
