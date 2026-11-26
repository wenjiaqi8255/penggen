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
    assert "same language" in prompt.lower()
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
