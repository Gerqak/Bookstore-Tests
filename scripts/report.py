"""Generate a portable Allure 2 report. Cache the verified CLI outside Git."""

from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from urllib.request import urlopen


VERSION = "2.34.1"
DIGEST = "df13c5883429edd5041a24d6d072a8944e65274d1d76a441fd45d2585511349a"
URL = f"https://github.com/allure-framework/allure2/releases/download/{VERSION}/allure-{VERSION}.tgz"


def allure_cli():
    cache = Path(__file__).resolve().parents[1] / ".tools"
    folder = cache / f"allure-{VERSION}"
    executable = folder / "bin" / ("allure.bat" if os.name == "nt" else "allure")
    if not executable.exists():
        cache.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=cache) as tmp:
            archive = Path(tmp) / "allure.tgz"
            with urlopen(URL, timeout=60) as response:
                archive.write_bytes(response.read())
            if sha256(archive.read_bytes()).hexdigest() != DIGEST:
                raise ValueError("Unexpected Allure CLI checksum")
            with tarfile.open(archive, "r:gz") as package:
                package.extractall(tmp, filter="data")
            (Path(tmp) / folder.name).rename(folder)
    return executable


def generate(reports):
    output = reports / "allure-report"
    subprocess.run([
        str(allure_cli()), "generate", str(reports / "allure-results"),
        "--single-file", "-o", str(output),
    ], check=True, timeout=120)
    return output / "index.html"
