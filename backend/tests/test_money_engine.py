from datetime import datetime, timezone
import random

import pytest

from app.services.ledger import member_breakdown, net_balances, repayment_warning
from app.services.money import format_pkr, parse_pkr_to_paisa
from app.services.settlement import greedy_transfers
from app.services.snapshot import build_snapshot
from app.services.split import split_equal
from app.services.summary import build_whatsapp_summary


def _make_members(names: list[str]) -> list[dict]:
    return [
        {
            "id": f"m{i}",
            "display_name": name,
            "join_order": i,
            "archived_at": None,
        }
        for i, name in enumerate(names, start=1)
    ]


def _make_expense(
    exp_id: str,
    title: str,
    payer_id: str,
    amount_paisa: int,
    participant_ids: list[str],
    members: list[dict],
    expense_date: str = "2026-11-29",
    created_at: str = "2026-11-29T10:00:00+00:00",
    deleted_at: str | None = None,
) -> dict:
    return {
        "id": exp_id,
        "title": title,
        "payer_id": payer_id,
        "amount_paisa": amount_paisa,
        "expense_date": expense_date,
        "shares": split_equal(amount_paisa, participant_ids, members),
        "created_at": created_at,
        "updated_at": created_at,
        "deleted_at": deleted_at,
    }


def _make_repayment(
    rep_id: str,
    sender_id: str,
    recipient_id: str,
    amount_paisa: int,
    payment_date: str = "2026-11-29",
    created_at: str = "2026-11-29T12:00:00+00:00",
    voided_at: str | None = None,
) -> dict:
    return {
        "id": rep_id,
        "sender_id": sender_id,
        "recipient_id": recipient_id,
        "amount_paisa": amount_paisa,
        "payment_date": payment_date,
        "created_at": created_at,
        "voided_at": voided_at,
    }


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("100", 10_000),
        ("0.01", 1),
        ("33.34", 3_334),
        ("3000.00", 300_000),
        (" 1200.5 ", 120_050),
        ("1000000", 100_000_000),
    ],
)
def test_parse_pkr_to_paisa_valid(raw: str, expected: int):
    assert parse_pkr_to_paisa(raw) == expected


@pytest.mark.parametrize(
    "paisa, expected",
    [
        (0, "PKR 0"),
        (1, "PKR 0.01"),
        (3_334, "PKR 33.34"),
        (300_000, "PKR 3,000"),
        (100_000_000, "PKR 1,000,000"),
    ],
)
def test_format_pkr(paisa: int, expected: str):
    assert format_pkr(paisa) == expected


@pytest.mark.parametrize(
    "amount_paisa, participant_ids, expected_shares",
    [
        # Case 1: PKR 3,000, participants A/B/C -> PKR 1,000 each
        (300_000, ["m1", "m2", "m3"], [100_000, 100_000, 100_000]),
        # Case 2: PKR 100, participants A/B/C by join_order -> 33.34, 33.33, 33.33
        (10_000, ["m3", "m1", "m2"], [3_334, 3_333, 3_333]),
        # Case 3: PKR 0.01, three participants -> 0.01, 0, 0
        (1, ["m1", "m2", "m3"], [1, 0, 0]),
    ],
)
def test_cases_1_to_3_equal_splits(amount_paisa: int, participant_ids: list[str], expected_shares: list[int]):
    members = _make_members(["Ali", "Bilal", "Hina"])
    shares = split_equal(amount_paisa, participant_ids, members)
    assert [s["member_id"] for s in shares] == ["m1", "m2", "m3"]
    assert [s["share_paisa"] for s in shares] == expected_shares
    assert sum(s["share_paisa"] for s in shares) == amount_paisa


@pytest.mark.parametrize(
    "case_name, payer_id, amount_paisa, participants, expected_balances",
    [
        # Case 4: Payer A, PKR 1,200, participants B/C
        ("case_4_payer_not_participant", "m1", 120_000, ["m2", "m3"], {"m1": 120_000, "m2": -60_000, "m3": -60_000}),
        # Case 5: Payer A, sole participant A, PKR 500
        ("case_5_payer_sole_participant", "m1", 50_000, ["m1"], {"m1": 0, "m2": 0, "m3": 0}),
        # Case 6: Payer A, sole participant B, PKR 500
        ("case_6_payer_other_sole_participant", "m1", 50_000, ["m2"], {"m1": 50_000, "m2": -50_000, "m3": 0}),
    ],
)
def test_cases_4_to_6_single_expense_balances(
    case_name: str,
    payer_id: str,
    amount_paisa: int,
    participants: list[str],
    expected_balances: dict[str, int],
):
    members = _make_members(["Ali", "Bilal", "Hina"])
    expenses = [_make_expense("e1", case_name, payer_id, amount_paisa, participants, members)]
    balances = net_balances(members, expenses, [])
    assert balances == expected_balances
    assert sum(balances.values()) == 0
    if case_name == "case_5_payer_sole_participant":
        bd = member_breakdown("m1", members, expenses, [])
        assert bd["net_paisa"] == 0
        assert len(bd["items"]) == 1


