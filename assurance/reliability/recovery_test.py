import json
import uuid
import time

from assurance.reliability.database import get_connection
from assurance.reliability.banking import transfer
from assurance.reliability.rollback_test import get_state
from assurance.reliability.disconnect_test import (
    docker_command,
    wait_for_database
)

CONTAINER = "legacylift-assurance-db"


def test_restart_recovery():
    run_id = uuid.uuid4().hex

    sender = "P1" + run_id[:18]
    receiver = "P2" + run_id[:18]
    transaction_id = "RECOVERY-" + run_id

    amount = 200000

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO accounts
                (account_id, customer_name, balance)
            VALUES
                (%s, 'Recovery Sender', 1000000),
                (%s, 'Recovery Receiver', 500000)
        """, (sender, receiver))

        connection.commit()

    finally:
        connection.close()

    initial = get_state(
        sender, receiver, transaction_id
    )

    print("Executing banking transaction...")

    response = transfer(
        transaction_id,
        sender,
        receiver,
        amount
    )

    if response["status"] != "COMMITTED":
        return {
            "test": "CONTAINER_RESTART_RECOVERY",
            "transaction_response": response,
            "status": "FAIL"
        }

    before_restart = get_state(
        sender, receiver, transaction_id
    )

    started_before = docker_command(
        "inspect",
        "--format",
        "{{.State.StartedAt}}",
        CONTAINER
    )

    print("Restarting PostgreSQL container...")

    start = time.perf_counter()

    docker_command("restart", CONTAINER)

    recovered = wait_for_database()

    recovery_time = time.perf_counter() - start

    if not recovered:
        return {
            "test": "CONTAINER_RESTART_RECOVERY",
            "database_recovered": False,
            "status": "FAIL"
        }

    started_after = docker_command(
        "inspect",
        "--format",
        "{{.State.StartedAt}}",
        CONTAINER
    )

    after_restart = get_state(
        sender, receiver, transaction_id
    )

    print("Replaying committed transaction ID...")

    duplicate = transfer(
        transaction_id,
        sender,
        receiver,
        amount
    )

    after_retry = get_state(
        sender, receiver, transaction_id
    )

    checks = {
        "transaction_committed": (
            response["status"] == "COMMITTED"
        ),

        "container_restarted": (
            started_before != started_after
        ),

        "database_recovered": recovered,

        "correct_sender_balance": (
            after_restart["balances"][sender] == 800000
        ),

        "correct_receiver_balance": (
            after_restart["balances"][receiver] == 700000
        ),

        "money_conserved": (
            sum(initial["balances"].values()) ==
            sum(after_restart["balances"].values())
        ),

        "transaction_persisted": (
            after_restart["transaction_count"] == 1
        ),

        "ledger_persisted": (
            after_restart["ledger_count"] == 2
        ),

        "ledger_balanced": (
            after_restart["ledger_total"] == 0
        ),

        "database_state_preserved": (
            before_restart == after_restart
        ),

        "idempotency_survived_restart": (
            duplicate["status"] == "DUPLICATE"
        ),

        "no_duplicate_deduction": (
            after_restart == after_retry
        )
    }

    return {
        "test": "CONTAINER_RESTART_RECOVERY",
        "transaction_id": transaction_id,
        "initial_state": initial,
        "before_restart": before_restart,
        "after_restart": after_restart,
        "after_retry": after_retry,
        "transaction_response": response,
        "duplicate_response": duplicate,
        "recovery_time_seconds": round(recovery_time, 3),
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "FAIL"
    }


if __name__ == "__main__":
    print("=== LegacyLift Container Recovery Test ===")

    report = test_restart_recovery()

    print(json.dumps(report, indent=4))
