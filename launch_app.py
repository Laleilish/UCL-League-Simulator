"""Launch the bundled Streamlit app in a standalone offline desktop window."""

from __future__ import annotations

import atexit
import base64
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from streamlit.web import cli as stcli


def _app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent


def _state_dir() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    directory = base / "SiKupingBesar"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _error_log_path() -> Path:
    return _state_dir() / "launcher.log"


def _instance_file() -> Path:
    return _state_dir() / "instance.json"


def _browser_profile_dir() -> Path:
    profile = _state_dir() / "browser-profile"
    profile.mkdir(parents=True, exist_ok=True)
    return profile


def _log_error(message: str) -> None:
    try:
        with _error_log_path().open("a", encoding="utf-8") as log:
            log.write(f"\n{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
            traceback.print_exc(file=log)
    except OSError:
        pass


def _ensure_std_streams() -> None:
    """Prevent console=False Windows builds from crashing on None stdout/stderr."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")


def _is_server_healthy(url: str, timeout: float = 1.0) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/_stcore/health", timeout=timeout) as resp:
            return 200 <= getattr(resp, "status", 200) < 300
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return False


def _write_instance(
    url: str,
    pid: int | None = None,
    instance_path: Path | None = None,
) -> None:
    target = instance_path or _instance_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {"pid": os.getpid() if pid is None else pid, "url": url}
    target.write_text(json.dumps(payload), encoding="utf-8")


def _clear_instance(
    expected_pid: int | None = None,
    instance_path: Path | None = None,
) -> None:
    target = instance_path or _instance_file()
    try:
        if not target.is_file():
            return
        if expected_pid is not None:
            data = json.loads(target.read_text(encoding="utf-8"))
            if data.get("pid") != expected_pid:
                return
        target.unlink(missing_ok=True)
    except (OSError, ValueError, TypeError):
        try:
            if expected_pid is None:
                target.unlink(missing_ok=True)
        except OSError:
            pass


def _find_running_instance(instance_path: Path | None = None) -> str | None:
    target = instance_path or _instance_file()
    if not target.is_file():
        return None
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        _clear_instance(instance_path=target)
        return None

    url = data.get("url")
    if not isinstance(url, str) or not url.startswith("http://127.0.0.1:"):
        _clear_instance(instance_path=target)
        return None

    if _is_server_healthy(url, timeout=0.8):
        return url

    _clear_instance(instance_path=target)
    return None


def _find_app_browser() -> Path | None:
    """Locate Microsoft Edge or Google Chrome on Windows for standalone App Mode."""
    program_files_x86 = Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
    program_files = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
    local_app_data = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))

    candidates = [
        program_files_x86 / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        program_files / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        local_app_data / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        program_files / "Google" / "Chrome" / "Application" / "chrome.exe",
        program_files_x86 / "Google" / "Chrome" / "Application" / "chrome.exe",
        local_app_data / "Google" / "Chrome" / "Application" / "chrome.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate

    for command in ("msedge", "chrome"):
        resolved = shutil.which(command)
        if resolved:
            path = Path(resolved)
            if path.is_file():
                return path
    return None


def _build_browser_command(
    browser_exe: Path,
    url: str,
    profile_dir: Path,
) -> list[str]:
    return [
        str(browser_exe),
        f"--app={url}",
        f"--user-data-dir={profile_dir}",
        "--window-size=1360,860",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-mode",
        "--disable-background-networking",
        "--disable-extensions",
        "--disable-features=msEdgeSidebarV2",
    ]


def _load_png_data_uri(path: Path) -> str | None:
    if not path.is_file():
        return None
    try:
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        return f"data:image/png;base64,{encoded}"
    except OSError:
        return None


def _load_logo_data_uri(app_root: Path) -> str | None:
    return _load_png_data_uri(app_root / "assets" / "logos" / "logo-app-mark.png")


def _load_favicon_data_uri(app_root: Path) -> str | None:
    return _load_png_data_uri(app_root / "assets" / "logos" / "logo-app-icon.png")


def _load_font_face_css(app_root: Path) -> str:
    font_path = app_root / "assets" / "fonts" / "Inter-Variable.woff2"
    if not font_path.is_file():
        return ""
    try:
        encoded = base64.b64encode(font_path.read_bytes()).decode("ascii")
    except OSError:
        return ""
    return (
        "@font-face {"
        "font-family:'Inter';font-style:normal;font-weight:100 900;font-display:swap;"
        f"src:url('data:font/woff2;base64,{encoded}') format('woff2');"
        "}"
    )


def _loading_html(
    logo_data_uri: str | None = None,
    font_face_css: str = "",
    favicon_data_uri: str | None = None,
) -> str:
    logo_block = (
        f'<img class="logo" src="{escape(logo_data_uri)}" alt="SiKupingBesar" />'
        if logo_data_uri
        else '<div class="logo-fallback">SB</div>'
    )
    favicon_link = (
        f'<link rel="icon" type="image/png" href="{escape(favicon_data_uri)}" />\n'
        if favicon_data_uri
        else ""
    )
    return f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
{favicon_link}<title>SiKupingBesar · Memuat Aplikasi</title>
<style>
{font_face_css}
:root {{
  --yellow: #FFB800;
  --ink: #1A1400;
  --cream: #F6F2E7;
  --muted: #6F6450;
  --line: #E7DFC9;
}}
* {{ box-sizing: border-box; }}
html, body {{
  margin: 0;
  padding: 0;
  height: 100%;
  background:
    radial-gradient(circle at 12% 10%, rgba(255,184,0,0.22), transparent 36%),
    radial-gradient(circle at 90% 88%, rgba(255,184,0,0.14), transparent 32%),
    var(--cream);
  color: var(--ink);
  font-family: 'Inter', 'Segoe UI Variable Text', 'Segoe UI', system-ui, -apple-system, sans-serif;
  display: flex;
  align-items: center;
  justify-content: center;
}}
.card {{
  width: min(440px, 90vw);
  background: #FFFFFF;
  border: 1px solid var(--line);
  border-radius: 24px;
  padding: 2.2rem 2rem;
  text-align: center;
  box-shadow: 0 20px 48px rgba(26, 20, 0, 0.10);
}}
.logo {{
  width: 72px;
  height: 72px;
  object-fit: contain;
  margin: 0 auto 1rem;
  display: block;
}}
.logo-fallback {{
  width: 68px;
  height: 68px;
  border-radius: 18px;
  margin: 0 auto 1rem;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--yellow);
  color: var(--ink);
  font-weight: 800;
  font-size: 1.4rem;
}}
h1 {{
  margin: 0;
  font-size: 1.45rem;
  font-weight: 800;
  letter-spacing: -0.03em;
}}
.sub {{
  margin: 0.25rem 0 1.4rem;
  font-size: 0.78rem;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--muted);
}}
.spinner {{
  width: 34px;
  height: 34px;
  margin: 0 auto 1rem;
  border: 3px solid rgba(26, 20, 0, 0.12);
  border-top-color: var(--yellow);
  border-radius: 50%;
  animation: spin 0.75s linear infinite;
}}
@keyframes spin {{
  to {{ transform: rotate(360deg); }}
}}
.status {{
  margin: 0;
  font-size: 0.9rem;
  font-weight: 600;
  color: var(--muted);
}}
.error {{
  display: none;
  margin-top: 1rem;
  padding: 0.75rem 0.9rem;
  border-radius: 12px;
  background: #FFF1EE;
  border: 1px solid #F4C3B8;
  color: #9A2B13;
  font-size: 0.82rem;
  text-align: left;
  word-break: break-word;
}}
</style>
</head>
<body>
  <main class="card">
    {logo_block}
    <h1>SiKupingBesar</h1>
    <p class="sub">UCL League Simulator · Offline</p>
    <div id="spinner" class="spinner" aria-hidden="true"></div>
    <p id="status" class="status">Menyiapkan simulasi Liga Champions...</p>
    <div id="error" class="error"></div>
  </main>
  <script>
    (function () {{
      var statusEl = document.getElementById("status");
      var spinnerEl = document.getElementById("spinner");
      var errorEl = document.getElementById("error");
      function poll() {{
        fetch("/ready", {{ cache: "no-store" }})
          .then(function (res) {{ return res.json(); }})
          .then(function (data) {{
            if (data && data.ready && data.url) {{
              statusEl.textContent = "Membuka dashboard...";
              window.location.replace(data.url);
              return;
            }}
            if (data && data.error) {{
              spinnerEl.style.display = "none";
              statusEl.textContent = "Gagal menjalankan aplikasi lokal.";
              errorEl.style.display = "block";
              errorEl.textContent = data.error;
              return;
            }}
            setTimeout(poll, 250);
          }})
          .catch(function () {{
            setTimeout(poll, 350);
          }});
      }}
      poll();
    }})();
  </script>
</body>
</html>
"""


@dataclass
class _BootState:
    url: str
    ready: bool = False
    error: str | None = None

    def __post_init__(self) -> None:
        self._lock = threading.Lock()

    def set_ready(self) -> None:
        with self._lock:
            self.ready = True

    def set_error(self, message: str) -> None:
        with self._lock:
            self.error = message

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {"ready": self.ready, "url": self.url, "error": self.error}


def _start_boot_server(state: _BootState, html: str) -> tuple[ThreadingHTTPServer, str]:
    html_bytes = html.encode("utf-8")

    class _BootHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path.split("?", 1)[0] == "/ready":
                payload = json.dumps(state.snapshot()).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return

            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(html_bytes)))
            self.end_headers()
            self.wfile.write(html_bytes)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), _BootHandler)
    server.daemon_threads = True
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{port}"


