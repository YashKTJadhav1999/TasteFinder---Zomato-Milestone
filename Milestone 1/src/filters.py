"""Preference validation, hard filters, and slate scoring (architecture section 3.3).

Usage, for a model-free look at a slate:

    python -m src.filters --location Banashankari --budget medium --cuisine Italian --min-rating 4.0
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import pandas as pd

from src import config
from src.catalog import Catalog
from src.models import Candidate, Preferences

MAX_PREFERENCE_CHARS = 500  # edge case P-51


@dataclass
class SlateResult:
    preferences: Preferences | None            # normalized; None when invalid
    candidates: list[Candidate] = field(default_factory=list)
    total_matches: int = 0                     # rows passing every hard filter, before the cut
    errors: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors


# --- Validation ---------------------------------------------------------------


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_preferences(
    prefs: Preferences, catalog: Catalog
) -> tuple[Preferences | None, dict[str, str]]:
    """Return (normalized preferences, {}) or (None, {field: problem})."""
    errors: dict[str, str] = {}

    location = prefs.location.strip() if isinstance(prefs.location, str) else prefs.location
    if location in ("", config.ANYWHERE_LABEL):
        location = None  # edge case P-01
    if location is not None and not catalog.has_location(location):
        errors["location"] = (  # edge cases P-02, P-03
            f"'{location}' is not a neighborhood in the catalog. "
            "The catalog covers Bangalore only."
        )

    budget = prefs.budget.strip().lower() if isinstance(prefs.budget, str) else None
    if budget not in config.BUDGET_BANDS:  # edge cases P-11, P-12
        errors["budget"] = "Choose Low, Medium, or High."

    # Cuisine is optional: empty, None, or "All cuisines" skips the filter (P-20).
    cuisine = prefs.cuisine.strip() if isinstance(prefs.cuisine, str) else ""
    if not cuisine or cuisine.casefold() == config.ALL_CUISINES_LABEL.casefold():
        cuisine = None
    elif "," in cuisine:  # edge case P-23: one cuisine per search
        errors["cuisine"] = "Choose a single cuisine, or All cuisines."

    min_rating = prefs.min_rating
    if not _is_number(min_rating) or not math.isfinite(min_rating) or not (
        config.RATING_MIN <= min_rating <= config.RATING_MAX
    ):  # edge case P-32
        errors["min_rating"] = (
            f"Minimum rating must be between {config.RATING_MIN:g} and {config.RATING_MAX:g}."
        )

    limit = prefs.limit
    if isinstance(limit, float) and limit.is_integer():
        limit = int(limit)
    if not isinstance(limit, int) or isinstance(limit, bool) or not (
        1 <= limit <= config.MAX_LIMIT
    ):  # edge case P-41
        errors["limit"] = f"Result count must be a whole number from 1 to {config.MAX_LIMIT}."

    extra = prefs.additional_preferences
    extra = extra.strip() if isinstance(extra, str) else ""
    if len(extra) > MAX_PREFERENCE_CHARS:  # edge case P-51
        errors["additional_preferences"] = (
            f"Keep additional preferences under {MAX_PREFERENCE_CHARS} characters."
        )

    if errors:
        return None, errors
    return (
        replace(
            prefs,
            location=location,
            budget=budget,
            cuisine=cuisine,
            min_rating=float(min_rating),
            additional_preferences=extra,
            limit=limit,
        ),
        {},
    )


# --- Filtering and scoring -------------------------------------------------------


def budget_mask(cost: pd.Series, band: str) -> pd.Series:
    low, high = config.BUDGET_BANDS[band]
    mask = cost.notna() & (cost >= low)  # null cost fails every band (edge case F-06)
    if high is not None:
        mask &= cost <= high
    return mask.fillna(False).astype(bool)


def match_mask(prefs: Preferences, catalog: Catalog) -> pd.Series:
    """Rows that pass every hard filter. `prefs` must already be validated."""
    df = catalog.df
    mask = pd.Series(True, index=df.index)
    if prefs.location is not None:
        mask &= df["location"] == prefs.location
    if prefs.cuisine is not None:
        key = prefs.cuisine.casefold()
        # Set membership, never regex, so "C++" or ".*" are literal (edge case P-26).
        mask &= df["_cuisine_keys"].map(lambda keys: key in keys)
    mask &= df["rating"].notna() & (df["rating"] >= prefs.min_rating)
    mask &= budget_mask(df["approx_cost_for_two"], prefs.budget)
    return mask


def score(rating: pd.Series, votes: pd.Series) -> pd.Series:
    """rating * log(1 + votes). Zero votes scores 0 regardless of rating (edge case F-14)."""
    return rating * votes.clip(lower=0).map(math.log1p)


def build_slate(prefs: Preferences, catalog: Catalog) -> SlateResult:
    """Validate, filter, score, and cut to SLATE_SIZE. Invalid input never scans."""
    normalized, errors = validate_preferences(prefs, catalog)
    if errors:
        return SlateResult(preferences=None, errors=errors)

    matches = catalog.df[match_mask(normalized, catalog)].copy()
    if matches.empty:
        return SlateResult(preferences=normalized)

    matches["score"] = score(matches["rating"], matches["votes"])
    # Deterministic tie-breaks so the slate is stable across runs (edge case F-15).
    matches = matches.sort_values(
        ["score", "rating", "votes", "name", "location"],
        ascending=[False, False, False, True, True],
        kind="mergesort",
    )
    if normalized.location is None:
        # "Anywhere" would otherwise fill the slate with branches of one chain
        # (three Onesta cards in acceptance check 4). Keep each restaurant's
        # best-scoring branch; the card still shows that branch's neighborhood.
        matches = matches.loc[~matches["name"].str.casefold().duplicated()]
    top = matches.head(config.SLATE_SIZE)
    candidates = [
        Candidate.from_row(f"c{i}", row)
        for i, row in enumerate(top.drop(columns="_cuisine_keys").to_dict("records"), 1)
    ]
    return SlateResult(
        preferences=normalized, candidates=candidates, total_matches=len(matches)
    )


def describe_constraints(prefs: Preferences) -> str:
    """Human-readable active constraints for empty states (architecture section 9)."""
    where = prefs.location or config.ANYWHERE_LABEL
    return (
        f"{where} · {config.budget_label(prefs.budget)} · "
        f"{prefs.cuisine or config.ALL_CUISINES_LABEL} · "
        f"rating ≥ {prefs.min_rating:g}"
    )


def _main() -> int:
    import argparse
    import sys

    from src.catalog import CatalogError, get_catalog

    parser = argparse.ArgumentParser(description="Print a candidate slate without calling a model.")
    parser.add_argument("--location", default=None, help="Neighborhood; omit for anywhere")
    parser.add_argument("--budget", required=True, choices=list(config.BUDGET_BANDS))
    parser.add_argument("--cuisine", default=None, help="Omit for all cuisines")
    parser.add_argument("--min-rating", type=float, default=config.MIN_RATING_DEFAULT)
    args = parser.parse_args()

    try:
        catalog = get_catalog()
    except CatalogError as exc:
        print(exc, file=sys.stderr)
        return 1

    prefs = Preferences(
        location=args.location,
        budget=args.budget,
        cuisine=args.cuisine,
        min_rating=args.min_rating,
    )
    result = build_slate(prefs, catalog)
    if result.errors:
        for name, problem in result.errors.items():
            print(f"{name}: {problem}", file=sys.stderr)
        return 2
    print(f"{describe_constraints(result.preferences)}")
    print(f"{result.total_matches} matches, showing {len(result.candidates)}\n")
    for c in result.candidates:
        print(
            f"{c.id:>4}  {c.score:6.2f}  {c.rating:.1f}  {c.votes:>6}  ₹{c.approx_cost_for_two:<5} "
            f"{c.name} ({c.location}) — {c.cuisines}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
