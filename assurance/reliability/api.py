from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from assurance.reliability.database import get_connection
from assurance.reliability.banking import transfer, withdraw

app = FastAPI(
    title="LegacyLift Banking Benchmark",
    description="Isolated banking API for assurance testing",
    version="1.0.0"
)


class WithdrawalRequest(BaseModel):
    transaction_id: str = Field(min_length=1, max_length=100)
    account_id: str = Field(min_length=1, max_length=20)
    amount: int = Field(gt=0, strict=True)


class TransferRequest(BaseModel):
    transaction_id: str = Field(min_length=1, max_length=100)
    sender: str = Field(min_length=1, max_length=20)
    receiver: str = Field(min_length=1, max_length=20)
    amount: int = Field(gt=0, strict=True)


@app.get("/")
def home():
    return {
        "service": "LegacyLift Assurance Banking API",
        "status": "RUNNING"
    }


@app.get("/health")
def health():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()

        return {
            "status": "UP",
            "database": "CONNECTED"
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )

    finally:
        if connection is not None:
            connection.close()


@app.get("/accounts/{account_id}")
def get_account(account_id: str):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT account_id, balance
            FROM accounts
            WHERE account_id = %s
        """, (account_id,))

        row = cursor.fetchone()

        if row is None:
            raise HTTPException(
                status_code=404,
                detail="Account not found"
            )

        return {
            "account_id": row[0],
            "balance": row[1],
            "currency_unit": "paise"
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )

    finally:
        if connection is not None:
            connection.close()


def process_response(result):
    status = result["status"]

    if status in ["COMMITTED", "DUPLICATE"]:
        return result

    if status == "REJECTED":
        raise HTTPException(
            status_code=409,
            detail=result
        )

    raise HTTPException(
        status_code=503,
        detail={
            "status": status,
            "message": "Transaction not confirmed"
        }
    )


@app.post("/withdraw")
def withdraw_money(request: WithdrawalRequest):
    result = withdraw(
        request.transaction_id,
        request.account_id,
        request.amount
    )

    return process_response(result)


@app.post("/transfer")
def transfer_money(request: TransferRequest):
    result = transfer(
        request.transaction_id,
        request.sender,
        request.receiver,
        request.amount
    )

    return process_response(result)


from assurance.reliability.traffic_control import TrafficControlMiddleware

app.add_middleware(TrafficControlMiddleware)


from assurance.reliability.database import pool_statistics


@app.get("/metrics/pool")
def database_pool_metrics():
    return pool_statistics()
