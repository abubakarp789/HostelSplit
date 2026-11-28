"""Measure synthetic full-cap household size and index entries against Firestore limits."""

from datetime import datetime, timezone
import os
from typing import Any

from google.cloud import firestore

from app.security.tokens import generate_short_id, hash_token

MAX_DOC_BYTES = 1_048_576  # 1 MiB
MAX_INDEX_ENTRIES = 40_000
SCRATCH_COLLECTION = "hostelsplit_scratch"


def utf8_str_bytes(value: str) -> int:
    """Firestore string size = UTF-8 encoded bytes + 1."""
    return len(value.encode("utf-8")) + 1


def value_storage_bytes(value: Any) -> int:
    """Calculate Firestore field value storage bytes per official Storage Size rules."""
    if value is None:
        return 1
    if isinstance(value, bool):
        return 1
    if isinstance(value, int):
        return 8
    if isinstance(value, datetime):
        return 8
    if isinstance(value, str):
        return utf8_str_bytes(value)
    if isinstance(value, list):
        return sum(value_storage_bytes(item) for item in value)
    if isinstance(value, dict):
        return sum(utf8_str_bytes(k) + value_storage_bytes(v) for k, v in value.items())
    raise TypeError(f"Unsupported value type: {type(value)!r}")


def document_storage_bytes(collection_id: str, doc_id: str, doc: dict[str, Any]) -> tuple[int, dict[str, int]]:
    """Return (total_bytes, breakdown) using Google's Firestore Storage Size calculation rules.

    Formula:
      - document_name_bytes = (len(collection_id)+1) + (len(doc_id)+1) + 16
      - document_overhead_bytes = 32 (per Firestore document storage rule)
      - fields_bytes = sum over top-level k, v of (utf8(k)+1 + value_storage_bytes(v))
        where arrays sum their element sizes and maps sum (utf8(key)+1 + value_size).
    """
    doc_name_bytes = utf8_str_bytes(collection_id) + utf8_str_bytes(doc_id) + 16
    doc_overhead_bytes = 32
    breakdown: dict[str, int] = {
        "document_name": doc_name_bytes,
        "document_overhead": doc_overhead_bytes,
    }
    fields_total = 0
    for key, val in doc.items():
        size = utf8_str_bytes(key) + value_storage_bytes(val)
        breakdown[f"field:{key}"] = size
        fields_total += size
    return doc_name_bytes + doc_overhead_bytes + fields_total, breakdown


def count_index_entries(doc: dict[str, Any]) -> tuple[int, int]:
    """Compute single-field automatic index-entry counts under two interpretations.

    Returns (array_element_count, worst_case_nested_count):
      1. array_element_count (Firestore array-contains + top-level scalar rules):
         - Each top-level non-array, non-map field: 2 entries (1 ASC + 1 DESC)
         - Each array field: 2 entries for the array value (ASC/DESC) + 1 entry per element (array-contains)
         - (Nested maps inside arrays do not generate per-subfield ASC/DESC single-field entries.)
      2. worst_case_nested_count (conservative upper bound if every scalar inside arrays of maps counted 2 entries):
         - Counts 2 entries per scalar leaf anywhere + 1 per array element.
    """
    array_element_count = 0
    worst_case_count = 0

    def _walk_worst_case(val: Any) -> int:
        if isinstance(val, dict):
            return sum(_walk_worst_case(v) for v in val.values())
        if isinstance(val, list):
            return len(val) + sum(_walk_worst_case(item) for item in val)
        return 2

    for val in doc.values():
        if isinstance(val, list):
            array_element_count += (2 if val else 0) + len(val)
        elif isinstance(val, dict):
            array_element_count += sum(2 for _ in val.values())
        else:
            array_element_count += 2
        worst_case_count += _walk_worst_case(val)

    return array_element_count, worst_case_count


