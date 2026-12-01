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
import ctypes
import itertools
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

_missing_token = False
_opened_browser = False


def _ensure_env_file() -> None:
    global _missing_token
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        try:
            env_path.write_text(
                "# TMDB v4 read access token (starts with eyJ...). Never commit the real value.\n"
                "TMDB_TOKEN=\n\n"
                "# Comma-separated browser origins allowed to call the API\n"
                "ALLOWED_ORIGINS=http://localhost:8000,http://127.0.0.1:8000\n",
                encoding="utf-8",
            )
        except Exception:  # noqa: BLE001
            pass
    # Re-read in case we just created it.
    try:
        from dotenv import load_dotenv

        load_dotenv(env_path, override=False)
    except Exception:  # noqa: BLE001
        pass
    from app.config import Settings

    _missing_token = not Settings.from_env().tmdb_token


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


def _running_instance(port: int) -> bool:
    """True when a Franchise Rater server (not just any process) owns this port."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.25):
            pass
    except OSError:
        return False
    try:
        import json
        import urllib.request

        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2) as response:
            data = json.load(response)
        return isinstance(data, dict) and data.get("app") == "franchise-rater"
    except Exception:  # noqa: BLE001 - any failure means "not us"
        return False


def _port_in_use(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.25):
            return True
    except OSError:
        return False


def _open(url: str) -> bool:
    try:
        if webbrowser.open(url):
            return True
    except Exception:  # noqa: BLE001
        pass
    if hasattr(os, "startfile"):
        try:
            os.startfile(url)  # type: ignore[attr-defined]
            return True
        except Exception:  # noqa: BLE001
            pass
    return False


def _show_console_requested() -> bool:
    if os.environ.get("FRANCHISE_RATER_SHOW_CONSOLE", "").strip().lower() in {"1", "true", "yes", "on"}:
        return True
    return "--show-console" in sys.argv


def _hide_console() -> None:
    if _show_console_requested() or _missing_token or not _opened_browser or sys.platform != "win32":
        return
    try:
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)  # SW_HIDE
    except Exception:  # noqa: BLE001 - console hiding is best-effort
        pass


def main() -> None:
    global _opened_browser
    _ensure_env_file()

    # If this app is already running, just show it instead of starting a second
    # copy (two copies fight over the same local analytics database).
    for candidate in range(8000, 8020):
        if _running_instance(candidate):
            url = f"http://127.0.0.1:{candidate}"
            print(f"Franchise Rater is already running at {url}. Opening it…")
            if not _open(url):
                print(f"Open this URL manually: {url}")
                return
            _opened_browser = True
            time.sleep(1.0)
            _hide_console()
            return

    import uvicorn

    from app import main as app_main
    from app.config import Settings

    settings = Settings.from_env()
    app = app_main.create_app(settings)

    host = "127.0.0.1"
    port = _free_port()
    if _port_in_use(8000) and port != 8000:
        print(
            f"Port 8000 is already in use by another program; using {port} instead. "
            "The browser will open the correct address automatically."
        )

    print(f"Franchise Rater is starting on http://{host}:{port}")
    print("Keep this window open while you use the app. Press Ctrl+C to stop.")
    if app_main.LOG_FILE:
        print(f"Diagnostic log: {app_main.LOG_FILE}")
    if not settings.tmdb_token:
        print()
        print("=" * 60)
        print("TMDB_TOKEN is not set.")
        print(f"A .env file has been created at: {BASE_DIR / '.env'}")
        print("Open it, paste your TMDB v4 read access token, save, and restart.")
        print("Get a free token: https://www.themoviedb.org/settings/api")
        print("=" * 60)
        try:
            os.startfile(BASE_DIR / ".env")
        except Exception:  # noqa: BLE001
            pass

    def _open_browser() -> None:
        # Wait until uvicorn is actually accepting connections before opening
        # the browser, otherwise the user sees a "connection refused" page.
        frames = itertools.cycle("⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏")
        deadline = time.monotonic() + 60.0
        ready = False
        while time.monotonic() < deadline:
            try:
                with socket.create_connection((host, port), timeout=0.5):
                    ready = True
                    break
            except OSError:
                pass
            print(f"\rStarting Franchise Rater… {next(frames)}", end="", flush=True)
            time.sleep(0.5)
        if not ready:
            print("\rFranchise Rater did not start within 60 seconds. Check the errors above.")
            return
        print("\rFranchise Rater is ready. Opening your browser…        ")
        url = f"http://{host}:{port}"
        opened = _open(url)
        if not opened:
            print()
            print(f"Could not open a browser automatically. Open this URL manually: {url}")
        else:
            global _opened_browser
            _opened_browser = True
        time.sleep(1.0)
        _hide_console()

    threading.Thread(target=_open_browser, daemon=True).start()

    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
