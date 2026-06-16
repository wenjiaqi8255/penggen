# External Integrations

**Analysis Date:** 2026-06-16

## APIs & External Services

**AI Language Model (OpenAI-Compatible):**
- Zhipu AI (GLM) - Default provider for reply generation
  - Endpoint: `https://open.bigmodel.cn/api/paas/v4/`
  - Model: `glm-4-flash`
  - Client: `openai` SDK (`AsyncOpenAI` in `src/reply_generator.py`)
  - Auth: `AI_API_KEY` env var or `ai.api_key` in config
  - Timeout: 30 seconds per request

- SiliconFlow (DeepSeek) - Alternative provider
  - Endpoint: `https://api.siliconflow.com/v1`
  - Model: `deepseek-ai/DeepSeek-V3`
  - Same client, different `base_url` in config

- Any OpenAI-compatible API - Supported by changing `ai.base_url` in `config/config.yaml`

**Request Details:**
- Async HTTP via `httpx` (transitive dependency of `openai` SDK)
- Single-turn chat completions (no conversation history sent to API)
- Max tokens: 100 (configurable)
- Temperature: 0.7 (configurable)
- Fallback responses on timeout: "主播正在专心学习，稍后回复你哦～"
- Fallback responses on generic error: "感谢关注！"
- No reply on quota exhaustion (returns None)

## Browser/Client Integrations

**Xiaohongshu (Little Red Book) Live Platform:**
- URL pattern: `https://ark.xiaohongshu.com/live_center_control?room_id={ID}`
- Automation: Playwright Chromium (headed mode, `headless=False`)
- Login: Manual user login required before automation starts
- Page interaction via CSS selectors (externalized in config)

**DOM Observation (`src/comment_listener.py`):**
- JavaScript `MutationObserver` injected into live page
- Monitors `comments_container` selector for new child nodes
- Extracts: `user_span`, `content_span`, `host_tag` from each comment node
- Python-JS bridge via `page.expose_function("onNewComment", callback)`
- Self-healing: auto-reinjects script if listener becomes inactive (checked every 3 seconds)
- Deduplication via `data-ai-processed` attribute on DOM nodes

**Message Sending (`src/message_sender.py`):**
- Fills `textarea` selector with reply text
- Dispatches `input` event for SPA framework compatibility
- Waits for `send_button` to be enabled (not disabled)
- Clicks send button
- Verifies textarea cleared after send
- Rate limiting: max 5 replies/minute (configurable)
- Health check: marks unhealthy after 3 consecutive failures

**CSS Selectors (config-driven, `config/config.yaml`):**
- `selectors.comments_container` - Container for comment list
- `selectors.comment_item` - Individual comment element
- `selectors.user_span` - Username text element
- `selectors.content_span` - Comment content element
- `selectors.host_tag` - Host indicator element
- `selectors.textarea` - Reply input field
- `selectors.send_button` - Send button

## File System

**Configuration Files:**
- `config/config.yaml` - Main runtime configuration (gitignored)
- `config/config.yaml.example` - Committed example template
- `.env` - Environment variables, API key (gitignored)

**Log Files:**
- `logs/assistant.log` - Application log (auto-created, gitignored)
- `logs/screenshot.png` - Debug screenshots (via `BrowserManager.screenshot()`)
- Log format: `%(asctime)s - %(name)s - %(levelname)s - %(message)s`
- Console output: Rich-formatted with markup support

**Data Persistence:**
- No database - all state is in-memory
- `CommentProcessor.seen_comments` - Dict of dedup keys to timestamps (5-minute window)
- `CommentProcessor.sent_replies` - Set of AI's own sent messages (fuzzy self-loop prevention)
- `CommentProcessor.recent_comments` - List of last 5 comments (context for AI)
- `MessageSender.reply_timestamps` - List of send timestamps (rate limiting)
- `AssistantApp.metrics` - Runtime statistics (total comments, replies, errors)
- No persistence across restarts

## Environment Variables

| Variable | Required | Purpose | Default |
|----------|----------|---------|---------|
| `AI_API_KEY` | Yes | API key for AI service (Zhipu, SiliconFlow, etc.) | None - must be set in `.env` |

**Note:** Only `AI_API_KEY` is read from environment. All other configuration is in `config/config.yaml`. The `ConfigLoader.get()` method checks env var override specifically for `ai.api_key` path.

## Monitoring & Observability

**Logging:**
- Framework: Python `logging` module with `rich.logging.RichHandler`
- Dual output: console (Rich-formatted) + file (`logs/assistant.log`)
- Log level: configurable via `config.yaml` (default: INFO)
- Each module creates its own named logger: `Main`, `BrowserManager`, `CommentListener`, `CommentProcessor`, `ReplyGenerator`, `MessageSender`

**Metrics (in-memory, `main.py`):**
- `total_comments` - Comments received
- `replies_generated` - Successful AI replies
- `replies_sent` - Successfully sent replies
- `failed_sends` - Send failures
- `api_errors` - AI API errors
- Reported to log every 5 minutes via `_report_metrics()`

**Error Tracking:**
- No external error tracking service
- Errors logged to file and console
- AI API timeout/error triggers fallback responses
- Browser navigation issues logged as warnings

## CI/CD & Deployment

**Hosting:**
- Local desktop execution only
- No containerization (Docker, etc.)
- No cloud deployment detected

**CI Pipeline:**
- None detected
- No test framework configured
- No linting/formatting tools configured

## Webhooks & Callbacks

**Incoming:**
- None

**Outgoing:**
- None

## Hot Command Control

**Runtime Control via Live Comments (`main.py`):**
- Host can send bracketed commands in live chat
- Format: `[command] args` or `【command】args`
- Commands:
  - `[status] <text>` - Update host status in config
  - `[prompt] <text>` - Set runtime AI instruction override
  - `[reset]` - Reset all runtime changes to initial config
- Only recognized when `is_host=True` from comment metadata
- Commands are intercepted before AI reply generation

---

*Integration audit: 2026-06-16*
