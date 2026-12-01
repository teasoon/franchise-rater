"""Launcher for the packaged Windows executable.

When frozen by PyInstaller this module runs the FastAPI app in-process, serves
the bundled frontend, and opens the user's browser. Configuration is read from
a ``.env`` file next to the executable (or from real environment variables).
"""

from __future__ import annotations

import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

# Make the backend package importable when running as a script.
BASE_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

try:
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env", override=False)
except Exception:  # noqa: BLE001 - env loading must never block startup
    pass

# Defaults that make sense for a local desktop app.
os.environ.setdefault("ALLOWED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000")


def _free_port(preferred: int = 8000) -> int:
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("No free port found in range 8000-8019")


def main() -> None:
    import uvicorn

    from app.config import Settings
    from app.main import create_app

    settings = Settings.from_env()
    app = create_app(settings)

    host = "127.0.0.1"
    port = _free_port()

    print(f"Franchise Rater is starting on http://{host}:{port}")
    print("Keep this window open while you use the app. Press Ctrl+C to stop.")
    if not settings.tmdb_token:
        print()
        print("WARNING: TMDB_TOKEN is not set. Create a .env file next to this")
        print("executable containing TMDB_TOKEN=<your v4 read access token> and")
        print("restart. See README for details.")

    def _open_browser() -> None:
        # Wait until uvicorn is actually accepting connections before opening
        # the browser, otherwise the user sees a "connection refused" page.
        deadline = time.monotonic() + 60.0
        while time.monotonic() < deadline:
            try:
                with socket.create_connection((host, port), timeout=0.5):
                    break
            except OSError:
                time.sleep(0.5)
        else:
            return
        webbrowser.open(f"http://{host}:{port}")

    threading.Thread(target=_open_browser, daemon=True).start()

    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
