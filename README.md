# HostelSplit

Shared roommate PKR expenses, explained — a mobile-first household expense ledger built for **Theme 04 — Business & Financial Inclusion** at **GDG on Campus COMSATS Lahore — Problem to Product 2026**.

HostelSplit helps 2–8 roommates track who paid, who actually shared each expense, and what manual repayments have been recorded, with an itemized **"Why do I owe this?"** breakdown and a plain-text WhatsApp-ready settlement summary. **No money moves inside the app.**

---

## Live Demo and Repository

- **Public Cloud Run URL**: `https://hostelsplit-391620382008.asia-south1.run.app` *(no login required)*
- **GitHub Repository**: `https://github.com/abubakarp789/HostelSplit`
- **Cold-start note**: Cloud Run is configured to scale to zero (`--min-instances 0`, `--cpu-throttling`, `--max-instances 2`) to stay within the hackathon $5 Google Cloud credit budget, so the first request after an idle period may pause for a few seconds.
- **No public tokens**: Household access uses private fragment links (`/h/{id}#token=...`) verified server-side against SHA-256 hashes. No real private household link or token is published in this repository or its screenshots.

---

## Problem and Who It Is For

Students sharing a hostel room or flat in Pakistan often track shared groceries, internet bills, gas, and utilities across informal WhatsApp messages, paper notes, or spreadsheets. Disagreements usually happen not because arithmetic is impossible, but because **selective participation** (e.g., someone was away or skipped the internet bill), **partial repayments**, and **who paid vs. who shared** get buried in chat history.

- **Target users**: Small trusted groups of 2–8 student roommates tracking shared expenses in PKR while online.
- **Comparison with existing tools**: General split apps (Splitwise, Tricount, Settle Up) and manual spreadsheets/WhatsApp notes work well for recurring social groups, but often require everyone to install an app or sign up, or lack a one-screen equation reconciling expenses paid, shares, repayments, and household-wide transfer suggestions for quick group-chat paste. HostelSplit narrows intentionally to a single shared private-link ledger with zero individual accounts.

---

## Validation

- **Anonymous 5-question student-chat poll**: `N = [TODO: fill exact response count N]` responses collected between `[TODO: start timestamp PKT]` and `[TODO: cutoff timestamp PKT]` across `[TODO: chat channel(s)]`. See [docs/validation.md](docs/validation.md) for exact question wording and aggregate counts (`[TODO: fill Q1–Q5 tallies and consented quotes]`).
- **Convenience-sample limitation**: An informal chat poll is a small convenience sample and cannot be generalized to all Pakistani students. **"Not yet validated beyond `[TODO: N]` poll responses."**
- **2-person live bug-bash**: `[TODO: record uncoached live bug-bash completion outcomes, exact confusion points, and fixes/deferrals]`
- **Organizer confirmation**: `[TODO: record organizer reply]`
- **First-hand observation**: `[TODO: include brief personal note only if applicable; otherwise omit]`

---

## What Works and Try the Sample Household

All core MVP slices are shipped:

- **One-click Sample Household (`POST /api/households/sample`)**: Click **Try a sample household** on the landing page to create a fresh, isolated, disposable fictional household (`is_sample: true`) clearly labeled **Fictional sample** — edits affect nobody else.
- **Household & Members**: Create a household (2–8 roommates), save to device `localStorage` ("Households on this device"), share fragment links, paste-link recovery prompt when visiting `/h/{id}` without a token, neutral `404` on invalid links, and transactional add/rename/archive/restore members (cap 8 lifetime).
- **Selected-Participant Expenses**: Add, edit, and soft-delete expenses (`1`–`100,000,000` paisa, PKT date bounds `2020-01-01..today`, cap 200 retained) with live share preview naming included and excluded roommates and explaining deterministic 1-paisa remainders.
- **Explainable Balances & Relaxed Repayments**: Tap any member in **Balances** to open **Why do I owe this?** (paid, assigned shares, repayments sent, repayments received, resulting net, and direct links to expense detail). Record any positive repayment between two distinct household members (**Recorded only — no money moves**), with gentle non-blocking warnings for overpayments or reverse-direction payments, plus **Void** with confirmation (no in-place edit; cap 200 retained).
- **Suggested Transfers & WhatsApp Summary**: Deterministic Step 1 greedy matching labeled **Suggested transfers** (ordered by sender `join_order`, never called "minimum"), plus **Copy summary** (refreshes snapshot first, excludes private links, copies via Clipboard API with manual text-selection fallback).
- **Settings & App-Level Delete**: Member management, reveal/copy invite link, localStorage honesty notice, **Remove from this device**, and **Delete household** (`204` -> subsequent visits return neutral `404`).

