# Research: Live Workbench 计划技术依赖核实（10 项声明）

## Summary
10 项声明中 8 项证实、1 项部分成立（get_event_loop 在协程内调用实际不报警但已入弃用通道）、1 项"计划有 bug"判断成立（Windows SoundPlayer 不支持 MP3）。另发现 1 个计划内置测试代码 bug（aiohttp TestClient 未 start 即请求）。核心架构（attach/persistent 模式、Chrome 136 独立 profile、SQLite UPSERT）全部站得住。

## Findings（逐项核实）

**1. launch_persistent_context 返回 BrowserContext + .pages + 关 context 即关浏览器 — ✅证实**
官方文档：`launch_persistent_context` "Returns the persistent browser context instance"，且明文 "Closing this context will automatically close the browser"；`BrowserContext.pages` 返回 `List[Page]`。
来源：https://playwright.dev/python/docs/api/class-browsertype 、https://playwright.dev/python/docs/api/class-browsercontext
影响：Task 0 persistent 分支代码正确；`stop()` 中先 `browser.close()`（None 跳过）再 `context.close()` 也正确。无需修改。

**2. connect_over_cdp 返回 Browser、contexts 含既有 context、close() 仅断开 — ✅证实**
官方文档：connect_over_cdp "attaches Playwright to an existing browser instance using the Chrome DevTools Protocol"，"Returns the browser instance"，且明文 "The default browser context is accessible via browser.contexts"（示例正是 `browser.contexts[0]` / `default_context.pages[0]`）；`browser.close()` 对 connected browser "disconnects from the browser server"（不杀进程）。
来源：https://playwright.dev/python/docs/api/class-browsertype 、https://playwright.dev/python/docs/api/class-browser
影响：Task 0 attach 分支与 `stop()` 的注释/实现正确。注意已知限制：多 Chrome profile 时 CDP 只暴露 1 个 context（[microsoft/playwright#21360](https://github.com/microsoft/playwright/issues/21360)），`_find_or_open_page` 找不到 page 时会 new_page，行为可接受。

**3. Chrome 136+ 默认 user-data-dir 禁用 --remote-debugging-port — ✅证实**
Chrome 官方博客（2025-03-17）："from Chrome 136 ... These switches will no longer be respected if attempting to debug the default Chrome data directory. These switches must now be accompanied by the --user-data-dir switch to point to a non-standard directory."
来源：https://developer.chrome.com/blog/remote-debugging-port
影响：计划的 attach 模式强制独立 `chrome_profile`（`~/.penggen/chrome-profile`）完全符合要求，Task 10 launcher 也总是带 `--user-data-dir`。无需修改；代价是该 profile 登录态与用户日常 profile 不互通（计划已接受此设计）。

**4. macOS `open -na "Google Chrome" --args ... <URL>` 参数传递 — ✅证实**
man open：`--args` 后 "All remaining arguments are passed to the opened application in the argv parameter to main(); they are not opened or interpreted by the open tool"；`-n` 开新实例、`-a` 指定应用。调试端口开关排在 --args 之后由 Chrome argv 接收，写法正确。
来源：https://ss64.com/mac/open.html （macOS `man open` 同文）
影响：Task 10 `build_chrome_command` 可用。建议：profile 路径含空格时 shell 命令要给 `--user-data-dir=` 后的值加引号（现模板 `--user-data-dir={profile}` 未加引号，默认路径无空格所以现状能跑）。

**5. edge-tts 可用性 / 封锁史 / zh-CN-XiaoxiaoNeural — ✅证实（附风险）**
当前可用且活跃维护：最新版 7.2.8（2026-03-22 发布）。微软确实多次封锁非官方调用并均由 rany2 修复：2024-04/10 的 403 需 Sec-MS-GEC DRM token（issue #290，2024-11 修复）；2025-12 NoAudioReceived（7.2.4 修复）；2026-01 再现 403（issue #458）。`zh-CN-XiaoxiaoNeural` 是 Azure 官方中文音色（微软 Q&A 官方用法 `SetSpeechSynthesisVoiceName("zh-CN-XiaoxiaoNeural")`），edge-tts `--list-voices` 含该名。
来源：https://pypi.org/project/edge-tts/ 、https://github.com/rany2/edge-tts/releases 、https://github.com/rany2/edge-tts/issues/290 、https://learn.microsoft.com/en-us/answers/questions/1181999/azure-tts-use-chinese
影响：计划把 TTS 当"尽力而为旁路 + dry_run 降级"是对的。建议：依赖锁 `edge-tts>=7.2`（锁大版本），失败静默降级已有，另建议在 README/config 注释标注"非官方接口，可能随时断"。

**6. aiohttp AppRunner/TCPSite + TestClient 免 pytest-aiohttp — ✅证实（但计划测试代码有 bug）**
官方文档 web_advanced 明文给出在任意事件循环内 `runner = web.AppRunner(app); await runner.setup(); site = web.TCPSite(runner, 'localhost', 8080); await site.start()` 的用法；testing 页明文 "If you don't want to install pytest-aiohttp ... you may insert pytest_plugins = 'aiohttp.pytest_plugin'"，且 "Framework Agnostic Utilities" 示例直接用 `TestClient(TestServer(app))` 配任意 asyncio runner。
来源：https://docs.aiohttp.org/en/stable/web_advanced.html 、https://docs.aiohttp.org/en/stable/testing.html
影响：OverlayServer 实现正确；但 Task 6 测试代码 `client = TestClient(TestServer(...)); await client.get(...)` **缺 start**——不 start 时 `make_url` 断言失败（session/_root 未就绪）。须改为 `async with TestClient(TestServer(server.create_app())) as client:`。

**7. pytest-asyncio `asyncio_mode = "auto"` 与 pytest 原生 `pythonpath` — ✅证实**
pytest-asyncio 官方配置文档列出 `asyncio_mode = auto`（default strict）；该键放 pyproject `[tool.pytest.ini_options]` 是 pytest 标准 ini 位置，TOML 字符串 `"auto"` 合法。`pythonpath` 是 pytest 7.0 原生 ini 选项（#9114，替代 pytest-pythonpath 插件），"Directories will be added to the head of sys.path"。
来源：https://pytest-asyncio.readthedocs.io/en/latest/reference/configuration.html 、https://docs.pytest.org/en/stable/reference/reference.html 、https://docs.pytest.org/en/7.0.x/changelog.html
影响：Task 1/Task 6 的配置写法可直接用。注意 Task 6 已要求 `uv add --dev pytest-asyncio`（auto 模式必须装该包），顺序上要在跑 async 测试前完成。

**8. Windows SoundPlayer 只支持 WAV 不支持 MP3 — ❌证实（计划 fallback 确有 bug）**
微软文档原文："Controls playback of a sound from a .wav file"，且明确 "The SoundPlayer class cannot play other file types, such as .wma or .mp3"。edge-tts 输出 MP3 → Windows 上该命令必失败（PowerShell 抛错，proc 退出码非 0），当前实现只 log "TTS failed"，不会崩但永远无声。
来源：https://learn.microsoft.com/en-us/dotnet/api/system.media.soundplayer?view=windowsdesktop-9.0
影响：`_default_player_cmd` 的 win32 分支无效。建议：win32 改用与 Linux 相同的 `ffplay -nodisp -autoexit`（或检测 ffplay 缺失时回退 `start "" "path"`），并把计划中该行标注为已知 bug。

**9. `asyncio.get_event_loop().run_in_executor(None, input)` 弃用状态 — ⚠️部分成立**
Python 3.12 官方文档："Deprecated since version 3.12: Deprecation warning is emitted if there is no current event loop. In some future Python release this will become an error."；但文档同时说明在协程/回调内调用 "will always return the running event loop" —— 即计划中该调用发生在运行中的 loop 里，3.11/3.12 实际**不会**产生警告。`asyncio.to_thread` 自 3.9 起可用，是官方推荐替代（3.14 起 get_event_loop 无 current loop 时直接 RuntimeError）。
来源：https://docs.python.org/3.12/library/asyncio-eventloop.html 、https://docs.python.org/3/library/asyncio-task.html
影响：不会立刻坏，但属弃用通道。建议顺手改为 `await asyncio.to_thread(input)`，删除隐患。

**10. SQLite UPSERT 最低版本 / Python 3.11 自带版本 — ✅证实**
sqlite.org 官方："UPSERT syntax was added to SQLite with version 3.24.0 (2018-06-04)"。Python 3.11.0 的 Windows/macOS 官方安装器已捆绑 SQLite 3.39.4（gh-94328），3.11.x 后续 point release 更升至 3.40.1/3.41.2/3.43.1；Linux/macOS 系统 SQLite 自 2018 年后均 ≥3.24。
来源：https://www.sqlite.org/lang_upsert.html 、https://github.com/python/cpython/issues/94328
影响：Task 2 的 `ON CONFLICT(user) DO UPDATE` 在 Python 3.11 环境必然可用，无需任何条件分支。

## Sources
- Kept: Playwright Python API（class-browsertype / class-browser / class-browsercontext）— 1/2 的第一手依据
- Kept: Chrome 官方博客 remote-debugging-port — 3 的唯一权威
- Kept: edge-tts PyPI + GitHub releases/issues — 5 的维护状态与封锁史
- Kept: aiohttp 官方 docs（testing/web_advanced）+ test_utils 源码 — 6 及测试代码 bug 判定
- Kept: pytest-asyncio configuration docs / pytest 7.0 changelog — 7
- Kept: 微软 SoundPlayer API docs — 8 的决定性证据
- Kept: Python 3.12 asyncio docs / 3.x task docs — 9
- Kept: sqlite.org lang_upsert / cpython gh-94328 — 10
- Dropped: json2video.com、webexconnect.io、so-vits-svc — 第三方转述音色表，被微软 Q&A 官方用法取代
- Dropped: Selenium/browser-use issues #15688/#15743/#1520 — 仅复述 Chrome 官方博客，冗余

## Gaps
- 未在真实 Chrome 136+ 上实测 `open -na ... --args` 传递调试端口（man 语义清晰，风险低，建议 Task 10 落地时冒烟一次）。
- edge-tts 在中国大陆网络下的可用性波动（issue #290 提到大陆用户 403 报告更多）无法离线判定，L3 彩排时需真实验证。

## 计划必须修改的点
1. **Task 8 `_default_player_cmd` Windows 分支（必改，bug）**：SoundPlayer 不支持 MP3；改为 ffplay 兜底或先转 WAV。
2. **Task 6 测试代码（必改，会直接跑挂）**：`TestClient` 必须 `async with` 或先 `await client.start_server()`，否则断言失败。
3. **Task 0 `ensure_logged_in`（建议改）**：`asyncio.get_event_loop().run_in_executor(None, input)` → `await asyncio.to_thread(input)`。
4. **Task 1/6 配置（提醒）**：`asyncio_mode = "auto"` 生效前提是已安装 pytest-asyncio（Task 6 才安装）；若 Task 1 就想写 async 测试需提前。
5. **Task 10（小改进）**：`--user-data-dir={profile}` 展开后的路径应加 shell 引号，防含空格路径。
6. **风险标注（非代码改动）**：edge-tts 走微软非官方接口，2024-2026 有多次封锁-修复循环，计划应保留"静默降级+可一键关闭"设计并在文档注明 pin `edge-tts>=7.2`。

## acceptance-report
```acceptance-report
{
  "criteriaSatisfied": [
    {
      "id": "criterion-1",
      "status": "satisfied",
      "evidence": "research.md 含 10 项逐条结论（8 证实/1 部分成立/1 证实但确认计划 bug），每项带权威来源 URL、计划影响与修正建议；末尾'计划必须修改的点'列出 6 项，含 Task 8 Windows MP3 播放 bug 与 Task 6 TestClient 未启动 bug 两个高严重度发现"
    }
  ],
  "changedFiles": [
    ".pi-subagents/artifacts/outputs/7199b04f/parallel-0/0-researcher/research.md",
    ".pi-subagents/artifacts/progress/7199b04f/progress.md"
  ],
  "testsAddedOrUpdated": [],
  "commandsRun": [
    {
      "command": "web_search + fetch_content 对 playwright.dev / developer.chrome.com / pypi.org / docs.aiohttp.org / pytest docs / learn.microsoft.com / docs.python.org / sqlite.org 共约 20 次检索",
      "result": "passed",
      "summary": "全部 10 项声明均有官方一手来源；部分搜索 provider 不可用，改用直连官方文档抓取完成"
    }
  ],
  "validationOutput": [
    "10/10 声明完成核实并写入 research.md；关键反例证据：learn.microsoft.com SoundPlayer 'cannot play .mp3'；playwright.dev 'Returns the persistent browser context instance'"
  ],
  "residualRisks": [
    "edge-tts 大陆网络下可用性无法离线验证，需 L3 真场彩排确认",
    "open -na --args 传参未在真实 Chrome 136+ 实机验证（man 语义支持，风险低）"
  ],
  "noStagedFiles": true,
  "diffSummary": "仅新增研究报告与进度文件，未改动计划源文件",
  "reviewFindings": [
    "blocker-level finding (plan bug): docs/superpowers/plans/2026-09-04-live-workbench.md Task 8 - Windows fallback Media.SoundPlayer 不能播 MP3（edge-tts 输出即 MP3），Windows 上 TTS 永远无声",
    "blocker-level finding (plan bug): 同计划 Task 6 测试代码 - TestClient 未 start_server/未 async-with 即调用 get()，会 AssertionError，测试必挂",
    "minor: Task 0 asyncio.get_event_loop 在协程内 3.11/3.12 不报警但已弃用（3.14 起 RuntimeError），建议改 asyncio.to_thread(input)",
    "minor: Task 10 --user-data-dir 路径未加 shell 引号，含空格路径会断裂",
    "minor: Task 6 的 pytest-asyncio 依赖安装顺序晚于 Task 1 的测试基建，如 Task 1 即需 async 测试需提前安装"
  ],
  "manualNotes": "搜索环境部分 provider 无 key/限流（openai 未登录、exa 429、brave 无 key），通过直接抓取官方文档页面（fetch_content answer 模式）完成全部核实，结论均基于官方一手文档。"
}
```
