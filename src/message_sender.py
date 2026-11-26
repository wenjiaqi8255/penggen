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
        # tiktok 平台默认 suggest（填入即停）；显式配置 behavior.send_mode 优先
        default_send_mode = 'suggest' if config.platform == 'tiktok' else 'auto'
        self.send_mode = config.get('behavior.send_mode', default_send_mode)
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

        # suggest 模式：只填入 composer，由人工点击发送（tiktok 等 contenteditable 场景）
        if self.send_mode == "suggest":
            return await self._send_suggest(text)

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

    async def _composer_contains(self, sel: str, text: str) -> bool:
        """校验 composer 当前内容包含待填文本（textContent 验证）。"""
        try:
            content = await self.page.evaluate(
                "sel => document.querySelector(sel)?.textContent ?? ''", sel)
        except Exception as e:
            self.logger.warning(f"Composer verify failed on {sel}: {e}")
            return False
        return text in (content or "")

    async def _send_suggest(self, text: str) -> bool:
        """建议模式：填入 contenteditable composer 即停，人工发送。

        限频语义 = 填入频率上限（fill 成功计入 reply_timestamps）。
        全程无 click send 按钮。
        """
        selectors = self.config.selectors
        candidates = []
        composer = selectors.get('composer')
        if composer:
            candidates.append(composer)
        candidates.extend(selectors.get('composer_fallbacks') or [])

        if not candidates:
            self.logger.error("Suggest mode: no composer selector configured.")
            self.consecutive_failures += 1
            return False

        try:
            for sel in candidates:
                try:
                    if await self.page.locator(sel).count() <= 0:
                        continue
                except Exception as e:
                    self.logger.warning(f"Composer locate failed on {sel}: {e}")
                    continue

                # 1. Fill composer（AI 填入，不触发任何发送）
                try:
                    await self.page.fill(sel, text)
                except Exception as e:
                    self.logger.warning(f"Composer fill rejected on {sel}: {e}")

                # 2. Verify filled content
                if await self._composer_contains(sel, text):
                    self.reply_timestamps.append(time.time())
                    self.consecutive_failures = 0
                    self.logger.info(f"✅ Suggestion filled (waiting for human send): {text}")
                    return True

                # 3. Retry via keyboard: click to focus composer, then insert text
                self.logger.warning(f"Composer verify failed on {sel}; retrying via keyboard insert")
                try:
                    await self.page.click(sel)  # 仅聚焦 composer，非发送按钮
                    await self.page.keyboard.insert_text(text)
                except Exception as e:
                    self.logger.warning(f"Keyboard retry failed on {sel}: {e}")
                    continue

                if await self._composer_contains(sel, text):
                    self.reply_timestamps.append(time.time())
                    self.consecutive_failures = 0
                    self.logger.info(f"✅ Suggestion filled via keyboard (waiting for human send): {text}")
                    return True

            self.logger.error("No composer accepted the suggestion; nothing sent.")
            self.consecutive_failures += 1
            return False
        except Exception as e:
            self.logger.error(f"Error during suggest filling: {e}")
            self.consecutive_failures += 1
            return False

    def is_healthy(self) -> bool:
        return self.consecutive_failures < 3
    
    def reset_failures(self):
        self.consecutive_failures = 0

