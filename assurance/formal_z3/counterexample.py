from assurance.formal_z3.solver import verify_interest
from assurance.differential.engine import verify


def replay_counterexample():
    formal = verify_interest()

    if formal["status"] != "SAT":
        return {
            "formal_status": formal["status"],
            "replay_status": "NOT_RUN",
            "reason": "No counterexample available"
        }

    balance = formal["counterexample"]

    try:
        execution = verify(balance)
    except Exception as error:
        return {
            "formal_status": "SAT",
            "replay_status": "EXECUTION_ERROR",
            "input": balance,
            "reason": str(error)
        }

    legacy_match = (
        formal["legacy_output"] == execution["legacy_output"]
    )

    modern_match = (
        formal["modern_output"] == execution["modern_output"]
    )

    confirmed = (
        legacy_match
        and modern_match
        and execution["status"] == "FAIL"
    )

    return {
        "formal_status": formal["status"],
        "counterexample": balance,
        "predicted_legacy": formal["legacy_output"],
        "predicted_modern": formal["modern_output"],
        "actual_legacy": execution["legacy_output"],
        "actual_modern": execution["modern_output"],
        "difference": execution["difference"],
        "model_matches_execution": legacy_match and modern_match,
        "replay_status": "CONFIRMED" if confirmed else "UNCONFIRMED",
        "deployment_allowed": False
    }


if __name__ == "__main__":
    import json

    print("=== LegacyLift Counterexample Replay ===")
    print(json.dumps(replay_counterexample(), indent=4))
