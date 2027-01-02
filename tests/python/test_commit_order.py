"""A reply must not leave before its changes are saved, or the caller's next request cannot see them."""
import asyncio
import json

from sqlalchemy.orm import Session

from app.api import app


def order_of(monkeypatch, path: str, body: dict) -> list[str]:
    seen: list[str] = []
    real = Session.commit

    def commit(self):
        seen.append("saved")
        real(self)

    monkeypatch.setattr(Session, "commit", commit)
    payload = json.dumps(body).encode()

    async def receive():
        return {"type": "http.request", "body": payload, "more_body": False}

    async def send(message):
        if message["type"] == "http.response.start":
            seen.append(f"replied {message['status']}")

    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http",
             "path": path, "raw_path": path.encode(), "query_string": b"", "root_path": "",
             "headers": [(b"content-type", b"application/json")], "client": ("127.0.0.1", 50000), "server": ("127.0.0.1", 8000)}
    asyncio.run(app(scope, receive, send))
    return seen


def test_a_new_sign_in_is_saved_before_it_is_handed_out(client, monkeypatch):
    buyer = next(u for u in client.get("/api/auth/users").json() if u["role"] == "buyer")
    assert order_of(monkeypatch, "/api/auth/login", {"user_id": buyer["id"]}) == ["saved", "replied 200"]
