# HostelSplit — Google Form Submission Text

- **Project title**: `HostelSplit — Shared Roommate Expenses, Explained`
- **Theme**: `04: Business & Financial Inclusion`
- **Live link**: `https://hostelsplit-391620382008.asia-south1.run.app`
- **GitHub repo**: `https://github.com/abubakarp789/HostelSplit`

## Problem and Solution Summary

Pakistani students sharing a hostel room or flat need to track who paid, who actually shared each cost, and which repayments have already been made. When those details live across WhatsApp messages or informal notes, balances become hard to explain — especially when an expense excludes one roommate or a partial payment happens out of order. An informal 4-question WhatsApp group-chat quick-check (`N = 4`, replies visible rather than anonymous; the planned 5-question Google Form was not run) found `3 of 4` share living expenses via personal notes/mental math, while `Q4` gave skeptical rather than confirming evidence for a shared link + summary (`yes 1 of 4`, `no 2 of 4`, `ambiguous 1 of 4`); a live user test was not run within the hackathon window, so demand is not proven beyond that small sample (also noted honestly in `README.md` and `docs/validation.md`).

HostelSplit is a mobile-first, PKR-only expense ledger accessed through a private capability link with no individual signup or login required. Visitors can tap **Try a sample household** for a separate disposable fictional household (`Ali`, `Bilal`, `Hina`) or create a household of 2–8 members, add expenses with explicit participant checkboxes, inspect a **Why do I owe this?** equation reconciling paid amounts, shares, and repayments, record manual repayments (**Recorded only — no money moves**) with gentle non-blocking overpayment warnings, view deterministic **Suggested transfers** ordered by sender join order, and copy a timestamped plain-text WhatsApp summary that excludes the private link.

Built as a single Google Cloud Run container (`FastAPI` + compiled `React/Vite` static bundle) backed by `(default)` Cloud Firestore (Native mode) inside a `$5` hackathon GCP credit budget, HostelSplit runs all split, balance, breakdown, and settlement logic in pure-function integer paisa (`PKR 1 = 100 paisa`), protects household data with constant-time SHA-256 bearer verification and server-side Firestore transactions, enforces prototype caps (`8` lifetime members, `200` retained expenses, `200` retained repayments), and documents its scale-to-zero cold starts, trust model, and limitations transparently.
