# AGENTS.md

## 导航指针（先看这里再动手）

- **项目交接基线**：开工第一步阅读 `HANDOFF.md`，核对当前版本、核心模块边界与工作区现状。
- **架构决策与工单**：重大架构改动见 `docs/adr/`，垂直切片工单见 `docs/tickets/README.md`，标杆拆解见 `docs/BENCHMARK_TEARDOWN.md`。
- **缺陷与自进化台账**：所有已审计和修复的问题统一登记在 `docs/DEFECT_LEDGER.md`。
- **代码与样式门禁**：机械检查由 `scripts/preflight.py` 与 `scripts/preflight_e2e.py` 强制拦住；本地提交钩子位于 `.githooks/pre-commit`（`git config core.hooksPath .githooks`）。
- **盲态真人压测实验室**：位于 `qa_persona_lab/`，通过 `qa_persona_lab/audit_qa_lab.py --self-test` 强制防源码泄漏与零吐槽判伪。

## 单一真值边界（Single Owner）

| 职责 | 唯一模块 | 说明 |
| --- | --- | --- |
| 路径安全与原子持久化 | `app/storage_guard.py` | 统一校验敏感路径硬墙、`SAFE_JS_NAME_RE`、`SAFE_CSS_NAME_RE`、`SAFE_ASSET_NAME_RE`、`Host` 与 `Origin` 回环边界及原子写盘 |
| 协作编辑轨迹与三层记忆 | `app/learning_memory.py` | 统一提炼手修轨迹并路由至项目记忆、个人偏好（支持 `SCIFIGURE_MEMORY_DIR` 隔离）与 Skill 提案 |
| 画布场景与 AI 原子操作 | `app/scene_engine.py` | 管理 `scene.json`、画布操作、人类锁定保护与带实时元件计数的 AI 上下文拼接 |
| 本地协作服务与安全边界 | `app/server.py` | 默认仅绑定 `127.0.0.1`，敏感操作永久锁定回环，统一返回 `ERR_*` 错误码、`/api/health` 与安全静态资产路由 |
| 600 DPI 与原生 PPTX 出版 | `app/publisher.py` | 唯一出版导出桥接层，附带几何与原生可拆改校验 |
| 前端状态、自定义控件与表格同步 | `app/web/js/state.js`、`catalogs.js`、`ui-dropdown.js`、`chart-sheet.js` | 唯一状态库、异步 `_seq` 竞态锁、自定义无原生下拉控件与图表表格双向同步 |

## 环境隔离与验收命令

- **隔离铁律**：测试一律拷贝样本到独立临时目录，设置 `SCIFIGURE_MEMORY_DIR` 到临时目录并使用随机端口，绝不改写用户正式课题目录或 `memory/`。
- **快捷门禁**：`python scripts/preflight.py --fast`
- **完整验收与负向探针**：`python scripts/preflight.py --negative-probes`

## 规则与门禁对照表（自进化台账）

| 复发或高危错误类 | 自动化门禁与架构防线 | 负向探针已验证 |
| --- | --- | :-: |
| 浏览器缓存 `.app_profile/`、运行时记忆或压测沙箱误入 Git | `.gitignore` + `scripts/preflight.py` Layer 1 卫生检查 | 已验 |
| 非回环来源或跨站请求调用本机 AI 命令、切换目录或打开资源管理器 | `app/server.py` `ERR_NON_LOOPBACK`、`ERR_INVALID_HOST`、`ERR_INVALID_ORIGIN` 硬拦截 + Layer 5 | 已验 |
| 静态资源或 `swap_asset` 路径穿越读取 `.env`、`.git`、`.ssh` 或保留设备名 | `app/storage_guard.py` + `/js/`、`/css/` 正则拦截 + 负向探针 #4 | 已验 |
| 后端或前端静默吞错（裸 `except Exception: pass` 或 `.catch(() => {})`） | `scripts/preflight.py` Layer 2 AST 扫描 + 负向探针 #1 | 已验 |
| 前端请求路径或 `ERR_*` 错误码与后端脱节、`GET` 路由误留 `POST` 分支 | `scripts/preflight.py` Layer 3 与 Layer 5 + 负向探针 #3、#5 | 已验 |
| CSS 混入 `!important`、裸 `z-index`、漏写 `@layer`、棋盘格渐变或工具层覆盖 `.is-hidden` | `scripts/preflight.py` Layer 4 逐文件 CSS 扫描 + `impeccable detect` + 负向探针 #2 | 已验 |
| 残留原生 `<select>` 或蓝勾选框、小窗口裁切与分类误关、公式预览竞态、AI 遮挡画布或刷新丢记录 | `scripts/preflight_e2e.py` 三视口 `U1`–`U14` 全小窗口与四分组设置页自动化探针 | 已验 |
| 盲态压测角色卡泄漏源码路由或冒充 100% 零吐槽假压测 | `qa_persona_lab/audit_qa_lab.py --self-test` + `scripts/preflight.py` 负向探针 #6 | 已验 |
