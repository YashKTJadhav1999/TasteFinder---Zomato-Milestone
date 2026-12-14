"""Streamlit UI (architecture section 3.1, plan phase 6).

Run from the `Milestone 1` folder:  streamlit run src/app.py

The page holds no business rules: it collects preferences, calls
RecommendationService.recommend, and renders whatever comes back.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# `streamlit run src/app.py` puts `src/` on sys.path, not the project root.
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import streamlit as st  # noqa: E402

from src import config  # noqa: E402
from src.catalog import Catalog, CatalogError, get_catalog  # noqa: E402
from src.filters import MAX_PREFERENCE_CHARS  # noqa: E402
from src.models import Preferences, Recommendation, RecommendationResponse  # noqa: E402
from src.recommender import RecommendationService  # noqa: E402

FIELD_LABELS = {
    "location": "Location",
    "budget": "Budget",
    "cuisine": "Cuisine",
    "min_rating": "Minimum rating",
    "limit": "Number of results",
    "additional_preferences": "Additional preferences",
}

_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()#+\-.!|>~<$])")


def md_escape(text: str) -> str:
    """Escape Markdown, HTML and LaTeX triggers so model or catalog text renders
    literally (edge cases P-57, U-07, V-36)."""
    return _MD_SPECIAL.sub(r"\\\1", text or "")


def rupees(amount: int) -> str:
    return f"₹{amount:,}"  # edge case U-08


@st.cache_resource(show_spinner=False)
def load_service() -> RecommendationService:
    """One catalog and client per process, shared by all sessions (edge case C-05)."""
    return RecommendationService(get_catalog())


def render_form(catalog: Catalog) -> Preferences | None:
    """Inputs live in a form so widget changes never trigger a model call (U-01)."""
    with st.form("preferences"):
        locations = [config.ANYWHERE_LABEL, *catalog.locations]
        location = st.selectbox("Location", locations, index=0,
                                help="Neighborhoods in the Bangalore catalog.")

        bands = list(config.BUDGET_BANDS)
        budget = st.radio("Budget", bands, index=bands.index("medium"), horizontal=True,
                          format_func=config.budget_label)

        # One control only: a separate free-text box used to override this
        # dropdown silently, which made it look stuck. The dropdown is
        # searchable, so typing a cuisine name still works.
        cuisine = st.selectbox(
            "Cuisine (optional)",
            [config.ALL_CUISINES_LABEL, *catalog.cuisines],
            index=0,
            help=f"{len(catalog.cuisines)} cuisines in the catalog. Type to search.",
        )

        col3, col4 = st.columns(2)
        with col3:
            min_rating = st.slider("Minimum rating", config.RATING_MIN, config.RATING_MAX,
                                   config.MIN_RATING_DEFAULT, step=0.1, format="%.1f")
        with col4:
            limit = st.slider("Number of results", 1, config.MAX_LIMIT, config.DEFAULT_LIMIT)

        extra = st.text_area(
            "Additional preferences (optional)",
            placeholder="e.g. quick service, family-friendly, good for a group of friends",
            max_chars=MAX_PREFERENCE_CHARS,
        )
        submitted = st.form_submit_button("Find restaurants", type="primary",
                                          use_container_width=True)

    if not submitted:
        return None
    return Preferences(
        location=None if location == config.ANYWHERE_LABEL else location,
        budget=budget,
        cuisine=None if cuisine == config.ALL_CUISINES_LABEL else cuisine,
        min_rating=round(float(min_rating), 1),
        additional_preferences=extra,
        limit=int(limit),
    )


def render_card(rank: int, rec: Recommendation) -> None:
    with st.container(border=True):
        st.markdown(f"#### {rank}. {md_escape(rec.name)}")
        st.caption(f"{md_escape(rec.cuisine)}  ·  📍 {md_escape(rec.location)}")
        c1, c2 = st.columns(2)
        c1.metric("Rating", f"★ {rec.rating:.1f}")  # one decimal (edge case U-09)
        c2.metric("Cost for two", rupees(rec.estimated_cost_for_two))
        st.markdown(md_escape(rec.explanation))


def render_response(resp: RecommendationResponse) -> None:
    if resp.errors:  # field-level validation (U-04)
        st.error("Please correct the following:")
        for field, problem in resp.errors.items():
            st.markdown(f"- **{FIELD_LABELS.get(field, field)}:** {md_escape(problem)}")
        return

    if not resp.recommendations:  # empty state names the constraints (U-05)
        st.info(resp.message or "No restaurants matched.")
        return

    if resp.used_fallback:  # U-06
        st.warning(resp.message)
    elif resp.summary:  # hidden when empty (U-10)
        st.markdown(f"**{md_escape(resp.summary)}**")

    shown = len(resp.recommendations)
    st.caption(f"Showing {shown} of {resp.total_matches:,} matching restaurant"
               f"{'s' if resp.total_matches != 1 else ''}.")
    for rank, rec in enumerate(resp.recommendations, 1):
        render_card(rank, rec)


def main() -> None:
    st.set_page_config(page_title="Restaurant Recommender", page_icon="🍽️")
    st.title("🍽️ Restaurant Recommender")
    st.caption("Bangalore restaurants from the Zomato dataset, ranked and explained by AI.")

    try:
        service = load_service()
    except CatalogError as exc:  # edge cases C-01 to C-04, U-03
        st.warning("The restaurant catalog is not available.")
        st.markdown("Run this from the `Milestone 1` folder, then reload the page:")
        st.code("python -m src.preprocess", language="bash")
        st.caption(str(exc))
        st.stop()

    prefs = render_form(service.catalog)
    if prefs is not None:
        with st.spinner("Finding restaurants…"):  # edge case U-11
            try:
                st.session_state["response"] = service.recommend(prefs)
            except Exception:  # never show a traceback, key, or prompt (U-12)
                st.session_state["response"] = None
                st.error("Something went wrong while finding restaurants. Please try again.")

    response = st.session_state.get("response")
    if response is not None:
        render_response(response)


main()
