# 个人直播工作台（Live Workbench）Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把捧哏从"AI 自动回复机器人"升级为个人直播工作台：TTS 念聚合弹幕、OBS 热门问题 overlay、跨场观众档案、一键开播、场后报告。全部先服务作者自己的小红书直播间（dogfooding），TikTok 明确不在本计划内。

**Architecture:** 在现有监听→处理→生成→发送主链路上挂载 4 个旁路组件：Store（SQLite 持久化）、QuestionAggregator（问题聚类）、OverlayServer（本地 HTTP 服务给 OBS 浏览器源）、TTSService（edge-tts 队列）。全部组件可独立用配置关闭，关闭时零副作用。launch.py 作为启动器串联 OBS/音乐/捧哏。

**Tech Stack:** Python 3.11 + uv；新增依赖仅 `edge-tts`、`aiohttp`（运行时）与 `pytest`（开发）；macOS 优先（afplay/pbcopy/open），其他平台尽力兼容。

**Spec:** `docs/tiktok-live-research.md` §5.1（用户痛点）、§5.3（方向收敛表）。本计划实现 §5.3 表格的全部行，TikTok 行除外。

## Global Constraints

- Python 3.11，依赖只通过 `uv add` 管理（pyproject.toml），不改 requirements.txt
- 新增运行时依赖仅限：`edge-tts`、`aiohttp`；开发依赖仅限：`pytest`
- 所有 DOM 选择器必须放 `config.yaml`（沿用现有 `selectors` 机制），代码中不出现硬编码选择器
- 每个新组件必须有总开关（`tts.enabled` / `overlay.enabled` 等），默认关闭时行为与现状完全一致
- 数据边界：只记录公屏可见信息（昵称、评论内容、时间）；不做"粉丝与否/观看时长"等官方不暴露的推断，报告措辞用"代理指标"
- 提交信息用 conventional commits（`feat:` / `test:` / `docs:` / `chore:`）
- 每个任务结束时代码必须可运行：`uv run python -c "import main"` 不报错（Task 10 之前）
- **直播中零操作铁律**：任何新功能不得在直播中增加必要操作；TTS/overlay 故障必须静默降级，主链路（监听→入库→回复）不受影响（AC4 有专项验收）
- **配置提交策略**：`config/config.yaml` 在 .gitignore 中——每次改本地配置必须同步 `config/config.yaml.example` 并提交 example（含房间号，不入库）
- **依赖风险标注**：`edge-tts` 走微软非官方接口（2024-2026 多次封锁-修复循环），锁 `edge-tts>=7.2`；失败静默降级 + `enabled: false` 一键关闭是硬要求

## Acceptance Criteria（UAT 验收清单）

验证层：L0=单元测试，L1=回放接线测试（假弹幕驱动，无需浏览器），L2=真实会话表面检查（需登录持久化），L3=真场彩排（需用户开播），人工=仅审美类判断。

| # | 标准 | 层 | 判定人 |
|---|---|---|---|
| AC1 | 登录持久化：同 profile 二次启动不要求人工登录（登录检测选择器自动命中） | L2 | Agent |
| AC2 | 一键开播：冷启动 `uv run launch.py` 后 Chrome(调试口)+OBS+音乐+捧哏全部就绪，人工步骤 ≤2（点"开始直播"+OBS"开始推流"），耗时 ≤1 分钟 | L2+L3 | Agent+人 |
| AC3 | 热点检测：回放剧本中 2 条相似问题 → overlay `/api/state` 计数=2，TTS dry-run 日志出现一次播报 | L1+L3 | Agent |
| AC4 | 直播中零操作：`uat.py replay --no-tts --no-overlay` 时评论入库数不变、TTS 零输出、无未捕获异常 | L1 | Agent |
| AC5 | 老朋友播报：`uat.py replay --seed-returning` 预置历史场次后触发一次播报，同场不重复（L0 由 test_store 覆盖） | L0+L1 | Agent |
| AC6 | overlay 渲染：卡片可读、透明背景正确（Playwright 截图 + 视觉模型验收）；OBS 浏览器源不出现白底 | L2 | Agent(视觉)+人 |
| AC7 | 场后报告：结束自动生成 `reports/session_*.md`，含四要素（观众数/新旧/热点/发言Top） | L1 | Agent |
| AC8 | TTS 节流：任意两次播报间隔 ≥ `tts.min_interval` | L0 | Agent |
| AC9 | 数据边界：db 与报告无粉丝/时长推断字段；报告含数据边界声明 | L1 | Agent |

---

## File Structure

```
src/
  store.py            # 新建：SQLite 持久化（sessions/comments/viewers/viewer_sessions）
  aggregator.py       # 新建：问题聚类 + 热点检测（纯函数风格，无 IO）
  overlay_server.py   # 新建：aiohttp 服务，/api/state + /overlay
  tts_service.py      # 新建：edge-tts 合成 + 播放队列 + 节流 + dry_run
  report.py           # 新建：场后 markdown 报告
  launcher.py         # 新建：开播前命令编排（Chrome/OBS/音乐/剪贴板）
  replay_driver.py    # 新建：假弹幕驱动（与 CommentListener 同接口，L1 验收用）
  driver.py           # 新建：CommentDriver Protocol（驱动统一接口，TikTok 第三实现落点）
  main.py             # 修改：接线（Task 3/5/7/9/12/14 各改一处）
web/
  overlay.html        # 新建：overlay 页面（vanilla JS 轮询）
launch.py             # 新建：一键开播入口
uat.py                # 新建：Agent 验收入口（preflight / replay / live-watch）
tests/
  test_smoke.py       # 新建：导入冒烟
  test_store.py       # 新建
  test_aggregator.py  # 新建
  test_overlay.py     # 新建
  test_tts.py         # 新建
  test_report.py      # 新建
  test_launcher.py    # 新建
  test_browser_manager.py  # 新建
  test_replay_driver.py    # 新建
  replay/hot_question.yaml # 新建：L1 回放剧本
config/
  config.yaml         # 修改：新增 browser/tts/overlay/launcher/storage 段
  uat.yaml            # 生成物（gitignore）：uat.py replay 用临时配置
data/ reports/        # 新建目录（.gitignore）
```

---

### Task 1: 测试基础设施 + 新依赖

**Files:**
- Modify: `pyproject.toml`
- Create: `tests/test_smoke.py`
- Create: `conftest.py`（空文件，保证 pytest 能从项目根解析 `src` 包）

**Interfaces:**
- Produces: `uv run pytest` 可用的测试环境；后续所有任务依赖此命令

- [ ] **Step 1: 安装依赖**

```bash
cd /Users/wenjiaqi/Downloads/penggen
uv add edge-tts aiohttp
uv add --dev pytest
```

- [ ] **Step 2: 配置 pytest 路径**

在 `pyproject.toml` 末尾追加：

```toml
[tool.pytest.ini_options]
pythonpath = ["."]
```

- [ ] **Step 3: 写冒烟测试**

`tests/test_smoke.py`：

```python
def test_existing_modules_importable():
    from src.config_loader import ConfigLoader
    from src.comment_processor import CommentProcessor
    assert ConfigLoader is not None
    assert CommentProcessor is not None
```

- [ ] **Step 4: 跑测试确认通过**

Run: `uv run pytest -v`
Expected: 1 passed

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml uv.lock tests/test_smoke.py conftest.py
git commit -m "chore: add pytest infra and edge-tts/aiohttp deps"
```

---

### Task 0: BrowserManager 三模式 + 登录自动检测（需在 Task 3 前完成）

**Files:**
- Modify: `src/browser_manager.py`（整文件重写）
- Modify: `config/config.yaml`
- Test: `tests/test_browser_manager.py`

**Interfaces:**
- Consumes: 无（Task 1 的 pytest 基建）
- Produces: `BrowserManager.mode: str`、`cdp_endpoint() -> str`、`chrome_profile: str`、`ensure_logged_in(url)`；配置键 `browser.mode`（`attach` 连常驻 Chrome / `persistent` 自带 profile / `own` 旧行为，默认 persistent）。Task 10 的 Chrome 拉起与 Task 15 的 L2 preflight 依赖本任务

> 为什么默认不用 storage_state：每次新 Chromium 指纹不一致反而更 bot-like；persistent/attach 指纹稳定。attach 模式下 `browser.close()` 只断开连接不关用户的 Chrome，正合“随时 attach 上去 debug”的需求。注意：Chrome 136+ 对默认 profile 禁用调试端口，所以 attach 必须配独立 `chrome_profile`（launcher 负责拉起，见 Task 10）。

- [ ] **Step 1: 写失败测试**

`tests/test_browser_manager.py`：

```python
import os
from src.browser_manager import BrowserManager

class FakeConfig:
    def __init__(self, data):
        self.data = {"logging": {"level": "INFO", "file_path": "logs/test.log"}, **data}
    def get(self, key, default=None):
        cur = self.data
        for k in key.split('.'):
            if isinstance(cur, dict) and k in cur:
                cur = cur[k]
            else:
                return default
        return cur

def test_mode_defaults_to_own():
    bm = BrowserManager(FakeConfig({}))
    assert bm.mode == 'own'
    assert bm.cdp_endpoint() == 'http://127.0.0.1:9222'

def test_attach_mode_reads_config():
    bm = BrowserManager(FakeConfig({'browser': {
        'mode': 'attach', 'cdp_port': 9333,
        'chrome_profile': '~/.penggen/chrome-profile'}}))
    assert bm.mode == 'attach'
    assert bm.cdp_endpoint() == 'http://127.0.0.1:9333'
    assert bm.chrome_profile == os.path.expanduser('~/.penggen/chrome-profile')
```

- [ ] **Step 2: 跑测试确认失败**

Run: `uv run pytest tests/test_browser_manager.py -v`
Expected: FAIL with `AttributeError`（旧类无 `mode`/`cdp_endpoint` 属性）

- [ ] **Step 3: 重写 src/browser_manager.py**

```python
import asyncio
import os

from playwright.async_api import async_playwright

from src.config_loader import ConfigLoader
from src.logger import setup_logger


