import os
import time
from datetime import datetime


def generate_report(store, session_id: int, hot_questions: list,
                    metrics: dict, out_dir: str = "reports") -> str:
    os.makedirs(out_dir, exist_ok=True)
    conn = store.conn

    session = conn.execute(
        "SELECT started_at, ended_at FROM sessions WHERE id=?", (session_id,)
    ).fetchone()
    end = session["ended_at"] or time.time()
    duration_min = max((end - session["started_at"]) / 60, 0)

    unique = conn.execute(
        "SELECT COUNT(DISTINCT user) AS n FROM comments WHERE session_id=? AND is_host=0",
        (session_id,),
    ).fetchone()["n"]

    # 注：viewer_sessions 主键是 (platform, user, session_id)，同一用户同一场次
    # 只有一行，先按 session_id 过滤再 GROUP BY 永远数不出回头客。所以先取本场
    # 出现过的用户，再统计其跨全部场次的出现次数：>1 为回头，=1 为本场新面孔。
    returning = conn.execute(
        """SELECT COUNT(*) AS n FROM (
             SELECT user FROM viewer_sessions WHERE user IN (
               SELECT user FROM viewer_sessions WHERE session_id=?)
             GROUP BY user HAVING COUNT(*) > 1)""",
        (session_id,),
    ).fetchone()["n"]
    new = conn.execute(
        """SELECT COUNT(*) AS n FROM (
             SELECT user FROM viewer_sessions WHERE user IN (
               SELECT user FROM viewer_sessions WHERE session_id=?)
             GROUP BY user HAVING COUNT(*) = 1)""",
        (session_id,),
    ).fetchone()["n"]

    top_talkers = conn.execute(
        """SELECT user, COUNT(*) AS c FROM comments
           WHERE session_id=? AND is_host=0 GROUP BY user ORDER BY c DESC LIMIT 5""",
        (session_id,),
    ).fetchall()

    date = datetime.now().strftime("%Y-%m-%d")
    path = os.path.join(out_dir, f"session_{session_id}_{date}.md")
    lines = [
        f"# 直播报告 · 场次 {session_id} · {date}",
        "",
        f"- 时长: {duration_min:.0f} 分钟（代理指标：以捧哏运行时间为准）",
        f"- 发言观众: {unique} 人（新观众 {new} / 回头观众 {returning}）",
        f"- AI 发送回复: {metrics.get('replies_sent', 0)} 条",
        "",
        "## 🔥 本场热点问题",
        "",
    ]
    for q in hot_questions:
        lines.append(f"- {q['text']}（{q['count']} 次）")
    lines += ["", "## 💬 发言最多", ""]
    for row in top_talkers:
        lines.append(f"- {row['user']}（{row['c']} 条）")
    lines += [
        "",
        "> 数据边界：以上仅统计公屏可见发言；观看时长/粉丝身份官方不暴露，不做推断。",
        "",
    ]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path
