import time
from src.report import generate_report
from src.store import Store

def test_report_content(tmp_path):
    store = Store(str(tmp_path / "db.sqlite"))
    s1 = store.start_session()
    # alice 新观众 2 条；bob 回头客 1 条（先在旧场次出现）
    s0 = store.start_session()
    store.note_viewer_presence("bob", s0, time.time())
    store.record_comment(s0, "bob", "hi", False, time.time())
    store.end_session(s0)

    store.note_viewer_presence("alice", s1, time.time())
    store.record_comment(s1, "alice", "多少钱", False, time.time())
    store.record_comment(s1, "alice", "包邮吗", False, time.time())
    store.note_viewer_presence("bob", s1, time.time())
    store.record_comment(s1, "bob", "主播加油", False, time.time())
    store.record_comment(s1, "主播", "谢谢", True, time.time())
    store.end_session(s1)

    path = generate_report(store, s1,
                           hot_questions=[{"text": "多少钱", "count": 2}],
                           metrics={"replies_sent": 3}, out_dir=str(tmp_path))
    text = open(path, encoding="utf-8").read()
    assert "发言观众: 2 人" in text       # alice + bob（不含主播）
    assert "新观众 1" in text and "回头观众 1" in text
    assert "alice" in text and "多少钱" in text
    store.close()
