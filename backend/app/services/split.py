from typing import Any

from app.services.money import require_valid_paisa


def split_equal(
    amount_paisa: int,
    participant_ids: list[str],
    members: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Split amount_paisa across unique selected members ordered by immutable join_order."""
    require_valid_paisa(amount_paisa)
    if not participant_ids:
        raise ValueError("Select at least one participant.")
    if len(set(participant_ids)) != len(participant_ids):
        raise ValueError("Duplicate participant IDs are not allowed.")

    member_by_id = {m["id"]: m for m in members}
    selected: list[dict[str, Any]] = []
    for pid in participant_ids:
        member = member_by_id.get(pid)
        if member is None:
            raise ValueError(f"Unknown participant ID: {pid}")
        selected.append(member)

    selected.sort(key=lambda m: int(m["join_order"]))
    quotient, remainder = divmod(amount_paisa, len(selected))

    shares = [
        {
            "member_id": member["id"],
            "share_paisa": quotient + (1 if idx < remainder else 0),
        }
        for idx, member in enumerate(selected)
    ]
    assert sum(s["share_paisa"] for s in shares) == amount_paisa
    return shares
