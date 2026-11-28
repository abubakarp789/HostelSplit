from datetime import datetime, timezone
from typing import Any

from app.services.money import format_pkr, require_valid_paisa


def timestamp_sort_key(value: Any) -> str:
    """Normalize datetime or ISO string to a comparable UTC ISO string."""
    if isinstance(value, datetime):
        dt = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    if isinstance(value, str):
        return value
    return ""


def net_balances(
    members: list[dict[str, Any]],
    expenses: list[dict[str, Any]],
    repayments: list[dict[str, Any]],
) -> dict[str, int]:
    """Compute canonical net balances in integer paisa; positive means gets back."""
    ordered_members = sorted(members, key=lambda m: int(m["join_order"]))
    balances: dict[str, int] = {m["id"]: 0 for m in ordered_members}

    for exp in expenses:
        if exp.get("deleted_at") is not None:
            continue
        payer_id = exp["payer_id"]
        if payer_id not in balances:
            raise ValueError(f"Unknown expense payer: {payer_id}")
        amount = int(exp["amount_paisa"])
        balances[payer_id] += amount
        share_sum = 0
        for share in exp["shares"]:
            mid = share["member_id"]
            if mid not in balances:
                raise ValueError(f"Unknown share member: {mid}")
            share_val = int(share["share_paisa"])
            balances[mid] -= share_val
            share_sum += share_val
        assert share_sum == amount

    for rep in repayments:
        if rep.get("voided_at") is not None:
            continue
        sender_id = rep["sender_id"]
        recipient_id = rep["recipient_id"]
        if sender_id not in balances or recipient_id not in balances:
            raise ValueError("Repayment references unknown member.")
        amount = int(rep["amount_paisa"])
        balances[sender_id] += amount
        balances[recipient_id] -= amount

    assert sum(balances.values()) == 0
    return balances


def member_breakdown(
    member_id: str,
    members: list[dict[str, Any]],
    expenses: list[dict[str, Any]],
    repayments: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build deterministic itemized 'Why do I owe this?' breakdown reconciling to net."""
    member_by_id = {m["id"]: m for m in members}
    if member_id not in member_by_id:
        raise ValueError(f"Unknown member ID: {member_id}")

    canonical = net_balances(members, expenses, repayments)
    items: list[dict[str, Any]] = []
    paid_total = 0
    share_total = 0
    sent_total = 0
    received_total = 0

    for exp in expenses:
        if exp.get("deleted_at") is not None:
            continue
        payer_id = exp["payer_id"]
        share_map = {s["member_id"]: int(s["share_paisa"]) for s in exp["shares"]}
        is_payer = payer_id == member_id
        is_participant = member_id in share_map
        if not is_payer and not is_participant:
            continue

        paid_paisa = int(exp["amount_paisa"]) if is_payer else 0
        share_paisa = share_map.get(member_id, 0)
        contribution = paid_paisa - share_paisa
        paid_total += paid_paisa
        share_total += share_paisa

        participant_names = [
            member_by_id[s["member_id"]]["display_name"]
            for s in sorted(exp["shares"], key=lambda s: int(member_by_id[s["member_id"]]["join_order"]))
        ]
        items.append(
            {
                "kind": "expense",
                "id": exp["id"],
                "date": exp["expense_date"],
                "created_at": timestamp_sort_key(exp.get("created_at")),
                "title": exp["title"],
                "payer_id": payer_id,
                "payer_name": member_by_id[payer_id]["display_name"],
                "participant_names": participant_names,
                "total_paisa": int(exp["amount_paisa"]),
                "paid_paisa": paid_paisa,
                "share_paisa": share_paisa,
                "contribution_paisa": contribution,
            }
        )

    for rep in repayments:
        if rep.get("voided_at") is not None:
            continue
        sender_id = rep["sender_id"]
        recipient_id = rep["recipient_id"]
        if sender_id != member_id and recipient_id != member_id:
            continue

        amount = int(rep["amount_paisa"])
        sent_paisa = amount if sender_id == member_id else 0
        received_paisa = amount if recipient_id == member_id else 0
        contribution = sent_paisa - received_paisa
        sent_total += sent_paisa
        received_total += received_paisa

        items.append(
            {
                "kind": "repayment",
                "id": rep["id"],
                "date": rep["payment_date"],
                "created_at": timestamp_sort_key(rep.get("created_at")),
                "sender_id": sender_id,
                "sender_name": member_by_id[sender_id]["display_name"],
                "recipient_id": recipient_id,
                "recipient_name": member_by_id[recipient_id]["display_name"],
                "amount_paisa": amount,
                "sent_paisa": sent_paisa,
                "received_paisa": received_paisa,
                "contribution_paisa": contribution,
            }
        )

    items.sort(key=lambda item: (item["date"], item["created_at"], item["id"]))
    net_paisa = paid_total - share_total + sent_total - received_total
    assert net_paisa == canonical[member_id]

    return {
        "member_id": member_id,
        "display_name": member_by_id[member_id]["display_name"],
        "paid_paisa": paid_total,
        "share_paisa": share_total,
        "sent_paisa": sent_total,
        "received_paisa": received_total,
        "net_paisa": net_paisa,
        "items": items,
    }


def repayment_warning(
    sender_id: str,
    recipient_id: str,
    amount_paisa: int,
    balances: dict[str, int],
) -> list[str]:
    """Return non-blocking warning messages for overpayment or reverse-direction repayments."""
    require_valid_paisa(amount_paisa)
    if sender_id == recipient_id:
        raise ValueError("Sender and recipient must be different members.")
    if sender_id not in balances or recipient_id not in balances:
        raise ValueError("Sender and recipient must belong to this household.")

    warnings: list[str] = []
    sender_bal = balances[sender_id]
    recipient_bal = balances[recipient_id]

    if sender_bal >= 0:
        warnings.append("Sender does not currently owe anything; recording this will advance credit.")
    elif amount_paisa > abs(sender_bal):
        warnings.append(
            f"Amount exceeds what sender currently owes ({format_pkr(abs(sender_bal))}); "
            "remaining balance will shift."
        )

    if recipient_bal <= 0:
        warnings.append("Recipient is not currently owed money; recording this may reverse balances.")
    elif amount_paisa > recipient_bal:
        warnings.append(
            f"Amount exceeds what recipient is currently owed ({format_pkr(recipient_bal)})."
        )

    return warnings
