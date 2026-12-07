"""并发登录测试：10 线程 × 10 轮抢同一昵称，只能 1 次成功。"""
import os
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from services import realtime          # noqa: E402
from db import redis_client            # noqa: E402

NICK = "race_user"
ROUNDS = 10
THREADS = 10

redis_client.srem("chat:nicknames", NICK)   # 清场

results = []
lock = threading.Lock()


def worker():
    for _ in range(ROUNDS):
        ok = realtime.claim_nickname(NICK)
        with lock:
            results.append(ok)


threads = [threading.Thread(target=worker) for _ in range(THREADS)]
for t in threads:
    t.start()
for t in threads:
    t.join()

wins = sum(results)
print(f"总尝试: {len(results)}")
print(f"成功次数: {wins}")
print(f"失败次数: {len(results) - wins}")
print("PASS: 昵称原子占位，只有 1 次成功" if wins == 1 else "FAIL: 成功次数不为 1")

# 清理
redis_client.srem("chat:nicknames", NICK)
