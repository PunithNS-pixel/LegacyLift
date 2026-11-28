def verify_atomicity(before, after, sender, receiver,
                     amount, transaction_status):

    valid_request = (
        type(amount) is int
        and amount > 0
        and sender != receiver
        and sender in before
        and receiver in before
        and before[sender] >= amount
    )

    expected = before.copy()

    if transaction_status == "COMMITTED" and valid_request:
        expected[sender] -= amount
        expected[receiver] += amount

    checks = {
        "valid_request": valid_request,

        "valid_transaction_status": (
            transaction_status in ["COMMITTED", "ROLLED_BACK"]
        ),

        "valid_initial_balances": all(
            type(value) is int and value >= 0
            for value in before.values()
        ),

        "accounts_preserved": (
            set(before.keys()) == set(after.keys())
        ),

        "money_conserved": (
            sum(before.values()) == sum(after.values())
        ),

        "valid_final_balances": all(
            type(value) is int and value >= 0
            for value in after.values()
        ),

        "atomic_state": expected == after
    }

    return {
        "transaction_status": transaction_status,
        "sender": sender,
        "receiver": receiver,
        "amount": amount,
        "before": before,
        "expected_after": expected,
        "actual_after": after,
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "FAIL"
    }


if __name__ == "__main__":
    import json

    before = {
        "A001": 1000000,
        "A002": 500000
    }

    scenarios = [
        (
            "SUCCESSFUL TRANSFER",
            {"A001": 800000, "A002": 700000},
            "COMMITTED"
        ),
        (
            "SUCCESSFUL ROLLBACK",
            {"A001": 1000000, "A002": 500000},
            "ROLLED_BACK"
        ),
        (
            "PARTIAL DEBIT FAILURE",
            {"A001": 800000, "A002": 500000},
            "ROLLED_BACK"
        ),
        (
            "PARTIAL CREDIT FAILURE",
            {"A001": 1000000, "A002": 700000},
            "COMMITTED"
        ),
        (
            "FALSE SUCCESS",
            {"A001": 1000000, "A002": 500000},
            "COMMITTED"
        )
    ]

    for name, after, status in scenarios:
        print(f"\n=== {name} ===")

        result = verify_atomicity(
            before,
            after,
            "A001",
            "A002",
            200000,
            status
        )

        print(json.dumps(result, indent=4))
