INTEREST_SOURCE = """
def interest(balance):
    if balance >= 10000:
        return balance * 5 // 100
    return balance * 3 // 100
"""

LEDGER_SOURCE = """
def transfer(before, sender, receiver, amount):
    after = dict(before)
    after[sender] -= amount
    after[receiver] += amount

    entries = [
        {
            "entry_id": 1,
            "transaction_id": "TX001",
            "account_id": sender,
            "amount": -amount
        },
        {
            "entry_id": 2,
            "transaction_id": "TX001",
            "account_id": receiver,
            "amount": amount
        }
    ]

    return after, entries
"""

IDEMPOTENCY_SOURCE = """
def withdraw(before, requests):
    after = dict(before)
    committed = []
    seen = set()

    for request in requests:
        txid = request["transaction_id"]
        account = request["account_id"]
        amount = request["amount"]

        if txid in seen:
            continue

        seen.add(txid)

        if after[account] < amount:
            continue

        after[account] -= amount
        committed.append(dict(request))

    return after, committed
"""

ATOMICITY_SOURCE = """
def transfer(before, sender, receiver, amount, fail):
    after = dict(before)

    if fail:
        return after, "ROLLED_BACK"

    after[sender] -= amount
    after[receiver] += amount

    return after, "COMMITTED"
"""

SOURCES = {
    "interest": INTEREST_SOURCE,
    "ledger": LEDGER_SOURCE,
    "idempotency": IDEMPOTENCY_SOURCE,
    "atomicity": ATOMICITY_SOURCE
}

DEFINITIONS = [

    # Arithmetic defects

    ("M001", "ARITHMETIC", "interest",
     "Addition instead of multiplication",
     "balance * 5 // 100",
     "(balance + 5) // 100"),

    ("M002", "ARITHMETIC", "interest",
     "Wrong interest divisor",
     "balance * 5 // 100",
     "balance * 5 // 10"),

    ("M003", "ARITHMETIC", "interest",
     "Extra interest added",
     "balance * 3 // 100",
     "balance * 3 // 100 + 1"),

    ("M004", "ARITHMETIC", "interest",
     "Negative interest",
     "balance * 5 // 100",
     "-(balance * 5 // 100)"),

    ("M005", "ARITHMETIC", "interest",
     "Incorrect rounding",
     "balance * 3 // 100",
     "(balance * 3 + 99) // 100"),

    # Boundary defects

    ("M006", "BOUNDARY", "interest",
     "Exclusive threshold",
     "balance >= 10000",
     "balance > 10000"),

    ("M007", "BOUNDARY", "interest",
     "Threshold one unit too low",
     "balance >= 10000",
     "balance >= 9999"),

    ("M008", "BOUNDARY", "interest",
     "Threshold too high",
     "balance >= 10000",
     "balance >= 20000"),

    ("M009", "BOUNDARY", "interest",
     "Equality instead of range",
     "balance >= 10000",
     "balance == 10000"),

    ("M010", "BOUNDARY", "interest",
     "Reversed threshold",
     "balance >= 10000",
     "balance <= 10000"),

    # Business policy defects

    ("M011", "POLICY", "interest",
     "High rate changed to 7 percent",
     "balance * 5 // 100",
     "balance * 7 // 100"),

    ("M012", "POLICY", "interest",
     "Low rate changed to 2 percent",
     "balance * 3 // 100",
     "balance * 2 // 100"),

    ("M013", "POLICY", "interest",
     "Low rate used for premium accounts",
     "balance * 5 // 100",
     "balance * 3 // 100"),

    ("M014", "POLICY", "interest",
     "Premium rate applied to all accounts",
     "balance * 3 // 100",
     "balance * 5 // 100"),

    ("M015", "POLICY", "interest",
     "Interest incorrectly disabled",
     "balance * 5 // 100",
     "0"),

    # Ledger and balance defects

    ("M016", "LEDGER", "ledger",
     "Double debit",
     "after[sender] -= amount",
     "after[sender] -= amount * 2"),

    ("M017", "LEDGER", "ledger",
     "Missing receiver credit",
     "after[receiver] += amount",
     "after[receiver] += 0"),

    ("M018", "LEDGER", "ledger",
     "Incorrect debit ledger sign",
     '"amount": -amount',
     '"amount": amount'),

    ("M019", "LEDGER", "ledger",
     "Duplicate ledger entry ID",
     '"entry_id": 2',
     '"entry_id": 1'),

    ("M020", "LEDGER", "ledger",
     "Incorrect credit ledger amount",
     '"amount": amount\n        }',
     '"amount": amount + 1\n        }'),

    # Idempotency defects

    ("M021", "IDEMPOTENCY", "idempotency",
     "Duplicate transaction protection removed",
     "if txid in seen:",
     "if False:"),

    ("M022", "IDEMPOTENCY", "idempotency",
     "Duplicate transaction committed twice",
     "committed.append(dict(request))",
     "committed.extend([dict(request), dict(request)])"),

    ("M023", "IDEMPOTENCY", "idempotency",
     "Missing committed transaction record",
     "committed.append(dict(request))",
     "pass"),

    ("M024", "IDEMPOTENCY", "idempotency",
     "Repeated deduction",
     "after[account] -= amount",
     "after[account] -= amount * 2"),

    ("M025", "IDEMPOTENCY", "idempotency",
     "Incorrect committed amount",
     "committed.append(dict(request))",
     'committed.append(dict(request, amount=amount + 1))'),

    # Atomicity defects

    ("M026", "ATOMICITY", "atomicity",
     "Partial debit during rollback",
     'return after, "ROLLED_BACK"',
     'after[sender] -= amount\n        return after, "ROLLED_BACK"'),

    ("M027", "ATOMICITY", "atomicity",
     "Partial credit during rollback",
     'return after, "ROLLED_BACK"',
     'after[receiver] += amount\n        return after, "ROLLED_BACK"'),

    ("M028", "ATOMICITY", "atomicity",
     "Full transfer incorrectly retained on rollback",
     'return after, "ROLLED_BACK"',
     'after[sender] -= amount\n        after[receiver] += amount\n        return after, "ROLLED_BACK"'),

    ("M029", "ATOMICITY", "atomicity",
     "False successful transaction status",
     'return after, "ROLLED_BACK"',
     'return after, "COMMITTED"'),

    ("M030", "ATOMICITY", "atomicity",
     "Committed transfer missing credit",
     "after[receiver] += amount",
     "after[receiver] += 0")
]


def generate_mutants():

    mutants = []

    for mid, category, target, description, old, new in DEFINITIONS:

        source = SOURCES[target]

        if source.count(old) != 1:
            raise ValueError(
                f"{mid}: mutation target is missing or ambiguous"
            )

        mutated = source.replace(old, new, 1)

        compile(mutated, mid, "exec")

        mutants.append({
            "mutation_id": mid,
            "category": category,
            "target": target,
            "description": description,
            "original_fragment": old,
            "mutated_fragment": new,
            "source": mutated
        })

    return mutants


if __name__ == "__main__":

    from collections import Counter

    mutants = generate_mutants()

    for mutant in mutants:
        print(
            mutant["mutation_id"],
            mutant["category"],
            mutant["description"]
        )

    print("\nGenerated mutants:", len(mutants))

    print(dict(Counter(
        mutant["category"] for mutant in mutants
    )))
