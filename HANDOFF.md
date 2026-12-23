# 科研配图人机协同工作台（SciFigureStudio）· 项目交接总览

本文件是仓库的唯一快速交接入口，记录当前已核验的 `v1.3.0` 代码基线、安全边界与一键验收命令。

## 1. 一句话定位

面向科研与申报书配图的本地桌面 + 手机 PWA 伴侣协同绘图软件：把 32 种科研形状、离线纯矢量 LaTeX 公式、重合选层与小板块打散零件、手机双指缩放与长按选层、扫码安全配对的免 API 本机 Antigravity 实时共绘，以及 600 DPI 彩灰稿与原生 PPTX 导出收进同一套工作台。

## 2. 当前实测基线（`v1.3.0` 已核验）

| 维度 | 现行真实状态 | 核验来源 |
| --- | --- | --- |
| **当前版本** | `v1.3.0` | `GET /api/health` |
| **后端模块（9 个）** | `storage_guard.py`、`mobile_pairing.py`（纯 Python ISO/IEC 18004 二维码 + 6 位口令限流配对）、`math_renderer.py`、`learning_memory.py`、`scene_engine.py`、`server.py`、`publisher.py`、`studio_tools.py`、`mcp_server.py`（全部 <= 850 行，0 静默吞错） | `scripts/preflight.py` Layer 1–2 |
| **前端与 PWA（13 模块 + 清单/图标）** | `index.html`、`styles.css`（6 层 `@layer`、0 `!important`、0 裸 `z-index`）、`manifest.webmanifest`、`sw.js`、`icon.svg`/`icon-192.png`/`icon-512.png` + `js/` 下 13 个 ES 模块（新增 `mobile-ui.js` 与 `touch-gestures.js`，全部 <= 600 行） | `scripts/preflight.py` Layer 1–4 |
| **手机伴侣能力** | 可添加到主屏幕的 PWA、底部 6 键拇指工具栏、可收折属性抽屉、双指捏合缩放/平移、长按 0.45 秒弹出重合选层菜单、加大透明触控拖拽手柄、桌面扫码弹窗 + 6 位配对码解锁手机端 AI 与瞬时优化 | `scripts/preflight.py --negative-probes` |
| **安全边界** | 默认仅监听 `127.0.0.1`；`--lan` 模式按两级鉴权：OS 级路由（切换工程、打开目录、关机、读取/刷新口令）永久仅限本机回环（`ERR_NON_LOOPBACK`）；AI 路由在局域网必须持有扫码或限流 6 位码换取的 `HttpOnly; SameSite=Lax` Cookie（未配对返回 `ERR_PAIR_REQUIRED`），刷新口令立即吊销全部已连手机 | `scripts/preflight.py` Layer 5（含实时 `--lan` 边界测试） |
| **文案与视觉** | `human-voice` 扫描 0 命中；桌面二维码弹窗、1440×900、1024×768、手机 390×844（主画布、展开抽屉、32 形状底栏、双指缩放+长按菜单、AI 抽屉）及 600 DPI 彩稿已逐张高分辨率人工审图 | `scan_ai_slop.py` + 高分辨率审图 |

## 3. 核心目录结构

- `app/`：`server.py`、`mobile_pairing.py`、`scene_engine.py`、`storage_guard.py`、`math_renderer.py`、`learning_memory.py`、`publisher.py`、`studio_tools.py`、`mcp_server.py`。
- `app/web/`：`index.html`、`styles.css`、`manifest.webmanifest`、`sw.js`、`icon*.svg/png` 与 `js/` 下 13 个模块化源码。
- `scripts/preflight.py`：一键门禁脚本，涵盖仓库卫生、AST、路由与错误码契约、CSS 闸门、安全与 `--lan` 配对单测/联测、三视口 `U1`–`U12` + 移动端触控手势 Playwright 探针与 5 项负向探针。
- `docs/DEFECT_LEDGER.md`：全量体检与修复台账（`BUG-001`–`BUG-015` 全关闭）。

## 4. 常用命令

```bash
# 启动本机安全模式桌面窗口（默认仅 127.0.0.1）
python app/server.py --port 8788

# 启动手机伴侣同连模式（打印终端二维码 + 6 位配对码）
python app/server.py --port 8788 --lan

# 开发内环极速门禁
python scripts/preflight.py --fast

# 完整验收门禁 + 三视口/移动端触控实拍探针 + 5 项负向探针
python scripts/preflight.py --negative-probes
```

## 5. 剩余需人工真机确认的项

- 在实体手机（iOS Safari / Android Chrome）连接同一 Wi-Fi 后扫描桌面二维码，实测“添加到主屏幕”、手指捏合缩放阻尼与长按 0.45 秒震动反馈（当前双指缩放、长按选层、二维码解码与 `--lan` 鉴权均已在仿真浏览器与 OpenCV 解码器中实测通过）。
- 手机连上后在 AI 抽屉发送一条复杂自然语言指令，实测本机 `agy.exe` 完整改图往返体验。
