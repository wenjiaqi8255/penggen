import os
from src.config_loader import ConfigLoader


def _make(tmp_path, monkeypatch, platform):
    monkeypatch.chdir(tmp_path)
    os.makedirs("config/selectors", exist_ok=True)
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


def test_platform_property_and_selector_routing(tmp_path, monkeypatch):
    _make(tmp_path, monkeypatch, "tiktok")
    loader = ConfigLoader("config/config.yaml")
    assert loader.platform == "tiktok"
    assert loader.selectors["comment_item"] == '[data-e2e="chat-message"]'
