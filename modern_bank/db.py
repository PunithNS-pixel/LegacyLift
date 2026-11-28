"""PostgreSQL connection, migration and seed commands."""
import argparse
import hashlib
import os
from pathlib import Path
import psycopg
from psycopg import sql
from psycopg.rows import dict_row

ROOT=Path(__file__).resolve().parent
def connect(owner=False, **overrides):
    cfg=dict(host=os.environ.get("PGHOST","postgres"),port=os.environ.get("PGPORT","5432"),
             dbname=os.environ.get("PGDATABASE","legacylift"),
             user=os.environ["PGOWNER" if owner else "PGUSER"],
             password=os.environ["PGOWNER_PASSWORD" if owner else "PGPASSWORD"],
             connect_timeout=5,options="-c statement_timeout=10000 -c lock_timeout=5000 -c idle_in_transaction_session_timeout=10000",
             application_name="legacylift-migration" if owner else "legacylift-bank",row_factory=dict_row)
    if os.getenv("PGSSLMODE"): cfg["sslmode"]=os.environ["PGSSLMODE"]
    if os.getenv("PGSSLROOTCERT"): cfg["sslrootcert"]=os.environ["PGSSLROOTCERT"]
    cfg.update(overrides)
    return psycopg.connect(**cfg)

def migrate(conn):
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(900,1)")
        conn.execute("CREATE SCHEMA IF NOT EXISTS bank")
        conn.execute("CREATE TABLE IF NOT EXISTS bank.schema_migrations (version text PRIMARY KEY, sha256 text NOT NULL)")
        for path in sorted((ROOT/"migrations").glob("*.sql")):
            raw=path.read_bytes(); fingerprint=hashlib.sha256(raw).hexdigest()
            row=conn.execute("SELECT sha256 FROM bank.schema_migrations WHERE version=%s",(path.name,)).fetchone()
            if row:
                if row["sha256"]!=fingerprint: raise RuntimeError("applied migration was modified: "+path.name)
                continue
            conn.execute(raw.decode(),prepare=False)
            conn.execute("INSERT INTO bank.schema_migrations VALUES (%s,%s)",(path.name,fingerprint))

def provision_app(conn, name, password):
    if not name or len(password)<16 or password.startswith('REPLACE_'): raise ValueError("use an application database password of at least 16 characters")
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(900,2)")
        if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname=%s",(name,)).fetchone():
            conn.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS").format(sql.Identifier(name)))
        flags=conn.execute("SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname=%s",(name,)).fetchone()
        if any(flags.values()): raise RuntimeError("application role is privileged")
        role=sql.Identifier(name)
        conn.execute(sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(role,sql.Literal(password)))
        conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(conn.info.dbname),role))
        conn.execute(sql.SQL("GRANT USAGE ON SCHEMA bank TO {}").format(role))
        conn.execute(sql.SQL("GRANT SELECT, INSERT ON bank.accounts TO {}").format(role))
        conn.execute(sql.SQL("GRANT UPDATE (balance_paise) ON bank.accounts TO {}").format(role))
        conn.execute(sql.SQL("GRANT SELECT, INSERT ON bank.events, bank.ledger TO {}").format(role))
        conn.execute(sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA bank TO {}").format(role))
        conn.execute(sql.SQL("GRANT USAGE ON SCHEMA ll_modern TO {}").format(role))
        conn.execute(sql.SQL("GRANT SELECT, INSERT ON ALL TABLES IN SCHEMA ll_modern TO {}").format(role))
        conn.execute(sql.SQL("GRANT UPDATE (status,attempts,lease_token,lease_until,available_at,proposal_id,error,updated_at) ON ll_modern.jobs TO {}").format(role))
        conn.execute(sql.SQL("GRANT UPDATE (status,updated_at) ON ll_modern.runs TO {}").format(role))
        conn.execute(sql.SQL("GRANT UPDATE (state,job_id,reason) ON ll_modern.run_units TO {}").format(role))
        conn.execute(sql.SQL("GRANT UPDATE (runs,status,error,attempts,updated_at) ON ll_modern.projects TO {}").format(role))
        conn.execute(sql.SQL("GRANT UPDATE (status,attempts,error,artifact,error_history) ON ll_modern.project_parts TO {}").format(role))

def seed_demo(conn):
    # Deliberately separate from live migration. Never overwrite existing accounts.
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(900,1)")
        if conn.execute("SELECT 1 FROM bank.metadata WHERE key='demo_seed_v1'").fetchone(): return
        if conn.execute("SELECT 1 FROM bank.accounts LIMIT 1").fetchone() or conn.execute("SELECT 1 FROM bank.events LIMIT 1").fetchone():
            raise RuntimeError("refusing to seed a nonempty database")
        for i,amount in enumerate((5000000,2500000,7500000),1001):
            conn.execute("INSERT INTO bank.accounts VALUES (%s,%s,%s,'SAVINGS','ACTIVE')",
                         (f"ACC-{i}",f"CUS-{i-1000:04d}",amount))
        conn.execute("INSERT INTO bank.metadata VALUES ('demo_seed_v1','synthetic')")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--demo-seed",action="store_true")
    args=parser.parse_args()
    with connect(owner=True) as conn:
        migrate(conn)
        provision_app(conn,os.environ["PGUSER"],os.environ["PGPASSWORD"])
        if args.demo_seed: seed_demo(conn)

if __name__=="__main__": main()
