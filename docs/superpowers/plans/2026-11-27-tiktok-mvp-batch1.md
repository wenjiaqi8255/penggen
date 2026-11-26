# TikTok MVP（第一批）Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 捧哏在 TikTok 普通直播间以建议模式运行——读公屏（data-e2e 注入脚本）→ AI 生成（语言跟随）→ 填入 contenteditable 输入框即停，人工发送。

**Architecture:** 方案 A（spec §3）：config 驱动平台分支 + CommentDriver 接口。`platform: tiktok` 选择器/脚本/prompt/降级全走配置与平台分支；xiaohongshu 路径逐字节不动。监听侧 TikTok 注入脚本按 social_stream 八条坑清单实现（§6），健康诊断经 `CommentListener.health()` 汇报给 `_monitor_and_reinject`（§7）。发送侧建议模式（spec §8）：contenteditable 填入即停。

**Tech Stack:** Python 3.11 + uv；Playwright（已装）；pytest + pytest-asyncio（已装）；无新依赖。

**Spec:** `docs/superpowers/specs/2026-11-26-tiktok-mvp-design.md`（§4-§9 为实现依据，§11 实测 checklist 在本计划交付后由操作者执行）

## Global Constraints

- `platform: xiaohongshu` 路径零行为变化（spec §3：现有注入脚本、现有 prompt 文案、现有 auto 发送逐字节不动）
- 无新依赖（playwright/aiohttp/pytest/pytest-asyncio/pyyaml 均已在 pyproject）
- 所有 DOM 选择器放 config（`config/selectors/tiktok.yaml` + example），代码零硬编码选择器
- 提交信息 conventional commits；每任务结束 `uv run pytest -q` 全绿 + `uv run python -c "import main; import uat"` 干净
- 发送侧只有 suggest 模式（spec §2 Out：auto 不实现；tiktok 平台默认 suggest）
- xiaohongshu 的降级回复、persona 模板现值原样保留（M3 机制，`ai.persona_template`/`ai.max_reply_chars`）
- config/config.yaml 是 gitignored 本地文件——只改 `config/config.yaml.example` 并提交 example

---

## File Structure

```
src/
  config_loader.py      # 修改：加 platform property（Task 1）
  comment_listener.py   # 修改：注入脚本平台分支 + health()（Task 4/6）
  reply_generator.py    # 修改：tiktok prompt 分支 + fallbacks（Task 3）
  message_sender.py     # 修改：suggest 模式 + contenteditable 填字（Task 5）
  main.py               # 修改：leave_check_keyword + store platform + health 分支（Task 2/6）
config/
  selectors/tiktok.yaml # 新建：TikTok 选择器集（Task 1）
  config.yaml.example   # 修改：tiktok 示例段（Task 1）
tests/
  fixtures/mock_tiktok_console.html  # 新建：假控制台页（Task 4）
  test_tiktok_config.py              # 新建（Task 1）
  test_reply_generator_tiktok.py     # 新建（Task 3）
  test_tiktok_listener.py            # 新建：Playwright 集成测试（Task 4）
  test_message_sender_suggest.py     # 新建（Task 5）
uat.py                 # 修改：calibrate 命令（Task 7）
```

---

### Task 1: TikTok 平台配置基座

**Files:**
- Create: `config/selectors/tiktok.yaml`
- Modify: `config/config.yaml.example`
- Modify: `src/config_loader.py`
- Test: `tests/test_tiktok_config.py`

**Interfaces:**
- Produces: `ConfigLoader.platform -> str`（默认 `'xiaohongshu'`）；selectors 路由已支持平台文件（Task 13 机制），本任务补 platform property 与 tiktok 文件

- [ ] **Step 1: 写失败测试**

`tests/test_tiktok_config.py`：

```python
import os
from src.config_loader import ConfigLoader


def _make(tmp_path, platform):
    os.chdir(tmp_path)
    os.makedirs("config", exist_ok=True)
    with open("config/config.yaml", "w", encoding="utf-8") as f:
        f.write(f"platform: {platform}\n")
    with open(f"config/selectors/{platform}.yaml", "w", encoding="utf-8") as f:
        f.write("comment_item: '[data-e2e=\"chat-message\"]'\n")


def test_platform_defaults_to_xiaohongshu(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    os.makedirs("config", exist_ok=True)
    with open("config/config.yaml", "w", encoding="utf-8") as f:
        f.write("live:\n  url: 'x'\n")
    assert ConfigLoader("config/config.yaml").platform == "xiaohongshu"


def test_platform_property_and_selector_routing(tmp_path):
    _make(tmp_path, "tiktok")
    loader = ConfigLoader("config/config.yaml")
    assert loader.platform == "tiktok"
    assert loader.selectors["comment_item"] == '[data-e2e="chat-message"]'
```

