"""
news/world.py
-------------
Big global events in the news (wars, sanctions, trade disputes, central banks,
China's economy, OPEC) and how they reach the IDX: only through the indicators
of macro/indicators.py (oil, gold, coal, the rupiah…), whose stock links are set
there. An event never names IDX stocks directly.

World feeds (BBC, Al Jazeera, CNBC) are kept only for headlines that match one of
these events; Indonesian feeds are tagged too.
"""

import re
from dataclasses import dataclass
from typing import Literal

from macro.schemas import MacroCode
from news.matching import keyword_pattern
from news.schemas import WorldEvent

EVENT_LABELS: dict[WorldEvent, str] = {
    "war": "War and conflict",
    "sanctions": "Sanctions",
    "trade": "Trade disputes and tariffs",
    "central_bank": "Central banks (Fed and others)",
    "china": "China's economy",
    "opec": "OPEC and oil supply",
}

# English and Indonesian; keywords in capitals match only in capitals.
EVENT_KEYWORDS: dict[WorldEvent, tuple[str, ...]] = {
    "war": (
        "war", "airstrike", "airstrikes", "air strike", "missile", "missiles", "invasion",
        "ceasefire", "troops", "military strike", "strikes on", "strike on", "attack on",
        "attacks on", "bombing", "shelling", "perang", "serangan udara", "rudal",
        "gencatan senjata", "konflik bersenjata", "invasi",
    ),
    "sanctions": (
        "sanctions", "sanctioned", "embargo", "export controls", "sanksi ekonomi", "sanksi AS",
        "sanksi Barat", "embargo minyak",
    ),
    "trade": (
        "tariff", "tariffs", "trade war", "trade deal", "trade talks", "trade dispute",
        "import duties", "perang dagang", "tarif impor", "tarif Trump", "kesepakatan dagang",
    ),
    "central_bank": (
        "Federal Reserve", "the Fed", "Fed rate", "Fed cuts", "Fed hikes", "Powell", "FOMC",
        "ECB", "BOJ", "PBOC", "Bank of Japan", "European Central Bank", "rate cut", "rate hike",
        "suku bunga The Fed", "bank sentral AS",
    ),
    "china": (
        "China's economy", "Chinese economy", "China GDP", "China's GDP", "China stimulus",
        "Beijing stimulus", "China's exports", "China's imports", "yuan", "ekonomi China",
        "ekonomi Tiongkok", "stimulus China", "PDB China", "permintaan China",
    ),
    "opec": (
        "OPEC", "OPEC+", "oil output", "output cut", "production cut", "Strait of Hormuz",
        "Hormuz", "crude supply", "pemangkasan produksi minyak", "produksi minyak OPEC",
    ),
}
_PATTERNS: dict[WorldEvent, list[re.Pattern[str]]] = {
    k: [keyword_pattern(w) for w in words] for k, words in EVENT_KEYWORDS.items()
}
# A trade or price "war" isn't a war.
_NOT_WAR = re.compile(
    r"\b(?:trade|price|currency|tariff)\s+wars?\b|\bperang\s+(?:dagang|harga|tarif)\b",
    re.IGNORECASE,
)


def events_of(text: str) -> list[WorldEvent]:
    """The big events `text` (title, then summary lines) reports, in EVENT_KEYWORDS
    order. War words count only in the title: summaries mention "war" or "troops"
    in passing (gangs, cyber attacks, an economist's metaphor)."""
    out: list[WorldEvent] = []
    title = text.split("\n", 1)[0]
    for kind, patterns in _PATTERNS.items():
        body = _NOT_WAR.sub(" ", title) if kind == "war" else text
        if any(p.search(body) for p in patterns):
            out.append(kind)
    return out


Direction = Literal["up", "down", "either"]


@dataclass(frozen=True)
class Reach:
    """How an event usually moves one indicator."""

    code: MacroCode
    usually: Direction
    why: str


REACH: dict[WorldEvent, list[Reach]] = {
    "war": [
        Reach("oil", "up", "Fear for supply from oil regions."),
        Reach("gold", "up", "Investors buy gold as a safe haven."),
        Reach("usd_idr", "up", "Money flees to the dollar; the rupiah weakens."),
    ],
    "sanctions": [
        Reach("oil", "up", "Sanctioned supply (Russia, Iran) tightens the market."),
        Reach("coal", "up", "Buyers replace sanctioned coal."),
        Reach("nickel", "up", "Russian nickel is a large share of supply."),
    ],
    "trade": [
        Reach("usd_idr", "up", "Less trade and risk-off pressure on the rupiah."),
        Reach("copper", "down", "Less trade, less industrial demand."),
        Reach("cpo", "down", "China and India may buy less."),
    ],
    "central_bank": [
        Reach("usd_idr", "either", "A higher US rate lifts the dollar; a cut helps the rupiah."),
        Reach("gold", "either", "Gold tends to fall when rates rise and rise when they're cut."),
        Reach("bi_rate", "either", "BI often follows to defend the rupiah."),
    ],
    "china": [
        Reach("coal", "either", "China is the largest coal buyer."),
        Reach("nickel", "either", "China's steel and batteries drive nickel demand."),
        Reach("copper", "either", "China uses about half the world's copper."),
        Reach("cpo", "either", "China is a large palm-oil buyer."),
    ],
    "opec": [
        Reach("oil", "either", "Output cuts raise the price; more supply lowers it."),
    ],
}
