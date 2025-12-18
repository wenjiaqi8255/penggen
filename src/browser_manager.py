import asyncio
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from src.config_loader import ConfigLoader
from src.logger import setup_logger

class BrowserManager:
    def __init__(self, config: ConfigLoader):
        self.config = config
        self.logger = setup_logger("BrowserManager", 
                                  level=config.get('logging.level', 'INFO'),
                                  file_path=config.get('logging.file_path', 'logs/assistant.log'))
        self.playwright = None
        self.browser: Browser = None
        self.context: BrowserContext = None
        self.page: Page = None

    async def start(self):
        self.playwright = await async_playwright().start()
        # Launching with headless=False so the user can log in
        self.browser = await self.playwright.chromium.launch(headless=False)
        self.context = await self.browser.new_context()
        self.page = await self.context.new_page()
        
        url = self.config.live_url
        self.logger.info(f"Opening browser at: {url}")
        await self.page.goto(url)
        
        self.logger.info("Please log in to Xiaohongshu manually in the opened browser.")
        self.logger.info("Once logged in and the live page is ready, press Enter in this terminal to continue...")
        
        # Wait for user to press Enter in terminal
        await asyncio.get_event_loop().run_in_executor(None, input)
        self.logger.info("Login confirmed. Proceeding to initialize listeners.")

    async def stop(self):
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
        self.logger.info("Browser closed.")

    async def screenshot(self, path: str = "logs/screenshot.png"):
        if self.page:
            await self.page.screenshot(path=path)
            self.logger.info(f"Screenshot saved to {path}")

