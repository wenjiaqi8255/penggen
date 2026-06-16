# Xiaohongshu (Little Red Book) Platform Research

**Researched:** 2026-06-16
**Overall Confidence:** MEDIUM-HIGH (based on code analysis and official documentation)

---

## 1. Platform Overview

### What is Xiaohongshu?

Xiaohongshu (小红书, "Little Red Book"), also known internationally as **RED** or **RedNote**, is a Chinese social media and e-commerce platform operated by **行吟信息科技（上海）有限公司 (Xingyin Information Technology (Shanghai) Co., Ltd.)**. The platform combines social media content sharing with integrated e-commerce, often described as a hybrid of Instagram, Pinterest, and Amazon.

### Key Platform URLs

| Component | URL |
|-----------|-----|
| Main Website | `https://www.xiaohongshu.com` |
| International | `https://webapi.rednote.com` |
| Creator Platform | `https://creator.xiaohongshu.com` |
| Ad Platform | `https://ad.xiaohongshu.com` (聚光/Juguang) |
| Open Platform | `https://open.xiaohongshu.com` |
| Livestream List | `https://www.xiaohongshu.com/livelist` |

### User Base & Growth

- One of China's largest lifestyle social platforms
- Strong presence in beauty, fashion, travel, food, and lifestyle content
- Growing livestream e-commerce sector
- International expansion through "RedNote" brand

---

## 2. Livestream Platform Features

### Livestream Categories

XHS organizes livestreams into six main categories:

| Category | Chinese | Description |
|----------|---------|-------------|
| Gaming | 游戏 | Game streaming and esports |
| Talent & Beauty | 才艺颜值 | Performance, beauty tutorials |
| Life Sharing | 生活分享 | Daily life, vlogs |
| Hobbies & Crafts | 兴趣手工 | DIY, crafting, hobbies |
| Tech & Finance | 科技财经 | Technology discussions, finance |
| Sports & Outdoor | 运动户外 | Fitness, outdoor activities |

### Livestream URL Structure

```
https://www.xiaohongshu.com/livelist?channel_id={id}&channel_type={type}
```

**Channel Types:**
- `web_live_tab` - Main livestream tab
- `web_live_list` - Livestream list view
- `homefeed_recommend` - Recommended in home feed

### Livestream Features (Known)

- Real-time chat/comments
- Product linking for e-commerce
- Gift/reward system
- Creator tools via `creator.xiaohongshu.com`
- Integration with note (笔记) content format

### Livestream Technical Architecture (Inferred)

- SPA (Single Page Application) frontend
- Real-time communication (likely WebSocket, unconfirmed)
- CDN-based video delivery
- Token-based access control (`xsec_token`, `xsec_source`)

---

## 3. API Availability

### Official APIs

**Status: LIMITED PUBLIC ACCESS**

XHS does **NOT** offer a comprehensive public developer API like Twitter/X or YouTube. What exists:

#### Open Platform (`open.xiaohongshu.com`)

- Primarily for **e-commerce merchants**
- Mini-program development support
- Brand/merchant integration tools
- **No public livestream API documentation found**
- Limited to business/commercial use cases

#### Ad Platform (`ad.xiaohongshu.com`)

- 聚光 (Juguang) advertising platform
- Ad placement and analytics APIs
- Not for content/livestream automation

### Unofficial/API (Reverse-Engineered)

The community has reverse-engineered XHS's internal APIs. Key details:

#### API Endpoints (from MediaCrawler)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/sns/web/v1/search/notes` | POST | Search notes by keyword |
| `/api/sns/web/v1/feed` | POST | Get note detail by ID |
| `/api/sns/web/v2/comment/page` | GET | Fetch first-level comments |
| `/api/sns/web/v2/comment/sub/page` | GET | Fetch sub-comments |
| `/api/sns/web/v1/user_posted` | GET | Get creator's published notes |
| `/api/sns/web/v1/user/selfinfo` | GET | Query current user info |
| `/api/sns/web/short_url` | POST | Get note's shortened URL |

**API Host:** `edith.xiaohongshu.com` (domestic) / `webapi.rednote.com` (international)

**Note:** No livestream-specific API endpoints have been publicly documented in the tools examined.

---

## 4. Signing & Authentication Mechanism

### The x-s / x-t Signature System

XHS uses a complex signing mechanism for API requests:

#### Required Headers