- [ ] **Step 2: 跑测试确认失败**

Run: `uv run pytest tests/test_tiktok_config.py -v`
Expected: FAIL with `AttributeError: 'ConfigLoader' object has no attribute 'platform'`

- [ ] **Step 3: 实现 config_loader.platform**

`src/config_loader.py` 的 `live_url` property 之前加：

```python
    @property
    def platform(self) -> str:
        return self.get('platform', 'xiaohongshu')
```

同时把 `live_url` 与 `selectors` 里的 `self.get('platform', 'xiaohongshu')` 改为 `self.platform`（消除重复）。

- [ ] **Step 4: 新建 config/selectors/tiktok.yaml**

```yaml
# TikTok 直播间选择器（来源：social_stream sources/tiktok.js 2026-11 活代码；
# data-e2e 主锚点 + live-shared-ui 类名回退；calibrate 开播校准后修订）
comments_container: '[data-e2e="live-chat-container"]'
comments_container_fallbacks:
  - '[data-e2e="chat-room"]'
  - '[class*="DivChatRoomContent"]'
  - '.live-shared-ui-chat-list-scrolling-list'
comment_item: '[data-e2e="chat-message"]'
user_span: '[data-e2e="message-owner-name"]'
content_span: '[class*="-DivComment"]'
composer: 'div[contenteditable="plaintext-only"][placeholder]'
composer_fallbacks:
  - 'div[contenteditable="plaintext-only"][maxlength]'
  - '[data-e2e*="chat"] div[contenteditable]'
  - '[contenteditable][placeholder]'
composer_disabled: 'div[contenteditable="plaintext-only"][disabled][placeholder]'
gift_row: "[class*='DivTopGiverContainer']"
captcha_markers: "[id*='captcha'], iframe[src*='captcha'], iframe[src*='verify'], [data-e2e*='captcha']"
```

- [ ] **Step 5: config.yaml.example 加 tiktok 示例段**

`config/config.yaml.example` 顶部（`# 直播间配置` 段之后）加：

```yaml
# ---- TikTok 平台示例（platform: tiktok 时启用）----
# platform: tiktok
# live:
#   url: "https://www.tiktok.com/@你的handle/live"   # 或 Seller Center 中控台 URL
#   leave_check_keyword: "/live"                     # 离开直播间判定关键词（替代 xhs 的 room_id=）
# reply:
#   fallbacks:
#     tiktok:
#       - "Thanks for hanging out! The host will reply shortly."
#       - "Thanks for watching!"
#     xiaohongshu:
#       - "主播正在专心学习，稍后回复你哦～"
#       - "感谢关注！"
# behavior:
#   send_mode: suggest   # tiktok 批次只实现 suggest（AI 填入、人工发送）
# 注意：公屏热指令 [status]/[prompt]/[reset] 在 TikTok 上内容对观众可见——
# 文档与 README 需标注；本地化控制留后续批次
```

同时在现有 `browser:` 段的 `login_check_selector` 注释后追加一行注释：
`# tiktok 平台无此需求（不依赖登录检测选择器）`——不改动键本身。

- [ ] **Step 6: 跑测试 + 回归**

Run: `uv run pytest tests/test_tiktok_config.py -v && uv run pytest -q`
Expected: 新测试 PASS；全量 23 passed 不变（xiaohongshu 路径未动）
Run: `uv run python -c "import main; import uat"`
Expected: 干净

- [ ] **Step 7: Commit**

```bash
git add src/config_loader.py config/selectors/tiktok.yaml config/config.yaml.example tests/test_tiktok_config.py
git commit -m "feat: tiktok platform config base (selectors, platform property, example block)"
```

---

### Task 2: main.py 平台解耦（leave_check_keyword + store platform）

**Files:**
- Modify: `main.py`
- Test: 既有 replay 回归（无新单测——接线任务，验证方式为回归断言）

**Interfaces:**
- Consumes: `ConfigLoader.platform`（Task 1）、`live.leave_check_keyword`（Task 1 example）
- Produces: `AssistantApp.platform: str`；store 调用带 platform 参数；离开直播间判定配置驱动

- [ ] **Step 1: __init__ 加 platform 字段**

`self.overlay = None` 之后加：

```python
        self.platform = self.config.get('platform', 'xiaohongshu')
```

- [ ] **Step 2: store 三处调用传 platform**

`_handle_new_comment` 里：

```python
        self.store.record_comment(self.session_id, user, content, is_host, time.time())
```
改为：
```python
        self.store.record_comment(self.session_id, user, content, is_host,
                                  time.time(), platform=self.platform)
```

