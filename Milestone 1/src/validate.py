"""Parse model output and ground it in the slate (architecture section 3.6).

Every displayed number comes from the catalog row; the model contributes only
the choice, the order, the explanations, and the summary.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field

from src.models import Candidate, Recommendation

MAX_EXPLANATION_CHARS = 400  # edge case V-33
MAX_SUMMARY_CHARS = 400

_FENCE_RE = re.compile(r"^```[a-zA-Z]*\s*\n?(.*?)\n?\s*```$", re.DOTALL)


class ModelOutputError(ValueError):
    """The text is not usable JSON in the expected shape. Callers fall back."""


@dataclass
class ValidationResult:
    summary: str
    recommendations: list[Recommendation]
    dropped: list[str] = field(default_factory=list)  # one reason per dropped item


def parse_json(text: str):
    """Parse model text: plain JSON, one fenced block (V-02, V-03), or JSON with
    prose around it (V-04)."""
    if not isinstance(text, str) or not text.strip():
        raise ModelOutputError("Empty model output.")
    body = text.strip()
    fence = _FENCE_RE.match(body)
    if fence:
        body = fence.group(1).strip()
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        pass
    start, end = body.find("{"), body.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(body[start : end + 1])
        except json.JSONDecodeError:
            pass
    raise ModelOutputError("Model output is not valid JSON.")


def normalize_name(name: str) -> str:
    """Trim, NFC-normalize, casefold, collapse spaces (edge cases V-14, V-15)."""
    return " ".join(unicodedata.normalize("NFC", name).casefold().split())


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;: ")
    return cut + "…"


def fallback_explanation(c: Candidate) -> str:
    """One sentence from catalog fields only (architecture section 3.6)."""
    serves = f"Serves {c.cuisines}" if c.cuisines else "A local favourite"
    return (
        f"{serves}; rated {c.rating:.1f} from {c.votes:,} votes, "
        f"about ₹{c.approx_cost_for_two:,} for two."
    )


def to_recommendation(c: Candidate, explanation: str | None = None) -> Recommendation:
    """Join a slate row to a card. Display fields always come from the catalog."""
    return Recommendation(
        id=c.id,
        name=c.name,
        location=c.location,
        cuisine=c.cuisines or "",
        rating=c.rating,
        estimated_cost_for_two=c.approx_cost_for_two,
        explanation=explanation or fallback_explanation(c),
        votes=c.votes,
        online_order=c.online_order,
        book_table=c.book_table,
    )


def _resolve(item: dict, by_id: dict, by_name: dict) -> tuple[Candidate | None, str]:
    """Map one model item to a slate row, or return a drop reason.

    The slate id is primary because names repeat across branches (V-20). A
    name alone is accepted only when exactly one slate row has it.
    """
    raw_id, raw_name = item.get("id"), item.get("name")
    cid = raw_id.strip() if isinstance(raw_id, str) else None
    name = normalize_name(raw_name) if isinstance(raw_name, str) and raw_name.strip() else None
    cand = by_id.get(cid) if cid else None
    if cand is not None:
        if name and name != normalize_name(cand.name) and name in by_name:
            return None, f"id {cid} conflicts with name {raw_name!r}"
        return cand, ""
    if raw_name is not None and not isinstance(raw_name, str):  # V-17
        return None, f"non-string name {raw_name!r}"
    if name is None:
        return None, f"unknown id {raw_id!r} and no name"
    matches = by_name.get(name, [])
    if len(matches) == 1:
        return matches[0], ""
    if len(matches) > 1:
        return None, f"ambiguous name {raw_name!r} without a valid id"
    return None, f"{raw_name!r} is not in the slate"  # V-10, V-16


def validate_output(text: str, candidates: list[Candidate], limit: int) -> ValidationResult:
    """Ground model output in the slate.

    Raises ModelOutputError when the text cannot be used at all (V-05 to V-07).
    Returns an empty `recommendations` list when nothing survived (V-08, V-11);
    the service decides the fallback.
    """
    payload = parse_json(text)
    if isinstance(payload, list):  # V-06: bare list of picks
        payload = {"recommendations": payload}
    if not isinstance(payload, dict):
        raise ModelOutputError("Model output is not a JSON object.")
    items = payload.get("recommendations")
    if not isinstance(items, list):
        raise ModelOutputError("'recommendations' is missing or not a list.")

    by_id = {c.id: c for c in candidates}
    by_name: dict[str, list[Candidate]] = {}
    for c in candidates:
        by_name.setdefault(normalize_name(c.name), []).append(c)

    recommendations: list[Recommendation] = []
    dropped: list[str] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            dropped.append(f"non-object item {item!r}")
            continue
        cand, reason = _resolve(item, by_id, by_name)
        if cand is None:
            dropped.append(reason)
            continue
        if cand.id in seen:  # V-13
            dropped.append(f"duplicate {cand.name!r}")
            continue
        if len(recommendations) >= limit:  # V-18: keep model order, cut the tail
            dropped.append(f"over limit {cand.name!r}")
            continue
        seen.add(cand.id)
        raw = item.get("explanation")
        explanation = _clip(raw.strip(), MAX_EXPLANATION_CHARS) if isinstance(raw, str) else ""
        recommendations.append(to_recommendation(cand, explanation or None))  # V-30

    summary = payload.get("summary")
    summary = _clip(summary.strip(), MAX_SUMMARY_CHARS) if isinstance(summary, str) else ""  # V-34
    return ValidationResult(summary=summary, recommendations=recommendations, dropped=dropped)