def _launch_app_window(target_url: str) -> subprocess.Popen[bytes] | None:
    browser_exe = _find_app_browser()
    if browser_exe is None:
        return None
    cmd = _build_browser_command(browser_exe, target_url, _browser_profile_dir())
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        return subprocess.Popen(cmd, creationflags=creationflags)
    except OSError as exc:
        _log_error(f"Could not start app-mode browser {browser_exe}: {exc}")
        return None


def _shutdown_boot_server(boot_server: ThreadingHTTPServer | None) -> None:
    if boot_server is None:
        return
    try:
        boot_server.shutdown()
        boot_server.server_close()
    except OSError:
        pass


def _active_streamlit_sessions() -> int | None:
    """Return active Streamlit WebSocket session count, or None if unavailable."""
    try:
        from streamlit.runtime.runtime import Runtime

        if not Runtime.exists():
            return None
        return int(Runtime.instance()._session_mgr.num_active_sessions())
    except Exception:
        return None


def _monitor_until_closed(
    *,
    get_sessions: Callable[[], int | None],
    is_browser_running: Callable[[], bool],
    on_first_session: Callable[[], None] | None = None,
    initial_connect_timeout: float = 45.0,
    idle_shutdown_seconds: float = 5.0,
    browser_closed_grace_seconds: float = 1.5,
    poll_interval: float = 0.5,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """Wait until the user closes the app window or all browser sessions disconnect."""
    start = monotonic()
    had_session = False
    idle_since: float | None = None

    while True:
        now = monotonic()
        sessions = get_sessions()
        browser_alive = is_browser_running()

        if sessions is not None and sessions > 0:
            if not had_session:
                had_session = True
                if on_first_session is not None:
                    on_first_session()
            idle_since = None
        elif had_session:
            if sessions is None:
                if not browser_alive:
                    return True
            else:
                if idle_since is None:
                    idle_since = now
                grace = (
                    browser_closed_grace_seconds
                    if not browser_alive
                    else idle_shutdown_seconds
                )
                if now - idle_since >= grace:
                    return True
        elif now - start >= initial_connect_timeout:
            return True

        sleep(poll_interval)


def _request_process_shutdown(
    boot_server: ThreadingHTTPServer | None,
    owner_pid: int,
) -> None:
    _clear_instance(expected_pid=owner_pid)
    _shutdown_boot_server(boot_server)
    try:
        signal.raise_signal(signal.SIGINT)
    except (OSError, ValueError, RuntimeError):
        pass
    time.sleep(3.0)
    os._exit(0)


def _manage_app_window(
    app_url: str,
    boot_url: str,
    boot_state: _BootState,
    boot_server: ThreadingHTTPServer,
    owner_pid: int,
    no_browser: bool,
) -> None:
    browser_proc: subprocess.Popen[bytes] | None = None
    if not no_browser:
        browser_proc = _launch_app_window(boot_url)

    ready_at: float | None = None
    for attempt in range(120):
        if _is_server_healthy(app_url, timeout=1.0):
            ready_at = time.monotonic()
            _write_instance(app_url, pid=owner_pid)
            boot_state.set_ready()
            break
        if os.getpid() != owner_pid:
            return
        time.sleep(0.25 if attempt < 40 else 0.5)

    if ready_at is None:
        message = f"Server lokal tidak merespons di {app_url}: timeout"
        boot_state.set_error(message)
        _log_error(message)
        if browser_proc is None and not no_browser:
            try:
                os.startfile(str(_error_log_path()))
            except OSError:
                pass
        return

    if no_browser:
        _shutdown_boot_server(boot_server)
        return

    if browser_proc is None:
        if not webbrowser.open(app_url):
            _log_error(f"Browser could not be opened automatically. Open {app_url} manually.")
            return
        is_browser_alive = lambda: False
    else:
        early_exit = browser_proc.poll()
        if early_exit is not None and early_exit != 0:
            _log_error(
                f"App-mode browser exited unexpectedly (code={early_exit}); falling back to default browser."
            )
            if not webbrowser.open(app_url):
                _log_error(f"Browser could not be opened automatically. Open {app_url} manually.")
                return
            is_browser_alive = lambda: False
        else:
            is_browser_alive = lambda: browser_proc.poll() is None

    boot_closed = False

    def _close_boot_once() -> None:
        nonlocal boot_closed
        if not boot_closed:
            boot_closed = True
            _shutdown_boot_server(boot_server)

    if _monitor_until_closed(
        get_sessions=_active_streamlit_sessions,
        is_browser_running=is_browser_alive,
        on_first_session=_close_boot_once,
    ):
        _request_process_shutdown(boot_server, owner_pid)


def _free_local_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> None:
    _ensure_std_streams()
    no_browser = os.environ.get("SIKUPINGBESAR_NO_BROWSER") == "1"

    existing_url = _find_running_instance()
    if existing_url is not None:
        if not no_browser:
            proc = _launch_app_window(existing_url)
            if proc is None:
                webbrowser.open(existing_url)
        return

    root = _app_root()
    app_path = root / "app.py"
    os.chdir(root)

    os.environ["STREAMLIT_GLOBAL_DEVELOPMENT_MODE"] = "false"
    os.environ["STREAMLIT_SERVER_HEADLESS"] = "true"
    os.environ["STREAMLIT_SERVER_ADDRESS"] = "127.0.0.1"
    os.environ["STREAMLIT_SERVER_FILE_WATCHER_TYPE"] = "none"
    os.environ["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"

    owner_pid = os.getpid()
    atexit.register(_clear_instance, owner_pid)

    boot_server: ThreadingHTTPServer | None = None
    try:
        from streamlit import config as st_config

        st_config.set_option("global.developmentMode", False)

        app_port = _free_local_port()
        app_url = f"http://127.0.0.1:{app_port}"

        boot_state = _BootState(url=app_url)
        loading_page = _loading_html(
            logo_data_uri=_load_logo_data_uri(root),
            font_face_css=_load_font_face_css(root),
            favicon_data_uri=_load_favicon_data_uri(root),
        )
        boot_server, boot_url = _start_boot_server(boot_state, loading_page)

        threading.Thread(
            target=_manage_app_window,
            args=(app_url, boot_url, boot_state, boot_server, owner_pid, no_browser),
            daemon=True,
        ).start()

        sys.argv = [
            "streamlit",
            "run",
            str(app_path),
            "--server.address=127.0.0.1",
            f"--server.port={app_port}",
            "--server.headless=true",
            "--server.fileWatcherType=none",
            "--browser.gatherUsageStats=false",
            "--global.developmentMode=false",
        ]
        result = stcli.main()
        if result:
            raise RuntimeError(f"Streamlit exited with status {result}")
    except (SystemExit, KeyboardInterrupt):
        _clear_instance(expected_pid=owner_pid)
        raise
    except Exception as exc:
        _clear_instance(expected_pid=owner_pid)
        _log_error(f"Launcher failed: {exc}")
        raise
    finally:
        if boot_server is not None:
            try:
                boot_server.shutdown()
                boot_server.server_close()
            except OSError:
                pass


if __name__ == "__main__":
    try:
        main()
    except (SystemExit, KeyboardInterrupt):
        raise
    except Exception as exc:
        _log_error(f"Unhandled launcher error: {exc}")
        try:
            os.startfile(str(_error_log_path()))
        except OSError:
            pass
