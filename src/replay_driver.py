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
