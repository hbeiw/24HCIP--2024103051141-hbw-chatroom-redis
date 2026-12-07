"""入口：注册路由，启动归档 Worker 与在线清理线程。"""
import os
import sys
import time
import threading
import logging
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
from routes.auth import auth_bp
from routes.chat import chat_bp
from services import archive
from services.realtime import cleanup_offline
from config import ONLINE_TTL

logging.basicConfig(level=logging.INFO)


def _cleanup_loop():
    while True:
        try:
            removed = cleanup_offline(ONLINE_TTL)
            if removed:
                logging.info("清理过期在线用户: %s", removed)
        except Exception as e:
            logging.warning("清理线程异常: %s", e)
        time.sleep(60)


def create_app():
    app = Flask(__name__)
    app.secret_key = "dev-secret-change-me"
    app.register_blueprint(auth_bp)
    app.register_blueprint(chat_bp)
    archive.start()
    threading.Thread(target=_cleanup_loop, daemon=True, name="online-cleaner").start()
    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)
