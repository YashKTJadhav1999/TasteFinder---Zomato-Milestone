"""JSON API + static frontend. A second UI beside Streamlit; same service.

Run from the `Milestone 1` folder, then open http://localhost:8000

    python -m src.api
"""

from __future__ import annotations

import logging
from dataclasses import asdict
from functools import lru_cache
from typing import Any

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src import config
from src.catalog import CatalogError, get_catalog
from src.filters import MAX_PREFERENCE_CHARS
from src.models import Preferences
from src.recommender import RecommendationService

log = logging.getLogger(__name__)
# The React app (web/, built with `npm run build`) wins when its build exists;
# otherwise the plain-JS page in frontend/ is served.
REACT_DIST = config.PROJECT_ROOT / "web" / "dist"
FRONTEND_DIR = REACT_DIST if (REACT_DIST / "index.html").exists() else config.PROJECT_ROOT / "frontend"

app = FastAPI(title="Restaurant Recommender API", docs_url="/api/docs", redoc_url=None)


class RecommendRequest(BaseModel):
    """Loose types on purpose: RecommendationService does the real validation
    and returns field-level errors the page can show."""

    location: Any = None
    budget: Any = None
    cuisine: Any = None
    min_rating: Any = config.MIN_RATING_DEFAULT
    additional_preferences: Any = ""
    limit: Any = config.DEFAULT_LIMIT


@lru_cache(maxsize=1)
def get_service() -> RecommendationService:
    return RecommendationService(get_catalog())


def _catalog_missing(exc: CatalogError) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={"detail": "The restaurant catalog is not built yet. "
                           "Run: python -m src.preprocess", "reason": str(exc)},
    )


@app.get("/api/options")
def options():
    """Everything the form needs: dropdown values, band labels, defaults."""
    try:
        catalog = get_service().catalog
    except CatalogError as exc:
        return _catalog_missing(exc)
    return {
        "anywhere_label": config.ANYWHERE_LABEL,
        "all_cuisines_label": config.ALL_CUISINES_LABEL,
        "locations": catalog.locations,
        "cuisines": catalog.cuisines,
        "budgets": [{"value": b, "label": config.budget_label(b),
                     "min": lo, "max": hi}  # hi is None for the open-ended band
                    for b, (lo, hi) in config.BUDGET_BANDS.items()],
        "defaults": {"budget": "medium", "cuisine": "",  # "" = All cuisines
                     "min_rating": config.MIN_RATING_DEFAULT, "limit": config.DEFAULT_LIMIT},
        "limits": {"max_results": config.MAX_LIMIT, "rating_min": config.RATING_MIN,
                   "rating_max": config.RATING_MAX,
                   "max_preference_chars": MAX_PREFERENCE_CHARS},
    }


@app.post("/api/recommend")
def recommend(body: RecommendRequest):
    try:
        service = get_service()
    except CatalogError as exc:
        return _catalog_missing(exc)
    location = body.location
    if location in ("", config.ANYWHERE_LABEL):
        location = None
    prefs = Preferences(
        location=location,
        budget=body.budget,
        cuisine=body.cuisine,
        min_rating=body.min_rating,
        additional_preferences=body.additional_preferences or "",
        limit=body.limit,
    )
    try:
        response = service.recommend(prefs)
    except Exception:  # never leak a traceback, prompt, or key (U-12)
        log.exception("recommend failed")
        return JSONResponse(status_code=500,
                            content={"detail": "Something went wrong. Please try again."})
    return asdict(response)


# Mounted last so /api/* routes win. html=True serves index.html at "/".
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    uvicorn.run(app, host="127.0.0.1", port=8000)