def test_cases_7_to_9_worked_household_and_summary():
    members = _make_members(["Ali", "Bilal", "Hina"])
    expenses = [
        _make_expense("e1", "Groceries", "m1", 300_000, ["m1", "m2", "m3"], members, "2026-11-29", "2026-11-29T09:00:00+00:00"),
        _make_expense("e2", "Internet", "m2", 120_000, ["m1", "m2"], members, "2026-11-29", "2026-11-29T10:00:00+00:00"),
    ]
    # Case 7: before repayment -> Ali +1,400, Bilal -400, Hina -1,000
    pre_balances = net_balances(members, expenses, [])
    assert pre_balances == {"m1": 140_000, "m2": -40_000, "m3": -100_000}

    # Case 8: Hina -> Ali PKR 500 -> Ali +900, Bilal -400, Hina -500
    repayments = [_make_repayment("r1", "m3", "m1", 50_000, "2026-11-29", "2026-11-29T11:00:00+00:00")]
    assert repayment_warning("m3", "m1", 50_000, pre_balances) == []
    balances = net_balances(members, expenses, repayments)
    assert balances == {"m1": 90_000, "m2": -40_000, "m3": -50_000}

    # Verify Ali & Hina breakdowns from Section 11(d)
    ali_bd = member_breakdown("m1", members, expenses, repayments)
    assert (ali_bd["paid_paisa"], ali_bd["share_paisa"], ali_bd["sent_paisa"], ali_bd["received_paisa"], ali_bd["net_paisa"]) == (
        300_000, 160_000, 0, 50_000, 90_000
    )
    hina_bd = member_breakdown("m3", members, expenses, repayments)
    assert (hina_bd["paid_paisa"], hina_bd["share_paisa"], hina_bd["sent_paisa"], hina_bd["received_paisa"], hina_bd["net_paisa"]) == (
        0, 100_000, 50_000, 0, -50_000
    )

    # Case 9: suggested transfers ordered by sender join_order (Bilal=2 then Hina=3)
    transfers = greedy_transfers(members, balances)
    assert transfers == [
        {"sender_id": "m2", "recipient_id": "m1", "amount_paisa": 40_000},
        {"sender_id": "m3", "recipient_id": "m1", "amount_paisa": 50_000},
    ]
    # Applying transfers zeroes every balance
    after = dict(balances)
    for tr in transfers:
        after[tr["sender_id"]] += tr["amount_paisa"]
        after[tr["recipient_id"]] -= tr["amount_paisa"]
    assert after == {"m1": 0, "m2": 0, "m3": 0}

    # Exact Section 11(f) WhatsApp summary (29 Nov 2026 18:00 PKT = 13:00 UTC)
    snapshot_dt = datetime(2026, 11, 29, 13, 0, 0, tzinfo=timezone.utc)
    summary = build_whatsapp_summary("Flat 4B", members, expenses, repayments, balances, transfers, snapshot_dt)
    expected_summary = "\n".join(
        [
            "HostelSplit — Flat 4B",
            "",
            "Snapshot: 29 Nov 2026, 6:00 PM PKT",
            "",
            "Recorded expenses: PKR 4,200",
            "Recorded repayments: PKR 500",
            "",
            "Current balances:",
            "Ali gets back PKR 900",
            "Bilal owes PKR 400",
            "Hina owes PKR 500",
            "",
            "Suggested remaining repayments:",
            "Bilal → Ali: PKR 400",
            "Hina → Ali: PKR 500",
            "",
            "Repayments are manually recorded. HostelSplit does not transfer money.",
            "This is a snapshot; refresh HostelSplit before recording a repayment.",
        ]
    )
    assert summary == expected_summary
    assert "minimum" not in summary.lower()
    assert "#token=" not in summary


