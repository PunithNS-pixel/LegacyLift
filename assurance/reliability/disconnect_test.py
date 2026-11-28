import json
import uuid
import time
import subprocess

from assurance.reliability.database import get_connection
from assurance.reliability.banking import withdraw

CONTAINER = "legacylift-assurance-db"


def docker_command(*args):
    return subprocess.run(
        ["docker", *args],
        capture_output=True,
        text=True,
        timeout=60,
        check=True
    ).stdout.strip()


def wait_for_database(timeout=60):
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        try:
            connection = get_connection()
            cursor = connection.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            connection.close()
            return True

        except Exception:
            time.sleep(2)

    return False


def get_state(account_id, transaction_id):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT balance FROM accounts
            WHERE account_id = %s
        """, (account_id,))

        balance = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*) FROM transactions
            WHERE transaction_id = %s
        """, (transaction_id,))

        transactions = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*) FROM ledger_entries
            WHERE transaction_id = %s
        """, (transaction_id,))

        ledger = cursor.fetchone()[0]

        return {
            "balance": balance,
            "transactions": transactions,
            "ledger_entries": ledger
        }

    finally:
        connection.close()


def test_database_disconnect():
    run_id = uuid.uuid4().hex

    account_id = "F" + run_id[:19]
    transaction_id = "DISCONNECT-" + run_id

    initial_balance = 1000000
    withdrawal_amount = 200000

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
            "Database Failure Test",
            initial_balance
        ))

        connection.commit()

    finally:
        connection.close()

    before = get_state(account_id, transaction_id)

    print("Stopping isolated PostgreSQL container...")

    try:
        docker_command("stop", CONTAINER)

        container_status = docker_command(
            "inspect",
            "--format",
            "{{.State.Running}}",
            CONTAINER
        )

        database_stopped = container_status == "false"

        print("Attempting withdrawal during database outage...")

        response = withdraw(
            transaction_id,
            account_id,
            withdrawal_amount
        )

    finally:
        print("Restarting PostgreSQL container...")

        docker_command("start", CONTAINER)

        recovered = wait_for_database()

    if not recovered:
        return {
            "test": "DATABASE_DISCONNECTION",
            "database_recovered": False,
            "status": "FAIL"
        }

    after = get_state(account_id, transaction_id)

    checks = {
        "database_was_stopped": database_stopped,

        "failure_reported": (
            response["status"] == "ERROR"
        ),

        "no_false_success": (
            response["status"] not in
            ["COMMITTED", "DUPLICATE"]
        ),

        "database_recovered": recovered,

        "balance_unchanged": (
            before["balance"] == after["balance"]
        ),

        "no_committed_transaction": (
            after["transactions"] == 0
        ),

        "no_ledger_entries": (
            after["ledger_entries"] == 0
        ),

        "database_state_preserved": (
            before == after
        )
    }

    return {
        "test": "DATABASE_DISCONNECTION",
        "account_id": account_id,
        "transaction_id": transaction_id,
        "withdrawal_amount": withdrawal_amount,
        "transaction_response": response,
        "before": before,
        "after": after,
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "FAIL"
    }


if __name__ == "__main__":
    print("=== LegacyLift Database Disconnection Test ===")

    report = test_database_disconnect()

    print(json.dumps(report, indent=4))
