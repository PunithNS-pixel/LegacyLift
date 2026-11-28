# Legacy bank v0.3
The original banking demo uses a trusted compiled GnuCOBOL business-rule engine and a Python file/CLI adapter (not a native mainframe emulator). Account creation and account eligibility are adapter rules; deposit, withdrawal, transfer, interest and numeric overflow are COBOL rules.
 
## Run
From repository root:
- docker compose up --build -d
- docker compose exec modernization python -m legacy.bank snapshot
- docker compose exec modernization python -m legacy.bank execute @legacy/records/transfer.json
- docker compose exec modernization python -m legacy.bank snapshot
- docker compose exec modernization python -m legacy.bank history
- docker compose exec modernization python -m pytest -v

The initial synthetic balances are 5,000,000, 2,500,000 and 7,500,000 paise. A 1,000,000-paise transfer from ACC-1001 to ACC-1002 should leave 4,000,000 and 3,500,000 paise; total 15,000,000. Repeating the same request ID returns the same event; use a different ID for a new transfer.

## Data contract
Initial fixed-width ASCII account records: account ID [0:8], customer ID [8:16], unsigned integer paise [16:28], type [28:29] S/C, status [29:30] A/I. Each record ends with LF. Synthetic IDs are ACC-dddd/CUS-dddd. The first use freezes a seed copy in the state directory. The committed JSONL journal is authoritative for subsequent changes, including both transfer sides in one event; replay gives the current snapshot. Every record has sequence, previous_hash, hash, request, status and before/after changes. Hashes are SHA-256 of canonical sorted compact ASCII JSON, excluding the hash field itself. Genesis hashes the object {"seed_sha256": "<raw initial file SHA-256>"}.
Read snapshot/history via the CLI; for consistent external extraction stop writes or capture under the same file lock. CREATE is a separate adapter operation, not yet part of the shared transaction schema; it requires customer_id and account_type with no amount. Interest requires amount_paise=0 and credits the current balance at the agreed rate. Transaction requests are idempotent by transaction_id; same ID with changed payload is rejected. All amounts use integer paise.
## Limits
Single-host POSIX file lock; O(journal length) replay, not a production datastore. A torn journal fails closed and requires operator recovery; no automatic recovery or proof of arbitrary crash durability. Hash chain detects accidental corruption but is not authenticated against a malicious writer. No HTTP exposure of transaction execution, real customers, external payments, account authentication, overdrafts or interest scheduling. The structured parser from v0.2 does not support EVALUATE yet. Tests against real COBOL require GnuCOBOL. Docker volume persists state across normal restarts; do not remove it unless intentionally resetting demo data.
