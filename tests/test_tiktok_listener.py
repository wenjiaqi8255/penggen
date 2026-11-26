import asyncio, os, pytest
from playwright.async_api import async_playwright
from src.config_loader import ConfigLoader
from src.comment_listener import CommentListener

FIXTURE = os.path.join("tests", "fixtures", "mock_tiktok_console.html")
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def tiktok_listener(monkeypatch):
    monkeypatch.chdir(REPO_ROOT)  # selectors 相对路径从仓库根解析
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


def _push_batch(page, count):
    """一次同步任务里追加 count 行（模拟历史灌入，坑2）。"""
    return page.evaluate(
        """(n) => {
            const list = document.getElementById('chat-list');
            for (let i = 0; i < n; i++) {
                const row = document.createElement('div');
                row.dataset.e2e = 'chat-message';
                const name = document.createElement('span');
                name.dataset.e2e = 'message-owner-name';
                name.textContent = 'batch_user_' + i;
                const body = document.createElement('div');
                body.className = 'tiktok-7e3c74-DivComment';
                body.textContent = 'batch text ' + i;
                row.append(name, body);
                list.appendChild(row);
            }
            return n;
        }""", count)


def _skip_grace(page, seconds=25):
    """跳过注入脚本的 20 秒启动宽限期（只调内部时钟，不改逻辑）。"""
    return page.evaluate(
        "(s) => { window.__AI_LISTENER_STATE__.bootTs = Date.now() - s * 1000; }", seconds)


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
        assert seen[0]["is_host"] is False
        # 同 msg_id 重复投递（DOM 复用场景）→ 去重
        await page.evaluate(
            """() => { const list = document.getElementById('chat-list');
               const row = list.lastElementChild; list.appendChild(row); }""")
        await asyncio.sleep(0.5)
        assert len(seen) == 1
        await browser.close()


@pytest.mark.asyncio
async def test_characterdata_update_triggers_callback(tmp_path, monkeypatch, tiktok_listener):
    """坑5：消息行先占位后填文本，characterData 更新必须触发回调。"""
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
        # 占位行：正文是空文本节点
        await page.evaluate(
            """() => {
                const list = document.getElementById('chat-list');
                const row = document.createElement('div');
                row.dataset.e2e = 'chat-message';
                const name = document.createElement('span');
                name.dataset.e2e = 'message-owner-name';
                name.textContent = 'carl';
                const body = document.createElement('div');
                body.className = 'tiktok-7e3c74-DivComment';
                body.appendChild(document.createTextNode(''));
                row.append(name, body);
                list.appendChild(row);
            }""")
        await asyncio.sleep(0.5)
        assert seen == []  # 占位未填不回调
        # characterData 填充文本 → 必须触发
        await page.evaluate(
            """() => {
                const row = document.getElementById('chat-list').lastElementChild;
                row.querySelector('[class*="-DivComment"]').firstChild.data = 'late filled text';
            }""")
        await asyncio.sleep(0.5)
        assert len(seen) == 1
        assert seen[0]["user"] == "carl"
        assert seen[0]["content"] == "late filled text"
        await browser.close()


@pytest.mark.asyncio
async def test_batch_over_295_dropped(tmp_path, monkeypatch, tiktok_listener):
    """坑2：单批 addedNodes > 295 整批丢弃；监听器本身必须存活。"""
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
        await _push_batch(page, 300)
        await asyncio.sleep(1.0)
        assert seen == []  # 历史灌入整批丢弃，一条不回调
        assert (await tiktok_listener.health())["active"] is True  # observer 未崩
        # 丢弃批之后正常消息照常通过
        await _push_message(page, 1, "after_batch", "still alive", with_fiber_id="m-after")
        await asyncio.sleep(0.5)
        assert len(seen) == 1
        assert seen[0]["user"] == "after_batch"
        await browser.close()


@pytest.mark.asyncio
async def test_gift_row_excluded(tmp_path, monkeypatch, tiktok_listener):
    """坑6：礼物榜行（DivTopGiverContainer）不回调；同批真实消息照常通过。"""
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
        await page.evaluate(
            """() => {
                const list = document.getElementById('chat-list');
                const wrap = document.createElement('div');
                const gift = document.createElement('div');
                gift.dataset.e2e = 'chat-message';
                gift.className = 'tiktok-x-DivTopGiverContainer';
                const gn = document.createElement('span');
                gn.dataset.e2e = 'message-owner-name';
                gn.textContent = 'gifter';
                const gb = document.createElement('div');
                gb.className = 'tiktok-7e3c74-DivComment';
                gb.textContent = 'sent a rose';
                gift.append(gn, gb);
                wrap.appendChild(gift);
                list.appendChild(wrap);
                const real = document.createElement('div');
                real.dataset.e2e = 'chat-message';
                const rn = document.createElement('span');
                rn.dataset.e2e = 'message-owner-name';
                rn.textContent = 'real_user';
                const rb = document.createElement('div');
                rb.className = 'tiktok-7e3c74-DivComment';
                rb.textContent = 'normal chat';
                real.append(rn, rb);
                list.appendChild(real);
            }""")
        await asyncio.sleep(0.5)
        assert len(seen) == 1
        assert seen[0]["user"] == "real_user"
        assert seen[0]["content"] == "normal chat"
        await browser.close()


