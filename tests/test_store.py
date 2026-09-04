import time
from src.store import Store

def test_session_and_viewer_flow(tmp_path):
    store = Store(str(tmp_path / "test.db"))
    s1 = store.start_session()
    s2 = store.start_session()

    # 场次1：新观众 alice 说了两句话
    assert store.note_viewer_presence("alice", s1, time.time()) is None
    store.record_comment(s1, "alice", "你好", False, time.time())
    store.record_comment(s1, "alice", "多少钱", False, time.time())
    store.end_session(s1)

    # 场次2：alice 再次出现 → 触发"老朋友"事件，prior_sessions=1
    event = store.note_viewer_presence("alice", s2, time.time())
    assert event is not None
    assert event["user"] == "alice"
    assert event["prior_sessions"] == 1
    # 同场次第二次出现不再触发
    assert store.note_viewer_presence("alice", s2, time.time()) is None

    stats = store.get_viewer("alice")
    assert stats["total_comments"] == 2
    assert stats["sessions_count"] == 2

    # bob 是新观众
    assert store.note_viewer_presence("bob", s2, time.time()) is None
    store.close()

def test_host_comments_recorded(tmp_path):
    store = Store(str(tmp_path / "test.db"))
    s1 = store.start_session()
    store.record_comment(s1, "主播", "欢迎来到直播间", True, time.time())
    stats = store.get_viewer("主播")
    assert stats["total_comments"] == 1
    store.close()
