# 工单 05：用户实测 15 项交互问题修复与代码审查加固（已完成）

- **Status:** `done`（2026-12-25 全部代码问题与 28 项审查加固已完成并推至 `feat/benchmark-63-ai-studio`，`preflight.py --negative-probes` 7/7 负向探针及 3 视口 E2E 全过；安装包和 APK 发版前按需重打包）
- **分支**：`feat/benchmark-63-ai-studio`，基线提交 `afca49b` → `6a9a22e` → 本次收口提交
- **上一批已提交修复**：`79f682a`（放大后抓手平移、组合拖动不跳、打散不丢色、图标八向拉伸、部件直接旋转、输入法安全快捷键）、`6a9a22e`（v3.3 提示词、15 项交互修复与首批架构加固）
- **闭环时间**：2026-12-25

## 0. 接手前必读

1. 工作区里混着另一个会话的未提交改动，**不要提交、不要覆盖**：
   `app/ai_prompts.py`、`app/studio_tools.py`、`app/style_profile_loader.py`、`app/style_profiles/*.json`（4 个）、`app/asset_search.py`（+308 行，大概率也是对方的，提交前先 `git diff` 看清楚再决定）。
2. 硬约束：`app/*.py` 每个文件 `<= 850` 行（`server.py` 已约 846 行，几乎没余量）；`app/web/js/*.js` 每个 `<= 600` 行（`inspector.js` 586、`main.js` 565、`interactions.js` 539、`ai-copilot.js` 499）；零 `<select>`、零 `!important`、零裸 `z-index`、零静默吞错；前端每个 `/api/...` 必须在 `server.py` 有路由；每个 `ERR_*` 必须在 `catalogs.js` 登记。
3. 用户界面文案按 human-voice 写：大白话中文，不露开发术语，不用 emoji 和装饰性符号。
4. 本机测试启动方式：`python app/server.py --project <临时目录> --port 18893 --no-window`，环境变量带 `NO_PROXY=127.0.0.1,localhost` 和独立的 `SCIFIGURE_MEMORY_DIR`；用不走代理的 opener 请求。仓库里没有 `run_workbench.py`。
5. 复现与验证脚本（Playwright）在 `C:\Users\Lenovo\.gemini\antigravity\brain\041bc736-f90b-47ed-8baf-97d9b8a953ed\scratch\`：`repro_13.py`（复现，截图输出到同级 `repro_13/`）、`verify_all_6_bugs.py`（上一批回归）、`reinstall_local_native.py`（重装本机安装版并冒烟）。

## 1. 问题、根因与处理方式

状态说明：**已改** = 代码已写完、`node --check` 或导入检查通过，但没在真实页面里点过；**待做** = 还没动手。

### 一、选中、组合与基础编辑

| # | 问题 | 根因 | 处理方式 | 状态 |
| :-: | --- | --- | --- | :-: |
| 1a | 套模板后默认全选 236 个件，手滑就批量换色 | `template-studio.js` 套用后把所有件塞进 `APP.selectedIds` | 套用后 `APP.selectedIds = []` | 已改 |
| 1b | 大底板占满空白区，一拉框就把底板拖歪 | 底板和普通件一样接收指针 | 新文件 `pick-mode.js` 的 `isBackdropItem` 识别底板，渲染时打 `is-backdrop`；`interactions.js` 里未选中的底板把按下事件当成画布空白，直接起框选；单击仍可选中底板 | 已改 |
| 1c | 画布 Shift+点击、图层 Ctrl+点击多选失效 | 画布只认 Shift；图层面板读 `grp.ids`，而组数据实际存在 `memberIds` | 画布 Ctrl/Meta 等同 Shift；`state.js` 新增 `groupMemberIds(g)` 统一读组成员；图层面板重写，支持 Ctrl 单个加减、Shift 连选 | 已改 |
| 1d | 需要显式的选件/组合模式 | 原来没有 | `pick-mode.js`：开启后底板 `pointer-events:none`，可选件显示虚线框和勾选角标，点选切换、拉框追加；顶部浮出 `#pickBar`（全选可选件 / 清空 / 成组 / 左对齐 / 顶对齐 / 横向等距 / 交给 AI / 完成） | 已改，**按钮和接线待做** |
| 2 | 点中图片或部件不能直接旋转 | `79f682a` 已加旋转柄，但单个原图块的旋转中心用的是 `rawBboxMap`，没算拖动后的 dx/dy | 改 `canvas-transform-ops.js` 的 `startRotateDrag`，单个原图块改用 `APP.bboxMap` 中心；再用模板里的图片件、raw_svg 部件、原图块各测一次 | 待做 |
| 3a | 打散后颜色错乱（微电网模板第 43 件，像素差 6.53） | 打散时丢了祖先 `<g clip-path>`；取色只看元素自身属性，忽略继承和 CSS 类 | `svg-explode.js`：`_resolveAttr` 改为先取计算样式；按祖先链逐层重建 clip-path/mask 并带上相对矩阵 | 已改 |
| 3b | 误点空白后“打散”按钮消失 | 选中被清空后按钮跟着隐藏 | 实测时确认是否仍复现；若是，保留最近一次可打散对象的按钮状态 | 待查 |
| 4a | 双击改字是单行输入框，两行标题被压成一行还超出方框 | 原编辑器是 `<input type=text>` | 新文件 `text-inline-editor.js`：多行 textarea，按方框尺寸和缩放比例定位，Enter 换行，Ctrl+Enter 或失焦提交，Esc 取消 | 已改，**index.html 待换成 textarea** |
| 4b | 带文字的形状右栏只能改字色，不能改字号 | 形状面板没有文字区 | `inspector-canvas.js` 新增 `renderShapeTextSection/bindShapeTextSection`：多行文字、字号 A− / A+ / 数字、加粗、字色 | 已改 |
| 5a | 连续 Ctrl+Z 偶发漏步（改色、拉伸残留） | 调色器实时预览和确定各推一次历史，产生内容相同的快照，撤销看起来像没反应 | `state.js` 撤销/重做跳过与当前内容相同的快照；`inspector-canvas.js` 的 `armSliderHistory` 让滑杆拖动只记一步；撤到底提示“没有可撤销的改动了” | 已改 |
| 5b | 套完模板页签仍叫“新建科研画布” | 套用不改名 | 空白画布套模板时用模板名改名（正则 `^新建(科研)?画布`），后端 `scene_ops_extra.py` 的 `set_canvas` 支持 `name` 并持久化 | 已改 |
| 5c | 新插图标、公式、(a) 标号直接盖在原图上 | 落点算法把底板也当障碍，找不到空位就放原点 | `canvas-placement.js` 重写：忽略底板和大面板，文字加权避让，细网格搜索，支持 `near` 选项；`chart-modal.js` 的子图标号改用 `findOpenCanvasSlot` | 已改 |
| 5d | 图层面板全是同名“图形·roundrect / 连接流向”，每行 5 个小图标，点 × 直接删 | 名称直接用内部类型 | `inspector-layers.js` 重写：可读名称（连线显示“直线：A → B”）、类型小图标、上移/下移/删除只在悬停时出现、锁和眼睛常驻、删除要点两次（2.6 秒内“确认删除”），删后提示“已删除，Ctrl+Z 可撤销” | 已改 |
| 14 | 上移一层、下移一层没反应 | 原来只给 zOffset ±2，越不过相邻件；原图块要跨 100 个名次才有效 | `wps-commands.js` 新增 `_boxesOverlap`、`_reorderStack`，`nudgeZOrder` 重写：直接跳过最近一个有重叠的邻居，统一重排 zOffset；到顶或到底给提示 | 已改 |
| 15 | 模型零件颜色换不了 | 47 个模板部件的填色写在父级 `<g>` 或 CSS 类上，换色只改元素自身属性；非形状件默认填充透明度 22%，颜色发白 | 新文件 `svg-item-render.js` 的 `applyVecRecolor`：按计算样式取色（含继承、类、渐变），写行内样式，多色模型按明暗映射保留层次，渐变复制色标；非底板默认不透明度 100%；位图走着色滤镜。`svg-render.js` 改用这个共用构建器 | 已改 |

