# Deployment plan: TasteFinder (Vercel + Railway)

The React frontend (`web/`) goes to **Vercel**. The FastAPI backend (`src/api.py`) goes to **Railway**.
The browser only ever talks to Vercel. Vercel forwards `/api/*` to Railway, so the frontend
code keeps its relative `/api/...` URLs and no CORS setup is needed.

```mermaid
flowchart LR
  B[Browser] -->|"/, /assets/*"| V[Vercel: web/dist static files]
  B -->|"/api/*"| V
  V -->|"rewrite /api/* (server-side proxy)"| R[Railway: uvicorn src.api:app]
  R --> P[(data/restaurants.parquet, in the image)]
  R -->|HTTPS| G[Groq LLM API]
```

## 1. Current state (what the plan has to account for)

| Fact | Consequence for deployment |
| --- | --- |
| The project is not a git repository yet. | Both Vercel and Railway deploy from GitHub, so it has to be pushed first (step 3). |
| The app lives in `Milestone 1/`, a folder name with a space. | Both platforms take a "root directory" setting. Spaces should work, but renaming to `milestone-1` avoids quoting problems in configs and CLIs. Optional. |
| `data/restaurants.parquet` is gitignored, but it is only about 380 KB. | Commit it. Otherwise Railway would have to run `python -m src.preprocess` at build time, which downloads about 574 MB from Hugging Face on every deploy. |
| `requirements.txt` included `datasets` and `streamlit`. | The API never imports either one (`src/preprocess.py` imports `datasets` lazily, only when the catalog is rebuilt). **Done:** `requirements.txt` is now the slim API list that Railway installs automatically, and the local-only packages moved to `requirements-dev.txt`. |
| `python -m src.api` binds `127.0.0.1:8000`. | Railway needs `0.0.0.0` and its `$PORT`. **Done:** `railway.json` starts uvicorn directly. |
| The frontend calls relative `/api/...` URLs. | The Vercel rewrite in step 5 keeps that working without code changes. |
| The model is only called when `LLM_API_KEY` and `LLM_MODEL` are both set. | Without them, production quietly uses the fallback ranking. Set both on Railway. |
| A single request can take more than 30 s (30 s LLM timeout plus 1 retry). | Check Vercel's proxy timeout before launch (section 8, risk R1). |

## 2. Target configuration

| | Frontend (Vercel) | Backend (Railway) |
| --- | --- | --- |
| Source | GitHub repo, root directory `Milestone 1/web` | Same repo, root directory `Milestone 1` |
| Build | `npm ci && npm run build` (Vite preset) | Railpack Python build; installs `requirements.txt` automatically |
| Output / start | `dist/` | `uvicorn src.api:app --host 0.0.0.0 --port $PORT` |
| Runtime | Node 20 LTS (build only) | Python 3.12 (matches local `.venv`) |
| Secrets | none | `LLM_API_KEY`, `LLM_MODEL` |
| Health check | n/a | `GET /api/options` returns 200 |
| URL | `https://<project>.vercel.app` | `https://<service>.up.railway.app` |

## 3. Step 1: prepare the repository

Run these from `z:\NextLeap AGB`.

1. **Check that no secrets will be committed.** `.env` is already in `Milestone 1/.gitignore`. Run `git status` before the first commit and confirm that `.env` is not listed.
2. **Stop ignoring the catalog.** (Done.) The line `data/restaurants.parquet` was removed from `Milestone 1/.gitignore`. `data/*.tmp` is still ignored.
3. **Add a root `.gitignore`.** (Done.) `z:\NextLeap AGB\.gitignore` ignores `.env*` (except `.env.example`), `.venv/`, `__pycache__/`, `node_modules/`, `dist/` and `.vscode/`. Add `stitch_tastefinder_ai_recommender_ui/` to it if the Stitch export should stay private.
4. **Create the repo and push it:**
   ```bash
   git init
   git add .
   git status          # confirm: no .env, no .venv, no node_modules; parquet IS listed
   git commit -m "Initial commit: TasteFinder recommender"
   git branch -M main
   git remote add origin https://github.com/<you>/<repo>.git
   git push -u origin main
   ```

## 4. Step 2: backend on Railway

### 4.1 Code and config changes (in `Milestone 1/`)

