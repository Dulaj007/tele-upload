"""A small Telegram for the tests. It keeps the messages of every chat and answers the
few methods the bots use.

In the tests it is called directly. `python -m tests.telegram` starts it as a server on
port 8081, so that the whole system can be tried without real bots:

    TELEGRAM_API_URL=http://localhost:8081
    curl localhost:8081/play -d '{"bot": "1", "person": 1000, "text": "/start"}'
"""

from __future__ import annotations

import asyncio
import itertools
import json
import sys
import time
from urllib.parse import parse_qsl

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from telegram import Update
from telegram.request import BaseRequest, RequestData


class Telegram:
    def __init__(self) -> None:
        self.messages: dict[tuple[int, int], dict] = {}
        self.updates: dict[str, list[dict]] = {}
        self.members: set[int] = set()
        self.failures: dict[str, tuple[int, str]] = {}  # method: (status, description)
        self.calls: list[str] = []
        self._ids = itertools.count(100)

    # --- what the bots call ---

    def call(self, bot: str, method: str, data: dict) -> tuple[int, dict]:
        self.calls.append(method)
        if method in self.failures:
            status, description = self.failures[method]
            return status, {"ok": False, "error_code": status, "description": description}
        try:
            result = getattr(self, f"_{method}")(bot, data)
        except KeyError as exc:
            return 400, {
                "ok": False,
                "error_code": 400,
                "description": f"Bad Request: {exc.args[0]}",
            }
        return 200, {"ok": True, "result": result}

    def _getMe(self, bot, data):
        return {"id": int(bot), "is_bot": True, "first_name": "Bot", "username": f"bot_{bot}"}

    def _setMyCommands(self, bot, data):
        return True

    _deleteWebhook = _answerCallbackQuery = _setMyCommands

    def _getUpdates(self, bot, data):
        waiting = self.updates.setdefault(bot, [])
        waiting[:] = [u for u in waiting if u["update_id"] >= int(data.get("offset", 0))]
        return list(waiting)

    def _sendMessage(self, bot, data):
        return self._store(int(data["chat_id"]), {"bot": bot, **data})

    def _copyMessage(self, bot, data):
        source = self.messages.get((int(data["from_chat_id"]), int(data["message_id"])))
        if source is None:
            raise KeyError("message to copy not found")
        copy = {**source, "bot": bot, "text": None, "caption": data.get("caption")}
        return {"message_id": self._store(int(data["chat_id"]), copy)["message_id"]}

    def _deleteMessage(self, bot, data):
        if self.messages.pop((int(data["chat_id"]), int(data["message_id"])), None) is None:
            raise KeyError("message to delete not found")
        return True

    def _getChatMember(self, bot, data):
        person = int(data["user_id"])
        user = {"id": person, "is_bot": False, "first_name": "Someone"}
        return {"status": "member" if person in self.members else "left", "user": user}

    def _store(self, chat: int, message: dict) -> dict:
        number = next(self._ids)
        self.messages[chat, number] = {**message, "message_id": number}
        kind = "channel" if chat < 0 else "private"
        shown = {k: message[k] for k in ("text", "caption") if message.get(k)}
        return {
            "message_id": number,
            "date": int(time.time()),
            "chat": {"id": chat, "type": kind},
            **shown,
        }

    # --- what people do ---

    def write(self, person: int, username: str | None = None, *, ago: int = 0, **content) -> dict:
        """An update for the message a person sends to a bot."""
        number = next(self._ids)
        message = {
            "message_id": number,
            "date": int(time.time()) - ago,
            "chat": {"id": person, "type": "private"},
            "from": self._person(person, username),
            **content,
        }
        text = content.get("text", "")
        if text.startswith("/"):
            command = {"type": "bot_command", "offset": 0, "length": len(text.split()[0])}
            message["entities"] = [command]
        self.messages[person, number] = message
        return {"update_id": number, "message": message}

    def press(self, person: int, label: str, username: str | None = None) -> dict:
        """An update for a button under the newest message that has one with this label."""
        for (chat, number), message in reversed(self.messages.items()):
            for button in self.buttons(message) if chat == person else ():
                if button["text"] == label:
                    shown = {
                        "message_id": number,
                        "date": int(time.time()),
                        "chat": {"id": person, "type": "private"},
                        "text": message.get("text") or "",
                    }
                    query = {
                        "id": str(next(self._ids)),
                        "from": self._person(person, username),
                        "chat_instance": "1",
                        "data": button["callback_data"],
                        "message": shown,
                    }
                    return {"update_id": next(self._ids), "callback_query": query}
        raise LookupError(f"{person} sees no button {label!r}")

    @staticmethod
    def buttons(message: dict) -> list[dict]:
        markup = json.loads(message.get("reply_markup") or '{"inline_keyboard": []}')
        return [button for row in markup["inline_keyboard"] for button in row]

    @staticmethod
    def _person(person: int, username: str | None) -> dict:
        return {"id": person, "is_bot": False, "first_name": "Someone", "username": username}

    def inbox(self, chat: int) -> list[dict]:
        """What bots sent into a chat, oldest first."""
        return [m for (c, _), m in self.messages.items() if c == chat and "bot" in m]


