# Technical Concerns & Risks

**Analysis Date:** 2026-06-16

## Security Concerns

| Issue | Severity | Location | Impact |
|-------|----------|----------|--------|
| Prompt injection via user comments | HIGH | `src/reply_generator.py:43-58` | Malicious users can inject instructions into the AI prompt by crafting comments that override system behavior |
| No input sanitization before AI processing | HIGH | `src/comment_processor.py:24-87` | Raw user comments are passed directly to the AI prompt without filtering dangerous content |
| Hot command system lacks authentication | MEDIUM | `main.py:46-69` | Commands are only filtered by `is_host` flag from DOM, which could be spoofed if page structure changes |
| Live room ID in config.yaml | LOW | `config/config.yaml:3` | Room ID is exposed in config file (though gitignored, could leak in screenshots or shared configs) |
| No rate limiting on AI API calls | MEDIUM | `src/reply_generator.py:60-86` | Unbounded API calls could lead to unexpected costs or account suspension |

## Reliability Concerns

| Issue | Severity | Location | Impact |
|-------|----------|----------|--------|
| Silent exception swallowing in `is_active()` | HIGH | `src/comment_listener.py:128-130` | Bare `except:` clause catches ALL exceptions including KeyboardInterrupt, SystemExit, and silently returns False. Masks real errors. |
| Unbounded memory growth in `sent_replies` | HIGH | `src/comment_processor.py:22` | `self.sent_replies: Set[str]` grows indefinitely. After hours of operation, this set will consume increasing memory with no cleanup mechanism. |
| Unbounded memory growth in `seen_comments` | MEDIUM | `src/comment_processor.py:13` | While entries expire after `window_seconds`, the cleanup only runs when new comments arrive. If comments stop, old entries persist indefinitely. |
| Hard-coded 2-second processing delay | MEDIUM | `main.py:112` | `await asyncio.sleep(2.0)` in the finally block artificially limits throughput to ~30 comments/minute regardless of actual processing speed. |
| No browser crash recovery | HIGH | `src/browser_manager.py:17-33` | If the browser crashes or is closed, the entire application fails. No automatic restart or reconnection logic. |
| Silent exception in monitor loop | MEDIUM | `main.py:158-160` | `_monitor_and_reinject()` catches all exceptions with bare `except Exception as e` but only sleeps, never logs. Errors are invisible. |
| `_processing_keys` cleanup race condition | MEDIUM | `main.py:71-113` | The key is added before the lock and removed after a sleep. If the coroutine is cancelled during processing, the key may never be removed, permanently blocking that comment. |
| No graceful shutdown handling | MEDIUM | `main.py:187-192` | KeyboardInterrupt is caught but background tasks (metrics, monitor) are not explicitly cancelled. May leave browser processes orphaned. |

## Scalability Concerns

| Issue | Severity | Location | Impact |
|-------|----------|----------|--------|
| Single-threaded comment processing | MEDIUM | `main.py:40-113` | All comments are processed sequentially through `_handle_new_comment`. High-velocity chats will queue up and responses will be delayed. |
| Inline deduplication cleanup | LOW | `src/comment_processor.py:63-65` | Expired key cleanup runs synchronously during comment processing. With large `window_seconds` and high volume, this O(n) scan becomes a bottleneck. |
| No AI response caching | LOW | `src/reply_generator.py:34-86` | Similar or identical questions always trigger a new API call. No caching mechanism for repeated queries. |
| Fixed context window size | LOW | `src/comment_processor.py:15` | `max_recent_comments` defaults to 5 with no dynamic adjustment based on conversation complexity or token limits. |

## Maintainability Concerns