class BrowserManager:
    def __init__(self, config: ConfigLoader):
        self.config = config
        self.logger = setup_logger("BrowserManager",
                                   level=config.get('logging.level', 'INFO'),
                                   file_path=config.get('logging.file_path', 'logs/assistant.log'))
        self.mode = config.get('browser.mode', 'own')
        self.cdp_port = int(config.get('browser.cdp_port', 9222))
        self.chrome_profile = os.path.expanduser(
            config.get('browser.chrome_profile', '~/.penggen/chrome-profile'))
        self.login_selector = config.get('browser.login_check_selector', '')
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None

    def cdp_endpoint(self) -> str:
        return f"http://127.0.0.1:{self.cdp_port}"

    async def start(self):
        self.playwright = await async_playwright().start()
        url = self.config.live_url

        if self.mode == 'attach':
            self.browser = await self._connect_cdp()
            self.context = (self.browser.contexts[0] if self.browser.contexts
                            else await self.browser.new_context())
            self.page = await self._find_or_open_page(url)
        elif self.mode == 'persistent':
            os.makedirs(self.chrome_profile, exist_ok=True)
            self.context = await self.playwright.chromium.launch_persistent_context(
                self.chrome_profile, headless=False)
            self.page = (self.context.pages[0] if self.context.pages
                         else await self.context.new_page())
            await self.page.goto(url)
        else:  # own：旧行为
            self.browser = await self.playwright.chromium.launch(headless=False)
            self.context = await self.browser.new_context()
            self.page = await self.context.new_page()
            await self.page.goto(url)

        await self.ensure_logged_in(url)

    async def _connect_cdp(self):
        """attach 模式：Chrome 需已带调试端口启动（launch.py 会自动拉起）。"""
        last_err = None
        for attempt in range(3):
            try:
                return await self.playwright.chromium.connect_over_cdp(self.cdp_endpoint())
            except Exception as e:
                last_err = e
                self.logger.warning(f"CDP 连接失败（{attempt + 1}/3）：{e}")
                await asyncio.sleep(2)
        raise RuntimeError(
            f"无法连接 CDP {self.cdp_endpoint()}。请先运行 `uv run launch.py`"
            f"（自动拉起调试端口的 Chrome），或把 browser.mode 改为 persistent/own。"
            f"最后错误：{last_err}")

    async def _find_or_open_page(self, url: str):
        prefix = url.split('?')[0]
        for p in self.context.pages:
            if prefix in p.url:
                await p.bring_to_front()
                return p
        page = await self.context.new_page()
        await page.goto(url)
        return page

    async def ensure_logged_in(self, url: str):
        """优先用选择器自动判断登录态；未配置选择器时退回回车确认。"""
        if self.login_selector:
            try:
                await self.page.wait_for_selector(self.login_selector, timeout=8000)
                self.logger.info("✅ 检测到已登录。")
                return
            except Exception:
                self.logger.warning("未检测到登录态，请人工登录。")
        prompt = self.config.get('browser.login_prompt',
                                 '请在打开的浏览器中登录小红书；完成后回到终端按回车继续…')
        self.logger.info(prompt)
        await asyncio.to_thread(input)  # 3.12 起 get_event_loop 已入弃用通道

    async def stop(self):
        # attach 模式下 close() 仅断开连接，不会关掉用户的 Chrome
        if self.browser:
            await self.browser.close()
        if self.mode == 'persistent' and self.context:
            await self.context.close()
        if self.playwright:
            await self.playwright.stop()
        self.logger.info("Browser closed.")

    async def screenshot(self, path: str = "logs/screenshot.png"):
        if self.page:
            await self.page.screenshot(path=path)
            self.logger.info(f"Screenshot saved to {path}")
```

- [ ] **Step 4: config.yaml 加配置段**

```yaml
# 浏览器接入方式
browser:
  mode: "persistent"       # attach(连常驻Chrome,配合launch.py) | persistent(自带profile) | own(旧行为)
  cdp_port: 9222
  chrome_profile: "~/.penggen/chrome-profile"
  login_check_selector: "" # 控制台已登录标识元素；真实开播时用 DevTools 找到后填入
  login_prompt: ""         # 登录提示文案；留空用默认（TikTok 接入时改配置不改代码）
```

- [ ] **Step 5: 跑测试 + 真实验证**

Run: `uv run pytest tests/test_browser_manager.py -v && uv run python main.py`
Expected: 2 passed；首次运行需登录一次，**第二次启动不再要求登录**（persistent profile 生效）——这一步同时就是 AC1 的首次人工触发，之后由 Agent 在 L2 复验

- [ ] **Step 6: Commit**

```bash
git add src/browser_manager.py config/config.yaml.example tests/test_browser_manager.py
git commit -m "feat: browser modes (attach/persistent/own) with auto login detection"
```

---

### Task 2: Store —— SQLite 存储层

**Files:**
- Create: `src/store.py`
- Test: `tests/test_store.py`

**Interfaces:**
- Produces:
  - `Store(db_path: str)`；`start_session(platform="xiaohongshu") -> int`；`end_session(session_id: int) -> None`
  - `note_viewer_presence(user: str, session_id: int, ts: float, platform="xiaohongshu") -> dict | None`
    返回 `{"user": str, "prior_sessions": int, "total_comments": int}`，仅当"该观众在本场第一次出现 且 此前已在 ≥1 个历史场次出现过"时返回，否则 None
  - `record_comment(session_id: int, user: str, content: str, is_host: bool, ts: float, platform="xiaohongshu") -> None`
  - `get_viewer(user: str, platform="xiaohongshu") -> dict | None`；`close() -> None`
  - 平台参数全带默认值 → 现有/未来小红书调用点零改动，TikTok 接入时传 `platform="tiktok"` 即可（架构评审 B1：现在一行，免将来建表迁移）

- [ ] **Step 1: 写失败测试**

`tests/test_store.py`：

```python
import time
from src.store import Store

def test_session_and_viewer_flow(tmp_path):
    store = Store(str(tmp_path / "test.db"))
    s1 = store.start_session()
    s2 = store.start_session()

    # 场次1：新观众 alice 说了两句话
    assert store.note_viewer_presence("alice", s1, time.time()) is None
    store.record_comment(s1, "alice", "你好", False, time.time())
    store.record_comment(s1, "alice", "多少钱", False, time.time())
    store.end_session(s1)

    # 场次2：alice 再次出现 → 触发"老朋友"事件，prior_sessions=1
    event = store.note_viewer_presence("alice", s2, time.time())
    assert event is not None
    assert event["user"] == "alice"
    assert event["prior_sessions"] == 1
    # 同场次第二次出现不再触发
    assert store.note_viewer_presence("alice", s2, time.time()) is None

    stats = store.get_viewer("alice")
    assert stats["total_comments"] == 2
    assert stats["sessions_count"] == 2

    # bob 是新观众
    assert store.note_viewer_presence("bob", s2, time.time()) is None
    store.close()

def test_host_comments_recorded(tmp_path):
    store = Store(str(tmp_path / "test.db"))
    s1 = store.start_session()
    store.record_comment(s1, "主播", "欢迎来到直播间", True, time.time())
    stats = store.get_viewer("主播")
    assert stats["total_comments"] == 1
    store.close()
```

- [ ] **Step 2: 跑测试确认失败**

Run: `uv run pytest tests/test_store.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.store'`

- [ ] **Step 3: 实现 src/store.py**

```python
import os
import sqlite3
import time


class Store:
    """SQLite 持久化：场次、逐条评论、观众跨场档案。

    platform 维度从第一天就建进主键（架构评审 B1）：TikTok 接入时观众 ID
    空间不同，复合主键避免跨平台同名串档，也免去将来的建表迁移。
    """

    def __init__(self, db_path: str):
        directory = os.path.dirname(db_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self):
        self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS sessions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at REAL NOT NULL,
            ended_at REAL,
            platform TEXT NOT NULL DEFAULT 'xiaohongshu'
        );
        CREATE TABLE IF NOT EXISTS comments(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL REFERENCES sessions(id),
            platform TEXT NOT NULL DEFAULT 'xiaohongshu',
            user TEXT NOT NULL,
            content TEXT NOT NULL,
            is_host INTEGER NOT NULL DEFAULT 0,
            ts REAL NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_comments_user ON comments(user);
        CREATE TABLE IF NOT EXISTS viewers(
            platform TEXT NOT NULL,
            user TEXT NOT NULL,
            first_seen REAL NOT NULL,
            last_seen REAL NOT NULL,
            total_comments INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (platform, user)
        );
        CREATE TABLE IF NOT EXISTS viewer_sessions(
            platform TEXT NOT NULL,
            user TEXT NOT NULL,
            session_id INTEGER NOT NULL,
            PRIMARY KEY (platform, user, session_id)
        );
        """)
        self.conn.commit()

    def start_session(self, platform: str = "xiaohongshu") -> int:
        cur = self.conn.execute(
            "INSERT INTO sessions(started_at, platform) VALUES (?, ?)",
            (time.time(), platform),
        )
        self.conn.commit()
        return cur.lastrowid

    def end_session(self, session_id: int):
        import time
        self.conn.execute(
            "UPDATE sessions SET ended_at=? WHERE id=?", (time.time(), session_id)
        )
        self.conn.commit()

    def note_viewer_presence(self, user: str, session_id: int, ts: float,
                             platform: str = "xiaohongshu"):
        """本场首次出现的观众返回其历史档案（老朋友事件），否则返回 None。"""
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO viewer_sessions(platform, user, session_id) VALUES (?, ?, ?)",
            (platform, user, session_id),
        )
        if cur.rowcount == 0:
            return None  # 本场已经出现过

        prior = self.conn.execute(
            "SELECT COUNT(*) AS n FROM viewer_sessions "
            "WHERE platform=? AND user=? AND session_id != ?",
            (platform, user, session_id),
        ).fetchone()["n"]

        row = self.conn.execute(
            "SELECT total_comments FROM viewers WHERE platform=? AND user=?",
            (platform, user),
        ).fetchone()
        total = row["total_comments"] if row else 0

        if row is None:
            self.conn.execute(
                "INSERT INTO viewers(platform, user, first_seen, last_seen, total_comments) "
                "VALUES (?,?,?,?,0)", (platform, user, ts, ts),
            )
        self.conn.commit()

        if prior >= 1:  # 历史场次 ≥1 → 老朋友
            return {"user": user, "prior_sessions": prior, "total_comments": total}
        return None

    def record_comment(self, session_id: int, user: str, content: str,
                       is_host: bool, ts: float, platform: str = "xiaohongshu"):
        self.conn.execute(
            "INSERT INTO comments(session_id, platform, user, content, is_host, ts) "
            "VALUES (?,?,?,?,?,?)",
            (session_id, platform, user, content, 1 if is_host else 0, ts),
        )
        self.conn.execute(
            """INSERT INTO viewers(platform, user, first_seen, last_seen, total_comments)
               VALUES (?,?,?,?,1)
               ON CONFLICT(platform, user) DO UPDATE SET
                 last_seen=excluded.last_seen, total_comments=total_comments+1""",
            (platform, user, ts, ts),
        )
        self.conn.commit()

    def get_viewer(self, user: str, platform: str = "xiaohongshu"):
        row = self.conn.execute(
            """SELECT v.platform, v.user, v.first_seen, v.last_seen, v.total_comments,
                      (SELECT COUNT(*) FROM viewer_sessions vs
                        WHERE vs.platform = v.platform AND vs.user = v.user) AS sessions_count
               FROM viewers v WHERE v.platform=? AND v.user=?""",
            (platform, user),
        ).fetchone()
        return dict(row) if row else None

    def close(self):
        self.conn.close()
```

- [ ] **Step 4: 跑测试确认通过**

