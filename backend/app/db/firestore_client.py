from datetime import datetime, timedelta, timezone
from functools import lru_cache
import os
from typing import Any

from google.cloud import firestore

from app.security.tokens import (
    generate_capability_token,
    generate_short_id,
    hash_token,
    verify_token,
)
from app.services.ledger import net_balances, repayment_warning
from app.services.split import split_equal
from app.services.summary import PKT_TZ

MAX_LIFETIME_MEMBERS = 8
MAX_RETAINED_EXPENSES = 200
MAX_RETAINED_REPAYMENTS = 200
SAMPLE_TTL_DAYS = 7


class HouseholdNotFoundError(Exception):
    """Raised when a household is missing or capability verification fails."""


class MemberNotFoundError(Exception):
    """Raised when a member short ID does not exist inside the household."""


class ExpenseNotFoundError(Exception):
    """Raised when an active expense short ID does not exist inside the household."""


class RepaymentNotFoundError(Exception):
    """Raised when an active repayment short ID does not exist inside the household."""


class ConflictError(Exception):
    """Raised on duplicate names or prototype cap limits."""


class ValidationError(Exception):
    """Raised when domain membership or archived-member rules fail."""


@lru_cache(maxsize=1)
def get_firestore_client() -> firestore.Client:
    """Return a client for the (default) Firestore database using ADC / service identity."""
    project_id = os.getenv("GCP_PROJECT_ID") or None
    return firestore.Client(project=project_id, database="(default)")


def _require_verified_household(snapshot: Any, raw_token: str) -> dict[str, Any]:
    """Ensure snapshot exists and bearer token matches stored hash in constant time."""
    if not snapshot.exists:
        raise HouseholdNotFoundError("Household unavailable.")
    data = snapshot.to_dict() or {}
    if not verify_token(raw_token, str(data.get("token_hash", ""))):
        raise HouseholdNotFoundError("Household unavailable.")
    return data


def _validate_expense_member_rules(
    members: list[dict[str, Any]],
    payer_id: str,
    participant_ids: list[str],
    allowed_archived_payer_id: str | None = None,
    allowed_archived_participant_ids: set[str] | None = None,
) -> None:
    """Verify same-household ownership and active/archived retention rules."""
    member_by_id = {m["id"]: m for m in members}
    payer = member_by_id.get(payer_id)
    if payer is None:
        raise ValidationError("Payer does not belong to this household.")
    if payer.get("archived_at") is not None and payer_id != allowed_archived_payer_id:
        raise ValidationError("Archived members cannot be selected as a new payer.")

    retained_participants = allowed_archived_participant_ids or set()
    for pid in participant_ids:
        participant = member_by_id.get(pid)
        if participant is None:
            raise ValidationError("Participant does not belong to this household.")
        if participant.get("archived_at") is not None and pid not in retained_participants:
            raise ValidationError("Archived members cannot be newly added as participants.")


def create_household_doc(
    name: str,
    member_names: list[str],
    *,
    is_sample: bool = False,
) -> tuple[dict[str, Any], str]:
    """Persist one household document with short IDs and return (document, raw_token)."""
    db = get_firestore_client()
    now = datetime.now(timezone.utc)
    household_id = generate_short_id(12)
    raw_token = generate_capability_token()

    members = [
        {
            "id": generate_short_id(8),
            "display_name": display_name,
            "normalized_name": display_name.casefold(),
            "join_order": index,
            "archived_at": None,
            "created_at": now,
        }
        for index, display_name in enumerate(member_names, start=1)
    ]

    doc: dict[str, Any] = {
        "id": household_id,
        "name": name,
        "token_hash": hash_token(raw_token),
        "is_sample": is_sample,
        "created_at": now,
        "updated_at": now,
        "members": members,
        "expenses": [],
        "repayments": [],
    }
    if is_sample:
        doc["expireAt"] = now + timedelta(days=SAMPLE_TTL_DAYS)

    db.collection("households").document(household_id).create(doc)
    return doc, raw_token


