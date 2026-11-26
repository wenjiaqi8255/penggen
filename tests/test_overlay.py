import json
from aiohttp.test_utils import TestClient, TestServer
from src.overlay_server import OverlayServer

async def test_state_endpoint(tmp_path):
    html = tmp_path / "overlay.html"
    html.write_text("<html><body>overlay</body></html>", encoding="utf-8")
    server = OverlayServer({"port": 0, "template_path": str(html)},
                           get_state=lambda: {"hot": [{"text": "多少钱", "count": 3}]})
    # 注意：TestClient 必须用 async with 启动内嵌 server，否则请求会断言失败
    async with TestClient(TestServer(server.create_app())) as client:
        resp = await client.get("/api/state")
        data = await resp.json()
        assert data["hot"][0]["text"] == "多少钱"
        resp = await client.get("/overlay")
        assert "overlay" in await resp.text()
