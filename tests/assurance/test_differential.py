import pytest
from hypothesis import given, settings, example
from hypothesis import strategies as st

from assurance.differential.engine import verify


@pytest.mark.parametrize(
    "balance",
    [0, 1, 5000, 9999, 10000, 10001, 20000, 10000000]
)
def test_boundary_values(balance):
    result = verify(balance)
    assert result["status"] == "PASS", result


@settings(max_examples=20, deadline=None)
@given(balance=st.integers(
    min_value=0,
    max_value=10000000
))
@example(balance=10000)
def test_randomized_equivalence(balance):
    result = verify(balance)
    assert result["status"] == "PASS", result