```python
        presence = self.store.note_viewer_presence(user, self.session_id, time.time())
```
改为：
```python
        presence = self.store.note_viewer_presence(user, self.session_id,
                                                   time.time(), platform=self.platform)
```

`run()` 里：
```python
            self.session_id = self.store.start_session()
```
改为：
```python
            self.session_id = self.store.start_session(platform=self.platform)
```

- [ ] **Step 3: 离开直播间判定配置化**

`_monitor_and_reinject` 里：
```python
                if "room_id=" in target_url and "room_id=" not in current_url:
```
改为：
```python
                keyword = self.config.get('live.leave_check_keyword', 'room_id=')
                if keyword in target_url and keyword not in current_url:
```

- [ ] **Step 4: 回归验证**

Run: `uv run pytest -q`
Expected: 23+ passed
Run: `uv run python uat.py replay`（确认 xiaohongshu 回放路径 + store platform 默认值无回归）
Expected: EXIT=0，且 `data/uat_replay.db` 里 comments.platform == 'xiaohongshu'：
```bash
sqlite3 data/uat_replay.db "SELECT DISTINCT platform FROM comments;"
```
Expected: `xiaohongshu`

- [ ] **Step 5: Commit**

```bash
git add main.py
git commit -m "feat: platform-aware store calls and configurable leave-check keyword"
```

---

### Task 3: reply_generator 平台化（tiktok prompt + fallbacks）

**Files:**
- Modify: `src/reply_generator.py`
- Test: `tests/test_reply_generator_tiktok.py`

**Interfaces:**
- Consumes: `ConfigLoader.platform`（Task 1）；M3 机制 `ai.persona_template` / `ai.max_reply_chars`（已有）
- Produces: 平台分支 prompt（tiktok：语言跟随/禁语/只依据 host.status）；`reply.fallbacks.{platform}` 降级选择；tiktok 时 `max_tokens` 默认 150、`max_reply_chars` 默认 200

- [ ] **Step 1: 写失败测试**

`tests/test_reply_generator_tiktok.py`：

```python
from src.config_loader import ConfigLoader
from src.reply_generator import ReplyGenerator


def _gen(monkeypatch, platform):
    monkeypatch.setenv("AI_API_KEY", "test-key")
    cfg = ConfigLoader.__new__(ConfigLoader)
    cfg.config = {"platform": platform}
    cfg._initial_config = {}
    return ReplyGenerator(cfg)


def test_tiktok_prompt_contains_language_follow(monkeypatch):
    gen = _gen(monkeypatch, "tiktok")
    prompt = gen._build_prompt({"user": "alice", "content": "how much?"},
                               context_str="", host_name="Host", host_status="live")
    assert "same language" in prompt
    assert "how much?" in prompt
    assert "200" in prompt


def test_xiaohongshu_prompt_unchanged(monkeypatch):
    gen = _gen(monkeypatch, "xiaohongshu")
    prompt = gen._build_prompt({"user": "小明", "content": "多少钱"},
                               context_str="", host_name="主播", host_status="正在直播")
    assert "保持直播间活跃氛围" in prompt
    assert "30" in prompt
    assert "same language" not in prompt


def test_fallback_by_platform(monkeypatch):
    gen = _gen(monkeypatch, "tiktok")
    assert gen._fallback("timeout") == gen.FALLBACKS["tiktok"][0]
    assert gen._fallback("error") == gen.FALLBACKS["tiktok"][1]
    gen2 = _gen(monkeypatch, "xiaohongshu")
    assert gen2._fallback("timeout") == "主播正在专心学习，稍后回复你哦～"
    assert gen2._fallback("error") == "感谢关注！"


def test_max_tokens_platform_default(monkeypatch):
    assert _gen(monkeypatch, "tiktok").max_tokens == 150
    assert _gen(monkeypatch, "xiaohongshu").max_tokens == 100
```

- [ ] **Step 2: 跑测试确认失败**

Run: `uv run pytest tests/test_reply_generator_tiktok.py -v`
Expected: FAIL（`_build_prompt`/`_fallback`/`FALLBACKS` 不存在）

- [ ] **Step 3: 实现**

`src/reply_generator.py` 改造——类顶部加：

```python
    FALLBACKS = {
        "xiaohongshu": ["主播正在专心学习，稍后回复你哦～", "感谢关注！"],
        "tiktok": ["Thanks for hanging out! The host will reply shortly.",
                   "Thanks for watching!"],
    }

    TIKTOK_INSTRUCTIONS = """Reply to the viewer's comment in the SAME language it uses.
Keep it under {max_chars} characters, friendly, conversational.
Rules:
- Only state facts the host provided (host status). Never invent prices, stock, or shipping promises.
- No medical/superlative claims, no guarantees.
- If the question is outside what you know, invite the viewer to DM or ask the host.
- Light emoji use is fine."""
```

