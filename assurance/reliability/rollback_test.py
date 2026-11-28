import json
import uuid

from assurance.reliability.database import get_connection
from assurance.reliability.banking import transfer
from assurance.invariants.atomicity import verify_atomicity


def get_state(sender, receiver, transaction_id):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY
        """)

        cursor.execute("""
            SELECT account_id, balance
            FROM accounts
            WHERE account_id IN (%s, %s)
        """, (sender, receiver))

        balances = dict(cursor.fetchall())

        cursor.execute("""
            SELECT COUNT(*)
            FROM transactions
            WHERE transaction_id = %s
        """, (transaction_id,))

        transaction_count = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*), COALESCE(SUM(amount), 0)
            FROM ledger_entries
            WHERE transaction_id = %s
        """, (transaction_id,))

        ledger_count, ledger_total = cursor.fetchone()

        return {
            "balances": balances,
            "transaction_count": transaction_count,
            "ledger_count": ledger_count,
            "ledger_total": int(ledger_total)
        }

    finally:
        connection.close()


def test_rollback():
    run_id = uuid.uuid4().hex

    sender = "R1" + run_id[:18]
    receiver = "R2" + run_id[:18]
    transaction_id = "ROLLBACK-" + run_id

    amount = 200000

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO accounts
                (account_id, customer_name, balance)
            VALUES
                (%s, 'Rollback Sender', 1000000),
                (%s, 'Rollback Receiver', 500000)
        """, (sender, receiver))

        connection.commit()

    finally:
        connection.close()

    before = get_state(
        sender, receiver, transaction_id
    )

    # Inject failure after the sender is debited.
    result = transfer(
        transaction_id,
        sender,
        receiver,
        amount,
        inject_failure=True
    )

    after = get_state(
        sender, receiver, transaction_id
    )

    invariant = verify_atomicity(
        before["balances"],
        after["balances"],
        sender,
        receiver,
        amount,
        result["status"]
    )

    checks = {
        "failure_detected": (
            result["status"] == "ROLLED_BACK"
        ),

        "expected_failure_triggered": (
            result.get("reason") ==
            "Injected failure after debit"
        ),

        "sender_balance_restored": (
            before["balances"][sender] ==
            after["balances"][sender]
        ),

        "receiver_balance_unchanged": (
            before["balances"][receiver] ==
            after["balances"][receiver]
        ),

        "money_conserved": (
            sum(before["balances"].values()) ==
            sum(after["balances"].values())
        ),

        "no_transaction_record": (
            after["transaction_count"] == 0
        ),

        "no_partial_ledger_entries": (
            after["ledger_count"] == 0
        ),

        "ledger_total_zero": (
            after["ledger_total"] == 0
        ),

        "atomicity_verified": (
            invariant["status"] == "PASS"
        ),

        "database_state_unchanged": (
            before == after
        )
    }

    return {
        "test": "POSTGRESQL_ATOMIC_ROLLBACK",
        "transaction_id": transaction_id,
        "transfer_amount": amount,
        "failure_injected": True,
        "transaction_response": result,
        "before": before,
        "after": after,
        "atomicity_verification": invariant,
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "FAIL"
    }


if __name__ == "__main__":
    print("=== LegacyLift PostgreSQL Rollback Test ===")

    report = test_rollback()

    print(json.dumps(report, indent=4))
