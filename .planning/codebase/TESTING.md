# Testing Patterns

**Analysis Date:** 2026-06-16

## Current State

**Test Framework:**
- None configured. No test runner, no test configuration in `pyproject.toml`, no test dependencies.

**Test Coverage:**
- 0%. No test files exist in the project.

**Test Files:**
- No test files found. No `tests/` directory, no `test_*.py` files, no `*_test.py` files.

**Test Dependencies:**
- Not listed in `pyproject.toml` or `requirements.txt`. No pytest, unittest, or any test framework installed.

## Testing Patterns

**Existing Patterns:**
- None. The project has no tests whatsoever.

**Manual Testing Only:**
- The application requires manual login to Xiaohongshu via browser (`headless=False` in `src/browser_manager.py`)
- Test mode exists via config flag: `behavior.test_mode` (allows host comments to pass through filtering)
- No automated verification of any kind

## Gaps

**Everything is untested:**

| Module | File | Risk | What's Missing |
|--------|------|------|----------------|
| ConfigLoader | `src/config_loader.py` | Medium | YAML parsing, env override, dot-path get, reset, update |
| CommentProcessor | `src/comment_processor.py` | High | Deduplication logic, self-reply filtering, host filtering, context tracking |
| ReplyGenerator | `src/reply_generator.py` | High | AI API calls, timeout handling, quota fallback, response cleanup |
| MessageSender | `src/message_sender.py` | High | Rate limiting, Playwright DOM interaction, failure tracking |
| CommentListener | `src/comment_listener.py` | Medium | JS injection, bridge setup, callback dispatch |
| BrowserManager | `src/browser_manager.py` | Low | Browser lifecycle (hard to unit test) |
| AssistantApp | `main.py` | High | Orchestration, hot commands, metrics, concurrency control |

**Critical Untested Logic:**
1. **Self-reply fuzzy matching** (`src/comment_processor.py:36-46`): String containment and prefix matching could produce false positives/negatives
2. **Deduplication with time window** (`src/comment_processor.py:58-69`): Expiry cleanup and key generation
3. **Rate limiting** (`src/message_sender.py:20-29`): Timestamp window filtering
4. **Hot command parsing** (`main.py:47-69`): Regex matching `[command]` and `【指令】` patterns
5. **AI response cleanup** (`src/reply_generator.py:71-72`): Quote stripping logic

## Recommendations

**Recommended Framework: pytest + pytest-asyncio**

Add to `pyproject.toml`:
```toml
[project.optional-dependencies]
test = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.24.0",
    "pytest-cov>=5.0.0",
]
```

**Test File Structure:**
```
tests/
├── __init__.py
├── test_config_loader.py
├── test_comment_processor.py
├── test_reply_generator.py
├── test_message_sender.py
├── test_comment_listener.py
└── conftest.py          # Shared fixtures (mock config, mock page)
```

**Priority Order for Tests:**

1. **`test_config_loader.py`** (Easiest, pure logic):
   - YAML loading and parsing
   - Dot-path key access with defaults
   - Environment variable override for `ai.api_key`
   - `update_config()` and `reset_config()` behavior
   - Missing config file handling

2. **`test_comment_processor.py`** (Critical business logic):
   - `process_new_comment()` with new, duplicate, host, and self-reply comments
   - Self-reply fuzzy matching (substring, prefix)
   - Deduplication window expiry
   - `get_recent_context()` output format
   - `add_sent_reply()` and filtering

3. **`test_reply_generator.py`** (Mock OpenAI client):
   - Successful reply generation
   - Timeout handling (returns fallback string)
   - Quota exhaustion (returns `None`)
   - Generic error (returns fallback string)
   - Quote stripping from AI responses
   - Runtime instruction injection into prompt

4. **`test_message_sender.py`** (Mock Playwright page):
   - Rate limiting logic (`_can_reply()`)
   - `send()` success path
   - `send()` failure paths (button disabled, textarea not cleared)
   - `is_healthy()` and `reset_failures()`

5. **`test_comment_listener.py`** (Mock Playwright page):
   - `setup_bridge()` idempotency
   - `inject_script()` success/failure
   - `is_active()` evaluation
   - Callback dispatch

**Mock Strategy:**
- Use `unittest.mock.AsyncMock` for Playwright `Page` objects
- Use `unittest.mock.patch` for OpenAI client
- ConfigLoader can use a test YAML dict directly
- For integration tests, use `pytest-httpx` or `respx` to mock HTTP

**Example Test Pattern:**
```python
import pytest
from src.comment_processor import CommentProcessor
from src.config_loader import ConfigLoader

@pytest.fixture
def processor():
    config = ConfigLoader.__new__(ConfigLoader)
    config.config = {
        'behavior': {'max_recent_comments': 5, 'ignore_host_comments': True, 'test_mode': False},
        'deduplication': {'window_seconds': 300},
        'logging': {'level': 'DEBUG', 'file_path': 'logs/test.log'}
    }
    return CommentProcessor(config)

def test_new_comment_accepted(processor):
    result = processor.process_new_comment({'user': 'alice', 'content': 'hello', 'is_host': False})
    assert result is not None
    assert result['user'] == 'alice'

def test_duplicate_comment_filtered(processor):
    processor.process_new_comment({'user': 'alice', 'content': 'hello', 'is_host': False})
    result = processor.process_new_comment({'user': 'alice', 'content': 'hello', 'is_host': False})
    assert result is None
```

**Coverage Target:**
- Unit tests: 80%+ line coverage for `src/` modules
- Focus on business logic, not Playwright DOM interaction
- Integration tests for AI API calls with mocked HTTP

**CI Integration:**
- Add to `pyproject.toml`:
```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

---

*Testing analysis: 2026-06-16*
