# Python Open-Source Project Best Practices

**Project:** Penggen (捧哏) - Xiaohongshu Livestream AI Assistant
**Researched:** 2026-06-16
**Mode:** Ecosystem (best practices for community-ready Python OSS)

---

## 1. Recommended Project Structure

Penggen already uses `src/` layout (good). Here is the target structure:

```
penggen/
├── src/
│   └── penggen/                    # Rename from flat src/ to src/penggen/
│       ├── __init__.py             # Package version, public API
│       ├── main.py                 # Entry point (or move to __main__.py)
│       ├── assistant.py            # AssistantApp class (rename from main.py)
│       ├── browser_manager.py
│       ├── comment_listener.py
│       ├── comment_processor.py
│       ├── config_loader.py
│       ├── logger.py
│       ├── message_sender.py
│       └── reply_generator.py
├── tests/
│   ├── conftest.py                 # Shared fixtures
│   ├── test_config_loader.py
│   ├── test_comment_processor.py
│   ├── test_reply_generator.py
│   └── test_integration/           # Integration tests
├── config/
│   └── config.yaml.example         # Already exists (good)
├── docs/
│   └── index.md
├── .github/
│   ├── workflows/
│   │   ├── ci.yml                  # Lint + test on push/PR
│   │   └── release.yml             # Publish on tag
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug_report.md
│   │   └── feature_request.md
│   └── PULL_REQUEST_TEMPLATE.md
├── pyproject.toml                   # Single source of truth
├── uv.lock                          # Already exists (good)
├── .pre-commit-config.yaml
├── .gitignore                       # Already exists
├── LICENSE
├── README.md                        # Already exists (needs expansion)
├── CONTRIBUTING.md
├── CHANGELOG.md
└── .python-version                  # Already exists
```

### Why `src/penggen/` instead of flat `src/`

The current layout has modules directly in `src/`. This is problematic because:

- **Import confusion:** `from src.config_loader import ...` is an awkward import path for users.
- **Not installable:** Users cannot `pip install penggen` and `import penggen` cleanly.
- **Namespace collision:** `src` is not a meaningful package name.

**Fix:** Move to `src/penggen/` so the package imports as `from penggen.config_loader import ...`. This follows the standard pattern used by FastAPI, httpx, Typer, and other well-regarded Python OSS projects.

### pyproject.toml (complete recommended version)

The current `pyproject.toml` is minimal. Here is the target:

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "penggen"
version = "0.1.0"
description = "Xiaohongshu livestream AI assistant - automated comment replies"
readme = "README.md"
license = "MIT"
requires-python = ">=3.11"
authors = [
    { name = "wenjiaqi" },
]
keywords = ["xiaohongshu", "livestream", "ai", "playwright", "automation"]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Intended Audience :: Developers",
    "License :: OSI Approved :: MIT License",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
    "Topic :: Software Development :: Libraries",
]
dependencies = [
    "openai>=2.13.0",
    "playwright>=1.57.0",
    "pyyaml>=6.0.3",
    "rich>=14.2.0",
    "python-dotenv>=1.0.1",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-cov>=5.0",
    "pytest-asyncio>=0.24",
    "pytest-playwright>=0.5",
    "ruff>=0.8",
    "mypy>=1.13",
    "pre-commit>=4.0",
]
docs = [
    "mkdocs-material>=9.0",
    "mkdocstrings[python]>=0.25",
]

[project.urls]
Homepage = "https://github.com/wenjiaqi/penggen"
Repository = "https://github.com/wenjiaqi/penggen"
Issues = "https://github.com/wenjiaqi/penggen/issues"

[project.scripts]
penggen = "penggen.main:main"

[tool.ruff]
target-version = "py311"
line-length = 88

[tool.ruff.lint]
select = [
    "E",    # pycodestyle errors
    "W",    # pycodestyle warnings
    "F",    # pyflakes
    "I",    # isort
    "N",    # pep8-naming
    "UP",   # pyupgrade
    "B",    # flake8-bugbear
    "SIM",  # flake8-simplify
    "ASYNC", # flake8-async
]
ignore = ["E501"]

[tool.ruff.lint.isort]
known-first-party = ["penggen"]

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
line-ending = "auto"

