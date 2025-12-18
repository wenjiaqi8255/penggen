import time
from typing import List, Dict, Set, Optional
from src.config_loader import ConfigLoader
from src.logger import setup_logger

class CommentProcessor:
    def __init__(self, config: ConfigLoader):
        self.config = config
        self.logger = setup_logger("CommentProcessor", 
                                  level=config.get('logging.level', 'INFO'),
                                  file_path=config.get('logging.file_path', 'logs/assistant.log'))
        self.seen_comments: Dict[str, float] = {}  # key -> timestamp
        self.sent_replies: Set[str] = set()       # AI's own sent messages
        self.recent_comments: List[Dict] = []
        self.max_recent = config.get('behavior.max_recent_comments', 5)
        self.ignore_host = config.get('behavior.ignore_host_comments', True)
        self.test_mode = config.get('behavior.test_mode', False)
        self.window_seconds = config.get('deduplication.window_seconds', 300)

    def add_sent_reply(self, content: str):
        """Record a reply sent by the AI to filter it out from future comments."""
        self.sent_replies.add(content.strip())

    def process_new_comment(self, comment_data: Dict) -> Optional[Dict]:
        """
        Returns the comment if it's new and should be replied to, otherwise None.
        """
        user = comment_data.get('user', '').strip()
        content = comment_data.get('content', '').strip()
        is_host = comment_data.get('is_host', False)

        if not user or not content:
            return None

        # Filter AI's own replies with fuzzy matching to handle UI truncation
        # Check if content is a substring of any sent reply, or vice-versa
        is_self_reply = False
        for sent in self.sent_replies:
            # If the caught comment is a prefix of what we sent (UI truncation)
            # or if it's identical, or if it's very similar at the start
            if content in sent or sent in content:
                is_self_reply = True
                break
            if len(content) > 10 and content[:10] in sent:
                is_self_reply = True
                break
        
        if is_self_reply:
            self.logger.debug(f"Filtered AI's own reply (fuzzy match): {content}")
            return None

        # Filter host comments (unless in test mode)
        # Even in test mode, if the content matches our sent reply, we skip it
        if not self.test_mode and self.ignore_host and is_host:
            self.logger.debug(f"Filtered host comment: {user}: {content}")
            return None

        # Python-side deduplication with Time Window
        now = time.time()
        dedupe_key = f"{user}-{content}"
        
        # Cleanup expired comments
        expired_keys = [k for k, t in self.seen_comments.items() if now - t > self.window_seconds]
        for k in expired_keys:
            del self.seen_comments[k]

        if dedupe_key in self.seen_comments:
            self.logger.debug(f"Filtered duplicate comment (in {self.window_seconds}s window): {user}: {content}")
            return None

        self.seen_comments[dedupe_key] = now
        
        # Create comment object
        comment = {
            'user': user,
            'content': content,
            'is_host': is_host,
            'timestamp': int(now * 1000)
        }

        # Update recent comments for context
        self.recent_comments.append(comment)
        if len(self.recent_comments) > self.max_recent:
            self.recent_comments.pop(0)

        self.logger.info(f"New comment: [bold blue]{user}[/bold blue]: {content}", extra={"markup": True})
        return comment

    def get_recent_context(self) -> str:
        context_lines = []
        for c in self.recent_comments[:-1]: # exclude current one if it was just added
             context_lines.append(f"{c['user']}: {c['content']}")
        return "\n".join(context_lines)

