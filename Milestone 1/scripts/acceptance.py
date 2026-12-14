"""Phase 7 manual acceptance checks (implementation-plan.md, architecture section 10).

Drives the real Streamlit page through its form (Streamlit AppTest), with live
Groq for checks 1-4 and the API key removed for check 5. Every card is checked
against its parquet row. Writes docs/acceptance-results.md.

Run from the `Milestone 1` folder:

    python scripts/acceptance.py
"""

from __future__ import annotations

import re
import sys
import time
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

from src import config  # noqa: E402
from src.catalog import get_catalog, split_cuisines  # noqa: E402
from src.filters import build_slate  # noqa: E402
from src.models import Preferences  # noqa: E402
from src.recommender import FALLBACK_NOTE  # noqa: E402

APP = str(ROOT / "src" / "app.py")
REPORT = ROOT / "docs" / "acceptance-results.md"


# --- Driving the page ------------------------------------------------------------


def run_page(location, budget, cuisine, rating, extra="", limit=5):
    st.cache_resource.clear()
    get_catalog.cache_clear()
    at = AppTest.from_file(APP, default_timeout=90).run()
    at.selectbox[0].set_value(location or config.ANYWHERE_LABEL)
    at.radio[0].set_value(budget)
    at.selectbox[1].set_value(cuisine)
    at.slider[0].set_value(rating)
    at.slider[1].set_value(limit)
    at.text_area[0].set_value(extra)
    at.button[0].click()
    at.run()
    return at, at.session_state["response"] if "response" in at.session_state else None


def page_text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption]
    parts += [e.value for kind in (at.info, at.warning, at.error) for e in kind]
    return re.sub(r"\\(.)", r"\1", "\n".join(map(str, parts)))  # undo markdown escapes


# --- Row checks --------------------------------------------------------------------


def catalog_row(rec):
    df = get_catalog().df
    rows = df[(df.name == rec.name) & (df.location == rec.location)]
    return rows.iloc[0] if len(rows) == 1 else None


def obeys_filters(rec, prefs) -> list[str]:
    """Hard-filter violations for one card, judged against the parquet row."""
    row = catalog_row(rec)
    if row is None:
        return [f"{rec.name} ({rec.location}) is not a unique catalog row"]
    problems = []
    if prefs.location and row.location != prefs.location:
        problems.append(f"{rec.name}: location {row.location}")
    if prefs.cuisine and prefs.cuisine.casefold() not in {t.casefold() for t in split_cuisines(row.cuisines)}:
        problems.append(f"{rec.name}: cuisines {row.cuisines}")
    if row.rating < prefs.min_rating:
        problems.append(f"{rec.name}: rating {row.rating}")
    low, high = config.BUDGET_BANDS[prefs.budget]
    if not (row.approx_cost_for_two >= low and (high is None or row.approx_cost_for_two <= high)):
        problems.append(f"{rec.name}: cost {row.approx_cost_for_two}")
    if (rec.rating, rec.estimated_cost_for_two) != (row.rating, row.approx_cost_for_two):
        problems.append(f"{rec.name}: card numbers differ from parquet")
    return problems


def cites_row_field(rec) -> bool:
    """Does the explanation mention something that is on this row?"""
    row = catalog_row(rec)
    text = rec.explanation.casefold()
    tokens = split_cuisines(row.dish_liked) + split_cuisines(row.rest_type) + split_cuisines(row.cuisines)
    numbers = {f"{row.approx_cost_for_two}", f"{row.approx_cost_for_two:,}", f"{row.rating:.1f}"}
    return any(t.casefold() in text for t in tokens) or any(n in rec.explanation for n in numbers)


# --- The five checks -------------------------------------------------------------


RATE_LIMIT_WAITS = (35, 65)  # Groq free tier: 8,000 tokens/minute, ~3,000 per search


def check(number, title, prefs: Preferences, verify, key_removed=False):
    patches = [mock.patch.object(config, "LLM_API_KEY", None)] if key_removed else []
    for p in patches:
        p.start()
    try:
        for wait in (0, *RATE_LIMIT_WAITS):
            if wait:
                print(f"   check {number}: model unavailable (likely Groq rate limit); "
                      f"retrying in {wait}s", flush=True)
                time.sleep(wait)
            at, resp = run_page(prefs.location, prefs.budget, prefs.cuisine, prefs.min_rating,
                                prefs.additional_preferences, prefs.limit)
            # A live check that fell back is retried; checks 3 and 5 never call the model.
            if key_removed or resp is None or not resp.used_fallback:
                break
    finally:
        for p in patches:
            p.stop()
    problems = [f"page raised {e.value}" for e in at.exception]
    if resp is None:
        problems.append("no response rendered")
    else:
        problems += verify(at, resp)
    return dict(number=number, title=title, prefs=prefs, resp=resp, at=at,
                ok=not problems, problems=problems)


def verify_1(at, resp, prefs):
    p = []
    if resp.used_fallback:
        p.append("fell back instead of using Groq")
    if not resp.recommendations:
        p.append("no cards")
    for r in resp.recommendations:
        p += obeys_filters(r, prefs)
        if not cites_row_field(r):
            p.append(f"{r.name}: explanation cites no row field")
    return p


