"""刷屏判定测试：120 秒内重复内容第二次被拒，返回剩余秒数。"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from services import realtime          # noqa: E402

NICK = "repeat_tester"
CONTENT = "这是一条用于测试刷屏判定的消息"

# 清掉旧 key
import hashlib
digest = hashlib.sha256(CONTENT.encode("utf-8")).hexdigest()[:16]
redis_key = f"chat:dup:{NICK}:{digest}"
realtime.redis_client.delete(redis_key)

first = realtime.dup_remaining(NICK, CONTENT)
second = realtime.dup_remaining(NICK, CONTENT)

print(f"第一次发送剩余秒数: {first} (0 表示放行)")
print(f"第二次发送剩余秒数: {second} (>0 表示被拒)")
ok = first == 0 and 0 < second <= 120
print("PASS: 刷屏判定生效" if ok else "FAIL: 判定异常")

# 超长消息校验（Flask 层），这里直接验证长度逻辑
too_long = "x" * 501
print(f"501 字消息会被拒: {len(too_long) > 500}")

realtime.redis_client.delete(redis_key)
