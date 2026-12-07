"""实时层：所有 Redis 原子操作集中在此，视图层不直接调 Redis。"""
import json
import hashlib
import time
from db import redis_client
from config import TOKEN_TTL, HOT_LIMIT, DUP_TTL, ONLINE_TTL

NICK_KEY = "chat:nicknames"
TOKEN_PREFIX = "chat:token:"
HOT_KEY = "chat:hot:msgs"
ONLINE_KEY = "chat:online"
ACTIVE_KEY = "chat:active"
DUP_PREFIX = "chat:dup:"
ARCHIVE_KEY = "chat:archive:pending"


def claim_nickname(nick):
    """原子占位：SADD 返回 1 表示抢到，0 表示昵称已存在。"""
    return redis_client.sadd(NICK_KEY, nick) == 1


def release_nickname(nick):
    """回滚占位（MySQL 落库失败时调用）。"""
    return redis_client.srem(NICK_KEY, nick)


def set_token(token, nick):
    """SETEX 原子写入 30 分钟登录态。"""
    redis_client.setex(TOKEN_PREFIX + token, TOKEN_TTL, nick)


def get_token(token):
    return redis_client.get(TOKEN_PREFIX + token)


def delete_token(token):
    return redis_client.delete(TOKEN_PREFIX + token)


def dup_remaining(nick, content):
    """刷屏判定：SET NX EX 单条命令。返回剩余秒数，0 表示可发送。"""
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
    key = f"{DUP_PREFIX}{nick}:{digest}"
    if redis_client.set(key, "1", ex=DUP_TTL, nx=True):
        return 0
    return redis_client.ttl(key)


def push_hot(msg):
    """写热窗口并裁到 200 条，管道保证两条命令连续执行。"""
    pipe = redis_client.pipeline()
    pipe.lpush(HOT_KEY, json.dumps(msg, ensure_ascii=False))
    pipe.ltrim(HOT_KEY, 0, HOT_LIMIT - 1)
    pipe.execute()


def get_hot(limit=20):
    """首屏读热消息，LRANGE 不删数据。"""
    items = redis_client.lrange(HOT_KEY, 0, limit - 1)
    return [json.loads(x) for x in items]


def rebuild_hot(msgs):
    """故障恢复：从 MySQL 最近 200 条重建热窗口。"""
    pipe = redis_client.pipeline()
    pipe.delete(HOT_KEY)
    for m in reversed(msgs):
        pipe.lpush(HOT_KEY, json.dumps(m, ensure_ascii=False))
    pipe.ltrim(HOT_KEY, 0, HOT_LIMIT - 1)
    pipe.execute()


def mark_online(nick):
    """心跳：SADD 在线集合 + HSET 活跃时间。"""
    now = int(time.time())
    pipe = redis_client.pipeline()
    pipe.sadd(ONLINE_KEY, nick)
    pipe.hset(ACTIVE_KEY, nick, now)
    pipe.execute()


def is_online(nick):
    return bool(redis_client.sismember(ONLINE_KEY, nick))


def cleanup_offline(window=ONLINE_TTL):
    """定时清理超过 10 分钟未心跳的用户。"""
    now = int(time.time())
    expired = [n for n, t in redis_client.hgetall(ACTIVE_KEY).items()
               if now - int(t) > window]
    if expired:
        pipe = redis_client.pipeline()
        pipe.srem(ONLINE_KEY, *expired)
        pipe.hdel(ACTIVE_KEY, *expired)
        pipe.execute()
    return expired


def logout(nick):
    pipe = redis_client.pipeline()
    pipe.srem(ONLINE_KEY, nick)
    pipe.hdel(ACTIVE_KEY, nick)
    pipe.execute()


def enqueue_archive(msg):
    """投递归档队列，发送接口立即返回不等落库。"""
    redis_client.rpush(ARCHIVE_KEY, json.dumps(msg, ensure_ascii=False))
