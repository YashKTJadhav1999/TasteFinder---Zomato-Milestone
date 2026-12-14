# Architecture: AI-Powered Restaurant Recommendation System

This document describes how Milestone 1 turns the Zomato restaurant catalog into ranked, explained recommendations. It follows the workflow in [problemStatement.md](problemStatement.md).

## 1. System summary

The application is a single Python service with a small web UI. A user states where they want to eat, a budget band, a cuisine, a minimum rating, and optional free-text preferences. The service filters the local restaurant catalog to a short candidate slate, asks an LLM to rank that slate and explain each pick, then renders the top results.

Hard constraints (location, cuisine, budget, minimum rating) are applied in code. The LLM ranks and writes explanations. It does not search the full catalog and it does not invent restaurants.

```mermaid
flowchart LR
  subgraph client [Client]
    UI[Streamlit UI]
  end
  subgraph app [Application]
    API[Recommendation service]
    Filter[Candidate filter]
    Prompt[Prompt builder]
    LLMClient[LLM client]
    Guard[Output validator]
  end
  subgraph data [Data]
    Raw[Hugging Face dataset]
    Clean[Clean catalog]
  end
  subgraph model [Model]
    LLM[Chat LLM]
  end

  Raw --> Clean
  UI --> API
  API --> Filter
  Filter --> Clean
  Filter --> Prompt
  Prompt --> LLMClient
  LLMClient --> LLM
  LLM --> Guard
  Guard --> API
  API --> UI
```

## 2. Design choices

| Choice | Decision | Why |
| --- | --- | --- |
| Runtime | Python 3.11+ | Dataset loading, filtering, and LLM calls stay in one language. |
| UI | Streamlit | One form and a results list cover the Milestone 1 display requirements. |
| Catalog | Local cleaned table, built once from Hugging Face | The raw file is about 574 MB and 51,717 rows. Request time should not re-download it. |
| Retrieval | Deterministic filters, then a scored slate of at most 15 rows | The model receives only restaurants that already match location, cuisine, budget, and rating. |
| Ranking | LLM re-rank of that slate | Explanations and soft preferences (family-friendly, quick service) need language understanding. |
| Model output | JSON matching a fixed schema | The UI renders fields directly and can reject unknown restaurant names. |
| Model provider | Groq, through one adapter behind `LLMClient` | Groq exposes an OpenAI-compatible chat API, so the `openai` client talks to it directly. Swapping the provider changes only the adapter. |

## 3. Runtime components

### 3.1 Streamlit UI

The UI is a form plus a result list. It holds no business rules.

Inputs:

- Location: neighborhood from the catalog, or "Anywhere in Bangalore"
- Budget: Low, Medium, or High
- Cuisine (optional): "All cuisines" (default) or one value from the catalog's cuisine vocabulary, in a searchable dropdown
- Minimum rating: number from 0 to 5, default 3.5
- Additional preferences: optional free text
- Result count: default 5, maximum 10

Each result card shows restaurant name, cuisine, rating, estimated cost for two, neighborhood, and the model-written explanation. A short summary sentence sits above the cards when the model returns one.

Empty filters, model failures, and validation failures render as a message in the same page. The raw prompt and raw model text stay in logs.

### 3.2 Recommendation service

`RecommendationService.recommend(preferences) -> RecommendationResponse` is the only entry point the UI calls. One request runs these steps in order:

1. Validate the preference object.
2. Ask the candidate filter for a slate.
3. If the slate is empty, return an empty response with a reason. Do not call the model.
4. Build the prompt from the preferences and the slate.
5. Call the LLM client.
6. Validate the JSON and drop any name that is not in the slate.
7. Join each surviving recommendation back to catalog fields (rating, cost, cuisine, location) so displayed numbers come from the catalog, not from the model.
8. Return the response.

### 3.3 Candidate filter

The filter reads the clean catalog and returns at most 15 restaurants.

Match rules, all of which must pass:

