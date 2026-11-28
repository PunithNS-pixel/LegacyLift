import hashlib
import json
import sys
import uuid
import subprocess
from pathlib import Path
from datetime import datetime, timezone

import z3

from assurance.differential.engine import verify
from assurance.formal_z3.solver import verify_interest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "shared/fixtures/assurance"
REPORTS = ROOT / "evidence/reports"


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command_output(command):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=30,
        check=True
    )
    return result.stdout.strip()


def generate_report():
    verification_id = str(uuid.uuid4())
    inputs = [0, 1, 5000, 9999, 10000,
              10001, 20000, 10000000]

    results = [verify(value) for value in inputs]

    passed = sum(
        result["status"] == "PASS"
        for result in results
    )

    failed = len(results) - passed
    formal = verify_interest()

    report = {
        "project": "LegacyLift",
        "verification_id": verification_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),

        "source_integrity": {
            "legacy_sha256": file_hash(
                FIXTURES / "interest.cob"
            ),
            "modern_sha256": file_hash(
                FIXTURES / "interest.py"
            )
        },

        "environment": {
            "python": sys.version.split()[0],
            "z3": z3.get_version_string(),
            "docker": command_output(
                ["docker", "--version"]
            ),
            "legacy_image_id": command_output(
                ["docker", "image", "inspect",
                 "legacylift-cobol",
                 "--format", "{{.Id}}"]
            )
        },

        "differential": {
            "total": len(results),
            "passed": passed,
            "failed": failed,
            "status": "PASS" if failed == 0 else "FAIL",
            "results": results
        },

        "formal_verification": formal,

        "business_invariants": "NOT_RUN",
        "reliability": "NOT_RUN",
        "mutation_testing": "NOT_RUN",

        "deployment_allowed": False,

        "overall_status": (
            "FAILED"
            if failed or formal["status"] == "SAT"
            else "PARTIALLY_VERIFIED"
        ),

        "reproduce": [
            "python -m assurance.differential.engine",
            "python -m assurance.formal_z3.solver",
            "python -m assurance.report"
        ]
    }

    REPORTS.mkdir(parents=True, exist_ok=True)

    report_path = REPORTS / f"{verification_id}.json"

    report_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    latest = REPORTS / "latest.json"

    latest.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    print("=== LegacyLift Evidence Report ===")
    print("Verification ID:", verification_id)
    print("Total tests:", len(results))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Formal verification:", formal["status"])
    print("Overall status:", report["overall_status"])
    print("Deployment allowed: False")
    print("Report saved:", report_path)

    return report


if __name__ == "__main__":
    generate_report()