`__init__` 里 `self.max_tokens = ai_cfg.get('max_tokens', 100)` 改为：

```python
        self.platform = config.get('platform', 'xiaohongshu')
        self.max_tokens = ai_cfg.get(
            'max_tokens', 150 if self.platform == 'tiktok' else 100)
```

`generate_reply` 拆出 `_build_prompt`（现有 xiaohongshu 文案逐字节移入，tiktok 走新模板）：

```python
    def _fallback(self, kind: str) -> str:
        fb = self.config.get(f'reply.fallbacks.{self.platform}')
        pool = fb if fb else self.FALLBACKS.get(self.platform,
                                                self.FALLBACKS["xiaohongshu"])
        return pool[0] if kind == "timeout" else pool[-1]

    def _build_prompt(self, comment: dict, context_str: str,
                      host_name: str, host_status: str) -> str:
        extra_instr = ""
        if self.runtime_instruction:
            extra_instr = f"\n额外指令 / Extra instructions:\n{self.runtime_instruction}\n"
        recent = self._format_recent_comments(context_str)
        if self.platform == "tiktok":
            max_chars = int(self.config.get('ai.max_reply_chars', 200))
            instructions = self.TIKTOK_INSTRUCTIONS.format(max_chars=max_chars)
            return f"""You are the AI co-host assistant for a TikTok LIVE hosted by "{host_name}", who is {host_status}.
{extra_instr}
Recent chat:
{recent}

Viewer {comment['user']} says: {comment['content']}

{instructions}"""
        platform_label = self.config.get('host.platform_label', '小红书')
        persona = self.config.get(
            'ai.persona_template',
            '你是{platform}直播间的 AI 数字人助手，主播"{host_name}"正在{host_status}。'
        ).format(platform=platform_label, host_name=host_name, host_status=host_status)
        max_chars = int(self.config.get('ai.max_reply_chars', 30))
        return f"""{persona}
{extra_instr}
最近评论：
{recent}

当前观众 {comment['user']} 说：{comment['content']}

请生成一个友好、简短的回复（不超过{max_chars}字），保持直播间活跃氛围。

要求：
- 语气轻松、友好
- 不要说"主播很忙"或类似的话
- 可以适当使用emoji
- 如果是提问，尽量回答
- 如果是打招呼，友好回应
"""
```

`generate_reply` 主体改为调用 `_build_prompt`；两个 except 分支的硬编码中文改为 `self._fallback("timeout")` / `self._fallback("error")`。

注意：xiaohongshu 分支的 persona 用 `host.platform_label`（默认 '小红书'）而非 platform 原值——避免 prompt 出现"你是xiaohongshu直播间的"（终审 minor 已指出该可读性问题）。

- [ ] **Step 4: 跑测试 + 回归**

Run: `uv run pytest tests/test_reply_generator_tiktok.py -v && uv run pytest -q`
Expected: 新测试 PASS；全量 23+ passed
Run: `uv run python uat.py replay`
Expected: EXIT=0（xiaohongshu 回放走 AI mock 路径不变）

- [ ] **Step 5: Commit**

```bash
git add src/reply_generator.py tests/test_reply_generator_tiktok.py
git commit -m "feat: platform-branched reply prompts with tiktok language-follow template"
```

---

### Task 4: TikTok 注入脚本 + mock 控制台集成测试

**Files:**
- Modify: `src/comment_listener.py`
- Create: `tests/fixtures/mock_tiktok_console.html`
- Test: `tests/test_tiktok_listener.py`

**Interfaces:**
- Consumes: `config/selectors/tiktok.yaml`（Task 1）；CommentDriver 协议（五方法签名不变）
- Produces: `CommentListener` 按 platform 分支注入脚本；TikTok JS 维护 `window.__AI_LISTENER_HEALTH__ = {active: bool, diag: str|null}`（diag ∈ captcha / login-wall / composer-disabled / silent-5min / null）；回调 payload `{user, content, is_host, msg_id}`；xiaohongshu 注入脚本逐字节不变

**§6 八条坑清单 → JS 实现对照（实现时逐条自检）：**
1. 观察目标 6 层回退链（chat-room+subtree → 首消息父节点上溯≤8 → live-chat-container → data-index 槽父节点 subtree=off → 精确 class 链 → `[data-index].w-full` 末槽父节点）
2. 单批 addedNodes > 295 整批丢弃
3. 挂载时历史处理：初次进入全跳过（`data-tt-initial` 标记 + 登记去重器）；列表重建放行新消息
4. 消息 ID：React fiber `__reactFiber*` 向上 ≤8 层找 `memoizedProps.message.msgId`；失败回退 `user:content` 拼接键；禁止用 data-* 判断新旧（DOM 复用）；data-index 是回收槽位号
5. subtree 模式监听 characterData（消息先占位后填文本）
6. 礼物榜行排除（`gift_row` 选择器）
7. 用户名三级回退：textContent → title 属性 → innerText
8. observer 回调异常 → disconnect + 置空（交由 health/pass 循环重建）
另有健康诊断：captcha 可见 / 登录墙（登录提示+无聊天行>12s）/ composer 被禁 / 5 分钟无消息 → 写 `__AI_LISTENER_HEALTH__.diag`