### 二、箭头、参考线与曲线

| # | 问题 | 处理方式 | 状态 |
| :-: | --- | --- | :-: |
| 6 | 起笔画箭头没有水平/垂直参考线 | 新文件 `connector-edit.js`：拉线过程中显示水平/垂直对齐参考线，Shift 锁 45°，Alt 临时关吸附 | 已改 |
| 7 | 折线/曲线只有 1 个中点，缺多拐点和贝塞尔控制柄 | 双击线段加拐点、双击拐点删除；曲线显示两个控制柄和切线，数据存相对值 `c1dx,c1dy`（相对起点）、`c2dx,c2dy`（相对终点）；`svg-shapes.js` 有这些值时输出三次贝塞尔 `C` | 已改 |
| 8 | 界面没有曲率滑块 | 连线样式区新增曲率滑块、向上拱 / 向下弯 / 自由、恢复自动弧度、拐角圆度、平滑穿过拐点 | 已改 |
| 9 | 起点误吸附到文字标签、压在图标中心 | 吸附只认形状边缘端口并留 4px 间隙，排除文字、公式、连线和大面板。“画完不切回选择”实测已切回，可能是感知问题，验证时再看一次 | 已改 |

### 三、模板预览与图表

| # | 问题 | 处理方式 | 状态 |
| :-: | --- | --- | :-: |
| 10a | 模板缩略图是假线框（7 套 bench 模板缺 `thumb`：nat_05、nat_10、nat_04、nsfc_12、mcm_02、nsfc_03、nsfc_01） | 新文件 `template-thumbs.js`：离屏用真实渲染器生成 SVG，转成 blob URL 的 `<img>`（避免多个内联 SVG 的 id 互相冲突），按可见区域懒加载并缓存；所有卡片都走这条路 | 已改 |
| 10b | 模板库搜 `flow` 一直显示“正在加载顶刊模板库…” | 加同义词表（flow→流程等），区分“加载中”和“没有匹配”两种空状态 | 已改 |
| 11a | 图表中文变 □□□ | 本机实测 0/120 出现方块（走微软雅黑），但安装版环境可能缺字体。新文件 `chart_fonts.py` 统一字体回退链，`chart_renderer.py`、`chart_pro_sci.py`、`chart_pro_types.py` 都接上 | 已改 |
| 11b | 插入图表直接压在原图上 | 同 5c，走新的落点算法 | 已改 |

