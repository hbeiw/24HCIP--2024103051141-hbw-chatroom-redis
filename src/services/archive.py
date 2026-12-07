"""归档 Worker：后台线程消费队列，失败重试 3 次后保留队列。"""
import json
import threading
import time
import logging
from db import redis_client
from services.persist import insert_message
from services.realtime import ARCHIVE_KEY

log = logging.getLogger(__name__)
_stop = threading.Event()
_thread = None


def _worker():
    while not _stop.is_set():
        try:
            item = redis_client.blpop(ARCHIVE_KEY, timeout=1)
            if not item:
                continue
            _, raw = item
            msg = json.loads(raw)
            for attempt in range(1, 4):
                try:
                    insert_message(msg)
                    break
                except Exception as e:
                    log.warning("归档第 %d 次失败: %s", attempt, e)
                    if attempt == 3:
                        redis_client.rpush(ARCHIVE_KEY, raw)   # 保留待重试
                    else:
                        time.sleep(0.5)
        except Exception as e:
            log.warning("归档线程异常: %s", e)
            time.sleep(1)


def start():
    """在 app.py 启动时调用一次。"""
    global _thread
    if _thread and _thread.is_alive():
        return
    _stop.clear()
    _thread = threading.Thread(target=_worker, daemon=True, name="archive-worker")
    _thread.start()


def stop():
    _stop.set()
