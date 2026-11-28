# Member 4: independent local demo
Run commands from data-migration/. Python 3.11+ and Docker required.
```sh
python -m pip install -r requirements.txt
export LOCAL_DB_PASSWORD=local-demo-only
export DATABASE_URL=postgresql://legacylift:local-demo-only@localhost:55432/legacylift
docker compose up -d --wait
python pipeline.py generate --count 100 --seed 42
python pipeline.py migrate
python pipeline.py migrate
python -m pytest -q
python ../evidence/passport.py output/reconciliation.json
```
PowerShell: replace export NAME=value with $env:NAME="value". Use an isolated demo database; migration replaces the dedicated ll_data snapshot schema tables, never production tables. The fixed-width layout is synthetic ASCII, not a generic COBOL copybook parser. Source balances represent opening deposits, interest is recorded separately. The JSON reconciliation report provides normalized snapshot hashes and row differences. Attach actual code, logs and assurance output with repeated --attach kind=path. Approval is always pending in this module. Local tests and AWS deployment must be verified before making claims. Coordinate API integration with TEAM.md; no shared endpoints are changed.
