import json
import time
import uuid
import hashlib
import sys
import subprocess

from pathlib import Path
from datetime import datetime, timezone

from assurance.differential.engine import verify
from assurance.formal_z3.solver import verify_interest
from assurance.mutation.engine import run_mutation_engine


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "evidence" / "reports"
PIPELINE_DIR = REPORTS / "pipeline"

BALANCES = [
    0, 1, 99, 100,
    9999, 10000, 10001,
    20000, 100000, 10000000
]


def differential_module():

    results = [
        verify(balance)
        for balance in BALANCES
    ]

    passed = sum(
        item["status"] == "PASS"
        for item in results
    )

    return {
        "module": "A",
        "name": "Differential Execution",
        "execution_mode": "LIVE",
        "total_cases": len(results),
        "passed_cases": passed,
        "failed_cases": len(results) - passed,
        "results": results,
        "status": (
            "PASS"
            if passed == len(results)
            else "FAIL"
        )
    }


def formal_module():

    result = verify_interest()

    solver_status = result.get(
        "solver_status",
        result.get("result", result.get("status"))
    )

    solver_status = str(solver_status).upper()

    if solver_status == "UNSAT":
        status = "PASS"

    elif solver_status == "SAT":
        status = "FAIL"

    else:
        status = "UNVERIFIED"

    return {
        "module": "B",
        "name": "Formal Verification",
        "execution_mode": "LIVE",
        "solver_status": solver_status,
        "details": result,
        "status": status
    }


def invariants_module():

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/assurance/test_invariants.py",
            "-q",
            "--color=no"
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120
    )

    if result.returncode == 0:
        status = "PASS"

    elif result.returncode == 1:
        status = "FAIL"

    else:
        status = "ERROR"

    return {
        "module": "C",
        "name": "Business Invariants",
        "execution_mode": "LIVE",
        "exit_code": result.returncode,
        "test_output": result.stdout,
        "error_output": result.stderr,
        "status": status
    }


def reliability_module():

    path = REPORTS / "reliability_latest.json"

    if not path.exists():
        return {
            "module": "D",
            "name": "Reliability Verification",
            "execution_mode": "SAVED_EVIDENCE",
            "status": "NOT_RUN"
        }

    raw = path.read_bytes()

    result = json.loads(
        raw.decode("utf-8-sig")
    )

    checksum_path = REPORTS / "reliability_latest.sha256"

    actual_hash = hashlib.sha256(raw).hexdigest()

    checksum_valid = (
        checksum_path.exists()
        and checksum_path.read_text().strip().lower()
        == actual_hash.lower()
    )

    return {
        "module": "D",
        "name": "Reliability Verification",
        "execution_mode": "SAVED_EVIDENCE",
        "verification_id": result.get("verification_id"),
        "evidence_generated_at": result.get("generated_at"),
        "summary": result.get("summary"),
        "performance_comparison": result.get(
            "performance_comparison"
        ),
        "evidence_sha256": actual_hash,
        "checksum_valid": checksum_valid,
        "status": (
            result.get("status", "UNVERIFIED")
            if checksum_valid
            else "UNVERIFIED"
        )
    }


def mutation_module():

    result = run_mutation_engine(
        verbose=False
    )

    return {
        "module": "E",
        "name": "Mutation Testing",
        "execution_mode": "LIVE",
        "total_mutants": result.get("total_mutants"),
        "killed": result.get("killed"),
        "survived": result.get("survived"),
        "errors": result.get("errors"),
        "mutation_score_percent": result.get(
            "mutation_score_percent"
        ),
        "categories": result.get("categories"),
        "details": result,
        "status": result["status"]
    }


def execute_module(module_id, name, function):

    start = time.perf_counter()

    try:

        result = function()

    except Exception as error:

        result = {
            "module": module_id,
            "name": name,
            "status": "ERROR",
            "reason": str(error)
        }

    result["duration_seconds"] = round(
        time.perf_counter() - start,
        3
    )

    return result


def run_pipeline():

    start = time.perf_counter()

    verification_id = str(uuid.uuid4())

    definitions = [
        ("A", "Differential Execution", differential_module),
        ("B", "Formal Verification", formal_module),
        ("C", "Business Invariants", invariants_module),
        ("D", "Reliability Verification", reliability_module),
        ("E", "Mutation Testing", mutation_module)
    ]

    results = []

    for module_id, name, function in definitions:

        print(f"Running Module {module_id}: {name}")

        result = execute_module(
            module_id,
            name,
            function
        )

        results.append(result)

        print(
            f"Module {module_id}: "
            f"{result['status']}"
        )

    statuses = [
        result["status"]
        for result in results
    ]

    if any(
        status in ["FAIL", "ERROR", "INVALID_BASELINE"]
        for status in statuses
    ):
        overall = "FAIL"

    elif any(
        status in ["NOT_RUN", "UNVERIFIED", "UNKNOWN"]
        for status in statuses
    ):
        overall = "INCOMPLETE"

    elif all(
        status == "PASS"
        for status in statuses
    ):
        overall = "PASS"

    else:
        overall = "PARTIALLY_VERIFIED"

    report = {
        "project": "LegacyLift",
        "verification_id": verification_id,
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "scope": "Controlled assurance banking benchmark",

        "modules": results,

        "summary": {
            "total_modules": len(results),
            "passed": statuses.count("PASS"),
            "failed": statuses.count("FAIL"),
            "partially_verified": statuses.count(
                "PARTIALLY_VERIFIED"
            ),
            "errors": statuses.count("ERROR"),
            "incomplete": sum(
                status in [
                    "NOT_RUN", "UNKNOWN", "UNVERIFIED"
                ]
                for status in statuses
            )
        },

        "status": overall,
        "deployment_approved": False,
        "production_ready": False,

        "limitations": [
            "Verification targets controlled banking fixtures",
            "Reliability uses previously generated evidence",
            "Reliability evidence is not bound to the current source revision",
            "Formal verification covers the supported interest model",
            "Mutation score covers 30 selected defects",
            "Uploaded application verification is not yet integrated"
        ],

        "elapsed_seconds": round(
            time.perf_counter() - start,
            3
        )
    }

    PIPELINE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output = json.dumps(
        report,
        indent=4
    )

    latest = PIPELINE_DIR / "pipeline_latest.json"

    archive = PIPELINE_DIR / (
        "pipeline_" + verification_id + ".json"
    )

    latest.write_text(
        output,
        encoding="utf-8"
    )

    archive.write_text(
        output,
        encoding="utf-8"
    )

    checksum = hashlib.sha256(
        latest.read_bytes()
    ).hexdigest()

    (
        PIPELINE_DIR / "pipeline_latest.sha256"
    ).write_text(
        checksum + "\n",
        encoding="ascii"
    )

    print("\n=== UNIFIED ASSURANCE SUMMARY ===")
    print(json.dumps(report["summary"], indent=4))
    print("Overall:", overall)
    print("Verification ID:", verification_id)
    print("Report:", latest)

    return report


if __name__ == "__main__":
    run_pipeline()
