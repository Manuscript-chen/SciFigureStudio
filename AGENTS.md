# AGENTS.md

## 导航指针（先看这里再动手）

- **项目交接基线**：开工第一步阅读 `HANDOFF.md`，核对当前版本、核心模块边界与工作区现状。
- **缺陷与自进化台账**：所有已审计和复发的问题统一登记在 `docs/DEFECT_LEDGER.md`。
- **代码与样式门禁**：机械检查全部由 `scripts/preflight.py` 强制拦住，不在文档里口头重复。

## 单一真值边界（Single Owner）

| 职责 | 唯一模块 | 说明 |
| --- | --- | --- |
| 路径安全与原子持久化 | `app/storage_guard.py` | 统一校验敏感路径硬墙、Windows 保留名、NTFS 流与 `.tmp + os.replace` 原子写盘 |
| 画布场景与 AI 原子操作 | `app/scene_engine.py` | 管理 `scene.json`、12 类画布操作、人类锁定保护、编辑轨迹与三层学习记忆，以及 AI 上下文拼接 |
| 本地协作服务与安全边界 | `app/server.py` | 默认仅绑定 `127.0.0.1`，敏感操作永久锁定回环，统一返回 `ERR_*` 错误码与 `/api/health` |
| 600 DPI 与原生 PPTX 出版 | `app/publisher.py` | 唯一出版导出桥接层，附带几何与原生可拆改校验 |
| 前端状态与错误码译文 | `app/web/js/state.js` | 唯一状态库、异步 `_seq` 竞态锁、`ERR_*` 中文人话映射与动效慢放参数 |

## 环境隔离与验收命令

- **隔离铁律**：测试一律拷贝样本到独立临时目录并使用随机或测试高位端口（例如 `8799`），绝不改写用户正式课题目录（如 `项目计划书/v19_重构工程`），也绝不覆盖 `memory/` 里的个人记忆文件。
- **快捷门禁**：`python scripts/preflight.py --fast`
- **完整验收与负向探针**：`python scripts/preflight.py --negative-probes`

## 规则与门禁对照表（自进化台账）

| 复发或高危错误类 | 自动化门禁 / 架构防线 | 负向探针已验证 |
| --- | --- | :-: |
| 浏览器缓存 `.app_profile/`、运行时记忆或缓存文件误入 Git | `.gitignore` + `scripts/preflight.py` 卫生检查 | 待验 |
| 非回环来源调用本机 AI 命令、切换目录或打开资源管理器 | `app/server.py` `ERR_NON_LOOPBACK` 硬拦截 + `preflight.py` 安全测试 | 待验 |
| `swap_asset` 或项目路径穿越读取 `.env`、`.git`、`.ssh` 或保留设备名 | `app/storage_guard.py` 路径硬墙 + `preflight.py` 负向探针 | 待验 |
| 后端或前端静默吞错（裸 `except Exception: pass`） | `scripts/preflight.py` AST 扫描 + 负向探针 | 待验 |
| 前端请求路径与后端路由脱节 | `scripts/preflight.py` 双向路由契约比对 + 负向探针 | 待验 |
| CSS 混入 `!important`、裸 `z-index`、无 `@layer` 或紫色 AI 套模板 | `scripts/preflight.py` CSS 静态闸门 + 负向探针 | 待验 |
| 下拉箭头不旋转、页签抖动、中文输入法选词误提交、手机输入框自动放大 | `scripts/preflight.py` 多视口 `U1`–`U12` Playwright 探针 | 待验 |
