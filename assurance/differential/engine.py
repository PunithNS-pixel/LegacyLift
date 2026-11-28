from assurance.differential.cobol_runner import run_cobol
from assurance.differential.python_runner import run_python


def verify(balance):
    legacy = run_cobol(balance)
    modern = run_python(balance)

    return {
        "input": balance,
        "legacy_output": legacy,
        "modern_output": modern,
        "difference": legacy - modern,
        "status": "PASS" if legacy == modern else "FAIL"
    }


if __name__ == "__main__":
    inputs = [0, 5000, 9999, 10000, 10001, 20000]
    results = []

    print("=== LegacyLift Differential Verification ===")

    for balance in inputs:
        result = verify(balance)
        results.append(result)

        print(
            f"Input: {balance} | "
            f"COBOL: {result['legacy_output']} | "
            f"Python: {result['modern_output']} | "
            f"Status: {result['status']}"
        )

    passed = sum(r["status"] == "PASS" for r in results)
    failed = len(results) - passed

    print("\n=== Verification Summary ===")
    print(f"Total tests: {len(results)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Overall: {'FAIL' if failed else 'PASS'}")
