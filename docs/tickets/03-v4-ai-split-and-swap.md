# 工单 03：AI 双模式分屏与持久化、同型互换增强与移动伴侣端

- **Status:** `ready`
- **关联决策**：`docs/adr/0001-v4-canvas-first-studio-and-subwindows.md`

## 写入范围
- `app/web/js/ai-copilot.js`
- `app/web/js/inspector-swap.js`
- `app/web/js/svg-render.js`
- `app/web/js/mobile-ui.js`
- `app/web/sw.js`

## 验收标准
1. AI 共绘采用右侧独立分屏面板（推让画布，零遮挡图稿），支持一键切换宽屏聚焦模式并保留当前图稿实时微缩预览。
2. AI 对话记录按 `figId` 本地持久化，支持多会话切换、新建会话与清空，页面刷新后消息完整保留。
3. 同型互换空态展示清晰分类指引；对原图 SVG 文字互换为文本框或标题预设时，画布真实渲染底框填充、边框、圆角与阴影效果。
4. 移动端 `390×844` 提供自定义图稿选择器、设置、图标、模板与同型互换触控入口，所有可见输入框字号 `>= 16px`。
5. Service Worker 缓存名升至 `scifigure-shell-v400`。