def create_sample_household_doc() -> tuple[dict[str, Any], str]:
    """Create a fresh disposable sample household with a single atomic Firestore write."""
    db = get_firestore_client()
    now = datetime.now(timezone.utc)
    t_groceries = now
    t_internet = now + timedelta(microseconds=1)
    t_repayment = now + timedelta(microseconds=2)

    household_id = generate_short_id(12)
    raw_token = generate_capability_token()
    today_pkt = now.astimezone(PKT_TZ).date().isoformat()

    members = [
        {
            "id": generate_short_id(8),
            "display_name": display_name,
            "normalized_name": display_name.casefold(),
            "join_order": index,
            "archived_at": None,
            "created_at": now,
        }
        for index, display_name in enumerate(["Ali", "Bilal", "Hina"], start=1)
    ]
    ali_id, bilal_id, hina_id = [m["id"] for m in members]

    groceries_shares = split_equal(300_000, [ali_id, bilal_id, hina_id], members)
    internet_shares = split_equal(120_000, [ali_id, bilal_id], members)
    assert sum(s["share_paisa"] for s in groceries_shares) == 300_000
    assert sum(s["share_paisa"] for s in internet_shares) == 120_000

    doc: dict[str, Any] = {
        "id": household_id,
        "name": "Sample: Flat 4B",
        "token_hash": hash_token(raw_token),
        "is_sample": True,
        "expireAt": now + timedelta(days=SAMPLE_TTL_DAYS),
        "created_at": now,
        "updated_at": t_repayment,
        "members": members,
        "expenses": [
            {
                "id": generate_short_id(8),
                "payer_id": ali_id,
                "title": "Groceries",
                "amount_paisa": 300_000,
                "expense_date": today_pkt,
                "shares": groceries_shares,
                "created_at": t_groceries,
                "updated_at": t_groceries,
                "deleted_at": None,
            },
            {
                "id": generate_short_id(8),
                "payer_id": bilal_id,
                "title": "Internet",
                "amount_paisa": 120_000,
                "expense_date": today_pkt,
                "shares": internet_shares,
                "created_at": t_internet,
                "updated_at": t_internet,
                "deleted_at": None,
            },
        ],
        "repayments": [
            {
                "id": generate_short_id(8),
                "sender_id": hina_id,
                "recipient_id": ali_id,
                "amount_paisa": 50_000,
                "payment_date": today_pkt,
                "created_at": t_repayment,
                "voided_at": None,
            }
        ],
    }

    db.collection("households").document(household_id).create(doc)
    return doc, raw_token


def delete_household_tx(household_id: str, raw_token: str) -> None:
    """Transactionally verify capability token and remove the household document."""
    db = get_firestore_client()
    doc_ref = db.collection("households").document(household_id)

    @firestore.transactional
    def _txn(transaction: firestore.Transaction) -> None:
        snapshot = doc_ref.get(transaction=transaction)
        _require_verified_household(snapshot, raw_token)
        transaction.delete(doc_ref)

    _txn(db.transaction())


def check_firestore_health() -> None:
    """Perform one cheap read of a nonexistent document to verify Firestore reachability."""
    db = get_firestore_client()
    db.collection("households").document("healthcheck-probe").get()


def get_household_doc(household_id: str, raw_token: str) -> dict[str, Any]:
    """Read and authorize a single household document."""
    db = get_firestore_client()
    snapshot = db.collection("households").document(household_id).get()
    return _require_verified_household(snapshot, raw_token)


def add_member_tx(household_id: str, raw_token: str, display_name: str) -> dict[str, Any]:
    """Atomically append a unique member up to the 8-member lifetime cap."""
    db = get_firestore_client()
    doc_ref = db.collection("households").document(household_id)
    normalized = display_name.casefold()

    @firestore.transactional
    def _txn(transaction: firestore.Transaction) -> dict[str, Any]:
        snapshot = doc_ref.get(transaction=transaction)
        data = _require_verified_household(snapshot, raw_token)
        members = list(data.get("members", []))

        if len(members) >= MAX_LIFETIME_MEMBERS:
            raise ConflictError("Maximum 8 lifetime members reached.")
        if any(m.get("normalized_name") == normalized for m in members):
            raise ConflictError(f"A member named '{display_name}' already exists.")

        now = datetime.now(timezone.utc)
        next_order = max((int(m.get("join_order", 0)) for m in members), default=0) + 1
        members.append(
            {
                "id": generate_short_id(8),
                "display_name": display_name,
                "normalized_name": normalized,
                "join_order": next_order,
                "archived_at": None,
                "created_at": now,
            }
        )
        transaction.update(doc_ref, {"members": members, "updated_at": now})
        data["members"] = members
        data["updated_at"] = now
        return data

    return _txn(db.transaction())


