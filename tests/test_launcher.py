from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import launch_app


def test_loading_html_is_offline_and_polls_ready():
    html = launch_app._loading_html(
        logo_data_uri="data:image/png;base64,AAAA",
        font_face_css="@font-face{font-family:'Inter';src:url('data:font/woff2;base64,BBBB');}",
    )
    assert "http://" not in html
    assert "https://" not in html
    assert "/ready" in html
    assert "SiKupingBesar" in html
    assert "data:image/png;base64,AAAA" in html
    assert "data:font/woff2;base64,BBBB" in html


def test_build_browser_command_uses_isolated_app_mode(tmp_path):
    browser = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    profile = tmp_path / "browser-profile"
    cmd = launch_app._build_browser_command(browser, "http://127.0.0.1:8501", profile)

    assert cmd[0] == str(browser)
    assert "--app=http://127.0.0.1:8501" in cmd
    assert f"--user-data-dir={profile}" in cmd
    assert "--disable-background-mode" in cmd
    assert "--no-first-run" in cmd


def test_instance_file_roundtrip_and_cleanup(tmp_path):
    instance_path = tmp_path / "instance.json"
    launch_app._write_instance("http://127.0.0.1:9123", pid=12345, instance_path=instance_path)

    payload = json.loads(instance_path.read_text(encoding="utf-8"))
    assert payload == {"pid": 12345, "url": "http://127.0.0.1:9123"}

    # Mismatched PID must not delete another instance's lock file.
    launch_app._clear_instance(expected_pid=99999, instance_path=instance_path)
    assert instance_path.is_file()

    launch_app._clear_instance(expected_pid=12345, instance_path=instance_path)
    assert not instance_path.exists()


def test_boot_server_serves_html_and_ready_state():
    state = launch_app._BootState(url="http://127.0.0.1:54321")
    html = launch_app._loading_html()
    server, boot_url = launch_app._start_boot_server(state, html)
    try:
        with urllib.request.urlopen(f"{boot_url}/", timeout=2) as resp:
            assert resp.status == 200
            body = resp.read().decode("utf-8")
            assert "SiKupingBesar" in body

        with urllib.request.urlopen(f"{boot_url}/ready", timeout=2) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            assert data == {"ready": False, "url": "http://127.0.0.1:54321", "error": None}

        state.set_ready()
        with urllib.request.urlopen(f"{boot_url}/ready", timeout=2) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            assert data == {"ready": True, "url": "http://127.0.0.1:54321", "error": None}
    finally:
        server.shutdown()
        server.server_close()


def test_monitor_survives_edge_first_launch_pid_respawn():
    now = [0.0]
    # First 2 polls: bootstrap PID already exited (is_browser_running=False) before WebSocket connects.
    # Polls 2..4: Edge connects (1 active session). Polls 5+: user closed the window (0 active sessions).
    session_seq = iter([0, 0, 1, 1, 1, 0, 0, 0, 0, 0])
    first_session_calls = []

    def fake_sleep(dt: float) -> None:
        now[0] += dt

    should_stop = launch_app._monitor_until_closed(
        get_sessions=lambda: next(session_seq, 0),
        is_browser_running=lambda: False,
        on_first_session=lambda: first_session_calls.append(now[0]),
        initial_connect_timeout=45.0,
        idle_shutdown_seconds=5.0,
        browser_closed_grace_seconds=1.5,
        poll_interval=0.5,
        monotonic=lambda: now[0],
        sleep=fake_sleep,
    )

    assert should_stop is True
    assert len(first_session_calls) == 1
    assert first_session_calls[0] == 1.0
    # Must not shut down before 1.0 + 3*0.5 + 1.5s grace = 4.0s
    assert now[0] >= 4.0


def test_monitor_survives_brief_page_refresh():
    now = [0.0]
    # Brief 1.0s dip to 0 sessions (page reload) must NOT shut down the server.
    session_seq = iter([1, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])

    def fake_sleep(dt: float) -> None:
        now[0] += dt

    should_stop = launch_app._monitor_until_closed(
        get_sessions=lambda: next(session_seq, 0),
        is_browser_running=lambda: True,
        initial_connect_timeout=45.0,
        idle_shutdown_seconds=5.0,
        browser_closed_grace_seconds=1.5,
        poll_interval=0.5,
        monotonic=lambda: now[0],
        sleep=fake_sleep,
    )

    assert should_stop is True
    # Did not exit during the brief dip at t=0.5..1.5; exited only after sustained idle from t=2.5..7.5
    assert now[0] >= 7.5
