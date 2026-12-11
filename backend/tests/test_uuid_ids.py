"""UUIDv7 ids: random but time-ordered. Some code breaks ties by id (trades on the
same day, chat messages, news published together), which relies on ids sorting in
the order rows were made, in Python and in the database (PostgreSQL compares text
with its collation, not byte by byte)."""

import random
import re
from datetime import UTC, date, datetime

from sqlalchemy import select

from accounts.models import LoginFailure
from assistant import chats
from database import AsyncSessionLocal
from db.columns import new_id
from tests.conftest import make_user, signed_in

UUID7 = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
DAY = date(2026, 6, 1).isoformat()


def test_new_ids_are_uuid7_unique_and_ordered():
    ids = [new_id() for _ in range(20_000)]
    assert all(UUID7.match(i) for i in ids[:100])
    assert len(set(ids)) == len(ids)
    assert ids == sorted(ids)


async def test_the_database_sorts_ids_in_creation_order(client):
    ids = [new_id() for _ in range(300)]
    shuffled = ids[:]
    random.shuffle(shuffled)
    at = datetime(2026, 6, 1, tzinfo=UTC)
    async with AsyncSessionLocal() as s:
        s.add_all(LoginFailure(id=i, key="ip:test", at=at) for i in shuffled)
        await s.commit()
        got = list((await s.execute(
            select(LoginFailure.id).where(LoginFailure.key == "ip:test")
            .order_by(LoginFailure.id))).scalars())
    assert got == ids


async def test_same_day_trades_apply_in_the_order_recorded(client):
    await make_user("alice@example.com")
    async with await signed_in("alice@example.com") as alice:
        for side, price in [("buy", 1000.0), ("sell", 3000.0), ("buy", 2000.0)]:
            r = await alice.post("/api/portfolio/transactions", json={
                "ticker": "BBCA", "side": side, "quantity": 100, "price": price,
                "fees": 0.0, "trade_date": DAY})
            assert r.status_code in (200, 201), r.text
        txs = (await alice.get("/api/portfolio/transactions")).json()
        # Newest first: the second buy, the sell, the first buy.
        assert [(t["side"], t["price"]) for t in txs] == [
            ("buy", 2000.0), ("sell", 3000.0), ("buy", 1000.0)]
        (holding,) = (await alice.get("/api/portfolio")).json()["holdings"]
        # Bought at 1000, sold everything, bought again at 2000: cost is 2000.
        # (In the wrong order, buy-buy-sell, it would be the 1500 average.)
        assert holding["quantity"] == 100
        assert holding["avg_cost"] == 2000.0


async def test_chat_messages_keep_their_order(client):
    alice_id = await make_user("alice@example.com")
    async with AsyncSessionLocal() as s:
        chat = await chats.save_exchange(s, alice_id, None, "q0", "a0", [])
        for n in range(1, 25):
            await chats.save_exchange(s, alice_id, chat, f"q{n}", f"a{n}", [])
    async with await signed_in("alice@example.com") as alice:
        body = (await alice.get(f"/api/assistant/chats/{chat}")).json()
    assert [m["content"] for m in body["messages"]] == [
        x for n in range(25) for x in (f"q{n}", f"a{n}")]
    assert UUID7.match(chat)
