import asyncio
import os

from playwright.async_api import async_playwright

from src.config_loader import ConfigLoader
from src.logger import setup_logger


class BrowserManager:
    def __init__(self, config: ConfigLoader):
        self.config = config
        self.logger = setup_logger("BrowserManager",
                                   level=config.get('logging.level', 'INFO'),
                                   file_path=config.get('logging.file_path', 'logs/assistant.log'))
        self.mode = config.get('browser.mode', 'own')
        self.cdp_port = int(config.get('browser.cdp_port', 9222))
        self.chrome_profile = os.path.expanduser(
            config.get('browser.chrome_profile', '~/.penggen/chrome-profile'))
        self.login_selector = config.get('browser.login_check_selector', '')
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None

    def cdp_endpoint(self) -> str:
        return f"http://127.0.0.1:{self.cdp_port}"

    async def start(self):
        self.playwright = await async_playwright().start()
        url = self.config.live_url

        if self.mode == 'attach':
            self.browser = await self._connect_cdp()
            self.context = (self.browser.contexts[0] if self.browser.contexts
                            else await self.browser.new_context())
            self.page = await self._find_or_open_page(url)
        elif self.mode == 'persistent':
            os.makedirs(self.chrome_profile, exist_ok=True)
            self.context = await self.playwright.chromium.launch_persistent_context(
                self.chrome_profile, headless=False)
            self.page = (self.context.pages[0] if self.context.pages
                         else await self.context.new_page())
            await self.page.goto(url)
        else:  # own：旧行为
            self.browser = await self.playwright.chromium.launch(headless=False)
            self.context = await self.browser.new_context()
            self.page = await self.context.new_page()
            await self.page.goto(url)

        await self.ensure_logged_in(url)

    async def _connect_cdp(self):
        """attach 模式：Chrome 需已带调试端口启动（launch.py 会自动拉起）。"""
        last_err = None
        for attempt in range(3):
            try:
                return await self.playwright.chromium.connect_over_cdp(self.cdp_endpoint())
            except Exception as e:
                last_err = e
                self.logger.warning(f"CDP 连接失败（{attempt + 1}/3）：{e}")
                await asyncio.sleep(2)
        raise RuntimeError(
            f"无法连接 CDP {self.cdp_endpoint()}。请先运行 `uv run launch.py`"
            f"（自动拉起调试端口的 Chrome），或把 browser.mode 改为 persistent/own。"
            f"最后错误：{last_err}")

    async def _find_or_open_page(self, url: str):
        prefix = url.split('?')[0]
        for p in self.context.pages:
            if prefix in p.url:
                await p.bring_to_front()
                return p
        page = await self.context.new_page()
        await page.goto(url)
        return page

    async def ensure_logged_in(self, url: str):
        """优先用选择器自动判断登录态；未配置选择器时退回回车确认。"""
        if self.login_selector:
            try:
                await self.page.wait_for_selector(self.login_selector, timeout=8000)
                self.logger.info("✅ 检测到已登录。")
                return
            except Exception:
                self.logger.warning("未检测到登录态，请人工登录。")
        prompt = self.config.get('browser.login_prompt',
                                 '请在打开的浏览器中登录小红书；完成后回到终端按回车继续…')
        self.logger.info(prompt)
        await asyncio.to_thread(input)  # 3.12 起 get_event_loop 已入弃用通道

    async def stop(self):
        # attach 模式下 close() 仅断开连接，不会关掉用户的 Chrome
        if self.browser:
            await self.browser.close()
        if self.mode == 'persistent' and self.context:
            await self.context.close()
        if self.playwright:
            await self.playwright.stop()
        self.logger.info("Browser closed.")

    async def screenshot(self, path: str = "logs/screenshot.png"):
        if self.page:
            await self.page.screenshot(path=path)
            self.logger.info(f"Screenshot saved to {path}")