def verify_2(at, resp, prefs):
    p = verify_1(at, resp, prefs)
    if len({r.location for r in resp.recommendations}) < 2:
        p.append("cards limited to one neighborhood")
    return p


def verify_3(at, resp, prefs):
    p = []
    if resp.candidate_count != 0 or resp.recommendations:
        p.append(f"expected no matches, got {resp.candidate_count}")
    info = " ".join(i.value for i in at.info)
    for part in ("Banashankari", "Low", "Italian", f"{prefs.min_rating:g}"):
        if part not in info:
            p.append(f"empty state does not name {part!r}")
    if at.error or at.warning:
        p.append("an error or warning was shown")
    return p


def verify_4(at, resp, prefs):
    p = verify_1(at, resp, prefs)
    slate = build_slate(prefs, get_catalog()).candidates
    supports = any("quick bites" in (c.rest_type or "").casefold() for c in slate)
    text = (resp.summary + " " + " ".join(r.explanation for r in resp.recommendations)).casefold()
    if supports and "quick" not in text:
        p.append("slate has Quick Bites but no mention of quick service")
    resp._slate_supports_quick = supports  # for the report
    return p


def verify_5(at, resp, prefs):
    p = []
    if not resp.used_fallback:
        p.append("did not fall back")
    if not resp.recommendations:
        p.append("no cards")
    if FALLBACK_NOTE not in [w.value for w in at.warning]:
        p.append("fallback note not visible")
    for r in resp.recommendations:
        p += obeys_filters(r, prefs)
    return p


def main() -> int:
    if not config.llm_configured():
        print("Set LLM_API_KEY or GROQ_API_KEY in .env first.", file=sys.stderr)
        return 1

    base = Preferences(location="Banashankari", budget="medium", cuisine="Italian", min_rating=4.0,
                       additional_preferences="good for a quick bite with friends")
    p2 = Preferences(location=None, budget="high", cuisine="North Indian", min_rating=4.0)
    p3 = Preferences(location="Banashankari", budget="low", cuisine="Italian", min_rating=4.0)
    p4 = Preferences(location=None, budget="medium", cuisine="Cafe", min_rating=3.5,
                     additional_preferences="quick service")

    results = [
        check(1, "Banashankari, Medium, Italian, rating ≥ 4.0", base, lambda a, r: verify_1(a, r, base)),
        check(2, "Anywhere, High, North Indian, rating ≥ 4.0", p2, lambda a, r: verify_2(a, r, p2)),
        check(3, "Banashankari, Low, Italian, rating ≥ 4.0 (matches nothing)", p3,
              lambda a, r: verify_3(a, r, p3)),
        check(4, 'Anywhere, Medium, Cafe, rating ≥ 3.5, "quick service"', p4,
              lambda a, r: verify_4(a, r, p4)),
        check(5, "Check 1 with the API key removed", base, lambda a, r: verify_5(a, r, base),
              key_removed=True),
    ]

    for res in results:
        print(f"{'PASS' if res['ok'] else 'FAIL'}  {res['number']}. {res['title']}")
        for problem in res["problems"]:
            print(f"        - {problem}")
    write_report(results)
    print(f"\nReport: {REPORT}")
    return 0 if all(r["ok"] for r in results) else 1


def write_report(results) -> None:
    lines = [
        "# Acceptance Results (Phase 7)",
        "",
        f"Generated by `python scripts/acceptance.py` on {datetime.now():%Y-%m-%d %H:%M}, "
        f"model `{config.LLM_MODEL}` on Groq. Each check submits the real Streamlit form "
        "and compares every card with its row in `data/restaurants.parquet`.",
        "",
        "| # | Input | Result |",
        "| --- | --- | --- |",
    ]
    for r in results:
        lines.append(f"| {r['number']} | {r['title']} | {'PASS' if r['ok'] else 'FAIL'} |")
    for r in results:
        resp = r["resp"]
        lines += ["", f"## {r['number']}. {r['title']}", ""]
        if r["problems"]:
            lines += [f"- **Problem:** {p}" for p in r["problems"]] + [""]
        if resp is None:
            continue
        lines.append(f"candidate_count={resp.candidate_count}, total_matches={resp.total_matches}, "
                     f"used_fallback={resp.used_fallback}")
        if hasattr(resp, "_slate_supports_quick"):
            lines.append(f"Slate contains Quick Bites restaurants: {resp._slate_supports_quick}")
        lines.append("")
        if resp.message:
            lines += [f"> {resp.message}", ""]
        if resp.summary:
            lines += [f"**Summary:** {resp.summary}", ""]
        if resp.recommendations:
            lines += ["| Restaurant | Neighborhood | Rating | Cost for two | Explanation |",
                      "| --- | --- | --- | --- | --- |"]
            for rec in resp.recommendations:
                expl = rec.explanation.replace("|", "\\|")
                lines.append(f"| {rec.name} | {rec.location} | {rec.rating:.1f} | "
                             f"₹{rec.estimated_cost_for_two:,} | {expl} |")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
