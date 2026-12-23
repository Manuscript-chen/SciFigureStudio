# 工单 02：全小窗口精修（`U13`）、自定义控件与四分组设置窗（`U14`）

- **Status:** `ready`
- **关联决策**：`docs/adr/0001-v4-canvas-first-studio-and-subwindows.md`

## 写入范围
- `app/web/js/ui-dropdown.js`（新增，取代全部原生 `<select>`）
- `app/web/js/chart-sheet.js`（新增，交互式单元格表格编辑器与 CSV 双向同步）
- `app/web/js/chart-modal.js`、`app/web/js/math-modal.js`、`app/web/js/icon-library.js`、`app/web/js/template-studio.js`、`app/web/js/textbox-wordart.js`、`app/web/js/inspector.js`、`app/web/js/interactions.js`

## 验收标准
1. 形状与智能图形浮层支持即时搜索、分类筛选与清晰带标签图块，底部零裁切。
2. 文本框与学术标题浮层支持画布直接拖拽绘制自定义文本框，底部所有卡片完整可见无截断。
3. 图标与科研插图库、模板库、图表库与公式窗均消除原生 `<select>` 与原生蓝勾选框，滚动底缘留足内边距。
4. 图表窗新增可视化单元格编辑器（增删行列与即时刷新 SVG），保留全部 38 类图表与智能推荐。
5. 设置弹窗拆分为 4 组左导航标签页，全部自定义开关即改即存，高危还原独立隔离且对比度 `>= 6:1`。