def build_synthetic_full_cap_doc() -> tuple[str, dict[str, Any]]:
    """Build a synthetic full-cap household: 8 members, 200x8-share expenses, 200 repayments."""
    now = datetime.now(timezone.utc)
    household_id = generate_short_id(12)
    members = []
    for i in range(1, 9):
        m_name = f"Roommate {i}".ljust(20, "x")
        members.append(
            {
                "id": generate_short_id(8),
                "display_name": m_name,
                "normalized_name": m_name.casefold(),
                "join_order": i,
                "archived_at": now if i == 8 else None,
                "created_at": now,
            }
        )

    title_100 = "Monthly Shared Groceries and Utilities Item Description ".ljust(100, "a")
    expenses = []
    for i in range(200):
        payer_id = members[i % 8]["id"]
        shares = [{"member_id": m["id"], "share_paisa": 12500} for m in members]
        expenses.append(
            {
                "id": generate_short_id(8),
                "payer_id": payer_id,
                "title": title_100,
                "amount_paisa": 100_000,
                "expense_date": "2026-11-29",
                "shares": shares,
                "created_at": now,
                "updated_at": now,
                "deleted_at": None,
            }
        )

    repayments = []
    for i in range(200):
        sender = members[i % 8]["id"]
        recipient = members[(i + 1) % 8]["id"]
        repayments.append(
            {
                "id": generate_short_id(8),
                "sender_id": sender,
                "recipient_id": recipient,
                "amount_paisa": 50_000,
                "payment_date": "2026-11-29",
                "created_at": now,
                "voided_at": None,
            }
        )

    doc: dict[str, Any] = {
        "id": household_id,
        "name": "Full Cap Synthetic Hostel Household 4B".ljust(60, " "),
        "token_hash": hash_token("synthetic-token-placeholder"),
        "is_sample": False,
        "created_at": now,
        "updated_at": now,
        "members": members,
        "expenses": expenses,
        "repayments": repayments,
    }
    return household_id, doc


def main() -> None:
    """Compute theoretical size/index counts and verify one scratch round trip in Firestore."""
    doc_id, doc = build_synthetic_full_cap_doc()
    total_bytes, breakdown = document_storage_bytes("households", doc_id, doc)
    idx_array, idx_worst = count_index_entries(doc)

    byte_pct = (total_bytes / MAX_DOC_BYTES) * 100
    idx_array_pct = (idx_array / MAX_INDEX_ENTRIES) * 100
    idx_worst_pct = (idx_worst / MAX_INDEX_ENTRIES) * 100

    print("=== FULL-CAP SIZING (8 members, 200 expenses x 8 shares, 200 repayments) ===")
    print(f"Estimated storage size: {total_bytes:,} bytes / {MAX_DOC_BYTES:,} bytes ({byte_pct:.2f}%)")
    for label, size in breakdown.items():
        print(f"  {label}: {size:,} bytes")
    print(f"Index entries (array-element rule): {idx_array:,} / {MAX_INDEX_ENTRIES:,} ({idx_array_pct:.2f}%)")
    print(f"Index entries (conservative nested upper bound): {idx_worst:,} / {MAX_INDEX_ENTRIES:,} ({idx_worst_pct:.2f}%)")

    if byte_pct > 70 or idx_worst_pct > 70:
        print("WARNING: Exceeds 70% threshold on size or conservative index bound.")
        print("Proposed single-field index exemption commands (NOT applied):")
        print(
            '  gcloud firestore indexes fields update expenses --collection-group=households '
            '--database="(default)" --project=hostelsplit-516108 --disable-indexes'
        )
        print(
            '  gcloud firestore indexes fields update repayments --collection-group=households '
            '--database="(default)" --project=hostelsplit-516108 --disable-indexes'
        )
    else:
        print("OK: Both size and index-entry counts are <= 70% of Firestore limits.")

    project_id = os.getenv("GCP_PROJECT_ID") or "hostelsplit-516108"
    db = firestore.Client(project=project_id, database="(default)")
    scratch_ref = db.collection(SCRATCH_COLLECTION).document(f"scratch_{doc_id}")

    print(f"=== FIRESTORE SCRATCH ROUND TRIP ({SCRATCH_COLLECTION}/{scratch_ref.id}) ===")
    try:
        scratch_ref.set(doc)
        snap = scratch_ref.get()
        read_data = snap.to_dict() or {}
        print(
            "Firestore ACCEPTED full-cap write & readback: "
            f"exists={snap.exists}, members={len(read_data.get('members', []))}, "
            f"expenses={len(read_data.get('expenses', []))}, repayments={len(read_data.get('repayments', []))}"
        )
    finally:
        scratch_ref.delete()
        after = scratch_ref.get()
        print(f"Scratch cleanup confirmed deleted: exists={after.exists}")


if __name__ == "__main__":
    main()
