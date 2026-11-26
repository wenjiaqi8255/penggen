import asyncio
import json
from playwright.async_api import Page
from src.config_loader import ConfigLoader
from src.logger import setup_logger
from src.comment_processor import CommentProcessor

class CommentListener:
    def __init__(self, page: Page, config: ConfigLoader, processor: CommentProcessor):
        self.page = page
        self.config = config
        self.processor = processor
        self.logger = setup_logger("CommentListener", 
                                  level=config.get('logging.level', 'INFO'),
                                  file_path=config.get('logging.file_path', 'logs/assistant.log'))
        self.callback = None
        self._bridge_setup = False  # Track if expose_function has been called

    def set_callback(self, callback):
        """
        Callback signature: async def callback(comment: dict)
        """
        self.callback = callback

    async def setup_bridge(self):
        """
        Sets up the Python-JS bridge. This should be called once per Page object.
        """
        if self._bridge_setup:
            return True
            
        try:
            await self.page.expose_function("onNewComment", self._on_js_comment)
            self._bridge_setup = True
            return True
        except Exception as e:
            if "already registered" in str(e):
                self._bridge_setup = True
                return True
            self.logger.error(f"Failed to setup bridge: {e}")
            return False

    async def inject_script(self) -> bool:
        """
        Injects or re-injects the JS MutationObserver.
        Returns True if successful.
        """
        try:
            # Ensure bridge is ready
            if not self._bridge_setup:
                await self.setup_bridge()

            selectors = self.config.selectors
            js_code = f"""
            () => {{
                // Prevent multiple observers from running simultaneously
                if (window.__AI_ASSISTANT_ACTIVE__) {{
                    console.log('♻️ AI Assistant listener already active.');
                    return;
                }}

                let retries = 0;
                const maxRetries = 15;

                const initializeObserver = (container) => {{
                    console.log('🚀 Initializing MutationObserver on:', container);
                    const observer = new MutationObserver((mutations) => {{
                        for (const mutation of mutations) {{
                            if (mutation.type === 'childList') {{
                                for (const node of mutation.addedNodes) {{
                                    if (node.nodeType === 1 && node.matches('{selectors['comment_item']}')) {{
                                        if (node.getAttribute('data-ai-processed')) continue;
                                        
                                        try {{
                                            const userEl = node.querySelector('{selectors['user_span']}');
                                            const contentEl = node.querySelector('{selectors['content_span']}');
                                            const isHost = !!node.querySelector('{selectors['host_tag']}');
                                            
                                            if (userEl && contentEl) {{
                                                node.setAttribute('data-ai-processed', 'true');
                                                const user = userEl.innerText.replace('：', '').trim();
                                                const content = contentEl.innerText.trim();
                                                
                                                window.onNewComment({{
                                                    user: user,
                                                    content: content,
                                                    is_host: isHost
                                                }});
                                            }}
                                        }} catch (e) {{
                                            console.error('Error parsing comment node:', e);
                                        }}
                                    }}
                                }}
                            }}
                        }}
                    }});
                    observer.observe(container, {{ childList: true, subtree: true }});
                    window.__AI_ASSISTANT_ACTIVE__ = true;
                }};

                const tryInitialize = () => {{
                    const container = document.querySelector('{selectors['comments_container']}');
                    if (container) {{
                        initializeObserver(container);
                    }} else if (retries < maxRetries) {{
                        retries++;
                        console.log('Waiting for comments container... retry ' + retries);
                        setTimeout(tryInitialize, 1000);
                    }} else {{
                        console.error('❌ Could not find comments container: {selectors['comments_container']}');
                        window.__AI_ASSISTANT_ACTIVE__ = false;
                    }}
                }};

                tryInitialize();
            }}
            """
            await self.page.evaluate(js_code)
            return True
        except Exception as e:
            self.logger.debug(f"Injection failed: {e}")
            return False

    async def is_active(self) -> bool:
        """Checks if the JS listener is active in the current page."""
        try:
            return await self.page.evaluate("() => window.__AI_ASSISTANT_ACTIVE__ === true")
        except:
            return False

    async def stop(self):
        """接口一致性：真实浏览器驱动无需清理动作。"""

    async def _on_js_comment(self, comment_data: dict):
        if self.callback:
            await self.callback(comment_data)
