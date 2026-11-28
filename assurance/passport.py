import json
import uuid
import hashlib

from pathlib import Path
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parents[1]

REPORTS = ROOT / "evidence" / "reports"

PIPELINE_DIR = REPORTS / "pipeline"

PASSPORT_DIR = REPORTS / "passport"


def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_verified_pipeline():

    path = PIPELINE_DIR / "pipeline_latest.json"
    checksum_path = PIPELINE_DIR / "pipeline_latest.sha256"

    if not path.exists() or not checksum_path.exists():
        raise RuntimeError("Pipeline evidence is missing")

    raw = path.read_bytes()

    actual = hashlib.sha256(raw).hexdigest()

    expected = checksum_path.read_text().strip().lower()

    if actual != expected:
        raise RuntimeError("Pipeline evidence checksum mismatch")

    return json.loads(raw.decode("utf-8-sig")), actual


def generate_passport():

    pipeline, pipeline_hash = load_verified_pipeline()

    modules = {
        item["module"]: item
        for item in pipeline["modules"]
    }

    expected_modules = {"A", "B", "C", "D", "E"}

    if (
        set(modules) != expected_modules
        or len(pipeline["modules"]) != 5
    ):
        raise RuntimeError("Invalid pipeline module set")

    reliability = modules["D"]

    mutation = modules["E"]

    formal = modules["B"]

    comparison = reliability.get(
        "performance_comparison"
    ) or []

    stress = next(
        (
            item for item in comparison
            if item.get("users") == 500
        ),
        {}
    )

    module_results = []

    for mid in sorted(expected_modules):

        module = modules[mid]

        module_results.append({
            "module": mid,
            "name": module["name"],
            "status": module["status"],
            "execution_mode": module.get("execution_mode"),
            "duration_seconds": module.get("duration_seconds")
        })

    statuses = [
        item["status"] for item in module_results
    ]

    if any(
        status in ["FAIL", "ERROR", "INVALID_BASELINE"]
        for status in statuses
    ):
        overall = "FAIL"

    elif any(
        status not in ["PASS", "PARTIALLY_VERIFIED"]
        for status in statuses
    ):
        overall = "INCOMPLETE"

    elif all(status == "PASS" for status in statuses):
        overall = "PASS"

    else:
        overall = "PARTIALLY_VERIFIED"

    blockers = []

    for module in module_results:

        if module["status"] != "PASS":

            blockers.append({
                "module": module["module"],
                "status": module["status"],
                "reason": module["name"] + " not fully verified"
            })

    blockers.append({
        "module": "INTEGRATION",
        "reason": "Production application integration not verified"
    })

    blockers.append({
        "module": "PROVENANCE",
        "reason": "Saved reliability evidence is not source-revision bound"
    })

    passport_id = str(uuid.uuid4())

    passport = {

        "schema_version": "1.0.0",

        "project": "LegacyLift",

        "passport_id": passport_id,

        "verification_id": pipeline["verification_id"],

        "issued_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "verification_generated_at": pipeline.get(
            "generated_at"
        ),

        "document_type": "VERIFICATION_PASSPORT",

        "scope": pipeline.get("scope"),

        "status": overall,

        "modules": module_results,

        "summary": pipeline["summary"],

        "formal_verification": {
            "solver_status": formal.get("solver_status"),
            "status": formal["status"],
            "details": formal.get("details")
        },

        "mutation_testing": {
            "total_mutants": mutation.get("total_mutants"),
            "detected_mutants": mutation.get("killed"),
            "surviving_mutants": mutation.get("survived"),
            "execution_errors": mutation.get("errors"),
            "mutation_score_percent": mutation.get(
                "mutation_score_percent"
            )
        },

        "reliability": {
            "status": reliability["status"],
            "summary": reliability.get("summary"),
            "stress_test": stress,
            "performance_comparison": comparison,
            "execution_mode": "SAVED_EVIDENCE"
        },

        "evidence": {
            "pipeline_sha256": pipeline_hash,
            "pipeline_checksum_valid": True,
            "reliability_sha256": reliability.get(
                "evidence_sha256"
            ),
            "reliability_checksum_valid": reliability.get(
                "checksum_valid"
            )
        },

        "deployment": {
            "approved": False,
            "decision": "BLOCKED",
            "blockers": blockers
        },

        "limitations": pipeline.get("limitations", []),

        "production_ready": False
    }

    PASSPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output = json.dumps(passport, indent=4)

    latest = PASSPORT_DIR / "passport_latest.json"

    archive = PASSPORT_DIR / (
        "passport_" + passport_id + ".json"
    )

    latest.write_text(output, encoding="utf-8")

    archive.write_text(output, encoding="utf-8")

    checksum = sha256_file(latest)

    (
        PASSPORT_DIR / "passport_latest.sha256"
    ).write_text(
        checksum + "\n",
        encoding="ascii"
    )

    print("\n=== LEGACYLIFT VERIFICATION PASSPORT ===")
    print("Passport ID:", passport_id)
    print("Verification ID:", pipeline["verification_id"])
    print("Status:", overall)
    print("Deployment: BLOCKED")
    print("Evidence checksum:", checksum)
    print("Passport:", latest)

    return passport


if __name__ == "__main__":
    generate_passport()
