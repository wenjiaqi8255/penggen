# Task for reviewer

[Read from: /Users/wenjiaqi/Downloads/penggen/plan.md, /Users/wenjiaqi/Downloads/penggen/progress.md]

计划可执行性审查。对象：/Users/wenjiaqi/Downloads/penggen/docs/superpowers/plans/2026-09-04-live-workbench.md（约2200行，16个Task的实施计划，含完整代码与测试）。请先通读全文，再对照 src/ 现有代码（main.py 及 src/*.py）检查一致性。

重点检查：
1. **代码正确性 bug**：特别核查 (a) uat.py 的 cmd_replay 中，`await asyncio.sleep(expect_seconds)` 后再查 overlay /api/state —— 此时 AssistantApp 可能已因 replay 播完而退出并停掉 overlay server，存在竞态？(b) replay 模式下 MessageSender(page=None)，回复发送路径是否会崩（检查 src/message_sender.py 的异常处理是否覆盖属性访问）；(c) main.py 的 _monitor_and_reinject 与 ReplayDriver 的交互（首次 inject 由谁触发）；(d) tests/test_aggregator.py 的 SequenceMatcher ratio 阈值断言是否数学上成立；(e) tests/test_store.py 的时序假设（note_viewer_presence 与 record_comment 的调用顺序）；(f) tests/test_tts.py 的节流断言时间窗口是否稳定（CI 慢机器上会否 flaky）；(g) aiohttp TestClient 用法与 pytest-asyncio auto 模式的兼容性；(h) Store 的 note_viewer_presence 在 record_comment 之后调用时 total_comments 的值是否符合 Task 5 播报文案预期
2. **跨任务接口一致性**：各 Task 的 Interfaces 声明与实际代码块是否匹配（函数名/参数/返回值/路径）；Task 3/5/7/9/12/14 对 main.py 的多处编辑是否互相冲突或顺序依赖不成立
3. **任务依赖与顺序**：上线顺序建议是否正确；Task 10 的 Chrome 拉起对 Task 0 配置键的依赖是否成立
4. **AC 覆盖缺口**：AC1-AC9 是否每个都有对应验证手段；AC4「禁用组件」变体是否有具体测试；AC5 跨场次播报在 L1 是否真的可测
5. **TDD 完整性**：是否有步骤缺测试或断言空泛

输出：按 blocker/major/minor/nit 分级的发现列表（每条：位置 Task号+Step、问题、具体修复建议含修正后的代码片段或步骤描述），最后给「必须修才能开工」清单。输出 ≤180 行。只读审查，不要修改任何文件。

## Acceptance Contract
Acceptance level: attested
Completion is not accepted from prose alone. End with a structured acceptance report.

Criteria:
- criterion-1: Return concrete findings with file paths and severity when applicable

Required evidence: review-findings, residual-risks

Finish with a fenced JSON block tagged `acceptance-report` in this shape:
Use empty arrays when no items apply; array fields contain strings unless object entries are shown.
`criteriaSatisfied[].status` must be exactly one of: satisfied, not-satisfied, not-applicable.
`commandsRun[].result` must be exactly one of: passed, failed, not-run.
`manualNotes` and `notes` are optional strings; an empty string means no note and does not satisfy `manual-notes` evidence.
```acceptance-report
{
  "criteriaSatisfied": [
    {
      "id": "criterion-1",
      "status": "satisfied",
      "evidence": "specific proof"
    }
  ],
  "changedFiles": [
    "src/file.ts"
  ],
  "testsAddedOrUpdated": [
    "test/file.test.ts"
  ],
  "commandsRun": [
    {
      "command": "command",
      "result": "passed",
      "summary": "short result"
    }
  ],
  "validationOutput": [
    "validation output or concise summary"
  ],
  "residualRisks": [
    "none"
  ],
  "noStagedFiles": true,
  "diffSummary": "short description of the diff",
  "reviewFindings": [
    "blocker: file.ts:12 - issue found, or no blockers"
  ],
  "manualNotes": "anything else the parent should know"
}
```