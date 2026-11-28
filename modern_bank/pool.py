"""Lazy, bounded per-process pool. No owner credentials in API connections."""
from contextlib import contextmanager
import os
from threading import Lock
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

class PoolConfigurationError(RuntimeError): pass
_lock=Lock()
_pool=None

def get_pool():
    global _pool
    with _lock:
        if _pool is None:
            password=os.getenv("PGPASSWORD","")
            user=os.getenv("PGUSER","")
            if not user or len(password)<16 or password.startswith("REPLACE_"):
                raise PoolConfigurationError("configure application database credentials")
            config=dict(host=os.getenv("PGHOST","postgres"),port=os.getenv("PGPORT","5432"),
                dbname=os.getenv("PGDATABASE","legacylift"),user=user,password=password,
                connect_timeout=5,options="-c statement_timeout=10000 -c lock_timeout=5000 -c idle_in_transaction_session_timeout=10000",
                application_name="legacylift-bank",row_factory=dict_row,autocommit=True)
            if os.getenv("PGSSLMODE"): config["sslmode"]=os.environ["PGSSLMODE"]
            if os.getenv("PGSSLROOTCERT"): config["sslrootcert"]=os.environ["PGSSLROOTCERT"]
            _pool=ConnectionPool(kwargs=config,min_size=1,max_size=8,timeout=5,max_waiting=32,open=False)
            _pool.open()
        return _pool

@contextmanager
def bank_connection():
    with get_pool().connection() as conn:
        yield conn

def close_pool():
    global _pool
    with _lock:
        if _pool is not None:
            _pool.close()
            _pool=None