*(Omitted stretch items not shipped in this release: Step 2 exact settlement solver, quick-add expense chips, Gemini chat-to-expense draft parser, and Cloud Monitoring uptime check.)*

### Try the Complete Journey (Worked Sample Walkthrough)

1. Open the app (no signup required) and tap **Try a sample household** (`Sample: Flat 4B` with **Ali**, **Bilal**, **Hina**).
2. In **Expenses**, inspect **Groceries** (`PKR 3,000`, paid by Ali, shared by all three: `PKR 1,000` each) and **Internet** (`PKR 1,200`, paid by Bilal, shared only by Ali & Bilal — Hina excluded: `PKR 600` each).
3. Switch to **Balances**: after the pre-seeded **Hina → Ali** `PKR 500` recorded repayment, balances are **Ali `+PKR 900 — gets back`**, **Bilal `−PKR 400 — owes`**, **Hina `−PKR 500 — owes`** (sum `PKR 0`).
4. Tap **Ali** to view **Why do I owe this?** (`+PKR 3,000` paid − `PKR 1,600` shares + `PKR 0` sent − `PKR 500` received = `+PKR 900`).
5. Under **Suggested transfers**, transfers appear in sender `join_order`: **1st: Bilal → Ali `PKR 400`**, **2nd: Hina → Ali `PKR 500`**. Tap **Copy summary** to preview and copy the timestamped WhatsApp text.

### Phone-Sized Screenshots (`360×740`, Fictional Sample Data, No Tokens)

| Landing (`01-landing.png`) | Sample Expenses (`02-sample-expenses.png`) | Sample Balances (`03-sample-balances.png`) | Why Do I Owe This? (`04-sample-breakdown.png`) |
|---|---|---|---|
| ![Landing page at 360x740](docs/screenshots/01-landing.png) | ![Fictional sample expenses at 360x740](docs/screenshots/02-sample-expenses.png) | ![Fictional sample balances at 360x740](docs/screenshots/03-sample-balances.png) | ![Ali breakdown equation at 360x740](docs/screenshots/04-sample-breakdown.png) |

---

## Architecture and Tech Stack

- **Runtime**: Single **Google Cloud Run** container (`asia-south1`) running **FastAPI** (`Python 3.12`) serving `/api/*` and the compiled **React 19 + Vite 6** static bundle on the same origin with SPA fallback for `/h/{id}`.
- **Database**: **Google Cloud Firestore (Native mode)** using only the `(default)` database (`households/{household_id}` single-document model with server-side `@firestore.transactional` updates).
- **Google Cloud & Credit Acknowledgment**: Built on Google Cloud (**Cloud Run**, **Cloud Firestore**, **Cloud Build**, **Artifact Registry**, and **Cloud Logging**) within the hackathon-provided **$5 Google Cloud credit budget** (`$5` Billing alerts configured at `40%`, `80%`, and `100%`; request-based billing, zero idle instances, `--max-instances 2`).
- **Security & Privacy Model**: 32-byte random capability tokens stored in Firestore only as SHA-256 hex digests and compared in constant time (`hmac.compare_digest`), delivered via `#token=...` fragments, persisted to `localStorage` as convenience (not a secure vault), and sent as `Authorization: Bearer`. Production uses Cloud Run attached service identity (`hostelsplit-runtime`, `roles/datastore.user`); local dev uses Application Default Credentials (**ADC**), with zero service-account JSON key files anywhere.

