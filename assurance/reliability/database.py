import os
import json
import pg8000.dbapi


def create_raw_connection():
    return pg8000.dbapi.connect(
        host=os.getenv("ASSURANCE_DB_HOST", "127.0.0.1"),
        port=int(os.getenv("ASSURANCE_DB_PORT", "5435")),
        database=os.getenv("ASSURANCE_DB_NAME", "assurance_db"),
        user=os.getenv("ASSURANCE_DB_USER", "assurance_user"),
        password=os.getenv(
            "ASSURANCE_DB_PASSWORD",
            "assurance_dev_password"
        ),
        timeout=10
    )


def fetch_snapshot():
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
        )

        cursor.execute(
            "SELECT account_id, balance FROM accounts ORDER BY account_id"
        )

        accounts = {
            row[0]: row[1]
            for row in cursor.fetchall()
        }

        cursor.execute("""
            SELECT transaction_id, sender_id, receiver_id,
                   amount, transaction_type, status
            FROM transactions
            ORDER BY transaction_id
        """)

        transactions = [
            {
                "transaction_id": row[0],
                "sender_id": row[1],
                "receiver_id": row[2],
                "amount": row[3],
                "transaction_type": row[4],
                "status": row[5]
            }
            for row in cursor.fetchall()
        ]

        cursor.execute("""
            SELECT entry_id, transaction_id, account_id, amount
            FROM ledger_entries
            ORDER BY entry_id
        """)

        ledger = [
            {
                "entry_id": row[0],
                "transaction_id": row[1],
                "account_id": row[2],
                "amount": row[3]
            }
            for row in cursor.fetchall()
        ]

        connection.commit()

        return {
            "accounts": accounts,
            "transactions": transactions,
            "ledger_entries": ledger,
            "account_count": len(accounts),
            "transaction_count": len(transactions),
            "ledger_count": len(ledger),
            "total_balance": sum(accounts.values())
        }

    finally:
        connection.close()


if __name__ == "__main__":
    print("=== LegacyLift Database Connectivity ===")

    snapshot = fetch_snapshot()

    print("PostgreSQL connection: SUCCESS")
    print(json.dumps(snapshot, indent=4))


from assurance.reliability.connection_pool import ConnectionPool

import os

POOL = ConnectionPool(
    create_raw_connection,
    max_size=int(os.getenv("ASSURANCE_POOL_SIZE", "20"))
)


def get_connection():
    return POOL.acquire()


def pool_statistics():
    return POOL.statistics()
