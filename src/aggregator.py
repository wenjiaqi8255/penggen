import re
import time
from difflib import SequenceMatcher


def normalize(text: str) -> str:
    """去空白/标点并转小写，用于聚类比对。"""
    text = re.sub(r"[\s，。！？!?.,~～:：;；、\[\]()（）【】\"'`*#@$%^&+=\\|]+", "", text)
    return text.lower()


class QuestionAggregator:
    """滑动窗口内把相似评论聚成簇；簇计数达到阈值时触发一次热点事件。"""

    def __init__(self, window_seconds: int = 300, hot_threshold: int = 2,
                 similarity: float = 0.75, clock=time.time, normalize_fn=normalize):
        self.window_seconds = window_seconds
        self.hot_threshold = hot_threshold
        self.similarity = similarity
        self.clock = clock
        self.normalize_fn = normalize_fn
        self.clusters: list[dict] = []

    def _prune(self):
        now = self.clock()
        self.clusters = [c for c in self.clusters
                         if now - c["last"] <= self.window_seconds]

    def add(self, user: str, content: str, ts: float | None = None) -> dict | None:
        self._prune()
        text = content.strip()
        norm = self.normalize_fn(text)
        if not norm:
            return None
        ts = ts if ts is not None else self.clock()

        for c in self.clusters:
            if SequenceMatcher(None, norm, c["norm"]).ratio() >= self.similarity:
                c["count"] += 1
                c["users"].add(user)
                c["last"] = ts
                if c["count"] == self.hot_threshold:
                    return {"text": c["repr"], "count": c["count"]}
                return None

        self.clusters.append({"repr": text, "norm": norm, "count": 1,
                              "users": {user}, "first": ts, "last": ts})
        return None

    def snapshot(self, top: int = 5) -> list[dict]:
        self._prune()
        ranked = sorted(self.clusters, key=lambda c: -c["count"])[:top]
        return [{"text": c["repr"], "count": c["count"]} for c in ranked]
