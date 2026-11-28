import subprocess


def run_cobol(balance):
    result = subprocess.run(
        [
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
        ],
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
