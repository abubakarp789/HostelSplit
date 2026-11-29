# HostelSplit

Shared roommate PKR expenses, explained — a mobile-first household expense ledger built for **Theme 04: Business & Financial Inclusion** at **GDG on Campus COMSATS Lahore — Problem to Product 2026**.

## Live Link & Repository

- **Live App**: `https://hostelsplit-391620382008.asia-south1.run.app` *(no login required)*
- **GitHub Repo**: `https://github.com/abubakarp789/HostelSplit`
- **Access & Cold Start**: No signup or password is needed — private households use `#token=` fragment links verified server-side via SHA-256 digests (no real tokens are published here). Cloud Run scales to zero when idle, so the first request may pause a few seconds.

## Try It in 30 Seconds

1. Open the live link and tap **Try a sample household** to launch an isolated fictional household (`Sample: Flat 4B` with **Ali**, **Bilal**, **Hina**).
2. In **Expenses**, inspect **Groceries** (`PKR 3,000`, all 3) and **Internet** (`PKR 1,200`, Ali & Bilal only), or tap **+ Add expense** to add an expense with participant checkboxes and a live share preview.
3. Open **Balances** and tap **Ali** (or any member) to inspect **Why do I owe this?** — showing paid amounts, assigned shares, and repayments reconciling to the exact rupee.
4. Under **Suggested transfers**, tap a transfer (or **Record a repayment**) to log a manual payment (**Recorded only — no money moves**).
5. Tap **Copy summary** to preview and copy a timestamped plain-text WhatsApp summary (private links are never included).

## The Problem & Who Faces It

Students sharing a hostel room or flat in Pakistan (2–8 roommates) typically track shared groceries, gas, and internet bills across WhatsApp messages, paper notes, or mental math. Confusion arises when expenses **exclude absent roommates** or **partial repayments** happen out of order, while general split apps often require every roommate to install an app and create an account.

Validation notes from an informal 4-question WhatsApp quick-check (`N = 4`) are documented honestly in [docs/validation.md](docs/validation.md) (`1 yes / 2 no / 1 ambiguous` on whether a shared link + summary helps; 2-person live bug-bash not yet conducted).

## Screenshots (`360×740` Mobile, Fictional Sample Data)

| Landing | Sample Expenses | Sample Balances | Why Do I Owe This? |
|---|---|---|---|
| ![Landing page](docs/screenshots/01-landing.png) | ![Sample expenses](docs/screenshots/02-sample-expenses.png) | ![Sample balances](docs/screenshots/03-sample-balances.png) | ![Ali breakdown](docs/screenshots/04-sample-breakdown.png) |

## Tech Stack

- **Frontend**: React 19 + Vite 6, plain mobile-first CSS (system fonts, zero UI or chart libraries).
- **Backend**: FastAPI (Python 3.12) serving `/api/*` and the compiled static bundle on one origin with SPA fallback for `/h/{id}`.
- **Database & Hosting**: Google Cloud Run (`asia-south1`) + Google Cloud Firestore (Native mode, `(default)` database, `@firestore.transactional` updates).
- **Money & Auth**: Pure-function integer paisa (`PKR 1 = 100 paisa`, no floats), deterministic `join_order` remainder, Step 1 greedy **Suggested transfers**, and constant-time SHA-256 capability token verification.

## Folder Structure

```text
HostelSplit/
├── Dockerfile
├── .env.example
├── docs/               # decisions.md, demo-script.md, ops-notes.md, validation.md, screenshots/
├── backend/
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py
│   │   ├── db/firestore_client.py
│   │   ├── routes/households.py
│   │   ├── schemas/households.py
│   │   ├── security/tokens.py
│   │   └── services/   # money, split, ledger, settlement, summary, snapshot
│   └── tests/          # unit, middleware, fake-DB API, integration/
└── frontend/
    ├── src/            # App.jsx, screens/, components/, services/, utils/, styles/
    └── tests/money.test.mjs
```

## Local Setup

Prerequisites: Python `>= 3.12` with [`uv`](https://docs.astral.sh/uv/), Node.js `>= 22`, and Google Cloud **ADC** (`gcloud auth application-default login`) if running against live Firestore (`.env.example` lists optional `GCP_PROJECT_ID`, `APP_ENV`, `PORT`).

```powershell
# 1. Backend dependencies & offline tests (no login required)
cd backend
uv sync --frozen
uv run --no-sync pytest -v

# 2. Frontend dependencies, unit tests & production build
cd ../frontend
npm ci
npm test
npm run build

# 3. Serve built frontend + FastAPI locally on http://127.0.0.1:8080 (requires ADC for Firestore)
cd ../backend
uv run --no-sync uvicorn app.main:app --host 127.0.0.1 --port 8080
```

## Tests

No login is required to run the offline suites or test **Try a sample household** live.

| Check | Command | Result (`2026-11-29`) |
|---|---|---|
| Backend unit, middleware & fake-DB API tests | `uv run --no-sync pytest -v` (in `backend/`) | **47 passed, 4 skipped** (integration gated), **0 failed** |
| Backend lint | `uv run --no-sync ruff check` (in `backend/`) | **All checks passed** |
| Frontend unit tests | `npm test` (in `frontend/`) | **14 passed, 0 failed** |
| Frontend lint & production bundle | `npm run lint && npm run build` (in `frontend/`) | **Exit 0** (`46` modules) |
| Live `(default)` Firestore integration suite *(gated)* | `HOSTELSPLIT_RUN_INTEGRATION=1 uv run --no-sync pytest tests/integration/ -v` (in `backend/`, requires ADC) | Opt-in live Firestore checks (`test-` cleanup) |
| Live HTTP smoke test | `uv run --project backend --no-sync python scripts/smoke.py https://hostelsplit-391620382008.asia-south1.run.app` | Health, sample, add expense, balances, delete (`PASS`/`FAIL`) |

Extended checks (Firestore 1 MiB sizing/index check, `360×740` mobile check, and Cloud Run verification) are recorded in [docs/ops-notes.md](docs/ops-notes.md).

## Known Limitations

- **Cold starts & rate limiting**: Scale-to-zero Cloud Run adds a few seconds after idle periods; rate limiting is omitted in this prototype.
- **Concurrency & storage**: Separate concurrent additions retry in Firestore transactions, while simultaneous edits to the same expense are last-writer-wins; `localStorage` saves links for convenience rather than acting as a vault.
- **Prototype caps & offline**: Enforced at **8 lifetime members**, **200 retained expenses**, **200 retained repayments**, `PKR 1,000,000` per entry, and `16 KB` per mutation; requires network connectivity (`503` stale warning offline) and does not transfer or verify real money.

## AI-Assistance Disclosure

**Antigravity** (AI coding assistant) drafted implementation code, tests, and documentation against `HostelSplit_Project_Plan_v3.md` under continuous human direction, diff-by-diff review, verification, and manual git/deployment approval.