Run: `uv run pytest tests/test_store.py -v`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add src/store.py tests/test_store.py
git commit -m "feat: add sqlite store with cross-session viewer profiles"
```

---

### Task 3: 把 Store 接进 main.py（记录每一场）

**Files:**
- Modify: `main.py`

**Interfaces:**
- Consumes: Task 2 的 `Store`
- Produces: `self.store: Store`、`self.session_id: int`（后续 Task 5/12 依赖）

- [ ] **Step 1: 修改 main.py**

在 `main.py` 顶部 import 区加：

```python
from src.store import Store
```

在 `AssistantApp.__init__` 末尾加：

```python
        self.store = Store(self.config.get('storage.db_path', 'data/penggen.db'))
        self.session_id = None  # run() 时创建
```

在 `run()` 中，`await self.browser_manager.start()` 之后加：

```python
        self.session_id = self.store.start_session()
        self.logger.info(f"🗂️ Session #{self.session_id} started.")
```

在 `_handle_new_comment` 开头（`is_host = comment.get('is_host', False)` 之后——注意必须在 content/is_host 都已定义的行之后，否则 NameError）加：

```python
        self.store.record_comment(self.session_id, user, content, is_host, time.time())
```

在 `run()` 的 `finally:` 块最前面加：

```python
            if self.session_id is not None:
                self.store.end_session(self.session_id)
```

在 `finally` 块 `await self.browser_manager.stop()` 之后加：

```python
            self.store.close()
```

- [ ] **Step 2: 手动验证**

Run: `uv run python main.py`（登录后 Ctrl+C 退出），然后：

```bash
sqlite3 data/penggen.db "SELECT id, started_at, ended_at FROM sessions; SELECT user, is_host FROM comments LIMIT 5;"
```

Expected: 有 1 条 session（ended_at 非空），comments 表有行

- [ ] **Step 3: 跑全量测试**

Run: `uv run pytest -v`
Expected: 全部 passed

- [ ] **Step 4: Commit**

```bash
git add main.py
git commit -m "feat: persist every session and comment to sqlite"
```

---

### Task 4: QuestionAggregator —— 问题聚类

**Files:**
- Create: `src/aggregator.py`
- Test: `tests/test_aggregator.py`

**Interfaces:**
- Produces:
  - `QuestionAggregator(window_seconds=300, hot_threshold=2, similarity=0.75, clock=time.time, normalize_fn=normalize)`（`clock`/`normalize_fn` 可注入：测试控时间；TikTok 英文场景时替换分词/相似度策略，不必改类）
  - `add(user: str, content: str, ts: float | None = None) -> dict | None`
    当该评论所属簇恰好达到 `hot_threshold` 时返回 `{"text": str, "count": int}`（每簇只触发一次），否则 None
  - `snapshot(top: int = 5) -> list[dict]`，元素 `{"text": str, "count": int}`，按次数降序

- [ ] **Step 1: 写失败测试**

`tests/test_aggregator.py`：

```python
import time
from src.aggregator import QuestionAggregator, normalize

def test_normalize_strips_punct_and_lowercases():
    assert normalize("多 少 钱？！！") == "多少钱"
    assert normalize("How MUCH?") == "howmuch"

def test_fires_at_threshold_once():
    agg = QuestionAggregator(hot_threshold=2, clock=lambda: 1005.0)
    assert agg.add("u1", "这个多少钱", ts=1000.0) is None
    event = agg.add("u2", "这个多少钱啊", ts=1001.0)  # 相似 → 同簇
    assert event is not None and event["count"] == 2
    # 第 3 条同簇不再触发
    assert agg.add("u3", "这个多少钱", ts=1002.0) is None

def test_different_topics_do_not_cluster():
    agg = QuestionAggregator(hot_threshold=2, clock=lambda: 1005.0)
    assert agg.add("u1", "这个多少钱", ts=1000.0) is None
    assert agg.add("u2", "可以发顺丰吗", ts=1001.0) is None

def test_snapshot_sorted():
    agg = QuestionAggregator(hot_threshold=2, window_seconds=100, clock=lambda: 1005.0)
    agg.add("u1", "多少钱", ts=1000.0)
    agg.add("u2", "多少钱", ts=1001.0)
    agg.add("u3", "有货吗", ts=1002.0)
    agg.add("u4", "有货吗", ts=1003.0)
    agg.add("u5", "有货吗", ts=1004.0)
    snap = agg.snapshot(top=2)
    assert snap[0]["text"] == "有货吗" and snap[0]["count"] == 3

def test_window_prunes_old_clusters():
    now = [1000.0]
    agg = QuestionAggregator(window_seconds=1, clock=lambda: now[0])
    agg.add("u1", "哈喽", ts=now[0])
    assert agg.snapshot() != []
    now[0] += 1.1  # 时间前进，窗口过期
    assert agg.snapshot() == []
```

- [ ] **Step 2: 跑测试确认失败**

Run: `uv run pytest tests/test_aggregator.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: 实现 src/aggregator.py**

```python
import re
import time
from difflib import SequenceMatcher


def normalize(text: str) -> str:
    """去空白/标点并转小写，用于聚类比对。"""
    text = re.sub(r"[\s，。！？!?.,~～:：;；、\[\]()（）【】\"'`*#@$%^&+=\\|]+", "", text)
    return text.lower()


class QuestionAggregator:
    """滑动窗口内把相似评论聚成簇；簇计数达到阈值时触发一次热点事件。"""

    def __init__(self, window_seconds: int = 300, hot_threshold: int = 2,
                 similarity: float = 0.75, clock=time.time, normalize_fn=normalize):
        self.window_seconds = window_seconds
        self.hot_threshold = hot_threshold
        self.similarity = similarity
        self.clock = clock
        self.normalize_fn = normalize_fn
        self.clusters: list[dict] = []

    def _prune(self):
        now = self.clock()
        self.clusters = [c for c in self.clusters
                         if now - c["last"] <= self.window_seconds]

    def add(self, user: str, content: str, ts: float | None = None) -> dict | None:
        self._prune()
        text = content.strip()
        norm = self.normalize_fn(text)
        if not norm:
            return None
        ts = ts if ts is not None else self.clock()

        for c in self.clusters:
            if SequenceMatcher(None, norm, c["norm"]).ratio() >= self.similarity:
                c["count"] += 1
                c["users"].add(user)
                c["last"] = ts
                if c["count"] == self.hot_threshold:
                    return {"text": c["repr"], "count": c["count"]}
                return None

        self.clusters.append({"repr": text, "norm": norm, "count": 1,
                              "users": {user}, "first": ts, "last": ts})
        return None

    def snapshot(self, top: int = 5) -> list[dict]:
        self._prune()
        ranked = sorted(self.clusters, key=lambda c: -c["count"])[:top]
        return [{"text": c["repr"], "count": c["count"]} for c in ranked]
```

- [ ] **Step 4: 跑测试确认通过**

Run: `uv run pytest tests/test_aggregator.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add src/aggregator.py tests/test_aggregator.py
git commit -m "feat: add question aggregator with sliding-window clustering"
```

---

### Task 5: 接线聚合器 + 老朋友事件

**Files:**
- Modify: `main.py`

**Interfaces:**
- Consumes: Task 2 `note_viewer_presence`、Task 4 `QuestionAggregator`
- Produces: `self.aggregator`（Task 7 的 overlay 状态依赖它）、`self.tts` 占位钩子（Task 9 填充）

- [ ] **Step 1: 修改 main.py**

import 区加：

```python
from src.aggregator import QuestionAggregator
```

`__init__` 末尾加：

```python
        self.aggregator = QuestionAggregator(
            window_seconds=self.config.get('overlay.window_seconds', 300),
            hot_threshold=self.config.get('tts.hot_threshold', 2),
        )
        self.tts = None  # Task 9 填充
```

在 `_handle_new_comment` 中，`store.record_comment(...)` 之后加：

```python
        presence = self.store.note_viewer_presence(user, self.session_id, time.time())
        if presence and self.tts:
            tpl = self.config.get('tts.templates.returning',
                                  '老朋友来了，{user} 已经来过 {n} 次啦')
            self.tts.speak(tpl.format(user=user, n=presence['prior_sessions'] + 1))
```

在 `processed_comment` 判空 return 之后加：

```python
            hot = self.aggregator.add(comment['user'], comment['content'])
            if hot and self.tts:
                tpl = self.config.get('tts.templates.hot',
                                      '已经有 {count} 个人在问：{text}')
                self.tts.speak(tpl.format(count=hot['count'], text=hot['text'][:20]))
```

- [ ] **Step 2: 验证**

Run: `uv run pytest -v`（全绿）+ `uv run python -c "import main"` 无报错

- [ ] **Step 3: Commit**

```bash
git add main.py
git commit -m "feat: wire aggregator and returning-viewer events into main loop"
```

---

### Task 6: OverlayServer —— 本地状态服务

**Files:**
- Create: `src/overlay_server.py`
- Test: `tests/test_overlay.py`

**Interfaces:**
- Consumes: 一个 `get_state: Callable[[], dict]` 回调（main 提供）
- Produces: `OverlayServer(config, get_state)`；`await start()` / `await stop()`；HTTP `GET /api/state` 返回 JSON、`GET /` 和 `GET /overlay` 返回 `web/overlay.html`

- [ ] **Step 1: 写失败测试**

`tests/test_overlay.py`：

```python
import json
from aiohttp.test_utils import TestClient, TestServer
from src.overlay_server import OverlayServer

async def test_state_endpoint(tmp_path):
    html = tmp_path / "overlay.html"
    html.write_text("<html><body>overlay</body></html>", encoding="utf-8")
    server = OverlayServer({"port": 0, "template_path": str(html)},
                           get_state=lambda: {"hot": [{"text": "多少钱", "count": 3}]})
    # 注意：TestClient 必须用 async with 启动内嵌 server，否则请求会断言失败
    async with TestClient(TestServer(server.create_app())) as client:
        resp = await client.get("/api/state")
        data = await resp.json()
        assert data["hot"][0]["text"] == "多少钱"
        resp = await client.get("/overlay")
        assert "overlay" in await resp.text()
```

注意：测试文件需要 asyncio 支持 —— 在 `pyproject.toml` 的 `[tool.pytest.ini_options]` 加一行：

```toml
asyncio_mode = "auto"
```

并 `uv add --dev pytest-asyncio`。

- [ ] **Step 2: 跑测试确认失败**

Run: `uv add --dev pytest-asyncio && uv run pytest tests/test_overlay.py -v`
Expected: FAIL with `ModuleNotFoundError: ... src.overlay_server`

- [ ] **Step 3: 实现 src/overlay_server.py**

```python
import os
from aiohttp import web