@pytest.mark.asyncio
async def test_health_captcha(tmp_path, monkeypatch, tiktok_listener):
    """健康诊断：captcha 标记可见 → diag=captcha；20s 宽限期内不告警；排除后恢复。"""
    seen = []
    async def cb(c): seen.append(c)
    tiktok_listener.set_callback(cb)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto("file://" + os.path.abspath(FIXTURE))
        tiktok_listener.page = page
        # 未注入页面：Python 侧默认契约
        assert await tiktok_listener.health() == {"active": False, "diag": "not-injected"}
        assert await tiktok_listener.setup_bridge() is True
        assert await tiktok_listener.inject_script() is True
        await asyncio.sleep(0.5)
        assert await tiktok_listener.health() == {"active": True, "diag": None}
        assert await tiktok_listener.is_active() is True
        await page.evaluate(
            """() => {
                const el = document.createElement('div');
                el.id = 'captcha-widget';
                document.body.appendChild(el);
            }""")
        await asyncio.sleep(1.3)
        # 注入后 20s 宽限期内：captcha 可见也不告警
        assert (await tiktok_listener.health())["diag"] is None
        await _skip_grace(page)
        await asyncio.sleep(1.5)
        assert (await tiktok_listener.health())["diag"] == "captcha"
        # 排除验证码后恢复
        await page.evaluate("() => document.getElementById('captcha-widget').remove()")
        await asyncio.sleep(1.5)
        assert (await tiktok_listener.health())["diag"] is None
        await browser.close()


@pytest.mark.asyncio
async def test_health_login_wall(tmp_path, monkeypatch, tiktok_listener):
    """健康诊断：登录提示可见 + 无聊天行 >12s + composer 缺失 → diag=login-wall。"""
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
        await page.evaluate(
            """() => {
                document.getElementById('hist-1').remove();
                document.getElementById('composer').remove();
                const btn = document.createElement('button');
                btn.dataset.e2e = 'browse-login';
                btn.textContent = 'Log in to chat';
                document.body.appendChild(btn);
                const s = window.__AI_LISTENER_STATE__;
                s.bootTs = Date.now() - 25000;
                s.noRowsSince = Date.now() - 13000;
            }""")
        await asyncio.sleep(1.5)
        assert (await tiktok_listener.health())["diag"] == "login-wall"
        # 恢复聊天行后 diag 复位，监听器仍在工作
        await _push_message(page, 2, "recovered", "back online", with_fiber_id="m-recover")
        await asyncio.sleep(1.5)
        assert (await tiktok_listener.health())["diag"] is None
        assert len(seen) == 1 and seen[0]["user"] == "recovered"
        await browser.close()


@pytest.mark.asyncio
async def test_health_composer_disabled(tmp_path, monkeypatch, tiktok_listener):
    """健康诊断：composer 带 disabled 属性 → diag=composer-disabled；解除后恢复。"""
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
        await page.evaluate(
            """() => {
                document.getElementById('composer').setAttribute('disabled', '');
                const s = window.__AI_LISTENER_STATE__;
                s.bootTs = Date.now() - 25000;
            }""")
        await asyncio.sleep(1.5)
        assert (await tiktok_listener.health())["diag"] == "composer-disabled"
        await page.evaluate("() => document.getElementById('composer').removeAttribute('disabled')")
        await asyncio.sleep(1.5)
        assert (await tiktok_listener.health())["diag"] is None
        await browser.close()


@pytest.mark.asyncio
async def test_username_falls_back_to_title_attr(tmp_path, monkeypatch, tiktok_listener):
    """坑7：用户名 textContent 为空时回退 title 属性。"""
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
        await page.evaluate(
            """() => {
                const list = document.getElementById('chat-list');
                const row = document.createElement('div');
                row.dataset.e2e = 'chat-message';
                const name = document.createElement('span');
                name.dataset.e2e = 'message-owner-name';
                name.setAttribute('title', 'dana_via_title');
                const body = document.createElement('div');
                body.className = 'tiktok-7e3c74-DivComment';
                body.textContent = 'fallback check';
                row.append(name, body);
                list.appendChild(row);
            }""")
        await asyncio.sleep(0.5)
        assert len(seen) == 1
        assert seen[0]["user"] == "dana_via_title"
        await browser.close()


@pytest.mark.asyncio
async def test_health_silent_5min(tmp_path, monkeypatch, tiktok_listener):
    """健康诊断：>5 分钟无消息且 seen 非空 → diag=silent-5min；observer 重建后继续收消息。"""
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
        await _push_message(page, 1, "silent_user", "hello?", with_fiber_id="m-s1")
        await asyncio.sleep(0.5)
        assert len(seen) == 1
        await page.evaluate(
            """() => {
                const s = window.__AI_LISTENER_STATE__;
                s.bootTs = Date.now() - 25000;
                s.lastMsg = Date.now() - 301000;
            }""")
        await asyncio.sleep(1.5)
        assert (await tiktok_listener.health())["diag"] == "silent-5min"
        # 静默重启后监听仍收新消息（1.5s 保证 diag 复位断言覆盖 ≥1 次 healthPass tick）
        await _push_message(page, 2, "post_silent", "still listening", with_fiber_id="m-s2")
        await asyncio.sleep(1.5)
        assert len(seen) == 2
        assert seen[1]["user"] == "post_silent"
        assert (await tiktok_listener.health())["diag"] is None
        await browser.close()
