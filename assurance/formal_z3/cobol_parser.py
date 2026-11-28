import re
from pathlib import Path
from z3 import Int, IntVal, If

ROOT = Path(__file__).resolve().parents[2]


def parse_cobol(path, balance):
    source = Path(path).read_text(encoding="utf-8")
    source = " ".join(source.upper().split())

    pattern = (
        r"IDENTIFICATION DIVISION\. "
        r"PROGRAM-ID\. INTEREST-CALC\. "
        r"DATA DIVISION\. "
        r"WORKING-STORAGE SECTION\. "
        r"01 BALANCE-AMOUNT PIC 9\(8\)\. "
        r"01 INTEREST-AMOUNT PIC 9\(8\)\. "
        r"PROCEDURE DIVISION\. "
        r"ACCEPT BALANCE-AMOUNT "
        r"IF BALANCE-AMOUNT (>=|<=|>|<|=) (\d+) "
        r"COMPUTE INTEREST-AMOUNT = "
        r"BALANCE-AMOUNT \* (\d+) / (\d+) "
        r"ELSE COMPUTE INTEREST-AMOUNT = "
        r"BALANCE-AMOUNT \* (\d+) / (\d+) "
        r"END-IF DISPLAY INTEREST-AMOUNT STOP RUN\."
    )

    match = re.fullmatch(pattern, source)

    if not match:
        raise ValueError("Unsupported COBOL program structure")

    operator, threshold, rate1, divisor1, rate2, divisor2 = match.groups()

    threshold = int(threshold)
    rate1 = int(rate1)
    rate2 = int(rate2)
    divisor1 = int(divisor1)
    divisor2 = int(divisor2)

    if divisor1 <= 0 or divisor2 <= 0:
        raise ValueError("Invalid divisor")

    if 10000000 * rate1 // divisor1 > 99999999:
        raise ValueError("Possible numeric overflow")

    if 10000000 * rate2 // divisor2 > 99999999:
        raise ValueError("Possible numeric overflow")

    conditions = {
        ">=": balance >= threshold,
        ">": balance > threshold,
        "<=": balance <= threshold,
        "<": balance < threshold,
        "=": balance == threshold
    }

    condition = conditions[operator]

    true_value = balance * IntVal(rate1) / IntVal(divisor1)
    false_value = balance * IntVal(rate2) / IntVal(divisor2)

    return If(condition, true_value, false_value)


if __name__ == "__main__":
    balance = Int("balance")

    try:
        expression = parse_cobol(
            ROOT / "shared/fixtures/assurance/interest.cob",
            balance
        )

        print("=== COBOL Symbolic Parser ===")
        print("Source parsing: SUCCESS")
        print("Extracted Z3 expression:")
        print(expression)

    except (ValueError, OSError) as error:
        print("Status: UNVERIFIED")
        print("Reason:", error)