class OverlayServer:
    def __init__(self, cfg: dict, get_state):
        self.port = int(cfg.get("port", 8787))
        self.template_path = cfg.get("template_path", "web/overlay.html")
        self.get_state = get_state
        self.runner = None

    def create_app(self) -> web.Application:
        app = web.Application()
        app.router.add_get("/api/state", self._state)
        app.router.add_get("/overlay", self._overlay)
        app.router.add_get("/", self._overlay)
        return app

    async def start(self):
        self.runner = web.AppRunner(self.create_app())
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", self.port)
        await site.start()

    async def stop(self):
        if self.runner:
            await self.runner.cleanup()
            self.runner = None

    async def _state(self, request):
        return web.json_response(self.get_state())

    async def _overlay(self, request):
        if not os.path.exists(self.template_path):
            return web.Response(text="overlay.html not found", status=404)
        with open(self.template_path, "r", encoding="utf-8") as f:
            return web.Response(text=f.read(), content_type="text/html")
```

- [ ] **Step 4: 跑测试确认通过**

Run: `uv run pytest tests/test_overlay.py -v`
Expected: 1 passed

- [ ] **Step 5: Commit**

```bash
git add src/overlay_server.py tests/test_overlay.py pyproject.toml uv.lock
git commit -m "feat: add local overlay state server"
```

---

### Task 7: overlay.html + main 接线

**Files:**
- Create: `web/overlay.html`
- Modify: `main.py`

**Interfaces:**
- Consumes: Task 6 `OverlayServer`、Task 4 `aggregator.snapshot()`、`self.store`、`self.session_id`
- Produces: `http://127.0.0.1:<port>/overlay` 可加入 OBS 浏览器源

- [ ] **Step 1: 写 web/overlay.html**

```html
<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<title>观众在问</title>
<style>
  body { margin:0; background:rgba(0,0,0,0); font-family:-apple-system,"PingFang SC",sans-serif; }
  body.dark { background:rgba(20,20,28,.75); }
  .wrap { padding:12px; }
  h1 { color:#fff; font-size:18px; margin:0 0 8px; opacity:.9; }
  .card { display:flex; align-items:center; gap:8px; background:rgba(255,90,60,.85);
          color:#fff; border-radius:10px; padding:8px 12px; margin-bottom:6px;
          font-size:16px; }
  .count { background:rgba(255,255,255,.25); border-radius:8px; padding:1px 8px;
           font-weight:700; font-size:14px; flex-shrink:0; }
</style>
</head>
<body>
<div class="wrap">
  <h1>🔥 观众在问</h1>
  <div id="list"></div>
</div>
<script>
const params = new URLSearchParams(location.search);
if (params.get("theme") === "dark") document.body.classList.add("dark");
const max = parseInt(params.get("max") || "5", 10);
async function tick() {
  try {
    const r = await fetch("/api/state");
    const data = await r.json();
    const list = document.getElementById("list");
    list.innerHTML = "";
    (data.hot || []).slice(0, max).forEach(item => {
      const div = document.createElement("div");
      div.className = "card";
      const c = document.createElement("span");
      c.className = "count"; c.textContent = item.count;
      const t = document.createElement("span"); t.textContent = item.text;
      div.append(c, t); list.append(div);
    });
  } catch (e) { /* overlay 静默重试 */ }
}
tick(); setInterval(tick, 3000);
</script>
</body>
</html>
```

- [ ] **Step 2: 接进 main.py**

import 区加：

```python
from src.overlay_server import OverlayServer
```

`__init__` 末尾加：

```python
        self.overlay = None
```

`run()` 中，`await asyncio.gather(...)` 之前加：

```python
        if self.config.get('overlay.enabled', False):
            session_row = {"session_id": self.session_id}
            self.overlay = OverlayServer(
                self.config.get('overlay', {}),
                get_state=lambda: {
                    "hot": self.aggregator.snapshot(
                        int(self.config.get('overlay.max_items', 5))),
                    "session": session_row,
                    "now": time.time(),
                },
            )
            await self.overlay.start()
            port = self.config.get('overlay.port', 8787)
            self.logger.info(f"🖥️ Overlay: http://127.0.0.1:{port}/overlay?max=5")
```

`finally:` 块中，`self.store.close()` 之前加：

```python
            if self.overlay:
                await self.overlay.stop()
```

- [ ] **Step 3: 在 config.yaml 加配置段**

```yaml
# OBS Overlay（浏览器源）
overlay:
  enabled: true
  port: 8787
  max_items: 5
  window_seconds: 300
  template_path: "web/overlay.html"
```

- [ ] **Step 4: 手动验证**

Run: `uv run python main.py`，开播后浏览器打开 `http://127.0.0.1:8787/overlay`，用小号发 2 条相同问题。
Expected: overlay 页 3 秒内出现带计数徽章的问题卡片；OBS 里添加浏览器源填同一 URL 即可叠加到直播画面。

- [ ] **Step 5: Commit**

```bash
git add web/overlay.html main.py config/config.yaml.example
git commit -m "feat: hot-questions overlay page for OBS browser source"
```

---

### Task 8: TTSService —— 朗读队列

**Files:**
- Create: `src/tts_service.py`
- Test: `tests/test_tts.py`

**Interfaces:**
- Produces: `TTSService(config, synth=None, player=None)`；`speak(text: str)`（同步入队）；`await start()` / `await stop()`；`is_busy()`。合成与播放均可注入以便测试。

- [ ] **Step 1: 写失败测试**

`tests/test_tts.py`：

```python
import asyncio, time
from src.tts_service import TTSService

async def test_speaks_and_throttles():
    played = []  # 记录 (序号, 播放开始时刻)
    async def fake_synth(text, voice, path):
        with open(path, "w") as f:
            f.write("x")
    async def fake_player(path):
        played.append(time.monotonic())
        await asyncio.sleep(0.01)

    cfg = {"enabled": True, "voice": "test", "min_interval": 0.2}
    tts = TTSService(cfg, synth=fake_synth, player=fake_player)
    await tts.start()
    tts.speak("第一条"); tts.speak("第二条"); tts.speak("第三条")
    await asyncio.sleep(1.0)
    await tts.stop()
    assert len(played) == 3
    gaps = [b - a for a, b in zip(played, played[1:])]
    assert all(g >= 0.15 for g in gaps), f"节流失效: {gaps}"

async def test_disabled_is_noop():
    played = []
    async def fake_synth(text, voice, path):
        raise AssertionError("should not synth")
    async def fake_player(path):
        played.append(path)
    tts = TTSService({"enabled": False}, synth=fake_synth, player=fake_player)
    await tts.start()
    tts.speak("不会读")
    await asyncio.sleep(0.2)
    await tts.stop()
    assert played == []

async def test_dry_run_writes_log(tmp_path):
    log = tmp_path / "tts.log"
    tts = TTSService({"enabled": True, "dry_run": True,
                      "dry_log": str(log), "min_interval": 0})
    await tts.start()
    tts.speak("干跑一条")
    await asyncio.sleep(0.3)
    await tts.stop()
    assert "干跑一条" in log.read_text(encoding="utf-8")
```

- [ ] **Step 2: 跑测试确认失败**

Run: `uv run pytest tests/test_tts.py -v`
Expected: FAIL `ModuleNotFoundError`

- [ ] **Step 3: 实现 src/tts_service.py**

```python
import asyncio
import os
import sys
import tempfile
import time

import edge_tts

from src.logger import setup_logger


def _default_player_cmd(path: str) -> str:
    if sys.platform == "darwin":
        return f'afplay "{path}"'
    # 注意：Windows 的 Media.SoundPlayer 只支持 WAV，不支持 edge-tts 输出的 MP3
    # （微软文档明示），所以 win32/linux 统一走 ffplay；无 ffplay 时该次朗读静默跳过
    return f'ffplay -nodisp -autoexit -loglevel quiet "{path}"'


async def _default_synth(text: str, voice: str, path: str):
    await edge_tts.Communicate(text, voice).save(path)


class TTSService:
    """串行朗读队列 + 最小间隔节流。synth/player 可注入。"""

    def __init__(self, cfg: dict, synth=None, player=None):
        self.enabled = bool(cfg.get("enabled", False))
        self.voice = cfg.get("voice", "zh-CN-XiaoxiaoNeural")
        self.min_interval = float(cfg.get("min_interval", 20))
        self.dry_run = bool(cfg.get("dry_run", False))
        self.dry_log = cfg.get("dry_log", "logs/tts_dryrun.log")
        self._synth = synth or _default_synth
        self._player = player or _default_player_cmd
        self._queue: asyncio.Queue = asyncio.Queue()
        self._task = None
        self._last_spoke = 0.0
        self.logger = setup_logger("TTS")

    def speak(self, text: str):
        if self.enabled and text:
            self._queue.put_nowait(text)

    async def start(self):
        if self.enabled and self._task is None:
            self._task = asyncio.create_task(self._worker())

    async def stop(self):
        if self._task:
            await self._queue.put(None)
            await self._task
            self._task = None

    async def _worker(self):
        while True:
            text = await self._queue.get()
            if text is None:
                break
            gap = time.monotonic() - self._last_spoke
            if gap < self.min_interval:
                await asyncio.sleep(self.min_interval - gap)
            if self.dry_run:  # 验收模式：只记不读，供 uat.py 断言
                os.makedirs(os.path.dirname(self.dry_log) or ".", exist_ok=True)
                with open(self.dry_log, "a", encoding="utf-8") as f:
                    f.write(text + "\n")
                self._last_spoke = time.monotonic()
                continue
            path = os.path.join(tempfile.gettempdir(), f"penggen_tts_{int(time.time()*1000)}.mp3")
            try:
                await self._synth(text, self.voice, path)
                result = self._player(path)
                if asyncio.iscoroutine(result):
                    await result  # 注入的 async fake player（测试用）
                else:
                    proc = await asyncio.create_subprocess_shell(result)
                    await proc.wait()
            except Exception as e:
                self.logger.error(f"TTS failed: {e}")
            finally:
                self._last_spoke = time.monotonic()
                try:
                    if os.path.exists(path):
                        os.unlink(path)
                except OSError:
                    pass
```

- [ ] **Step 4: 跑测试确认通过**

Run: `uv run pytest tests/test_tts.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add src/tts_service.py tests/test_tts.py
git commit -m "feat: add throttled edge-tts speech queue"
```

---

### Task 9: TTS 接线 + 配置

**Files:**
- Modify: `main.py`、`config/config.yaml`

**Interfaces:**
- Consumes: Task 5 的 `self.tts` 占位、Task 8 `TTSService`
- Produces: 完整朗读行为（老朋友 / 热点问题 / all 模式逐条）

- [ ] **Step 1: main.py 接线**

import 区加：

```python
from src.tts_service import TTSService
```

`run()` 中（overlay 启动代码之后、`asyncio.gather` 之前）加：

```python
        if self.config.get('tts.enabled', False):
            self.tts = TTSService(self.config.get('tts', {}))
            await self.tts.start()
            self.logger.info("🔊 TTS enabled.")
```

`finally:` 中 `await self.overlay.stop()` 之后加：

```python
            if self.tts:
                await self.tts.stop()
```

`_handle_new_comment` 中，`processed_comment` 的 `logger.info("🚀 ...")` 之后加 all 模式逐条朗读：

