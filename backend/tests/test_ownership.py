"""Every route that takes an id refuses another user's id, and ids are random.

Bob (an ordinary user) tries each id route with Alice's ids: user-owned routes
answer 404 (as for an id that doesn't exist), admin routes 403. Alice's rows are
unchanged afterwards. A new route with an id path parameter fails
`test_every_id_route_is_covered` until it gets a case here."""

import re
from datetime import date

from httpx import AsyncClient

from assistant import chats
from database import AsyncSessionLocal
from main import app
from tests.conftest import make_user, signed_in

UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")

# (method, path) -> (id kind, status for another user)
CASES: dict[tuple[str, str], tuple[str, int]] = {
    ("GET", "/api/assistant/chats/{chat_id}"): ("chat", 404),
    ("DELETE", "/api/assistant/chats/{chat_id}"): ("chat", 404),
    ("POST", "/api/alerts/{alert_id}/toggle"): ("alert", 404),
    ("DELETE", "/api/alerts/{alert_id}"): ("alert", 404),
    ("DELETE", "/api/auth/sessions/{session_id}"): ("session", 404),
    ("DELETE", "/api/portfolio/transactions/{tx_id}"): ("tx", 404),
    ("DELETE", "/api/portfolio/cash/{movement_id}"): ("cash", 404),
    ("PATCH", "/api/admin/users/{user_id}"): ("user", 403),
    ("DELETE", "/api/admin/users/{user_id}"): ("user", 403),
    ("POST", "/api/admin/users/{user_id}/reset-link"): ("user", 403),
    ("POST", "/api/admin/users/{user_id}/reset-2fa"): ("user", 403),
    ("DELETE", "/api/admin/invites/{invite_id}"): ("invite", 403),
}
# Shared, not user-owned: any signed-in user may use any id.
PUBLIC = {("POST", "/api/news/{article_id}/explain")}


def _id_routes() -> set[tuple[str, str]]:
    out: set[tuple[str, str]] = set()
    for path, ops in app.openapi()["paths"].items():
        for method, op in ops.items():
            if any(p["in"] == "path" and p["name"].endswith("_id")
                   for p in op.get("parameters", [])):
                out.add((method.upper(), path))
    return out


def test_every_id_route_is_covered():
    assert _id_routes() == set(CASES) | PUBLIC


async def _alices_things(alice: AsyncClient, admin: AsyncClient, alice_id: str) -> dict[str, str]:
    alert = (await alice.post("/api/alerts", json={
        "ticker": "BBCA", "type": "price_above", "threshold": 9000})).json()["id"]
    tx = (await alice.post("/api/portfolio/transactions", json={
        "ticker": "BBCA", "side": "buy", "quantity": 100, "price": 9000.0, "fees": 0.0,
        "trade_date": date(2026, 6, 1).isoformat()})).json()["id"]
    cash = (await alice.post("/api/portfolio/cash", json={
        "kind": "deposit", "amount": 1_000_000, "day": "2026-06-01"})).json()["id"]
    async with AsyncSessionLocal() as s:
        chat = await chats.save_exchange(s, alice_id, None, "What is BBCA?", "A bank.", [])
    (session,) = [x["id"] for x in (await alice.get("/api/auth/sessions")).json()]
    await admin.post("/api/admin/invites", json={"email": "carol@example.com"})
    (invite,) = [i["id"] for i in (await admin.get("/api/admin/invites")).json()]
    return {"alert": alert, "tx": tx, "cash": cash, "chat": chat, "session": session,
            "invite": invite, "user": alice_id}


async def test_other_users_ids_are_refused(client):
    alice_id = await make_user("alice@example.com")
    await make_user("bob@example.com")
    async with await signed_in("alice@example.com") as alice, \
            await signed_in("bob@example.com") as bob:
        ids = await _alices_things(alice, client, alice_id)
        # UUIDv7s, not counters.
        assert all(UUID.match(v) for v in ids.values()), ids
        me = (await alice.get("/api/auth/me")).json()
        assert me["id"] == ids["user"]

        for (method, path), (kind, expected) in CASES.items():
            url = re.sub(r"\{\w+\}", ids[kind], path)
            r = await bob.request(method, url, json={"role": "admin"}
                                  if method == "PATCH" else None)
            assert r.status_code == expected, (method, path, r.status_code)

        # Alice's things are untouched, and her session still works.
        assert (await alice.get("/api/auth/me")).status_code == 200
        assert [a["active"] for a in (await alice.get("/api/alerts")).json()] == [True]
        assert len((await alice.get("/api/portfolio/transactions")).json()) == 1
        assert len((await alice.get("/api/portfolio/cash")).json()["movements"]) == 1
        assert (await alice.get(f"/api/assistant/chats/{ids['chat']}")).status_code == 200
        assert len((await client.get("/api/admin/invites")).json()) == 1
        # Her own ids work for her.
        assert (await alice.post(f"/api/alerts/{ids['alert']}/toggle")).json()["active"] is False
        assert (await alice.delete(f"/api/portfolio/cash/{ids['cash']}")).status_code == 204


async def test_counter_ids_find_nothing(client):
    await make_user("alice@example.com")
    async with await signed_in("alice@example.com") as alice:
        await alice.post("/api/alerts", json={
            "ticker": "BBCA", "type": "price_above", "threshold": 9000})
        assert (await alice.delete("/api/alerts/1")).status_code == 404
        assert len((await alice.get("/api/alerts")).json()) == 1
    for n in (1, 2):
        assert (await client.patch(f"/api/admin/users/{n}",
                                   json={"is_active": False})).status_code == 404
