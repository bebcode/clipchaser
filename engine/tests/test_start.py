import sys
import threading
import time
import urllib.request
from types import SimpleNamespace

import pytest
import uvicorn

from clipchaser import __main__ as start
from clipchaser import api, config


def test_it_ends_only_after_a_while_without_a_window_and_without_work(monkeypatch):
    monkeypatch.setattr(start.time, "sleep", lambda s: None)
    server = SimpleNamespace(should_exit=False)
    seen = iter([False] * (start.ALONE - 1) + [True] + [False] * start.ALONE)  # the window comes back just in time
    start.end_alone(server, lambda: next(seen))
    assert server.should_exit and next(seen, None) is None


def test_it_asks_nothing_more_once_it_ends(monkeypatch):
    monkeypatch.setattr(start.time, "sleep", lambda s: None)
    start.end_alone(SimpleNamespace(should_exit=True), lambda: pytest.fail("the data is closed already"))


def test_an_open_panel_does_not_hold_up_the_end(tmp_path, monkeypatch):
    """With a server of its own: it waits for every connection before it stops."""
    monkeypatch.setattr(config, "DATA", tmp_path)
    app = api.create_app(start_worker=False)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning", timeout_graceful_shutdown=8))
    thread = threading.Thread(target=server.run)
    thread.start()
    while not server.started:
        time.sleep(0.02)
    port = server.servers[0].sockets[0].getsockname()[1]
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/events") as panel:
        panel.readline()
        began = time.monotonic()
        server.should_exit = True
        app.state.close_panels()
        thread.join(10)
        assert time.monotonic() - began < 1.5
    app.state.store.close()


def test_a_scan_keeps_it_open(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(api.models, "every", lambda: [{"progress": None}])
    app = api.create_app(start_worker=False)
    assert not app.state.in_use()
    task = app.state.worker.enqueue("scan", "s")
    assert app.state.in_use()
    app.state.store.update("tasks", task["id"], state="done")
    assert not app.state.in_use()
    monkeypatch.setattr(api.models, "every", lambda: [{"progress": 0.4}])  # a speech model is coming
    assert app.state.in_use()
    app.state.store.close()


def test_without_edge_and_chrome_the_usual_browser_opens(monkeypatch):
    opened = []
    monkeypatch.setattr(start, "browser", lambda: None)
    monkeypatch.setattr(start.webbrowser, "open", opened.append)
    start.show_in_browser("http://localhost:4747")
    assert opened == ["http://localhost:4747"]


@pytest.mark.skipif(sys.platform != "win32", reason="our own window is for Windows")
def test_the_parts_of_pywebview_that_our_window_changes_are_there():
    from webview.platforms import winforms

    if not winforms.is_chromium:
        pytest.skip("no WebView2 on this computer")
    page = winforms.Chromium.EdgeChrome
    assert callable(page.on_webview_ready) and callable(page.on_script_notify)
    assert callable(winforms.BrowserView.BrowserForm.toggle_fullscreen)