---

## Money and Settlement Rules

- **Integer paisa everywhere**: PKR amounts are parsed strictly as decimal strings with at most 2 fractional digits into integer paisa (`PKR 1 = 100 paisa`; `1..100,000,000` paisa cap) — floating-point math is never used (`PKR 100.001` is rejected rather than rounded).
- **Equal split by `join_order`**: Selected participants are sorted by immutable `join_order` (`1..8`); quotient goes to all and `+1` paisa goes to the first `remainder` members (`PKR 100` among 3 -> `33.34`, `33.33`, `33.33`), summing strictly to the expense total.
- **Balances & breakdowns**: `balance = expenses paid − assigned shares + repayments sent − repayments received`. Positive means **gets back**; negative means **owes**. Archived members retain full history and appear in balances and settlements; sum of household balances is always `0`.
- **Relaxed repayments ("no money moves")**: Any positive integer amount up to `PKR 1,000,000` between two distinct household members is accepted; overpayments or reverse-direction entries trigger non-blocking warning metadata rather than blocking.
- **Suggested transfers**: Computed dynamically on read via Step 1 greedy debtor-to-creditor matching and sorted deterministically by sender `join_order` ascending (tie-broken by recipient `join_order`). Always labeled **Suggested transfers** (never "minimum" or "optimal").

---

## Project Structure and Local Setup

```text
HostelSplit/
├── Dockerfile
├── .env.example
├── docs/
│   ├── decisions.md
│   ├── demo-script.md
│   ├── validation.md
│   └── screenshots/
├── backend/
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── tools/measure_household_size.py
│   ├── app/
│   │   ├── main.py
│   │   ├── db/firestore_client.py
│   │   ├── routes/households.py
│   │   ├── schemas/households.py
│   │   ├── security/tokens.py
│   │   └── services/ (money, split, ledger, settlement, summary, snapshot)
│   └── tests/ (unit, middleware, fake-DB API, integration/)
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    ├── src/ (App, screens/, components/, services/, utils/, styles/)
    └── tests/money.test.mjs
```

### Prerequisites & Local Run (No Key Files, Uses ADC)

