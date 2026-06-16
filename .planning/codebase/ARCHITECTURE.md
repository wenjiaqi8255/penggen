# Architecture

**Analysis Date:** 2026-06-16

## Pattern Overview

**Overall:** Single-process async event loop with browser automation pipeline

**Key Characteristics:**
- Fully asynchronous Python application using `asyncio` as the concurrency backbone
- Browser automation via Playwright for non-invasive interaction with Xiaohongshu's live control page
- JavaScript `MutationObserver` injected into the browser DOM for real-time comment detection
- Python-JS bridge (`page.expose_function`) passes comment data from browser context to Python
- AI reply generation uses the OpenAI-compatible API (supports any vendor: SiliconFlow, ZhiPu, etc.)
- All messages are sent by automating the browser's textarea and send button, not via any API

## Data Flow

```
Browser DOM (MutationObserver)
  |
  v
JS bridge (window.onNewComment)
  |
  v
CommentListener._on_js_comment()
  |
  v
AssistantApp._handle_new_comment(comment: dict)
  |
  ├── Hot Command check (host [command] parsing)
  |     ├── [status] → ConfigLoader.update_config()
  |     ├── [prompt] → ReplyGenerator.set_runtime_instruction()
  |     └── [reset]  → ConfigLoader.reset_config()
  |
  ├── CommentProcessor.process_new_comment()
  |     ├── Filter AI self-replies (fuzzy substring match)
  |     ├── Filter host comments (unless test_mode)
  |     └── Deduplicate within time window (seen_comments dict)
  |
  ├── ReplyGenerator.generate_reply(comment, context)
  |     ├── Build prompt with host info, recent context, runtime instruction
  |     ├── Call OpenAI-compatible API (AsyncOpenAI client)
  |     └── Return reply text (or fallback on timeout/error)
  |
  ├── CommentProcessor.add_sent_reply()  ← prevent self-loop
  |
  └── MessageSender.send(reply_text)
        ├── Rate limit check (max N per minute)
        ├── Fill textarea via Playwright
        ├── Click send button
        └── Verify textarea cleared
```

**State Management:**
- `CommentProcessor.seen_comments`: Dict mapping `"user-content"` to timestamp; auto-expires entries older than `deduplication.window_seconds` (default 300s)
- `CommentProcessor.sent_replies`: Set of reply strings the AI has sent; used for fuzzy self-reply detection
- `CommentProcessor.recent_comments`: List of last N comments (default 5); used as context in AI prompts
- `AssistantApp._processing_keys`: Set of `"user-content"` keys currently being processed; prevents concurrent processing of the same comment
- `AssistantApp.metrics`: Dict tracking runtime statistics (total comments, replies sent, failures, API errors)
- `MessageSender.reply_timestamps`: List of send timestamps; used for per-minute rate limiting
- `ReplyGenerator.runtime_instruction`: String set by host hot-command `[prompt]`; appended to every AI prompt
- `ConfigLoader.config`: Mutable dict loaded from YAML; can be updated at runtime via hot-commands and reset to initial state

## Key Abstractions

**AssistantApp (Orchestrator):**
- Purpose: Top-level coordinator that wires all components together and runs the async event loop
- Location: `main.py`
- Pattern: Single class with `async run()` method; creates and manages all subsystems
- Responsibilities: Bootstrap, background task scheduling (metrics reporting, listener re-injection), hot-command dispatch, error handling

**BrowserManager (Browser Lifecycle):**
- Purpose: Manages Playwright browser instance, context, and page
- Location: `src/browser_manager.py`
- Pattern: Thin wrapper with `start()` / `stop()` lifecycle methods
- Responsibilities: Launch Chromium (headless=False), navigate to live URL, wait for manual login, provide page reference to other components

**CommentListener (DOM Observer Bridge):**
- Purpose: Bridges the browser DOM with the Python event loop
- Location: `src/comment_listener.py`
- Pattern: Injects JavaScript MutationObserver into the page; uses Playwright's `expose_function` to create a Python-JS callback bridge
- Responsibilities: Inject/re-inject JS observer, detect new comment DOM nodes, parse user/content/is_host from styled spans, call Python callback

**CommentProcessor (Filtering and Context):**
- Purpose: Filters, deduplicates, and contextualizes incoming comments
- Location: `src/comment_processor.py`
- Pattern: Synchronous processing with in-memory state; returns `Optional[Dict]` (None means filtered)
- Responsibilities: Self-reply detection (fuzzy substring match), host comment filtering, time-window deduplication, recent context tracking

**ReplyGenerator (AI Interface):**
- Purpose: Generates AI replies via OpenAI-compatible API
- Location: `src/reply_generator.py`
- Pattern: Async client (AsyncOpenAI) with prompt template; supports runtime instruction injection
- Responsibilities: Build prompt with host context and recent comments, call AI API, handle timeouts/quota errors with fallback replies

