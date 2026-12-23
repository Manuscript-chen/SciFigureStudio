# 工单 04：`U1`–`U14` 门禁升级、两遍零抖动 E2E 与盲态真人压测

- **Status:** `ready`
- **关联决策**：`docs/adr/0001-v4-canvas-first-studio-and-subwindows.md`

## 写入范围
- `scripts/preflight.py`
- `qa_persona_lab/`（隔离便携压测实验室与 `audit_qa_lab.py`）
- `HANDOFF.md`、`docs/DEFECT_LEDGER.md`、`AGENTS.md`

## 验收标准
1. `scripts/preflight.py` 完整覆盖 `U1`–`U14`（含画布占比、零原生控件、全小窗口零底缘裁切、4 标签设置页、AI 刷新持久化、移动端输入 `>= 16px`、`impeccable detect` 0 告警与 `human-voice` 0 命中），连续两遍全量运行通过并过 `--negative-probes`。
2. `qa_persona_lab/audit_qa_lab.py --self-test` 通过反假演员与零泄漏负向自检；隔离运行盲态科研用户实测并执行 Loop A 与 Loop B 审计，P0 与 P1 问题清零。
3. 独立只读审查员完成 `git diff` 审计与全套桌面、移动端、小窗口及设置页实拍肉眼核查并签发 PASS。
