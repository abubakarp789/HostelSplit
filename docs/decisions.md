# HostelSplit Architectural & Implementation Decisions

## 1. Error Payload Format (`detail` vs. Section 10 Envelope)

- **Decision**: API error responses use FastAPI's standard `{"detail": ...}` payload (with consistent HTTP status codes `404`, `409`, `422`, and `503`) rather than building a custom `{error_category, message, field_errors, request_id}` exception envelope.
- **Why**: Keeps route handlers and Pydantic validation error handling simple, predictable, and idiomatic within the 26-hour solo build budget without duplicating custom error-serialization wrappers on every endpoint. The frontend reads `detail` strings and Pydantic `detail[0].msg` arrays uniformly in `frontend/src/services/api.js`.

## 2. `GET /api/health` Probes `(default)` Firestore

- **Decision**: `GET /api/health` performs one cheap document read (`households/healthcheck-probe`, a nonexistent document ID) against `(default)` Firestore and returns `503` (`{"detail": "Service temporarily unavailable."}`) if Firestore is unreachable, or `200` (`{"status": "ok"}`) otherwise.
- **Why**: Aligns with Section 10's contract so outages or credential/IAM failures are surfaced immediately without scanning collections or reading real household data. (Cost note: one read per explicit health check stays minimal within Firestore's 50,000 daily free reads; if a 5-minute Cloud Monitoring uptime check is added later, that adds ~288 reads/day.)

## 3. Full-Cap Firestore Sizing & Index-Entry Measurement (Slice 1)

- **Script**: `backend/tools/measure_household_size.py`
- **Test payload**: Synthetic full-cap household matching Section 9 field names (`8` members, `200` expenses each with `8` shares and 100-char titles, `200` repayments, 12-char household ID, 8-char member/item short IDs).
- **Formulas used**:
  - **Storage size** (Google Cloud Firestore *Storage size calculations*): `document_name` (`len(collection)+1 + len(doc_id)+1 + 16`) + `32` bytes document overhead + sum of `utf8(field_name)+1 + value_size` (strings: `utf8+1`; integers/timestamps: `8`; booleans/nulls: `1`; arrays: sum of element sizes; maps: recursive sum of key+value sizes).
  - **Index entries** (Google Cloud Firestore *Index entries per document*): (a) array-element interpretation (`2` ASC/DESC entries per top-level scalar field + `2` ASC/DESC + `1` `array-contains` entry per element for top-level arrays); (b) conservative upper bound (`2` entries per nested scalar leaf + `1` per array element).
- **Measured results**:
  - **Estimated storage size**: **137,186 bytes / 1,048,576 bytes (13.08% of 1 MiB limit)** (`expenses`: 110,209 B; `repayments`: 25,611 B; `members`: 1,087 B).
  - **Index entries (array-element rule)**: **426 / 40,000 (1.06%)**.
  - **Index entries (conservative nested upper bound)**: **14,516 / 40,000 (36.29%)**.
  - **Live Firestore `(default)` scratch round trip** (`hostelsplit_scratch` via ADC, deleted immediately in `finally` and confirmed `exists=False`): **ACCEPTED** (`members=8, expenses=200, repayments=200`).
- **Outcome**: Both metrics are well under the 70% threshold (`13.08%` and `36.29%`), so the single-document household model is safe for the hackathon prototype caps without requiring immediate single-field index exemptions or subcollections migration.

## 4. Local Integration Testing Strategy (No Docker / Emulator Locally)

- **Decision**: Unit and FastAPI route/middleware tests run offline using pure functions and in-memory Firestore doubles (`uv run --no-sync pytest`). Database integration tests (isolation and Firestore concurrent append) target throwaway documents in the `(default)` Firestore database via Application Default Credentials (`ADC`), with guaranteed cleanup in `finally` blocks—never creating a second GCP Firestore database or downloading key files.
- **Why**: This Windows development machine has neither Docker nor Java 21+ / `cloud-firestore-emulator` installed, and Firestore's free tier covers one database (`(default)`) per project.