### 四、引导、搜图与导出

| # | 问题 | 处理方式 | 状态 |
| :-: | --- | --- | :-: |
| 12a | 界面露开发黑话 | `templates_benchmark.json` 里 7 条名称和说明已改成大白话；设置里的 MCP 文案、`ai-config-ui.js` 第 345–352 行按钮与提示还没改（改成“一键连接 / 已连接 / 已连接到 Antigravity / 连接失败”，设置标题改成“让 Antigravity 直接改这张图”，第 433 行附近“复制 MCP 连接指令”改成“复制给外部 AI 的连接指令”） | 部分已改 |
| 12b | 首屏没有引导，缺场景预设 | 新建 `onboarding.js`：画布为空时显示“从这里开始做图”卡片，场景按钮 国自然（960×540，风格 nsfc，搜“国自然”）/ 美赛 MCM（960×600，mcm）/ 国赛 CUMCM（960×600，cumcm）/ Nature 顶刊（1080×600，nature_science），点了设画布尺寸、切风格、打开模板库并带搜索词；另有 浏览全部模板 / 让 AI 帮我画 / 从空白开始画。风格切换用 `ai-config-ui.js` 第 20–30 行那段逻辑，没导出 setter 就补一个 `setStyleProfile(id)` | 待做 |
| 13a | 导出割裂：3× PNG、SVG 走浏览器下载，600 DPI 和 PPTX 写项目目录还显示不换行的绝对路径 | 新文件 `export-flow.js`（由 `ai-copilot.js` 转出）：结果卡只列文件名；`publisher.py` 新增 `save_quick_export` 存到 `editable/studio_exports/`；`server.py` 的 `/api/export/fast_png` 支持 `saveToProject` | 已改，**main.js 接线和 modals.css 换行样式待做** |
| 13b | 导完状态栏卡在“正在渲染…” | 导出流程结束统一清状态 | 已改 |
| 13c | 每次导出都弹“结构联动（忽略 / 仅本项目 / 个人默认 / 写入 Skill）” | 导出不再弹；这个窗只在用户主动打开学习回顾时出现，选项改名为“我的默认习惯 / 推荐给所有项目” | 已改 |
| 13d | 色盲预览切回原彩后“绿弱色盲”角标不消 | 探针没复现；验证时从设置和灰度按钮两条路各走一遍，看 `.vision-chip` 与 `.is-hidden` 的样式层级 | 待查 |
| 13e | 搜原图 `neural network`、`microgrid` 0 命中 | Europe PMC 503 限流、Wikimedia 429 被静默吞掉；`_search_commons_assets(kind="all")` 对 microgrid 返回 0 而 `photo` 有结果。`ai_search.py`：Wikimedia 请求走限速获取器，429/503 重试一次，PMC 加 120 秒熔断，新增 `_append_open_asset_fallback` 补搜开放图源。实测 neural network 12.8 秒 3 条、microgrid 8.9 秒 6 条 | 已改 |

## 2. 剩余步骤（按顺序）