- Python `>= 3.12` with [`uv`](https://docs.astral.sh/uv/), Node.js `>= 22`, and Google Cloud **ADC** (`gcloud auth application-default login`) if connecting to `(default)` Firestore locally.
- Non-secret runtime variables in `.env.example`: `GCP_PROJECT_ID` (optional project ID override for ADC), `APP_ENV`, `PORT`.

```powershell
# Backend deps & tests (offline via fake DB)
cd backend
uv sync --frozen
uv run --no-sync pytest -v

# Frontend deps, unit tests & production build
cd ../frontend
npm ci
npm test
npm run build

# Serve built frontend + FastAPI locally on http://127.0.0.1:8080 (requires ADC for live Firestore)
cd ../backend
uv run --no-sync uvicorn app.main:app --host 127.0.0.1 --port 8080
```

---

## Testing

No login is required to test the live app (`Try a sample household`) or run the offline unit/API suites.

| Check | Exact command | Scope & date (`2026-11-29`) | Result |
|---|---|---|---|
| Backend pure-function, middleware & fake-DB API tests | `uv run --no-sync pytest -v` (in `backend/`) | Pure money engine, headers/16 KB guard, health 200/503, member/expense/repayment/sample/summary/delete routes (`no login required`) | **40 passed, 4 skipped** (integration gated), **0 failed** |
| Frontend money & warning pure functions | `npm test` (`node --test tests/*.test.mjs`, in `frontend/`) | Decimal parsing, join-order remainder (`33.34`/`33.33`/`33.33`), tiny splits (`0.01`/`0`/`0`), `100.001` rejection, repayment warnings | **5 passed, 0 failed** |
| Frontend production bundle | `npm run build` (`vite build`, in `frontend/`) | Zero external font/CDN URLs, zero `console.log` | **Exit 0** (`41` modules) |
| Full-cap Firestore sizing & scratch doc round trip | `uv run --no-sync python tools/measure_household_size.py` | 8 members, 200 expenses × 8 shares × 100-char titles, 200 repayments; live `hostelsplit_scratch` write/read/delete | **137,186 B / 1 MiB (13.08%)**, **426 / 40,000** index entries (**14,516** worst-case = **36.29%**); Firestore **ACCEPTED** |
| Mobile `360×740` Playwright/Chrome check (`frontend/dist`) | Headless Chrome `360×740` walkthrough | Landing, sample expenses, balances, Ali breakdown, Escape close, delete cleanup | **`scrollWidth = 360` (`0` overflow)** on all 4 screens, **0 console/page errors** |
| Live `(default)` Firestore integration suite | `HOSTELSPLIT_RUN_INTEGRATION=1 uv run --no-sync pytest tests/integration/ -v` | Household isolation, simultaneous concurrent append, two sample docs, full-cap doc write/read (`test-` cleanup) | **Written; gated (pending live run)** |
| Live Cloud Run URL `GET` smoke check | `GET /api/health`, `/`, `/h/test` on `hostelsplit-391620382008.asia-south1.run.app` | Revision `hostelsplit-00006-nr8` returned `200` right after deploy (`04:55 AM PKT`); later Phase 8 re-check at `14:09 PKT` returned `503` because project billing was disabled (`billingEnabled: false`) | **Requires billing re-enable on `hostelsplit-516108` in GCP Console** |

---

## Limitations, What Is Next, and AI-Assistance Disclosure

### Known Limitations

- **Cloud Run cold starts**: Scale-to-zero (`--min-instances 0`) saves $5 credits but adds a few seconds on first idle load.
- **Rate limiting omitted**: Intentionally excluded from this prototype to fit the solo hackathon schedule (Cloud Run `--max-instances 2` bounds container scaling).
- **Last writer wins on same-expense edits**: Concurrent additions of separate expenses/repayments retry cleanly in Firestore transactions; simultaneous edits to the exact same expense overwrite last-writer-wins (client refreshes snapshot after every write).
- **`localStorage` is convenience, not a vault**: Anyone sharing a device browser profile can read saved fragment links, and clearing browser data removes saved device links if the user has not backed them up elsewhere.
- **Prototype caps & Firestore limits**: Enforced at **8 lifetime members**, **200 retained expenses**, **200 retained repayments**, `PKR 1,000,000` per entry, and `16 KB` per mutation request (staying safely under Firestore's `1 MiB` document and `40,000` index-entry limits).
- **Online-only & no payment verification**: Requires network connectivity (`503` stale-snapshot warning when offline). **Recorded only — no money moves**; the app cannot verify whether an off-app payment actually occurred, and **Delete household** is app-level deletion rather than an immediate cloud backup erasure guarantee.

### What Is Next

- Re-enable/verify billing on `hostelsplit-516108`, execute the gated live `(default)` Firestore integration tests (`HOSTELSPLIT_RUN_INTEGRATION=1`), and complete the student-chat poll and 2-person uncoached live bug-bash (`docs/validation.md`).
- Prioritize post-hackathon polish based on real poll/bug-bash findings (e.g., Step 2 exact minimum-transfer solver, Cloud Monitoring uptime check within free tier, or subcollection storage if caps are raised).

### Honest Build Record & AI-Assistance Disclosure

- **Build record**: *"The empty GCP project and billing link were created at 28 November 2026, 1:49 PM PKT (08:49:31 UTC) with no code or application resources; the repository, Firestore, and Cloud Run resources were created after kickoff."*
- **AI-assistance disclosure**: **Antigravity** (AI coding assistant) drafted implementation code, tests, and documentation against `HostelSplit_Project_Plan_v3.md` under continuous human direction, diff-by-diff review, local/live verification, and manual git/deployment approval.
