# Implementation Plan

Phase-wise plan for the restaurant recommender described in [architecture.md](architecture.md). Each phase ends with something you can run or inspect before the next phase starts. Build in order. Later phases assume the earlier exit checks passed.

Milestone 1 scope stays inside the architecture: a local Bangalore catalog, hard filters, one LLM call per search, and grounded result cards. Accounts, review embeddings, live Zomato data, and other cities stay out.

## Phase 1 — Project scaffold

**Goal.** A runnable Python package with configuration and an empty app entry point.

**Work.**

- Create the layout from architecture section 7: `src/`, `data/`, `requirements.txt`, `.env.example`.
- Pin dependencies: `datasets`, `pandas`, `pyarrow`, `python-dotenv`, `openai` (OpenAI-compatible client), `streamlit`.
- Add `src/config.py` with the settings from architecture section 8: data path, slate size 15, default limit 5, default minimum rating 3.5, and the budget bands (Low 0–400, Medium 401–800, High 801+).
- Load `LLM_API_KEY`, `LLM_MODEL`, and optional `LLM_BASE_URL` from the environment. `.env.example` lists the names and leaves the key blank.
- Add `src/__init__.py` and a placeholder `src/app.py` that starts Streamlit and prints that the catalog is not built yet.
- Add `data/.gitkeep`. Ignore `.env` and `data/restaurants.parquet` if the parquet file is large.

**Exit check.** `python -c "from src.config import BUDGET_BANDS, SLATE_SIZE"` prints the bands and `15`. `streamlit run src/app.py` opens the placeholder page.

## Phase 2 — Ingest and clean the catalog

**Goal.** One offline command that writes `data/restaurants.parquet` from the Hugging Face dataset.

**Work.** Implement `src/preprocess.py` as `python -m src.preprocess`.

1. Load the `train` split of `ManikaSaini/zomato-restaurant-recommendation`.
2. Parse `rate` into float `rating`. Treat missing, `NEW`, and `-` as null.
3. Parse `approx_cost(for two people)` into int `approx_cost_for_two` after removing commas.
4. Map `online_order` and `book_table` from `Yes`/`No` to booleans.
5. Strip whitespace on name, location, cuisines, rest type, liked dishes, and listed type.
6. Deduplicate on lowercase name + lowercase location. Keep the row with the highest `votes`. On a tie, keep the longer `dish_liked`.
7. Drop rows with a missing name or location.
8. Write only the clean columns: `name`, `location`, `cuisines`, `rating`, `votes`, `approx_cost_for_two`, `rest_type`, `listed_in_type`, `dish_liked`, `online_order`, `book_table`.

Leave `url`, `address`, `phone`, `reviews_list`, `menu_item`, and `listed_in(city)` out of the file. Print row count before and after deduplication, plus how many ratings and costs were null.

**Exit check.** The parquet file exists. Row count is well below 51,717. A sample row for a known place such as Onesta in Banashankari has a numeric rating, a numeric cost for two, and no review text. Neighborhood count is on the order of the source's 93 locations.

## Phase 3 — Catalog access and hard filters

**Goal.** Given preferences, return at most 15 restaurants that already satisfy location, cuisine, rating, and budget.

**Work.**

- `src/catalog.py` loads the parquet once per process and exposes sorted unique locations and cuisine tokens (split `cuisines` on commas).
- Add the domain types from architecture section 6 as dataclasses or typed dicts in `src/models.py`: `Preferences`, `Candidate`, `Recommendation`, `RecommendationResponse`.
- `src/filters.py` applies every hard rule from architecture section 3.3:
  - Neighborhood equality when location is set. `None` means anywhere in Bangalore.
  - Cuisine token match, case-insensitive.
  - Rating greater than or equal to `min_rating`. Null ratings drop out.
  - Cost inside the selected budget band. Null costs drop out.
- Score remaining rows with `rating * log(1 + votes)` and return the top `SLATE_SIZE`.
- Validate preferences before filtering: budget is one of the three bands, cuisine is non-empty, minimum rating is between 0 and 5, limit is 1 to 5. Return a field-level error and do not scan when validation fails.

**Exit check.** Run the filter without a model, using the illustrative request from the architecture: Banashankari, Medium, Italian, minimum rating 4.0. Every returned row is in Banashankari, lists Italian, rates at least 4.0, and costs between 401 and 800. The list length is at most 15 and is ordered by score. A second call with an impossible pair (a real neighborhood and a cuisine that neighborhood does not serve, or a minimum rating of 5 with budget Low) returns zero rows.

## Phase 4 — Prompt, model call, and grounding

