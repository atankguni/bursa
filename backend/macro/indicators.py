"""
macro/indicators.py
-------------------
The indicators Bursa follows, and which stocks each one moves.

The links are set here, from how the businesses earn and spend, never guessed
by the AI. `sign` 1: the stocks tend to gain when the indicator rises; -1: to
lose. For one stock and one indicator, links naming the stock beat links by
industry, which beat links by sector (a plantation filed under "Packaged Foods"
is an exporter, not a food importer).
"""

from dataclasses import dataclass

from macro.schemas import ChangeKind, Frequency, MacroCode, Sign, SourceKind


@dataclass(frozen=True)
class Indicator:
    code: MacroCode
    name: str
    local_name: str  # what Indonesian news calls it
    unit: str
    frequency: Frequency
    source: SourceKind
    symbol: str  # Yahoo symbol, or the World Bank column; "" when entered by hand
    change_kind: ChangeKind = "pct"
    note: str = ""
    source_url: str = ""


_BI = "https://www.bi.go.id/en/statistik/indikator/"

INDICATORS: list[Indicator] = [
    Indicator("coal", "Coal (Newcastle)", "Batubara", "USD/t", "monthly", "worldbank",
              "Coal, Australian", note="Monthly average"),
    Indicator("nickel", "Nickel (LME)", "Nikel", "USD/t", "monthly", "worldbank", "Nickel",
              note="Monthly average"),
    Indicator("tin", "Tin (LME)", "Timah", "USD/t", "monthly", "worldbank", "Tin",
              note="Monthly average"),
    Indicator("cpo", "Palm oil (CPO)", "Minyak sawit", "USD/t", "daily", "yahoo", "CPO=F"),
    Indicator("oil", "Oil (Brent)", "Minyak mentah", "USD/bbl", "daily", "yahoo", "BZ=F"),
    Indicator("gold", "Gold", "Emas", "USD/oz", "daily", "yahoo", "GC=F"),
    Indicator("copper", "Copper", "Tembaga", "USD/lb", "daily", "yahoo", "HG=F"),
    Indicator("usd_idr", "USD/IDR", "Kurs rupiah", "IDR", "daily", "yahoo", "IDR=X",
              note="Up = a weaker rupiah"),
    Indicator("bi_rate", "BI-Rate", "Suku bunga acuan BI", "%", "event", "manual", "",
              change_kind="points", source_url=_BI + "bi-rate.aspx"),
    Indicator("inflation", "Inflation (YoY)", "Inflasi", "%", "monthly", "manual", "",
              change_kind="points", source_url=_BI + "data-inflasi.aspx"),
]
BY_CODE: dict[MacroCode, Indicator] = {i.code: i for i in INDICATORS}

SOURCES: dict[SourceKind, tuple[str, str]] = {
    "yahoo": ("Yahoo Finance", "https://finance.yahoo.com"),
    "worldbank": ("World Bank (Pink Sheet)",
                  "https://www.worldbank.org/en/research/commodity-markets"),
    "manual": ("Bank Indonesia, entered by an admin", _BI + "bi-rate.aspx"),
}


def source_of(ind: Indicator) -> tuple[str, str]:
    name, url = SOURCES[ind.source]
    return name, ind.source_url or url


@dataclass(frozen=True)
class Link:
    code: MacroCode
    sign: Sign
    label: str
    why: str
    industries: tuple[str, ...] = ()
    sectors: tuple[str, ...] = ()
    tickers: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()


COAL = ("Thermal Coal", "Coking Coal")
OIL_AND_GAS = (
    "Oil & Gas E&P", "Oil & Gas Integrated", "Oil & Gas Drilling", "Oil & Gas Equipment & Services",
)
NICKEL = ("ANTM", "INCO", "MBMA", "NCKL", "HRUM", "DKFT", "IFSH")
COPPER = ("MDKA", "AMMN")
TIN = ("TINS",)
PLANTATIONS = (
    "AALI", "LSIP", "SSMS", "DSNG", "TAPG", "SIMP", "SGRO", "BWPT", "TBLA", "STAA", "JAWA",
    "ANJT", "CSRA", "GZCO", "UNSP", "SMAR", "NSSS", "FAPA", "MGRO",
)
BANKS = ("Banks - Regional",)

LINKS: list[Link] = [
    Link("coal", 1, "Coal miners",
         "Their revenue follows the coal price (Newcastle, and the HBA that tracks it).",
         industries=COAL, tickers=("UNTR",)),
    Link("nickel", 1, "Nickel miners and smelters",
         "Ore, matte and NPI prices follow LME nickel.", tickers=NICKEL),
    Link("tin", 1, "Tin miner", "Sells refined tin at LME-linked prices.", tickers=TIN),
    Link("copper", 1, "Copper miners", "Copper concentrate is a large part of their sales.",
         tickers=COPPER),
    Link("gold", 1, "Gold miners", "They sell gold at the world price.",
         industries=("Gold",), tickers=("MDKA", "AMMN", "BRMS", "UNTR")),
    Link("cpo", 1, "Palm oil plantations", "They sell CPO and kernels at market prices.",
         tickers=PLANTATIONS),
    Link("oil", 1, "Oil and gas producers and services",
         "Higher oil means more revenue and more drilling work.", industries=OIL_AND_GAS),
    Link("oil", -1, "Airlines", "Jet fuel (avtur) is their largest cost.",
         industries=("Airlines",)),
    Link("usd_idr", 1, "Exporters paid in dollars",
         "They sell in dollars and pay many costs in rupiah: a weaker rupiah lifts profit.",
         industries=(*COAL, "Gold"), tickers=(*NICKEL, *COPPER, *TIN, *PLANTATIONS, "UNTR")),
    Link("usd_idr", -1, "Importers",
         "Imported materials (wheat, milk, drug ingredients, parts) cost more when the "
         "rupiah weakens.",
         industries=("Packaged Foods", "Drug Manufacturers - General",
                     "Drug Manufacturers - Specialty & Generic", "Airlines", "Auto Parts",
                     "Electronics & Computer Distribution", "Consumer Electronics")),
    Link("usd_idr", -1, "Banks",
         "A weak rupiah tends to bring higher rates and foreign selling of bank shares.",
         industries=BANKS),
    Link("bi_rate", -1, "Banks", "Higher rates slow loan growth and raise funding costs.",
         industries=BANKS),
    Link("bi_rate", -1, "Property developers", "Mortgages (KPR) get dearer.",
         industries=("Real Estate - Development", "Real Estate - Diversified")),
    Link("bi_rate", -1, "Consumer credit",
         "Car and motorbike loans (multifinance) get dearer.",
         industries=("Credit Services", "Auto & Truck Dealerships")),
    Link("inflation", -1, "Consumer spending",
         "Rising prices squeeze what households spend on wants.", sectors=("Consumer Cyclical",)),
    Link("inflation", -1, "Food producers",
         "Their input costs rise faster than they can raise prices.",
         industries=("Packaged Foods",), exclude=PLANTATIONS),
]


def links_for(ticker: str, sector: str | None, industry: str | None) -> list[Link]:
    """The links that apply to one stock, most specific first per indicator."""
    out: list[Link] = []
    for ind in INDICATORS:
        own = [lk for lk in LINKS if lk.code == ind.code and ticker not in lk.exclude]
        for match in (
            lambda lk: ticker in lk.tickers,
            lambda lk: industry is not None and industry in lk.industries,
            lambda lk: sector is not None and sector in lk.sectors,
        ):
            hit = [lk for lk in own if match(lk)]
            if hit:
                out.extend(hit)
                break
    return out