**MessageSender (Browser Automation Send):**
- Purpose: Sends replies by automating the browser UI
- Location: `src/message_sender.py`
- Pattern: Rate-limited async sender with health tracking
- Responsibilities: Fill textarea, click send button, verify delivery, enforce per-minute rate limits

**ConfigLoader (Configuration):**
- Purpose: Loads and manages YAML configuration with environment variable overrides
- Location: `src/config_loader.py`
- Pattern: Dict-based config with dot-path access (`get("ai.model")`); supports runtime mutation and reset
- Responsibilities: Load YAML, overlay `.env` secrets, provide property accessors, support hot-command config updates

## Entry Points

**Main Entry Point:**
- Location: `main.py` (lines 194-199)
- Triggers: `python main.py` or `uv run main.py`
- Bootstrap sequence:
  1. Create `AssistantApp` instance (loads config, sets up logger, creates core components)
  2. Call `asyncio.run(app.run())`
  3. `app.run()` starts browser, waits for manual login, initializes listener/sender, starts background tasks

**Background Tasks (started via `asyncio.gather` in `app.run()`):**
- `_report_metrics()`: Logs statistics every 5 minutes
- `_monitor_and_reinject()`: Checks every 3 seconds that the listener JS is active and the page hasn't navigated away

## Concurrency Model

- **Event loop:** Single `asyncio` event loop managed by `asyncio.run()`
- **Concurrent comment handling:** `_handle_new_comment` is called as an async callback; multiple comments can be in-flight concurrently
- **Deduplication lock:** `AssistantApp._processing_keys` (a `Set[str]`) prevents the same comment from being processed concurrently. A 2-second sleep in the `finally` block keeps the key locked briefly after processing
- **Thread safety for comment processing:** `CommentProcessor.process_new_comment` is called under `self._seen_lock` (asyncio.Lock) to serialize access to shared state (seen_comments, recent_comments)
- **Rate limiting:** `MessageSender._can_reply()` uses a timestamp list to enforce per-minute limits; not lock-protected but safe since it runs in the async event loop
- **No threading:** All concurrency is cooperative async; the only blocking call is `input()` for login confirmation, which is offloaded via `run_in_executor(None, input)`

## Error Handling Strategy

**Component-level patterns:**

- **`ReplyGenerator`:** Catches `APITimeoutError` and returns a hardcoded fallback string (`"主播正在专心学习，稍后回复你哦～"`). Catches quota errors and returns `None` (no reply). Other exceptions return a generic fallback (`"感谢关注！"`)
- **`MessageSender`:** Tracks `consecutive_failures`; returns `False` on any Playwright interaction failure. Exposes `is_healthy()` (fails after 3 consecutive failures) though this is not currently checked by the orchestrator
- **`CommentListener`:** `inject_script()` catches all exceptions and returns `False` on failure; the monitor task retries every 3 seconds
- **`_monitor_and_reinject`:** Catches all exceptions silently (transient Playwright errors during navigation) and continues after a 2-second delay
- **`_handle_new_comment`:** Wraps entire processing in try/except/finally; logs exceptions via `logger.exception`; always sleeps 2s and removes the processing key in `finally`

**Application-level:**
- `KeyboardInterrupt` is caught at the top level for graceful shutdown
- Fatal exceptions in `app.run()` are logged before the browser is stopped in the `finally` block

## Cross-Cutting Concerns

**Logging:**
- Framework: Python `logging` module with `rich.logging.RichHandler` for console output and `FileHandler` for file persistence
- Location: `src/logger.py` (`setup_logger` function)
- Pattern: Each component creates its own named logger via `setup_logger(name, level, file_path)`
- Configuration: Log level and file path come from `config.yaml` (`logging.level`, `logging.file_path`)
- Rich markup is used in log messages (e.g., `[bold green]`, `[blue]`)

**Configuration:**
- Primary: `config/config.yaml` loaded by `ConfigLoader`
- Secrets: `.env` file loaded via `python-dotenv`; `AI_API_KEY` env var overrides `ai.api_key` in YAML
- Runtime: Config can be updated in-memory via hot-commands; `reset_config()` restores to initial YAML state
- Selectors: All CSS selectors for DOM interaction are externalized to `config.yaml` (`selectors` section) for easy maintenance when Xiaohongshu changes its DOM

**Authentication:**
- No programmatic auth; user manually logs in to Xiaohongshu in the browser window opened by Playwright
- Login state is maintained in the browser session (cookies persist in the browser context)

**Validation:**
- `CommentProcessor.process_new_comment`: Validates user and content are non-empty strings
- `ReplyGenerator`: Strips quotes from AI responses; handles empty/None replies
- `MessageSender.send`: Validates text is non-empty before attempting to send

---

*Architecture analysis: 2026-06-16*
