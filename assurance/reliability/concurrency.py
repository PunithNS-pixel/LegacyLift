import json
import uuid
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from assurance.reliability.database import get_connection
from assurance.reliability.banking import withdraw


def test_concurrent_withdrawals():
    run_id = uuid.uuid4().hex
    account_id = "C" + run_id[:19]

    initial_balance = 1000000
    withdrawal_amount = 50000
    total_requests = 100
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
            "Concurrency Test Account",
            initial_balance
        ))

        connection.commit()

    finally:
        connection.close()

    def execute_request(index):
        transaction_id = f"CON-{run_id}-{index}"

        return withdraw(
            transaction_id,
            account_id,
            withdrawal_amount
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

    expected_success = initial_balance // withdrawal_amount

    expected_rejections = total_requests - expected_success

    expected_final_balance = (
        initial_balance - expected_success * withdrawal_amount
    )

    checks = {
        "no_overdraft": final_balance >= 0,

        "correct_success_count": (
            counts["COMMITTED"] == expected_success
        ),

        "correct_rejection_count": (
            counts["REJECTED"] == expected_rejections
        ),

        "rejected_for_insufficient_balance": all(
            result.get("reason") == "Insufficient balance"
            for result in results
            if result["status"] == "REJECTED"
        ),

        "correct_final_balance": (
            final_balance == expected_final_balance
        ),

        "database_transaction_count": (
            committed_count == counts["COMMITTED"]
        ),

        "correct_committed_amount": (
            committed_amount ==
            expected_success * withdrawal_amount
        ),

        "ledger_entry_count": (
            ledger_count == committed_count
        ),

        "ledger_reconciled": (
            initial_balance + ledger_total == final_balance
            and ledger_total == -committed_amount
        ),

        "no_unexpected_errors": (
            counts["COMMITTED"] + counts["REJECTED"]
            == total_requests
        )
    }

    return {
        "test": "CONCURRENT_WITHDRAWALS",
        "account_id": account_id,
        "initial_balance": initial_balance,
        "withdrawal_amount": withdrawal_amount,
        "total_requests": total_requests,
        "concurrent_workers": workers,
        "committed": counts["COMMITTED"],
        "rejected": counts["REJECTED"],
        "response_counts": dict(counts),
        "final_balance": final_balance,
        "database_commits": committed_count,
        "ledger_entries": ledger_count,
        "ledger_total": int(ledger_total),
        "elapsed_seconds": round(elapsed, 3),
        "requests_per_second": round(
            total_requests / elapsed, 2
        ),
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "FAIL"
    }


if __name__ == "__main__":
    print("=== LegacyLift Concurrent Withdrawal Test ===")

    report = test_concurrent_withdrawals()

    print(json.dumps(report, indent=4))

