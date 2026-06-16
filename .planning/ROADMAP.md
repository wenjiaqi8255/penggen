# Roadmap: Penggen (捧哏)

## Overview

Penggen is a Xiaohongshu livestream AI assistant that needs to evolve from a working prototype into a production-ready, community-friendly open-source project. The roadmap follows a stabilize → harden → enhance → optimize progression, prioritizing security and reliability before features. Research shows penggen occupies a unique market position as one of very few XHS-specific livestream tools, making it worth investing in quality.

## Phases

- [ ] **Phase 1: Security & Stability** — Fix critical security issues and memory leaks
- [ ] **Phase 2: Resilience** — Make selectors robust, add session persistence and error recovery
- [ ] **Phase 3: OSS Readiness** — Restructure for packaging, add tests, CI/CD, documentation
- [ ] **Phase 4: AI & Config Polish** — Optimize AI costs, externalize prompts, validate config

## Phase Details

### Phase 1: Security & Stability
**Goal**: Eliminate critical security vulnerabilities and memory leaks so penggen is safe to run
**Depends on**: Nothing (first phase)
**Requirements**: SEC-01, SEC-02, SEC-03, SEC-04, REL-01, REL-02, REL-03
**Success Criteria** (what must be TRUE):
  1. User comments cannot inject malicious prompts into AI calls
  2. AI responses are validated before being sent to chat
  3. `.env` file is not tracked in git
  4. Memory usage stays bounded during long-running sessions (no unbounded sets)
  5. All exception handlers log errors properly (no bare `except:` clauses)
**Plans**: 3 plans

Plans:
- [ ] 01-01: Security hardening — input sanitization, response validation, API key protection
- [ ] 01-02: Memory management — LRU cache for sent_replies, TTL cleanup for seen_comments
- [ ] 01-03: Error handling — replace silent exceptions, fix .env git tracking

### Phase 2: Resilience
**Goal**: Make penggen resilient to XHS UI changes, browser crashes, and API failures
**Depends on**: Phase 1
**Requirements**: REL-04, REL-05, REL-06, REL-07, SEL-01, SEL-02, SEL-03, SEL-04
**Success Criteria** (what must be TRUE):
  1. If primary selector fails, fallback selector is tried automatically
  2. Selector health check warns when selectors stop matching
  3. Browser session survives page reloads without re-login
  4. Browser crash triggers automatic recovery attempt
  5. AI API failures trigger exponential backoff, not infinite retries
**Plans**: 3 plans

Plans:
- [ ] 02-01: Selector resilience — layered fallbacks, health monitoring, replace style-based selectors
- [ ] 02-02: Session persistence — storageState backup, crash detection, session expiry handling
- [ ] 02-03: Error recovery — circuit breaker for AI API, exponential backoff, graceful shutdown

### Phase 3: OSS Readiness
**Goal**: Make penggen installable, testable, and welcoming for contributors
**Depends on**: Phase 2
**Requirements**: OSS-01 through OSS-07, TEST-01 through TEST-06
**Success Criteria** (what must be TRUE):
  1. `pip install penggen` or `uv add penggen` works
  2. `pytest` runs and passes with ≥80% coverage
  3. `ruff check` passes on all source files
  4. GitHub Actions runs lint + tests on every push
  5. README has English section, badges, and clear setup instructions
  6. CONTRIBUTING.md guides new contributors through setup
**Plans**: 4 plans

Plans:
- [ ] 03-01: Project restructuring — src/penggen/ layout, pyproject.toml, LICENSE
- [ ] 03-02: Tooling — ruff config, pre-commit hooks, mypy type checking
- [ ] 03-03: Test suite — unit tests for config_loader, comment_processor, reply_generator; integration tests
- [ ] 03-04: CI/CD & docs — GitHub Actions, README improvements, CONTRIBUTING.md

### Phase 4: AI & Config Polish
**Goal**: Optimize AI costs, improve configuration UX, and make penggen production-polished
**Depends on**: Phase 3
**Requirements**: AI-01, AI-02, AI-03, AI-04, CFG-01, CFG-02, CFG-03
**Success Criteria** (what must be TRUE):
  1. Repeated comments get cached responses (no redundant API calls)
  2. Prompt template is editable in config file without code changes
  3. Token usage is logged for cost monitoring
  4. Invalid config values produce clear error messages at startup
  5. Default model is cost-effective (DeepSeek)
**Plans**: 3 plans

Plans:
- [ ] 04-01: AI optimization — response caching, prompt externalization, token tracking
- [ ] 04-02: Configuration validation — pydantic schema, fail-fast, clear error messages
- [ ] 04-03: Default model & docs — switch to DeepSeek, update README with model recommendations

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Security & Stability | 0/3 | Not started | - |
| 2. Resilience | 0/3 | Not started | - |
| 3. OSS Readiness | 0/4 | Not started | - |
| 4. AI & Config Polish | 0/3 | Not started | - |