**`requirements.txt`** (changed, done): only the packages the API imports. Railway's Python builder installs this file on its own, so no custom build command is needed.
```
fastapi==0.115.6
uvicorn==0.34.0
pandas==2.2.3
pyarrow==18.1.0
python-dotenv==1.0.1
openai==1.58.1
```

**`requirements-dev.txt`** (new, done): everything for local work. Use `pip install -r requirements-dev.txt` on your machine.
```
-r requirements.txt
datasets==3.2.0      # python -m src.preprocess
streamlit==1.41.1    # streamlit run src/app.py
```

**`railway.json`** (new, done): build, start and health settings kept in code instead of in the dashboard.
```json
{
  "$schema": "https://railway.com/railway.schema.json",
  "build": { "builder": "RAILPACK" },
  "deploy": {
    "startCommand": "uvicorn src.api:app --host 0.0.0.0 --port $PORT",
    "healthcheckPath": "/api/options",
    "healthcheckTimeout": 60,
    "restartPolicyType": "ON_FAILURE",
    "restartPolicyMaxRetries": 3
  }
}
```

**`.python-version`** (new, done): pins the Python version.
```
3.12
```

**`src/api.py`**: no changes needed. When `web/dist` is missing (it is gitignored), the API serves the plain-JS page from `frontend/` at `/`. That is a handy direct check, but users will use the Vercel URL.

### 4.2 Railway setup

1. In Railway, choose **New Project → Deploy from GitHub repo** and select the repo.
2. Under **Service → Settings → Root Directory**, enter `Milestone 1`.
3. Under **Variables**, add:

   | Variable | Value | Notes |
   | --- | --- | --- |
   | `LLM_API_KEY` | your Groq key | From console.groq.com/keys. A secret; never put it in git. |
   | `LLM_MODEL` | e.g. `llama-3.3-70b-versatile` | Use the same model you test with locally. |
   | `LLM_BASE_URL` | leave unset | Defaults to Groq. |
   | `LLM_REASONING_EFFORT` | leave unset (`low`) | Only matters for gpt-oss models. |
   | `DATA_PATH` | leave unset | Defaults to `data/restaurants.parquet`. |

4. Under **Settings → Networking**, click **Generate Domain**. Note the URL, e.g. `https://tastefinder-api.up.railway.app`.
5. Deploy, then check:
   ```bash
   curl https://<service>.up.railway.app/api/options | head -c 200
   curl -X POST https://<service>.up.railway.app/api/recommend \
     -H "Content-Type: application/json" \
     -d '{"location":"","budget":"medium","cuisine":"","min_rating":4,"limit":3,"additional_preferences":""}'
   ```
   Expected results: `options` lists 93 locations and 107 cuisines. `recommend` returns `"used_fallback": false` and a non-empty `summary`. If `used_fallback` is `true`, the LLM variables are missing or wrong; the Railway logs show the reason (`llm:not_configured` and so on).

## 5. Step 3: frontend on Vercel

### 5.1 Config change (in `Milestone 1/web/`)

**`vercel.json`** (new, done; you still need to fill in the Railway domain): forward API calls to Railway.
```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "framework": "vite",
  "buildCommand": "npm run build",
  "outputDirectory": "dist",
  "rewrites": [
    { "source": "/api/:path*", "destination": "https://YOUR-RAILWAY-DOMAIN.up.railway.app/api/:path*" }
  ],
  "headers": [
    {
      "source": "/assets/(.*)",
      "headers": [{ "key": "Cache-Control", "value": "public, max-age=31536000, immutable" }]
    }
  ]
}
```
Replace `YOUR-RAILWAY-DOMAIN.up.railway.app` with the Railway domain from step 4.2.4 before deploying. Until you do, every `/api` call from Vercel fails. The app has a single page, so no SPA catch-all rewrite is needed.

`web/package.json` now has `"engines": { "node": ">=20" }` (done), so Vercel builds with a current Node version.

### 5.2 Vercel setup

1. In Vercel, choose **Add New → Project** and import the same GitHub repo.
2. Set **Root Directory** to `Milestone 1/web`. The framework should be detected as **Vite**.
3. Leave Build Command (`npm run build`) and Output Directory (`dist`) as detected.
4. No environment variables are needed. The Groq key stays on Railway only.
5. Deploy, then open `https://<project>.vercel.app`.