| Header | Description |
|--------|-------------|
| `x-s` | Request signature |
| `x-t` | Timestamp |
| `x-s-common` | Base64-encoded platform metadata |
| `x-b3-traceid` | Random 16-char hex trace ID |

#### x-s-common Structure

The `x-s-common` header is a JSON object containing:

```json
{
  "x5": "{a1 cookie value}",
  "x6": "{timestamp}",
  "x7": "{x_s signature}",
  "x8": "{b1 from localStorage}",
  "x9": "{CRC checksum}",
  "x0": "1",
  "x1": "4.2.2",
  "x4": "4.74.0",
  "x2": "Mac OS",
  "x3": "xhs-pc-web"
}
```

#### Signing Process

1. Generate timestamp (`x-t`)
2. Generate `x-s` signature (complex, JS-based)
3. Compute CRC-like checksum via `mrc()` function
4. Encode with custom base64 (shuffled alphabet)
5. Attach all headers to request

#### Critical Cookie Fields

| Cookie | Purpose |
|--------|---------|
| `a1` | Primary identifier, used in signing |
| `web_session` | Authentication session |
| `webId` | User/device identifier |

**Important:** For multi-account use, the `a1` field must be consistent across accounts to avoid signature errors.

### How Tools Handle Signing

**MediaCrawler Approach:**
- Uses Playwright to run in a real browser context
- Executes XHS's own JavaScript signing functions
- No need to reverse-engineer the signing algorithm
- CDP (Chrome DevTools Protocol) mode connects to user's real browser

**xhs Python Package Approach:**
- Runs a Flask + gevent signing server
- Uses Playwright with stealth.min.js
- Provides signing as a service (Docker: `reajason/xhs-api:latest`)
- Separates signing from request logic

---

## 5. Anti-Bot Measures

### Known Detection Mechanisms

| Mechanism | Description | Severity |
|-----------|-------------|----------|
| **Device Fingerprinting** | Canvas, WebGL, audio context fingerprinting | HIGH |
| **Signature Validation** | x-s, x-t, x-s-common must be valid | HIGH |
| **Rate Limiting** | Aggressive throttling, CAPTCHA triggers | MEDIUM |
| **Behavioral Analysis** | Detects non-human patterns (scrolling, clicks) | HIGH |
| **Cookie/Session Validation** | Requires valid web_session | HIGH |
| **JS Challenge Pages** | Client-side JavaScript execution challenges | MEDIUM |
| **IP Reputation** | Blocks proxy/VPN/datacenter IPs | MEDIUM |
| **AI Operation Detection** | Detects automated browsing patterns | HIGH |

### Recent Anti-Bot Developments (2025-2026)