**Goal.** One chat call that ranks a slate, and a validator that refuses restaurants the model was not given.

**Work.**

- `src/prompt.py` builds the system and user messages from architecture section 3.4. The user message includes the preference object, the slate JSON (no address, phone, URL, reviews, or menu), the result count, and the JSON schema `{summary, recommendations: [{name, explanation}]}`.
- The system message states that every name must come from the slate and that explanations may cite only fields on that row.
- `src/llm.py` exposes `LLMClient.complete(system, user) -> str`. Use temperature 0.2, JSON response format when the endpoint supports it, a 30-second timeout, and one retry on timeout or HTTP 429/5xx. Read the key and model from config.
- `src/validate.py` parses the text, strips one Markdown fence if present, drops names that are not an exact slate match, drops duplicates, and truncates to `limit`. Join surviving names back to catalog rating, cost, cuisine, and location. If an explanation is missing, fill a one-sentence fallback from those catalog fields.

**Exit check.** A unit-level call with a fake model string that contains one real slate name, one invented name, and a fenced JSON block keeps only the real name and fills rating and cost from the catalog. A second call against the live model, using the Banashankari / Italian slate from Phase 3, returns 1 to 5 cards whose names all appear in that slate.

## Phase 5 — Recommendation service

**Goal.** One function the UI can call, with the fallback rules from architecture section 9.

**Work.** Implement `RecommendationService.recommend(preferences)` in `src/recommender.py`:

1. Validate preferences.
2. Build the slate.
3. If the slate is empty, return an empty response and the active constraints. Do not call the model.
4. Otherwise call the prompt builder and the LLM client.
5. Validate and join catalog fields.
6. On timeout, HTTP error, non-JSON, or an empty recommendation list, return the slate in score order with fallback explanations and `used_fallback=true`.
7. If some names were invalid but others remain, return the valid ones and leave `used_fallback` false.

**Exit check.** Three scripted calls:

- The Banashankari Italian request returns cards with catalog numbers and a summary.
- A request that matches nothing returns `candidate_count == 0` and does not require a successful model call.
- With `LLM_API_KEY` unset, the same Italian request still returns cards, `used_fallback` is true, and explanations are the catalog sentence.

## Phase 6 — Streamlit UI

**Goal.** A person can submit preferences and read the cards from the problem statement.

**Work.** Replace the placeholder in `src/app.py`.

- Load the catalog at startup. If the parquet file is missing, show `python -m src.preprocess` and stop.
- Form fields: location dropdown (neighborhoods plus "Anywhere in Bangalore"), budget (Low / Medium / High with the rupee ranges), cuisine dropdown built from catalog tokens plus a way to type a cuisine, minimum rating (default 3.5), optional additional preferences, and a result count defaulting to 5.
- On submit, call `RecommendationService.recommend` and render:
  - a constraint summary when nothing matched
  - the field error when validation fails
  - otherwise the summary, then cards with name, cuisine, rating, estimated cost for two, neighborhood, and explanation
- When `used_fallback` is true, show a short note that explanations came from the catalog because the model response was unavailable.
- Keep the API key and the raw prompt off the page.

**Exit check.** In the browser, submit the Banashankari / Medium / Italian / 4.0 request with a soft preference such as "quick bite with friends". The page shows up to five cards. Each card has a name, cuisine, rating, cost, and explanation. Change the budget or cuisine until nothing matches and confirm the page names the constraints and does not show unrelated restaurants.

## Phase 7 — Manual acceptance

**Goal.** The five checks listed in architecture section 10 all pass on the running app.

| # | Input | Expected |
| --- | --- | --- |
| 1 | Banashankari, Medium, Italian, rating ≥ 4.0 | Cards only from that neighborhood, cuisine, budget, and rating. Explanations mention a field from the row, such as a dish, cost, or restaurant type. |
| 2 | Anywhere in Bangalore, High, North Indian, rating ≥ 4.0 | Cards are not limited to one neighborhood. Cost for two is 801 or more. |
| 3 | A real neighborhood with a budget and cuisine combination that matches nothing | Empty state names location, budget, cuisine, and minimum rating. No model error is shown. |
| 4 | Anywhere, Medium, Cafe, rating ≥ 3.5, additional text "quick service" | Cards still obey the hard filters. The explanation or summary refers to the quick-service preference when the slate supports it. |
| 5 | Same as check 1 with the API key removed | Cards still render from the slate. The fallback note is visible. Rating and cost match the parquet row. |

Fix only defects these checks expose. Do not add accounts, vector search, or a second model during this phase.

**Exit check.** All five rows above pass, and `python -m src.preprocess` can be re-run without changing the app code.
