import argparse, json, os
from pathlib import Path
from pipeline import extract, reconcile, SCHEMAS

if __name__ == "__main__":
    import psycopg
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,default=Path("fixtures"))
    p.add_argument("--report",type=Path,default=Path("output/audit.json"))
    a=p.parse_args()
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        target={t:conn.execute(f"SELECT * FROM ll_data.{t}").fetchall() for t in SCHEMAS}
    result=reconcile(extract(a.source),target)
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result["passed"] else 1)
