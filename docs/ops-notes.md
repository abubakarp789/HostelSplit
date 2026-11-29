# HostelSplit Operations, Verification & Money Rules Notes

Detailed operational, verification, and domain-rule notes moved from `README.md`.

---

## Cloud Run & Google Cloud Configuration

- **Region & runtime**: Single Google Cloud Run container (`asia-south1`) serving FastAPI (`/api/*`) and the compiled React 19 / Vite 6 static bundle on the same origin with SPA fallback for `/h/{id}`.
- **Scaling & credit guardrails**: Configured for request-based billing with scale-to-zero (`--min-instances 0`, `--cpu-throttling`, `--max-instances 2`) and `$5` hackathon GCP credit budget alerts (`40%`, `80%`, `100%`).
- **Identity & credentials**: Cloud Run uses an attached service identity (`hostelsplit-runtime`, `roles/datastore.user`); local development uses Application Default Credentials (**ADC**). Zero service-account JSON key files are stored in the repository.
- **Database**: Google Cloud Firestore (Native mode), `(default)` database, single-document `households/{household_id}` model with server-side `@firestore.transactional` updates. Sample households (`is_sample: true`) are created in a single write with an `expireAt` UTC timestamp (`created_at + 7 days`) so a Firestore TTL policy can purge disposable sample documents automatically.
- **Security headers & guards**: `/api/*` sets `Cache-Control: no-store`; all responses set `Referrer-Policy: no-referrer` and `X-Frame-Options: DENY`. Mutation requests over `16 KB` return `422` (checked via `Content-Length` first and chunked stream counting otherwise). Public creation endpoints (`POST /api/households` and `POST /api/households/sample`) enforce an in-memory per-IP rate limit (`10` requests / `60s`, resolving client IP from the rightmost valid `X-Forwarded-For` entry) returning `429` with `Retry-After`.

### Firestore TTL Policy Command (Manual Setup)

To enable automatic cleanup of sample households via the `expireAt` timestamp field:

```powershell
gcloud firestore fields ttls update expireAt --collection-group=households --database="(default)" --enable-ttl --project=YOUR_GCP_PROJECT_ID
```

---

## Money & Settlement Rules Reference

- **Integer paisa everywhere**: PKR amounts are parsed strictly as decimal strings with at most 2 fractional digits into integer paisa (`PKR 1 = 100 paisa`; `1..100,000,000` paisa cap) — floating-point math is never used (`PKR 100.001` is rejected rather than rounded).
- **Equal split by `join_order`**: Selected participants are sorted by immutable `join_order` (`1..8`); quotient goes to all and `+1` paisa goes to the first `remainder` members (`PKR 100` among 3 -> `33.34`, `33.33`, `33.33`), summing strictly to the expense total.
- **Balances & breakdowns**: `balance = expenses paid − assigned shares + repayments sent − repayments received`. Positive means **gets back**; negative means **owes**. Archived members retain full history and appear in balances and settlements; sum of household balances is always `0`.
- **Relaxed repayments ("no money moves")**: Any positive integer amount up to `PKR 1,000,000` between two distinct household members is accepted; overpayments or reverse-direction entries trigger non-blocking warning metadata rather than blocking.
- **Suggested transfers**: Computed dynamically on read via Step 1 greedy debtor-to-creditor matching and sorted deterministically by sender `join_order` ascending (tie-broken by recipient `join_order`). Always labeled **Suggested transfers** (never "minimum" or "optimal").
- **Omitted stretch items**: Step 2 exact settlement solver, quick-add expense chips, Gemini chat-to-expense draft parser, and Cloud Monitoring uptime check were intentionally omitted from this MVP.

---

## Extended Verification Record (`2026-11-29`)

| Check | Exact command / target | Scope | Result |
|---|---|---|---|
| Full-cap Firestore sizing & scratch doc round trip | `uv run --no-sync python tools/measure_household_size.py` (in `backend/`) | 8 members, 200 expenses × 8 shares × 100-char titles, 200 repayments; live `hostelsplit_scratch` write/read/delete | **137,186 B / 1 MiB (13.08%)**, **426 / 40,000** index entries (**14,516** worst-case = **36.29%**); Firestore **ACCEPTED** |
| Mobile `360×740` browser check (`frontend/dist`) | Headless Chrome `360×740` walkthrough | Landing, sample expenses, balances, Ali breakdown, Escape close, delete cleanup | **`scrollWidth = 360` (`0` overflow)** on all 4 screens, **0 console/page errors** |
| Live `(default)` Firestore integration suite | `HOSTELSPLIT_RUN_INTEGRATION=1 uv run --no-sync pytest tests/integration/ -v` (in `backend/`) | Household isolation, simultaneous concurrent append, two sample docs, full-cap doc write/read (`test-` cleanup) | **`4 passed, 0 failed`** (`75.44s`; 1 Starlette warning; `0` leftover `test-` or `hostelsplit_scratch` docs) |
| Live Cloud Run URL `GET` & API core journey | `GET /api/health`, `/`, `/h/test` + live API journey on `https://hostelsplit-391620382008.asia-south1.run.app` | `3×` spaced `GET` probes + full throwaway core journey (2 sample + 1 normal household, deleted `204 -> 404`) | **Verified (`9/9` `HTTP 200`, security/cache headers present; live API core journey passed; `0` leftover docs)** |
