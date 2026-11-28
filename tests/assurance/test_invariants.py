import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from assurance.invariants.balance import (
    valid_balances,
    money_conserved,
    accounts_preserved,
    verify_transfer
)

from assurance.invariants.ledger import verify_ledger
from assurance.invariants.idempotency import verify_idempotency
from assurance.invariants.atomicity import verify_atomicity
from assurance.invariants.interest_policy import (
    verify_interest_policy,
    expected_interest
)


def test_valid_balances():
    assert valid_balances({"A001": 10000, "A002": 5000})


def test_negative_balance():
    assert not valid_balances({"A001": -100})


def test_money_conservation():
    assert money_conserved(
        {"A001": 10000, "A002": 5000},
        {"A001": 8000, "A002": 7000}
    )


def test_missing_money():
    assert not money_conserved(
        {"A001": 10000, "A002": 5000},
        {"A001": 8000, "A002": 5000}
    )


def test_account_integrity():
    assert not accounts_preserved(
        {"A001": 10000, "A002": 5000},
        {"A001": 10000}
    )


def test_valid_transfer():
    result = verify_transfer(
        {"A001": 10000, "A002": 5000},
        {"A001": 8000, "A002": 7000},
        "A001", "A002", 2000
    )
    assert result["status"] == "PASS"


def test_corrupted_transfer():
    result = verify_transfer(
        {"A001": 10000, "A002": 5000},
        {"A001": 8000, "A002": 5000},
        "A001", "A002", 2000
    )
    assert result["status"] == "FAIL"


OPENING = {"A001": 1000000, "A002": 500000}
CLOSING = {"A001": 800000, "A002": 700000}

ENTRIES = [
    {
        "entry_id": "E001",
        "transaction_id": "TX001",
        "account_id": "A001",
        "amount": -200000
    },
    {
        "entry_id": "E002",
        "transaction_id": "TX001",
        "account_id": "A002",
        "amount": 200000
    }
]


def test_valid_ledger():
    assert verify_ledger(
        OPENING, CLOSING, ENTRIES
    )["status"] == "PASS"


def test_missing_ledger_entry():
    assert verify_ledger(
        OPENING, CLOSING, ENTRIES[:1]
    )["status"] == "FAIL"


def test_duplicate_ledger_entry():
    assert verify_ledger(
        OPENING, CLOSING, ENTRIES + [ENTRIES[0]]
    )["status"] == "FAIL"


def test_idempotency():
    tx = {
        "transaction_id": "TX001",
        "account_id": "A001",
        "amount": 200000
    }

    result = verify_idempotency(
        [tx, tx.copy()],
        [tx],
        {"A001": 1000000},
        {"A001": 800000}
    )

    assert result["status"] == "PASS"


def test_duplicate_deduction():
    tx = {
        "transaction_id": "TX001",
        "account_id": "A001",
        "amount": 200000
    }

    result = verify_idempotency(
        [tx, tx.copy()],
        [tx, tx.copy()],
        {"A001": 1000000},
        {"A001": 600000}
    )

    assert result["status"] == "FAIL"


@pytest.mark.parametrize("after,transaction_status,expected", [
    (CLOSING, "COMMITTED", "PASS"),
    (OPENING, "ROLLED_BACK", "PASS"),
    ({"A001": 800000, "A002": 500000}, "ROLLED_BACK", "FAIL"),
    ({"A001": 1000000, "A002": 700000}, "COMMITTED", "FAIL"),
    (OPENING, "COMMITTED", "FAIL")
])
def test_atomicity(after, transaction_status, expected):
    result = verify_atomicity(
        OPENING, after,
        "A001", "A002", 200000,
        transaction_status
    )

    assert result["status"] == expected


@pytest.mark.parametrize("balance,legacy,modern,expected", [
    (10000, 500, 500, "PASS"),
    (10000, 500, 300, "FAIL"),
    (10000, 300, 300, "FAIL"),
    (9999, 299, 300, "FAIL"),
    (0, 0, 0, "PASS"),
    (-1000, 0, 0, "INVALID_INPUT"),
    (10000000, 500000, 500000, "PASS")
])
def test_interest_policy(balance, legacy, modern, expected):
    result = verify_interest_policy(
        balance, legacy, modern
    )

    assert result["status"] == expected


@settings(max_examples=500, deadline=None)
@given(
    sender_balance=st.integers(1, 100000000),
    receiver_balance=st.integers(0, 100000000),
    data=st.data()
)
def test_randomized_valid_transfers(
    sender_balance, receiver_balance, data
):
    amount = data.draw(
        st.integers(1, sender_balance)
    )

    before = {
        "A001": sender_balance,
        "A002": receiver_balance
    }

    after = {
        "A001": sender_balance - amount,
        "A002": receiver_balance + amount
    }

    result = verify_transfer(
        before, after, "A001", "A002", amount
    )

    assert result["status"] == "PASS"


@settings(max_examples=500, deadline=None)
@given(
    balance=st.integers(1, 100000000),
    data=st.data()
)
def test_randomized_corrupted_transfers(balance, data):
    amount = data.draw(st.integers(1, balance))

    before = {"A001": balance, "A002": 0}
    after = {"A001": balance - amount, "A002": 0}

    result = verify_transfer(
        before, after, "A001", "A002", amount
    )

    assert result["status"] == "FAIL"


@settings(max_examples=500, deadline=None)
@given(balance=st.integers(0, 10000000))
def test_randomized_interest_policy(balance):
    expected = expected_interest(balance)

    assert verify_interest_policy(
        balance, expected, expected
    )["status"] == "PASS"

    assert verify_interest_policy(
        balance, expected, expected + 1
    )["status"] == "FAIL"
