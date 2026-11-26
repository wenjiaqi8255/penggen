import time
from src.aggregator import QuestionAggregator, normalize

def test_normalize_strips_punct_and_lowercases():
    assert normalize("多 少 钱？！！") == "多少钱"
    assert normalize("How MUCH?") == "howmuch"

def test_fires_at_threshold_once():
    agg = QuestionAggregator(hot_threshold=2, clock=lambda: 1005.0)
    assert agg.add("u1", "这个多少钱", ts=1000.0) is None
    event = agg.add("u2", "这个多少钱啊", ts=1001.0)  # 相似 → 同簇
    assert event is not None and event["count"] == 2
    # 第 3 条同簇不再触发
    assert agg.add("u3", "这个多少钱", ts=1002.0) is None

def test_different_topics_do_not_cluster():
    agg = QuestionAggregator(hot_threshold=2, clock=lambda: 1005.0)
    assert agg.add("u1", "这个多少钱", ts=1000.0) is None
    assert agg.add("u2", "可以发顺丰吗", ts=1001.0) is None

def test_snapshot_sorted():
    agg = QuestionAggregator(hot_threshold=2, window_seconds=100, clock=lambda: 1005.0)
    agg.add("u1", "多少钱", ts=1000.0)
    agg.add("u2", "多少钱", ts=1001.0)
    agg.add("u3", "有货吗", ts=1002.0)
    agg.add("u4", "有货吗", ts=1003.0)
    agg.add("u5", "有货吗", ts=1004.0)
    snap = agg.snapshot(top=2)
    assert snap[0]["text"] == "有货吗" and snap[0]["count"] == 3

def test_window_prunes_old_clusters():
    now = [1000.0]
    agg = QuestionAggregator(window_seconds=1, clock=lambda: now[0])
    agg.add("u1", "哈喽", ts=now[0])
    assert agg.snapshot() != []
    now[0] += 1.1  # 时间前进，窗口过期
    assert agg.snapshot() == []
