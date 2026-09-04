# Task for reviewer

[Read from: /Users/wenjiaqi/Downloads/penggen/plan.md, /Users/wenjiaqi/Downloads/penggen/progress.md]

架构审查（SOLID + TikTok 可扩展性）。背景：/Users/wenjiaqi/Downloads/penggen 是一个小红书直播间 AI 助手（Playwright 监听弹幕→AI 生成→自动发送），现有代码 src/ 下 7 个文件约 565 行，单平台硬编码。计划文件 docs/superpowers/plans/2026-09-04-live-workbench.md 将在其上加「直播工作台」功能（TTS、overlay、观众档案 SQLite、一键开播、报告、验收工具）。**关键背景：下下步计划支持 TikTok 直播**（不同 DOM/选择器、可能用 websocket 驱动替代浏览器、不同热指令、多语言、观众 ID 与小红书空间不同）。

请先读计划全文和 src/ 全部现有代码，然后：
1. 用 SOLID 逐原则审查计划设计，重点找「现在改便宜、以后支持 TikTok 时改贵」的结构性缺口，例如（不限于）：Store 表结构是否需要 platform 列/观众命名空间；CommentListener 与 ReplayDriver 的隐式接口是否应形式化为 Protocol；ReplyGenerator 的 prompt 硬编码「小红书直播间」；selectors 单平台单文件；launcher/live.url 单平台假设；热指令语法耦合；BrowserManager 是否平台无关
2. 对每个发现给出：严重度（blocker/major/minor）/ 位置（文件+Task号）/ 问题 / **最小修改建议（落到具体 Task，现在就改）**
3. 同时警惕过度设计：明确列出你认为应该「推迟到 TikTok 接入时再做」的项（YAGNI），防止计划被过度抽象
4. 最后给出结论：按修订后的计划实施，TikTok 接入时的预估改造成本（低/中/高）

输出 ≤150 行，结构化列表。只读审查，不要修改任何文件。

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