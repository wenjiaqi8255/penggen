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
