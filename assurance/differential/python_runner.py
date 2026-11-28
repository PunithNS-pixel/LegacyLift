import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def run_python(balance):
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "shared/fixtures/assurance/interest.py")
        ],
        input=f"{balance}\n",
        capture_output=True,
        text=True,
        timeout=5,
        check=True
    )

    return int(result.stdout.strip())


if __name__ == "__main__":
    for balance in [5000, 9999, 10000, 20000]:
        print(f"Balance: {balance} | Interest: {run_python(balance)}")