```python
            if self.config.get('tts.mode', 'hot') == 'all' and self.tts:
                self.tts.speak(f"{comment['user']}说：{comment['content'][:30]}")
```

同 Step 内追加 reply_generator persona 外置（架构评审 M3，TikTok 前置：文案进配置不改代码）。

`src/reply_generator.py` 中，prompt 构造改为：

```python
        persona = self.config.get(
            'ai.persona_template',
            '你是{platform}直播间的 AI 数字人助手，主播"{host_name}"正在{host_status}。'
        ).format(platform=self.config.get('platform', '小红书'),
                 host_name=host_name, host_status=host_status)
        max_chars = int(self.config.get('ai.max_reply_chars', 30))

        prompt = f"""{persona}
{extra_instr}
最近评论：
{self._format_recent_comments(context_str)}

当前观众 {comment['user']} 说：{comment['content']}

请生成一个友好、简短的回复（不超过{max_chars}字），保持直播间活跃氛围。
```

（prompt 其余要求行与 `max_tokens` 不变；缺省值 = 现文案，行为零变化。）

- [ ] **Step 2: config.yaml 加配置段**

```yaml
# 平台标识（TikTok 前置：persona/选择器文件都按它路由）
platform: "xiaohongshu"

# TTS 朗读
tts:
  enabled: true
  mode: "hot"            # hot(只读热点/老朋友) | all(逐条读)；关闭用 enabled: false
  voice: "zh-CN-XiaoxiaoNeural"
  hot_threshold: 2       # 同类问题达到几条算热点
  min_interval: 20       # 两次朗读最小间隔（秒）
  templates:             # 播报文案外置：TikTok 多语言时改配置不改代码
    hot: "已经有 {count} 个人在问：{text}"
    returning: "老朋友来了，{user} 已经来过 {n} 次啦"
```

- [ ] **Step 3: 手动验证**

Run: `uv run python main.py`，小号连发 2 条"多少钱"。
Expected: 20 秒内听到"已经有 2 个人在问：多少钱"；macOS 直接外放（OBS 用麦克风收音即可带入直播；如需纯净音源再配 BlackHole，后续可选）。

- [ ] **Step 4: 跑全量测试 + Commit**

```bash
uv run pytest -v
git add main.py config/config.yaml.example
git commit -m "feat: speak hot questions and returning viewers via tts"
```

---

### Task 10: 一键开播 launcher

**Files:**
- Create: `src/launcher.py`、`launch.py`
- Test: `tests/test_launcher.py`
- Modify: `config/config.yaml`

**Interfaces:**
- Produces: `build_commands(cfg: dict, obs: bool = True, music: bool = True) -> list[str]`；`run_commands(cmds: list[str]) -> None`；`launch.py [--no-obs] [--no-music]` 入口（先执行启动命令，再运行 AssistantApp）

- [ ] **Step 1: 写失败测试**

`tests/test_launcher.py`：

```python
from src.launcher import build_chrome_command, build_commands, port_open

def test_build_commands_full():
    cfg = {"obs": True, "obs_app_name": "OBS", "music_command": "open -a Music"}
    cmds = build_commands(cfg, obs=True, music=True)
    assert cmds == ['open -a "OBS"', "open -a Music"]

def test_build_commands_flags():
    cfg = {"obs": True, "obs_app_name": "OBS", "music_command": "open -a Music"}
    assert build_commands(cfg, obs=False, music=True) == ["open -a Music"]
    assert build_commands(cfg, obs=True, music=False) == ['open -a "OBS"']

def test_build_commands_disabled_in_config():
    cfg = {"obs": False, "music_command": ""}
    assert build_commands(cfg, obs=True, music=True) == []

def test_port_open_true_false():
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.listen(1)
    assert port_open(port) is True
    s.close()
    assert port_open(port) is False

def test_chrome_command_only_for_attach():
    assert build_chrome_command({"mode": "persistent"}, "http://x") is None
    cmd = build_chrome_command({"mode": "attach", "cdp_port": 9999}, "http://x")
    assert cmd is not None
    assert "--remote-debugging-port=9999" in cmd
    assert "http://x" in cmd and "--user-data-dir=" in cmd

def test_chrome_command_skips_when_port_open(monkeypatch):
    monkeypatch.setattr("src.launcher.port_open", lambda p, host="127.0.0.1": True)
    assert build_chrome_command({"mode": "attach"}, "http://x") is None
```

- [ ] **Step 2: 跑测试确认失败**

Run: `uv run pytest tests/test_launcher.py -v`
Expected: FAIL `ModuleNotFoundError`

- [ ] **Step 3: 实现 src/launcher.py 与 launch.py**

`src/launcher.py`：

```python
import os
import socket
import subprocess


def build_commands(cfg: dict, obs: bool = True, music: bool = True) -> list[str]:
    cmds = []
    if obs and cfg.get("obs", True) and cfg.get("obs_app_name"):
        cmds.append(f'open -a "{cfg["obs_app_name"]}"')
    if music and cfg.get("music_command"):
        cmds.append(cfg["music_command"])
    return cmds


def run_commands(cmds: list[str]):
    for cmd in cmds:
        subprocess.run(cmd, shell=True, check=False)


def port_open(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((host, port)) == 0


def build_chrome_command(browser_cfg: dict, url: str) -> str | None:
    """attach 模式且调试端口未开时，返回拉起独立 profile Chrome 的命令；否则 None。"""
    if browser_cfg.get("mode") != "attach":
        return None
    port = int(browser_cfg.get("cdp_port", 9222))
    if port_open(port):
        return None
    profile = os.path.expanduser(
        browser_cfg.get("chrome_profile", "~/.penggen/chrome-profile"))
    return (f'open -na "Google Chrome" --args --remote-debugging-port={port} '
            f'--user-data-dir="{profile}" "{url}"')
```

`launch.py`（项目根）：

```python
"""一键开播：OBS + 音乐 + 捧哏。用法：uv run launch.py [--no-obs] [--no-music]"""
import argparse
import asyncio
import time

from src.config_loader import ConfigLoader
from src.launcher import build_chrome_command, build_commands, run_commands
from main import AssistantApp


def main_cli():
    parser = argparse.ArgumentParser(description="一键开播")
    parser.add_argument("--no-obs", action="store_true", help="不启动 OBS")
    parser.add_argument("--no-music", action="store_true", help="不启动音乐")
    args = parser.parse_args()

    config = ConfigLoader()

    # attach 模式：先拉起带调试端口的 Chrome（独立 profile，登录持久化）
    chrome_cmd = build_chrome_command(config.get('browser', {}) or {}, config.live_url)
    if chrome_cmd:
        print(f"🚀 {chrome_cmd}")
        run_commands([chrome_cmd])
        time.sleep(3)  # 等 Chrome 就绪，penggen 会自动 attach

    cmds = build_commands(config.get("launcher", {}),
                          obs=not args.no_obs, music=not args.no_music)
    for cmd in cmds:
        print(f"🚀 {cmd}")
    run_commands(cmds)
    print("✅ 外围应用已启动，启动捧哏…（如未登录会在浏览器里提示登录）")

    app = AssistantApp()
    try:
        asyncio.run(app.run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main_cli()
```

`config/config.yaml` 加：

```yaml
# 一键开播
launcher:
  obs: true
  obs_app_name: "OBS"          # macOS「应用程序」里的名字
  music_command: 'open -a Music'  # 换成你的歌单，如 'open "music.m3u"'
```

- [ ] **Step 4: 跑测试确认通过 + 冒烟**

Run: `uv run pytest tests/test_launcher.py -v && uv run python launch.py --no-obs --no-music`（后者应进入正常捧哏流程；browser.mode=attach 时会先拉起独立 profile 的 Chrome，登录一次后以后免登录）
Expected: 6 passed；launch 流程正常

- [ ] **Step 5: Commit**

```bash
git add src/launcher.py launch.py tests/test_launcher.py config/config.yaml.example
git commit -m "feat: one-command launch with chrome cdp bootstrap"
```

---

### Task 11（可选，需一次真实开播验证）: 推流码自动复制到剪贴板

**Files:**
- Modify: `src/launcher.py`、`config/config.yaml`

**Interfaces:**
- Consumes: BrowserManager 的 `self.page`（已登录控制台）
- Produces: `async def copy_stream_key(page, cfg) -> bool`；config 不配置选择器时**静默跳过**

> ⚠️ 诚实说明：推流码所在 DOM 的选择器无法离线得知，必须在一次真实开播时打开控制台"推流设置"页，用浏览器 DevTools 找到后填入 `selectors.stream_key`。**选择器没填之前，本功能不生效也不报错。**

- [ ] **Step 1: 写测试（用假 page 对象）**

`tests/test_launcher.py` 追加：

```python
import asyncio
from src.launcher import copy_stream_key

class FakePage:
    def __init__(self, value): self._v = value
    async def evaluate(self, script): return self._v

async def test_copy_stream_key_skips_without_selector(monkeypatch):
    ran = {}
    def fake_pbcopy(text): ran["copied"] = text
    monkeypatch.setattr("src.launcher._copy_to_clipboard", fake_pbcopy)
    ok = await copy_stream_key(FakePage("rtmp://x"), cfg={}, selectors={})
    assert ok is False and ran == {}

async def test_copy_stream_key_copies_when_found(monkeypatch):
    ran = {}
    monkeypatch.setattr("src.launcher._copy_to_clipboard", lambda t: ran.update(text=t))
    ok = await copy_stream_key(FakePage("rtmp://push?key=abc"),
                               cfg={}, selectors={"stream_key": ".key-elem"})
    assert ok is True and ran["text"] == "rtmp://push?key=abc"
```

- [ ] **Step 2: 实现**

`src/launcher.py` 追加：

```python
import platform


def _copy_to_clipboard(text: str):
    if platform.system() == "darwin":
        import subprocess
        subprocess.run("pbcopy", input=text.encode(), check=False)


async def copy_stream_key(page, cfg: dict, selectors: dict) -> bool:
    selector = selectors.get("stream_key")
    if not selector:
        return False
    try:
        value = await page.evaluate(
            f"() => {{ const el = document.querySelector('{selector}');"
            f" return el ? el.innerText.trim() : null; }}"
        )
    except Exception:
        return False
    if value:
        _copy_to_clipboard(value)
        return True
    return False
```

`launch.py` 中 `run_commands(cmds)` 之后无法访问 page（浏览器由 AssistantApp 打开），故把复制动作挂进 `main.py`：`run()` 里登录确认（`browser_manager.start()` 返回）之后加：

```python
        from src.launcher import copy_stream_key
        key_url = self.config.get('live.stream_key_url')
        if key_url and self.config.get('driver', 'real') != 'replay':  # replay 无页面，跳过
            await self.browser_manager.page.goto(key_url)
            ok = await copy_stream_key(self.browser_manager.page, {},
                                       self.config.selectors)
            if ok:
                self.logger.info("📋 推流地址已复制到剪贴板，粘贴进 OBS 即可")
            await self.browser_manager.page.go_back()
```

