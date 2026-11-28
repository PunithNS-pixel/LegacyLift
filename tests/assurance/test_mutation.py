import pytest

from assurance.mutation.mutants import (
    generate_mutants,
    SOURCES
)

from assurance.mutation.verifier import (
    prepare_legacy_oracle,
    verify_mutation
)


@pytest.fixture(scope="module")
def oracle():
    return prepare_legacy_oracle()


MUTANTS = generate_mutants()


def test_mutant_count():

    assert len(MUTANTS) >= 30

    ids = [
        item["mutation_id"]
        for item in MUTANTS
    ]

    assert len(ids) == len(set(ids))


@pytest.mark.parametrize(
    "target",
    list(SOURCES)
)
def test_reference_baseline(target, oracle):

    failures = verify_mutation(
        target,
        SOURCES[target],
        oracle
    )

    assert not failures, failures


@pytest.mark.parametrize(
    "mutant",
    MUTANTS,
    ids=[
        item["mutation_id"]
        for item in MUTANTS
    ]
)
def test_mutation_detected(mutant, oracle):

    failures = verify_mutation(
        mutant["target"],
        mutant["source"],
        oracle
    )

    assert failures, (
        f"Surviving mutant: "
        f"{mutant['mutation_id']} "
        f"{mutant['description']}"
    )