- **Location.** If the user picked a neighborhood, `location` equals that neighborhood. "Anywhere in Bangalore" skips this check. The catalog is Bangalore-only (93 neighborhoods such as Banashankari and Basavanagudi). A city such as Delhi has no rows, so the location control is filled from the catalog rather than from a free city list.
- **Cuisine.** Skipped when the user picks "All cuisines". Otherwise the user's cuisine appears as a comma-separated token in `cuisines`, compared case-insensitively. "Italian" matches "Cafe, Mexican, Italian".
- **Minimum rating.** Parsed rating is greater than or equal to the requested minimum. Rows with no usable rating are excluded.
- **Budget.** `approx_cost_for_two` falls inside the selected band.

Budget bands are cost for two people, in INR, chosen for this catalog:

| Band | Cost for two |
| --- | --- |
| Low | 0–400 |
| Medium | 401–800 |
| High | 801 and above |

After filtering, the slate is ordered by `rating * log(1 + votes)` descending and cut to 15. For "Anywhere in Bangalore", only the best-scoring branch of each restaurant name is kept, so a chain such as Onesta (13 branches) cannot fill the slate on its own. Vote count keeps a 4.9 rating from 2 votes from outranking a 4.4 rating from thousands of votes before the model sees the list.

Soft preferences are not hard filters. The prompt receives them as text, and each candidate row includes `rest_type`, `listed_in_type`, `dish_liked`, `online_order`, and `book_table` so the model can use them. Examples the prompt should understand:

- "family-friendly" aligns with casual dining, buffets, and broad cuisine lists
- "quick service" aligns with Quick Bites and lower-cost cafes

### 3.4 Prompt builder

The prompt has two parts.

**System.** The model is a restaurant recommender. It may recommend only names present in the candidate list. Explanations must cite fields that appear on that row (cuisine, cost, rating, votes, dishes, restaurant type, booking or online order). It returns JSON only.

**User.** Structured blocks:

- The preference object
- The candidate slate as a compact JSON array
- The output schema and the requested result count

Candidate objects sent to the model:

```json
{
  "name": "Onesta",
  "location": "Banashankari",
  "cuisines": "Pizza, Cafe, Italian",
  "rating": 4.6,
  "votes": 2556,
  "approx_cost_for_two": 600,
  "rest_type": "Casual Dining, Cafe",
  "listed_in_type": "Cafes",
  "dish_liked": "Farmhouse Pizza, Pasta, Paneer Tikka",
  "online_order": true,
  "book_table": true
}
```

`address`, `phone`, `url`, raw `reviews_list`, and `menu_item` are never placed in the prompt. Review text in this dataset reaches about 1.28 million characters on a single row.

### 3.5 LLM client

`LLMClient.complete(system, user) -> str` sends one chat completion and returns the message text.

Default call settings:

- Provider: Groq at `https://api.groq.com/openai/v1` (OpenAI-compatible)
- Model: whatever `LLM_MODEL` in `.env` names. There is no built-in default; if it is unset, no model call is made and the service falls back to catalog ranking.
- Temperature: 0.2
- Response format: JSON object when the endpoint supports it
- Timeout: 30 seconds
- Retries: one retry on timeout or HTTP 429/5xx

The API key is read from the environment (`LLM_API_KEY`, or `GROQ_API_KEY`; `LLM_API_KEY` wins when both are set). It is not stored in the repository.

### 3.6 Output validator

Expected model JSON:

```json
{
  "summary": "Short overview of the set.",
  "recommendations": [
    {
      "id": "c1",
      "name": "Onesta",
      "explanation": "Why this restaurant fits the stated preferences."
    }
  ]
}
```

Validation rules:

- The payload is a JSON object. If the model wraps it in Markdown fences, the validator strips one fence pair and parses again.
- `recommendations` is a list.
- Each item is joined to the slate by its slate `id` (`c1`, `c2`, ...), because names repeat across branches. A name alone is accepted only when exactly one slate row has it after trimming and case-folding. Unknown or ambiguous items are dropped.
- Duplicate names are dropped.
- The list is truncated to the requested count.
- `explanation` must be a non-empty string. A missing explanation is replaced with a single sentence built from catalog fields: cuisine, rating, and cost.
- Display fields (`cuisine`, `rating`, `estimated_cost_for_two`, `location`) are copied from the catalog row for that name.

