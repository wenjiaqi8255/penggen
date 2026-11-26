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
    async def fake_type(text):
        sender.page.calls.append(("type", text)); sender.page._text = text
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


def test_send_mode_default_by_platform(monkeypatch):
    """未显式配置 send_mode：tiktok 平台默认 suggest；其余默认 auto。"""
    cfg_tiktok = ConfigLoader.__new__(ConfigLoader)
    cfg_tiktok.config = {"platform": "tiktok",
                         "behavior": {"max_replies_per_minute": 5}}
    cfg_tiktok._initial_config = {}
    assert MessageSender(FakePage(), cfg_tiktok).send_mode == "suggest"

    cfg_xhs = ConfigLoader.__new__(ConfigLoader)
    cfg_xhs.config = {"behavior": {"max_replies_per_minute": 5}}
    cfg_xhs._initial_config = {}
    assert MessageSender(FakePage(), cfg_xhs).send_mode == "auto"
