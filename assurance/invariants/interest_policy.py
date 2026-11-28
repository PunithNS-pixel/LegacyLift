def expected_interest(balance):
    if type(balance) is not int:
        raise ValueError("Balance must be an integer")

    if not 0 <= balance <= 10000000:
        raise ValueError("Balance outside approved domain")

    rate = 5 if balance >= 10000 else 3

    return balance * rate // 100


def verify_interest_policy(balance, legacy_output, modern_output):
    try:
        expected = expected_interest(balance)
    except ValueError as error:
        return {
            "balance": balance,
            "status": "INVALID_INPUT",
            "reason": str(error)
        }

    checks = {
        "legacy_policy_compliant": (
            type(legacy_output) is int
            and legacy_output == expected
        ),
        "modern_policy_compliant": (
            type(modern_output) is int
            and modern_output == expected
        ),
        "outputs_equivalent": legacy_output == modern_output
    }

    return {
        "balance": balance,
        "expected_interest": expected,
        "legacy_output": legacy_output,
        "modern_output": modern_output,
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "FAIL"
    }


if __name__ == "__main__":
    import json

    scenarios = [
        ("CORRECT INTEREST", 10000, 500, 500),
        ("MODERN POLICY VIOLATION", 10000, 500, 300),
        ("BOTH PROGRAMS INCORRECT", 10000, 300, 300),
        ("ROUNDING VIOLATION", 9999, 299, 300),
        ("ZERO BALANCE", 0, 0, 0),
        ("NEGATIVE BALANCE", -1000, 0, 0),
        ("MAXIMUM BALANCE", 10000000, 500000, 500000)
    ]

    for name, balance, legacy, modern in scenarios:
        print(f"\n=== {name} ===")

        print(json.dumps(
            verify_interest_policy(balance, legacy, modern),
            indent=4
        ))
