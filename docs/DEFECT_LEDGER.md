# 项目缺陷与复发问题台账（Defect Ledger）

> 维护规则：
> 1. 连续编号（`BUG-001` 起），永不复用旧编号；
> 2. 同根因复发必须合并原条目并将复发次数加 1；
> 3. 关闭为“已修复”须附代码路径、自动化门禁与实拍核验证据。

## 统计总览

| 总条目 | 已修复 | 部分修复 | 未修复 | 复发 >= 2 次（已升级门禁 / 总数） |
| :-: | :-: | :-: | :-: | :-: |
| 10 | 0 | 0 | 10 | 0 / 0 |

## 问题明细

| 编号 | 模块 | 级别 | 复发次数 | 现象与复现证据 | 根因 | 修复与验证证据 | 门禁升级（层级 + 负向探针） | 状态 |
| --- | --- | :-: | :-: | --- | --- | --- | --- | :-: |
| `BUG-001` | 仓库工程基线 | P1 | 1 | 缺少 `.git`、`.gitignore`、`AGENTS.md`、`HANDOFF.md` 与 `scripts/preflight.py`，`.app_profile` 缓存未隔离 | 首版原型直出未建 Day-1 floor | 待施工 | 待补 | 未修复 |
| `BUG-002` | `app/server.py` | P0 | 1 | 服务默认绑定 `0.0.0.0` 且未校验来源与 `Host` 头，局域网设备可直接触发 `/api/ai/run` 与 `/api/open-folder` | 原型阶段为方便测试直绑全网卡 | 待施工 | 待补 | 未修复 |
| `BUG-003` | `app/scene_engine.py` | P0 | 1 | `swap_asset` 与项目路径接口缺少敏感路径硬墙，且直接 `write_text` 写盘在异常断电时可能写坏 `scene.json` | 未抽取独立持久化与路径守卫模块 | 待施工 | 待补 | 未修复 |
| `BUG-004` | `app/server.py` / `scene_engine.py` / `app.js` | P1 | 1 | 存在裸 `except Exception: pass` 与 `.catch(() => {})` 静默吞错；缺少 `/api/health`、`ERR_*` 错误码与 AI 取消/超时控制 | 原型快速容错写法遗留 | 待施工 | 待补 | 未修复 |
| `BUG-005` | `app/web/app.js` | P1 | 1 | 前端全部逻辑堆在 2,380 行单文件 `app.js` 中，缺少异步 `_seq` 竞态保护、统一 `Esc` 栈与资源卸载清理 | 迭代叠加功能未拆模块 | 待施工 | 待补 | 未修复 |
| `BUG-006` | `app/web/styles.css` | P1 | 1 | 缺少 `@layer` 分层、存在 `!important` 与裸 `z-index`，AI 抽屉用 `grid-template-columns` 触发整页重排，弹层关闭无对称退出动画 | 样式和动效未统一收口 | 待施工 | 待补 | 未修复 |
| `BUG-007` | `app/web/index.html` / `app.js` | P2 | 1 | `U2`/`U3`/`U4` 缺陷：文字按钮叠加原生 `title` 提示、残留原生 `<input type="color">` 与原生下拉框、下拉箭头用静态字符 `▾` 不会旋转 | 控件细节未逐项过视觉探针 | 待施工 | 待补 | 未修复 |
| `BUG-008` | `app/web/app.js` / `index.html` | P1 | 1 | `U6`/`Q3` 缺陷：默认横幅直露 `agy.exe` 等开发词、遗留过期文案“紫色 AI 圈选区”，且用户看不到发给 AI 的完整指令与记忆 | 改主题色与写文案时未同步检查 | 待施工 | 待补 | 未修复 |
| `BUG-009` | `app/web/app.js` / `styles.css` | P1 | 1 | `U7`/`U8` 缺陷：行内改字框与 AI 输入框未拦截中文输入法 `compositionstart/end`，回车选词会误提交；标签字重切换可能引发微抖 | 未加 IME 组合态守卫 | 待施工 | 待补 | 未修复 |
| `BUG-010` | `app/web/styles.css` | P2 | 1 | `U9` 缺陷：桌面 `:hover` 未包 `@media (hover: hover) and (pointer: fine)`，手机输入框字号 `< 16px` 易触发自动放大 | 移动端触控细节未独立隔离 | 待施工 | 待补 | 未修复 |
