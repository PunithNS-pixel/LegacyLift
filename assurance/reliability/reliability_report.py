import csv
import json
import uuid
import hashlib
import xml.etree.ElementTree as ET

from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = ROOT / "evidence/reports"

BASELINE = REPORT_DIR / "load"
OPTIMIZED = REPORT_DIR / "load_optimized"

USER_LEVELS = [10, 50, 100, 500]

MAX_ERROR_RATE = 1.0
MAX_P95_MS = 2000


def read_performance(directory, users):

    path = directory / f"users_{users}_stats.csv"

    if not path.exists():
        return {
            "users": users,
            "status": "NOT_RUN"
        }

    with path.open(encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))

    row = next(
        item for item in rows
        if item["Name"] == "Aggregated"
    )

    requests = int(row["Request Count"])
    failures = int(row["Failure Count"])
    p95 = float(row["95%"])

    error_rate = (
        failures / requests * 100
        if requests else None
    )

    checks = {
        "requests_executed": requests > 0,
        "error_rate_target_met": (
            error_rate is not None
            and error_rate <= MAX_ERROR_RATE
        ),
        "latency_target_met": p95 <= MAX_P95_MS
    }

    return {
        "users": users,
        "requests": requests,
        "failures": failures,
        "error_rate_percent": error_rate,
        "average_latency_ms": float(
            row["Average Response Time"]
        ),
        "p95_latency_ms": p95,
        "p99_latency_ms": float(row["99%"]),
        "requests_per_second": float(row["Requests/s"]),
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "FAIL",
        "evidence_sha256": hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
    }


def compare_performance(before, after):

    if "p95_latency_ms" not in before:
        return {"status": "INCOMPLETE"}

    if "p95_latency_ms" not in after:
        return {"status": "INCOMPLETE"}

    old_latency = before["p95_latency_ms"]
    new_latency = after["p95_latency_ms"]

    old_rps = before["requests_per_second"]
    new_rps = after["requests_per_second"]

    return {
        "users": before["users"],
        "before_failures": before["failures"],
        "after_failures": after["failures"],
        "before_p95_ms": old_latency,
        "after_p95_ms": new_latency,
        "p95_reduction_percent": round(
            (1 - new_latency / old_latency) * 100, 2
        ) if old_latency else None,
        "before_rps": old_rps,
        "after_rps": new_rps,
        "throughput_improvement_percent": round(
            (new_rps / old_rps - 1) * 100, 2
        ) if old_rps else None
    }


def read_pytest_results():

    path = REPORT_DIR / "assurance_tests.xml"

    if not path.exists():
        return {
            "status": "NOT_RUN",
            "tests": []
        }

    root = ET.parse(path).getroot()

    expected = {
        "test_concurrent_withdrawals",
        "test_duplicate_transactions",
        "test_atomic_rollback",
        "test_database_unavailability",
        "test_container_restart_recovery"
    }

    results = []

    for case in root.iter("testcase"):

        name = case.attrib.get("name", "")
        classname = case.attrib.get("classname", "")

        if (
            name not in expected
            or not classname.endswith("test_reliability")
        ):
            continue

        if case.find("failure") is not None:
            status = "FAIL"

        elif case.find("error") is not None:
            status = "ERROR"

        elif case.find("skipped") is not None:
            status = "SKIPPED"

        else:
            status = "PASS"

        results.append({
            "test": name,
            "status": status,
            "duration_seconds": float(
                case.attrib.get("time", 0)
            )
        })

    observed = {item["test"] for item in results}

    passed = (
        observed == expected
        and len(results) == len(expected)
        and all(
            item["status"] == "PASS"
            for item in results
        )
    )

    return {
        "tests": results,
        "missing_tests": sorted(expected - observed),
        "status": "PASS" if passed else "FAIL"
    }


def read_integrity():

    path = OPTIMIZED / "integrity.json"

    if not path.exists():
        return {"status": "NOT_RUN"}

    report = json.loads(
        path.read_text(encoding="utf-8-sig")
    )

    return report


def generate_report():

    baseline = [
        read_performance(BASELINE, users)
        for users in USER_LEVELS
    ]

    optimized = [
        read_performance(OPTIMIZED, users)
        for users in USER_LEVELS
    ]

    comparison = [
        compare_performance(before, after)
        for before, after in zip(baseline, optimized)
    ]

    operational = read_pytest_results()
    integrity = read_integrity()

    performance_pass = all(
        item["status"] == "PASS"
        for item in optimized
    )

    functional_pass = (
        operational["status"] == "PASS"
        and integrity["status"] == "PASS"
    )

    zero_http_failures = all(
        item.get("requests", 0) > 0
        and item.get("failures") == 0
        for item in optimized
    )

    if functional_pass and performance_pass:
        overall = "PASS"

    elif functional_pass:
        overall = "PARTIALLY_VERIFIED"

    elif (
        operational["status"] == "NOT_RUN"
        or integrity["status"] == "NOT_RUN"
    ):
        overall = "INCOMPLETE"

    else:
        overall = "FAIL"

    report = {
        "project": "LegacyLift",
        "module": "D - Reliability and Performance",
        "verification_id": str(uuid.uuid4()),
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "target": "Isolated assurance banking benchmark",

        "thresholds": {
            "maximum_error_rate_percent": MAX_ERROR_RATE,
            "maximum_p95_latency_ms": MAX_P95_MS
        },

        "baseline_performance": baseline,
        "optimized_performance": optimized,
        "performance_comparison": comparison,

        "operational_reliability": operational,
        "financial_integrity": integrity,

        "summary": {
            "functional_reliability_passed": functional_pass,
            "performance_targets_met": performance_pass,
            "zero_recorded_http_failures": zero_http_failures,
            "maximum_tested_users": max(
                (
                    item["users"]
                    for item in optimized
                    if item.get("requests", 0) > 0
                ),
                default=0
            ),
            "optimized_workloads_passed": sum(
                item["status"] == "PASS"
                for item in optimized
            )
        },

        "limitations": [
            "Benchmark uses synthetic banking accounts",
            "Load integrity evidence is cumulative",
            "No request-by-request commit reconciliation",
            "Production backend integration not verified",
            "Not a production deployment certification"
        ],

        "status": overall,
        "production_ready": False
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    latest = REPORT_DIR / "reliability_latest.json"

    archive = REPORT_DIR / (
        "reliability_" +
        report["verification_id"] +
        ".json"
    )

    output = json.dumps(report, indent=4)

    latest.write_text(output, encoding="utf-8")
    archive.write_text(output, encoding="utf-8")

    print("\n=== LEGACYLIFT RELIABILITY SUMMARY ===")
    print(json.dumps(report["summary"], indent=4))

    print("\n=== PERFORMANCE COMPARISON ===")
    print(json.dumps(comparison, indent=4))

    print("\nOverall status:", overall)
    print("Evidence report:", latest)

    return report




def refresh_reliability_checksum():
    from pathlib import Path
    import hashlib

    root = Path(__file__).resolve().parents[2]
    reports = root / "evidence" / "reports"

    report = reports / "reliability_latest.json"
    checksum = reports / "reliability_latest.sha256"

    if not report.is_file():
        raise RuntimeError("Reliability report missing")

    digest = hashlib.sha256(
        report.read_bytes()
    ).hexdigest()

    checksum.write_text(
        digest + "\n",
        encoding="ascii"
    )

    print("Evidence SHA-256:", digest)

if __name__ == "__main__":
    generate_report()

