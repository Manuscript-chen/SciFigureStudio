# 项目缺陷与复发问题台账（Defect Ledger）

> 维护规则：
> 1. 连续编号（`BUG-001` 起），永不复用旧编号；
> 2. 同根因复发必须合并原条目并将复发次数加 1；
> 3. 关闭为“已修复”须附代码路径、自动化门禁与实拍核验证据。

## 统计总览

| 总条目 | 已修复 | 部分修复 | 未修复 | 复发 >= 2 次（已升级门禁 / 总数） |
| :-: | :-: | :-: | :-: | :-: |
| 20 | 20 | 0 | 0 | 0 / 0 |

## 问题明细

| 编号 | 模块 | 级别 | 复发次数 | 现象与复现证据 | 根因 | 修复与验证证据 | 门禁升级（层级 + 负向探针） | 状态 |
| --- | --- | :-: | :-: | --- | --- | --- | --- | :-: |
| `BUG-001` | 仓库工程基线 | P1 | 1 | 缺少 `.git`、`.gitignore`、`AGENTS.md`、`HANDOFF.md` 与 `scripts/preflight.py`，`.app_profile` 缓存未隔离 | 首版原型直出未建 Day-1 floor | 已建 `.git`、`.gitignore`、`AGENTS.md`、`HANDOFF.md` 与 `scripts/preflight.py`；`git status` 零缓存泄漏 | 静态门禁 Layer 1 校验 `.gitignore` 必备项 | 已修复 |
| `BUG-002` | `app/server.py` | P0 | 1 | 默认绑定 `0.0.0.0` 且未校验 `Host`/`Origin`/来源，局域网设备可直接触发 `/api/ai/run` 与 `/api/open-folder` | 原型阶段直绑全网卡 | `app/server.py` 与 `app/storage_guard.py` 默认仅绑 `127.0.0.1`（`--lan` 显式开启），校验 `Host`/`Origin`，敏感路由永久回环拦截（`ERR_NON_LOOPBACK`） | `preflight.py` Layer 5 实时 HTTP 安全测试通过 | 已修复 |
| `BUG-003` | `app/scene_engine.py` | P0 | 1 | `swap_asset` 与目录接口缺少敏感路径硬墙，直接 `write_text` 存在断电写坏风险 | 缺少独立安全与原子持久化层 | 抽出 `app/storage_guard.py` 统一拦截 `.env*`/`.git`/`.ssh`/符号链接/`..`/Windows 保留名/NTFS ADS，并改为 `.tmp + os.replace` 原子写盘 | Layer 5 路径硬墙 9 组样本 + 负向探针 #4 已验 | 已修复 |
| `BUG-004` | `app/server.py` / `scene_engine.py` / 前端 | P1 | 1 | 存在裸 `except Exception: pass` 与 `.catch(() => {})`；缺少 `/api/health`、`ERR_*` 契约与 AI 取消/超时 | 原型容错写法遗留 | 全量替换显式异常与日志，新增 `/api/health`、`/api/ai/cancel`、`--print-timeout 180`、18 项 `ERR_*` 映射表 | AST 吞错扫描 + `ERR_*` 契约 + 负向探针 #1/#5 已验 | 已修复 |
| `BUG-005` | `app/web/app.js` / `scene_engine.py` | P1 | 1 | 2,380 行前端单文件与 916 行场景模块过胖，缺少 `_seq` 异步竞态保护、统一 `Esc` 栈与资源卸载 | 功能持续叠加未拆模块 | 后端拆出 `app/storage_guard.py` 与 `app/learning_memory.py`；前端拆为 `app/web/js/` 下 9 个独立模块（删除旧 `app.js`），补全 `_seq`、`Esc` 栈与 `beforeunload` 清理 | Layer 1 行数上限闸门（后端 <=850、前端 <=600）+ 路由契约 + 负向探针 #3 已验 | 已修复 |
| `BUG-006` | `app/web/styles.css` | P1 | 1 | 无 `@layer` 分层、含 `!important` 与裸 `z-index`，AI 抽屉动画改 `grid-template-columns` 触发重排，弹层关闭无对称退出 | 样式与动效未统一收口 | 重构为 6 层 `@layer` + `--z-*` 令牌 + 零 `!important` + GPU `transform/opacity` 滑出抽屉与对称开关动效，支持 `prefers-reduced-motion` 与 `?motion_slow=N` | Layer 4 CSS 静态闸门 + 负向探针 #2 + 6 连点防卡死实测通过 | 已修复 |
| `BUG-007` | `app/web/index.html` / `js/inspector.js` | P2 | 1 | `U2`/`U3`/`U4` 缺陷：文字按钮叠加原生 `title`、残留原生选色框与原生下拉框、静态 `▾` 不旋转 | 控件细节未逐项过探针 | 移除带字按钮原生 `title`；定制 `.color-dot-wrap`（单行 11 色）与 `appearance: none` 箭头下拉框；替换为 `aria-expanded` 驱动 180° 旋转 SVG 箭头 | Layer 6 `U2`/`U3`/`U4` 自动化探针 + 实拍图核验通过 | 已修复 |
| `BUG-008` | `app/web/index.html` / `js/ai-copilot.js` | P1 | 1 | `U6`/`Q3` 缺陷：横幅直露 `agy.exe`、残留过期“紫色 AI 圈选区”文案，看不到发给 AI 的真实上下文 | 主题改色和文案未统一收口 | 改为自然中文提示，新增 `/api/ai/preview` 与可折叠“查看发给 AI 的完整指令与记忆”；`human-voice` 扫描 14 文件 0 命中 | Layer 6 `U6` + `Q3` 预览探针 + `scan_ai_slop.py` 0 命中 | 已修复 |
| `BUG-009` | `app/web/js/interactions.js` / `styles.css` | P1 | 1 | `U7`/`U8` 缺陷：行内改字与搜索框未拦中文输入法 `compositionstart/end` 回车选词；页签字重切换易微抖 | 缺少 IME 组合守卫与固定字重 | `bindImeGuard` 拦截组合态回车；`.side-tab` 固定字重，实测页签点击偏移 `0.0px` | Layer 6 `U7`/`U8` 组合态回车与偏移探针通过 | 已修复 |
| `BUG-010` | `app/web/styles.css` | P2 | 1 | `U9` 缺陷：桌面 `:hover` 未隔离触控粘滞态，手机端输入框 `< 16px` 易自动放大 | 移动端触控规则未独立 | 桌面 `:hover` 包入 `@media (hover: hover) and (pointer: fine)`；移动端输入框与下拉框字号设为 `16px`、多行框高 `86px` | Layer 4 CSS 规则检查 + Layer 6 390×844 深色模式探针与实拍通过 | 已修复 |
| `BUG-011` | `app/web/styles.css` | P1 | 1 | 首次高分辨率审图发现闲置态 `AI 助手` 冒出 `0` 徽标且 `停止 AI` 按钮可见 | `.is-hidden` 放在 `@layer base`，被 `@layer components` 的 `display: inline-flex` 覆盖 | 新增末位 `@layer utilities` 承接 `.is-hidden`，不借助 `!important` 根除层叠覆盖；v2 实拍确认闲置态清爽无误 | Layer 6 补入闲置态 `#topAiBadge`/`#btnCancelAi` `display: none` 永久断言 | 已修复 |
| `BUG-012` | `app/web/styles.css` / `js/svg-render.js` | P1 | 1 | 首次 `1024×768` 实拍发现右侧 `AI 助手`/`导出` 与画布右边缘被裁切；部分块状态导致 `<rect rx="undefined">` 控制台报错 | 中宽屏工具栏未折叠低频按钮；`bc.rx !== null` 未排除 `undefined` | 新增 `max-width: 1240px` 中宽断点与 `.tb-hide-md`，`svg-render.js` 全量改为 `!= null` 与 `Number.isFinite` 保护；v2 实拍 0 裁切、0 控制台报错 | Layer 6 补入 `1024×768` 右边界 `<= 1024.5` 与零控制台报错永久断言 | 已修复 |
| `BUG-013` | `app/math_renderer.py` / `js/svg-render.js` | P0 | 1 | 插入矢量数学公式或矢量换图后导 600 DPI PNG 触发 Playwright `locator("svg") strict mode violation` 导出失败 | 嵌套 `<svg>` 被写入主画布内部，导致整图导出定位到 2 个 `<svg>` 节点且内联 `<style>` 污染全局样式 | 架构级消除嵌套 `<svg>`：公式与矢量换图改为纯 `<g transform="...">` 嵌入并剥离全局 `<style>`，主 `<svg>` 统一补 `xmlns:xlink`；真实导出 600 DPI PNG 与原生 PPTX（0 错）均已肉眼核验通过 | Layer 6 补入插入公式+打散零件后再导 600 DPI 与 PPTX 的永久端到端验收 | 已修复 |
| `BUG-014` | `app/web/styles.css` / `js/context-menu.js` | P2 | 1 | 组内子图层存在单侧色边条；右键选层菜单弹出时背后仍叠显示悬浮快捷条与悬停标签 | 样式沿用左边框标记；打开右键菜单未隐藏浮层 | 子图层改用缩进+浅底色；`openContextMenu` 自动隐藏 `#floatBar` 与 `#hoverTag`，审图干净无叠影 | Impeccable 钩子 0 告警 + `desktop_1440_ctx_menu.png` 实拍核验 | 已修复 |
| `BUG-015` | `app/web/js/mobile-ui.js` / `context-menu.js` | P2 | 1 | `v1.3.0` 手机伴侣版首次高分辨率审图发现底部属性抽屉展开后顶条仍提示“上拉属性”，且手机长按菜单仍显示桌面快捷键 `(Ctrl+D)` | `setMobileSheetOpen` 切换后未刷新顶条文案；右键菜单未区分窄屏触控文案 | 在 `setMobileSheetOpen` 内同步调用 `updateMobileSelectionBar`，并在 `<= 820px` 精简桌面快捷键后缀 | Layer 6 补齐移动端底栏、可收折抽屉、双指捏合缩放、450ms 长按选层与 `--lan` 配对鉴权永久门禁 | 已修复 |
| `BUG-016` | `app/web/styles.css` / `js/catalogs.js` | P2 | 1 | `v1.4.0` 首次审图发现 390px 手机端图表弹窗底部长提示语挤压右侧“插入画布”按钮，且 6 分类形状标签在桌面端折行不对称 | `.modal-ft` 窄屏未隐藏辅助提示语；4 字分类名在 300px 浮层内换行 | 窄屏隐藏 `.modal-ft > .sec-sub` 并右对齐按钮防挤压；6 分类统一为 2 字短标签单行对称排布 | Layer 6 补齐 60 形状图标、`/api/chart/render`、桌面与手机图表弹窗及含图表的 600 DPI/PPTX 导出永久门禁 | 已修复 |
| `BUG-017` | `app/web/js/color-studio.js` / `styles.css` | P1 | 1 | `v1.5.0` 首次高分辨率审图发现“本图已用色”显示 0 色、桌面顶栏误显移动端“适配”按钮、手机端顶栏下方留出 48px 空白带 | `for (const attr of ("fill","stroke"))` 误用逗号表达式；`.tb-only-m` 所在层低于 `.tb-btn`；移动端 `.wps-ribbon` 未清零 `min-height` | 改为数组 `["fill","stroke"]` 正常提取本图色；`.tb-btn.tb-only-m` 同层隐藏；移动端清零 `.wps-ribbon` `min-height` 并补全留白 | Layer 6 补入 `.doc-sw >= 3`、桌面端 `#btnMobileFit` 隐藏、90 形状、WPS 矩阵公式与色盲仿真永久断言 | 已修复 |
| `BUG-018` | `app/web/js/wps-ribbon.js` / `index.html` | P1 | 1 | `v1.6.0` 首次真实 WPS 演示改版审图发现：功能区字体下拉框为空白、左侧非激活图稿缩略图为空白且计数显示 0 项、`A+`/`A−` 按钮触发 U2 重复原生提示 | 字体默认值 `"sans"` 未匹配 `FONT_FAMILIES[0].id`；缩略图读取了不存在的 `fig.items` 而非 `fig.blocks` 与 `blk.svg`；带双字文本按钮误加 `title` | 改用 `FONT_FAMILIES[0].id` 与原图块字段 `bc.boldToggle`/`fontDelta`/`whiteHalo`；缩略图改读 `fig.blocks` 与 `blk.svg` 实时渲染全彩微缩预览；移除 `A+`/`A−` 冗余 `title` | Layer 6 补入 `#ribFontFamily` 非空值、左侧图稿栏无 `0项`、标签栏与最右快捷条永久断言 | 已修复 |
| `BUG-019` | `app/web/styles.css` / `js/textbox-wordart.js` / `js/interactions.js` / `js/wps-commands.js` | P1 | 1 | `v2.0.0` 首轮回归实测中，390×844 手机端点击 `#btnToggleAiDrawer` 被功能区 `.rib-pal-pill` 拦截；部分新增文本框、模板与打散文字混用 `width`/`w` 或沿用旧基线锚点 | 手机断点内 `.studio-ribbon .rib-panel { display: block }` 将设计栏色卡按钮放到了顶栏上方；新建与打散文字未统一采用顶左坐标及 `w`/`h` 键 | 手机断点仅保留 `[data-rpanel="insert"]` 零高承载底栏弹层并隐藏全部桌面功能区按钮；统一文本框、艺术字、智能图形、模板、打散文字及缩放手柄使用 `w`/`h` 与顶左坐标系 | Layer 6 补入移动端桌面功能区零泄漏断言与 `同型互换` 面板实拍验证 | 已修复 |
| `BUG-020` | 整体视觉审美 / 模板库 / 图标与素材库 | P1 | 1 | `v2.0.0` 交付审图被用户明确指出界面蓝框套娃过多、模板仅为简陋彩块框、图标粗糙且包含大量无用剪贴画与土味渐变艺术字 | 未先建立克制的中性设计令牌与真实开源素材管线，直接手写低质量路径与色块缩略图 | 全面切换为对标 Figma/Keynote 的极简中性工作台（`PRODUCT.md`/`DESIGN.md` + `#18181B` 深墨单点强调 + 紧凑纸底片与 5 色条顶刊色板）；离线引入 211 枚 MIT Lucide 与 40 幅去嵌套 Bioicons 顶刊彩色科研插图；以 10 套 15–32 组件顶刊模板（真图 WYSIWYG 缩略图）替换简陋色块；剔除无用剪贴画并重构 12 款学术标题与指标徽章 | Layer 6 新增 Lucide/Bioicons 彩色插图真插入 + 10 套顶刊模板 + 含彩色插图的 600 DPI/PPTX 导出永久门禁 | 已修复 |