If every recommendation is dropped, the service returns the top catalog-ordered candidates with the fallback explanation and a note that the model output could not be used.

## 4. Data architecture

### 4.1 Source

Source dataset: [ManikaSaini/zomato-restaurant-recommendation](https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation).

- Split: `train`
- Rows: 51,717
- Scope: Bangalore listings on Zomato
- Notable columns: `url`, `address`, `name`, `online_order`, `book_table`, `rate`, `votes`, `phone`, `location`, `rest_type`, `dish_liked`, `cuisines`, `approx_cost(for two people)`, `reviews_list`, `menu_item`, `listed_in(type)`, `listed_in(city)`

The same restaurant appears many times because Zomato lists it under more than one `listed_in(type)` and `listed_in(city)`. `rate` is a string such as `4.1/5`, and it can be `NEW`, `-`, or empty. Cost is a string that may contain commas.

### 4.2 Preprocessing pipeline

`data/preprocess.py` runs offline and writes `data/restaurants.parquet`. The app reads only the parquet file.

Steps:

1. Load the `train` split with the `datasets` library.
2. Parse `rate` into `rating` (float). Drop the numeric value when the string is missing, `NEW`, or `-`.
3. Parse `approx_cost(for two people)` into `approx_cost_for_two` (int). Remove commas. Leave null when the value is missing.
4. Normalize `online_order` and `book_table` from `Yes`/`No` to booleans.
5. Strip whitespace on `name`, `location`, `cuisines`, `rest_type`, `dish_liked`, and `listed_in(type)`.
6. Repair obvious encoding damage in names where it is a simple mojibake pattern. Leave the name unchanged when the repair is ambiguous.
7. Deduplicate on lowercase `name` + lowercase `location`. Keep the row with the highest `votes`. When votes tie, keep the row with the longest `dish_liked`.
8. Drop rows with a missing `name` or missing `location`.
9. Keep the columns listed below. Drop `url`, `address`, `phone`, `reviews_list`, `menu_item`, and `listed_in(city)`.

Clean catalog columns:

| Column | Type | Use |
| --- | --- | --- |
| `name` | string | Identity and display |
| `location` | string | Location filter and display |
| `cuisines` | string | Cuisine filter and display |
| `rating` | float, nullable | Minimum-rating filter and display |
| `votes` | int | Slate ordering |
| `approx_cost_for_two` | int, nullable | Budget filter and display |
| `rest_type` | string | Soft-preference context |
| `listed_in_type` | string | Soft-preference context |
| `dish_liked` | string | Prompt context |
| `online_order` | bool | Prompt context |
| `book_table` | bool | Prompt context |

Rows with a null rating stay in the file for inspection and are excluded by the minimum-rating filter. Rows with a null cost fail every budget band and therefore stay out of slates.

### 4.3 In-memory catalog

On startup the service loads the parquet file into a pandas DataFrame and keeps it for the process lifetime. Lookups for the location and cuisine dropdowns are the sorted unique values of those columns. There is no database in Milestone 1. The table is small after review text is removed, and the filters are single-request scans.

## 5. Request lifecycle

```mermaid
sequenceDiagram
  participant User
  participant UI as Streamlit UI
  participant Svc as Recommendation service
  participant Cat as Clean catalog
  participant LLM as LLM client

  User->>UI: Submit preferences
  UI->>Svc: recommend(preferences)
  Svc->>Cat: Filter and take top 15
  alt No candidates
    Svc-->>UI: Empty result and reason
  else Candidates found
    Svc->>LLM: System prompt + slate JSON
    LLM-->>Svc: JSON text
    Svc->>Svc: Validate names and join catalog fields
    Svc-->>UI: Summary + recommendation cards
  end
  UI-->>User: Render cards
```

Illustrative request:

- Location: Banashankari
- Budget: Medium (401–800)
- Cuisine: Italian
- Minimum rating: 4.0
- Additional preferences: good for a quick bite with friends

