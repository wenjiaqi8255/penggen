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
