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
    _ensure_env_file()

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
        opened = False
        try:
            webbrowser.open(url)
            opened = True
        except Exception:  # noqa: BLE001
            opened = False
        if not opened:
            try:
                os.startfile(url)
                opened = True
            except Exception:  # noqa: BLE001
                opened = False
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
