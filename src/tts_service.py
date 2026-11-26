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

    def is_busy(self):
        return self._task is not None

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
