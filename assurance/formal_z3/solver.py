from pathlib import Path
from z3 import Int, Solver, sat, unsat, Z3Exception
from z3 import is_int

from assurance.formal_z3.cobol_parser import parse_cobol
from assurance.formal_z3.python_parser import parse_python

ROOT = Path(__file__).resolve().parents[2]

LEGACY = ROOT / "shared/fixtures/assurance/interest.cob"
MODERN = ROOT / "shared/fixtures/assurance/interest.py"


def verify_interest(legacy_path=LEGACY, modern_path=MODERN):
    balance = Int("balance")

    try:
        legacy = parse_cobol(legacy_path, balance)
        modern = parse_python(modern_path, balance)

        if not is_int(legacy) or not is_int(modern):
            raise ValueError("Expected integer output expressions")

        solver = Solver()
        solver.set(timeout=5000)

        solver.add(balance >= 0)
        solver.add(balance <= 10000000)
        solver.add(legacy != modern)

        result = solver.check()

        report = {
            "model_type": "SOURCE_DERIVED",
            "domain": {
                "minimum": 0,
                "maximum": 10000000
            },
            "legacy_expression": str(legacy),
            "modern_expression": str(modern)
        }

        if result == sat:
            model = solver.model()

            report.update({
                "status": "SAT",
                "counterexample": model.eval(balance).as_long(),
                "legacy_output": model.eval(legacy).as_long(),
                "modern_output": model.eval(modern).as_long(),
                "formal_check_passed": False
            })

        elif result == unsat:
            report.update({
                "status": "UNSAT",
                "message": "Equivalent within supported model and domain",
                "formal_check_passed": True
            })

        else:
            report.update({
                "status": "UNKNOWN",
                "reason": solver.reason_unknown(),
                "formal_check_passed": False
            })

        return report

    except (ValueError, SyntaxError, KeyError, OSError, TypeError, Z3Exception) as error:
        return {
            "status": "UNVERIFIED",
            "reason": str(error),
            "formal_check_passed": False
        }


if __name__ == "__main__":
    import json

    print("=== LegacyLift Dynamic Formal Verification ===")
    print(json.dumps(verify_interest(), indent=4))