| Issue | Severity | Location | Impact |
|-------|----------|----------|--------|
| Zero test coverage | HIGH | Project root | No test files exist anywhere in the project. No unit tests, integration tests, or end-to-end tests. Changes cannot be validated automatically. |
| No configuration validation | MEDIUM | `src/config_loader.py:15-23` | Config is loaded with `yaml.safe_load()` but never validated against a schema. Missing or malformed keys cause runtime failures far from the source. |
| Hardcoded AI prompt | MEDIUM | `src/reply_generator.py:43-58` | The entire system prompt is embedded in Python code. Changing the prompt requires code changes and redeployment. |
| Version mismatch between requirements.txt and pyproject.toml | MEDIUM | `requirements.txt` vs `pyproject.toml` | `requirements.txt` specifies `playwright==1.49.1` and `openai==1.58.1`, while `pyproject.toml` specifies `playwright>=1.57.0` and `openai>=2.13.0`. These are incompatible version ranges. |
| No structured error types | LOW | All source files | All errors are generic `Exception`. No custom exception hierarchy makes it impossible to handle specific failure modes programmatically. |
| Unused import | LOW | `src/comment_listener.py:2` | `import json` is imported but never used. |

## Technical Debt

| Item | Location | Effort to Fix |
|------|----------|---------------|
| Add comprehensive test suite | Project root | HIGH - 2-3 days. Need unit tests for all modules, integration tests for browser automation, mock tests for AI API. |
| Implement proper error hierarchy | `src/` directory | MEDIUM - 1 day. Create custom exceptions for ConfigError, BrowserError, AIError, etc. |
| Add configuration schema validation | `src/config_loader.py` | MEDIUM - 0.5 day. Use pydantic or jsonschema to validate config on load. |
| Extract AI prompt to external template | `src/reply_generator.py` | LOW - 0.5 day. Move prompt to a Jinja2 template or YAML file. |
| Fix version pinning consistency | `requirements.txt`, `pyproject.toml` | LOW - 0.5 hour. Align versions or remove one of the files. |
| Add memory management for sent_replies | `src/comment_processor.py` | LOW - 0.5 day. Implement LRU cache or time-based expiration for sent_replies set. |
| Replace bare except clauses | `src/comment_listener.py:128-130` | LOW - 15 minutes. Change to `except Exception as e` with proper logging. |

## Browser Automation Risks

### Selector Fragility

**CRITICAL RISK**: The entire system depends on CSS selectors that match Xiaohongshu's current DOM structure:

| Selector | File | Risk Level | Notes |
|----------|------|------------|-------|
| `.comments` | `config/config.yaml:37` | HIGH | Generic class name, likely to change in any UI update |
| `.comment-list-item` | `config/config.yaml:38` | HIGH | Depends on Xiaohongshu's component naming convention |
| `.live-tag` | `config/config.yaml:39` | MEDIUM | Used to identify host comments |
| `span[style*="rgba(0, 0, 0, 0.45)"]` | `config/config.yaml:40` | **CRITICAL** | Matches inline styles - EXTREMELY fragile. Any CSS change breaks user detection. |
| `span[style*="rgba(0, 0, 0, 0.85)"]` | `config/config.yaml:41` | **CRITICAL** | Same as above - style-based selectors are the most fragile possible pattern. |
| `textarea.d-text` | `config/config.yaml:42` | HIGH | Component class name could change |
| `button.d-button:has-text("发送")` | `config/config.yaml:43` | MEDIUM | Text content is more stable but localization changes would break it |

**Mitigation**: Selectors are externalized to config.yaml (good), but no fallback selectors or version detection exists.

### Page Structure Dependencies

- **URL-based room detection** (`main.py:141`): Relies on `room_id=` parameter being present in URL. If Xiaohongshu changes URL structure, navigation detection fails silently.
- **JS bridge registration** (`src/comment_listener.py:33`): `expose_function` can only be called once per page. If page navigates, bridge must be re-established but `_bridge_setup` flag doesn't reset.
- **MutationObserver assumption** (`src/comment_listener.py:67-97`): Assumes comments are added via DOM manipulation. If Xiaohongshu switches to virtual scrolling or canvas rendering, observer will never fire.

### Session Management

- No session persistence. If browser crashes, all state (seen comments, sent replies, metrics) is lost.
- No cookie/session backup. User must manually log in every time.
- No detection of session expiry. If login expires during operation, all send operations fail silently.