def update_member_tx(
    household_id: str,
    raw_token: str,
    member_id: str,
    display_name: str | None,
    archived: bool | None,
) -> dict[str, Any]:
    """Atomically rename or archive/restore a scoped member inside a Firestore transaction."""
    db = get_firestore_client()
    doc_ref = db.collection("households").document(household_id)

    @firestore.transactional
    def _txn(transaction: firestore.Transaction) -> dict[str, Any]:
        snapshot = doc_ref.get(transaction=transaction)
        data = _require_verified_household(snapshot, raw_token)
        members = [dict(m) for m in data.get("members", [])]

        target = next((m for m in members if m.get("id") == member_id), None)
        if target is None:
            raise MemberNotFoundError("Member not found.")

        if display_name is not None:
            normalized = display_name.casefold()
            if any(
                m.get("id") != member_id and m.get("normalized_name") == normalized
                for m in members
            ):
                raise ConflictError(f"A member named '{display_name}' already exists.")
            target["display_name"] = display_name
            target["normalized_name"] = normalized

        now = datetime.now(timezone.utc)
        if archived is not None:
            if archived and target.get("archived_at") is None:
                target["archived_at"] = now
            elif not archived:
                target["archived_at"] = None

        transaction.update(doc_ref, {"members": members, "updated_at": now})
        data["members"] = members
        data["updated_at"] = now
        return data

    return _txn(db.transaction())


def add_expense_tx(
    household_id: str,
    raw_token: str,
    title: str,
    payer_id: str,
    amount_paisa: int,
    expense_date: str,
    participant_ids: list[str],
) -> dict[str, Any]:
    """Transactionally add an expense with split_equal shares up to the 200-expense cap."""
    db = get_firestore_client()
    doc_ref = db.collection("households").document(household_id)

    @firestore.transactional
    def _txn(transaction: firestore.Transaction) -> dict[str, Any]:
        snapshot = doc_ref.get(transaction=transaction)
        data = _require_verified_household(snapshot, raw_token)
        members = list(data.get("members", []))
        expenses = list(data.get("expenses", []))

        if len(expenses) >= MAX_RETAINED_EXPENSES:
            raise ConflictError("Maximum 200 retained expenses reached.")

        _validate_expense_member_rules(members, payer_id, participant_ids)
        shares = split_equal(amount_paisa, participant_ids, members)
        assert sum(s["share_paisa"] for s in shares) == amount_paisa

        now = datetime.now(timezone.utc)
        expenses.append(
            {
                "id": generate_short_id(8),
                "payer_id": payer_id,
                "title": title,
                "amount_paisa": amount_paisa,
                "expense_date": expense_date,
                "shares": shares,
                "created_at": now,
                "updated_at": now,
                "deleted_at": None,
            }
        )
        transaction.update(doc_ref, {"expenses": expenses, "updated_at": now})
        data["expenses"] = expenses
        data["updated_at"] = now
        return data

    return _txn(db.transaction())


def update_expense_tx(
    household_id: str,
    raw_token: str,
    expense_id: str,
    title: str,
    payer_id: str,
    amount_paisa: int,
    expense_date: str,
    participant_ids: list[str],
) -> dict[str, Any]:
    """Transactionally replace an active expense and recompute shares with archived retention."""
    db = get_firestore_client()
    doc_ref = db.collection("households").document(household_id)

    @firestore.transactional
    def _txn(transaction: firestore.Transaction) -> dict[str, Any]:
        snapshot = doc_ref.get(transaction=transaction)
        data = _require_verified_household(snapshot, raw_token)
        members = list(data.get("members", []))
        expenses = [dict(e) for e in data.get("expenses", [])]

        target = next(
            (e for e in expenses if e.get("id") == expense_id and e.get("deleted_at") is None),
            None,
        )
        if target is None:
            raise ExpenseNotFoundError("Expense not found.")

        old_payer_id = target.get("payer_id")
        old_participants = {s["member_id"] for s in target.get("shares", [])}
        _validate_expense_member_rules(
            members,
            payer_id,
            participant_ids,
            allowed_archived_payer_id=old_payer_id,
            allowed_archived_participant_ids=old_participants,
        )
        shares = split_equal(amount_paisa, participant_ids, members)
        assert sum(s["share_paisa"] for s in shares) == amount_paisa

        now = datetime.now(timezone.utc)
        target["payer_id"] = payer_id
        target["title"] = title
        target["amount_paisa"] = amount_paisa
        target["expense_date"] = expense_date
        target["shares"] = shares
        target["updated_at"] = now

        transaction.update(doc_ref, {"expenses": expenses, "updated_at": now})
        data["expenses"] = expenses
        data["updated_at"] = now
        return data

    return _txn(db.transaction())