- [ ] **Step 1: 写 mock 控制台页**

`tests/fixtures/mock_tiktok_console.html`：

```html
<!doctype html>
<html><head><meta charset="utf-8"><style>
.live-shared-ui-chat-list-scrolling-list { display: block; }
</style></head>
<body>
<div data-e2e="live-chat-container">
  <div class="live-shared-ui-chat-list-scrolling-list" id="chat-list">
    <div data-e2e="chat-message" id="hist-1">
      <span data-e2e="message-owner-name">history_user</span>
      <div class="tiktok-7e3c74-DivComment">历史消息一条</div>
    </div>
  </div>
</div>
<div data-e2e="live-chat-input-container">
  <div contenteditable="plaintext-only" placeholder="Say something..." id="composer"></div>
</div>
</body></html>
```

- [ ] **Step 2: 写失败测试**

`tests/test_tiktok_listener.py`——用 Playwright 无头浏览器加载 mock 页，实例化 CommentListener（platform=tiktok），断言 §6 行为：

```python
import asyncio, os, pytest
from playwright.async_api import async_playwright
from src.config_loader import ConfigLoader
from src.comment_listener import CommentListener

FIXTURE = os.path.join("tests", "fixtures", "mock_tiktok_console.html")

@pytest.fixture
def tiktok_listener():
    cfg = ConfigLoader.__new__(ConfigLoader)
    cfg.config = {"platform": "tiktok"}
    cfg._initial_config = {}
    # selectors 从 tiktok.yaml 读——chdir 到仓库根时 os.path.exists 命中
    processor = type("P", (), {})()  # listener 不用 processor，占位即可
    return CommentListener(None, cfg, processor)

def _push_message(page, idx, user, text, with_fiber_id=None):
    return page.evaluate(
        """([idx, user, text, fid]) => {
            const list = document.getElementById('chat-list');
            const row = document.createElement('div');
            row.dataset.e2e = 'chat-message';
            const name = document.createElement('span');
            name.dataset.e2e = 'message-owner-name';
            name.textContent = user;
            const body = document.createElement('div');
            body.className = 'tiktok-7e3c74-DivComment';
            body.textContent = text;
            row.append(name, body);
            if (fid) row['__reactFiber$test'] = {
                memoizedProps: {message: {msgId: fid}}, return: null};
            list.appendChild(row);
            return row.dataset.e2e;
        }""", [idx, user, text, with_fiber_id])

@pytest.mark.asyncio
async def test_injection_and_callback(tmp_path, monkeypatch, tiktok_listener):
    seen = []
    async def cb(c): seen.append(c)
    tiktok_listener.set_callback(cb)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto("file://" + os.path.abspath(FIXTURE))
        tiktok_listener.page = page
        assert await tiktok_listener.setup_bridge() is True
        assert await tiktok_listener.inject_script() is True
        await asyncio.sleep(0.5)
        # 历史消息（挂载时已存在）不得触发回调
        assert seen == []
        await _push_message(page, 1, "alice", "how much is it?", with_fiber_id="m1")
        await asyncio.sleep(0.5)
        assert len(seen) == 1
        assert seen[0]["user"] == "alice"
        assert seen[0]["content"] == "how much is it?"
        assert seen[0]["msg_id"] == "m1"
        # 同 msg_id 重复投递（DOM 复用场景）→ 去重
        await page.evaluate(
            """() => { const list = document.getElementById('chat-list');
               const row = list.lastElementChild; list.appendChild(row); }""")
        await asyncio.sleep(0.5)
        assert len(seen) == 1
        await browser.close()
```

（实现时按同款结构补齐：characterData 更新触发、>295 批量丢弃、礼物行排除、health diag 三态——每个断言一个独立 test 函数，mock 页用 evaluate 增删对应元素。）

- [ ] **Step 3: 跑测试确认失败**

Run: `uv run pytest tests/test_tiktok_listener.py -v`
Expected: FAIL（回调 payload 无 msg_id / 平台分支不存在走 xhs 脚本无回调）

- [ ] **Step 4: 实现 comment_listener 平台分支**

