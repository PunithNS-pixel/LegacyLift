from collections import Counter, defaultdict


def verify_ledger(opening, closing, entries):
    calculated = opening.copy()
    transaction_totals = defaultdict(int)
    entry_ids = []
    invalid_entries = []

    for entry in entries:
        account = entry["account_id"]
        amount = entry["amount"]
        transaction_id = entry["transaction_id"]
        entry_id = entry["entry_id"]

        entry_ids.append(entry_id)

        if account not in opening or type(amount) is not int:
            invalid_entries.append(entry_id)
            continue

        calculated[account] += amount
        transaction_totals[transaction_id] += amount

    duplicate_entries = [
        entry_id
        for entry_id, count in Counter(entry_ids).items()
        if count > 1
    ]

    unbalanced_transactions = {
        transaction_id: total
        for transaction_id, total in transaction_totals.items()
        if total != 0
    }

    mismatches = {}

    for account in set(calculated) | set(closing):
        expected = calculated.get(account)
        actual = closing.get(account)

        if expected != actual:
            mismatches[account] = {
                "expected": expected,
                "actual": actual
            }

    checks = {
        "valid_entries": not invalid_entries,
        "unique_entries": not duplicate_entries,
        "balanced_transactions": not unbalanced_transactions,
        "ledger_reconciled": not mismatches,
        "valid_balances": all(
            type(value) is int and value >= 0
            for value in closing.values()
        )
    }

    return {
        "total_entries": len(entries),
        "checks": checks,
        "invalid_entries": invalid_entries,
        "duplicate_entries": duplicate_entries,
        "unbalanced_transactions": unbalanced_transactions,
        "balance_mismatches": mismatches,
        "status": "PASS" if all(checks.values()) else "FAIL"
    }


if __name__ == "__main__":
    import json

    opening = {
        "A001": 1000000,
        "A002": 500000
    }

    closing = {
        "A001": 800000,
        "A002": 700000
    }

    entries = [
        {
            "entry_id": "E001",
            "transaction_id": "TX001",
            "account_id": "A001",
            "amount": -200000
        },
        {
            "entry_id": "E002",
            "transaction_id": "TX001",
            "account_id": "A002",
            "amount": 200000
        }
    ]

    print("=== VALID LEDGER ===")
    print(json.dumps(
        verify_ledger(opening, closing, entries),
        indent=4
    ))

    print("\n=== MISSING CREDIT ENTRY ===")
    print(json.dumps(
        verify_ledger(opening, closing, entries[:1]),
        indent=4
    ))

    print("\n=== DUPLICATE LEDGER ENTRY ===")
    print(json.dumps(
        verify_ledger(opening, closing, entries + [entries[0]]),
        indent=4
    ))