def test_cases_10_to_11_zero_and_empty_ledgers_and_all_settled_summary():
    members = _make_members(["Ali", "Bilal", "Hina"])

    # Case 10: +100 / -100 / 0
    expenses = [_make_expense("e1", "Snacks", "m1", 20_000, ["m1", "m2"], members)]
    bal10 = net_balances(members, expenses, [])
    assert bal10 == {"m1": 10_000, "m2": -10_000, "m3": 0}
    tr10 = greedy_transfers(members, bal10)
    assert tr10 == [{"sender_id": "m2", "recipient_id": "m1", "amount_paisa": 10_000}]

    # Case 11: No expenses or repayments + all-settled summary
    bal11 = net_balances(members, [], [])
    assert bal11 == {"m1": 0, "m2": 0, "m3": 0}
    tr11 = greedy_transfers(members, bal11)
    assert tr11 == []
    dt = datetime(2026, 11, 29, 13, 0, 0, tzinfo=timezone.utc)
    settled_summary = build_whatsapp_summary("Flat 4B", members, [], [], bal11, tr11, dt)
    assert "Recorded expenses: PKR 0" in settled_summary
    assert "Recorded repayments: PKR 0" in settled_summary
    assert "Ali: settled (PKR 0)" in settled_summary
    assert "All settled" in settled_summary
    assert "Repayments are manually recorded. HostelSplit does not transfer money." in settled_summary
    assert "minimum" not in settled_summary.lower()


def test_cases_12_to_14_edits_deletes_voids_new_and_archived_members():
    members = _make_members(["Ali", "Bilal"])

    # Case 12: Edit PKR 100 A-paid A/B expense to PKR 200
    exp = _make_expense("e1", "Milk", "m1", 10_000, ["m1", "m2"], members)
    assert net_balances(members, [exp], []) == {"m1": 5_000, "m2": -5_000}
    edited_exp = _make_expense("e1", "Milk", "m1", 20_000, ["m1", "m2"], members)
    assert net_balances(members, [edited_exp], []) == {"m1": 10_000, "m2": -10_000}

    # Case 13: Delete expense after B paid A PKR 50; then void repayment
    exp_small = _make_expense("e2", "Tea", "m1", 10_000, ["m1", "m2"], members)
    rep = _make_repayment("r1", "m2", "m1", 5_000)
    assert net_balances(members, [exp_small], [rep]) == {"m1": 0, "m2": 0}

    deleted_exp = {**exp_small, "deleted_at": "2026-11-29T13:00:00+00:00"}
    assert net_balances(members, [deleted_exp], [rep]) == {"m1": -5_000, "m2": 5_000}

    voided_rep = {**rep, "voided_at": "2026-11-29T14:00:00+00:00"}
    assert net_balances(members, [exp_small], [voided_rep]) == {"m1": 5_000, "m2": -5_000}
    assert net_balances(members, [deleted_exp], [voided_rep]) == {"m1": 0, "m2": 0}

    # Case 14: Add new member after expense; archive owing member
    members_with_c = members + [{"id": "m3", "display_name": "Hina", "join_order": 3, "archived_at": None}]
    assert net_balances(members_with_c, [exp_small], []) == {"m1": 5_000, "m2": -5_000, "m3": 0}
    archived_members = [
        members_with_c[0],
        {**members_with_c[1], "archived_at": "2026-11-29T15:00:00+00:00"},
        members_with_c[2],
    ]
    bal_arch = net_balances(archived_members, [exp_small], [])
    assert bal_arch == {"m1": 5_000, "m2": -5_000, "m3": 0}
    assert greedy_transfers(archived_members, bal_arch) == [
        {"sender_id": "m2", "recipient_id": "m1", "amount_paisa": 5_000}
    ]


def test_case_15_validation_boundaries():
    members = _make_members(["Ali", "Bilal"])

    # Duplicate participant IDs & empty participants rejected
    with pytest.raises(ValueError):
        split_equal(10_000, ["m1", "m1"], members)
    with pytest.raises(ValueError):
        split_equal(10_000, [], members)
    with pytest.raises(ValueError):
        split_equal(0, ["m1"], members)
    with pytest.raises(ValueError):
        split_equal(-100, ["m1"], members)
    with pytest.raises(ValueError):
        split_equal(100_000_001, ["m1"], members)

    # Decimal parsing rejections
    for bad in ["", "0", "0.00", "-5", "100.001", "1e4", "NaN", "inf", "1,000", "1000000.01", "10."]:
        with pytest.raises(ValueError):
            parse_pkr_to_paisa(bad)

    # Same sender and recipient rejected in repayment_warning
    with pytest.raises(ValueError):
        repayment_warning("m1", "m1", 1_000, {"m1": -1_000, "m2": 1_000})