`src/comment_listener.py`：
- `inject_script()` 开头分支：`if self.config.platform == "tiktok": js_code = self._tiktok_js()` else 现有 xhs 脚本（逐字节不动）
- `_tiktok_js()` 返回实现 §6 八条 + 健康诊断的 JS 字符串（选择器从 `self.config.selectors` 注入，嵌套回退数组一并传入）
- 新增 `async def health(self) -> dict`：tiktok 读 `page.evaluate("window.__AI_LISTENER_HEALTH__ || {active:false, diag:'not-injected'}")`；xiaohongshu 返回 `{"active": await self.is_active(), "diag": None}`（Task 6 消费）
- `is_active()` tiktok 分支读 `__AI_LISTENER_HEALTH__.active`

JS 主体骨架（完整实现时按 §6 对照表逐条落地，总长约 180 行）：

```javascript
() => {
  if (window.__AI_ASSISTANT_ACTIVE__) return;
  const SEL = /* 注入的 tiktok 选择器对象 */;
  const seen = new Map();            // key -> ts，容量 5000 LRU 逐出
  let firstPass = true, lastMsg = Date.now(), observer = null, target = null;

  function msgId(el) { /* React fiber 上溯 8 层 memoizedProps.message.msgId */ }
  function isDup(key) { /* seen 命中即 true，未命中登记并逐出超容量 */ }
  function findTarget() { /* 6 层回退链，返回 {target, subtree} */ }
  function processRow(row) { /* 礼物行排除 → 用户名三级回退 → 正文 → msgId → isDup → onNewComment({user, content, is_host, msg_id}) */ }
  function healthPass() { /* captcha / 登录墙 / composer 被禁 / silent-5min → 写 __AI_LISTENER_HEALTH__ */ }

  function attach() {
    const t = findTarget();
    if (!t) return;
    target = t.target;
    observer = new MutationObserver((muts) => {
      try {
        let added = 0;
        muts.forEach(m => added += m.addedNodes.length);
        if (added > 295) return;                       // 坑2：历史批量灌入
        muts.forEach(m => {
          if (m.type === 'characterData' && t.subtree) { /* 坑5 */ }
          m.addedNodes.forEach(node => { /* 坑4：msgId 优先，data-index 槽位整行处理 */ });
        });
      } catch (e) { observer.disconnect(); observer = null; }  // 坑8
    });
    // 坑3：挂载时现存消息——初次进入全跳过并登记；列表重建放行
    observer.observe(t.target, {childList: true, subtree: t.subtree, characterData: t.subtree});
    window.__AI_ASSISTANT_ACTIVE__ = true;
  }
  setInterval(() => {           // 坑7 健康循环（1s）
    healthPass();
    if (!observer || !target || !target.isConnected) attach();  // 坑6 目标漂移
    else if (Date.now() - lastMsg > 300000 && seen.size) attach(); // 静默 5min 重启
  }, 1000);
  attach();
}
```

- [ ] **Step 5: 跑测试 + 回归**

Run: `uv run pytest tests/test_tiktok_listener.py -v && uv run pytest -q`
Expected: 全部 PASS；全量 23+新增 passed
Run: `uv run python uat.py replay`
Expected: EXIT=0（xhs 路径逐字节未动）

- [ ] **Step 6: Commit**

```bash
git add src/comment_listener.py tests/fixtures/mock_tiktok_console.html tests/test_tiktok_listener.py
git commit -m "feat: tiktok chat injection script with health diagnostics and mock console tests"
```

---

### Task 5: 建议模式发送（contenteditable 填入即停）

**Files:**
- Modify: `src/message_sender.py`
- Test: `tests/test_message_sender_suggest.py`

**Interfaces:**
- Consumes: `config/selectors/tiktok.yaml` 的 `composer` / `composer_fallbacks`；`behavior.send_mode`（tiktok config 设 `suggest`）
- Produces: `MessageSender.send(text) -> bool`——suggest 模式下「填入成功」即 True；xhs auto 路径行为不变

- [ ] **Step 1: 写失败测试**

`tests/test_message_sender_suggest.py`——fake page 对象（记录调用序列）：

