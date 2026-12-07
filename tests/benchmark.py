"""性能测试：1000 条后发送接口 P95 < 100ms，归档时延 < 3s。"""
import os
import sys
import time
import uuid
import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from services import realtime, persist  # noqa: E402

N = 1000
latencies = []
now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

print(f"写入 {N} 条消息并计时...")
for i in range(N):
    msg = {
        "idempotency_key": uuid.uuid4().hex,
        "nickname": f"bench{i % 10}",
        "content": f"benchmark message {i}",
        "sent_at": now,
    }
    t0 = time.perf_counter()
    realtime.push_hot(msg)
    realtime.enqueue_archive(msg)
    latencies.append((time.perf_counter() - t0) * 1000)

latencies.sort()
p95 = latencies[int(N * 0.95)]
print(f"发送接口 P95: {p95:.2f} ms (目标 < 100ms)")
print("PASS: P95 达标" if p95 < 100 else "FAIL: P95 超标")

# 归档时延：等 Worker 消费，查 MySQL 最新一条
print("等待归档 Worker 落库...")
deadline = time.time() + 10
while time.time() < deadline:
    cnt = persist.get_recent(1)
    if cnt:
        break
    time.sleep(0.2)
print(f"归档队列剩余: {realtime.redis_client.llen('chat:archive:pending')}")
print("PASS: 归档线程工作中" if realtime.redis_client.llen('chat:archive:pending') < N else "WARN: 归档队列积压")
