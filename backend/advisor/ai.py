"""
advisor/ai.py
-------------
Ask the AI for a second opinion on one stock from the gathered facts only, and
check the answer: a known view and confidence, reasons and risks citing facts
that exist, and low confidence when the app couldn't rate the stock.
"""

import logging
import re
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

from advisor.facts import Facts
from advisor.schemas import Confidence, Point, View, is_confidence, is_view
from assistant.providers import ProviderBusyError, ProviderError, UserMessage, resolve_chain
from assistant.service import AssistantUnavailable

log = logging.getLogger("bursa.advisor")

SYSTEM = """\
You give a second opinion on one Indonesia Stock Exchange (IDX) stock to a retail \
investor: buy, hold or sell. You get numbered facts from the app Bursa: its rating \
for the user's style, price and risk, recent headlines (with the app's stored AI \
reading when there is one), policy news for the stock's part of the market, the \
economy indicators linked to it, and world events reaching it through those \
indicators. That is all you know.

Reply with JSON only, no other text:
{"view": "buy|hold|sell", "confidence": "low|medium|high", "summary": "...",
 "reasons": [{"text": "...", "sources": ["R", "N1"]}],
 "risks": [{"text": "...", "sources": ["P"]}],
 "would_change": ["..."]}

- Start from the rating [R]; move away from it only when the news, policy, \
indicators or risk clearly argue for it, and say so in a reason.
- view: for a stock the user holds, buy = add, hold = keep, sell = reduce or exit. \
For one they don't hold, buy = worth buying now, hold = wait or watch, sell = avoid.
- confidence: low when the facts are thin, old or pull in different directions.
- summary: 1-2 plain sentences in English.
- reasons: 2-4, risks: 1-3, each one sentence citing the fact ids it rests on. \
Use only ids from the list; never cite something not in the facts.
- would_change: 1-3 concrete things that would change the view (a price level, \
a result, a policy decision, an indicator move).
- Don't invent figures, targets or events. Mention dates when news is old.
- It is a second opinion, not financial advice; don't repeat that, the app shows it."""

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")


class _Point(BaseModel):
    model_config = ConfigDict(extra="ignore")

    text: str = ""
    sources: list[str] = []


class _Reply(BaseModel):
    model_config = ConfigDict(extra="ignore")

    view: str = ""
    confidence: str = ""
    summary: str = ""
    reasons: list[_Point] = []
    risks: list[_Point] = []
    would_change: list[str] = []


@dataclass(frozen=True)
class Opinion:
    view: View
    confidence: Confidence
    summary: str
    reasons: list[Point]
    risks: list[Point]
    would_change: list[str]
    provider: str
    model: str


def _points(raw: list[_Point], ids: set[str], limit: int) -> list[Point]:
    out: list[Point] = []
    for p in raw:
        text = p.text.strip()
        if not text:
            continue
        cited = list(dict.fromkeys(s.strip() for s in p.sources if s.strip() in ids))
        out.append(Point(text=text[:400], sources=cited))
    return out[:limit]


def read_reply(text: str, facts: Facts) -> tuple[View, Confidence, str, list[Point],
                                                 list[Point], list[str]]:
    """The model's JSON, checked. Raises ValueError when it isn't usable."""
    data = _Reply.model_validate_json(_FENCE.sub("", text.strip()))
    view, conf = data.view.strip().lower(), data.confidence.strip().lower()
    if not is_view(view):
        raise ValueError(f"unknown view {data.view!r}")
    if not is_confidence(conf):
        conf = "low"
    if facts.rating is None:  # nothing to anchor on
        conf = "low"
    ids = {s.id for s in facts.sources}
    reasons = _points(data.reasons, ids, 4)
    if not data.summary.strip() or not reasons:
        raise ValueError("no summary or reasons")
    risks = _points(data.risks, ids, 3)
    would = [w.strip()[:300] for w in data.would_change if w.strip()][:3]
    return view, conf, data.summary.strip()[:600], reasons, risks, would


async def ask(facts: Facts) -> Opinion:
    """The configured AI's view (with the assistant's fallback chain)."""
    attempts = resolve_chain()
    if not attempts:
        raise AssistantUnavailable("The assistant isn't configured.")
    text = facts.prompt()
    for provider, model in attempts:
        try:
            reply = await provider.complete(model=model, system=SYSTEM,
                                            messages=[UserMessage(text)], tools=[],
                                            allow_tools=False)
            view, conf, summary, reasons, risks, would = read_reply(reply.text, facts)
            return Opinion(view, conf, summary, reasons, risks, would, provider.name, model)
        except ProviderBusyError as exc:
            log.warning("Advisor %s:%s busy: %s", provider.name, model, exc)
        except (ProviderError, ValueError) as exc:
            log.warning("Advisor %s:%s failed: %s", provider.name, model, exc)
    raise AssistantUnavailable("The AI service is busy or couldn't answer. Try again later.")