```python
import asyncio
from src.config_loader import ConfigLoader
from src.message_sender import MessageSender


class FakeLocator:
    def __init__(self, page, sel): self.page, self.sel = page, sel
    async def count(self): return 1 if "contenteditable" in self.sel else 0


class FakePage:
    def __init__(self):
        self.calls = []
        self._text = ""
    def locator(self, sel): return FakeLocator(self, sel)
    async def fill(self, sel, text):
        self.calls.append(("fill", sel, text)); self._text = text
    async def click(self, sel): self.calls.append(("click", sel))
    async def evaluate(self, js, arg=None):
        self.calls.append(("evaluate", js[:30]))
        return self._text


def _sender(monkeypatch, mode):
    cfg = ConfigLoader.__new__(ConfigLoader)
    cfg.config = {"platform": "tiktok",
                  "behavior": {"send_mode": mode, "max_replies_per_minute": 5},
                  "selectors": {
                      "composer": 'div[contenteditable="plaintext-only"][placeholder]',
                      "composer_fallbacks": ['[contenteditable][placeholder]']}}
    cfg._initial_config = {}
    return MessageSender(FakePage(), cfg)


def test_suggest_fills_without_send(monkeypatch):
    sender = _sender(monkeypatch, "suggest")
    ok = asyncio.run(sender.send("Thanks for asking!"))
    assert ok is True
    page = sender.page
    assert any(c[0] == "fill" for c in page.calls)
    assert not any(c[0] == "click" for c in page.calls)      # 不点发送


def test_suggest_falls_back_to_typing(monkeypatch):
    sender = _sender(monkeypatch, "suggest")
    async def fail_fill(sel, text): raise Exception("fill rejected")
    sender.page.fill = fail_fill
    async def fake_click(sel): sender.page.calls.append(("click-focus", sel))
    async def fake_type(text): sender.page.calls.append(("type", text))
    sender.page.click = fake_click
    sender.page.keyboard = type("K", (), {"insert_text": staticmethod(fake_type)})
    ok = asyncio.run(sender.send("hello"))
    assert ok is True
    assert any(c[0] == "type" for c in sender.page.calls)


def test_auto_mode_unchanged(monkeypatch):
    """xhs auto 路径：仍走 fill + click send（现状行为）。"""
    sender = _sender(monkeypatch, "auto")
    sender.page.selectors_xhs = True
    # auto 模式在 tiktok 平台文件下无 textarea 选择器 → 诚实失败而非误发
    ok = asyncio.run(sender.send("x"))
    assert ok is False
```

- [ ] **Step 2: 跑测试确认失败**

Run: `uv run pytest tests/test_message_sender_suggest.py -v`
Expected: FAIL（send_mode 未实现，tiktok 路径走 textarea 流程）

- [ ] **Step 3: 实现**

`src/message_sender.py`：
- `__init__` 读 `self.send_mode = config.get('behavior.send_mode', 'auto')`
- `send(text)` 分支：`if self.send_mode == "suggest": return self._send_suggest(text)`；auto 走现有流程（逐字节不动）
- `_send_suggest(text)`：按 `composer` → `composer_fallbacks` 顺序找 count>0 的 contenteditable → `page.fill(sel, text)` → `page.evaluate("el => el.textContent", ...)` 验证含 text → 失败则 `page.locator(sel).click()` 聚焦 + `page.keyboard.insert_text(text)` 重试再验证 → 限频照旧（语义=填入频率上限）→ 返回 True；全程无 click send

- [ ] **Step 4: 跑测试 + 回归**

Run: `uv run pytest tests/test_message_sender_suggest.py -v && uv run pytest -q`
Expected: 全部 PASS
Run: `uv run python uat.py replay`
Expected: EXIT=0

- [ ] **Step 5: Commit**

```bash
git add src/message_sender.py tests/test_message_sender_suggest.py
git commit -m "feat: suggest send mode with contenteditable fill for tiktok"
```

---

### Task 6: 健康检查升级（main 分支）+ 交付回归

**Files:**
- Modify: `main.py`
- Test: 全量回归 + replay + surface

**Interfaces:**
- Consumes: `CommentListener.health()`（Task 4）
- Produces: `_monitor_and_reinject` 平台分支——tiktok 读 health()，diag 命中 captcha/login-wall/composer-disabled 时 WARNING（同一 diag 只告警一次）并跳过重注入；silent-5min 或 active=False 时重注入；xiaohongshu 分支逐字节不变

- [ ] **Step 1: 实现 main 分支**

`_monitor_and_reinject` 循环体内，现有 `is_active` 块改为：

```python
                if self.platform == "tiktok":
                    health = await self.listener.health()
                    diag = health.get("diag")
                    if diag in ("captcha", "login-wall", "composer-disabled"):
                        if self._last_diag != diag:
                            self.logger.warning(f"⚠️ TikTok 监听诊断: {diag} —— 暂停重注入，请人工处理")
                            self._last_diag = diag
                    else:
                        self._last_diag = None
                        if not health.get("active"):
                            await self.listener.inject_script()
                else:
                    is_active = await self.listener.is_active()
                    if not is_active:
                        self.logger.debug("Listener not active. Attempting (re)injection...")
                        success = await self.listener.inject_script()
                        if success:
                            self.logger.info("✅ Listener (re)injected successfully.")
```

`__init__` 加 `self._last_diag = None`。xiaohongshu 路径除变量提取外逐字节不变。

