import yaml
import os
from typing import Any, Dict
from dotenv import load_dotenv

class ConfigLoader:
    def __init__(self, config_path: str = "config/config.yaml"):
        # 1. 加载 .env 文件中的环境变量
        load_dotenv()
        
        self.config_path = config_path
        self.config: Dict[str, Any] = {}
        self.load_config()

    def load_config(self):
        if not os.path.exists(self.config_path):
            raise FileNotFoundError(f"Config file not found: {self.config_path}")
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)
        # Store initial config for reset capability
        self._initial_config = yaml.safe_load(yaml.dump(self.config))

    def update_config(self, key_path: str, value: Any):
        """
        Update configuration in memory.
        """
        keys = key_path.split('.')
        current = self.config
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        current[keys[-1]] = value

    def reset_config(self):
        """
        Reset configuration to the state when the app started.
        """
        self.config = yaml.safe_load(yaml.dump(self._initial_config))

    def get(self, key_path: str, default: Any = None) -> Any:
        """
        优先从环境变量获取敏感信息，否则从 YAML 配置中获取
        """
        # 2. 为特定的敏感配置增加环境变量覆盖逻辑
        if key_path == 'ai.api_key':
            env_val = os.getenv('AI_API_KEY')
            if env_val:
                return env_val
        
        keys = key_path.split('.')
        value = self.config
        try:
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError):
            return default

    @property
    def live_url(self) -> str:
        platform = self.get('platform', 'xiaohongshu')
        return self.get(f'live.{platform}.url') or self.get('live.url')

    @property
    def ai_config(self) -> Dict[str, Any]:
        cfg = self.get('ai', {})
        if 'api_key' not in cfg or not cfg['api_key']:
            cfg['api_key'] = os.getenv('AI_API_KEY')
        return cfg

    @property
    def host_info(self) -> Dict[str, Any]:
        return self.get('host', {})

    @property
    def behavior(self) -> Dict[str, Any]:
        return self.get('behavior', {})

    @property
    def selectors(self) -> Dict[str, Any]:
        platform = self.get('platform', 'xiaohongshu')
        path = f"config/selectors/{platform}.yaml"
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                return yaml.safe_load(f) or {}
        return self.get('selectors', {})  # 回退：未拆文件时用内联段

    @property
    def logging_config(self) -> Dict[str, Any]:
        return self.get('logging', {})