`config/config.yaml` 的 `selectors` 段加（值留空 = 关闭）：

```yaml
  stream_key: ""   # 待真实开播时用 DevTools 找到推流码元素后填入
```

`live` 段加：

```yaml
  stream_key_url: ""  # 推流设置页 URL；留空跳过
```

- [ ] **Step 3: 跑测试 + Commit**

```bash
uv run pytest tests/test_launcher.py -v
git add src/launcher.py launch.py main.py config/config.yaml.example tests/test_launcher.py
git commit -m "feat: optional stream-key clipboard copy behind config selectors"
```

---

### Task 12: 场后报告

**Files:**
- Create: `src/report.py`
- Test: `tests/test_report.py`
- Modify: `main.py`、`.gitignore`

**Interfaces:**
- Consumes: Task 2 `Store` 的表结构
- Produces: `generate_report(store, session_id, hot_questions, metrics) -> str`（返回报告文件路径），报告写入 `reports/`

- [ ] **Step 1: 写失败测试**

`tests/test_report.py`：

```python
import time
from src.report import generate_report
from src.store import Store

def test_report_content(tmp_path):
    store = Store(str(tmp_path / "db.sqlite"))
    s1 = store.start_session()
    # alice 新观众 2 条；bob 回头客 1 条（先在旧场次出现）
    s0 = store.start_session()
    store.note_viewer_presence("bob", s0, time.time())
    store.record_comment(s0, "bob", "hi", False, time.time())
    store.end_session(s0)

    store.note_viewer_presence("alice", s1, time.time())
    store.record_comment(s1, "alice", "多少钱", False, time.time())
    store.record_comment(s1, "alice", "包邮吗", False, time.time())
    store.note_viewer_presence("bob", s1, time.time())
    store.record_comment(s1, "bob", "主播加油", False, time.time())
    store.record_comment(s1, "主播", "谢谢", True, time.time())
    store.end_session(s1)

    path = generate_report(store, s1,
                           hot_questions=[{"text": "多少钱", "count": 2}],
                           metrics={"replies_sent": 3}, out_dir=str(tmp_path))
    text = open(path, encoding="utf-8").read()
    assert "发言观众: 2 人" in text       # alice + bob（不含主播）
    assert "新观众 1" in text and "回头观众 1" in text
    assert "alice" in text and "多少钱" in text
    store.close()
```

- [ ] **Step 2: 跑测试确认失败**

Run: `uv run pytest tests/test_report.py -v`
Expected: FAIL `ModuleNotFoundError`

- [ ] **Step 3: 实现 src/report.py**

```python
import os
import time
from datetime import datetime


def generate_report(store, session_id: int, hot_questions: list,
                    metrics: dict, out_dir: str = "reports") -> str:
    os.makedirs(out_dir, exist_ok=True)
    conn = store.conn

    session = conn.execute(
        "SELECT started_at, ended_at FROM sessions WHERE id=?", (session_id,)
    ).fetchone()
    end = session["ended_at"] or time.time()
    duration_min = max((end - session["started_at"]) / 60, 0)

    unique = conn.execute(
        "SELECT COUNT(DISTINCT user) AS n FROM comments WHERE session_id=? AND is_host=0",
        (session_id,),
    ).fetchone()["n"]

    returning = conn.execute(
        """SELECT COUNT(*) AS n FROM (
             SELECT user FROM viewer_sessions WHERE session_id=?
             GROUP BY user HAVING COUNT(*) > 1)""",
        (session_id,),
    ).fetchone()["n"]
    new = conn.execute(
        """SELECT COUNT(*) AS n FROM (
             SELECT user FROM viewer_sessions WHERE session_id=?
             GROUP BY user HAVING COUNT(*) = 1)""",
        (session_id,),
    ).fetchone()["n"]

    top_talkers = conn.execute(
        """SELECT user, COUNT(*) AS c FROM comments
           WHERE session_id=? AND is_host=0 GROUP BY user ORDER BY c DESC LIMIT 5""",
        (session_id,),
    ).fetchall()

    date = datetime.now().strftime("%Y-%m-%d")
    path = os.path.join(out_dir, f"session_{session_id}_{date}.md")
    lines = [
        f"# 直播报告 · 场次 {session_id} · {date}",
        "",
        f"- 时长: {duration_min:.0f} 分钟（代理指标：以捧哏运行时间为准）",
        f"- 发言观众: {unique} 人（新观众 {new} / 回头观众 {returning}）",
        f"- AI 发送回复: {metrics.get('replies_sent', 0)} 条",
        "",
        "## 🔥 本场热点问题",
        "",
    ]
    for q in hot_questions:
        lines.append(f"- {q['text']}（{q['count']} 次）")
    lines += ["", "## 💬 发言最多", ""]
    for row in top_talkers:
        lines.append(f"- {row['user']}（{row['c']} 条）")
    lines += [
        "",
        "> 数据边界：以上仅统计公屏可见发言；观看时长/粉丝身份官方不暴露，不做推断。",
        "",
    ]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path
```

- [ ] **Step 4: 跑测试确认通过**

Run: `uv run pytest tests/test_report.py -v`
Expected: 1 passed

- [ ] **Step 5: main.py 接线**

`run()` 的 `finally:` 中，`await self.overlay.stop()` 之后、`self.store.close()` 之前加：

```python
            try:
                from src.report import generate_report
                path = generate_report(self.store, self.session_id,
                                       hot_questions=self.aggregator.snapshot(10),
                                       metrics=self.metrics)
                self.logger.info(f"📄 直播报告已生成: {path}")
            except Exception as e:
                self.logger.warning(f"报告生成失败: {e}")
```

`.gitignore` 追加：

```
data/
reports/
```

- [ ] **Step 6: 全量测试 + 手动验证 + Commit**

```bash
uv run pytest -v
# 手动：跑一场短直播后检查 reports/session_*.md
git add src/report.py tests/test_report.py main.py .gitignore
git commit -m "feat: post-live markdown report with viewer proxies"
```

---

### Task 13: 文档收尾

**Files:**
- Modify: `README.md`、`config/config.yaml.example`

- [ ] **Step 1: README 增加"直播工作台"章节**

在 README 的"实时指令控制"章节后插入：

```markdown
## 直播工作台（Workbench）

| 功能 | 开关 | 说明 |
|---|---|---|
| 登录持久化 | `browser.mode` | `persistent` 免重复登录；`attach` 连常驻 Chrome（launch.py 自动拉起） |
| 热点问题 overlay | `overlay.enabled` | OBS 添加浏览器源：`http://127.0.0.1:8787/overlay?max=5` |
| TTS 朗读 | `tts.enabled` | `mode: hot` 只读热点和老朋友；`all` 逐条读 |
| 观众档案 | 始终开启 | 数据在 `data/penggen.db`，回头观众自动播报 |
| 场后报告 | 始终开启 | 结束时写入 `reports/session_*.md` |
| 一键开播 | — | `uv run launch.py`（Chrome+OBS+音乐+捧哏） |
| Agent 验收 | — | `uv run uat.py preflight / replay / live-watch` |

数据边界：仅记录公屏可见内容（昵称/评论/时间），不推断粉丝身份与观看时长。
```

- [ ] **Step 2: 同步 config.yaml.example**

把 Task 0/7/9/10/14 新增的 `browser`/`overlay`/`tts`/`launcher`/`storage`/`driver`/`replay` 段与 `selectors.stream_key` 同步进 `config/config.yaml.example`（注释保留）。

- [ ] **Step 3: selectors 平台化（架构评审 M2，TikTok 前置）**

把 `config/config.yaml` 的 `selectors:` 整段平移到新文件 `config/selectors/xiaohongshu.yaml`（原内联段保留作回退），`src/config_loader.py` 的 selectors/live_url property 改为按 `platform` 键路由：

```python
    @property
    def selectors(self) -> Dict[str, Any]:
        platform = self.get('platform', 'xiaohongshu')
        path = f"config/selectors/{platform}.yaml"
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                return yaml.safe_load(f) or {}
        return self.get('selectors', {})  # 回退：未拆文件时用内联段

    @property
    def live_url(self) -> str:
        platform = self.get('platform', 'xiaohongshu')
        return self.get(f'live.{platform}.url') or self.get('live.url')
```

（`config_loader.py` 顶部已有 `import os`/`import yaml`；Task 11 的 `stream_key` 若在本步之后添加，直接写进平台文件。）

- [ ] **Step 4: 全量回归 + Commit**

```bash
uv run pytest -v
uv run python -c "import main"
git add README.md config/config.yaml.example config/selectors/ src/config_loader.py
git commit -m "refactor: per-platform selectors routing for multi-platform readiness"
```

---

### Task 14: ReplayDriver —— 假弹幕驱动（L1 验收地基）

**Files:**
- Create: `src/replay_driver.py`、`src/driver.py`、`tests/replay/hot_question.yaml`
- Modify: `main.py`、`src/comment_listener.py`、`config/config.yaml`、`.gitignore`
- Test: `tests/test_replay_driver.py`

**Interfaces:**
- Consumes: 与 `CommentListener` 相同接口：`set_callback(cb)` / `await setup_bridge()` / `await inject_script() -> bool` / `await is_active() -> bool`，额外 `stop()` / `wait_finished()`
- Produces: 配置键 `driver: real | replay`（默认 real，零影响）；`AssistantApp(config_path: str | None = None)` 支持 UAT 临时配置；`src/driver.py` 的 `CommentDriver` Protocol（main 只依赖协议，未来 TikTok websocket 驱动作为第三实现，架构评审 M1）；Task 15 的 replay 验收依赖本任务

- [ ] **Step 1: 写回放剧本**

`tests/replay/hot_question.yaml`（对应 AC3/AC4）：

```yaml
comments:
  - {delay: 0,  user: "小号A",   content: "这个多少钱"}
  - {delay: 6,  user: "小号B",   content: "这个多少钱啊"}
  - {delay: 9,  user: "小号C",   content: "主播好可爱"}
  - {delay: 12, user: "常客小林", content: "又来啦"}
  - {delay: 16, user: "小号A",   content: "什么时候发货"}
  - {delay: 22, user: "温小乐",  content: "[status] 正在讲解新品", is_host: true}
```

- [ ] **Step 2: 写失败测试**

`tests/test_replay_driver.py`：

```python
import asyncio
from src.replay_driver import ReplayDriver

class FakeConfig:
    def __init__(self, data):
        self.data = {"logging": {"level": "INFO", "file_path": "logs/test.log"}, **data}
    def get(self, key, default=None):
        cur = self.data
        for k in key.split('.'):
            if isinstance(cur, dict) and k in cur:
                cur = cur[k]
            else:
                return default
        return cur