- [ ] **Step 2: 交付回归（三条命令全绿）**

Run: `uv run pytest -q`
Expected: 全量（23 + Task 1/3/4/5 新增）passed
Run: `uv run python uat.py replay && uv run python uat.py surface`
Expected: 两条 EXIT=0（surface 的 AC1 依赖已登录 profile——刚验证过）
Run: `uv run python -c "import main; import uat"`
Expected: 干净

- [ ] **Step 3: Commit**

```bash
git add main.py
git commit -m "feat: tiktok listener health diagnostics in monitor loop"
```

---

### Task 7: uat.py calibrate 命令（开播校准工具）

**Files:**
- Modify: `uat.py`
- Test: pre-live 分支单测可测部分；真实验证留待开播（spec §11 第 0 项）

**Interfaces:**
- Consumes: `config/selectors/tiktok.yaml`、`ConfigLoader.live_url`（Task 13 回退机制）
- Produces: `uv run uat.py calibrate`——打开 live_url（persistent profile）→ 逐个选择器 locator 命中检查 → 每个命中项输出元素 outerHTML 前 200 字符 → 失效项汇总 → DOM 快照存 `logs/tiktok_dom_<ts>.html`（`page.content()`）→ exit code 契约同 surface

- [ ] **Step 1: 实现 cmd_calibrate**

仿照 `cmd_surface` 结构（async_playwright + persistent profile + ConfigLoader）：

```python
def cmd_calibrate(args):
    """L2 calibrate：开播状态下校准 TikTok 选择器（spec §11 第 0 项）。"""
    from playwright.async_api import async_playwright
    loader = ConfigLoader()
    platform = loader.platform
    browser_cfg = load_config().get("browser", {}) or {}
    profile = os.path.expanduser(
        browser_cfg.get("chrome_profile", "~/.penggen/chrome-profile"))
    sels = {k: v for k, v in (loader.selectors or {}).items() if v}
    if not loader.live_url or not sels:
        sys.exit("live url 或 selectors 未配置")

    async def run(pw):
        ctx = await pw.chromium.launch_persistent_context(profile, headless=False)
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        await page.goto(loader.live_url, wait_until="domcontentloaded")
        print(f"已打开 {loader.live_url}。请确认处于开播状态后在此按回车继续…")
        await asyncio.to_thread(input)
        for name, sel in sels.items():
            try:
                n = await page.locator(sel).count()
                if n:
                    html = await page.locator(sel).first.evaluate("el => el.outerHTML")
                    check(f"selector {name}", True, f"命中 {n} 处 | {html[:200]}")
                else:
                    check(f"selector {name}", False, "未命中")
            except Exception as e:
                check(f"selector {name}", False, str(e)[:120])
        os.makedirs("logs", exist_ok=True)
        snap = f"logs/{platform}_dom_{int(time.time())}.html"
        with open(snap, "w", encoding="utf-8") as f:
            f.write(await page.content())
        print(f"DOM 快照: {snap}")
        await ctx.close()

    async def run_all():
        async with async_playwright() as pw:
            await run(pw)

    asyncio.run(run_all())
```

（实现注记： pw 生命周期用 `async with async_playwright() as pw: asyncio.run(run(pw))` 的同款结构——上面末行是伪码，落地时照 cmd_surface 的 `run_all` 模式。）

结果汇总 + exit code 与 surface 相同。

- [ ] **Step 2: pre-live 验证**

Run: `uv run python -c "import uat"`
Expected: 干净
Run: `uv run uat.py calibrate`（不开播状态—— TikTok live_url 未配置时）
Expected: 诚实失败输出（"live url 未配置"），EXIT 非 0
说明：真实验证 = 开播后操作者跑一次，把输出贴回给 agent 修订 `config/selectors/tiktok.yaml`

- [ ] **Step 3: Commit**

```bash
git add uat.py
git commit -m "feat: uat calibrate command for live selector verification"
```

---

## 交付状态（本计划完成时）

- L0：全量 pytest 通过（23 + 本计划新增约 12 个）
- L1：`uat.py replay` EXIT=0（xiaohongshu 回归不破）
- L2：`uat.py surface` EXIT=0（AC1/AC6 不回归）+ `uat.py calibrate` 就绪待开播
- **待操作者**（spec §11）：TikTok 账号/网络就绪 → calibrate 校准选择器 → 修订 selectors/tiktok.yaml → 开播实测 checklist 3-7 项
- 第二批（TikTokLive websocket 双通道）不在本计划

## 明确不做（本计划）

- auto 自动发送（spec §2 Out）
- xiaohongshu 路径任何行为变化（Global Constraint 第 1 条）
- 语言检测库（prompt 指令替代）
- Seller Center / LIVE Center 页面（实测时评估）
