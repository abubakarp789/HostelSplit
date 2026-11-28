from datetime import datetime
from typing import Any

from app.services.ledger import member_breakdown, net_balances, timestamp_sort_key
from app.services.settlement import greedy_transfers
from app.services.summary import build_whatsapp_summary, format_pkt_timestamp


def build_snapshot(household_doc: dict[str, Any], now_utc: datetime) -> dict[str, Any]:
    """Compute canonical derived household snapshot without mutating or persisting derived fields."""
    ordered_members = sorted(household_doc.get("members", []), key=lambda m: int(m["join_order"]))
    all_expenses = household_doc.get("expenses", [])
    all_repayments = household_doc.get("repayments", [])

    active_expenses = sorted(
        (dict(e) for e in all_expenses if e.get("deleted_at") is None),
        key=lambda e: (e["expense_date"], timestamp_sort_key(e.get("created_at")), e["id"]),
    )
    active_repayments = sorted(
        (dict(r) for r in all_repayments if r.get("voided_at") is None),
        key=lambda r: (r["payment_date"], timestamp_sort_key(r.get("created_at")), r["id"]),
    )

    balances = net_balances(ordered_members, active_expenses, active_repayments)
    breakdowns = {
        m["id"]: member_breakdown(m["id"], ordered_members, active_expenses, active_repayments)
        for m in ordered_members
    }
    transfers = greedy_transfers(ordered_members, balances)
    whatsapp_summary = build_whatsapp_summary(
        household_doc["name"],
        ordered_members,
        active_expenses,
        active_repayments,
        balances,
        transfers,
        now_utc,
    )

    return {
        "household_id": household_doc["id"],
        "name": household_doc["name"],
        "is_sample": bool(household_doc.get("is_sample", False)),
        "members": [dict(m) for m in ordered_members],
        "expenses": active_expenses,
        "repayments": active_repayments,
        "balances": balances,
        "member_breakdowns": breakdowns,
        "suggested_transfers": transfers,
        "total_expenses_paisa": sum(int(e["amount_paisa"]) for e in active_expenses),
        "total_repayments_paisa": sum(int(r["amount_paisa"]) for r in active_repayments),
        "whatsapp_summary": whatsapp_summary,
        "snapshot_pkt": format_pkt_timestamp(now_utc),
        "created_at": household_doc["created_at"],
        "updated_at": household_doc.get("updated_at", household_doc["created_at"]),
        "server_time_utc": now_utc,
    }
