import logging

from assurance.reliability.database import get_connection


def execute_transaction(
    transaction_id,
    sender,
    amount,
    receiver=None,
    inject_failure=False
):

    transaction_type = (
        "TRANSFER" if receiver is not None
        else "WITHDRAWAL"
    )

    if type(amount) is not int or amount <= 0:
        return {
            "status": "REJECTED",
            "reason": "Invalid amount"
        }

    if sender == receiver:
        return {
            "status": "REJECTED",
            "reason": "Same account transfer"
        }

    connection = None
    commit_started = False

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SET LOCAL lock_timeout = '5s'
        """)

        cursor.execute("""
            SET LOCAL statement_timeout = '10s'
        """)

        cursor.execute("""
            SELECT pg_advisory_xact_lock(
                hashtext(%s)::bigint
            )
        """, (transaction_id,))

        cursor.execute("""
            SELECT sender_id, receiver_id, amount,
                   transaction_type, status
            FROM transactions
            WHERE transaction_id = %s
        """, (transaction_id,))

        existing = cursor.fetchone()

        if existing is not None:

            expected = (
                sender,
                receiver,
                amount,
                transaction_type,
                "COMMITTED"
            )

            connection.rollback()

            if tuple(existing) == expected:
                return {
                    "status": "DUPLICATE",
                    "transaction_id": transaction_id
                }

            return {
                "status": "REJECTED",
                "reason": "Conflicting transaction ID"
            }

        if receiver is not None:

            cursor.execute("""
                SELECT account_id, balance
                FROM accounts
                WHERE account_id IN (%s, %s)
                ORDER BY account_id
                FOR UPDATE
            """, (sender, receiver))

        else:

            cursor.execute("""
                SELECT account_id, balance
                FROM accounts
                WHERE account_id = %s
                FOR UPDATE
            """, (sender,))

        balances = dict(cursor.fetchall())

        if sender not in balances or (
            receiver is not None
            and receiver not in balances
        ):
            connection.rollback()

            return {
                "status": "REJECTED",
                "reason": "Account not found"
            }

        if balances[sender] < amount:

            connection.rollback()

            return {
                "status": "REJECTED",
                "reason": "Insufficient balance"
            }

        cursor.execute("""
            INSERT INTO transactions (
                transaction_id,
                sender_id,
                receiver_id,
                amount,
                transaction_type,
                status
            )
            VALUES (%s, %s, %s, %s, %s, 'COMMITTED')
        """, (
            transaction_id,
            sender,
            receiver,
            amount,
            transaction_type
        ))

        if inject_failure:

            cursor.execute("""
                UPDATE accounts
                SET balance = balance - %s
                WHERE account_id = %s
            """, (amount, sender))

            cursor.execute("""
                INSERT INTO ledger_entries (
                    transaction_id,
                    account_id,
                    amount
                )
                VALUES (%s, %s, %s)
            """, (
                transaction_id,
                sender,
                -amount
            ))

            raise RuntimeError(
                "Injected failure after debit"
            )

        if receiver is not None:

            cursor.execute("""
                UPDATE accounts
                SET balance = balance + CASE
                    WHEN account_id = %s THEN -CAST(%s AS BIGINT)
                    WHEN account_id = %s THEN CAST(%s AS BIGINT)
                    ELSE 0
                END
                WHERE account_id IN (%s, %s)
            """, (
                sender, amount,
                receiver, amount,
                sender, receiver
            ))

            cursor.execute("""
                INSERT INTO ledger_entries (
                    transaction_id,
                    account_id,
                    amount
                )
                VALUES
                    (%s, %s, %s),
                    (%s, %s, %s)
            """, (
                transaction_id, sender, -amount,
                transaction_id, receiver, amount
            ))

        else:

            cursor.execute("""
                UPDATE accounts
                SET balance = balance - %s
                WHERE account_id = %s
            """, (amount, sender))

            cursor.execute("""
                INSERT INTO ledger_entries (
                    transaction_id,
                    account_id,
                    amount
                )
                VALUES (%s, %s, %s)
            """, (
                transaction_id,
                sender,
                -amount
            ))

        commit_started = True
        connection.commit()

        return {
            "status": "COMMITTED",
            "transaction_id": transaction_id,
            "transaction_type": transaction_type,
            "amount": amount
        }

    except Exception as error:

        logging.exception(
            "BANKING_TRANSACTION_FAILURE: %s",
            transaction_id
        )

        rolled_back = False

        if connection is not None:
            try:
                connection.rollback()
                rolled_back = True
            except Exception:
                pass

        if commit_started:
            status = "UNKNOWN"
        elif rolled_back:
            status = "ROLLED_BACK"
        else:
            status = "ERROR"

        return {
            "status": status,
            "transaction_id": transaction_id,
            "reason": str(error)
        }

    finally:

        if connection is not None:
            connection.close()


def transfer(
    transaction_id,
    sender,
    receiver,
    amount,
    inject_failure=False
):
    return execute_transaction(
        transaction_id,
        sender,
        amount,
        receiver,
        inject_failure
    )


def withdraw(
    transaction_id,
    account_id,
    amount
):
    return execute_transaction(
        transaction_id,
        account_id,
        amount
    )

