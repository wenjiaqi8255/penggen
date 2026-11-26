import os
from aiohttp import web


class OverlayServer:
    def __init__(self, cfg: dict, get_state):
        self.port = int(cfg.get("port", 8787))
        self.template_path = cfg.get("template_path", "web/overlay.html")
        self.get_state = get_state
        self.runner = None

    def create_app(self) -> web.Application:
        app = web.Application()
        app.router.add_get("/api/state", self._state)
        app.router.add_get("/overlay", self._overlay)
        app.router.add_get("/", self._overlay)
        return app

    async def start(self):
        self.runner = web.AppRunner(self.create_app())
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", self.port)
        await site.start()

    async def stop(self):
        if self.runner:
            await self.runner.cleanup()
            self.runner = None

    async def _state(self, request):
        return web.json_response(self.get_state())

    async def _overlay(self, request):
        if not os.path.exists(self.template_path):
            return web.Response(text="overlay.html not found", status=404)
        with open(self.template_path, "r", encoding="utf-8") as f:
            return web.Response(text=f.read(), content_type="text/html")