## AI API Risks

### Failure Handling

| Scenario | Current Behavior | Risk |
|----------|------------------|------|
| API timeout (30s) | Returns hardcoded fallback: "主播正在专心学习，稍后回复你哦～" | Users see identical message for all timeouts, appears robotic |
| Quota exhausted | Returns `None`, no reply sent | Silent failure - no notification to operator |
| Network error | Returns generic fallback: "感谢关注！" | Uninformative response, doesn't address user's question |
| Rate limit (429) | Not specifically handled | Falls through to generic exception handler |
| Invalid response format | `response.choices[0].message.content` will throw IndexError | No validation of API response structure |

### Cost Controls

- **No token budget**: No daily/monthly spend limit configured.
- **No cost tracking**: No logging of tokens used or estimated costs.
- **No circuit breaker**: If API starts returning errors, system continues making requests indefinitely.
- **Aggressive timeout**: 30-second timeout may cause retries on slow responses, doubling costs.

### Response Quality

- **No response validation**: AI can return anything (including harmful content, competitor mentions, etc.) and it's sent directly to livestream.
- **No length enforcement**: Prompt says "不超过30字" but this is not enforced programmatically. AI may return longer responses.
- **No content filtering**: No profanity filter, no brand safety checks, no regulatory compliance checks.
- **Fuzzy self-reply matching is fragile** (`src/comment_processor.py:37-46`): The `content[:10] in sent` heuristic will miss truncated replies longer than 10 characters or false-match short comments.

### Fallback Strategy

Current fallbacks are hardcoded strings that don't scale:
- Timeout fallback: "主播正在专心学习，稍后回复你哦～"
- Generic fallback: "感谢关注！"

No configurable fallback chain, no fallback rotation to avoid repetition.

## Recommended Priorities

1. **CRITICAL: Add input sanitization and response validation** - Before sending user comments to AI or AI responses to livestream, implement content filtering. This prevents prompt injection attacks and ensures brand safety. Estimated effort: 1 day.

2. **CRITICAL: Fix silent exception handling** - Replace all bare `except:` clauses with `except Exception as e` and add proper logging. Specifically fix `src/comment_listener.py:128-130` and `src/main.py:158-160`. Estimated effort: 30 minutes.

3. **HIGH: Add memory management for sent_replies** - Implement time-based expiration (e.g., LRU cache with 1-hour TTL) for `self.sent_replies` in `src/comment_processor.py`. Without this, long-running sessions will eventually exhaust memory. Estimated effort: 0.5 day.

4. **HIGH: Implement basic test suite** - At minimum, add unit tests for `CommentProcessor` (deduplication logic), `ReplyGenerator` (prompt formatting), and `ConfigLoader` (validation). Estimated effort: 2 days.

5. **HIGH: Add browser crash recovery** - Implement automatic browser restart with state preservation in `src/browser_manager.py`. Detect page crashes and re-initialize the listener. Estimated effort: 1 day.

6. **MEDIUM: Add AI API circuit breaker** - Implement exponential backoff and circuit breaker pattern in `src/reply_generator.py` to prevent cascading failures and cost overruns. Estimated effort: 0.5 day.

7. **MEDIUM: Fix version pinning inconsistency** - Align `requirements.txt` and `pyproject.toml` versions. Decide on one dependency management approach. Estimated effort: 15 minutes.

8. **MEDIUM: Add configuration validation** - Use pydantic or jsonschema to validate `config/config.yaml` on startup. Fail fast on missing required fields. Estimated effort: 0.5 day.

9. **LOW: Extract AI prompt to external template** - Move the prompt from `src/reply_generator.py:43-58` to a Jinja2 template file. Enable prompt iteration without code changes. Estimated effort: 0.5 day.

10. **LOW: Add structured logging and metrics export** - Current metrics are logged to console only. Add Prometheus metrics or structured JSON logging for operational monitoring. Estimated effort: 1 day.

---

*Concerns audit: 2026-06-16*
