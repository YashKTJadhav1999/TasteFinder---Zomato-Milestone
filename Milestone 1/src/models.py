"""Domain types (architecture section 6)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Literal

Budget = Literal["low", "medium", "high"]


@dataclass(frozen=True)
class Preferences:
    location: str | None          # None means anywhere in Bangalore
    budget: str                   # "low" | "medium" | "high" after validation
    cuisine: str | None = None    # None means all cuisines
    min_rating: float = 3.5
    additional_preferences: str = ""
    limit: int = 5                # 1 to 10


def _py(value: Any) -> Any:
    """Convert pandas/NumPy scalars to plain Python, NaN/NA to None (edge case PR-04)."""
    if value is None:
        return None
    try:
        import pandas as pd

        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(value, "item"):  # numpy scalar
        value = value.item()
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


@dataclass(frozen=True)
class Candidate:
    """One slate row: the clean catalog columns plus the slate score.

    `id` is slate-local ("c1", "c2", ...). Restaurant names are not unique
    across neighborhoods (Onesta has 13 branches), so later phases join model
    output back to the slate on `id`, not `name` (edge case V-20).
    """

    id: str
    name: str
    location: str
    cuisines: str | None
    rating: float
    votes: int
    approx_cost_for_two: int
    rest_type: str | None
    listed_in_type: str | None
    dish_liked: str | None
    online_order: bool
    book_table: bool
    score: float

    @classmethod
    def from_row(cls, candidate_id: str, row: dict[str, Any]) -> "Candidate":
        v = {k: _py(row.get(k)) for k in row}
        return cls(
            id=candidate_id,
            name=v["name"],
            location=v["location"],
            cuisines=v["cuisines"],
            rating=float(v["rating"]),
            votes=int(v["votes"] or 0),
            approx_cost_for_two=int(v["approx_cost_for_two"]),
            rest_type=v["rest_type"],
            listed_in_type=v["listed_in_type"],
            dish_liked=v["dish_liked"],
            online_order=bool(v["online_order"]),
            book_table=bool(v["book_table"]),
            score=float(v["score"]),
        )


@dataclass(frozen=True)
class Recommendation:
    name: str
    location: str
    cuisine: str
    rating: float
    estimated_cost_for_two: int
    explanation: str
    id: str = ""            # slate id of the catalog row the card was joined to
    votes: int = 0          # catalog fields shown on the web card
    online_order: bool = False
    book_table: bool = False


@dataclass
class RecommendationResponse:
    summary: str = ""
    recommendations: list[Recommendation] = field(default_factory=list)
    candidate_count: int = 0        # slate size sent to the model (at most SLATE_SIZE)
    used_fallback: bool = False
    total_matches: int = 0          # rows passing the hard filters, before the cut (S-08)
    message: str = ""                                   # empty-state or fallback note
    errors: dict[str, str] = field(default_factory=dict)  # field -> problem
