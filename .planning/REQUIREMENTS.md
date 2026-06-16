# Requirements: Penggen (捧哏)

**Defined:** 2026-06-16
**Core Value:** AI-powered livestream chat assistant for Xiaohongshu hosts, enabling automated, context-aware replies via browser automation

## v1 Requirements

Requirements for initial stable release. Each maps to roadmap phases.

### Security & Safety

- [ ] **SEC-01**: User comments are sanitized before being sent to AI API (prevent prompt injection)
- [ ] **SEC-02**: AI responses are validated before sending (length, content filtering)
- [ ] **SEC-03**: `.env` file is not tracked in git (git rm --cached)
- [ ] **SEC-04**: API keys are never logged or exposed in error messages

### Stability & Reliability

- [ ] **REL-01**: `sent_replies` set uses LRU cache with bounded size (prevent memory exhaustion)
- [ ] **REL-02**: `seen_comments` set has TTL-based cleanup (prevent unbounded growth)
- [ ] **REL-03**: Silent exception handlers replaced with proper logging and error propagation
- [ ] **REL-04**: AI API calls have timeout, retry with exponential backoff, and circuit breaker
- [ ] **REL-05**: Browser session persists across page reloads (storageState)
- [ ] **REL-06**: Browser crash is detected and auto-recovery attempted
- [ ] **REL-07**: Session expiry is detected and user is prompted to re-login

### Selector Resilience

- [ ] **SEL-01**: CSS selectors use layered strategy (primary + fallback)
- [ ] **SEL-02**: Selector health checks run periodically and log warnings on failure
- [ ] **SEL-03**: Selector configuration supports multiple fallback patterns per element
- [ ] **SEL-04**: Style-based selectors (`rgba(...)`) replaced with more stable alternatives where possible

### OSS Readiness

- [ ] **OSS-01**: Project restructured to `src/penggen/` layout for proper packaging
- [ ] **OSS-02**: `pyproject.toml` includes build-system, project metadata, and all dependencies
- [ ] **OSS-03**: MIT LICENSE file added
- [ ] **OSS-04**: Version pinning consistent between pyproject.toml and requirements.txt
- [ ] **OSS-05**: Pre-commit hooks configured (ruff lint + format)
- [ ] **OSS-06**: README includes English section, badges, and installation instructions
- [ ] **OSS-07**: CONTRIBUTING.md with development setup guide

### Testing

- [ ] **TEST-01**: Unit tests for `config_loader` (pure logic, no mocking needed)
- [ ] **TEST-02**: Unit tests for `comment_processor` (dedup, filtering, context)
- [ ] **TEST-03**: Unit tests for `reply_generator` (prompt construction, fallback)
- [ ] **TEST-04**: Integration tests for comment → reply pipeline
- [ ] **TEST-05**: Test coverage ≥ 80%
- [ ] **TEST-06**: GitHub Actions CI runs lint + tests on push/PR

### AI Optimization

- [ ] **AI-01**: AI responses cached with LRU cache (same comment → same reply within TTL)
- [ ] **AI-02**: Prompt template externalized to config file (not hardcoded)
- [ ] **AI-03**: Token usage tracked and logged for cost monitoring
- [ ] **AI-04**: Default model set to cost-effective option (DeepSeek)

### Configuration

- [ ] **CFG-01**: Configuration validated at startup with clear error messages
- [ ] **CFG-02**: Hot command system supports all documented commands ([status], [prompt], [reset])
- [ ] **CFG-03**: Runtime config changes persist only for session (not written to file)

## v2 Requirements

Deferred to future release. Tracked but not in current roadmap.

### Advanced Features

- **ADV-01**: CDP mode — connect to user's existing Chrome browser (best anti-detection)
- **ADV-02**: Multi-language reply support (auto-detect comment language)
- **ADV-03**: Sentiment analysis on incoming comments (filter negative/abusive)
- **ADV-04**: Analytics dashboard (reply count, response times, popular questions)
- **ADV-05**: Plugin system for custom reply strategies
- **ADV-06**: Docker container for easy deployment

### Anti-Detection

- **STEALTH-01**: Stealth plugin integration (playwright-extra)
- **STEALTH-02**: Human-like typing simulation
- **STEALTH-03**: Randomized response delays
- **STEALTH-04**: Browser fingerprint randomization

### Community

- **COM-01**: MkDocs documentation site
- **COM-02**: GitHub issue/PR templates
- **COM-03**: Code of conduct
- **COM-04**: Automated releases with semantic versioning

## Out of Scope

| Feature | Reason |
|---------|--------|
| Multi-platform (Douyin, Kuaishou) | XHS is the unique value; other platforms have existing tools |
| Official API integration | XHS has no public livestream API; browser automation is the only option |
| WebSocket-based chat capture | No WebSocket protocol documented for XHS live chat |
| Real-time collaboration | Single-host use case; multi-host adds complexity without clear demand |
| Mobile app | Web/browser-based is sufficient; mobile adds significant dev overhead |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| SEC-01 | Phase 1 | Pending |
| SEC-02 | Phase 1 | Pending |
| SEC-03 | Phase 1 | Pending |
| SEC-04 | Phase 1 | Pending |
| REL-01 | Phase 1 | Pending |
| REL-02 | Phase 1 | Pending |
| REL-03 | Phase 1 | Pending |
| REL-04 | Phase 2 | Pending |
| REL-05 | Phase 2 | Pending |
| REL-06 | Phase 2 | Pending |
| REL-07 | Phase 2 | Pending |
| SEL-01 | Phase 2 | Pending |
| SEL-02 | Phase 2 | Pending |
| SEL-03 | Phase 2 | Pending |
| SEL-04 | Phase 2 | Pending |
| OSS-01 | Phase 3 | Pending |
| OSS-02 | Phase 3 | Pending |
| OSS-03 | Phase 3 | Pending |
| OSS-04 | Phase 3 | Pending |
| OSS-05 | Phase 3 | Pending |
| OSS-06 | Phase 3 | Pending |
| OSS-07 | Phase 3 | Pending |
| TEST-01 | Phase 3 | Pending |
| TEST-02 | Phase 3 | Pending |
| TEST-03 | Phase 3 | Pending |
| TEST-04 | Phase 3 | Pending |
| TEST-05 | Phase 3 | Pending |
| TEST-06 | Phase 3 | Pending |
| AI-01 | Phase 4 | Pending |
| AI-02 | Phase 4 | Pending |
| AI-03 | Phase 4 | Pending |
| AI-04 | Phase 4 | Pending |
| CFG-01 | Phase 4 | Pending |
| CFG-02 | Phase 4 | Pending |
| CFG-03 | Phase 4 | Pending |

**Coverage:**
- v1 requirements: 33 total
- Mapped to phases: 33
- Unmapped: 0 ✓

---
*Requirements defined: 2026-06-16*
*Last updated: 2026-06-16 after research synthesis*
