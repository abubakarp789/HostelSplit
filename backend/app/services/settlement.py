from typing import Any


def greedy_transfers(
    members: list[dict[str, Any]],
    balances: dict[str, int],
) -> list[dict[str, Any]]:
    """Step 1 greedy debtor-to-creditor matcher ordered deterministically by sender join_order."""
    assert sum(balances.values()) == 0
    order_by_id = {m["id"]: int(m["join_order"]) for m in members}

    debtors: list[list[Any]] = []
    creditors: list[list[Any]] = []
    for mid, bal in balances.items():
        if mid not in order_by_id:
            raise ValueError(f"Unknown member ID in balances: {mid}")
        if bal < 0:
            debtors.append([-bal, order_by_id[mid], mid])
        elif bal > 0:
            creditors.append([bal, order_by_id[mid], mid])

    emitted: list[dict[str, Any]] = []
    while debtors and creditors:
        debtors.sort(key=lambda item: (-item[0], item[1]))
        creditors.sort(key=lambda item: (-item[0], item[1]))

        debt_amt, _, debtor_id = debtors[0]
        cred_amt, _, creditor_id = creditors[0]
        transfer = min(debt_amt, cred_amt)

        emitted.append(
            {
                "sender_id": debtor_id,
                "recipient_id": creditor_id,
                "amount_paisa": transfer,
            }
        )

        debtors[0][0] -= transfer
        creditors[0][0] -= transfer
        if debtors[0][0] == 0:
            debtors.pop(0)
        if creditors[0][0] == 0:
            creditors.pop(0)

    emitted.sort(key=lambda tr: (order_by_id[tr["sender_id"]], order_by_id[tr["recipient_id"]]))

    check = dict(balances)
    for tr in emitted:
        check[tr["sender_id"]] += tr["amount_paisa"]
        check[tr["recipient_id"]] -= tr["amount_paisa"]
    assert all(val == 0 for val in check.values())
    return emitted
