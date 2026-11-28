import json
import uuid
import time

from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from assurance.reliability.database import get_connection
from assurance.reliability.banking import withdraw


def test_duplicate_transactions():
    run_id = uuid.uuid4().hex
    account_id = "D" + run_id[:19]
    transaction_id = "DUP-" + run_id

    initial_balance = 1000000
    amount = 200000
    total_requests = 50
    workers = 20

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO accounts (
                account_id, customer_name, balance
            )
            VALUES (%s, %s, %s)
        """, (
            account_id,
            "Duplicate Transaction Test",
            initial_balance
        ))

        connection.commit()

    finally:
        connection.close()

    def execute_request(index):
        return withdraw(
            transaction_id,
            account_id,
            amount
        )

    start = time.perf_counter()

    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(
            executor.map(execute_request, range(total_requests))
        )

    elapsed = time.perf_counter() - start

    counts = Counter(
        result["status"] for result in results
    )

    # Reuse the transaction ID with a different amount.
    conflict = withdraw(
        transaction_id,
        account_id,
        amount + 10000
    )

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT balance FROM accounts
            WHERE account_id = %s
        """, (account_id,))

        final_balance = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*), COALESCE(SUM(amount), 0)
            FROM transactions
            WHERE sender_id = %s
            AND status = 'COMMITTED'
        """, (account_id,))

        committed_count, committed_amount = cursor.fetchone()

        cursor.execute("""
            SELECT COUNT(*), COALESCE(SUM(amount), 0)
            FROM ledger_entries
            WHERE account_id = %s
        """, (account_id,))

        ledger_count, ledger_total = cursor.fetchone()

    finally:
        connection.close()

    checks = {
        "exactly_one_success": (
            counts["COMMITTED"] == 1
        ),

        "duplicate_requests_handled": (
            counts["DUPLICATE"] == total_requests - 1
        ),

        "single_database_transaction": (
            committed_count == 1
        ),

        "correct_deduction": (
            committed_amount == amount
        ),

        "correct_final_balance": (
            final_balance == initial_balance - amount
        ),

        "single_ledger_entry": (
            ledger_count == 1
        ),

        "ledger_reconciled": (
            ledger_total == -amount
            and initial_balance + ledger_total == final_balance
        ),

        "conflicting_payload_rejected": (
            conflict["status"] == "REJECTED"
            and conflict.get("reason") == "Conflicting transaction ID"
        ),

        "no_unexpected_errors": (
            counts["COMMITTED"] + counts["DUPLICATE"]
            == total_requests
        )
    }

    return {
        "test": "CONCURRENT_DUPLICATE_TRANSACTIONS",
        "account_id": account_id,
        "transaction_id": transaction_id,
        "initial_balance": initial_balance,
        "withdrawal_amount": amount,
        "total_requests": total_requests,
        "concurrent_workers": workers,
        "committed": counts["COMMITTED"],
        "duplicates": counts["DUPLICATE"],
        "response_counts": dict(counts),
        "final_balance": final_balance,
        "database_commits": committed_count,
        "committed_amount": int(committed_amount),
        "ledger_entries": ledger_count,
        "ledger_total": int(ledger_total),
        "conflicting_request": conflict,
        "elapsed_seconds": round(elapsed, 3),
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "FAIL"
    }


if __name__ == "__main__":
    print("=== LegacyLift Duplicate Transaction Test ===")

    report = test_duplicate_transactions()

    print(json.dumps(report, indent=4))
