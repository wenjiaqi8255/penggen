# Task for researcher

技术依赖核实任务。背景：/Users/wenjiaqi/Downloads/penggen/docs/superpowers/plans/2026-09-04-live-workbench.md 是一份实施计划（可读取了解上下文），其中包含若干技术声明需要逐条核实。请用 web 搜索+官方文档验证以下 10 项声明，每项给出：结论（✅证实 / ❌证伪 / ⚠️部分成立）+ 权威来源URL + 对计划的影响 + 修正建议：

1. Playwright Python: `launch_persistent_context(user_data_dir, headless=False)` 直接返回 BrowserContext（而非 Browser），且该 context 有 `.pages` 属性；关闭该 context 即关闭浏览器
2. Playwright Python: `chromium.connect_over_cdp("http://127.0.0.1:9222")` 返回 Browser；`browser.contexts` 包含既有 context；对 CDP 连接的 browser 调 `close()` 只是断开连接、不会杀掉 Chrome 进程
3. Chrome 136+ 版本禁止在默认 user-data-dir 上使用 --remote-debugging-port，必须配独立 --user-data-dir 才能开调试端口
4. macOS 上 `open -na "Google Chrome" --args --remote-debugging-port=9222 --user-data-dir=... <URL>` 能正确把参数传给 Chrome
5. edge-tts（PyPI）当前是否仍然可用（微软是否在 2024-2026 间封锁过非官方调用？现在维护状态如何？），音色名 `zh-CN-XiaoxiaoNeural` 是否有效
6. aiohttp: `web.AppRunner` + `web.TCPSite` 可以在已运行的 asyncio 事件循环内启动服务；`aiohttp.test_utils.TestClient/TestServer` 不需要 pytest-aiohttp 插件即可在 pytest-asyncio 下使用
7. pytest-asyncio: pyproject 中 `[tool.pytest.ini_options]` 下 `asyncio_mode = "auto"` 是正确配置键；同处 `pythonpath = ["."]` 也是合法键（pytest 原生支持）
8. Windows: `powershell -c (New-Object Media.SoundPlayer "file.mp3").PlaySync()` 只支持 WAV 不支持 MP3 —— 如果是，计划里 Windows 播放 fallback 有 bug
9. Python 3.11/3.12 中 `asyncio.get_event_loop().run_in_executor(None, input)` 是否已弃用/有警告，是否应改用 `asyncio.to_thread(input)`
10. SQLite 的 `INSERT ... ON CONFLICT DO UPDATE` 语法要求的最低 SQLite 版本，Python 3.11 自带的 sqlite3 版本是否满足

输出格式：按 1-10 逐项列出（结论/来源/影响/建议），最后一段「计划必须修改的点」汇总。总长度控制在 120 行以内。

---
Update progress at: /Users/wenjiaqi/Downloads/penggen/.pi-subagents/artifacts/progress/7199b04f/progress.md

---
**Output:**
Write your findings to exactly this path: /Users/wenjiaqi/Downloads/penggen/.pi-subagents/artifacts/outputs/7199b04f/parallel-0/0-researcher/research.md
This path is authoritative for this run.
Ignore any other output filename or output path mentioned elsewhere, including output destinations in the base agent prompt, system prompt, or task instructions.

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