class Line(BaseRequest):
    """Connects a bot to the Telegram above without a network."""

    read_timeout = 5

    def __init__(self, telegram: Telegram) -> None:
        self.telegram = telegram

    async def initialize(self) -> None: ...

    async def shutdown(self) -> None: ...

    async def do_request(
        self, url: str, method: str, request_data: RequestData | None = None, *_, **__
    ):
        await asyncio.sleep(0)  # others get their turn here, as with a real network
        _, bot, name = url.rsplit("/", 2)
        data = request_data.json_parameters if request_data else {}
        status, answer = self.telegram.call(bot.removeprefix("bot").split(":")[0], name, data)
        return status, json.dumps(answer).encode()


class Person:
    """Somebody who chats with one of the bots."""

    def __init__(self, telegram: Telegram, app, number: int, username: str | None = None) -> None:
        self.telegram, self.app, self.id, self.username = telegram, app, number, username

    async def _tell(self, update: dict) -> None:
        await self.app.process_update(Update.de_json(update, self.app.bot))

    async def says(self, text: str, **more) -> None:
        await self._tell(self.telegram.write(self.id, self.username, text=text, **more))

    async def sends(self, name: str = "holiday.zip", unique: str = "u1", size: int = 2048, **more):
        document = {"file_id": "f", "file_unique_id": unique, "file_name": name, "file_size": size}
        await self._tell(self.telegram.write(self.id, self.username, document=document, **more))

    async def presses(self, label: str) -> None:
        await self._tell(self.telegram.press(self.id, label, self.username))

    @property
    def last(self) -> str:
        """The text of the newest message in the chat with the bot."""
        newest = self.telegram.inbox(self.id)[-1]
        return newest.get("text") or newest.get("caption") or ""


def server() -> FastAPI:
    app, telegram = FastAPI(), Telegram()
    app.state.telegram = telegram

    @app.post("/bot{token}/{method}")
    async def api(token: str, method: str, request: Request) -> JSONResponse:
        data = dict(parse_qsl((await request.body()).decode()))
        status, answer = telegram.call(token.split(":")[0], method, data)
        if method == "getUpdates" and not answer.get("result"):
            await asyncio.sleep(0.5)
        return JSONResponse(answer, status)

    @app.post("/play")
    async def play(request: Request) -> dict:
        """{"bot": "1", "person": 1000, "text": "/start"}, or "press": "label", or "document": {}"""
        step = json.loads(await request.body())
        bot, person, name = step.pop("bot"), step.pop("person"), step.pop("username", None)
        if "press" in step:
            update = telegram.press(person, step["press"], name)
        else:
            update = telegram.write(person, name, **step)
        telegram.updates.setdefault(bot, []).append(update)
        return {"ok": True}

    @app.get("/chat/{chat}")
    async def chat(chat: int) -> list[dict]:
        return telegram.inbox(chat)

    return app


if __name__ == "__main__":
    import uvicorn

    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    uvicorn.run(server(), host=host, port=8081, log_level="warning")
