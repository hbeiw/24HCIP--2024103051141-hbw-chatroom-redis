"""登录/登出：昵称原子占位 → MySQL 裁决 → token 下发。"""
import uuid
from flask import (Blueprint, request, redirect, url_for,
                   render_template, make_response)
from services import realtime, persist

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def index():
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET"])
def login():
    return render_template("login.html", error=None)


@auth_bp.route("/login", methods=["POST"])
def do_login():
    nick = (request.form.get("nickname") or "").strip()
    if not (1 <= len(nick) <= 32):
        return render_template("login.html", error="昵称长度需 1-32 字符"), 400

    # A2：判断+写入单条 Redis 命令
    if not realtime.claim_nickname(nick):
        return render_template("login.html", error="昵称已被占用"), 409

    # MySQL UNIQUE 最终裁决，失败回滚 Redis 占位
    if not persist.create_user(nick):
        realtime.release_nickname(nick)
        return render_template("login.html", error="昵称已被占用"), 409

    persist.touch_login(nick)
    persist.log_action(nick, "login", request.remote_addr)

    token = uuid.uuid4().hex
    realtime.set_token(token, nick)
    realtime.mark_online(nick)

    resp = make_response(redirect(url_for("chat.room")))
    resp.set_cookie("chat_token", token, max_age=1800, httponly=True)
    return resp


@auth_bp.route("/logout")
def logout():
    token = request.cookies.get("chat_token")
    nick = realtime.get_token(token) if token else None
    if nick:
        realtime.logout(nick)
        realtime.delete_token(token)
        persist.log_action(nick, "logout", request.remote_addr)
    resp = make_response(redirect(url_for("auth.login")))
    resp.delete_cookie("chat_token")
    return resp
