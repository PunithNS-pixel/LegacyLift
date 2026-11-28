import json
import uuid
import hashlib

from pathlib import Path
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "evidence" / "reports"
GATE_DIR = REPORTS / "deployment"


def load_checked_report(path, checksum_path):

    if not path.is_file():
        raise RuntimeError("Evidence file missing")

    if not checksum_path.is_file():
        raise RuntimeError("Checksum file missing")

    raw = path.read_bytes()

    actual = hashlib.sha256(raw).hexdigest()

    expected = checksum_path.read_text().strip().lower()

    if actual != expected:
        raise RuntimeError("Evidence checksum mismatch")

    report = json.loads(raw.decode("utf-8-sig"))

    if not isinstance(report, dict):
        raise RuntimeError("Invalid evidence format")

    return report, actual


def evaluate_deployment():

    blockers = []
    checks = {}

    passport = {}
    pipeline = {}
    reliability = {}

    try:

        passport, passport_hash = load_checked_report(
            REPORTS / "passport/passport_latest.json",
            REPORTS / "passport/passport_latest.sha256"
        )

        checks["passport_integrity"] = True

    except Exception as error:

        checks["passport_integrity"] = False

        blockers.append({
            "code": "INVALID_PASSPORT",
            "reason": str(error)
        })

    try:

        pipeline, pipeline_hash = load_checked_report(
            REPORTS / "pipeline/pipeline_latest.json",
            REPORTS / "pipeline/pipeline_latest.sha256"
        )

        checks["pipeline_integrity"] = True

    except Exception as error:

        checks["pipeline_integrity"] = False

        blockers.append({
            "code": "INVALID_PIPELINE",
            "reason": str(error)
        })

    try:

        reliability, reliability_hash = load_checked_report(
            REPORTS / "reliability_latest.json",
            REPORTS / "reliability_latest.sha256"
        )

        checks["reliability_integrity"] = True

    except Exception as error:

        checks["reliability_integrity"] = False

        blockers.append({
            "code": "INVALID_RELIABILITY_EVIDENCE",
            "reason": str(error)
        })

    if passport and pipeline:

        verification_matches = (
            passport.get("verification_id")
            == pipeline.get("verification_id")
            and bool(pipeline.get("verification_id"))
        )

        hash_matches = (
            passport.get("evidence", {}).get("pipeline_sha256")
            == pipeline_hash
        )

        checks["passport_matches_pipeline"] = (
            verification_matches and hash_matches
        )

        if not checks["passport_matches_pipeline"]:

            blockers.append({
                "code": "STALE_PASSPORT",
                "reason": "Passport does not match latest pipeline"
            })

    else:

        checks["passport_matches_pipeline"] = False

    if passport and reliability:

        checks["reliability_hash_matches"] = (
            passport.get("evidence", {}).get(
                "reliability_sha256"
            ) == reliability_hash
        )

        if not checks["reliability_hash_matches"]:

            blockers.append({
                "code": "STALE_RELIABILITY_EVIDENCE",
                "reason": "Reliability evidence changed after verification"
            })

    else:

        checks["reliability_hash_matches"] = False

    modules = pipeline.get("modules", [])

    expected = {"A", "B", "C", "D", "E"}

    module_ids = {
        item.get("module")
        for item in modules
    }

    checks["all_modules_present"] = (
        module_ids == expected
        and len(modules) == 5
    )

    if not checks["all_modules_present"]:

        blockers.append({
            "code": "INCOMPLETE_MODULE_SET",
            "reason": "All five assurance modules are required"
        })

    checks["all_modules_passed"] = (
        checks["all_modules_present"]
        and all(
            item.get("status") == "PASS"
            for item in modules
        )
    )

    for module in modules:

        if module.get("status") != "PASS":

            blockers.append({
                "code": "MODULE_NOT_PASSED",
                "module": module.get("module"),
                "status": module.get("status"),
                "reason": module.get("name", "Module")
                          + " not fully verified"
            })

    summary = reliability.get("summary", {})

    checks["functional_reliability_passed"] = (
        summary.get("functional_reliability_passed") is True
    )

    checks["performance_targets_met"] = (
        summary.get("performance_targets_met") is True
    )

    if not checks["functional_reliability_passed"]:

        blockers.append({
            "code": "FUNCTIONAL_RELIABILITY_UNVERIFIED",
            "reason": "Functional reliability requirements unmet"
        })

    if not checks["performance_targets_met"]:

        blockers.append({
            "code": "PERFORMANCE_TARGET_UNMET",
            "reason": "Required performance thresholds not satisfied"
        })

    # These remain false until actual integration and
    # source-bound verification are implemented.

    checks["production_integration_verified"] = False
    checks["source_provenance_verified"] = False

    blockers.append({
        "code": "PRODUCTION_INTEGRATION_PENDING",
        "reason": "Production application integration not verified"
    })

    blockers.append({
        "code": "SOURCE_PROVENANCE_UNVERIFIED",
        "reason": "Reliability evidence is not source-revision bound"
    })

    approved = (
        all(checks.values())
        and not blockers
    )

    report = {

        "project": "LegacyLift",

        "schema_version": "1.0.0",

        "decision_id": str(uuid.uuid4()),

        "evaluated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "passport_id": passport.get("passport_id"),

        "verification_id": pipeline.get("verification_id"),

        "decision": "APPROVED" if approved else "BLOCKED",

        "approved": approved,

        "checks": checks,

        "blockers": blockers,

        "summary": {
            "total_checks": len(checks),
            "passed_checks": sum(checks.values()),
            "failed_checks": sum(
                not value for value in checks.values()
            ),
            "total_blockers": len(blockers)
        },

        "production_ready": False
    }

    GATE_DIR.mkdir(parents=True, exist_ok=True)

    output = json.dumps(report, indent=4)

    latest = GATE_DIR / "deployment_latest.json"

    latest.write_text(output, encoding="utf-8")

    archive = GATE_DIR / (
        "deployment_" + report["decision_id"] + ".json"
    )

    archive.write_text(output, encoding="utf-8")

    checksum = hashlib.sha256(
        latest.read_bytes()
    ).hexdigest()

    (GATE_DIR / "deployment_latest.sha256").write_text(
        checksum + "\n",
        encoding="ascii"
    )

    return report


if __name__ == "__main__":

    report = evaluate_deployment()

    print(json.dumps(report, indent=4))

    raise SystemExit(
        0 if report["approved"] else 1
    )
