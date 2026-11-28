# Database operations and production gates
The included Compose setup is for synthetic demo data only. Production rollout is blocked until the team verifies authorization, backups, monitoring, restore, load, secrets rotation and migration reconciliation.

## Local backup (logical)
From repo root, use:
```sh
docker compose exec -T postgres pg_dump -U legacylift_owner -d legacylift -Fc > legacylift-demo.dump
```
This binary redirect is safe in POSIX shells; on Windows PowerShell 5.1 use pg_dump -f inside the container and docker compose cp, rather than redirecting binary output. Treat dumps as sensitive and store outside Git. A dump is not evidence of a successful restore.

## Restore rehearsal (isolated environment only)
Provision a new database and verify its name is not the source or production database. Use pg_restore with --exit-on-error, restore grants or provision a new restricted role, run migration checks, compare canonical account/ledger snapshots, and record recovery duration. Never run destructive restore against a live database. Document RPO/RTO and rehearse recovery after each schema change.

## AWS RDS deployment requirements
Private subnets, encryption at rest, TLS certificate verification (PGSSLMODE=verify-full and PGSSLROOTCERT), Secrets Manager, dedicated migration role and restricted app role, automated backups/PITR, Multi-AZ where required, monitored connection usage, deadlocks, latency, free storage and replica health. Set pool limits for total application replicas. Confirm failover behavior and retries with identical transaction IDs. Do not run demo seed against migrated customer data.
 
The SQL identity column does not establish commit order. Use an appropriate committed CDC stream or a controlled checkpoint for reconciliation. Hashes and audit rows alone do not establish immutability or formal equivalence.
