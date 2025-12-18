import asyncio
import time
from playwright.async_api import Page
from src.config_loader import ConfigLoader
from src.logger import setup_logger

class MessageSender:
    def __init__(self, page: Page, config: ConfigLoader):
        self.page = page
        self.config = config
        self.logger = setup_logger("MessageSender", 
                                  level=config.get('logging.level', 'INFO'),
                                  file_path=config.get('logging.file_path', 'logs/assistant.log'))
        
        self.max_per_minute = config.get('behavior.max_replies_per_minute', 5)
        self.reply_delay = config.get('behavior.reply_delay', 1.5)
        self.reply_timestamps = []
        self.consecutive_failures = 0

    def _can_reply(self) -> bool:
        now = time.time()
        # Clean up timestamps older than 60 seconds
        self.reply_timestamps = [t for t in self.reply_timestamps if now - t < 60]
        
        if len(self.reply_timestamps) >= self.max_per_minute:
            self.logger.warning(f"Rate limit reached ({self.max_per_minute} replies/min). Skipping.")
            return False
        
        return True

    async def send(self, text: str) -> bool:
        if not text:
            return False

        if not self._can_reply():
            return False

        selectors = self.config.selectors
        try:
            # 1. Fill textarea
            await self.page.fill(selectors['textarea'], text)
            # 2. Trigger input event (sometimes necessary for SPA frameworks)
            await self.page.dispatch_event(selectors['textarea'], 'input')
            
            # 3. Wait for button to be enabled
            try:
                await self.page.wait_for_selector(f"{selectors['send_button']}:not([disabled])", timeout=2000)
            except Exception:
                self.logger.warning("Send button not enabled after filling text. Maybe selectors changed?")
                self.consecutive_failures += 1
                return False

            # 4. Click send
            await self.page.click(selectors['send_button'])
            self.reply_timestamps.append(time.time())
            
            # 5. Wait and verify
            await asyncio.sleep(self.reply_delay)
            
            textarea_value = await self.page.eval_on_selector(selectors['textarea'], "el => el.value")
            if textarea_value == "":
                self.logger.info(f"✅ Successfully sent: {text}")
                self.consecutive_failures = 0
                return True
            else:
                self.logger.warning(f"⚠️ Textarea not cleared after sending: {text}")
                self.consecutive_failures += 1
                return False

        except Exception as e:
            self.logger.error(f"Error during message sending: {e}")
            self.consecutive_failures += 1
            return False

    def is_healthy(self) -> bool:
        return self.consecutive_failures < 3
    
    def reset_failures(self):
        self.consecutive_failures = 0

