"""Policy alerts: a new policy headline about a stock's part of the market (or
naming it) alerts once per user and headline, listing every stock it touches."""

from datetime import timedelta

from sqlalchemy import select

from alerts.models import Alert
from alerts.service import record_policy_alerts
from clock import utcnow
from database import AsyncSessionLocal
from market.models import StockProfile
from news import sync
from tests.conftest import make_user, signed_in
from tests.test_news import _h, _watch


async def _profiles() -> None:
    async with AsyncSessionLocal() as s:
        s.add_all([StockProfile(ticker="ADRO", sector="Energy", industry="Thermal Coal"),
                   StockProfile(ticker="PTBA", sector="Energy", industry="Thermal Coal"),
                   StockProfile(ticker="BBCA", sector="Financial Services",
                                industry="Banks - Regional")])
        await s.commit()


async def test_policy_for_mine(client):
    for t in ("ADRO", "PTBA", "BBCA"):
        await _watch(client.user_id, t)
    r = (await client.post("/api/alerts/policy-for-mine")).json()
    assert r == {"created": ["ADRO", "BBCA", "PTBA"], "already": 0}
    assert (await client.post("/api/alerts/policy-for-mine")).json() == {
        "created": [], "already": 3}
    # A single one, any threshold ignored.
    one = (await client.post("/api/alerts", json={
        "ticker": "TLKM", "type": "policy_news", "threshold": 5})).json()
    assert one["type"] == "policy_news" and one["threshold"] is None


async def test_policy_alerts(client):
    await _profiles()
    for t in ("ADRO", "PTBA", "BBCA"):
        await _watch(client.user_id, t)
    await client.post("/api/alerts/policy-for-mine")
    # Another user only follows BBCA.
    await make_user("bob@example.com")
    async with await signed_in("bob@example.com") as bob:
        await bob.post("/api/alerts", json={"ticker": "BBCA", "type": "policy_news"})

    started = utcnow()
    await sync.store([
        _h("https://p/1", "Pemerintah tetapkan harga DMO batu bara baru"),
        _h("https://p/2", "Harga batu bara naik 3%"),  # coal, but not policy
        _h("https://p/3", "OJK terbitkan POJK baru soal free float"),  # no stock of theirs
        _h("https://p/4", "Royalti batu bara naik", hours_ago=24 * 5),  # too old
        _h("https://p/5", "BBCA kena aturan baru OJK soal POJK kredit"),  # names BBCA
    ])
    n = await record_policy_alerts(stored_since=started,
                                   published_since=utcnow() - timedelta(days=2))
    assert n == 3  # two headlines for the first user, one for bob
    msgs = sorted(e["message"] for e in (await client.get("/api/alerts/events")).json())
    assert msgs == [
        "Policy for ADRO, PTBA (coal): Pemerintah tetapkan harga DMO batu bara baru",
        "Policy for BBCA (banks and lending, stock market rules): "
        "BBCA kena aturan baru OJK soal POJK kredit",
    ]
    async with AsyncSessionLocal() as s:
        fired = set((await s.execute(
            select(Alert.ticker).where(Alert.last_triggered_at.is_not(None),
                                       Alert.user_id == client.user_id))).scalars())
    assert fired == {"ADRO", "PTBA", "BBCA"}
    # Already stored headlines don't alert again on the next fetch.
    assert await record_policy_alerts(stored_since=utcnow(),
                                      published_since=utcnow() - timedelta(days=2)) == 0


async def test_policy_alerts_capped_per_fetch(client):
    await _profiles()
    await _watch(client.user_id, "ADRO")
    await client.post("/api/alerts/policy-for-mine")
    started = utcnow()
    await sync.store([_h(f"https://p/{i}", title, hours_ago=i) for i, title in enumerate((
        "Pemerintah tetapkan harga DMO batu bara baru", "ESDM pangkas kuota RKAB batu bara 2027",
        "Kemenkeu naikkan bea keluar batu bara", "Royalti batu bara naik mulai Januari"), 1)])
    assert await record_policy_alerts(stored_since=started,
                                      published_since=utcnow() - timedelta(days=2)) == 3
    newest = (await client.get("/api/alerts/events")).json()
    assert len(newest) == 3 and all(e["ticker"] == "ADRO" for e in newest)
