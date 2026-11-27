import asyncio
import sys
import time
import re
from typing import Set
from src.config_loader import ConfigLoader
from src.browser_manager import BrowserManager
from src.comment_processor import CommentProcessor
from src.comment_listener import CommentListener
from src.driver import CommentDriver
from src.replay_driver import ReplayDriver
from src.reply_generator import ReplyGenerator
from src.message_sender import MessageSender
from src.store import Store
from src.aggregator import QuestionAggregator
from src.overlay_server import OverlayServer
from src.tts_service import TTSService
from src.logger import setup_logger

class AssistantApp:
    def __init__(self, config_path: str | None = None):
        self.config = ConfigLoader(config_path) if config_path else ConfigLoader()
        self.logger = setup_logger("Main", 
                                  level=self.config.get('logging.level', 'INFO'),
                                  file_path=self.config.get('logging.file_path', 'logs/assistant.log'))
        
        self.browser_manager = BrowserManager(self.config)
        self.processor = CommentProcessor(self.config)
        self.reply_gen = ReplyGenerator(self.config)
        self.sender = None
        self.listener: CommentDriver | None = None

        self.store = Store(self.config.get('storage.db_path', 'data/penggen.db'))
        self.session_id = None  # run() 时创建
        
        # Concurrency and deduplication locks
        self._processing_keys: Set[str] = set()
        self._seen_lock = asyncio.Lock()
        
        self.metrics = {
            'total_comments': 0,
            'replies_generated': 0,
            'replies_sent': 0,
            'failed_sends': 0,
            'api_errors': 0,
            'start_time': time.time()
        }

        self.aggregator = QuestionAggregator(
            window_seconds=self.config.get('overlay.window_seconds', 300),
            hot_threshold=self.config.get('tts.hot_threshold', 2),
        )
        self.tts = None  # Task 9 填充
        self.overlay = None
        self.platform = self.config.get('platform', 'xiaohongshu')
        self._last_diag = None
        self._last_inject_ok = None  # tiktok 注入结果状态：None 首次 / True 成功 / False 失败中

    async def _handle_new_comment(self, comment: dict):
        user = comment.get('user')
        content = comment.get('content', '').strip()
        is_host = comment.get('is_host', False)

        self.store.record_comment(self.session_id, user, content, is_host,
                                  time.time(), platform=self.platform)

        presence = self.store.note_viewer_presence(user, self.session_id,
                                                   time.time(), platform=self.platform)
        if presence and self.tts:
            tpl = self.config.get('tts.templates.returning',
                                  '老朋友来了，{user} 已经来过 {n} 次啦')
            self.tts.speak(tpl.format(user=user, n=presence['prior_sessions'] + 1))

        # --- Hot Command Control ---
        # Match [command] content or 【指令】内容
        command_match = re.match(r'^[\[【](.+)[\]】]\s*(.*)$', content)
        if is_host and command_match:
            cmd = command_match.group(1).lower().strip()
            args = command_match.group(2).strip()
            
            self.logger.info(f"🛠️ [Admin Command] user: {user}, cmd: {cmd}, args: {args}")
            
            if cmd in ['status', '状态']:
                if args:
                    self.config.update_config('host.status', args)
                    self.logger.info(f"✅ Host status updated to: {args}")
                return
            elif cmd in ['prompt', '提示词', '指令']:
                self.reply_gen.set_runtime_instruction(args)
                self.logger.info(f"✅ Runtime prompt instruction updated to: {args or '(Cleared)'}")
                return
            elif cmd in ['reset', '重置']:
                self.config.reset_config()
                self.reply_gen.set_runtime_instruction("")
                self.logger.info("✅ All runtime settings reset to defaults.")
                return
            # If it looks like a command but isn't recognized, we still treat it as host talk
            # unless we want to fall through. For safety, let's treat unknown [xxx] as normal.

        key = f"{user}-{content}"
        
        if key in self._processing_keys:
            return
            
        self._processing_keys.add(key)
        
        try:
            self.metrics['total_comments'] += 1
            
            async with self._seen_lock:
                processed_comment = self.processor.process_new_comment(comment)
                if not processed_comment:
                    return

            hot = self.aggregator.add(comment['user'], comment['content'])
            if hot and self.tts:
                tpl = self.config.get('tts.templates.hot',
                                      '已经有 {count} 个人在问：{text}')
                self.tts.speak(tpl.format(count=hot['count'], text=hot['text'][:20]))

            self.logger.info(f"🚀 [bold yellow]AI Request[/bold yellow] for user [blue]{comment['user']}[/blue]: \"{comment['content']}\"", extra={"markup": True})

            if self.config.get('tts.mode', 'hot') == 'all' and self.tts:
                self.tts.speak(f"{comment['user']}说：{comment['content'][:30]}")

            context = self.processor.get_recent_context()
            start_time = time.time()
            reply_text = await self.reply_gen.generate_reply(comment, context)
            duration = time.time() - start_time
            
            if reply_text:
                self.logger.info(f"✨ [bold green]AI Success[/bold green] ({duration:.2f}s): \"{reply_text}\"", extra={"markup": True})
                self.metrics['replies_generated'] += 1
                
                # 4. Record the reply in processor IMMEDIATELY to prevent self-loops
                self.processor.add_sent_reply(reply_text)
                
                success = await self.sender.send(reply_text)
                if success:
                    self.metrics['replies_sent'] += 1
                else:
                    self.metrics['failed_sends'] += 1
            else:
                self.logger.warning(f"❌ [bold red]AI Failed[/bold red] ({duration:.2f}s) - No reply generated", extra={"markup": True})
                self.metrics['api_errors'] += 1
                
        except Exception as e:
            self.logger.exception(f"Error in _handle_new_comment: {e}")
        finally:
            await asyncio.sleep(2.0)
            self._processing_keys.discard(key)

    async def _report_metrics(self):
        while True:
            await asyncio.sleep(300) # Every 5 minutes
            elapsed = (time.time() - self.metrics['start_time']) / 60
            self.logger.info(f"\n[统计] 运行时长: {elapsed:.1f} 分钟")
            self.logger.info(f"  收到评论: {self.metrics['total_comments']} 条")
            self.logger.info(f"  成功回复: {self.metrics['replies_sent']} 条")
            self.logger.info(f"  发送失败: {self.metrics['failed_sends']} 次")
            self.logger.info(f"  API 错误: {self.metrics['api_errors']} 次")

    async def _monitor_and_reinject(self):
        """
        Background task to monitor page URL and listener status.
        Ensures the script stays active even after redirects or reloads.
        """
        if self.config.get('driver', 'real') == 'replay':
            await self.listener.inject_script()  # 只触发一次播放
            return

        target_url = self.config.live_url
        last_url = ""
        while True:
            try:
                if self.browser_manager.page.is_closed():
                    break

                current_url = self.browser_manager.page.url
                
                # Check if we wandered off the target page
                keyword = self.config.get('live.leave_check_keyword', 'room_id=')
                if keyword in target_url and keyword not in current_url:
                    if current_url != last_url:
                        self.logger.warning(f"⚠️ Detected navigation away from live room! Current URL: {current_url}")
                        self.logger.warning("Please navigate back to the live control page if the assistant stops working.")
                        last_url = current_url
                
                # Check listener status
                if self.platform == "tiktok":
                    health = await self.listener.health()
                    diag = health.get("diag")
                    if diag in ("captcha", "login-wall", "composer-disabled"):
                        if self._last_diag != diag:
                            self.logger.warning(f"⚠️ TikTok 监听诊断: {diag} —— 暂停重注入，请人工处理")
                            self._last_diag = diag
                    else:
                        self._last_diag = None
                        if not health.get("active"):
                            success = await self.listener.inject_script()
                            if success:
                                if not self._last_inject_ok:
                                    self.logger.info("✅ TikTok 监听脚本注入成功。")
                                self._last_inject_ok = True
                            else:
                                self._last_inject_ok = False
                                self.logger.debug("TikTok 注入未成功（选择器未命中或页面加载中），稍后重试。")
                else:
                    is_active = await self.listener.is_active()
                    if not is_active:
                        self.logger.debug("Listener not active. Attempting (re)injection...")
                        success = await self.listener.inject_script()
                        if success:
                            self.logger.info("✅ Listener (re)injected successfully.")
                        else:
                            self.logger.debug("Injection attempt failed (page might be loading).")
                
                await asyncio.sleep(3) # Check every 3 seconds
            except Exception as e:
                # Silently handle transient Playwright errors (like during navigation)
                await asyncio.sleep(2)

    async def run(self):
        try:
            # 1. Start browser and wait for login
            if self.config.get('driver', 'real') == 'replay':
                self.logger.info("🎬 Replay 模式：跳过浏览器启动")
            else:
                await self.browser_manager.start()

            self.session_id = self.store.start_session(platform=self.platform)
            self.logger.info(f"🗂️ Session #{self.session_id} started.")
            
            # 2. Initialize components
            self.sender = MessageSender(self.browser_manager.page, self.config)
            if self.config.get('driver', 'real') == 'replay':
                self.listener = ReplayDriver(self.config)
            else:
                self.listener = CommentListener(self.browser_manager.page,
                                                self.config, self.processor)
            self.listener.set_callback(self._handle_new_comment)
            
            # Initial setup
            await self.listener.setup_bridge()
            
            if self.config.get('behavior.test_mode'):
                self.logger.warning("⚠️ TEST MODE ACTIVE: Host comments will NOT be filtered.")

            self.logger.info("Assistant is now active and watching the page.")

            if self.config.get('overlay.enabled', False):
                session_row = {"session_id": self.session_id}
                self.overlay = OverlayServer(
                    self.config.get('overlay', {}),
                    get_state=lambda: {
                        "hot": self.aggregator.snapshot(
                            int(self.config.get('overlay.max_items', 5))),
                        "session": session_row,
                        "now": time.time(),
                    },
                )
                # 直播中零操作铁律：sidecar 启动失败只降级该组件，不拖垮监听主链
                try:
                    await self.overlay.start()
                    port = self.config.get('overlay.port', 8787)
                    self.logger.info(f"🖥️ Overlay: http://127.0.0.1:{port}/overlay?max=5")
                except Exception as e:
                    self.logger.warning(f"⚠️ Overlay 启动失败，直播继续（overlay 已停用）: {e}")
                    self.overlay = None

            if self.config.get('tts.enabled', False):
                self.tts = TTSService(self.config.get('tts', {}))
                try:
                    await self.tts.start()
                    self.logger.info("🔊 TTS enabled.")
                except Exception as e:
                    self.logger.warning(f"⚠️ TTS 启动失败，直播继续（TTS 已停用）: {e}")
                    self.tts = None

            # 3. Start background tasks
            if self.config.get('driver', 'real') == 'replay':
                await self.listener.inject_script()   # 首次播放在这里触发（评审 B1：
                await self.listener.wait_finished()   #  monitor 不再被调度，必须在此显式触发）
            else:
                # monitor_and_reinject will handle the initial injection as well
                await asyncio.gather(
                    self._report_metrics(),
                    self._monitor_and_reinject()
                )
            
        except KeyboardInterrupt:
            self.logger.info("Shutting down assistant...")
        except Exception as e:
            self.logger.exception(f"Fatal error in assistant: {e}")
        finally:
            if self.listener:
                await self.listener.stop()   # 两个驱动都实现了 stop（CommentDriver Protocol）
            if self.session_id is not None:
                self.store.end_session(self.session_id)
            await self.browser_manager.stop()
            if self.overlay:
                await self.overlay.stop()
            if self.tts:
                await self.tts.stop()
            try:
                from src.report import generate_report
                path = generate_report(self.store, self.session_id,
                                       hot_questions=self.aggregator.snapshot(10),
                                       metrics=self.metrics)
                self.logger.info(f"📄 直播报告已生成: {path}")
            except Exception as e:
                self.logger.warning(f"报告生成失败: {e}")
            self.store.close()

if __name__ == "__main__":
    app = AssistantApp()
    try:
        asyncio.run(app.run())
    except KeyboardInterrupt:
        pass