def delete_expense_tx(household_id: str, raw_token: str, expense_id: str) -> dict[str, Any]:
    """Transactionally soft-delete an active expense by setting deleted_at."""
    db = get_firestore_client()
    doc_ref = db.collection("households").document(household_id)

    @firestore.transactional
    def _txn(transaction: firestore.Transaction) -> dict[str, Any]:
        snapshot = doc_ref.get(transaction=transaction)
        data = _require_verified_household(snapshot, raw_token)
        expenses = [dict(e) for e in data.get("expenses", [])]

        target = next(
            (e for e in expenses if e.get("id") == expense_id and e.get("deleted_at") is None),
            None,
        )
        if target is None:
            raise ExpenseNotFoundError("Expense not found.")

        now = datetime.now(timezone.utc)
        target["deleted_at"] = now
        target["updated_at"] = now

        transaction.update(doc_ref, {"expenses": expenses, "updated_at": now})
        data["expenses"] = expenses
        data["updated_at"] = now
        return data

    return _txn(db.transaction())


def add_repayment_tx(
    household_id: str,
    raw_token: str,
    sender_id: str,
    recipient_id: str,
    amount_paisa: int,
    payment_date: str,
) -> tuple[dict[str, Any], list[str]]:
    """Transactionally record a repayment between two distinct household members with warning metadata."""
    db = get_firestore_client()
    doc_ref = db.collection("households").document(household_id)

    @firestore.transactional
    def _txn(transaction: firestore.Transaction) -> tuple[dict[str, Any], list[str]]:
        snapshot = doc_ref.get(transaction=transaction)
        data = _require_verified_household(snapshot, raw_token)
        members = list(data.get("members", []))
        expenses = list(data.get("expenses", []))
        repayments = list(data.get("repayments", []))

        if len(repayments) >= MAX_RETAINED_REPAYMENTS:
            raise ConflictError("Maximum 200 retained repayments reached.")

        if sender_id == recipient_id:
            raise ValidationError("Sender and recipient must be different members.")

        member_ids = {m["id"] for m in members}
        if sender_id not in member_ids or recipient_id not in member_ids:
            raise ValidationError("Sender and recipient must belong to this household.")

        current_balances = net_balances(members, expenses, repayments)
        warnings = repayment_warning(sender_id, recipient_id, amount_paisa, current_balances)

        now = datetime.now(timezone.utc)
        repayments.append(
            {
                "id": generate_short_id(8),
                "sender_id": sender_id,
                "recipient_id": recipient_id,
                "amount_paisa": amount_paisa,
                "payment_date": payment_date,
                "created_at": now,
                "voided_at": None,
            }
        )
        transaction.update(doc_ref, {"repayments": repayments, "updated_at": now})
        data["repayments"] = repayments
        data["updated_at"] = now
        return data, warnings

    return _txn(db.transaction())


def void_repayment_tx(household_id: str, raw_token: str, repayment_id: str) -> dict[str, Any]:
    """Transactionally void an active repayment by setting voided_at while retaining the record."""
    db = get_firestore_client()
    doc_ref = db.collection("households").document(household_id)

    @firestore.transactional
    def _txn(transaction: firestore.Transaction) -> dict[str, Any]:
        snapshot = doc_ref.get(transaction=transaction)
        data = _require_verified_household(snapshot, raw_token)
        repayments = [dict(r) for r in data.get("repayments", [])]

        target = next(
            (r for r in repayments if r.get("id") == repayment_id and r.get("voided_at") is None),
            None,
        )
        if target is None:
            raise RepaymentNotFoundError("Repayment not found.")

        now = datetime.now(timezone.utc)
        target["voided_at"] = now

        transaction.update(doc_ref, {"repayments": repayments, "updated_at": now})
        data["repayments"] = repayments
        data["updated_at"] = now
        return data

    return _txn(db.transaction())
