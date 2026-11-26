import asyncio
from openai import AsyncOpenAI, APITimeoutError
from src.config_loader import ConfigLoader
from src.logger import setup_logger

class ReplyGenerator:
    FALLBACKS = {
        "xiaohongshu": ["主播正在专心学习，稍后回复你哦～", "感谢关注！"],
        "tiktok": ["Thanks for hanging out! The host will reply shortly.",
                   "Thanks for watching!"],
    }

    TIKTOK_INSTRUCTIONS = """Reply to the viewer's comment in the SAME language it uses.
Keep it under {max_chars} characters, friendly, conversational.
Rules:
- Only state facts the host provided (host status). Never invent prices, stock, or shipping promises.
- No medical/superlative claims, no guarantees.
- If the question is outside what you know, invite the viewer to DM or ask the host.
- Light emoji use is fine."""

    def __init__(self, config: ConfigLoader):
        self.config = config
        self.logger = setup_logger("ReplyGenerator", 
                                  level=config.get('logging.level', 'INFO'),
                                  file_path=config.get('logging.file_path', 'logs/assistant.log'))
        
        ai_cfg = config.ai_config
        base_url = ai_cfg.get('base_url', 'http://127.0.0.1:4000/v1')
        
        self.client = AsyncOpenAI(
            api_key=ai_cfg.get('api_key'),
            base_url=base_url
        )
        self.model = ai_cfg.get('model', 'chat-default')
        self.platform = config.get('platform', 'xiaohongshu')
        self.max_tokens = ai_cfg.get(
            'max_tokens', 150 if self.platform == 'tiktok' else 100)
        self.temperature = ai_cfg.get('temperature', 0.7)
        self.runtime_instruction = "" # Additional dynamic instruction

    def set_runtime_instruction(self, instruction: str):
        """Set additional runtime instruction for the AI."""
        self.runtime_instruction = instruction.strip()

    def _format_recent_comments(self, context: str) -> str:
        if not context:
            return "（无）"
        return context

    def _fallback(self, kind: str) -> str:
        fb = self.config.get(f'reply.fallbacks.{self.platform}')
        pool = fb if fb else self.FALLBACKS.get(self.platform,
                                                self.FALLBACKS["xiaohongshu"])
        return pool[0] if kind == "timeout" else pool[-1]

    def _build_prompt(self, comment: dict, context_str: str,
                      host_name: str, host_status: str) -> str:
        extra_instr = ""
        if self.runtime_instruction:
            extra_instr = f"\n额外指令：\n{self.runtime_instruction}\n"
        recent = self._format_recent_comments(context_str)
        if self.platform == "tiktok":
            max_chars = int(self.config.get('ai.max_reply_chars', 200))
            instructions = self.TIKTOK_INSTRUCTIONS.format(max_chars=max_chars)
            return f"""You are the AI co-host assistant for a TikTok LIVE hosted by "{host_name}", who is {host_status}.
{extra_instr}
Recent chat:
{recent}

Viewer {comment['user']} says: {comment['content']}

{instructions}"""
        platform_label = self.config.get('host.platform_label', '小红书')
        persona = self.config.get(
            'ai.persona_template',
            '你是{platform}直播间的 AI 数字人助手，主播"{host_name}"正在{host_status}。'
        ).format(platform=platform_label, host_name=host_name, host_status=host_status)
        max_chars = int(self.config.get('ai.max_reply_chars', 30))
        return f"""{persona}
{extra_instr}
最近评论：
{recent}

当前观众 {comment['user']} 说：{comment['content']}

请生成一个友好、简短的回复（不超过{max_chars}字），保持直播间活跃氛围。

要求：
- 语气轻松、友好
- 不要说"主播很忙"或类似的话
- 可以适当使用emoji
- 如果是提问，尽量回答
- 如果是打招呼，友好回应
"""

    async def generate_reply(self, comment: dict, context_str: str) -> str:
        host_name = self.config.get('host.name', '主播')
        host_status = self.config.get('host.status', '正在直播')
        prompt = self._build_prompt(comment, context_str, host_name, host_status)

        try:
            self.logger.debug(f"Calling AI API for user: {comment['user']}")
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                timeout=30.0 # Increased timeout to 30s
            )
            reply = response.choices[0].message.content.strip()
            # Clean up potential quotes AI might add
            if (reply.startswith('"') and reply.endswith('"')) or (reply.startswith("'") and reply.endswith("'")):
                reply = reply[1:-1].strip()

            self.logger.info(f"Generated reply for {comment['user']}: {reply}")
            return reply

        except (asyncio.TimeoutError, APITimeoutError):
            self.logger.warning("AI API Timeout (30s). Using fallback.")
            return self._fallback("timeout")
        except Exception as e:
            if "insufficient_balance" in str(e).lower() or "quota" in str(e).lower():
                self.logger.error(f"AI API Quota Exceeded: {e}")
                return None # Don't reply if quota is gone

            self.logger.error(f"AI API Error ({type(e).__name__}): {e}")
            return self._fallback("error") # Generic fallback

