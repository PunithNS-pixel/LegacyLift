import time
import hashlib

from assurance.mutation.mutants import (
    generate_mutants,
    SOURCES
)

from assurance.mutation.verifier import (
    prepare_legacy_oracle,
    verify_mutation
)


def run_mutation_engine(verbose=True):

    start = time.perf_counter()

    if verbose:
        print("Preparing COBOL reference outputs...")

    oracle = prepare_legacy_oracle()

    baseline_results = []

    # Verify the unmodified programs first.
    # An incorrect verifier must not receive credit
    # for rejecting every mutant.

    for target, source in SOURCES.items():

        failures = verify_mutation(
            target,
            source,
            oracle
        )

        baseline_results.append({
            "target": target,
            "status": "PASS" if not failures else "FAIL",
            "failures": failures
        })

    if any(
        item["status"] != "PASS"
        for item in baseline_results
    ):

        return {
            "status": "INVALID_BASELINE",
            "baseline_results": baseline_results,
            "mutation_score_percent": None,
            "results": []
        }

    mutants = generate_mutants()

    results = []

    for mutant in mutants:

        started = time.perf_counter()

        try:

            failures = verify_mutation(
                mutant["target"],
                mutant["source"],
                oracle
            )

            status = (
                "KILLED" if failures
                else "SURVIVED"
            )

            error = None

        except Exception as exc:

            status = "ERROR"
            error = str(exc)
            failures = []

        result = {
            **mutant,
            "status": status,
            "detected": status == "KILLED",
            "counterexamples": failures,
            "error": error,
            "source_sha256": hashlib.sha256(
                mutant["source"].encode()
            ).hexdigest(),
            "duration_seconds": round(
                time.perf_counter() - started, 6
            )
        }

        results.append(result)

        if verbose:

            print(
                mutant["mutation_id"],
                mutant["category"],
                status,
                "-",
                mutant["description"]
            )

    killed = sum(
        item["status"] == "KILLED"
        for item in results
    )

    survived = sum(
        item["status"] == "SURVIVED"
        for item in results
    )

    errors = sum(
        item["status"] == "ERROR"
        for item in results
    )

    total = len(results)

    score = round(
        killed / total * 100, 2
    ) if total else None

    categories = {}

    for result in results:

        category = result["category"]

        if category not in categories:

            categories[category] = {
                "total": 0,
                "killed": 0,
                "survived": 0,
                "errors": 0
            }

        categories[category]["total"] += 1

        if result["status"] == "KILLED":
            categories[category]["killed"] += 1

        elif result["status"] == "SURVIVED":
            categories[category]["survived"] += 1

        else:
            categories[category]["errors"] += 1

    return {
        "baseline_results": baseline_results,
        "legacy_oracle": oracle,
        "total_mutants": total,
        "killed": killed,
        "survived": survived,
        "errors": errors,
        "mutation_score_percent": score,
        "categories": categories,
        "results": results,
        "elapsed_seconds": round(
            time.perf_counter() - start, 3
        ),
        "status": (
            "PASS"
            if total >= 30 and killed == total
            else "FAIL"
        )
    }


if __name__ == "__main__":

    import json

    result = run_mutation_engine()

    summary = {
        key: value
        for key, value in result.items()
        if key not in [
            "results",
            "legacy_oracle",
            "baseline_results"
        ]
    }

    print("\n=== MUTATION SUMMARY ===")

    print(json.dumps(summary, indent=4))

    if result["status"] == "INVALID_BASELINE":
        print(json.dumps(
            result["baseline_results"], indent=4
        ))
