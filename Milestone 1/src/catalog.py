"""In-memory restaurant catalog (architecture section 4.3)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

from src import config
from src.preprocess import CLEAN_COLUMNS


class CatalogError(RuntimeError):
    """The parquet file is missing, unreadable, or not the expected shape."""


def split_cuisines(value: object) -> list[str]:
    if not isinstance(value, str):
        return []
    return [t.strip() for t in value.split(",") if t.strip()]


class Catalog:
    """The clean catalog plus the lookups the UI and filter need.

    Read-only after construction, so one instance can be shared by every
    Streamlit session in the process.
    """

    def __init__(self, df: pd.DataFrame):
        missing = [c for c in CLEAN_COLUMNS if c not in df.columns]
        if missing:  # edge case C-03
            raise CatalogError(
                f"Catalog is missing columns {missing}. Rerun: python -m src.preprocess"
            )
        if df.empty:  # edge case C-04
            raise CatalogError("Catalog has no rows. Rerun: python -m src.preprocess")

        self.df = df.reset_index(drop=True).copy()
        # Lowercase token sets for exact, case-insensitive cuisine matching.
        # Token equality, never substring: "Indian" must not match "North
        # Indian" (edge case P-25).
        self.df["_cuisine_keys"] = self.df["cuisines"].map(
            lambda v: frozenset(t.casefold() for t in split_cuisines(v))
        )

        self.locations: list[str] = sorted(
            self.df["location"].dropna().unique(), key=str.casefold
        )
        self._location_set = set(self.locations)

        spellings: dict[str, str] = {}
        for value in self.df["cuisines"]:
            for token in split_cuisines(value):
                spellings.setdefault(token.casefold(), token)
        # One entry per case-insensitive token (edge case C-09).
        self.cuisines: list[str] = sorted(spellings.values(), key=str.casefold)
        self._cuisine_keys = set(spellings)

    @classmethod
    def load(cls, path: Path | None = None) -> "Catalog":
        path = Path(path or config.DATA_PATH)
        if not path.exists():  # edge case C-01
            raise CatalogError(
                f"Catalog not found at {path}. Run: python -m src.preprocess"
            )
        try:
            df = pd.read_parquet(path)
        except Exception as exc:  # edge case C-02
            raise CatalogError(
                f"Could not read {path} ({exc}). Rerun: python -m src.preprocess"
            ) from exc
        return cls(df)

    def has_location(self, location: str) -> bool:
        return location in self._location_set

    def has_cuisine(self, cuisine: str) -> bool:
        return cuisine.strip().casefold() in self._cuisine_keys

    def __len__(self) -> int:
        return len(self.df)


@lru_cache(maxsize=1)
def get_catalog() -> Catalog:
    """Load once per process (edge case C-05). Restart the app after re-running preprocess."""
    return Catalog.load()
