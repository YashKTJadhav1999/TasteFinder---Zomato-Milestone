"""RecommendationService: the one entry point the UI calls (architecture 3.2, 9).

Scripted exit check for plan phase 5:

    python -m src.recommender
"""

from __future__ import annotations

import logging

from src.catalog import Catalog, get_catalog
from src.filters import build_slate, describe_constraints
from src.llm import LLMClient, LLMError
from src.models import Candidate, Preferences, RecommendationResponse
from src.prompt import build_messages
from src.validate import ModelOutputError, to_recommendation, validate_output

log = logging.getLogger(__name__)

FALLBACK_NOTE = (
    "AI ranking was unavailable, so these are the top catalog matches. "
    "Explanations come from catalog data."
)


class RecommendationService:
    def __init__(self, catalog: Catalog | None = None, llm: LLMClient | None = None):
        self.catalog = catalog if catalog is not None else get_catalog()
        self.llm = llm if llm is not None else LLMClient()

    def recommend(self, prefs: Preferences) -> RecommendationResponse:
        # Steps 1-2: validate and build the slate. Invalid input never scans.
        slate = build_slate(prefs, self.catalog)
        if not slate.ok:
            return RecommendationResponse(
                errors=slate.errors,
                message="Please correct the highlighted fields.",
            )

        # Step 3: nothing matched. No model call.
        if not slate.candidates:
            return RecommendationResponse(
                candidate_count=0,
                message=(
                    "No restaurants matched: "
                    f"{describe_constraints(slate.preferences)}. "
                    "Try a wider budget, a lower minimum rating, or another neighborhood."
                ),
            )

        normalized, candidates = slate.preferences, slate.candidates
        base = dict(candidate_count=len(candidates), total_matches=slate.total_matches)

        # Steps 4-7: prompt, model, grounding. Any failure falls back (S-06).
        try:
            system, user = build_messages(normalized, candidates)
            text = self.llm.complete(system, user)
            result = validate_output(text, candidates, normalized.limit)
        except LLMError as exc:
            return self._fallback(candidates, normalized.limit, f"llm:{exc.kind}", base)
        except ModelOutputError as exc:
            return self._fallback(candidates, normalized.limit, f"output:{exc}", base)
        except Exception:  # never surface a stack trace to the UI
            log.exception("Unexpected failure while ranking")
            return self._fallback(candidates, normalized.limit, "unexpected", base)

        if result.dropped:
            log.info("Dropped model items: %s", result.dropped)
        if not result.recommendations:  # V-08, V-11: nothing usable survived
            return self._fallback(candidates, normalized.limit, "output:no valid picks", base)

        # Partial grounding keeps the model's valid picks; not a fallback (S-05).
        return RecommendationResponse(
            summary=result.summary,
            recommendations=result.recommendations,
            used_fallback=False,
            **base,
        )

    @staticmethod
    def _fallback(
        candidates: list[Candidate], limit: int, reason: str, base: dict
    ) -> RecommendationResponse:
        """Top of the slate in score order with catalog explanations (S-03, S-09)."""
        log.warning("Using fallback recommendations (%s)", reason)
        return RecommendationResponse(
            summary="",
            recommendations=[to_recommendation(c) for c in candidates[:limit]],
            used_fallback=True,
            message=FALLBACK_NOTE,
            **base,
        )


def _main() -> int:
    """The three scripted calls from the phase 5 exit check."""
    from src import config
    from src.validate import fallback_explanation

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    catalog = get_catalog()
    italian = Preferences(
        location="Banashankari", budget="medium", cuisine="Italian", min_rating=4.0,
        additional_preferences="good for a quick bite with friends",
    )
    nothing = Preferences(location="Banashankari", budget="low", cuisine="Italian", min_rating=5.0)
    row = lambda r: catalog.df[(catalog.df.name == r.name) & (catalog.df.location == r.location)].iloc[0]  # noqa: E731
    checks: list[tuple[str, bool]] = []

    def show(title, resp):
        print(f"\n=== {title}")
        print(f"candidate_count={resp.candidate_count} total_matches={resp.total_matches} "
              f"used_fallback={resp.used_fallback}")
        if resp.message:
            print(f"message: {resp.message}")
        if resp.summary:
            print(f"summary: {resp.summary}")
        for r in resp.recommendations:
            print(f"  [{r.id}] {r.name} · {r.rating:.1f} · ₹{r.estimated_cost_for_two} — {r.explanation}")

    def numbers_match(resp):
        return all(row(r).rating == r.rating and row(r).approx_cost_for_two == r.estimated_cost_for_two
                   for r in resp.recommendations)

    # 1. Live Groq call.
    if not config.llm_configured():
        print("LLM_API_KEY / GROQ_API_KEY not set: check 1 needs it.")
        return 1
    resp = RecommendationService(catalog).recommend(italian)
    show(f"1. Banashankari Italian via {config.LLM_MODEL}", resp)
    checks.append(("1 cards with catalog numbers and a summary",
                   bool(resp.recommendations) and not resp.used_fallback
                   and bool(resp.summary) and numbers_match(resp)))

    # 2. Nothing matches; the model must not be needed.
    class Unreachable:
        def complete(self, *_):
            raise AssertionError("model was called")

    resp = RecommendationService(catalog, llm=Unreachable()).recommend(nothing)
    show("2. Nothing matches (model unreachable)", resp)
    checks.append(("2 candidate_count == 0, no model call",
                   resp.candidate_count == 0 and not resp.recommendations))

    # 3. Key unset: same request, fallback cards.
    resp = RecommendationService(catalog, llm=LLMClient(api_key="")).recommend(italian)
    show("3. Banashankari Italian with no API key", resp)
    by_id = {c.id: c for c in build_slate(italian, catalog).candidates}
    checks.append(("3 fallback cards with catalog explanations",
                   bool(resp.recommendations) and resp.used_fallback and numbers_match(resp)
                   and all(r.explanation == fallback_explanation(by_id[r.id])
                           for r in resp.recommendations)))

    print()
    for name, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    raise SystemExit(_main())
