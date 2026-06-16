# Coding Conventions

**Analysis Date:** 2026-06-16

## Naming Patterns

**Files:**
- All files use `snake_case.py` naming: `comment_listener.py`, `browser_manager.py`, `config_loader.py`
- One class per file, filename matches class name in snake_case

**Classes:**
- PascalCase: `AssistantApp`, `BrowserManager`, `CommentListener`, `CommentProcessor`, `MessageSender`, `ReplyGenerator`, `ConfigLoader`
- Each class is in its own file under `src/`

**Functions/Methods:**
- snake_case: `_handle_new_comment`, `set_callback`, `setup_bridge`, `process_new_comment`
- Private methods prefixed with underscore: `_on_js_comment`, `_format_recent_comments`, `_handle_new_comment`
- Properties use snake_case: `live_url`, `ai_config`, `host_info`

**Variables:**
- snake_case: `self.config`, `self.logger`, `self.page`, `self.callback`
- Private instance attributes: `_processing_keys`, `_seen_lock`, `_bridge_setup`
- Constants/Config values: `max_per_minute`, `reply_delay`, `window_seconds`

**Type Hints:**
- Used on method signatures: `async def send(self, text: str) -> bool`, `def get(self, key_path: str, default: Any = None) -> Any`
- Container types from `typing` module: `Dict[str, Any]`, `List[Dict]`, `Set[str]`, `Optional[Dict]`

## File Organization

**Import Order (per file):**
1. Standard library (`import asyncio`, `import time`, `import re`, `import os`, `import json`)
2. Third-party (`from playwright.async_api import Page`, `from openai import AsyncOpenAI`, `from rich.logging import RichHandler`, `import yaml`)
3. Local imports (`from src.config_loader import ConfigLoader`, `from src.logger import setup_logger`)

**Class Structure (consistent pattern):**
```python
class ClassName:
    def __init__(self, ...):
        # Dependencies injected via constructor
        self.config = config
        self.logger = setup_logger("ClassName", level=..., file_path=...)
        # Instance state initialization

    # Public methods first
    # Private methods (_-prefixed) last
```

**Module Layout:**
- `main.py` at root: Contains `AssistantApp` orchestrator class and `if __name__ == "__main__"` entry point
- `src/` package: One class per file, focused on single responsibility
- `src/__init__.py`: Empty file (package marker only)
- `src/logger.py`: Utility module with `setup_logger()` function, not a class

## Error Handling Patterns

**General Pattern:**
```python
try:
    # Operation
    result = await some_operation()
    return result
except SpecificException as e:
    self.logger.error(f"Descriptive message: {e}")
    return fallback_value
except Exception as e:
    self.logger.exception(f"Unexpected error: {e}")
```

**Specific Patterns:**
- Catch specific exceptions first (`asyncio.TimeoutError`, `APITimeoutError`), then broad `Exception`
- Use `self.logger.exception()` for unexpected errors (includes traceback)
- Use `self.logger.error()` or `self.logger.warning()` for expected failures
- Return `None` for API quota exhaustion (signals no reply)
- Return fallback string for generic errors: `"感谢关注！"`
- Return `False` on operation failure (e.g., `send()` returns `bool`)
- Silent exception swallowing only in `_monitor_and_reinject` background loop (acceptable for transient Playwright errors)

**Validation:**
- Early returns for invalid input: `if not user or not content: return None`
- Check preconditions: `if not text: return False`, `if not self._bridge_setup: await self.setup_bridge()`

## Async Patterns

**Concurrency Control:**
- `asyncio.Lock()` for deduplication in `main.py`: `self._seen_lock = asyncio.Lock()`
- Used with `async with self._seen_lock:` context manager
- Set-based deduplication: `self._processing_keys: Set[str] = set()`
- Cleanup in `finally` block: `self._processing_keys.discard(key)`

**Task Management:**
- `asyncio.gather()` for parallel background tasks in `run()`
- `asyncio.sleep()` for delays and polling intervals
- `asyncio.get_event_loop().run_in_executor(None, input)` for blocking terminal input

**Async Method Pattern:**
```python
async def method_name(self, ...) -> ReturnType:
    try:
        result = await some_async_call()
        return result
    except Exception as e:
        self.logger.error(f"Error: {e}")
        return fallback
```

## Configuration Patterns

**Loading:**
- YAML file loaded via `ConfigLoader` class at `config/config.yaml`
- `.env` file loaded via `python-dotenv` in `ConfigLoader.__init__()`
- Environment variables override sensitive config (e.g., `AI_API_KEY` env var overrides `ai.api_key` YAML key)

**Access:**
- Dot-notation key paths: `config.get('behavior.max_replies_per_minute', 5)`
- Property shortcuts: `config.live_url`, `config.ai_config`, `config.selectors`
- Default values always provided: `config.get('key', default_value)`

**Runtime Modification:**
- Hot commands from host comments can update config: `self.config.update_config('host.status', args)`
- Reset to initial state: `self.config.reset_config()`
- Runtime instruction override: `self.reply_gen.set_runtime_instruction(args)`

## Logging Patterns

**Framework:**
- `src/logger.py` provides `setup_logger()` factory function
- Console: `rich.logging.RichHandler` with colored output and rich tracebacks
- File: Standard `logging.FileHandler` to `logs/assistant.log`
- Both handlers at same log level

**Logger Instantiation (every class):**
```python
self.logger = setup_logger("ClassName",
                          level=config.get('logging.level', 'INFO'),
                          file_path=config.get('logging.file_path', 'logs/assistant.log'))
```

**Log Levels:**
- `logger.info()`: Successful operations, status updates, metrics reports
- `logger.warning()`: Rate limits, non-critical failures, navigation issues
- `logger.error()`: API errors, send failures
- `logger.debug()`: Listener status, filtered comments, injection attempts
- `logger.exception()`: Unexpected errors with full traceback

**Message Style:**
- Emoji prefixes for visual scanning: `🚀`, `✅`, `⚠️`, `❌`, `✨`
- Rich markup for colored text: `[bold green]AI Success[/bold green]`
- Chinese for user-facing messages: `"收到评论: {count} 条"`
- English for technical messages: `"Failed to setup bridge: {e}"`

## Code Style

**Type Hints:**
- All method signatures have type hints
- Return types always specified
- Uses `typing` module for complex types: `Dict`, `List`, `Set`, `Optional`, `Any`

**Docstrings:**
- Brief single-line docstrings on non-obvious methods
- No docstrings on straightforward methods
- Inline comments for complex logic blocks (marked with `# ---` separators)

**Comments:**
- Chinese comments for domain-specific logic (e.g., `# 加载 .env 文件中的环境变量`)
- English comments for technical explanations
- Section separators: `# --- Hot Command Control ---`

**Function Size:**
- Most methods: 15-40 lines
- Longest method: `inject_script()` at ~70 lines (JavaScript template string)
- `run()` in `AssistantApp`: ~30 lines orchestrating multiple async operations

---

*Convention analysis: 2026-06-16*
