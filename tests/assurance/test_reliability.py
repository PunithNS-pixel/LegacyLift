from assurance.reliability.concurrency import (
    test_concurrent_withdrawals as run_concurrency
)
from assurance.reliability.duplicate_test import (
    test_duplicate_transactions as run_duplicates
)
from assurance.reliability.rollback_test import (
    test_rollback as run_rollback
)
from assurance.reliability.disconnect_test import (
    test_database_disconnect as run_disconnect
)
from assurance.reliability.recovery_test import (
    test_restart_recovery as run_recovery
)


def test_concurrent_withdrawals():
    report = run_concurrency()
    assert report["status"] == "PASS", report


def test_duplicate_transactions():
    report = run_duplicates()
    assert report["status"] == "PASS", report


def test_atomic_rollback():
    report = run_rollback()
    assert report["status"] == "PASS", report


def test_database_unavailability():
    report = run_disconnect()
    assert report["status"] == "PASS", report


def test_container_restart_recovery():
    report = run_recovery()
    assert report["status"] == "PASS", report
