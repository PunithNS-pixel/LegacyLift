import csv
import json
import uuid
import hashlib

from pathlib import Path
from datetime import datetime, timezone

from assurance.mutation.engine import run_mutation_engine


ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = ROOT / "evidence/reports/mutation"


def generate_mutation_report():

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    result = run_mutation_engine()

    verification_id = str(uuid.uuid4())

    report = {
        "project": "LegacyLift",
        "module": "E - Mutation Testing",
        "verification_id": verification_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "scope": "Controlled synthetic banking source mutations",

        **result,

        "limitations": [
            "Selected controlled mutants only",
            "Interest reference checked against actual COBOL",
            "State mutations use synthetic banking implementations",
            "Not repository-wide production mutation coverage",
            "Execution errors do not count as killed mutants"
        ],

        "production_ready": False
    }

    output = json.dumps(report, indent=4)

    latest = REPORT_DIR / "mutation_latest.json"

    latest.write_text(output, encoding="utf-8")

    archive = REPORT_DIR / (
        "mutation_" + verification_id + ".json"
    )

    archive.write_text(output, encoding="utf-8")

    with (REPORT_DIR / "mutation_summary.csv").open(
        "w", encoding="utf-8", newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "mutation_id",
                "category",
                "description",
                "status",
                "detected",
                "duration_seconds"
            ]
        )

        writer.writeheader()

        for item in report["results"]:
            writer.writerow({
                key: item[key]
                for key in writer.fieldnames
            })

    checksum = hashlib.sha256(
        latest.read_bytes()
    ).hexdigest()

    (REPORT_DIR / "mutation_latest.sha256").write_text(
        checksum + "\n",
        encoding="ascii"
    )

    print("\n=== LEGACYLIFT MUTATION EVIDENCE ===")
    print("Total:", report.get("total_mutants"))
    print("Killed:", report.get("killed"))
    print("Survived:", report.get("survived"))
    print("Errors:", report.get("errors"))
    print("Score:", report.get("mutation_score_percent"))
    print("Status:", report["status"])
    print("Report:", latest)

    return report


if __name__ == "__main__":

    report = generate_mutation_report()

    raise SystemExit(
        0 if report["status"] == "PASS" else 1
    )
