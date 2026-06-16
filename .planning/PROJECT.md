# Project: Penggen (捧哏)

## Overview
A Python-based Xiaohongshu (Little Red Book) livestream AI assistant that monitors live chat comments and generates automated replies using AI. Uses Playwright for browser automation.

## Current State
- **Status**: Working prototype, brownfield codebase
- **Codebase Size**: ~8 source files, ~1000 lines
- **Codebase Map**: `.planning/codebase/` (7 documents)

## Goals
1. **Stabilize & Harden** — Fix critical/high concerns, add tests, make production-ready
2. **Add New Features** — Extend functionality for broader use cases
3. **Major Refactor** — Improve architecture, modernize patterns

## Target Audience
- **Primary**: Public/OSS — intended for open-source distribution to the community
- **Users**: Livestream hosts on Xiaohongshu who want AI-powered chat assistance

## Key Constraints
- Must work with Xiaohongshu's web interface (no official API)
- Browser automation fragility (CSS selectors depend on platform UI)
- AI API cost management for community users
- Chinese-language primary, but code/docs should be accessible internationally

## Research Direction
User wants comprehensive landscape research before committing to specific phases.
