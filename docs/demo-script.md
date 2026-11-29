# HostelSplit Demo & Submission Kit

## 2–3 Minute Live Demo Script

Use fictional names and data only; never show real personal data, private household tokens, or `#token=` URLs on screen.

> **Cold-start note**: Because Cloud Run scales to zero under request-based billing (`--min-instances 0`, `--cpu-throttling`) to stay inside the $5 credit budget, the first visit after idle periods may take a few seconds. Warm the URL right before presenting or mention this trade-off honestly on the first click.

| Time | Action | Spoken point |
|---|---|---|
| `0:00–0:20` | Show the clean landing page (including **Try a sample household** and **Households on this device**) | "Roommates often need a shared explanation of expenses, not another payment app. HostelSplit is a lightweight PKR ledger on Google Cloud Run and Firestore with a summary ready for the household chat." *(Mention `N = 4` informal WhatsApp quick-check honestly — skeptical `1 yes / 2 no / 1 ambiguous` on summary — and note live user testing has not yet been conducted.)* |
| `0:20–0:40` | Click **Try a sample household** (or open a fresh Ali/Bilal/Hina household via invite link in a second browser) | "Judges can click **Try a sample household** for a disposable fictional household with no signup required. Each household uses a private capability link saved to `localStorage` for convenience and synced through Firestore across browsers." |
| `0:40–1:10` | Show Ali's `PKR 3,000` **Groceries** (shared by all 3) and Bilal's `PKR 1,200` **Internet** (Ali & Bilal only; Hina excluded) | "Participants are explicit on every expense — Hina is excluded from the internet bill, and all splits use exact integer paisa." |
| `1:10–1:35` | Open the **Balances** tab and tap **Ali** for **Why do I owe this?** | "Before repayment, Ali gets back PKR 1,400; after Hina's PKR 500 repayment, Ali gets back PKR 900. Tapping Ali shows every expense paid, assigned share, and repayment received reconciling to the exact rupee." |
| `1:35–1:55` | Show the recorded `Hina → Ali PKR 500` repayment and the **Record a repayment** dialog (including non-blocking warning on overpayment) | "Repayments can be recorded flexibly between any two roommates — **Recorded only — no money moves**. Overpayments show a gentle non-blocking warning instead of locking the ledger." |
| `1:55–2:15` | Show **Suggested transfers** (`Bilal → Ali PKR 400`, `Hina → Ali PKR 500`) and tap **Copy summary** | "Suggested transfers are ordered deterministically by sender `join_order`. One tap refreshes the snapshot and opens a timestamped plain-text WhatsApp summary with no private link included." |
| `2:15–2:35` | Open **Settings** -> **Members** / **Delete household** | "Both browsers read the same `(default)` Firestore document through one Cloud Run container — nothing is trapped in local storage, and disposable households can be deleted cleanly from Settings." |
| `2:35–2:55` | Show `README.md`, test counts & honest limitations | "This prototype runs inside a $5 GCP credit budget with scale-to-zero cold starts, 8-member / 200-item caps, trusted link holders, online-only access, and omitted rate limiting." |

*(State clearly when presenting that **Try a sample household** uses pre-seeded fictional data rather than typing entries live.)*

---

## Optional Five-Slide Outline

1. **Problem & Target Household**: 2–8 student roommates tracking shared PKR expenses; informal WhatsApp quick-check (`N = 4`, skeptical evidence on summary; live user testing not yet conducted — see `docs/validation.md`).
2. **Core Journey**: One-click fictional sample household -> selected-participant expenses -> **Why do I owe this?** -> relaxed manual repayments -> WhatsApp summary.
3. **Mobile Screenshots (`360×740`)**: `docs/screenshots/01-landing.png` through `04-sample-breakdown.png` (fictional Ali/Bilal/Hina data only, zero tokens).
4. **Google Cloud Architecture & Trust Model**: Single Cloud Run container (`FastAPI` + built `React/Vite`) + `(default)` Cloud Firestore transactions on a $5 credit budget, pure-function integer paisa, SHA-256 bearer capability verification.
5. **Honest Limitations & Next Steps**: Scale-to-zero cold starts, omitted rate limiting, last-writer-wins on same-expense edits, `localStorage` convenience caveat, and feedback-driven next steps.

---

## Google Form Submission Draft

- **Project Title**: `HostelSplit — Shared Roommate Expenses, Explained`
- **Theme**: `04 — Business & Financial Inclusion`
- **Problem and Solution Summary**:
  > Pakistani students sharing a hostel or flat need to track who paid, who actually shared each cost, and which repayments have already been made. When those details live across chat messages or informal notes, balances become hard to explain. Results from an informal 4-question WhatsApp group-chat quick-check (`N = 4`, skeptical `1 yes / 2 no / 1 ambiguous` on shared link + summary; planned 5-question Google Form not run) — not yet validated beyond 4 poll responses, with the 2-person uncoached live bug-bash not yet conducted — are documented honestly in `docs/validation.md` and `README.md`.
  >
  > HostelSplit is a mobile-first, PKR-only web app with a shared household ledger accessed via a private capability link without individual accounts or login. Visitors and judges can click **Try a sample household** for a disposable fictional household or create their own, add expenses with explicit participant checkboxes, inspect **Why do I owe this?** itemized breakdowns, record manual repayments (**Recorded only — no money moves**), view **Suggested transfers** ordered by sender join order, and copy a timestamped plain-text WhatsApp summary (never exposing the private link). Built on Google Cloud Run (`FastAPI` + `React/Vite` on one origin) and `(default)` Cloud Firestore (Native mode) with server-side transactions and pure-function integer-paisa math, HostelSplit respects strict prototype caps (8 lifetime members, 200 expenses, 200 repayments) and discloses its trust model, scale-to-zero cold starts, and limitations transparently.
