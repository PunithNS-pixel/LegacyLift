def valid_balances(accounts):
    return all(
        type(balance) is int and balance >= 0
        for balance in accounts.values()
    )


def money_conserved(before, after):
    return sum(before.values()) == sum(after.values())


def accounts_preserved(before, after):
    return set(before.keys()) == set(after.keys())


def verify_transfer(before, after, sender, receiver, amount):
    valid_request = (
        type(amount) is int
        and amount > 0
        and sender != receiver
        and sender in before
        and receiver in before
        and before[sender] >= amount
    )

    expected = before.copy()

    if valid_request:
        expected[sender] -= amount
        expected[receiver] += amount

    checks = {
        "valid_request": valid_request,
        "valid_initial_balances": valid_balances(before),
        "valid_final_balances": valid_balances(after),
        "money_conserved": money_conserved(before, after),
        "accounts_preserved": accounts_preserved(before, after),
        "correct_transfer": valid_request and expected == after
    }

    return {
        "sender": sender,
        "receiver": receiver,
        "amount": amount,
        "total_before": sum(before.values()),
        "total_after": sum(after.values()),
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "FAIL"
    }


if __name__ == "__main__":
    import json

    before = {
        "A001": 10000,
        "A002": 5000,
        "A003": 3000
    }

    correct = {
        "A001": 8000,
        "A002": 7000,
        "A003": 3000
    }

    corrupted = {
        "A001": 8000,
        "A002": 5000,
        "A003": 3000
    }

    print("=== VALID TRANSACTION ===")

    print(json.dumps(
        verify_transfer(before, correct, "A001", "A002", 2000),
        indent=4
    ))

    print("\n=== CORRUPTED TRANSACTION ===")

    print(json.dumps(
        verify_transfer(before, corrupted, "A001", "A002", 2000),
        indent=4
    ))