**Critical Finding:** XHS has strengthened its anti-bot system significantly. Recent reports (MediaCrawler Issue #915) indicate:

> "只是在小红书上查看帖子和下载视频，被系统提示检查到AI操作"
> (Just viewing posts and downloading videos on Xiaohongshu triggered AI operation detection)

This means:
- Even passive browsing can trigger detection
- The system detects "AI operations" specifically
- Traditional stealth approaches may no longer work
- The issue remains unresolved in the community

### Anti-Bot Evasion Strategies (Used by Tools)

#### 1. CDP Mode (Chrome DevTools Protocol)

**Best anti-detection approach:**
- Connects to user's real Chrome/Edge browser
- Uses genuine cookies, extensions, browsing history
- Appears as normal user activity
- Requires user to enable remote debugging

#### 2. Stealth Plugins

- `stealth.min.js` injected via Playwright
- Patches browser fingerprinting APIs
- Hides automation indicators

#### 3. Session Management

- Login state caching (avoid repeated logins)
- Cookie persistence across sessions
- QR code authentication (user-initiated)

#### 4. Request Throttling

- `MAX_CONCURRENCY_NUM = 1` (single thread)
- `CRAWLER_MAX_SLEEP_SEC = 2` (2-second delays)
- Configurable crawl intervals
- Random delay injection

#### 5. Manual Intervention

- `HEADLESS = False` recommended
- User handles CAPTCHAs manually
- Sliding verification codes require human interaction

---

## 6. Web Interface & DOM Structure

### Main Site Structure

XHS is a **Single Page Application (SPA)** with:

- Client-side routing
- Dynamic content loading
- Waterfall/masonry layout for feeds
- Token-based access control (`xsec_token`, `xsec_source`)

### Content URLs

**Note URLs:**
```
https://www.xiaohongshu.com/explore/{note_id}?xsec_token={token}&xsec_source={source}
```

**Creator Profile URLs:**
```
https://www.xiaohongshu.com/user/profile/{user_id}?xsec_token={token}&xsec_source={source}
```

### Image CDN

Four CDN domains for image delivery:
- `sns-img-qc.xhscdn.com`
- `sns-img-hw.xhscdn.com`
- `sns-img-bd.xhscdn.com`
- `sns-img-qn.xhscdn.com`

**Image Format:**
```
https://{cdn}/{trace_id}?imageView2/2/w/{width}/format/{format}
```

### Navigation Elements

Key navigation tabs observed:
- 发现 (Discover)
- RED (Video feed)
- 直播 (Livestream)
- 发布 (Publish)

### Livestream DOM Structure (Inferred)

Based on URL patterns and platform structure:
- Livestream pages use channel-based routing
- Real-time chat likely uses WebSocket (unconfirmed)
- Product cards embedded in stream
- Comment system integrated with main platform

**Note:** Detailed DOM selectors for livestream chat have not been publicly documented in the tools examined. This remains an area requiring direct investigation.

---

## 7. Automation Tools & Approaches

### MediaCrawler (51.3k stars)

**Repository:** `https://github.com/NanmiCoder/MediaCrawler`

**Key Features:**
- Multi-platform support (XHS, Douyin, Kuaishou, Bilibili, Weibo, Tieba, Zhihu)
- Playwright-based browser automation
- CDP mode for anti-detection
- Multiple storage backends (CSV, JSON, Excel, SQLite, MySQL)
- WebUI for configuration
- Login state caching
- Proxy pool support

**XHS Capabilities:**
- Keyword search
- Post ID lookup
- Creator profile scraping
- Comment scraping (including nested replies)
- All features verified working

**License:** NON-COMMERCIAL LEARNING LICENSE 1.1

### xhs Python Package (2.2k stars)

**Repository:** `https://github.com/ReaJason/xhs`

**Key Features:**
- Python wrapper for XHS web APIs
- Flask signing server
- Docker deployment support
- Note publishing via creator portal

**Installation:**
```bash
pip install xhs
```

**Docker Signing Service:**
```bash
docker run -it -d -p 5005:5005 reajason/xhs-api:latest
```

### MediaCrawlerPro (Commercial)

- Extended features from MediaCrawler
- Breakpoint resume
- Multi-account support
- Playwright removal option
- Full Linux support

---

## 8. Developer Communities & Resources

### GitHub Repositories

| Repository | Stars | Purpose |
|------------|-------|---------|
| NanmiCoder/MediaCrawler | 51.3k | Multi-platform scraper |
| ReaJason/xhs | 2.2k | XHS API wrapper |

### Documentation

- MediaCrawler: Extensive README with usage examples
- xhs: Documentation at `https://reajason.github.io/xhs/`

### Community

- GitHub Issues: 154 open issues on MediaCrawler (active community)
- Chinese developer forums (CSDN, Zhihu, Juejin)
- No official developer community found

### Key Technical References

- XHS signing implementation in MediaCrawler's `help.py`
- Login flow in MediaCrawler's `login.py`
- Configuration examples in `config/base_config.py`

---

## 9. Challenges & Limitations

### Technical Challenges

1. **Signing Complexity:** x-s signature is complex and changes periodically
2. **Anti-Bot Evolution:** XHS continuously strengthens detection
3. **No Livestream API:** No documented API for livestream/chat automation
4. **Rate Limiting:** Aggressive throttling requires slow crawling
5. **CAPTCHA Handling:** Manual intervention often required

### Legal & Ethical Considerations

- Scraping likely violates XHS Terms of Service
- May violate China's PIPL (Personal Information Protection Law)
- XHS actively pursues legal action against scrapers
- Commercial use of scraped data carries additional risks

### Current Gaps

| Area | Status | Notes |
|------|--------|-------|
| Livestream API | Undocumented | No public endpoints found |
| Live Chat Scraping | No tools | No GitHub repos found |
| Chat DOM Structure | Unknown | Requires direct investigation |
| WebSocket Protocol | Unknown | Real-time chat implementation unclear |

---

## 10. Recommendations for Livestream Chat Automation

### Approach 1: Browser Automation (Most Feasible)

Use Playwright/Puppeteer to:
1. Navigate to livestream page
2. Observe chat messages in DOM
3. Inject messages via comment input
4. Handle authentication via QR code

**Pros:** Works with existing tools, handles signing automatically
**Cons:** Slower, requires visible browser, anti-bot risk

### Approach 2: CDP Connection (Best Anti-Detection)

Connect to user's real Chrome browser:
1. User opens XHS in Chrome
2. Enable remote debugging
3. Connect via CDP protocol
4. Monitor/inject chat messages

**Pros:** Best anti-detection, uses real session
**Cons:** Requires user setup, platform-specific

### Approach 3: Reverse-Engineer WebSocket (Advanced)

If livestream uses WebSocket:
1. Intercept WebSocket connections
2. Analyze message protocol
3. Implement custom client

**Pros:** Fastest, most efficient
**Cons:** Protocol undocumented, may change, complex

### Recommended Stack

```
Playwright + CDP Mode
├── Browser: User's Chrome (CDP connection)
├── Auth: QR code login with session caching
├── Signing: Automatic via browser context
├── Chat Monitoring: DOM observation or WebSocket intercept
├── Message Injection: DOM manipulation or API calls
└── Anti-Bot: Stealth plugins + random delays
```

---

## 11. Next Steps for Investigation

### Immediate Research Needed

1. **Livestream DOM Analysis:**
   - Open XHS livestream in browser
   - Inspect chat message elements
   - Document selectors and structure

2. **WebSocket Investigation:**
   - Monitor network traffic during livestream
   - Identify WebSocket connections
   - Analyze message format

3. **API Endpoint Discovery:**
   - Intercept API calls during chat interaction
   - Document endpoints for sending/receiving messages
   - Test authentication requirements

4. **Anti-Bot Testing:**
   - Test CDP mode with livestream pages
   - Evaluate detection rates
   - Document workarounds

### Tools for Investigation

- Chrome DevTools (Network, Elements panels)
- Playwright with headed mode
- mitmproxy for HTTP/WebSocket interception
- Wireshark for deep packet analysis

---

## Sources

### Primary Sources

1. **MediaCrawler GitHub Repository**
   - URL: https://github.com/NanmiCoder/MediaCrawler
   - Confidence: HIGH (51.3k stars, actively maintained)
   - Used for: API endpoints, signing mechanism, anti-bot strategies

2. **xhs Python Package**
   - URL: https://github.com/ReaJason/xhs
   - Confidence: HIGH (2.2k stars, documented)
   - Used for: Signing service, API wrapper

3. **XHS Official Website**
   - URL: https://www.xiaohongshu.com
   - Confidence: HIGH (primary source)
   - Used for: Platform structure, URLs, navigation

### Secondary Sources

4. **MediaCrawler Issue #915**
   - Confidence: MEDIUM (user report)
   - Used for: Anti-bot detection updates

5. **MediaCrawler Documentation**
   - Confidence: HIGH (official project docs)
   - Used for: Configuration, technical details

### Areas of Lower Confidence

- **Livestream DOM structure:** Not directly observed (requires investigation)
- **WebSocket protocol:** Not documented (requires network analysis)
- **Official API availability:** Limited information from open.xiaohongshu.com
- **Legal implications:** General guidance, not legal advice

---

## Appendix: Technical Details

### A. Cookie Fields

| Field | Purpose | Required |
|-------|---------|----------|
| `a1` | Primary identifier, signing input | YES |
| `web_session` | Authentication session | YES |
| `webId` | User/device identifier | YES |
| `b1` | localStorage value for signing | YES |

### B. Image CDN Format

```
https://sns-img-qc.xhscdn.com/{trace_id}?imageView2/2/w/600/format/jpg
```

### C. Search ID Generation

```python
# Pseudocode
timestamp_ms = current_time_milliseconds()
random_num = random_int(0, 2147483647)
search_id = base36_encode((timestamp_ms << 64) + random_num)
```

### D. CRC Checksum (mrc function)

- 256-entry lookup table
- Processes 57 characters of input
- Uses unsigned 32-bit right shifts
- Similar to CRC32 but custom implementation

---

**Document Version:** 1.0
**Last Updated:** 2026-06-16
**Confidence Level:** MEDIUM-HIGH (code analysis verified, some areas need direct investigation)