The filter keeps Banashankari restaurants whose cuisine list contains Italian, whose rating is at least 4.0, and whose cost for two is 401–800. The model then orders that slate and explains the top five. A card for a matching restaurant shows its catalog rating and cost, plus an explanation that can mention dishes or restaurant type from the slate row.

## 6. Domain types

```text
Preferences
  location: str | None          # None means anywhere in Bangalore
  budget: "low" | "medium" | "high"
  cuisine: str | None           # None means all cuisines
  min_rating: float
  additional_preferences: str   # may be empty
  limit: int                    # 1 to 10

Candidate
  catalog columns in section 4.2
  score: float                  # rating * log(1 + votes)

Recommendation
  name: str
  location: str
  cuisine: str
  rating: float
  estimated_cost_for_two: int
  explanation: str

RecommendationResponse
  summary: str
  recommendations: list[Recommendation]
  candidate_count: int
  used_fallback: bool
```

## 7. Repository layout

```text
Milestone 1/
  docs/
    problemStatement.md
    architecture.md
  data/
    restaurants.parquet          # generated, not committed if large
  src/
    config.py                    # paths, budget bands, slate size, model name
    preprocess.py                # Hugging Face -> parquet
    catalog.py                   # load parquet, unique locations and cuisines
    filters.py                   # hard filters and slate scoring
    prompt.py                    # system and user prompt
    llm.py                       # provider adapter
    validate.py                  # JSON parse and name grounding
    recommender.py               # RecommendationService
    app.py                       # Streamlit UI
  requirements.txt
  .env.example                   # LLM_API_KEY, LLM_MODEL, LLM_BASE_URL
```

`preprocess.py` is a command: `python -m src.preprocess`. The Streamlit app assumes `data/restaurants.parquet` already exists and tells the user to run preprocessing when the file is missing.

## 8. Configuration

| Setting | Default | Purpose |
| --- | --- | --- |
| `DATA_PATH` | `data/restaurants.parquet` | Clean catalog |
| `LLM_BASE_URL` | `https://api.groq.com/openai/v1` | Groq's OpenAI-compatible endpoint |
| `LLM_MODEL` | none (required) | Chat model name; the only model the app calls |
| `LLM_API_KEY` | environment only | Authentication |
| `SLATE_SIZE` | 15 | Maximum candidates in the prompt |
| `DEFAULT_LIMIT` | 5 | Cards returned by default |
| `MAX_LIMIT` | 10 | Cards returned at most |
| `MIN_RATING_DEFAULT` | 3.5 | Form default |

Budget band edges live in `config.py` next to the filter so the UI labels and the filter use the same numbers.

## 9. Failure behavior

| Situation | Behavior |
| --- | --- |
| Parquet file missing | UI shows the preprocess command. No model call. |
| Preferences fail validation | UI shows which field to correct. No model call. |
| Filter returns zero rows | UI says no restaurants matched and names the active constraints. No model call. |
| Model timeout or HTTP error after the retry | UI shows the slate in catalog score order with fallback explanations. `used_fallback` is true. |
| Model returns non-JSON | Same fallback as a transport failure. |
| Model names a restaurant outside the slate | That item is removed. Remaining items are shown. |
| Model returns an empty list | Fallback to the top of the slate. |

Catalog numbers on a card always come from the parquet row. The model contributes the summary and the explanations.

## 10. Boundaries for Milestone 1

Included:

- One-time ingest and clean of the Hugging Face Zomato dataset
- Preference form
- Hard filtering and a scored candidate slate
- One LLM call per search for ranking and explanations
- Grounded result cards

Left for a later milestone:

- User accounts, saved searches, and history
- A vector index over review text
- Live Zomato API data or cities outside Bangalore
- Multi-agent planning, tool calling, or a separate reranker model
- Automated evaluation beyond a manual check of a few preference sets

A manual check for this milestone is five preference sets: a tight neighborhood plus cuisine, a broad "anywhere" search, a budget that matches nothing, a soft preference such as "quick service", and a run with the API key removed to confirm the fallback path.
