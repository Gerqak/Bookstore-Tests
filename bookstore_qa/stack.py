"""One disposable, loopback-only application per pytest session."""

from contextlib import contextmanager
from dataclasses import dataclass, field
import os
from pathlib import Path
import secrets
import subprocess


ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Server:
    origin: str
    password: str = field(repr=False)


@contextmanager
def isolated_store():
    store = Path(os.environ.get("BOOKSTORE_DIR", ROOT.parent / "Bookstore")).resolve()
    for path in ("Dockerfile", "manage.py", "books/web_urls.py"):
        if not (store / path).is_file():
            raise FileNotFoundError(f"Missing {store / path}. Set BOOKSTORE_DIR to the Django checkout.")

    env = dict(os.environ, QA_STORE_DIR=str(store), QA_DB_PASSWORD=secrets.token_urlsafe(32),
               QA_DJANGO_KEY=secrets.token_urlsafe(48), QA_ADMIN_PASSWORD=secrets.token_urlsafe(24))
    project = "bookstore-qa-" + secrets.token_hex(6)

    def compose(*args, timeout=180, capture=False):
        command = ["docker", "compose", "-f", "compose.yaml", "-p", project, *args]
        return subprocess.run(
            command, cwd=ROOT, env=env, check=True, timeout=timeout,
            text=True, stdout=subprocess.PIPE if capture else None,
        )

    compose("version")
    try:
        compose("up", "--build", "--wait", "--wait-timeout", "120", timeout=600)
        address = compose("port", "web", "8000", capture=True).stdout.strip()
        host, port = address.rsplit(":", 1)
        if host != "127.0.0.1" or not port.isdecimal():
            raise RuntimeError(f"Unexpected test server address {address!r}")
        yield Server(f"http://{address}", env["QA_ADMIN_PASSWORD"])
    finally:
        compose("down", "--volumes", "--rmi", "local", "--timeout", "5")
