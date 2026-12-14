"""Build the clean restaurant catalog (architecture section 4.2, plan phase 2).

Usage, from the `Milestone 1` folder:

    python -m src.preprocess

Downloads the Hugging Face Zomato dataset (cached after the first run), cleans
it, and writes `data/restaurants.parquet`. The app reads only that file.

The parsing helpers are pure functions so they can be tested without a network.
"""

from __future__ import annotations

import math
import os
import re
import sys
import unicodedata

import pandas as pd

from src import config

# Raw column -> clean column for the fields that survive.
RAW_COLUMNS = {
    "name": "name",
    "location": "location",
    "cuisines": "cuisines",
    "rate": "rate",
    "votes": "votes",
    "approx_cost(for two people)": "approx_cost",
    "rest_type": "rest_type",
    "listed_in(type)": "listed_in_type",
    "dish_liked": "dish_liked",
    "online_order": "online_order",
    "book_table": "book_table",
}

CLEAN_COLUMNS = [
    "name",
    "location",
    "cuisines",
    "rating",
    "votes",
    "approx_cost_for_two",
    "rest_type",
    "listed_in_type",
    "dish_liked",
    "online_order",
    "book_table",
]

# Comma-separated list columns: tokens are trimmed and re-joined with ", ".
LIST_COLUMNS = ["cuisines", "rest_type", "dish_liked"]

# --- Field parsers ----------------------------------------------------------

_RATE_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(?:/\s*5)?\s*$")


def parse_rating(raw: object) -> float | None:
    """`"4.1/5"`, `"4.1 /5"`, `"4.1"` -> 4.1. `NEW`, `-`, empty, junk, or out of range -> None."""
    if not isinstance(raw, str):
        return None
    match = _RATE_RE.match(raw)
    if not match:
        return None  # covers NEW, -, empty
    value = float(match.group(1))
    if not config.RATING_MIN <= value <= config.RATING_MAX:
        return None
    return round(value, 1)  # edge case P-33


def parse_cost(raw: object) -> int | None:
    """`"1,200"` -> 1200. Missing, unparseable, or non-positive -> None (edge cases D-21 to D-23)."""
    if raw is None or (isinstance(raw, float) and math.isnan(raw)):
        return None
    text = re.sub(r"[,\s₹]", "", str(raw))
    try:
        value = int(float(text))
    except ValueError:
        return None
    return value if value > 0 else None


def parse_votes(raw: object) -> int:
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return 0
    return max(value, 0)


def parse_bool(raw: object) -> bool:
    return isinstance(raw, str) and raw.strip().lower() == "yes"


def clean_text(raw: object) -> str | None:
    if not isinstance(raw, str):
        return None
    text = unicodedata.normalize("NFC", raw.strip())
    return text or None


def clean_list(raw: object) -> str | None:
    """Trim each comma-separated token and drop empty ones (edge case D-33)."""
    text = clean_text(raw)
    if text is None:
        return None
    tokens = [t.strip() for t in text.split(",") if t.strip()]
    return ", ".join(tokens) or None


# --- Mojibake repair ---------------------------------------------------------
#
# The source names were mis-decoded many times over. "Café" arrives as
# "Caf" + a run of U+FFFD / C1 controls / "Â" / "Ã" + "©". Only the last UTF-8
# continuation byte survives (0xA9 for é). All damaged names in this dataset
# are Latin-1 letters whose UTF-8 lead byte is 0xC3, so the letter is
# U+00C0 + (final byte - 0x80). Anything else is ambiguous and left unchanged.

_MOJIBAKE_RE = re.compile(r"[�\u0080-\u009fÂÃ]+([ -¿])")
_JUNK_RE = re.compile(r"[�\u0080-\u009f]")


def repair_mojibake(name: str) -> tuple[str, bool]:
    """Return (name, ok). `ok` is False when damage remains that could not be repaired."""
    if not _JUNK_RE.search(name):
        return name, True

    def _fix(match: re.Match) -> str:
        letter = chr(0xC0 + ord(match.group(1)) - 0x80)
        return letter if letter.isalpha() else match.group(0)

    repaired = _MOJIBAKE_RE.sub(_fix, name)
    if _JUNK_RE.search(repaired):
        return name, False  # ambiguous: keep the original untouched
    return unicodedata.normalize("NFC", repaired), True


# --- Pipeline ---------------------------------------------------------------


def _join_unique(values: pd.Series) -> str:
    seen = sorted({v for v in values if isinstance(v, str) and v})
    return ", ".join(seen)


