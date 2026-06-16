# Codebase Structure

**Analysis Date:** 2026-06-16

## Directory Layout

```
penggen/
├── main.py                    # Application entry point and orchestrator (AssistantApp class)
├── src/                       # Core application modules
│   ├── __init__.py            # Empty package marker
│   ├── browser_manager.py     # Playwright browser lifecycle management
│   ├── comment_listener.py    # JS injection + MutationObserver bridge for comment detection
│   ├── comment_processor.py   # Comment filtering, deduplication, and context management
│   ├── config_loader.py       # YAML config loader with .env overlay and runtime mutation
│   ├── logger.py              # Logger factory (Rich console + file handlers)
│   ├── message_sender.py      # Browser-automated message sending with rate limiting
│   └── reply_generator.py     # AI reply generation via OpenAI-compatible API
├── config/                    # Configuration files
│   ├── config.yaml            # Main config (live URL, AI settings, selectors, behavior)
│   └── config.yaml.example    # Example config template (committed to git)
├── docs/                      # Documentation
│   └── 00.md                  # Project notes/design document
├── logs/                      # Runtime log files (gitignored)
│   └── assistant.log          # Main log file
├── .planning/                 # Planning and analysis documents
│   └── codebase/              # Codebase analysis docs (ARCHITECTURE.md, STRUCTURE.md)
├── .env                       # Environment variables - secrets (gitignored)
├── .gitignore                 # Git ignore rules
├── .python-version            # Python version pin (contains "3.11" or similar)
├── pyproject.toml             # Project metadata and dependencies (uv/pip)
├── requirements.txt           # Pinned dependency versions
├── uv.lock                    # uv lockfile for reproducible installs
├── README.md                  # Project documentation in Chinese
└── claude_code_env.sh         # Shell environment setup script
```

## Module Dependency Graph

```
main.py (AssistantApp)
  ├── src/config_loader.py      (ConfigLoader)
  ├── src/logger.py             (setup_logger)
  ├── src/browser_manager.py    (BrowserManager)
  │     ├── src/config_loader.py
  │     └── src/logger.py
  ├── src/comment_processor.py  (CommentProcessor)
  │     ├── src/config_loader.py
  │     └── src/logger.py
  ├── src/comment_listener.py   (CommentListener)
  │     ├── src/config_loader.py
  │     ├── src/logger.py
  │     └── src/comment_processor.py
  ├── src/reply_generator.py    (ReplyGenerator)
  │     ├── src/config_loader.py
  │     └── src/logger.py
  └── src/message_sender.py     (MessageSender)
        ├── src/config_loader.py
        └── src/logger.py
```

**External dependencies (from `pyproject.toml`):**
- `openai>=2.13.0` - AsyncOpenAI client for AI API calls
- `playwright>=1.57.0` - Browser automation
- `pyyaml>=6.0.3` - YAML config parsing
- `rich>=14.2.0` - Rich console logging
- `python-dotenv>=1.0.1` - `.env` file loading

## Entry Points

**`main.py`:**
- The single entry point. Contains the `AssistantApp` class that orchestrates the entire system
- Bootstrap sequence in `AssistantApp.run()`:
  1. `BrowserManager.start()` - Opens Chromium, navigates to live URL, waits for manual login via `input()`
  2. Creates `MessageSender` and `CommentListener` (they need the browser `Page` object)
  3. `CommentListener.setup_bridge()` - Exposes `onNewComment` Python function to JS context
  4. Sets callback: `listener.set_callback(self._handle_new_comment)`
  5. Starts two background tasks via `asyncio.gather`:
     - `_report_metrics()` - Logs stats every 5 minutes
     - `_monitor_and_reinject()` - Checks every 3s that the JS listener is active; re-injects if needed
- Run command: `uv run main.py` or `python main.py`

## Configuration Files

