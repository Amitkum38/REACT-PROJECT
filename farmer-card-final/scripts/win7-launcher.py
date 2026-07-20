"""Windows 7 portable launcher — extracts bundled app on first run."""
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser


def _resource(name: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


INSTALL_VERSION = "9"


def _app_dir() -> str:
    return os.path.join(os.environ.get("LOCALAPPDATA", "."), "MeraKisanCard")


def _ensure_installed() -> str:
    app = _app_dir()
    version_file = os.path.join(app, ".install_version")
    marker = os.path.join(app, "Farmer Card (Win7).bat")
    if os.path.isfile(marker) and os.path.isfile(version_file):
        with open(version_file, encoding="utf-8") as fh:
            if fh.read().strip() == INSTALL_VERSION:
                return app

    if os.path.isdir(app):
        print("Updating Mera Kisan Card Generator...")
    else:
        print("First run - installing Mera Kisan Card Generator...")
    print("Please wait 1-2 minutes...")
    os.makedirs(app, exist_ok=True)
    seven_za = _resource("7za.exe")
    payload = _resource("payload.7z")
    subprocess.check_call([seven_za, "x", f"-o{app}", "-y", payload])
    if not os.path.isfile(marker):
        raise RuntimeError("Install failed - launcher batch file not found.")
    with open(version_file, "w", encoding="utf-8") as fh:
        fh.write(INSTALL_VERSION)
    print("Install complete.")
    return app


def _wait_for_server(url: str, seconds: int = 90) -> bool:
    health = f"{url.rstrip('/')}/api/health"
    for _ in range(seconds * 2):
        try:
            with urllib.request.urlopen(health, timeout=2) as resp:
                if resp.status == 200:
                    return True
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(0.5)
    return False


def _pause(message: str) -> None:
    print(message)
    try:
        input("Press Enter to close...")
    except EOFError:
        pass


def main() -> None:
    try:
        app = _ensure_installed()
        backend = os.path.join(app, "backend")
        python = os.path.join(backend, "python", "python.exe")
        if not os.path.isfile(python):
            raise RuntimeError(f"Python not found: {python}")

        print("Starting server on http://127.0.0.1:8000 ...")
        print("Do NOT close this window while using the app.")
        proc = subprocess.Popen(
            [python, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=backend,
        )

        if _wait_for_server("http://127.0.0.1:8000"):
            print("Server ready - opening browser...")
            webbrowser.open("http://127.0.0.1:8000")
        else:
            proc.terminate()
            raise RuntimeError(
                "Server did not start. Check antivirus/firewall or run as Administrator."
            )

        proc.wait()
    except Exception as exc:
        _pause(f"ERROR: {exc}")


if __name__ == "__main__":
    main()