## 6. Step 4: verify end to end

| # | Check | Pass condition |
| --- | --- | --- |
| 1 | Open the Vercel URL | The TasteFinder page loads. The Location and Cuisine dropdowns are filled (so `/api/options` went through the rewrite). |
| 2 | Click "Date night in Indiranagar" | Skeleton cards appear, then 5 cards with an AI summary, not the amber fallback notice. |
| 3 | DevTools → Network | `/api/recommend` goes to the Vercel domain, returns 200, and shows no CORS errors. |
| 4 | Remove a filter chip | Search re-runs and the results update. |
| 5 | Pick Location: a quiet area, Cuisine: something rare, rating 4.8 | The empty state appears with suggestion chips. |
| 6 | Phone-width browser | The form collapses to the summary bar after a search. |
| 7 | Railway logs | One request per search, no tracebacks. |
| 8 | Time a cold search | Well under Vercel's proxy timeout (see R1). |

## 7. Ongoing operations

- **Deploys:** pushing to `main` redeploys both sides automatically. Vercel also makes a preview URL for every branch and PR. Those previews call the production Railway API, which is fine for this read-only app.
- **Rollback:** Vercel → Deployments → choose a previous deployment → *Promote to Production*. Railway → Deployments → choose a previous deployment → *Redeploy*.
- **Updating the catalog:** run `python -m src.preprocess` locally, run the tests, then commit the new `data/restaurants.parquet` and push. Railway redeploys with the new file.
- **Rotating the Groq key:** change `LLM_API_KEY` in Railway Variables. Railway restarts the service.
- **Logs:** use Railway → Service → Logs for the API. Vercel → Project → Logs shows rewrite and proxy errors.
- **Cost:** every search costs Groq tokens (about 1,700 per call for gpt-oss at low effort). Watch the usage page in the Groq console.

## 8. Risks and mitigations

| # | Risk | Mitigation |
| --- | --- | --- |
| R1 | **Proxy timeout.** Vercel limits how long an external rewrite can wait. A slow LLM call plus one retry could exceed it, and the user would see the "Something went wrong" error card. | Before launch, look up Vercel's current limit for external rewrites on your plan and time real searches (check 8). If they come close, either lower `LLM_TIMEOUT_SECONDS` in `src/config.py`, or have the frontend call Railway directly. That fallback needs a `VITE_API_BASE` prefix in `web/src/api.ts` and `CORSMiddleware` in `src/api.py` that allows only the Vercel domain. |
| R2 | **Open, unauthenticated LLM endpoint.** Anyone can call `/api/recommend` and spend your Groq quota. | Set a spending limit in the Groq console. If abuse shows up, add per-IP rate limiting (e.g. `slowapi`) to `/api/recommend`. |
| R3 | **Committed secrets.** | `.env` is gitignored. Check `git status` before every commit. If a key ever reaches GitHub, rotate it immediately. |
| R4 | **Railway sleeps or cold-starts** on the free or trial plan. The first request is slow while the catalog loads. | The catalog is small (about 380 KB), so loading takes about a second. Keep the health check on `/api/options` so a broken deploy never goes live. |
| R5 | **The folder name with a space** trips up a tool. | Rename `Milestone 1` to `milestone-1` and update both root-directory settings. |
| R6 | **The API docs are public** at `/api/docs` on the Railway domain. | That is harmless for this app. To hide them, set `docs_url=None` in `src/api.py`. |

## 9. Checklist

- [ ] Push the repo to GitHub with the parquet included and `.env` excluded
- [x] Slim `requirements.txt`, add `requirements-dev.txt`, `railway.json` and `.python-version`
- [ ] Create the Railway service: root `Milestone 1`, variables set, domain generated
- [ ] Railway checks pass: `/api/options` and `/api/recommend` return `used_fallback: false`
- [x] Add `web/vercel.json` and `engines.node` in `package.json`
- [ ] Replace `YOUR-RAILWAY-DOMAIN` in `web/vercel.json` with the real Railway domain
- [ ] Create the Vercel project: root `Milestone 1/web`
- [ ] All end-to-end checks in section 6 pass
- [ ] Groq spending limit set
- [ ] Proxy timeout confirmed against real search times (R1)
