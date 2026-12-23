# 科研配图人机协同工作台（SciFigureStudio）· 项目交接总览

本文件是仓库的唯一快速交接入口，记录当前已核验的 `v1.6.0` 代码基线、安全边界与一键验收命令。

## 1. 一句话定位

按 WPS 演示（WPS Presentation）真实界面结构打造的本地桌面 + 手机 PWA 伴侣科研绘图软件：顶部三层功能区（多图稿标签栏、WPS 橙红胶囊选项卡与多行图文功能区，内置开始栏实时字体字号加粗与填充轮廓）、左侧真实全彩图稿缩略图与大纲栏、带标尺居中画布、右侧可折叠对象属性面板与最右侧 38px 快捷工具条；集成全套专业色彩系统、90 种 WPS 形状与科研图标、WPS 9 分类纯矢量公式编辑器（含矩阵与分段函数）、10 类离线纯矢量图表、免 API 本机 Antigravity 实时共绘，以及 600 DPI 与原生 PPTX 导出。

## 2. 当前实测基线（`v1.6.0` 已核验）

| 维度 | 现行真实状态 | 核验来源 |
| --- | --- | --- |
| **当前版本** | `v1.6.0` | `GET /api/health` |
| **后端模块（10 个）** | `storage_guard.py`、`mobile_pairing.py`、`chart_renderer.py`、`math_renderer.py`（纯矢量矩阵、分段函数与多行公式排版器）、`learning_memory.py`、`scene_engine.py`、`server.py`、`publisher.py`、`studio_tools.py`、`mcp_server.py`（全部 <= 850 行，0 静默吞错） | `scripts/preflight.py` Layer 1–2 |
| **前端与 PWA（19 模块 + 清单与图标）** | `index.html`（WPS 演示三层顶栏 + 左缩略图栏 + 标尺画布 + 右对象属性面板 + 38px 右侧快捷条）、`styles.css`（6 层 `@layer`、WPS 橙红 `#C93B18` 品牌色 >= 5.09:1 对比度、0 `!important`、0 裸 `z-index`、0 emoji 图标）、`manifest.webmanifest`、`sw.js` + `js/` 下 19 个 ES 模块（新增 `wps-ribbon.js`，全部 <= 600 行） | `scripts/preflight.py` Layer 1–4 |
| **核心能力** | WPS 双层功能区与右侧格式栏、90 种 WPS 形状与科研图标（支持形状内双击写字与 Shift 等比）、WPS 9 分类公式编辑器（含矩阵与分段函数）、10 类离线纯矢量图表、独立填充与描边、双色多角度渐变、专业取色器与吸管、本图已用色提取与一键批量替换、黑白与三类色盲视觉预览、手机 7 键触控栏与扫码配对解锁 AI | `scripts/preflight.py --negative-probes` |
| **安全边界** | 默认仅监听 `127.0.0.1`；`--lan` 模式按两级鉴权：OS 级路由永久仅限回环；AI 路由需扫码或限流 6 位码换取的 `HttpOnly; SameSite=Lax` Cookie，刷新口令立即吊销 | `scripts/preflight.py` Layer 5 |
| **文案与视觉** | `human-voice` 扫描全仓 0 命中；桌面 1440×900、中屏 1024×768、手机 390×844、取色器弹窗、90 形状面板、WPS 矩阵公式弹窗与 600 DPI 真导出彩稿均已逐张高分辨率人工审图 | `scan_ai_slop.py` + 高分辨率审图 |

## 3. 核心目录结构

- `app/`：`server.py`、`math_renderer.py`、`chart_renderer.py`、`mobile_pairing.py`、`scene_engine.py`、`storage_guard.py`、`learning_memory.py`、`publisher.py`、`studio_tools.py`、`mcp_server.py`。
- `app/web/`：`index.html`、`styles.css`、`manifest.webmanifest`、`sw.js`、`icon*.svg/png` 与 `js/` 下 19 个模块化源码。
- `scripts/preflight.py`：一键门禁脚本，涵盖静态、安全、LAN 配对、WPS 演示三层顶栏与左缩略图栏、90 形状、矩阵公式、10 类图表、本图色提取、色盲仿真、三视口与移动端触控及 5 项负向探针。
- `docs/DEFECT_LEDGER.md`：全量缺陷与修复台账（`BUG-001`–`BUG-018` 全关闭）。

## 4. 常用命令

```bash
python app/server.py --port 8788
python app/server.py --port 8788 --lan
python scripts/preflight.py --fast
python scripts/preflight.py --negative-probes
```

## 5. 剩余需人工真机确认的项

- 实体手机扫码配对与原生系统 `EyeDropper` 跨像素吸管在真机 Windows Edge、Chrome 与手机触控屏上的实际手感。
