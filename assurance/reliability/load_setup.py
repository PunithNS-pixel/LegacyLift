import json
from assurance.reliability.database import get_connection


def setup_load_accounts():
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO accounts (
                account_id, customer_name, balance
            )
            VALUES
                ('LOAD001', 'Load Test Sender', 100000000),
                ('LOAD002', 'Load Test Receiver', 100000000)
            ON CONFLICT (account_id) DO NOTHING
        """)

        connection.commit()

        cursor.execute("""
            SELECT account_id, balance
            FROM accounts
            WHERE account_id IN ('LOAD001', 'LOAD002')
            ORDER BY account_id
        """)

        accounts = dict(cursor.fetchall())

        return {
            "accounts": accounts,
            "total_balance": sum(accounts.values()),
            "status": "READY"
        }

    finally:
        connection.close()


if __name__ == "__main__":
    print(json.dumps(setup_load_accounts(), indent=4))
