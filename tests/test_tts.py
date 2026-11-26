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

async def test_is_busy_reflects_worker_state():
    disabled = TTSService({"enabled": False})
    assert disabled.is_busy() is False

    tts = TTSService({"enabled": True, "dry_run": True, "min_interval": 0})
    assert tts.is_busy() is False
    await tts.start()
    tts.speak("忙")
    assert tts.is_busy() is True
    await tts.stop()
    assert tts.is_busy() is False
