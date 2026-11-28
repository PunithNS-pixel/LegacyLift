import subprocess
import os
from pathlib import Path


def run_cobol(balance):
    command = [
            "docker", "run",
            "--rm", "-i",
            "--network", "none",
            "--memory", "128m",
            "--cpus", "0.5",
            "--pids-limit", "64",
            "--read-only",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "legacylift-cobol"
        ]
    # Containerized fixture mode uses only the bundled, precompiled trusted fixture.
    # No Docker socket or user-supplied executable is needed.
    if os.getenv("ASSURANCE_LOCAL_FIXTURE")=="1":
        command=[str(Path(__file__).resolve().parents[2]/"bin/assurance-interest")]
    result = subprocess.run(
        command,
        input=f"{balance}\n",
        capture_output=True,
        text=True,
        timeout=30,
        check=True
    )

    return int(result.stdout.strip())


if __name__ == "__main__":
    for balance in [5000, 9999, 10000, 20000]:
        print(f"Balance: {balance} | Interest: {run_cobol(balance)}")