async def test_replay_delivers_all_comments(tmp_path):
    script = tmp_path / "s.yaml"
    script.write_text(
        "comments:\n"
        "  - {delay: 0, user: A, content: hi}\n"
        "  - {delay: 0.2, user: B, content: yo}\n", encoding="utf-8")
    cfg = FakeConfig({'replay': {'script_path': str(script), 'speed': 10.0}})
    got = []

    async def cb(comment):
        got.append(comment)

    drv = ReplayDriver(cfg)
    drv.set_callback(cb)
    assert await drv.inject_script() is True
    await asyncio.sleep(1.0)
    assert [g['user'] for g in got] == ['A', 'B']
    assert await drv.is_active() is True
    await drv.stop()
```

- [ ] **Step 3: 跑测试确认失败**

Run: `uv run pytest tests/test_replay_driver.py -v`
Expected: FAIL `ModuleNotFoundError`

- [ ] **Step 4: 实现 src/replay_driver.py**

```python
import asyncio

import yaml

from src.logger import setup_logger


class ReplayDriver:
    """与 CommentListener 同接口的假驱动：按剧本时间线回放评论（L1 验收用）。"""

    def __init__(self, config):
        self.config = config
        self.callback = None
        self._active = False
        self._task = None
        self.logger = setup_logger("ReplayDriver",
                                   level=config.get('logging.level', 'INFO'),
                                   file_path=config.get('logging.file_path', 'logs/assistant.log'))
        self.speed = float(config.get('replay.speed', 1.0))
        self.script_path = config.get('replay.script_path', 'tests/replay/hot_question.yaml')
        with open(self.script_path, encoding='utf-8') as f:
            self.script = yaml.safe_load(f)['comments']

    def set_callback(self, callback):
        self.callback = callback

    async def setup_bridge(self):
        return True

    async def inject_script(self) -> bool:
        if self._active:
            return True
        self._active = True
        self._task = asyncio.create_task(self._play())
        return True

    async def is_active(self) -> bool:
        return self._active

    async def wait_finished(self):
        """等剧本播完（uat replay 模式下 main.run 用它替代无限循环）。"""
        if self._task:
            await self._task

    async def stop(self):
        self._active = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _play(self):
        loop = asyncio.get_event_loop()
        start = loop.time()
        for item in self.script:
            target = start + float(item.get('delay', 0)) / self.speed
            delay = target - loop.time()
            if delay > 0:
                await asyncio.sleep(delay)
            if not self.callback:
                continue
            self.logger.info(f"🎬 replay: {item['user']}: {item['content']}")
            await self.callback({
                'user': item['user'],
                'content': item['content'],
                'is_host': bool(item.get('is_host', False)),
            })
        self.logger.info("🎬 replay 剧本播放完毕")
```

同 Step 新建 `src/driver.py`（驱动统一接口，架构评审 M1：消灭鸭子类型，main 只依赖协议）：

```python
from typing import Protocol, runtime_checkable


@runtime_checkable
class CommentDriver(Protocol):
    """弹幕驱动统一接口：真实浏览器监听、replay 回放、未来的 TikTok websocket
    驱动都实现它；main.py 只依赖此协议（DIP），平台差异不外溢。"""

    def set_callback(self, callback) -> None: ...
    async def setup_bridge(self) -> bool: ...
    async def inject_script(self) -> bool: ...
    async def is_active(self) -> bool: ...
    async def stop(self) -> None: ...
```

并给 `src/comment_listener.py` 的 CommentListener 补 no-op `stop()`（接口对齐，main 不再用 hasattr 探测）：

```python
    async def stop(self):
        """接口一致性：真实浏览器驱动无需清理动作。"""
```

（`main.py` 可选：`self.listener` 注解为 `CommentDriver | None`。）

- [ ] **Step 5: main.py 接线（三处）**

① `AssistantApp.__init__` 改签名并接驱动：

```python
    def __init__(self, config_path: str | None = None):
        self.config = ConfigLoader(config_path) if config_path else ConfigLoader()
```

② `run()` 中，浏览器启动改为条件分支：

```python
        if self.config.get('driver', 'real') == 'replay':
            self.logger.info("🎬 Replay 模式：跳过浏览器启动")
        else:
            await self.browser_manager.start()
```

listener 构造改为：

```python
        if self.config.get('driver', 'real') == 'replay':
            self.listener = ReplayDriver(self.config)
        else:
            self.listener = CommentListener(self.browser_manager.page,
                                            self.config, self.processor)
        self.listener.set_callback(self._handle_new_comment)
        await self.listener.setup_bridge()
```

（import 区加 `from src.replay_driver import ReplayDriver`；原 `_monitor_and_reinject` 开头加：）

```python
        if self.config.get('driver', 'real') == 'replay':
            await self.listener.inject_script()  # 只触发一次播放
            return
```

`asyncio.gather(...)` 改为：

```python
        if self.config.get('driver', 'real') == 'replay':
            await self.listener.inject_script()   # 首次播放在这里触发（评审 B1：
            await self.listener.wait_finished()   #  monitor 不再被调度，必须在此显式触发）
        else:
            await asyncio.gather(
                self._report_metrics(),
                self._monitor_and_reinject()
            )
```

（`_monitor_and_reinject` 开头的 replay early-return 保留作防御，但不再是触发点。）

③ `finally:` 块最前面加：

```python
            await self.listener.stop()   # 两个驱动都实现了 stop（CommentDriver Protocol）
```

- [ ] **Step 6: config.yaml 加配置段 + gitignore**

```yaml
# 驱动（验收用）
driver: "real"              # real(真实浏览器监听) | replay(剧本回放)
replay:
  script_path: "tests/replay/hot_question.yaml"
  speed: 1.0                # 剧本时间线加速倍数
```

`.gitignore` 追加 `config/uat.yaml`。

- [ ] **Step 7: 跑全量测试 + 手动验证 replay**

Run: `uv run pytest -v && uv run python main.py`（driver 改成 replay 试跑一次，观察日志出现 🎬 与 TTS dry-run 记录，改回 real）
Expected: 全绿；replay 模式下不启动浏览器、播完自动退出生成报告

- [ ] **Step 8: Commit**

```bash
git add src/driver.py src/replay_driver.py src/comment_listener.py main.py tests/ config/config.yaml.example .gitignore
git commit -m "feat: replay driver + CommentDriver protocol for browser-free acceptance"
```

---

### Task 15: uat.py —— Agent 验收入口（preflight / replay / live-watch）

**Files:**
- Create: `uat.py`
- Modify: `.gitignore`（`data/uat_replay.db` 已被 `data/` 覆盖，无额外）

**Interfaces:**
- Consumes: Task 14 ReplayDriver、Task 8 dry_run、Task 12 报告、Task 0 attach 模式
- Produces: `uv run uat.py preflight [--skip-tts]`（L2 体检，exit code 非 0 = 有硬伤）；`uv run uat.py replay [--scenario tests/replay/hot_question.yaml]`（L1 全链路断言，AC3/4/5/7/9）；`uv run uat.py live-watch`（L3 日志分析，真实开播后跑）

- [ ] **Step 1: 实现 uat.py**

```python
"""Agent 验收入口。
uv run uat.py preflight          # L2：配置/端口/TTS/选择器体检
uv run uat.py replay             # L1：回放全链路断言
uv run uat.py live-watch         # L3：真实开播后的日志分析
"""
import argparse
import asyncio
import glob
import json
import os
import re
import socket
import sqlite3
import sys
import time
import urllib.request

import yaml

RESULTS = []


def check(name: str, ok: bool, detail: str = ""):
    RESULTS.append((name, ok, detail))
    flag = "✅" if ok else "❌"
    print(f"{flag} {name}  {detail}")


def skip(name: str, detail: str = ""):
    RESULTS.append((name, None, detail))
    print(f"⏭️  {name}  {detail}")


def port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def load_config(path: str = "config/config.yaml") -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def cmd_preflight(args):
    cfg = load_config()
    import tempfile

    # 1. AI key
    key = os.getenv("AI_API_KEY") or (cfg.get("ai", {}) or {}).get("api_key")
    check("AI API key", bool(key), "环境变量 AI_API_KEY 或 config ai.api_key")

    # 2. db 目录可写
    db_path = (cfg.get("storage", {}) or {}).get("db_path", "data/penggen.db")
    try:
        os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
        with open(db_path, "a"):
            pass
        check("存储可写", True, db_path)
    except OSError as e:
        check("存储可写", False, str(e))

    # 3. overlay 端口
    port = int((cfg.get("overlay", {}) or {}).get("port", 8787))
    if port_open(port):
        skip("overlay 端口", f"port {port} 被占用（捧哏运行中则正常）")
    else:
        check("overlay 端口", True, f"port {port} 空闲")

    # 4. TTS 合成（走网络，可 --skip-tts）
    if args.skip_tts:
        skip("TTS 合成", "--skip-tts")
    else:
        async def _tts():
            import edge_tts
            voice = ((cfg.get("tts", {}) or {}).get("voice", "zh-CN-XiaoxiaoNeural"))
            path = os.path.join(tempfile.gettempdir(), "uat_tts.mp3")
            await edge_tts.Communicate("验收测试", voice).save(path)
            return os.path.getsize(path)
        try:
            size = asyncio.run(_tts())
            check("TTS 合成", size > 1024, f"mp3 {size} bytes")
        except Exception as e:
            check("TTS 合成", False, str(e))

    # 5. 选择器存活（仅 attach 且 Chrome 在跑时可测，AC1 相关）
    browser = cfg.get("browser", {}) or {}
    if browser.get("mode") == "attach" and port_open(int(browser.get("cdp_port", 9222))):
        async def _selectors():
            from playwright.async_api import async_playwright
            pw = await async_playwright().start()
            browser_cdp = await pw.chromium.connect_over_cdp(
                f"http://127.0.0.1:{browser.get('cdp_port', 9222)}")
            ctx = browser_cdp.contexts[0]
            page = ctx.pages[0] if ctx.pages else await ctx.new_page()
            await page.goto(cfg["live"]["url"])
            found = {}
            for name, sel in (cfg.get("selectors", {}) or {}).items():
                try:
                    found[name] = await page.locator(sel).count() > 0
                except Exception:
                    found[name] = False
            await pw.stop()
            return found
        found = asyncio.run(_selectors())
        bad = [k for k, v in found.items() if not v]
        check("控制台选择器存活", not bad, f"失效: {bad}" if bad else "全部命中")
    else:
        skip("控制台选择器存活", "仅 browser.mode=attach 且 Chrome 运行中可测")

    # 6. 回放剧本合法
    try:
        with open((cfg.get("replay", {}) or {}).get("script_path",
                  "tests/replay/hot_question.yaml"), encoding="utf-8") as f:
            n = len(yaml.safe_load(f)["comments"])
        check("回放剧本", n >= 3, f"{n} 条评论")
    except Exception as e:
        check("回放剧本", False, str(e))

    failed = [r for r in RESULTS if r[1] is False]
    print(f"\n结果: {len(RESULTS) - len(failed)} 通过 / {len(failed)} 失败")
    sys.exit(1 if failed else 0)


