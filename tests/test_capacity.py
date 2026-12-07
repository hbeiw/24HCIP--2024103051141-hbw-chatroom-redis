"""容量测试：发 300 条后热窗口 ≤ 200，MySQL 历史可查。"""
import os
import sys
import uuid
import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from services import realtime, persist  # noqa: E402
from config import HOT_LIMIT            # noqa: E402

realtime.redis_client.delete("chat:hot:msgs")

now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
for i in range(300):
    msg = {
        "idempotency_key": uuid.uuid4().hex,
        "nickname": f"user{i % 5}",
        "content": f"capacity test message {i}",
        "sent_at": now,
    }
    realtime.push_hot(msg)
    realtime.enqueue_archive(msg)

hot_len = realtime.redis_client.llen("chat:hot:msgs")
print(f"热窗口长度: {hot_len} (应 ≤ {HOT_LIMIT})")
print(f"首屏可见条数: {len(realtime.get_hot(20))}")

hist = persist.get_history(None, 20)
print(f"MySQL 历史首屏: {len(hist)} 条")
print("PASS: 热冷分层正常" if hot_len <= HOT_LIMIT and len(hist) > 0 else "FAIL")