def test_case_16_relaxed_repayments_overpayment_and_out_of_order():
    members = _make_members(["Ali", "Bilal", "Hina"])
    expenses = [
        _make_expense("e1", "Groceries", "m1", 300_000, ["m1", "m2", "m3"], members),
        _make_expense("e2", "Internet", "m2", 120_000, ["m1", "m2"], members),
    ]
    pre_bal = net_balances(members, expenses, [])
    assert pre_bal == {"m1": 140_000, "m2": -40_000, "m3": -100_000}

    # Overpayment: Hina (-1000) pays Ali (+1400) PKR 1,500
    w_over = repayment_warning("m3", "m1", 150_000, pre_bal)
    assert len(w_over) >= 1
    assert all("minimum" not in msg.lower() for msg in w_over)
    over_rep = [_make_repayment("r1", "m3", "m1", 150_000)]
    bal_after_over = net_balances(members, expenses, over_rep)
    assert bal_after_over == {"m1": -10_000, "m2": -40_000, "m3": 50_000}
    assert sum(bal_after_over.values()) == 0

    # Out-of-order: Bilal (-400) pays Hina (-1000, not a creditor) PKR 200
    w_ooo = repayment_warning("m2", "m3", 20_000, pre_bal)
    assert len(w_ooo) >= 1
    assert all("minimum" not in msg.lower() for msg in w_ooo)
    ooo_rep = [_make_repayment("r2", "m2", "m3", 20_000)]
    bal_after_ooo = net_balances(members, expenses, ooo_rep)
    assert bal_after_ooo == {"m1": 140_000, "m2": -20_000, "m3": -120_000}
    assert sum(bal_after_ooo.values()) == 0


def test_case_17_step1_greedy_counterexample_input():
    members = _make_members(["A", "B", "C", "D", "E"])
    balances = {"m1": 80_000, "m2": 70_000, "m3": -70_000, "m4": -50_000, "m5": -30_000}
    transfers = greedy_transfers(members, balances)
    assert len(transfers) >= 3
    # Verify sender join_order ascending
    order_by_id = {m["id"]: m["join_order"] for m in members}
    sender_orders = [(order_by_id[t["sender_id"]], order_by_id[t["recipient_id"]]) for t in transfers]
    assert sender_orders == sorted(sender_orders)
    # Verify transfers zero all balances
    after = dict(balances)
    for t in transfers:
        after[t["sender_id"]] += t["amount_paisa"]
        after[t["recipient_id"]] -= t["amount_paisa"]
    assert all(v == 0 for v in after.values())


def test_permutation_invariance_and_snapshot_invariants():
    members = _make_members(["Ali", "Bilal", "Hina", "Sana"])
    expenses = [
        _make_expense("e1", "Groceries", "m1", 300_000, ["m1", "m2", "m3"], members, "2026-11-28", "2026-11-28T09:00:00+00:00"),
        _make_expense("e2", "Internet", "m2", 120_000, ["m1", "m2"], members, "2026-11-29", "2026-11-29T10:00:00+00:00"),
        _make_expense("e3", "Gas", "m4", 10_000, ["m1", "m2", "m3"], members, "2026-11-29", "2026-11-29T10:00:00+00:00"),
    ]
    repayments = [
        _make_repayment("r1", "m3", "m1", 50_000, "2026-11-29", "2026-11-29T11:00:00+00:00"),
    ]
    now = datetime(2026, 11, 29, 13, 0, 0, tzinfo=timezone.utc)
    doc_base = {
        "id": "h12345678901",
        "name": "Flat 4B",
        "is_sample": False,
        "created_at": now,
        "updated_at": now,
        "members": members,
        "expenses": expenses,
        "repayments": repayments,
    }
    snap_base = build_snapshot(doc_base, now)

    rng = random.Random(42)
    shuffled_members = list(members)
    shuffled_expenses = list(expenses)
    shuffled_repayments = list(repayments)
    rng.shuffle(shuffled_members)
    rng.shuffle(shuffled_expenses)
    rng.shuffle(shuffled_repayments)

    snap_shuf = build_snapshot(
        {**doc_base, "members": shuffled_members, "expenses": shuffled_expenses, "repayments": shuffled_repayments},
        now,
    )
    assert snap_shuf["balances"] == snap_base["balances"]
    assert snap_shuf["suggested_transfers"] == snap_base["suggested_transfers"]
    assert snap_shuf["member_breakdowns"] == snap_base["member_breakdowns"]
    assert sum(snap_base["balances"].values()) == 0
    for m in members:
        assert snap_base["member_breakdowns"][m["id"]]["net_paisa"] == snap_base["balances"][m["id"]]
    # Snapshot never mutates doc_base to store derived fields
    assert "balances" not in doc_base
    assert "suggested_transfers" not in doc_base
