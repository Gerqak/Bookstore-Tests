"""Run pytest and export JUnit, raw Allure results and a standalone HTML report."""

from datetime import datetime, timezone
import os
from pathlib import Path
import secrets
import subprocess
import sys

from scripts.report import generate


ROOT = Path(__file__).resolve().parent


def main():
    local = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    python = str(local) if local.is_file() else sys.executable
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    reports = ROOT / "reports" / f"{stamp}-{secrets.token_hex(3)}"
    reports.mkdir(parents=True)
    print(f"Results: {reports}", flush=True)

    result = subprocess.run([
        python, "-m", "pytest", *sys.argv[1:],
        f"--alluredir={reports / 'allure-results'}", f"--junitxml={reports / 'junit.xml'}",
    ], cwd=ROOT)
    if any((reports / "allure-results").glob("*-result.json")):
        try:
            print(f"Allure: {generate(reports)}")
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            print(f"HTML export failed: {error}. Raw results are in {reports}", file=sys.stderr)
            return result.returncode or 1
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
