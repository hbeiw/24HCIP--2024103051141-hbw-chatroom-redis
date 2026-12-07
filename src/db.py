from dbutils.pooled_db import PooledDB
import pymysql
import redis
from config import (
    MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DB,
    REDIS_HOST, REDIS_PORT, REDIS_DB,
)

_mysql_pool = PooledDB(
    creator=pymysql,
    maxconnections=10,
    mincached=0,
    maxcached=5,
    blocking=True,
    host=MYSQL_HOST,
    port=MYSQL_PORT,
    user=MYSQL_USER,
    password=MYSQL_PASSWORD,
    database=MYSQL_DB,
    charset="utf8mb4",
    autocommit=True,
)

redis_client = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    db=REDIS_DB,
    decode_responses=True,
    socket_connect_timeout=3,
    protocol=2,  # Redis 5 不支持 RESP3，显式指定避免警告刷屏
)

def mysql_conn():
    """从连接池取连接；用完 conn.close() 归还。"""
    return _mysql_pool.connection()
