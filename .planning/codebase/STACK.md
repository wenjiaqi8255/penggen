# Technology Stack

**Analysis Date:** 2026-06-16

## Languages

**Primary:**
- Python 3.11+ - All application code, configuration, and automation logic

**Secondary:**
- JavaScript - Injected browser scripts for DOM observation (inline in `src/comment_listener.py`)

## Runtime

**Environment:**
- Python 3.11 (pinned in `.python-version`)
- Requires Python >= 3.11 (specified in `pyproject.toml`)

**Package Manager:**
- uv (Astral) - Fast Python package installer and resolver
- Lockfile: `uv.lock` (present, 101KB)
- Virtual environment: `.venv/` (auto-created by uv)

**Installation:**
```bash
uv sync                                    # Install dependencies
uv run playwright install chromium         # Install browser binaries
uv run main.py                             # Run the application
```

## Frameworks

**Core:**
- Playwright 1.57.0+ (pyproject.toml) / 1.49.1 (requirements.txt) - Browser automation for Xiaohongshu page interaction
- OpenAI SDK 2.13.0+ (pyproject.toml) / 1.58.1 (requirements.txt) - AI API client (OpenAI-compatible interface)

**Build/Dev:**
- uv - Package management and virtual environment
- python-dotenv 1.0.1 - Environment variable loading from `.env`

## Key Dependencies

**Critical:**
- `openai` >= 2.13.0 - AsyncOpenAI client for AI reply generation; supports any OpenAI-compatible API endpoint (Zhipu GLM, SiliconFlow DeepSeek, etc.)
- `playwright` >= 1.57.0 - Headless/headed browser automation; drives Chromium to monitor live comments and send replies
- `pyyaml` >= 6.0.3 - YAML configuration parsing for `config/config.yaml`
- `rich` >= 14.2.0 - Rich terminal output, logging with markup support, traceback formatting
- `python-dotenv` >= 1.0.1 - Loads `.env` file for API key management

**Version Mismatch Note:**
- `pyproject.toml` specifies newer minimum versions (openai>=2.13.0, playwright>=1.57.0)
- `requirements.txt` pins older versions (openai==1.58.1, playwright==1.49.1)
- The `uv.lock` file resolves actual installed versions; use `uv sync` as source of truth

## Configuration

**Environment:**
- `.env` file in project root (gitignored)
- Single required variable: `AI_API_KEY` - API key for AI service
- Loaded via `python-dotenv` in `src/config_loader.py`

**Application Config:**
- `config/config.yaml` - Main configuration file (gitignored)
- `config/config.yaml.example` - Example configuration (committed)
- Covers: live URL, AI settings, host info, behavior controls, deduplication, logging

**Build:**
- `pyproject.toml` - Project metadata and dependencies
- `uv.lock` - Locked dependency versions
- `.python-version` - Python version pin (3.11)

## Platform Requirements

**Development:**
- Python 3.11+
- uv package manager
- Chromium browser (installed via `playwright install chromium`)
- macOS, Linux, or Windows (tested on macOS Darwin 25.5.0)

**Production:**
- Desktop environment required (browser runs headless=False for manual login)
- No containerization detected
- No CI/CD pipeline detected
- No deployment automation detected

## Version Constraints

- Python >= 3.11 required (asyncio features, type hints)
- Playwright requires Chromium browser binaries (separate install step)
- OpenAI SDK used in async mode (AsyncOpenAI)
- uv lockfile present ensures reproducible installs

---

*Stack analysis: 2026-06-16*
