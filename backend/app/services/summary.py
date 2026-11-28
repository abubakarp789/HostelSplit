from datetime import datetime, timedelta, timezone
from typing import Any

from app.services.money import format_pkr

PKT_TZ = timezone(timedelta(hours=5))
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def format_pkt_timestamp(dt_utc: datetime) -> str:
    """Format a UTC datetime in fixed UTC+5 PKT without relying on a tz database."""
    aware = dt_utc if dt_utc.tzinfo is not None else dt_utc.replace(tzinfo=timezone.utc)
    pkt = aware.astimezone(PKT_TZ)
    hour_24 = pkt.hour
    ampm = "AM" if hour_24 < 12 else "PM"
    hour_12 = hour_24 % 12 or 12
    month_name = _MONTHS[pkt.month - 1]
    return f"{pkt.day} {month_name} {pkt.year}, {hour_12}:{pkt.minute:02d} {ampm} PKT"


def build_whatsapp_summary(
    household_name: str,
    members: list[dict[str, Any]],
    expenses: list[dict[str, Any]],
    repayments: list[dict[str, Any]],
    balances: dict[str, int],
    suggested_transfers: list[dict[str, Any]],
    snapshot_dt_utc: datetime,
) -> str:
    """Generate the WhatsApp-ready plain-text settlement snapshot (no invite link)."""
    ordered_members = sorted(members, key=lambda m: int(m["join_order"]))
    name_by_id = {m["id"]: m["display_name"] for m in ordered_members}

    total_expenses = sum(int(e["amount_paisa"]) for e in expenses if e.get("deleted_at") is None)
    total_repayments = sum(int(r["amount_paisa"]) for r in repayments if r.get("voided_at") is None)

    balance_lines: list[str] = []
    for member in ordered_members:
        bal = balances.get(member["id"], 0)
        name = member["display_name"]
        if bal > 0:
            balance_lines.append(f"{name} gets back {format_pkr(bal)}")
        elif bal < 0:
            balance_lines.append(f"{name} owes {format_pkr(abs(bal))}")
        else:
            balance_lines.append(f"{name}: settled (PKR 0)")

    if suggested_transfers:
        transfer_lines = [
            f"{name_by_id[tr['sender_id']]} → {name_by_id[tr['recipient_id']]}: {format_pkr(tr['amount_paisa'])}"
            for tr in suggested_transfers
        ]
    else:
        transfer_lines = ["All settled — no repayments needed."]

    lines = [
        f"HostelSplit — {household_name}",
        "",
        f"Snapshot: {format_pkt_timestamp(snapshot_dt_utc)}",
        "",
        f"Recorded expenses: {format_pkr(total_expenses)}",
        f"Recorded repayments: {format_pkr(total_repayments)}",
        "",
        "Current balances:",
        *balance_lines,
        "",
        "Suggested remaining repayments:",
        *transfer_lines,
        "",
        "Repayments are manually recorded. HostelSplit does not transfer money.",
        "This is a snapshot; refresh HostelSplit before recording a repayment.",
    ]
    return "\n".join(lines)
