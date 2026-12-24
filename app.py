"""Stateless Discord interaction endpoint for Vercel's Flask runtime."""

import json
import os
import time

from flask import Flask, abort, request
from nacl.exceptions import BadSignatureError
from nacl.signing import VerifyKey

from messages import D20, Reply, command_reply, suggestions

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 256 * 1024

PING, COMMAND, AUTOCOMPLETE = 1, 2, 4
PONG, MESSAGE, SUGGESTIONS = 1, 4, 8
EPHEMERAL = 64


def config() -> tuple[VerifyKey, str]:
    guild = os.getenv("DISCORD_GUILD_ID", "").strip()
    if not (
        guild.isascii()
        and guild.isdigit()
        and len(guild) <= 20
        and 0 < int(guild) < 2**64
    ):
        abort(503)
    try:
        key = VerifyKey(bytes.fromhex(os.getenv("DISCORD_PUBLIC_KEY", "").strip()))
    except ValueError:
        abort(503)
    return key, guild


def verify_request(key: VerifyKey, body: bytes) -> None:
    # The signature covers the exact timestamp and body bytes, before JSON parsing.
    stamp = request.headers.get("X-Signature-Timestamp", "")
    signature = request.headers.get("X-Signature-Ed25519", "")
    try:
        if abs(time.time() - int(stamp)) > 300:
            abort(401)
        key.verify(stamp.encode("ascii") + body, bytes.fromhex(signature))
    except (ValueError, BadSignatureError):
        abort(401)


def message(reply: Reply) -> dict:
    data = {"content": reply.content, "allowed_mentions": {"parse": []}}
    if reply.private:
        data["flags"] = EPHEMERAL
    return {"type": MESSAGE, "data": data}


def handle_command(payload: dict) -> dict:
    data = payload["data"]
    name = data["name"]
    options = data.get("options", [])
    if payload["type"] == AUTOCOMPLETE:
        current = next(
            (o["value"] for o in options if o.get("focused") and o["name"] == "dice"),
            None,
        )
        choices = (
            suggestions(current) if name == "roll" and isinstance(current, str) else []
        )
        return {
            "type": SUGGESTIONS,
            "data": {"choices": [{"name": s, "value": s} for s in choices]},
        }

    user_id = str(payload["member"]["user"]["id"])
    args = {o["name"]: o["value"] for o in options}
    if not user_id.isdecimal() or len(args) != len(options):
        abort(400)
    # Refuse malformed options instead of silently exposing a private reply.
    for key, value in args.items():
        if key in ("times", "modifier", "ac", "dc"):
            if type(value) is not int or abs(value) > 999:
                abort(400)
        elif key in ("higher_than", "lower_than"):
            if name != "stats" or type(value) is not int:
                abort(400)
        elif key in ("label", "dice", "mode"):
            if not isinstance(value, str):
                abort(400)
        elif key != "private" or type(value) is not bool:
            abort(400)
    if args.get("mode", "normal") not in D20:
        return message(Reply("Choose normal, advantage or disadvantage.", True))
    return message(command_reply(f"<@{user_id}>", name, **args))


@app.get("/")
def status():
    config()
    return {"status": "ready", "endpoint": "/api/discord"}


@app.post("/api/discord")
def discord_interaction():
    key, guild = config()
    raw = request.get_data()
    verify_request(key, raw)
    try:
        payload = json.loads(raw)
    except (ValueError, RecursionError):
        abort(400)
    if not isinstance(payload, dict):
        abort(400)

    kind = payload.get("type")
    if kind == PING:
        return {"type": PONG}
    if kind not in (COMMAND, AUTOCOMPLETE):
        abort(400)
    if payload.get("guild_id") != guild:
        abort(403)
    try:
        return handle_command(payload)
    except (KeyError, TypeError, AttributeError):
        abort(400)
