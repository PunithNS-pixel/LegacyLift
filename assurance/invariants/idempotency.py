from collections import Counter


def verify_idempotency(requests, committed, before, after):
    request_counts = Counter(
        item["transaction_id"] for item in requests
    )

    committed_counts = Counter(
        item["transaction_id"] for item in committed
    )

    duplicate_requests = [
        tx for tx, count in request_counts.items()
        if count > 1
    ]

    duplicate_commits = [
        tx for tx, count in committed_counts.items()
        if count > 1
    ]

    unique_requests = {}
    conflicting_requests = []

    for request in requests:
        tx = request["transaction_id"]

        if tx in unique_requests:
            if unique_requests[tx] != request:
                conflicting_requests.append(tx)
        else:
            unique_requests[tx] = request

    expected = before.copy()
    valid_requests = True

    for request in unique_requests.values():
        account = request["account_id"]
        amount = request["amount"]

        if (
            account not in expected
            or type(amount) is not int
            or amount <= 0
            or expected[account] < amount
        ):
            valid_requests = False
            continue

        expected[account] -= amount

    checks = {
        "valid_requests": valid_requests,
        "no_duplicate_commits": not duplicate_commits,
        "no_conflicting_requests": not conflicting_requests,
        "all_requests_processed_once": (
            committed_counts == Counter(unique_requests.keys())
        ),
        "committed_payloads_match": all(
            unique_requests.get(item["transaction_id"]) == item
            for item in committed
        ),
        "correct_final_balance": expected == after,
        "valid_balances": all(
            type(value) is int and value >= 0
            for value in after.values()
        )
    }

    return {
        "total_requests": len(requests),
        "unique_requests": len(unique_requests),
        "committed_transactions": len(committed),
        "duplicate_requests": duplicate_requests,
        "duplicate_commits": duplicate_commits,
        "conflicting_requests": conflicting_requests,
        "expected_balances": expected,
        "actual_balances": after,
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "FAIL"
    }


if __name__ == "__main__":
    import json

    transaction = {
        "transaction_id": "TX001",
        "account_id": "A001",
        "amount": 200000
    }

    requests = [transaction, transaction.copy()]

    before = {"A001": 1000000}

    print("=== CORRECT IDEMPOTENT TRANSACTION ===")

    print(json.dumps(
        verify_idempotency(
            requests,
            [transaction],
            before,
            {"A001": 800000}
        ),
        indent=4
    ))

    print("\n=== DUPLICATE DEDUCTION ===")

    print(json.dumps(
        verify_idempotency(
            requests,
            [transaction, transaction.copy()],
            before,
            {"A001": 600000}
        ),
        indent=4
    ))

    print("\n=== CONFLICTING TRANSACTION ID ===")

    conflicting = transaction.copy()
    conflicting["amount"] = 300000

    print(json.dumps(
        verify_idempotency(
            [transaction, conflicting],
            [transaction],
            before,
            {"A001": 800000}
        ),
        indent=4
    ))