[tool.mypy]
python_version = "3.11"
warn_return_any = true
warn_unused_configs = true
disallow_untyped_defs = true

[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"
addopts = "-v --tb=short"

[tool.coverage.run]
source = ["src/penggen"]
omit = ["tests/*"]

[tool.coverage.report]
fail_under = 80
show_missing = true
```

### Key decisions explained

| Decision | Rationale |
|----------|-----------|
| `hatchling` build backend | Lightweight, modern, used by pip and many projects. No setup.py needed. |
| `src/penggen/` layout | Prevents accidental local imports. Standard for installable packages. |
| `[project.scripts]` | Lets users run `penggen` from terminal after `pip install`. |
| `ruff` over `flake8+black+isort` | Single tool replaces three. 10-100x faster. |
| `mypy` with `disallow_untyped_defs` | Forces type annotations. Catches bugs early. |
| `pytest-asyncio` | Project uses async/await extensively. |

---

## 2. Testing Strategy

### Current state: Zero tests

The project has no tests. This is the highest-priority gap for OSS readiness.

### Recommended test structure

```
tests/
├── conftest.py                    # Shared fixtures
├── test_config_loader.py          # Unit: config loading, env vars, defaults
├── test_comment_processor.py      # Unit: dedup, filtering, context
├── test_reply_generator.py        # Unit: prompt construction, API calls
├── test_message_sender.py         # Unit: message formatting
├── test_browser_manager.py        # Unit: URL parsing, state management
├── test_assistant.py              # Integration: comment handling flow
└── test_integration/
    └── test_e2e.py                # E2E: full flow with mocked browser
```

### Testing priorities (ordered)

1. **`config_loader.py`** - Pure logic, no external deps. Easy to test. Validates env vars, YAML parsing, defaults, reset behavior.
2. **`comment_processor.py`** - Pure logic. Test deduplication window, host filtering, context management. Critical for correctness.
3. **`reply_generator.py`** - Mock OpenAI client. Test prompt construction, error handling, timeout behavior.
4. **`main.py` (AssistantApp)** - Integration tests. Mock browser + API. Test hot command parsing, concurrent comment handling.
5. **`browser_manager.py` / `comment_listener.py`** - Hardest to test (Playwright). Use `pytest-playwright` fixtures or mock at the page level.

### Fixtures pattern (conftest.py)

```python
import pytest
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock


@pytest.fixture
def sample_config(tmp_path: Path) -> Path:
    """Create a minimal config file for testing."""
    config_content = """
live:
  url: "https://example.com/live?room_id=123"
ai:
  base_url: "https://api.example.com/v1"
  model: "test-model"
  max_tokens: 100
  temperature: 0.7
host:
  name: "Test Host"
  status: "Testing"
behavior:
  test_mode: false
  max_recent_comments: 5
  max_replies_per_minute: 5
  reply_delay: 0.1
  ignore_host_comments: true
deduplication:
  window_seconds: 300
  processing_timeout: 5
filtering:
  ignore_self_replies: true
logging:
  level: "DEBUG"
  save_to_file: false
"""
    config_file = tmp_path / "config.yaml"
    config_file.write_text(config_content)
    return config_file


@pytest.fixture
def mock_openai_client():
    """Mock OpenAI client for reply generator tests."""
    client = AsyncMock()
    client.chat.completions.create = AsyncMock(
        return_value=MagicMock(
            choices=[MagicMock(message=MagicMock(content="Test reply"))]
        )
    )
    return client


@pytest.fixture
def sample_comment():
    """A standard viewer comment."""
    return {
        "user": "test_user",
        "content": "This product looks great!",
        "is_host": False,
    }


@pytest.fixture
def host_comment():
    """A host comment (should be filtered in normal mode)."""
    return {
        "user": "host_user",
        "content": "Thank you for joining!",
        "is_host": True,
    }
```

### Coverage targets

| Module | Target | Rationale |
|--------|--------|-----------|
| `config_loader` | 90%+ | Pure logic, critical path |
| `comment_processor` | 90%+ | Dedup/filter bugs cause visible issues |
| `reply_generator` | 80%+ | Mock API calls, test error paths |
| `main.py` | 70%+ | Integration, harder to isolate |
| `browser_manager` | 50%+ | Playwright-dependent, mock-heavy |
| **Overall** | **80%** | Standard OSS minimum |

### Test naming convention

```python
# Pattern: test_{action}_{condition}_{expected_result}
def test_process_new_comment_duplicate_within_window_returns_none():
    ...

def test_process_new_comment_from_host_with_ignore_enabled_returns_none():
    ...

def test_generate_reply_api_timeout_returns_fallback():
    ...
```

---

## 3. CI/CD Pipeline (GitHub Actions)

### `.github/workflows/ci.yml`

```yaml
name: CI

on:
  push:
    branches: [main, master]
  pull_request:
    branches: [main, master]

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  lint:
    name: Lint & Format
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v4
      - run: uvx ruff check .
      - run: uvx ruff format --check .

  typecheck:
    name: Type Check
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v4
      - run: uv sync --extra dev
      - run: uv run mypy src/

  test:
    name: Test (Python ${{ matrix.python-version }})
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ["3.11", "3.12", "3.13"]
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v4
        with:
          python-version: ${{ matrix.python-version }}
      - run: uv sync --extra dev
      - run: uv run pytest --cov --cov-report=xml -v
      - name: Upload coverage
        if: matrix.python-version == '3.12'
        uses: codecov/codecov-action@v4
        with:
          file: coverage.xml
```

### `.github/workflows/release.yml`

```yaml
name: Release

on:
  push:
    tags:
      - "v*"

permissions:
  contents: write

jobs:
  release:
    name: Create Release
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: astral-sh/setup-uv@v4
      - run: uv sync
      - run: uv build
      - name: Create GitHub Release
        uses: softprops/action-gh-release@v2
        with:
          generate_release_notes: true
          files: dist/*
```

### Key CI decisions

| Decision | Rationale |
|----------|-----------|
| `astral-sh/setup-uv` | Official uv action. Fast dependency resolution. |
| Matrix with 3.11-3.13 | Ensures compatibility across supported Python versions. |
| `concurrency: cancel-in-progress` | Saves CI minutes on rapid pushes. |
| Separate lint/test/typecheck jobs | Fast feedback. Lint fails in seconds, not after tests. |
| `codecov` integration | Public coverage badge builds trust. |

---

## 4. Documentation Standards

### Essential files

| File | Status | Priority | Notes |
|------|--------|----------|-------|
| `README.md` | EXISTS | Expand | Needs badges, install from PyPI, English section |
| `LICENSE` | MISSING | Critical | Add MIT license file |
| `CONTRIBUTING.md` | MISSING | High | Development setup, PR process |
| `CHANGELOG.md` | MISSING | High | Keepachangelog format |
| `CODE_OF_CONDUCT.md` | MISSING | Medium | Contributor Covenant |
| `docs/` site | MISSING | Medium | MkDocs Material for API docs |

### README.md improvements needed

Current README is good for a Chinese audience but needs:

```markdown
# Penggen (捧哏)

[![CI](https://github.com/wenjiaqi/penggen/actions/workflows/ci.yml/badge.svg)](https://github.com/wenjiaqi/penggen/actions/workflows/ci.yml)
[![Coverage](https://codecov.io/gh/wenjiaqi/penggen/branch/main/graph/badge.svg)](https://codecov.io/gh/wenjiaqi/penggen)
[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

[English](#english) | [中文](#中文)

<!-- Existing Chinese content -->

---

## English

### Quick Start
...
```

### CONTRIBUTING.md template

```markdown
# Contributing to Penggen

## Development Setup

1. Fork and clone the repo
2. Install uv: https://docs.astral.sh/uv/
3. Install dependencies:
   ```bash
   uv sync --extra dev
   uv run playwright install chromium
   ```
4. Install pre-commit hooks:
   ```bash
   uv run pre-commit install
   ```

## Running Tests

```bash
uv run pytest -v
uv run pytest --cov  # with coverage
```

## Code Style

- We use **ruff** for linting and formatting
- Type hints are required (mypy strict mode)
- Run `uv run ruff check . && uv run ruff format .` before committing

## Pull Request Process

1. Create a feature branch from `main`
2. Write tests for new functionality
3. Ensure CI passes (lint, typecheck, test)
4. Update CHANGELOG.md under [Unreleased]
5. Request review

## Commit Messages

We follow Conventional Commits:
- `feat: add new feature`
- `fix: resolve bug`
- `docs: update documentation`
- `test: add tests`
- `refactor: restructure code`
```

### Docs site (MkDocs Material)

For a project of this size, a full docs site is optional but recommended for discoverability. MkDocs Material is the standard:

```yaml
# mkdocs.yml
site_name: Penggen Documentation
site_description: Xiaohongshu Livestream AI Assistant
theme:
  name: material
  language: zh
  palette:
    - scheme: default
      primary: indigo
  features:
    - navigation.tabs
    - content.code.copy

plugins:
  - search
  - mkdocstrings:
      handlers:
        python:
          options:
            show_source: true

nav:
  - Home: index.md
  - Quick Start: quickstart.md
  - Configuration: configuration.md
  - API Reference: api.md
  - Contributing: contributing.md
```

---

## 5. Tooling Recommendations

### Tool chain summary

| Concern | Tool | Why |
|---------|------|-----|
| Package manager | `uv` | Already in use. Fast, modern, replaces pip+venv. |
| Build backend | `hatchling` | Lightweight, standard. No setup.py needed. |
| Linter | `ruff check` | Replaces flake8+isort. 10-100x faster. |
| Formatter | `ruff format` | Replaces black. Consistent with linter config. |
| Type checker | `mypy` | Industry standard. Stricter than pyright by default. |
| Test runner | `pytest` | Universal Python test runner. |
| Coverage | `pytest-cov` | Integrates with pytest. Reports to codecov. |
| Pre-commit | `pre-commit` | Runs ruff+format on every commit. |
| Docs | `mkdocs-material` | Beautiful, fast, supports Chinese. |

### `.pre-commit-config.yaml`

```yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.8.6
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format

  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.14.1
    hooks:
      - id: mypy
        additional_dependencies: [types-pyyaml]
        args: [--ignore-missing-imports]
```

### Pre-commit installation

```bash
uv run pre-commit install
uv run pre-commit run --all-files  # test it works
```

---

## 6. Release and Versioning Strategy

### Semantic Versioning

Follow SemVer (`MAJOR.MINOR.PATCH`):

| Change Type | Version Bump | Example |
|-------------|-------------|---------|
| Bug fix | PATCH (0.1.0 -> 0.1.1) | Fix dedup window not working |
| New feature | MINOR (0.1.0 -> 0.2.0) | Add hot command support |
| Breaking change | MAJOR (0.1.0 -> 1.0.0) | Change config format |

### Pre-1.0 convention

While `version < 1.0.0`, the API is considered unstable. This is appropriate for Penggen's current state. Bump to `1.0.0` when the API is stable and documented.

### Conventional Commits

Use conventional commit messages to enable automated changelog generation:

```
feat: add [pause] hot command to temporarily disable replies
fix: handle Playwright page closed error gracefully
docs: add English quickstart section to README
refactor: extract prompt templates to separate module
test: add unit tests for CommentProcessor
chore: update dependencies
```

### CHANGELOG.md format (keepachangelog.com)

```markdown
# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Added
- English README section
- Unit tests for config_loader

### Fixed
- Dedup window not resetting on config reload

## [0.1.0] - 2024-12-18

### Added
- Initial release
- Real-time comment monitoring via Playwright
- AI-powered reply generation (Zhipu, SiliconFlow)
- Hot command control ([status], [prompt], [reset])
- Rate limiting and deduplication
```

### Release workflow

1. Update `CHANGELOG.md` with changes under `[Unreleased]`
2. Bump version in `pyproject.toml`
3. Commit: `chore: release v0.2.0`
4. Tag: `git tag v0.2.0`
5. Push tag: `git push origin v0.2.0`
6. GitHub Actions creates release with auto-generated notes

For automation, consider `python-semantic-release` or `commitizen` later. Manual releases are fine for a project this size.

---

## 7. License Recommendation

### Recommendation: MIT License

| Factor | MIT | Apache 2.0 | GPL 3.0 |
|--------|-----|------------|---------|
| Permissiveness | Very high | Very high | Low (copyleft) |
| Patent clause | No | Yes | Yes |
| Complexity | Simple | Moderate | Complex |
| Chinese OSS adoption | Very common | Common | Less common |
| Attribution required | Yes | Yes | Yes |

**Why MIT for Penggen:**

- **Maximum adoption:** MIT is the most common license for Python tools. Lowers the barrier for users to try and contribute.
- **Simple:** Two paragraphs. No legal ambiguity.
- **Chinese community norm:** Most popular Chinese Python tools on GitHub use MIT or Apache 2.0. MIT is simpler.
- **Patent risk is low:** Penggen uses no patented algorithms. Apache 2.0's patent clause is unnecessary overhead.

The full MIT license text should be added as `LICENSE` in the project root.

---

## 8. OSS Readiness Checklist

Ordered by priority for Penggen:

### Critical (blocks community use)

- [ ] Add `LICENSE` file (MIT)
- [ ] Restructure to `src/penggen/` layout
- [ ] Complete `pyproject.toml` with metadata, classifiers, scripts
- [ ] Add `__init__.py` with `__version__`
- [ ] Remove `.env` from git history (currently committed)

### High (expected by contributors)

- [ ] Add basic test suite (config_loader, comment_processor first)
- [ ] Add `.github/workflows/ci.yml`
- [ ] Expand README with badges, English section
- [ ] Add `CONTRIBUTING.md`
- [ ] Add `CHANGELOG.md`
- [ ] Set up ruff + mypy in pyproject.toml

### Medium (professional polish)

- [ ] Add `.pre-commit-config.yaml`
- [ ] Set up codecov integration
- [ ] Add issue/PR templates
- [ ] Add `CODE_OF_CONDUCT.md`
- [ ] MkDocs documentation site

### Nice to have (advanced)

- [ ] Automated releases with python-semantic-release
- [ ] Dependabot configuration
- [ ] PyPI publishing workflow
- [ ] Docker support for easier setup

---

## 9. Specific Recommendations for Penggen

### Current issues to fix

1. **`.env` is committed to git.** This is a security issue. The `.gitignore` lists `.env` but the file is already tracked. Fix:
   ```bash
   git rm --cached .env
   git commit -m "chore: remove .env from tracking"
   ```

2. **`config/config.yaml` is committed.** Same issue. The `.gitignore` lists it but it is tracked.

3. **Flat `src/` layout.** All modules are directly in `src/` instead of `src/penggen/`. This makes the package non-installable.

4. **No `__init__.py` exports.** The `src/__init__.py` is empty. Should export the public API and `__version__`.

5. **`main.py` at root level.** Should be `src/penggen/main.py` or `src/penggen/__main__.py` for proper packaging.

6. **No build system declared.** `pyproject.toml` lacks `[build-system]` section.

### What already works well

- Using `uv` (modern, fast)
- Using `src/` layout (just needs nesting fix)
- Good README in Chinese
- `config.yaml.example` pattern (sensitive config excluded)
- `.gitignore` is reasonable
- `.python-version` pinning
- Rich logging with structured output

---

## Sources

- [Python Packaging User Guide (PyPA)](https://packaging.python.org) - Authoritative source for pyproject.toml, build systems
- [Ruff Documentation](https://docs.astral.sh/ruff/) - Official ruff docs
- [uv Documentation](https://docs.astral.sh/uv/) - Official uv docs
- [pytest Documentation](https://docs.pytest.org/) - Official pytest docs
- [mypy Documentation](https://mypy.readthedocs.io/) - Official mypy docs
- [Keep a Changelog](https://keepachangelog.com/) - Changelog format standard
- [Conventional Commits](https://www.conventionalcommits.org/) - Commit message standard
- [Contributor Covenant](https://www.contributor-covenant.org/) - Code of conduct standard
- [MkDocs Material](https://squidfunk.github.io/mkdocs-material/) - Documentation site generator
- [opensource.guide](https://opensource.guide/) - GitHub's OSS best practices guide

**Confidence:** HIGH for tooling recommendations (ruff, uv, pytest, mypy are well-established). HIGH for project structure patterns (src layout is the standard). MEDIUM for specific GitHub Actions versions (may need checking latest). HIGH for licensing guidance (MIT is the clear choice for this project type).
