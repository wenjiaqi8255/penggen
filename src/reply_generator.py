import asyncio
from openai import AsyncOpenAI, APITimeoutError
from src.config_loader import ConfigLoader
from src.logger import setup_logger

class ReplyGenerator:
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
        self.max_tokens = ai_cfg.get('max_tokens', 100)
        self.temperature = ai_cfg.get('temperature', 0.7)
        self.runtime_instruction = "" # Additional dynamic instruction

    def set_runtime_instruction(self, instruction: str):
        """Set additional runtime instruction for the AI."""
        self.runtime_instruction = instruction.strip()

    def _format_recent_comments(self, context: str) -> str:
        if not context:
            return "（无）"
        return context

    async def generate_reply(self, comment: dict, context_str: str) -> str:
        host_name = self.config.get('host.name', '主播')
        host_status = self.config.get('host.status', '正在直播')
        
        # Build additional instructions section
        extra_instr = ""
        if self.runtime_instruction:
            extra_instr = f"\n额外指令：\n{self.runtime_instruction}\n"

        persona = self.config.get(
            'ai.persona_template',
            '你是{platform}直播间的 AI 数字人助手，主播"{host_name}"正在{host_status}。'
        ).format(platform=self.config.get('platform', '小红书'),
                 host_name=host_name, host_status=host_status)
        max_chars = int(self.config.get('ai.max_reply_chars', 30))

        prompt = f"""{persona}
{extra_instr}
最近评论：
{self._format_recent_comments(context_str)}

当前观众 {comment['user']} 说：{comment['content']}

请生成一个友好、简短的回复（不超过{max_chars}字），保持直播间活跃氛围。

要求：
- 语气轻松、友好
- 不要说"主播很忙"或类似的话
- 可以适当使用emoji
- 如果是提问，尽量回答
- 如果是打招呼，友好回应
"""
        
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
            return "主播正在专心学习，稍后回复你哦～"
        except Exception as e:
            if "insufficient_balance" in str(e).lower() or "quota" in str(e).lower():
                self.logger.error(f"AI API Quota Exceeded: {e}")
                return None # Don't reply if quota is gone
            
            self.logger.error(f"AI API Error ({type(e).__name__}): {e}")
            return "感谢关注！" # Generic fallback