def clean_frame(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Clean a raw dataset frame. Returns the clean catalog and a stats report."""
    missing = [c for c in RAW_COLUMNS if c not in raw.columns]
    if missing:  # edge case D-02
        raise ValueError(f"Source dataset is missing columns: {missing}")

    df = raw[list(RAW_COLUMNS)].rename(columns=RAW_COLUMNS).copy()
    stats: dict = {"rows_raw": len(df)}

    df["rating"] = df["rate"].map(parse_rating).astype("float64")
    df["approx_cost_for_two"] = df["approx_cost"].map(parse_cost).astype("Int64")
    df["votes"] = df["votes"].map(parse_votes).astype("int64")
    df["online_order"] = df["online_order"].map(parse_bool).astype(bool)
    df["book_table"] = df["book_table"].map(parse_bool).astype(bool)

    for col in ["name", "location", "listed_in_type"]:
        df[col] = df[col].map(clean_text)
    for col in LIST_COLUMNS:
        df[col] = df[col].map(clean_list)

    # Drop rows without identity *before* deduplicating, so null keys are never
    # grouped together (edge case D-47).
    before = len(df)
    df = df.dropna(subset=["name", "location"])
    stats["rows_dropped_missing_name_or_location"] = before - len(df)

    # Repair names before dedupe so repaired spellings merge (edge case D-32).
    repaired = df["name"].map(repair_mojibake)
    damaged = df["name"].map(lambda n: bool(_JUNK_RE.search(n)))
    df["name"] = repaired.map(lambda r: r[0])
    ok = repaired.map(lambda r: r[1])
    stats["names_repaired"] = int(df.loc[damaged & ok, "name"].nunique())
    stats["names_left_ambiguous"] = int(df.loc[~ok, "name"].nunique())

    # A restaurant is listed once per `listed_in(type)`. Keep every listing type
    # on the surviving row so soft preferences still see "Delivery, Dine-out"
    # (edge case D-46).
    key = [df["name"].str.lower(), df["location"].str.lower()]
    listed_types = df.groupby(key)["listed_in_type"].transform(_join_unique)
    df["listed_in_type"] = listed_types.replace("", None)

    # Highest votes wins, then longest dish_liked, then source order. The sort
    # is stable so reruns give identical output (edge case D-44).
    df["_dish_len"] = df["dish_liked"].fillna("").str.len()
    df["_k_name"] = key[0]
    df["_k_loc"] = key[1]
    df = df.sort_values(["votes", "_dish_len"], ascending=False, kind="mergesort")
    before = len(df)
    df = df.drop_duplicates(subset=["_k_name", "_k_loc"], keep="first")
    stats["rows_before_dedupe"] = before
    stats["rows_after_dedupe"] = len(df)

    df = (
        df[CLEAN_COLUMNS]
        .sort_values(["location", "name"], kind="mergesort")
        .reset_index(drop=True)
    )
    stats["null_ratings"] = int(df["rating"].isna().sum())
    stats["null_costs"] = int(df["approx_cost_for_two"].isna().sum())
    stats["neighborhoods"] = int(df["location"].nunique())
    stats["cuisine_tokens"] = len(
        {t for v in df["cuisines"].dropna() for t in v.split(", ")}
    )
    return df, stats


def load_raw() -> pd.DataFrame:
    """Load the source split without the heavy review and menu columns."""
    from datasets import load_dataset  # imported lazily: slow and network-bound

    ds = load_dataset(config.HF_DATASET, split=config.HF_SPLIT)
    keep = [c for c in ds.column_names if c in RAW_COLUMNS]
    return ds.select_columns(keep).to_pandas()


def write_atomic(df: pd.DataFrame, path) -> None:
    """Write to a temp file and rename, so the app never reads a partial file (edge case D-04)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, path)


def main() -> int:
    print(f"Loading {config.HF_DATASET} [{config.HF_SPLIT}] ...")
    try:
        raw = load_raw()
    except Exception as exc:  # edge case D-01: keep any existing parquet
        print(f"ERROR: could not load the dataset: {exc}", file=sys.stderr)
        return 1

    try:
        df, stats = clean_frame(raw)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    write_atomic(df, config.DATA_PATH)

    print(f"Rows in source:                  {stats['rows_raw']:,}")
    print(f"Dropped (no name or location):   {stats['rows_dropped_missing_name_or_location']:,}")
    print(f"Rows before deduplication:       {stats['rows_before_dedupe']:,}")
    print(f"Rows after deduplication:        {stats['rows_after_dedupe']:,}")
    print(f"Null ratings (NEW, -, missing):  {stats['null_ratings']:,}")
    print(f"Null costs:                      {stats['null_costs']:,}")
    print(f"Neighborhoods:                   {stats['neighborhoods']}")
    print(f"Cuisine tokens:                  {stats['cuisine_tokens']}")
    print(f"Names repaired (mojibake):       {stats['names_repaired']}")
    print(f"Names left unrepaired:           {stats['names_left_ambiguous']}")
    print(f"Wrote {config.DATA_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
