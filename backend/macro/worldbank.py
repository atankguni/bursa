"""
macro/worldbank.py
------------------
Monthly commodity prices from the World Bank's "Pink Sheet" (free, public, updated
early each month). Its commodity-markets page links the current workbook; the
link changes each year, so it is looked up each time.

The workbook is read with the standard library (zip + ElementTree), no openpyxl.
"""

import asyncio
import io
import logging
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from datetime import date

log = logging.getLogger("bursa.macro")

PAGE = "https://www.worldbank.org/en/research/commodity-markets"
USER_AGENT = "Mozilla/5.0 (compatible; Bursa; personal use)"
SHEET = "Monthly Prices"
MAX_BYTES = 10_000_000  # the download
MAX_PART = 100_000_000  # one file inside it, unpacked
_LINK = re.compile(
    r"https://thedocs\.worldbank\.org/[^\"'\s<>]+/CMO-Historical-Data-Monthly\.xlsx"
)
_MONTH = re.compile(r"^(\d{4})M(\d{2})$")
_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def find_link(page: str) -> str | None:
    """The monthly workbook's address on the commodity-markets page."""
    m = _LINK.search(page)
    return m.group(0) if m else None


def _col(ref: str) -> str:
    return ref.rstrip("0123456789")


def _read(z: zipfile.ZipFile, name: str) -> bytes:
    if z.getinfo(name).file_size > MAX_PART:
        raise ValueError(f"{name} is too large")
    return z.read(name)


def _sheet_path(z: zipfile.ZipFile, sheet: str) -> str:
    book = ET.fromstring(_read(z, "xl/workbook.xml"))
    rid = next(
        (s.get(_REL) for s in book.iterfind("m:sheets/m:sheet", _NS) if s.get("name") == sheet),
        None,
    )
    rels = ET.fromstring(_read(z, "xl/_rels/workbook.xml.rels"))
    for r in rels:
        if r.get("Id") == rid:
            target = r.get("Target", "")
            return target.lstrip("/") if target.startswith("/") else f"xl/{target}"
    raise ValueError(f"sheet {sheet!r} not found")


def parse(xlsx: bytes, columns: list[str]) -> dict[str, list[tuple[date, float]]]:
    """{column header: [(first of month, value)]} for the wanted columns."""
    z = zipfile.ZipFile(io.BytesIO(xlsx))
    strings: list[str] = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(_read(z, "xl/sharedStrings.xml")).iterfind("m:si", _NS):
            strings.append("".join(t.text or "" for t in si.iter(f"{{{_NS['m']}}}t")))
    rows = ET.fromstring(_read(z, _sheet_path(z, SHEET))).iterfind("m:sheetData/m:row", _NS)

    wanted = set(columns)
    where: dict[str, str] = {}  # column letter -> header
    out: dict[str, list[tuple[date, float]]] = {c: [] for c in columns}
    for row in rows:
        cells: dict[str, str] = {}
        for c in row.iterfind("m:c", _NS):
            v = c.find("m:v", _NS)
            if v is None or v.text is None:
                continue
            text = strings[int(v.text)] if c.get("t") == "s" else v.text
            cells[_col(c.get("r", ""))] = text.strip()
        if not where:
            found = {col: text for col, text in cells.items() if text in wanted}
            if found:
                where = found
            continue
        m = _MONTH.match(cells.get("A", ""))
        if not m:
            continue
        day = date(int(m.group(1)), int(m.group(2)), 1)
        for col, header in where.items():
            try:
                out[header].append((day, float(cells[col])))
            except (KeyError, ValueError):
                continue  # "…" = no value that month
    return out


def _download(url: str, timeout: float = 30.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - fixed https URLs
        return resp.read(MAX_BYTES)


async def fetch(columns: list[str]) -> dict[str, list[tuple[date, float]]]:
    """The wanted monthly series; {} (logged) when the page or the workbook fails."""
    try:
        page = (await asyncio.to_thread(_download, PAGE)).decode("utf-8", "replace")
        link = find_link(page)
        if link is None:
            log.warning("World Bank: no monthly workbook link on %s", PAGE)
            return {}
        return parse(await asyncio.to_thread(_download, link), columns)
    except Exception as exc:  # noqa: BLE001 - a missing source must not stop the job
        log.warning("World Bank commodity prices failed: %s", exc)
        return {}
