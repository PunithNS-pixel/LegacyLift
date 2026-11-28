import json
from collections import defaultdict
from pathlib import Path

from assurance.reliability.database import fetch_snapshot
from assurance.invariants.ledger import verify_ledger


def verify_load_integrity():

    snapshot = fetch_snapshot()

    opening = {
        "LOAD001": 100000000,
        "LOAD002": 100000000
    }

    closing = {
        account: snapshot["accounts"][account]
        for account in opening
    }

    transactions = [
        tx for tx in snapshot["transactions"]
        if tx["sender_id"] in opening
        or tx["receiver_id"] in opening
    ]

    transaction_ids = {
        tx["transaction_id"] for tx in transactions
    }

    ledger = [
        entry for entry in snapshot["ledger_entries"]
        if entry["account_id"] in opening
        or entry["transaction_id"] in transaction_ids
    ]

    grouped_entries = defaultdict(list)

    for entry in ledger:
        grouped_entries[entry["transaction_id"]].append(entry)

    transaction_errors = []

    for tx in transactions:

        entries = grouped_entries[tx["transaction_id"]]

        expected = {
            tx["sender_id"]: -tx["amount"],
            tx["receiver_id"]: tx["amount"]
        }

        actual = {
            entry["account_id"]: entry["amount"]
            for entry in entries
        }

        if (
            tx["transaction_type"] != "TRANSFER"
            or tx["status"] != "COMMITTED"
            or tx["sender_id"] not in opening
            or tx["receiver_id"] not in opening
            or len(entries) != 2
            or actual != expected
        ):
            transaction_errors.append(tx["transaction_id"])

    ledger_result = verify_ledger(
        opening,
        closing,
        ledger
    )

    checks = {
        "money_conserved": (
            sum(opening.values()) == sum(closing.values())
        ),

        "no_negative_balances": all(
            balance >= 0 for balance in closing.values()
        ),

        "transactions_executed": (
            len(transactions) > 0
        ),

        "unique_transaction_ids": (
            len(transaction_ids) == len(transactions)
        ),

        "correct_transaction_entries": (
            not transaction_errors
        ),

        "no_orphan_ledger_entries": all(
            entry["transaction_id"] in transaction_ids
            for entry in ledger
        ),

        "ledger_count_correct": (
            len(ledger) == len(transactions) * 2
        ),

        "ledger_reconciled": (
            ledger_result["status"] == "PASS"
        )
    }

    report = {
        "test": "POST_LOAD_DATA_INTEGRITY",
        "opening_balances": opening,
        "closing_balances": closing,
        "total_before": sum(opening.values()),
        "total_after": sum(closing.values()),
        "money_loss_paise": (
            sum(opening.values()) - sum(closing.values())
        ),
        "committed_transactions": len(transactions),
        "ledger_entries": len(ledger),
        "transaction_errors": transaction_errors,
        "ledger_verification": ledger_result,
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "FAIL"
    }

    path = Path("evidence/reports/load/integrity.json")
    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    return report


if __name__ == "__main__":

    print("=== LegacyLift Post-Load Integrity Test ===")

    print(json.dumps(
        verify_load_integrity(),
        indent=4
    ))
