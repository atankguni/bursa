"""
news/matching.py
----------------
Which stocks and topics a headline is about. Pure rules, kept apart from the
database and the network so they can be tested on their own.

Stocks
    - an IDX code written in capitals ("BBCA", "saham ANTM"). Codes that are
      also ordinary words (BANK, EMAS, GOOD…) count only with context: after
      "saham" / "emiten" / "kode", or in brackets "(EMAS)";
    - a company's name ("Bank Central Asia"), without "PT", "Tbk" or
      "(Persero)", when it is at least two words long;
    - a short name the news uses (ALIASES: "BRI", "Telkom", "Antam").

Topics
    keyword lists per topic, in Indonesian and English. A keyword in capitals
    (RUPS, HMETD, OJK) must appear in capitals; others ignore case.
"""

import re
from collections.abc import Iterable, Mapping

# Codes that are ordinary Indonesian or English words: need context to count.
WORD_CODES: frozenset[str] = frozenset({
    # English
    "BANK", "BIKE", "BIRD", "BOAT", "CARE", "CASH", "CITY", "DATA", "FAST", "FIRE", "GOOD",
    "HOME", "HOPE", "KING", "LAND", "LIFE", "MAIN", "NEWS", "PALM", "RICH", "ROCK", "SAME",
    "SURE", "TECH", "TRUE", "WIFI", "ZONE", "BEST",
    # Indonesian
    "AGAR", "AKSI", "ASRI", "AYAM", "BAIK", "BAJA", "BATA", "BELI", "BOGA", "BOLA", "BUAH",
    "BUMI", "CUAN", "DAYA", "DEWA", "EMAS", "ENAK", "GULA", "INDO", "JAYA", "KAYU", "KOPI",
    "KOTA", "LABA", "MEGA", "NASI", "NUSA", "PADI", "POLA", "PURA", "PURI", "RAJA", "RODA",
    "ROTI", "SOLA", "TAMA", "TIRA", "TOBA",
})

# What the news calls a company, when that isn't its code or full name. Short forms
# in capitals must appear in capitals. Used only when the code is listed.
ALIASES: dict[str, str] = {
    "BRI": "BBRI", "BNI": "BBNI", "BCA": "BBCA", "BTN": "BBTN", "BSI": "BRIS", "PGN": "PGAS",
    "Telkom": "TLKM", "Antam": "ANTM", "Indosat": "ISAT", "Kalbe": "KLBF", "Medco": "MEDC",
    "Unilever": "UNVR", "Sampoerna": "HMSP", "Bukalapak": "BUKA", "Mayora": "MYOR",
    "Indofood": "INDF", "Chandra Asri": "TPIA", "Amman Mineral": "AMMN",
    "Merdeka Copper": "MDKA", "PT Timah": "TINS", "Waskita": "WSKT", "Wijaya Karya": "WIKA",
    "Pertamina Geothermal": "PGEO", "XLSmart": "EXCL", "GoTo": "GOTO", "Bank Jago": "ARTO",
    "Bukit Asam": "PTBA", "Vale Indonesia": "INCO", "United Tractors": "UNTR",
}

_CODE = re.compile(r"\b[A-Z]{4}\b")
_CONTEXT = re.compile(r"(?:\b(?i:saham|emiten|kode|stock)\s+([A-Z]{4})\b)|\(([A-Z]{4})\)")

TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "results": (
        "laba bersih", "laba", "rugi bersih", "merugi", "laporan keuangan", "kinerja keuangan",
        "pendapatan", "penjualan bersih", "net profit", "earnings", "revenue", "kuartal",
        "semester i", "kinerja kuartal",
    ),
    "dividend": ("dividen", "dividend", "cum date", "cum dividen"),
    "rights_issue": (
        "rights issue", "HMETD", "PMHMETD", "PMTHMETD", "penawaran umum terbatas",
        "private placement", "penambahan modal",
    ),
    "buyback": ("buyback", "buy back", "pembelian kembali saham"),
    "suspension": (
        "suspensi", "suspend", "disuspensi", "gembok", "unusual market activity", "UMA",
        "pemantauan khusus", "full call auction", "papan pemantauan",
    ),
    "corporate_action": (
        "stock split", "pemecahan saham", "reverse stock split", "akuisisi", "mengakuisisi",
        "merger", "tender offer", "penawaran tender", "IPO", "penawaran umum perdana",
        "delisting", "go private", "divestasi", "aksi korporasi",
    ),
    "agm": ("RUPS", "RUPST", "RUPSLB", "rapat umum pemegang saham"),
    "policy": (
        "kebijakan", "regulasi", "peraturan", "pemerintah", "OJK", "kementerian", "menteri",
        "Kemenkeu", "ESDM", "larangan ekspor", "hilirisasi", "subsidi", "royalti", "pajak",
        "cukai", "bea keluar", "Perpres", "PMK", "undang-undang", "DPR", "DHE",
    ),
    "macro": (
        "inflasi", "BI rate", "suku bunga", "Bank Indonesia", "rupiah", "pertumbuhan ekonomi",
        "PDB", "neraca perdagangan", "cadangan devisa", "deflasi", "The Fed", "yield SBN",
    ),
    "commodity": (
        "batu bara", "batubara", "nikel", "CPO", "sawit", "minyak mentah", "harga minyak",
        "emas", "timah", "tembaga", "bauksit", "gas alam", "komoditas", "coal", "nickel",
        "crude oil",
    ),
    "global": (
        "perang", "war", "sanksi ekonomi", "sanksi AS", "embargo", "sanctions", "geopolitik",
        "tarif impor", "trade war",
        "perang dagang", "Timur Tengah", "Rusia", "Ukraina", "Israel", "Iran", "China",
        "Tiongkok", "Amerika Serikat", "Trump", "Wall Street",
    ),
}


def keyword_pattern(keyword: str) -> re.Pattern[str]:
    """A whole-word match; keywords in capitals match only in capitals."""
    flags = 0 if keyword.isupper() else re.IGNORECASE
    return re.compile(rf"(?<![\w-]){re.escape(keyword)}(?![\w-])", flags)


_TOPIC_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    topic: [keyword_pattern(k) for k in words] for topic, words in TOPIC_KEYWORDS.items()
}


def topics_of(text: str) -> list[str]:
    """The topics `text` is about, in TOPIC_KEYWORDS order."""
    return [t for t, patterns in _TOPIC_PATTERNS.items() if any(p.search(text) for p in patterns)]


_NAME_NOISE = re.compile(r"\b(?:PT|Tbk|Persero)\b\.?|[().,]", re.I)


def clean_name(name: str) -> str:
    """'PT Bank Central Asia Tbk.' -> 'Bank Central Asia'."""
    return " ".join(_NAME_NOISE.sub(" ", name).split())


class StockMatcher:
    """Finds the stocks a text mentions; build once per sync from the stock list."""

    def __init__(self, names: Mapping[str, str]) -> None:
        self.codes = frozenset(names)
        patterns: list[tuple[str, re.Pattern[str]]] = []
        for code, name in names.items():
            core = clean_name(name)
            if len(core.split()) >= 2 and len(core) >= 8:
                patterns.append((code, re.compile(rf"\b{re.escape(core)}\b", re.I)))
        for alias, code in ALIASES.items():
            if code in self.codes:
                patterns.append((code, keyword_pattern(alias)))
        self._names = patterns

    def tickers(self, text: str) -> list[str]:
        found: set[str] = set()
        for code in _CODE.findall(text):
            if code in self.codes and code not in WORD_CODES:
                found.add(code)
        for m in _CONTEXT.finditer(text):
            code = m.group(1) or m.group(2) or ""
            if code in self.codes:
                found.add(code)
        for code, pattern in self._names:
            if pattern.search(text):
                found.add(code)
        return sorted(found)


def join_topics(topics: Iterable[str]) -> str:
    """Stored form: ',results,dividend,' (',' when none)."""
    return "," + "".join(f"{t}," for t in topics)


def split_topics(stored: str) -> list[str]:
    return [t for t in stored.split(",") if t]
