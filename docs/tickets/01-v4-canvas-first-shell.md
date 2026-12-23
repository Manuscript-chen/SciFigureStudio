# 工单 01：方向 A 画布优先外壳与分层 CSS 拆分

- **Status:** `ready`
- **关联决策**：`docs/adr/0001-v4-canvas-first-studio-and-subwindows.md`

## 写入范围
- `app/server.py`（增加安全的 `/css/` 静态路由）
- `app/web/index.html`
- `app/web/styles.css`、`app/web/css/tokens.css`、`app/web/css/layout.css`、`app/web/css/components.css`、`app/web/css/modals.css`、`app/web/css/mobile.css`
- `app/web/js/wps-ribbon.js`、`app/web/js/main.js`

## 验收标准
1. 桌面 `1440×900` 下有效画布区域占比不低于 `68%`，单行顶栏高度约 `46px`，底部悬浮工具坞单行不折行、不遮挡画布 HUD。
2. 彻底移除三层功能区、顶栏与侧栏重复配色条以及默认灰白棋盘格底纹；支持浅色画廊与深色画室一键切换（纸面始终纯白）。
3. `impeccable detect --json app/web` 返回 `0` 告警；CSS 保持显式 `@layer`、零 `!important`、零裸 `z-index`。
4. `scripts/preflight.py --fast` 全绿，独立提交留档。
