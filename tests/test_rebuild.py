"""故障恢复测试：清空 Redis 后从 MySQL 重建热窗口，对账差异为 0。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from services import realtime, persist  # noqa: E402
from config import HOT_LIMIT            # noqa: E402

print("=== 模拟 Redis 故障：清空所有 key ===")
realtime.redis_client.flushall()
print(f"清空后热窗口长度: {realtime.redis_client.llen('chat:hot:msgs')}")

print("=== 从 MySQL 重建 ===")
db_msgs = persist.get_recent(HOT_LIMIT)
realtime.rebuild_hot(db_msgs)
print(f"MySQL 最近消息数: {len(db_msgs)}")

redis_len = realtime.redis_client.llen("chat:hot:msgs")
print(f"重建后热窗口长度: {redis_len}")
print(f"对账差异: {abs(redis_len - len(db_msgs))}")

ok = redis_len == len(db_msgs)
print("PASS: 重建后与 MySQL 差异为 0" if ok else "FAIL: 对账不一致")

# 昵称集合重建
nicks = set()
conn = __import__("db").mysql_conn()
try:
    with conn.cursor() as cur:
        cur.execute("SELECT nickname FROM users")
        nicks = {r[0] for r in cur.fetchall()}
finally:
    conn.close()
for n in nicks:
    realtime.redis_client.sadd("chat:nicknames", n)
print(f"昵称集合重建: {realtime.redis_client.scard('chat:nicknames')} 个")