def cmd_replay(args):
    base = load_config()
    scenario = args.scenario
    speed = 20.0
    port = 8899
    db_path = "data/uat_replay.db"
    if os.path.exists(db_path):
        os.remove(db_path)
    for f in glob.glob("logs/uat_tts.log"):
        os.remove(f)
    if args.seed_returning:  # AC5：预置历史场次，让剧本里的"常客小林"成为回头客
        conn = sqlite3.connect(db_path)
        t = time.time()
        s0 = conn.execute(
            "INSERT INTO sessions(started_at, ended_at, platform) VALUES (?,?,?)",
            (t - 86400, t - 86000, "xiaohongshu")).lastrowid
        conn.execute(
            "INSERT INTO viewer_sessions(platform, user, session_id) VALUES (?,?,?)",
            ("xiaohongshu", "常客小林", s0))
        conn.execute(
            "INSERT INTO viewers(platform, user, first_seen, last_seen, total_comments) "
            "VALUES (?,?,?,?,1)", ("xiaohongshu", "常客小林", t - 86400, t - 86000))
        conn.commit()
        conn.close()

    uat_cfg = dict(base)
    uat_cfg.update({
        "driver": "replay",
        "storage": {"db_path": db_path},
        "tts": {**(base.get("tts") or {}), "enabled": not args.no_tts,
                 "dry_run": True, "dry_log": "logs/uat_tts.log", "min_interval": 0.5},
        "overlay": {**(base.get("overlay") or {}), "enabled": not args.no_overlay,
                     "port": port},
        "replay": {"script_path": scenario, "speed": speed},
        "behavior": {**(base.get("behavior") or {}), "test_mode": True},
    })
    with open("config/uat.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(uat_cfg, f, allow_unicode=True)

    from main import AssistantApp
    app = AssistantApp("config/uat.yaml")

    with open(scenario, encoding="utf-8") as f:
        script = yaml.safe_load(f)["comments"]
    # 注意：不预先固定等待总时长 —— replay 播完后 app 会自行退出并关停 overlay，
    # overlay 状态查询必须用轮询在 task 存活期间完成（评审 B2）

    async def run_all():
        task = asyncio.create_task(app.run())
        await asyncio.sleep(max(c.get('delay', 0) for c in script) / speed + 3)
        state = None
        while state is None and not task.done():  # 轮询：app 存活期间取状态
            try:
                state = json.loads(urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/api/state", timeout=2).read())
            except Exception:
                await asyncio.sleep(0.3)
        await task
        return state or {}

    state = asyncio.run(run_all())
    time.sleep(1)  # 等 finally 里的报告落盘

    # AC 断言
    conn = sqlite3.connect(db_path)
    n_comments = conn.execute("SELECT COUNT(*) FROM comments").fetchone()[0]
    check("AC3/AC4 评论入库", n_comments == len(script), f"{n_comments}/{len(script)}")

    tts_lines = open("logs/uat_tts.log", encoding="utf-8").read() \
        if os.path.exists("logs/uat_tts.log") else ""
    check("AC3 热点播报", "已经有 2 个人在问" in tts_lines, tts_lines.strip()[:80])
    if args.seed_returning:
        check("AC5 老朋友播报",
              "老朋友来了" in tts_lines and "常客小林" in tts_lines,
              f"含常客小林: {'常客小林' in tts_lines}")
    if args.no_tts:
        check("AC4 TTS 禁用隔离", tts_lines == "")

    hot = state.get("hot", [])
    ok = hot and hot[0]["text"] == "这个多少钱" and hot[0]["count"] >= 2
    check("AC3 overlay 状态", bool(ok), json.dumps(hot, ensure_ascii=False)[:80])

    reports = sorted(glob.glob("reports/session_*.md"))
    check("AC7 报告生成", bool(reports), reports[-1] if reports else "无")
    if reports:
        text = open(reports[-1], encoding="utf-8").read()
        check("AC9 数据边界声明", "数据边界" in text)
    conn.close()

    failed = [r for r in RESULTS if r[1] is False]
    print(f"\nL1 验收: {len(RESULTS) - len(failed)} 通过 / {len(failed)} 失败")
    sys.exit(1 if failed else 0)


def cmd_live_watch(args):
    log = "logs/assistant.log"
    if not os.path.exists(log):
        sys.exit("找不到日志文件")
    text = open(log, encoding="utf-8", errors="ignore").read()
    tail = text.rsplit("Session #", 1)[-1]  # 只看最近一场
    counts = {
        "评论入库": len(re.findall(r"New comment", tail)),
        "AI 生成": len(re.findall(r"AI Success", tail)),
        "发送成功": len(re.findall(r"Successfully sent", tail)),
        "replay": len(re.findall(r"🎬 replay:", tail)),
        "错误": len(re.findall(r"ERROR", tail)),
    }
    print("—— 最近一场统计 ——")
    for k, v in counts.items():
        print(f"{k}: {v}")
    print("\n人工清单：① TTS 是否响 ② overlay 是否更新 ③ 回复是否得体 ④ 老朋友播报是否触发")


def main():
    parser = argparse.ArgumentParser(description="捧哏 Agent 验收工具")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("preflight", help="L2 体检")
    p1.add_argument("--skip-tts", action="store_true")
    p2 = sub.add_parser("replay", help="L1 回放验收")
    p2.add_argument("--scenario", default="tests/replay/hot_question.yaml")
    p2.add_argument("--no-overlay", action="store_true", help="AC4：禁用 overlay 验证隔离")
    p2.add_argument("--no-tts", action="store_true", help="AC4：禁用 TTS 验证隔离")
    p2.add_argument("--seed-returning", action="store_true", help="AC5：预置历史场次")
    sub.add_parser("live-watch", help="L3 日志分析")
    args = parser.parse_args()
    {"preflight": cmd_preflight, "replay": cmd_replay,
     "live-watch": cmd_live_watch}[args.cmd](args)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: 跑 L1 验收**

Run: `uv run uat.py replay` → 全部 ✅，exit 0（覆盖 AC3/4/7/9）
Run: `uv run uat.py replay --seed-returning` → AC5 也 ✅
Run: `uv run uat.py replay --no-tts --no-overlay` → AC4 隔离 ✅（入库数不变、无 TTS 输出）

- [ ] **Step 3: 跑 preflight**

Run: `uv run uat.py preflight --skip-tts`（attach + Chrome 在跑时去掉 --skip-tts 并验证选择器项非 SKIP）
Expected: 无 ❌

- [ ] **Step 4: Commit**

```bash
git add uat.py
git commit -m "feat: agent acceptance cli (preflight/replay/live-watch)"
```

---

## 上线顺序建议（执行视角）

1. Task 1 → **Task 0（浏览器三模式，登录持久化是一切真实验收的前提）** → Task 2-3（存储地基）
2. Task 4-5（聚类）→ Task 8-9（TTS）→ **可以先开播用起来**
3. Task 6-7（overlay）→ Task 10（launcher，含 Chrome 拉起）→ Task 12（报告）
4. **Task 14-15（验收基建）**→ 之后每次改动：Agent 先跑 L0+L1（`pytest && uat.py replay`），你开播前跑 `uat.py preflight`；真场 L3 用 `uat.py live-watch`
5. Task 11（推流码）只在下次真实开播时顺手做
6. Task 13 收尾；每做完一个 Phase 就开播用一场，别攒

## Self-Review 记录

- Spec 覆盖：§5.3 表格 6 行 → Task 8/9（TTS）、6/7（overlay）、2/3/5（观众档案）、0/10/11（浏览器+一键开播）、12（报告）、TikTok 行明确排除；AC1-AC9 全部映射到任务与验证层 ✅
- 类型一致性：`add()` 返回 `{"text","count"}` 与 Task 5/7 消费一致；`note_viewer_presence` 返回字段与 Task 5 模板字符串一致；`OverlayServer(config.get('overlay',{}), get_state)` 与 `create_app` 测试一致；`TTSService` dry_run 与 uat.py 断言的 `logs/uat_tts.log` 一致；ReplayDriver 接口与 CommentListener 消费点（set_callback/setup_bridge/inject_script/is_active）一致 ✅
- 已知风险：① overlay/TTS 的真实体验（朗读频率、OBS 音频路由）需要一场真实直播校准，阈值已做成可调；② replay 模式下 sender 无真实页面，回复发送会静默失败（MessageSender 内部已捕获），L1 只断言入库/TTS/overlay/报告，不断言发送；③ 选择器存活检查依赖真实登录态，属于 L2，首次需人工登录一次触发 AC1

## Revision v2（2026-09-04 subagent 三方评审修订）

评审方：researcher（技术依赖 10 项核实：8 证实 / 1 部分 / 1 证伪）、reviewer#arch（SOLID/TikTok 扩展性）、reviewer#plan（可执行性）。全部 blocker/major 已修入本版：

- **Blocker×6**：Task14 replay 首次 inject 触发点缺失（monitor 不再被调度）；Task15 overlay 查询晚于 app 退出（改轮询）；Task12 报告文案与断言不一致；Task8 注入 player 从未生效（iscoroutine 分支）；Task6 TestClient 需 async with；Task10 测试缺 import
- **Major×7**：main.py 路径纠正（根目录非 src/）；config.yaml 被 gitignore，改提交 example；Task3 插入锚点后移到 is_host 行；AC4 落地为 --no-tts/--no-overlay 验收；AC5 落地为 --seed-returning；Task11 replay 守卫；Windows SoundPlayer 不支持 MP3（统一 ffplay）
- **架构（SOLID/TikTok 前置）**：Store 主键加 platform 维度（B1，免将来建表迁移）；CommentDriver Protocol（M1，消灭鸭子类型）；selectors 平台化路由（M2，Task 13）；播报模板/persona 外置配置（M3）；normalize_fn 可注入（m4，为英文聚类留口）
- **依赖核实结论**：attach 模式/Chrome 136 独立 profile 强制/CDP close 仅断开/SQLite UPSERT/`open --args` 传参全部证实可用；edge-tts 活跃维护但锁 `>=7.2`；`get_event_loop` → `asyncio.to_thread`

## 明确推迟清单（TikTok 接入时再做，现在勿做）

1. PlatformAdapter 平台抽象类层级（Protocol + selectors 路由 + 文案外置已是全部便宜前置项）
2. `MessageSender.send_mode: auto|suggest`（TikTok 合规保险丝；现在做会伤害小红书核心价值）
3. 语言检测、电商 prompt 模板、商品事实表注入（persona/模板外置后均为纯配置改动）
4. TikTokLive websocket 驱动（CommentDriver 第三实现，落地即可，main 零改动）
5. 跨平台 viewer 身份归一（platform 复合主键已防数据混淆）
6. Store/Aggregator/TTS/Overlay/Report 的平台子类（这些组件本就平台无关；平台差异只在 driver、selectors 文件、文案配置三处）
7. ConfigLoader 依赖注入框架（个人工具，直接依赖具体类足够）
