"""Start the ClaimDesk dev stack with one command.

Brings up Postgres, waits for it to accept connections, then runs the API
and both Vite apps. The frontends reload on save; restart this script after
changing backend code. Ctrl+C stops the child processes.

    python dev.py

Prerequisites: Docker, ``uv`` and ``pnpm`` on PATH.
"""

from __future__ import annotations

import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import NoReturn

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"

URLS = (
    ("Customer app", "http://localhost:5173"),
    ("Ops console", "http://localhost:5174"),
    ("API docs", "http://127.0.0.1:8000/docs"),
)


def fail(message: str) -> NoReturn:
    print(f"\n[dev] {message}\n", file=sys.stderr)
    raise SystemExit(1)


def require(tool: str) -> None:
    if shutil.which(tool) is None:
        fail(f"`{tool}` was not found on PATH. Install it and run this script again.")


def spawn(command: list[str], cwd: Path) -> subprocess.Popen[bytes]:
    executable = shutil.which(command[0])
    if executable is None:
        fail(f"`{command[0]}` was not found on PATH.")
    args = [executable, *command[1:]]
    if os.name == "nt" and executable.lower().endswith((".cmd", ".bat")):
        args = [os.environ.get("COMSPEC", "cmd.exe"), "/c", *args]
    if os.name == "nt":
        return subprocess.Popen(
            args, cwd=str(cwd), creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
        )
    return subprocess.Popen(args, cwd=str(cwd), start_new_session=True)


def stop(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(process.pid)],
            capture_output=True,
            check=False,
        )
        return
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGTERM)
    except ProcessLookupError:
        pass


def wait_for_postgres(timeout: float = 60.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", 5432), timeout=1):
                print("[dev] Postgres is accepting connections.")
                return
        except OSError:
            time.sleep(0.5)
    fail("Postgres did not become ready in 60 seconds. Check `docker compose logs postgres`.")


def ensure_env_file() -> None:
    env_file = ROOT / ".env"
    if env_file.exists():
        return
    example = ROOT / ".env.example"
    if example.exists():
        env_file.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
        print("[dev] Created .env from .env.example (dev defaults).")


def ensure_dependencies() -> None:
    if not (BACKEND / ".venv").exists():
        print("[dev] Installing Python dependencies with uv…")
        result = subprocess.run(["uv", "sync"], cwd=str(BACKEND), check=False)
        if result.returncode != 0:
            fail("`uv sync` failed.")
    if not (FRONTEND / "node_modules").exists():
        print("[dev] Installing frontend dependencies with pnpm…")
        result = subprocess.run(["pnpm", "install"], cwd=str(FRONTEND), check=False)
        if result.returncode != 0:
            fail("`pnpm install` failed.")


def main() -> None:
    for tool in ("docker", "uv", "pnpm"):
        require(tool)

    ensure_env_file()
    print("[dev] Starting Postgres…")
    result = subprocess.run(
        ["docker", "compose", "up", "-d", "postgres"], cwd=str(ROOT), check=False
    )
    if result.returncode != 0:
        fail("`docker compose up -d postgres` failed. Is Docker running?")

    wait_for_postgres()
    ensure_dependencies()

    print("[dev] Starting API and frontends (Ctrl+C to stop)…")
    processes: list[subprocess.Popen[bytes]] = []
    try:
        processes.append(
            spawn(
                [
                    "uv",
                    "run",
                    "uvicorn",
                    "backend.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8000",
                ],
                BACKEND,
            )
        )
        processes.append(spawn(["pnpm", "dev"], FRONTEND))

        print()
        for label, url in URLS:
            print(f"  {label:<14} {url}")
        print()

        while True:
            for process in processes:
                code = process.poll()
                if code is not None:
                    print(
                        f"\n[dev] A child process exited with code {code}.",
                        file=sys.stderr,
                    )
                    raise SystemExit(code or 1)
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[dev] Stopping…")
    finally:
        for process in processes:
            stop(process)


if __name__ == "__main__":
    main()
