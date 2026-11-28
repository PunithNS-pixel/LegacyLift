"""Opt-in integration suite. Creates and drops a NEW randomly named database only."""
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
import psycopg
from psycopg import sql
from psycopg.rows import dict_row
import pytest
from modern_bank.db import migrate,seed_demo,provision_app
from modern_bank.service import execute,snapshot

@pytest.fixture
def database():
    dsn=os.getenv("BANK_TEST_ADMIN_DSN")
    if not dsn: pytest.skip("set BANK_TEST_ADMIN_DSN for an isolated PostgreSQL test server")
    name="lltest_"+uuid.uuid4().hex
    role="llapp_"+uuid.uuid4().hex
    password=uuid.uuid4().hex
    with psycopg.connect(dsn,autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            with psycopg.connect(dsn,dbname=name,row_factory=dict_row) as owner:
                migrate(owner); migrate(owner); seed_demo(owner); seed_demo(owner)
                provision_app(owner,role,password)
            def connection():
                return psycopg.connect(dsn,dbname=name,user=role,password=password,row_factory=dict_row)
            yield connection
        finally:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
            admin.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role)))

def req(tx,op="TRANSFER",amount=1000000):
    result={"transaction_id":tx,"operation":op,"source_account":"ACC-1001","currency":"INR","amount_paise":amount}
    if op=="TRANSFER": result["target_account"]="ACC-1002"
    return result

def test_transfer_idempotency_and_privileges(database):
    with database() as conn:
        first=execute(conn,req("t1"))
        assert first["status"]=="OK"
        assert execute(conn,req("t1"))==first
        with pytest.raises(ValueError): execute(conn,req("t1",amount=1))
        state=snapshot(conn)
        assert [a["balance_paise"] for a in state["accounts"]]==[4000000,3500000,7500000]
        assert state["event_count"]==1
        assert conn.execute("SELECT sum(delta_paise) AS n FROM bank.ledger").fetchone()["n"]==0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with conn.transaction(): conn.execute("DELETE FROM bank.events")

def test_parallel_withdrawal(database):
    def worker(i):
        with database() as conn: return execute(conn,req(str(i),"WITHDRAW",4000000))["status"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(worker,range(2)))==["INSUFFICIENT_FUNDS","OK"]
    with database() as conn:
        assert snapshot(conn)["accounts"][0]["balance_paise"]==1000000

def test_rollback(database):
    with database() as conn:
        with pytest.raises(RuntimeError):
            with conn.transaction():
                execute(conn,req("abort"))
                raise RuntimeError("simulate abort before commit")
        state=snapshot(conn)
        assert state["event_count"]==0
        assert state["accounts"][0]["balance_paise"]==5000000
