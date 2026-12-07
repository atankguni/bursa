"""
news/policy.py
--------------
Government policy and regulation in the news: what kind of policy a headline
reports (export rules, tax, subsidy, royalty…) and which parts of the market it
touches (themes: coal, banks, property…), each theme a fixed group of stocks.

Keyword rules, like news/matching.py; the stock groups reuse the macro links'
lists (macro/indicators.py), set in code and never guessed by the AI.
"""

import re
from dataclasses import dataclass

from macro.indicators import BANKS, COAL, COPPER, NICKEL, OIL_AND_GAS, PLANTATIONS, TIN
from news.matching import keyword_pattern
from news.schemas import PolicyKind

KIND_LABELS: dict[PolicyKind, str] = {
    "export": "Export rules",
    "tax": "Tax and excise",
    "subsidy": "Subsidies and incentives",
    "royalty": "Royalties and DMO",
    "trade": "Import rules and tariffs",
    "price": "Price controls",
    "permit": "Permits and quotas",
    "market_rule": "OJK / IDX rules",
}

# Indonesian and English; keywords in capitals match only in capitals.
KIND_KEYWORDS: dict[PolicyKind, tuple[str, ...]] = {
    "export": (
        "larangan ekspor", "larang ekspor", "pelarangan ekspor", "ekspor dilarang",
        "bea keluar", "hilirisasi", "DHE", "devisa hasil ekspor", "kuota ekspor",
        "export ban", "export duty",
    ),
    # Tax *policy*: a plain "pajak" also matches news that only mentions tax revenue.
    "tax": (
        "tarif pajak", "PPN", "PPh", "PPnBM", "cukai", "insentif pajak", "aturan pajak",
        "pajak baru", "kenaikan pajak", "pajak karbon", "pajak ekspor", "pembebasan pajak",
        "bebaskan pajak", "tax holiday", "tax allowance", "tax amnesty", "tax cut",
    ),
    "subsidy": (
        "subsidi", "insentif", "stimulus", "bansos", "BLT", "PPN DTP", "diskon tarif listrik",
        "makan bergizi gratis", "subsidy", "incentive",
    ),
    "royalty": (
        "royalti", "DMO", "domestic market obligation", "HBA", "HPM", "harga patokan",
        "PNBP", "royalty",
    ),
    "trade": (
        "bea masuk", "tarif impor", "kuota impor", "larangan impor", "pembatasan impor",
        "safeguard", "antidumping", "anti-dumping", "TKDN", "import duty",
    ),
    "price": (
        "HET", "harga eceran tertinggi", "harga acuan", "HPP", "tarif listrik", "harga BBM",
        "harga Pertalite", "HGBT", "price cap",
    ),
    "permit": (
        "RKAB", "IUP", "IUPK", "izin usaha", "pencabutan izin", "moratorium",
        "kuota produksi", "konsesi",
    ),
    "market_rule": (
        "POJK", "SEOJK", "aturan OJK", "peraturan OJK", "OJK terbitkan", "OJK ubah",
        "aturan BEI", "peraturan bursa", "BEI ubah", "free float", "short selling",
        "auto rejection", "auto reject", "papan pemantauan khusus", "full call auction",
    ),
}

_KIND_PATTERNS: dict[PolicyKind, list[re.Pattern[str]]] = {
    k: [keyword_pattern(w) for w in words] for k, words in KIND_KEYWORDS.items()
}


def kinds_of(text: str) -> list[PolicyKind]:
    """The kinds of policy `text` reports, in KIND_KEYWORDS order."""
    return [k for k, ps in _KIND_PATTERNS.items() if any(p.search(text) for p in ps)]


@dataclass(frozen=True)
class Theme:
    """A part of the market news can touch, and the stocks in it."""

    code: str
    label: str
    keywords: tuple[str, ...]
    industries: tuple[str, ...] = ()
    sectors: tuple[str, ...] = ()
    tickers: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()

    def has(self, ticker: str, sector: str | None, industry: str | None) -> bool:
        if ticker in self.exclude:
            return False
        return (ticker in self.tickers or (industry is not None and industry in self.industries)
                or (sector is not None and sector in self.sectors))


