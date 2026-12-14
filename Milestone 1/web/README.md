# TasteFinder web (React)

React + TypeScript + Vite version of the TasteFinder UI, ported from the Stitch design
(`../stitch_tastefinder_ai_recommender_ui`). It talks to the FastAPI service in `../src/api.py`.

Needs Node.js 18+ (LTS recommended): https://nodejs.org

## Develop (hot reload)

```bash
# terminal 1, from "Milestone 1"
.venv\Scripts\python -m src.api          # API on http://127.0.0.1:8000

# terminal 2, from "Milestone 1/web"
npm install
npm run dev                               # UI on http://localhost:5173, /api proxied to :8000
```

## Build and serve from FastAPI

```bash
cd web
npm run build                             # type-checks, then writes web/dist
cd ..
.venv\Scripts\python -m src.api           # now serves the React build at http://127.0.0.1:8000
```

`src/api.py` serves `web/dist` when it exists and falls back to the plain-JS page in `frontend/`.
Delete `web/dist` to go back to the old page.

## Structure

```
src/
  main.tsx                 entry: StrictMode + ToastProvider
  App.tsx                  page shell, options loading, Finder (form + results state)
  api.ts                   fetch wrappers, ApiError (0 = network, 503 = catalog missing)
  types.ts                 API shapes
  format.ts                ₹ / count / budget / rating helpers
  hooks/
    useOptions.ts          GET /api/options
    useRecommendations.ts  POST /api/recommend as a state machine; one request at a time
  components/
    Layout.tsx             AppBar, Hero, mobile SummaryBar, Footer
    PreferencesForm.tsx    the form
    Combobox.tsx           searchable, keyboard-accessible select (location, cuisine)
    Controls.tsx           Field, BudgetSegmented, RatingSlider, RatingPill, Stepper, ToggleChip
    RecommendationCard.tsx result card with "Read more"
    ResultStates.tsx       Initial, Loading, Results, Empty, Error, Unavailable states + filter bar
    Toasts.tsx             toast context
  styles.css               design tokens and component styles (dark theme)
```

All server and model text is rendered as React text nodes, never as HTML.