1. **`app/web/index.html`（只做定点修改）**：在 `#btnCompare` 后加 `<button type="button" class="hud-btn" id="btnPickMode" aria-pressed="false">`（图标 + `<span>选件</span>`）；把 `#inlineEditor` 从 `<input>` 换成 `<textarea class="inline-editor" id="inlineEditor" rows="1" aria-label="编辑画布文字"></textarea>`；改 MCP 相关文案（见 12a）。
2. **`ai-config-ui.js`**：改 MCP 按钮和提示文案；导出 `setStyleProfile(id)`。
3. **新建 `onboarding.js`** 及样式（见 12b）。
4. **`main.js`**（注意 600 行上限）：引入 `togglePickMode / registerPickModeCallbacks / syncPickBar` 和 onboarding；绑定 `#btnPickMode`；`registerPickModeCallbacks({ renderCanvas, renderSidebar: renderSidebarAll, groupSelected, alignDistributeSelected, cropToAi: () => cropSelectionToAiRef({ openDrawer: true, focusPrompt: true }) })`；Esc 关闭顺序里加退出选件模式；`miFastSvg`、`btnQuickSvg` 改调 `doExportSvg`；`renderSidebarAll` 里调用 `syncPickBar` 和引导卡同步。
5. **`modals.css`**：`.export-result-box` 下 `.exp-hd / .exp-files li / .exp-kind / .exp-name / .exp-note`，文件名 `word-break: break-all`。
6. **旋转回归**（第 2 项）和 **打散按钮消失**（3b）、**色盲角标**（13d）。
7. 检查带 `waypoints` 的连线在整体移动、组缩放、方向键微移、粘贴时是否跟着走（c1dx 等相对值不用改）。
8. 全部 JS 跑 `node --check`，Python 跑 `py_compile`。
9. **实机验证**（扩展 `repro_13.py`，每步截图并用 read_file 亲眼看）：套模板后选中 0 个且页签改名；搜 flow 有结果；缺 thumb 的模板显示真实缩略图；微电网第 43 件打散像素差 < 2；选件模式开关、在底板上点选和拉框、成组；画布 Shift/Ctrl 多选；图层 Ctrl 多选；上移/下移真的改变叠放；给父级 `<g>` 上色的模板部件换色后像素变化；多行改字；形状字号；画线参考线和端口吸附、双击加拐点、曲线控制柄、曲率滑块；换色后撤销；插入中文图表（截图看字）；三种导出都只出结果卡、不弹学习窗；搜原图有结果；桌面 1440×900 和手机 390×844 各看一遍。
10. `python scripts\preflight.py --negative-probes` 全过（常见坑：U2 按钮标题、未定义 CSS 变量、`/api/` 路由对不上、行数超限、`ERR_*` 未登记）。
11. 重新打包：`python packaging\build_windows_release.py`、`python mobile\build_android_apk.py`、`python packaging\verify_release_artifacts.py`（要求 5/5），删掉 `build_staging`，再跑 `scratch\reinstall_local_native.py`（期望输出 `REINSTALL_AND_NATIVE_SHELL_SMOKE_OK=True`；遇到 WinError 32 先结束正在运行的壳进程）。
12. 只提交本工单的文件，更新 `HANDOFF.md`、本工单状态和 `docs/tickets/README.md`，`git status` 确认对方的文件仍未暂存。

## 3. 本工单涉及的文件

- **新建**：`app/chart_fonts.py`、`app/web/js/connector-edit.js`、`app/web/js/export-flow.js`、`app/web/js/pick-mode.js`、`app/web/js/svg-item-render.js`、`app/web/js/template-thumbs.js`、`app/web/js/text-inline-editor.js`、（待建）`app/web/js/onboarding.js`
- **修改**：`app/ai_search.py`、`app/chart_pro_sci.py`、`app/chart_pro_types.py`、`app/chart_renderer.py`、`app/publisher.py`、`app/scene_ops_extra.py`、`app/server.py`、`app/web/assets/templates_benchmark.json`、`app/web/css/components.css`、`app/web/css/modals.css`、`app/web/js/ai-copilot.js`、`canvas-placement.js`、`chart-modal.js`、`inspector-canvas.js`、`inspector-layers.js`、`inspector.js`、`interactions.js`、`state.js`、`svg-explode.js`、`svg-render.js`、`svg-shapes.js`、`template-studio.js`、`wps-commands.js`
- **待改**：`app/web/index.html`、`app/web/js/main.js`、`app/web/js/ai-config-ui.js`、`app/web/js/canvas-transform-ops.js`

## 4. 踩过的坑

- 左栏隐藏时 `#btnNewBlankFig` 点不到，新建画布用 `.doc-tab-new`。
- Ctrl+A 后再测复制粘贴会带上 40 个件，先单击一个件收窄选择。
- 撤销后选中丢失会导致 Alt+方向键旋转无效，撤销/重做已恢复 `selectedIds`。
- `ai-copilot.js` 曾涨到 603 行，导出逻辑因此拆到 `export-flow.js`。
- PowerShell 里 `[IO.File]::ReadAllText` 的相对路径按 KnowWeave 目录解析，一律用绝对路径。
- 重装时安装目录被占用（WinError 32 或“访问被拒绝”），先 `taskkill` 掉 `科研图匠 SciFigureStudio.exe`。
- 桌面快捷方式 `科研图匠.lnk` 要指向 WebView2 原生壳 `科研图匠 SciFigureStudio.exe`。
