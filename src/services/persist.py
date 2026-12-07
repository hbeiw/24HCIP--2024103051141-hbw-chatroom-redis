"""持久层：唯一性约束、历史翻页、幂等归档在此裁决。"""
from db import mysql_conn
from config import PAGE_SIZE


def create_user(nickname):
    """UNIQUE(nickname) 最终裁决；冲突返回 False。"""
    conn = mysql_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO users (nickname) VALUES (%s)", (nickname,))
        return True
    except Exception:
        return False
    finally:
        conn.close()


def touch_login(nickname):
    conn = mysql_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE users SET last_login_at = NOW() WHERE nickname = %s",
                (nickname,),
            )
    finally:
        conn.close()


def log_action(nickname, action, ip):
    conn = mysql_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO audit_log (nickname, action, ip) VALUES (%s, %s, %s)",
                (nickname, action, ip),
            )
    finally:
        conn.close()


def insert_message(msg):
    """幂等归档：靠 idempotency_key 唯一键去重，返回是否新插入。"""
    conn = mysql_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT IGNORE INTO messages
                   (idempotency_key, nickname, content, sent_at)
                   VALUES (%s, %s, %s, %s)""",
                (msg["idempotency_key"], msg["nickname"],
                 msg["content"], msg["sent_at"]),
            )
            return cur.rowcount == 1
    finally:
        conn.close()


def _row_to_msg(row, with_key=False):
    d = {"id": row[0], "nickname": row[1], "content": row[2],
         "sent_at": str(row[3])}
    if with_key:
        d["idempotency_key"] = row[4]
    return d


def get_recent(limit):
    """回源回填用：从 MySQL 取最近 N 条。"""
    conn = mysql_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT id, nickname, content, sent_at, idempotency_key
                   FROM messages ORDER BY id DESC LIMIT %s""", (limit,)
            )
            return [_row_to_msg(r, True) for r in cur.fetchall()]
    finally:
        conn.close()


def get_history(before_id, limit=PAGE_SIZE):
    """游标分页：WHERE id < ? 只走 MySQL，不重不漏。"""
    conn = mysql_conn()
    try:
        with conn.cursor() as cur:
            if before_id:
                cur.execute(
                    """SELECT id, nickname, content, sent_at FROM messages
                       WHERE id < %s ORDER BY id DESC LIMIT %s""",
                    (before_id, limit),
                )
            else:
                cur.execute(
                    """SELECT id, nickname, content, sent_at FROM messages
                       ORDER BY id DESC LIMIT %s""", (limit,)
                )
            return [_row_to_msg(r) for r in cur.fetchall()]
    finally:
        conn.close()
