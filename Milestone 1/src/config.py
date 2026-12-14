"""Central configuration (architecture section 8).

Every tunable number lives here so the filter, the prompt builder, and the UI
labels all read the same values.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Paths are resolved against the project root, not the current working
# directory, so the app works no matter where it is launched from (edge case C-07).
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _env(name: str) -> str | None:
    """Read an environment variable, treating empty strings as unset (edge case L-13)."""
    value = os.getenv(name, "").strip()
    return value or None


def _resolve_path(raw: str) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else PROJECT_ROOT / path


# --- Data -----------------------------------------------------------------

HF_DATASET = "ManikaSaini/zomato-restaurant-recommendation"
HF_SPLIT = "train"
DATA_PATH = _resolve_path(_env("DATA_PATH") or "data/restaurants.parquet")

# --- Retrieval and results ------------------------------------------------

SLATE_SIZE = 15          # maximum candidates sent to the model
DEFAULT_LIMIT = 5        # cards returned by default
MAX_LIMIT = 10           # cards returned at most
MIN_RATING_DEFAULT = 3.5
RATING_MIN = 0.0
RATING_MAX = 5.0
ANYWHERE_LABEL = "Anywhere in Bangalore"
ALL_CUISINES_LABEL = "All cuisines"  # cuisine is optional; this skips the cuisine filter

# Cost for two people in INR, inclusive on both ends. `None` = no upper bound.
BUDGET_BANDS: dict[str, tuple[int, int | None]] = {
    "low": (0, 400),
    "medium": (401, 800),
    "high": (801, None),
}


def budget_label(band: str) -> str:
    """Human-readable label shared by the UI and empty-state messages."""
    low, high = BUDGET_BANDS[band]
    rupees = f"₹{low}+" if high is None else f"₹{low}–{high}"
    return f"{band.capitalize()} ({rupees} for two)"


def _check_bands() -> None:
    """Bands must be contiguous and non-overlapping (edge case O-03)."""
    ordered = list(BUDGET_BANDS.values())
    for (_, prev_high), (next_low, _) in zip(ordered, ordered[1:]):
        if prev_high is None or next_low != prev_high + 1:
            raise ValueError(f"BUDGET_BANDS are not contiguous: {BUDGET_BANDS}")
    if ordered[-1][1] is not None:
        raise ValueError("The last budget band must be open-ended.")


_check_bands()
if SLATE_SIZE < MAX_LIMIT:  # edge case O-04
    raise ValueError("SLATE_SIZE must be at least MAX_LIMIT.")

# --- LLM ------------------------------------------------------------------

# The provider is Groq, reached through its OpenAI-compatible endpoint, so the
# `openai` client is the only adapter (architecture section 3.5).
GROQ_BASE_URL = "https://api.groq.com/openai/v1"

# LLM_API_KEY takes precedence over GROQ_API_KEY (edge case L-02).
LLM_API_KEY = _env("LLM_API_KEY") or _env("GROQ_API_KEY")
# The model comes only from LLM_MODEL in .env. There is deliberately no
# built-in default: an unset model means no model call (the app falls back to
# catalog ranking) rather than silently spending tokens on a model you did not pick.
LLM_MODEL = _env("LLM_MODEL")
LLM_BASE_URL = _env("LLM_BASE_URL") or GROQ_BASE_URL  # empty -> Groq (edge case L-13)
# gpt-oss models reason before answering. At their default effort they spend the
# budget on reasoning and Groq's JSON check fails, forcing a second call. "low"
# gives valid JSON on the first call (~1,700 tokens). Sent only to gpt-oss models.
LLM_REASONING_EFFORT = _env("LLM_REASONING_EFFORT") or "low"
LLM_TEMPERATURE = 0.2
LLM_TIMEOUT_SECONDS = 30
LLM_MAX_RETRIES = 1
LLM_MAX_TOKENS = 2000  # room for a summary plus 10 explanations (edge case L-10)


def llm_configured() -> bool:
    """A model call needs both a key and an explicitly chosen model."""
    return LLM_API_KEY is not None and LLM_MODEL is not None


if __name__ == "__main__":
    print("PROJECT_ROOT:", PROJECT_ROOT)
    print("DATA_PATH:", DATA_PATH, "(exists)" if DATA_PATH.exists() else "(missing)")
    print("BUDGET_BANDS:", BUDGET_BANDS)
    print("SLATE_SIZE:", SLATE_SIZE)
    print("DEFAULT_LIMIT:", DEFAULT_LIMIT)
    print("MIN_RATING_DEFAULT:", MIN_RATING_DEFAULT)
    print("LLM_MODEL:", LLM_MODEL)
    print("LLM_BASE_URL:", LLM_BASE_URL)
    print("LLM key set:", llm_configured())
