import yaml
import os
from typing import Any, Dict

class ConfigLoader:
    def __init__(self, config_path: str = "config/config.yaml"):
        self.config_path = config_path
        self.config: Dict[str, Any] = {}
        self.load_config()

    def load_config(self):
        if not os.path.exists(self.config_path):
            raise FileNotFoundError(f"Config file not found: {self.config_path}")
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

    def get(self, key_path: str, default: Any = None) -> Any:
        """
        Get a value from the config using a dot-separated path (e.g., 'ai.model').
        """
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
        return self.get('live.url')

    @property
    def ai_config(self) -> Dict[str, Any]:
        return self.get('ai', {})

    @property
    def host_info(self) -> Dict[str, Any]:
        return self.get('host', {})

    @property
    def behavior(self) -> Dict[str, Any]:
        return self.get('behavior', {})

    @property
    def selectors(self) -> Dict[str, Any]:
        return self.get('selectors', {})

    @property
    def logging_config(self) -> Dict[str, Any]:
        return self.get('logging', {})