THEMES: list[Theme] = [
    Theme("coal", "Coal", ("batu bara", "batubara", "coal", "HBA"),
          industries=COAL, tickers=("UNTR",)),
    Theme("nickel", "Nickel", ("nikel", "nickel", "feronikel", "NPI"),
          tickers=NICKEL),
    Theme("minerals", "Gold, tin, copper, bauxite",
          ("emas", "timah", "tembaga", "bauksit", "konsentrat", "Freeport", "minerba"),
          industries=("Gold", "Aluminum"), tickers=(*TIN, *COPPER, "BRMS")),
    Theme("palm_oil", "Palm oil", ("sawit", "CPO", "biodiesel", "B40", "B50", "palm oil"),
          tickers=PLANTATIONS),
    Theme("oil_gas", "Oil, gas and fuel",
          ("migas", "BBM", "Pertalite", "solar subsidi", "LPG", "gas bumi", "HGBT", "SKK Migas",
           "hulu migas", "avtur"),
          industries=(*OIL_AND_GAS, "Utilities - Regulated Gas")),
    Theme("power", "Electricity and renewables",
          ("listrik", "PLN", "pembangkit", "PLTU", "energi terbarukan", "EBT", "panas bumi"),
          sectors=("Utilities",)),
    Theme("banks", "Banks and lending",
          ("perbankan", "kredit", "KUR", "LPS", "GWM", "giro wajib minimum", "bank"),
          industries=(*BANKS, "Credit Services")),
    Theme("capital_market", "Stock market rules",
          ("pasar modal", "free float", "short selling", "POJK", "auto rejection",
           "papan pemantauan khusus"),
          industries=("Capital Markets", "Financial Data & Stock Exchanges")),
    Theme("property", "Property and housing",
          ("properti", "perumahan", "KPR", "rumah subsidi", "3 juta rumah", "rusun"),
          industries=("Real Estate - Development", "Real Estate - Diversified")),
    Theme("construction", "Construction and infrastructure",
          ("infrastruktur", "jalan tol", "PSN", "proyek strategis nasional", "BUMN Karya",
           "konstruksi", "semen"),
          industries=("Engineering & Construction", "Infrastructure Operations",
                      "Building Materials")),
    Theme("autos", "Cars and motorbikes",
          ("otomotif", "mobil", "sepeda motor", "kendaraan listrik", "mobil listrik", "PPnBM"),
          industries=("Auto Manufacturers", "Auto Parts", "Auto & Truck Dealerships"),
          tickers=("ASII",)),
    Theme("tobacco", "Tobacco", ("rokok", "tembakau", "cukai hasil tembakau", "CHT"),
          industries=("Tobacco",)),
    Theme("food", "Food and groceries",
          ("pangan", "sembako", "beras", "gula", "gandum", "minyak goreng", "Bulog",
           "makan bergizi gratis", "MBG", "HET"),
          industries=("Packaged Foods", "Farm Products", "Food Distribution", "Grocery Stores",
                      "Confectioners"),
          exclude=PLANTATIONS),
    Theme("retail", "Retail and spending",
          ("ritel", "daya beli", "belanja masyarakat", "konsumsi rumah tangga"),
          industries=("Department Stores", "Specialty Retail", "Apparel Retail",
                      "Home Improvement Retail", "Internet Retail", "Grocery Stores")),
    Theme("telecom", "Telecoms and internet",
          ("telekomunikasi", "operator seluler", "spektrum", "frekuensi", "5G", "Komdigi"),
          industries=("Telecom Services",)),
    Theme("health", "Healthcare and drugs",
          ("BPJS", "farmasi", "obat", "rumah sakit", "kesehatan"), sectors=("Healthcare",)),
    Theme("transport", "Airlines and shipping",
          ("penerbangan", "maskapai", "tiket pesawat", "pelayaran", "angkutan laut", "avtur"),
          industries=("Airlines", "Marine Shipping", "Airports & Air Services")),
]
BY_THEME: dict[str, Theme] = {t.code: t for t in THEMES}

_THEME_PATTERNS = {t.code: [keyword_pattern(w) for w in t.keywords] for t in THEMES}


def themes_of(text: str) -> list[str]:
    """The themes `text` touches, in THEMES order."""
    return [code for code, ps in _THEME_PATTERNS.items() if any(p.search(text) for p in ps)]


def themes_for(ticker: str, sector: str | None, industry: str | None) -> list[str]:
    """The themes a stock belongs to."""
    return [t.code for t in THEMES if t.has(ticker, sector, industry)]


def is_theme(value: str) -> bool:
    return value in BY_THEME