**`config/config.yaml`** (gitignored, user-specific):
- `live.url` - Xiaohongshu live control page URL with `room_id`
- `ai.base_url` - AI API endpoint (SiliconFlow, ZhiPu, or any OpenAI-compatible)
- `ai.model` - Model name (e.g., `deepseek-ai/DeepSeek-V3.1`)
- `ai.max_tokens`, `ai.temperature` - Generation parameters
- `host.name`, `host.status` - Host identity and current activity (used in AI prompt)
- `behavior.test_mode` - When true, host comments are not filtered
- `behavior.max_recent_comments` - Number of recent comments to include as AI context (default: 5)
- `behavior.max_replies_per_minute` - Rate limit (default: 5)
- `behavior.reply_delay` - Seconds to wait after sending before verifying (default: 1.5)
- `behavior.ignore_host_comments` - Whether to skip host comments (default: true)
- `deduplication.window_seconds` - Time window for duplicate detection (default: 300s)
- `selectors.*` - CSS selectors for DOM interaction (comments container, comment items, host tag, user/content spans, textarea, send button)
- `logging.level` - Log level (DEBUG/INFO/WARNING/ERROR)
- `logging.file_path` - Log file path (default: `logs/assistant.log`)

**`config/config.yaml.example`** (committed to git):
- Template version of `config.yaml` without real URLs or sensitive values
- Serves as documentation for config structure

**`.env`** (gitignored):
- `AI_API_KEY` - API key for AI service; overrides `ai.api_key` in YAML via `ConfigLoader.get()`

**`.python-version`:**
- Specifies Python version requirement (matches `pyproject.toml` `requires-python: ">=3.11"`)

**`pyproject.toml`:**
- Project metadata, Python version requirement, and dependency list
- Used by `uv` for dependency resolution and lockfile generation

**`requirements.txt`:**
- Pinned dependency versions for environments that don't use `uv`

## Naming Conventions

**Files:**
- All lowercase with underscores: `browser_manager.py`, `comment_listener.py`, `reply_generator.py`
- No numbered prefixes, no camelCase

**Directories:**
- All lowercase: `src/`, `config/`, `docs/`, `logs/`

**Classes:**
- PascalCase: `AssistantApp`, `BrowserManager`, `CommentListener`, `CommentProcessor`, `ReplyGenerator`, `MessageSender`, `ConfigLoader`

**Functions and methods:**
- snake_case: `setup_logger()`, `process_new_comment()`, `generate_reply()`
- Private methods prefixed with underscore: `_handle_new_comment()`, `_monitor_and_reinject()`, `_report_metrics()`, `_on_js_comment()`

**Variables:**
- snake_case: `seen_comments`, `sent_replies`, `recent_comments`, `reply_timestamps`
- Private attributes prefixed with underscore: `_processing_keys`, `_seen_lock`, `_bridge_setup`

## Where to Add New Code

**New AI provider or model support:**
- Modify `src/reply_generator.py` - The `AsyncOpenAI` client already supports any OpenAI-compatible endpoint; change `base_url` and `model` in config

**New comment filter or processing rule:**
- Add logic to `src/comment_processor.py` in the `process_new_comment()` method
- Return `None` to suppress the comment, or return the comment dict to pass it through

**New hot-command:**
- Add a new `elif` branch in `main.py` `_handle_new_comment()` (around line 54-67)
- Follow the existing pattern: check `cmd` value, perform action, return

**New background task:**
- Add an async method to `AssistantApp` in `main.py`
- Add it to the `asyncio.gather()` call in `run()` (around line 182)

**New configuration option:**
- Add to `config/config.yaml` and `config/config.yaml.example`
- Access via `self.config.get('section.key', default)` in any component

**New browser interaction (e.g., liking, following):**
- Create a new module in `src/` following the pattern of `message_sender.py`
- Accept `Page` and `ConfigLoader` in constructor
- Use `self.page` for Playwright interactions and `self.config.selectors` for CSS selectors

## Special Directories

**`logs/`:**
- Purpose: Runtime log output
- Generated: Yes (by `src/logger.py`)
- Committed: No (gitignored)

**`config/config.yaml`:**
- Purpose: User-specific runtime configuration
- Generated: No (user-edited)
- Committed: No (gitignored; `config.yaml.example` is committed instead)

**`.planning/`:**
- Purpose: Planning and analysis documents
- Generated: No (manually created)
- Committed: Yes (intended for project management)

---

*Structure analysis: 2026-06-16*
