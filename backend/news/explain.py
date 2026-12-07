"""
news/explain.py
---------------
The AI's reading of one headline: a plain summary and, for each stock it
mentions, the likely effect (positive / negative / mixed / unclear) and why.

It sees only what Bursa stores (title, the feed's summary, the stocks matched),
not the article, and is told so. Made once per article on request and stored,
so every user after the first gets it without using quota.
"""

import logging
import re

from pydantic import BaseModel, ConfigDict

from assistant.providers import (
    ProviderBusyError,
    ProviderError,
    UserMessage,
    resolve_chain,
)
from assistant.service import AssistantUnavailable
from clock import utcnow
from news.feeds import SOURCES
from news.models import NewsArticle
from news.schemas import Effect, Explanation, PolicyReading, StockEffect

log = logging.getLogger("bursa.news")

SYSTEM = """\
You explain Indonesian business news to a retail investor in the Indonesia \
Stock Exchange (IDX). You get one headline, the news site's short summary and \
the IDX stocks it mentions. You do not have the full article.

Reply with JSON only, no other text:
{"summary": "...", "effects": [{"ticker": "BBCA", "effect": "positive", "why": "..."}]}

- summary: 1-3 short sentences in English saying what happened. Keep Indonesian \
terms that matter, with a short English gloss, e.g. "rights issue (HMETD)".
- effects: one entry per stock listed under "Stocks", and only those. effect is \
one of positive, negative, mixed, unclear: the likely direction for the share \
price, judged only from this news. why: one sentence.
- Use only the information given. Don't add figures that aren't in it; if the \
summary is too thin to judge, say so and use "unclear".
- This is context, not a buy or sell call."""

POLICY = """

This headline reports a government policy or regulation. Add to the JSON:
"policy": {"what_changed": "...", "starts": "...", "gains": ["..."], "loses": ["..."]}
- what_changed: one sentence, the rule itself (who decided, what it does).
- starts: when it takes effect, as the news says it ("1 January 2027"); null if \
the headline and summary don't say. Never guess a date.
- gains / loses: names from the "Groups" and "Stocks" lists only, exactly as \
written there; leave a list empty when the news doesn't support it."""

_EFFECTS: dict[str, Effect] = {
    "positive": "positive", "negative": "negative", "mixed": "mixed", "unclear": "unclear",
}
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")


def prompt(article: NewsArticle, tickers: dict[str, str], groups: list[str] | None = None) -> str:
    stocks = "\n".join(f"- {t}: {name}" for t, name in sorted(tickers.items())) or "- (none)"
    text = (
        f"Source: {SOURCES[article.source][0]}\n"
        f"Published: {article.published_at:%d %b %Y %H:%M} UTC\n"
        f"Headline: {article.title}\n"
        f"Summary: {article.summary or '(none)'}\n"
        f"Stocks:\n{stocks}"
    )
    if groups is not None:
        text += "\nGroups:\n" + ("\n".join(f"- {g}" for g in groups) or "- (none)")
    return text


class _Effect(BaseModel):
    model_config = ConfigDict(extra="ignore")

    ticker: str = ""
    effect: str = ""
    why: str = ""


class PolicyDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    what_changed: str = ""
    starts: str | None = None
    gains: list[str] = []
    loses: list[str] = []


class _Reply(BaseModel):
    model_config = ConfigDict(extra="ignore")

    summary: str = ""
    effects: list[_Effect] = []
    policy: PolicyDraft | None = None


_NOT_STATED = {"", "null", "none", "unknown", "not stated", "n/a", "-"}


def read_policy(raw: PolicyDraft | None, allowed: list[str]) -> PolicyReading | None:
    """The policy part, checked: gains and losses only from `allowed` (the groups
    and stocks given), in their own spelling; no reading without what changed."""
    if raw is None or not raw.what_changed.strip():
        return None
    canon = {a.casefold(): a for a in allowed}

    def keep(names: list[str]) -> list[str]:
        out: list[str] = []
        for n in names:
            found = canon.get(n.strip().casefold())
            if found and found not in out:
                out.append(found)
        return out[:8]

    starts = (raw.starts or "").strip()
    return PolicyReading(
        what_changed=raw.what_changed.strip()[:300],
        starts=None if starts.casefold() in _NOT_STATED else starts[:80],
        gains=keep(raw.gains), loses=keep(raw.loses),
    )


def read_reply(
    text: str, tickers: set[str], groups: list[str] | None = None
) -> tuple[str, list[StockEffect], PolicyReading | None]:
    """The model's JSON, checked: effects only for the given stocks, known values;
    a policy reading when `groups` is given (a policy headline).
    Raises ValueError (pydantic's ValidationError is one) when it isn't usable."""
    data = _Reply.model_validate_json(_FENCE.sub("", text.strip()))
    summary = data.summary.strip()
    if not summary:
        raise ValueError("no summary")
    effects: list[StockEffect] = []
    for e in data.effects:
        ticker, effect = e.ticker.strip().upper(), e.effect.strip().lower()
        if ticker in tickers and ticker not in {x.ticker for x in effects}:
            effects.append(StockEffect(ticker=ticker, effect=_EFFECTS.get(effect, "unclear"),
                                       why=e.why.strip()[:300]))
    policy = None if groups is None else read_policy(data.policy, [*groups, *sorted(tickers)])
    return summary[:800], effects, policy


async def explain(
    article: NewsArticle, tickers: dict[str, str], groups: list[str] | None = None
) -> Explanation:
    """Ask the configured AI (with the assistant's fallback chain). `groups`: the
    themes of a policy headline, which also asks for the policy reading."""
    attempts = resolve_chain()
    if not attempts:
        raise AssistantUnavailable("The assistant isn't configured.")
    text = prompt(article, tickers, groups)
    system = SYSTEM + (POLICY if groups is not None else "")
    for provider, model in attempts:
        try:
            reply = await provider.complete(model=model, system=system,
                                            messages=[UserMessage(text)], tools=[],
                                            allow_tools=False)
            summary, effects, policy = read_reply(reply.text, set(tickers), groups)
            return Explanation(summary=summary, effects=effects, policy=policy,
                               provider=provider.name, model=model, created_at=utcnow())
        except ProviderBusyError as exc:
            log.warning("News explain %s:%s busy: %s", provider.name, model, exc)
        except (ProviderError, ValueError) as exc:
            log.warning("News explain %s:%s failed: %s", provider.name, model, exc)
    raise AssistantUnavailable("The AI service is busy or couldn't explain this. Try again later.")
