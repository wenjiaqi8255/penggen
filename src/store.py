import os
import sqlite3
import time


class Store:
    """SQLite 持久化：场次、逐条评论、观众跨场档案。

    platform 维度从第一天就建进主键（架构评审 B1）：TikTok 接入时观众 ID
    空间不同，复合主键避免跨平台同名串档，也免去将来的建表迁移。
    """

    def __init__(self, db_path: str):
        directory = os.path.dirname(db_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self):
        self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS sessions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at REAL NOT NULL,
            ended_at REAL,
            platform TEXT NOT NULL DEFAULT 'xiaohongshu'
        );
        CREATE TABLE IF NOT EXISTS comments(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL REFERENCES sessions(id),
            platform TEXT NOT NULL DEFAULT 'xiaohongshu',
            user TEXT NOT NULL,
            content TEXT NOT NULL,
            is_host INTEGER NOT NULL DEFAULT 0,
            ts REAL NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_comments_user ON comments(user);
        CREATE TABLE IF NOT EXISTS viewers(
            platform TEXT NOT NULL,
            user TEXT NOT NULL,
            first_seen REAL NOT NULL,
            last_seen REAL NOT NULL,
            total_comments INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (platform, user)
        );
        CREATE TABLE IF NOT EXISTS viewer_sessions(
            platform TEXT NOT NULL,
            user TEXT NOT NULL,
            session_id INTEGER NOT NULL,
            PRIMARY KEY (platform, user, session_id)
        );
        """)
        self.conn.commit()

    def start_session(self, platform: str = "xiaohongshu") -> int:
        cur = self.conn.execute(
            "INSERT INTO sessions(started_at, platform) VALUES (?, ?)",
            (time.time(), platform),
        )
        self.conn.commit()
        return cur.lastrowid

    def end_session(self, session_id: int):
        self.conn.execute(
            "UPDATE sessions SET ended_at=? WHERE id=?", (time.time(), session_id)
        )
        self.conn.commit()

    def note_viewer_presence(self, user: str, session_id: int, ts: float,
                             platform: str = "xiaohongshu"):
        """本场首次出现的观众返回其历史档案（老朋友事件），否则返回 None。"""
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO viewer_sessions(platform, user, session_id) VALUES (?, ?, ?)",
            (platform, user, session_id),
        )
        if cur.rowcount == 0:
            return None  # 本场已经出现过

        prior = self.conn.execute(
            "SELECT COUNT(*) AS n FROM viewer_sessions "
            "WHERE platform=? AND user=? AND session_id != ?",
            (platform, user, session_id),
        ).fetchone()["n"]

        row = self.conn.execute(
            "SELECT total_comments FROM viewers WHERE platform=? AND user=?",
            (platform, user),
        ).fetchone()
        total = row["total_comments"] if row else 0

        if row is None:
            self.conn.execute(
                "INSERT INTO viewers(platform, user, first_seen, last_seen, total_comments) "
                "VALUES (?,?,?,?,0)", (platform, user, ts, ts),
            )
        self.conn.commit()

        if prior >= 1:  # 历史场次 ≥1 → 老朋友
            return {"user": user, "prior_sessions": prior, "total_comments": total}
        return None

    def record_comment(self, session_id: int, user: str, content: str,
                       is_host: bool, ts: float, platform: str = "xiaohongshu"):
        self.conn.execute(
            "INSERT INTO comments(session_id, platform, user, content, is_host, ts) "
            "VALUES (?,?,?,?,?,?)",
            (session_id, platform, user, content, 1 if is_host else 0, ts),
        )
        self.conn.execute(
            """INSERT INTO viewers(platform, user, first_seen, last_seen, total_comments)
               VALUES (?,?,?,?,1)
               ON CONFLICT(platform, user) DO UPDATE SET
                 last_seen=excluded.last_seen, total_comments=total_comments+1""",
            (platform, user, ts, ts),
        )
        self.conn.commit()

    def get_viewer(self, user: str, platform: str = "xiaohongshu"):
        row = self.conn.execute(
            """SELECT v.platform, v.user, v.first_seen, v.last_seen, v.total_comments,
                      (SELECT COUNT(*) FROM viewer_sessions vs
                        WHERE vs.platform = v.platform AND vs.user = v.user) AS sessions_count
               FROM viewers v WHERE v.platform=? AND v.user=?""",
            (platform, user),
        ).fetchone()
        return dict(row) if row else None

    def close(self):
        self.conn.close()
