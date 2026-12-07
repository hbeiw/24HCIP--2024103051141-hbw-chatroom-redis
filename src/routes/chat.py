"""聊天室：热消息首屏、历史游标分页、发送与限流。"""
import uuid
import datetime
from flask import Blueprint, request, redirect, url_for, render_template, jsonify
from services import realtime, persist
from config import HOT_LIMIT, PAGE_SIZE

chat_bp = Blueprint("chat", __name__)


def _current_nick():
    token = request.cookies.get("chat_token")
    return realtime.get_token(token) if token else None


@chat_bp.route("/room")
def room():
    nick = _current_nick()
    if not nick:
        return redirect(url_for("auth.login"))
    realtime.mark_online(nick)
    return render_template("room.html", nickname=nick)


@chat_bp.route("/api/hot")
def api_hot():
    msgs = realtime.get_hot(20)
    if not msgs:                      # 缓存为空才回源 MySQL
        msgs = persist.get_recent(HOT_LIMIT)
        if msgs:
            realtime.rebuild_hot(msgs)
    return jsonify({"messages": msgs})


@chat_bp.route("/api/messages")
def api_history():
    before = request.args.get("before", type=int)
    msgs = persist.get_history(before, PAGE_SIZE)
    return jsonify({"messages": msgs})


@chat_bp.route("/api/online")
def api_online():
    return jsonify({"online": sorted(realtime.redis_client.smembers(realtime.ONLINE_KEY))})


@chat_bp.route("/api/send", methods=["POST"])
def api_send():
    nick = _current_nick()
    if not nick:
        return jsonify({"error": "登录已过期"}), 401
    data = request.get_json(silent=True) or {}
    content = (data.get("content") or "").strip()
    if not content:
        return jsonify({"error": "消息不能为空"}), 400
    if len(content) > 500:
        return jsonify({"error": "消息不能超过 500 字"}), 400

    left = realtime.dup_remaining(nick, content)   # SET NX EX 原子判重
    if left:
        return jsonify({"error": f"请勿重复发送，{left} 秒后再试"}), 429

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    msg = {"idempotency_key": uuid.uuid4().hex, "nickname": nick,
           "content": content, "sent_at": now}
    realtime.push_hot(msg)             # LPUSH + LTRIM
    realtime.enqueue_archive(msg)      # 投递归档队列，立即返回
    realtime.mark_online(nick)
    return jsonify({"ok": True, "message": msg})


@chat_bp.route("/api/heartbeat", methods=["POST"])
def api_heartbeat():
    nick = _current_nick()
    if not nick:
        return jsonify({"error": "登录已过期"}), 401
    realtime.mark_online(nick)
    return jsonify({"ok": True})
