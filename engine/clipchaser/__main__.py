import argparse
import logging
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

from . import config

claims = []  # what claim() holds, until the setup of a newer version needs it
HOME = Path(__file__).parents[2]
TROUBLE = HOME / "engine" / "setup.code"  # ClipChaser.bat leaves the number of the error there
REPAIRED = "CLIPCHASER_REPAIRED"  # set for the start after repair(): it is tried once, then the panel says what is wrong
ALONE = 20  # seconds without a window before ClipChaser ends; the first window needs some of them to open


def running(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/api/health", timeout=1) as answer:
            return b"ytdlp" in answer.read()
    except OSError:
        return False


def free(port: int) -> bool:
    """Answers at once. Windows needs two seconds to say that nobody listens on a port."""
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def claim(port: int) -> bool:
    """False when another ClipChaser has this port, or is about to. Windows drops the claim when we end."""
    if sys.platform != "win32":
        return True
    import ctypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    claims.append(kernel.CreateMutexW(None, False, "ClipChaser"))  # tells the installer that ClipChaser is open
    claims.append(kernel.CreateMutexW(None, False, f"ClipChaser {port}"))
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


def unclaim() -> None:
    """For the setup of a newer version, or for our own next start: neither goes on while ClipChaser looks open."""
    import ctypes

    while claims:
        ctypes.WinDLL("kernel32").CloseHandle(ctypes.c_void_p(claims.pop()))


def wait_for_setup() -> bool:
    """Opened while clipchaser.iss replaces the program: that takes seconds. True when it did, and this process is outdated."""
    if sys.platform != "win32":
        return False
    import ctypes

    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenMutexW.restype = ctypes.c_void_p
    waited = False
    for _ in range(1200):  # at most ten minutes
        held = kernel.OpenMutexW(0x100000, False, "ClipChaser setup")  # SYNCHRONIZE
        if not held:
            break
        kernel.CloseHandle(ctypes.c_void_p(held))
        waited = True
        time.sleep(0.5)
    return waited


def repair() -> None:
    """Lets ClipChaser.bat install what the setup could not, without its console. It cannot replace files that we use, so we
    end, and it opens ClipChaser again."""
    log = config.BASE / "clipchaser.log"
    print(f"what the setup could not install is tried once more: {TROUBLE}", file=sys.stderr)
    command = f'"{os.environ.get("COMSPEC", "cmd.exe")}" /d /s /c ""{HOME / "ClipChaser.bat"}" --repair"'
    with log.open("a", encoding="utf-8") as out:
        subprocess.Popen(command, env={**os.environ, REPAIRED: "1"}, stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                         creationflags=0x08000000)  # CREATE_NO_WINDOW


def broken() -> bool:
    """The setup did not get everything we need. 405: only the files for the NVIDIA card, without which ClipChaser works."""
    try:
        return sys.platform == "win32" and TROUBLE.read_text("utf-8").strip() != "405"
    except OSError:
        return False


def browser() -> str | None:
    """Edge or Chrome: both can show a page in a window of its own, without tabs and address bar."""
    if sys.platform != "win32":
        return None
    import winreg

    for name in ("msedge.exe", "chrome.exe"):  # every Windows has Edge
        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                return winreg.QueryValue(root, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{name}")
            except OSError:
                continue
    return None


def show(url: str, window: bool) -> None:
    if window and sys.platform == "win32":
        subprocess.Popen([sys.executable, "-m", "clipchaser.window", url], stderr=sys.stderr)
    else:
        webbrowser.open(url)


def show_in_browser(url: str) -> None:
    """For a Windows that cannot show our own window."""
    if exe := browser():
        try:
            subprocess.Popen([exe, f"--app={url}", "--window-size=1320,900", "--no-first-run"])
            return
        except OSError:  # registered but gone
            pass
    webbrowser.open(url)


def when_up(server, url: str, window: bool) -> None:
    while not server.started:
        time.sleep(0.05)
    show(url, window)


def end_alone(server, in_use) -> None:
    """There is no console to close: end when the window is closed and the work is done."""
    alone = 0
    while alone < ALONE:  # counted, not timed: a computer that wakes up finds its window again first
        time.sleep(1)
        if server.should_exit:  # it ends for another reason, and the data is being closed
            return
        alone = 0 if in_use() else alone + 1
    server.should_exit = True


def main() -> None:
    if sys.stdout is None:  # pythonw: nobody sees what is printed
        config.BASE.mkdir(parents=True, exist_ok=True)
        log = config.BASE / "clipchaser.log"
        try:
            mode = "w" if log.exists() and log.stat().st_size > 1_000_000 else "a"
            sys.stdout = sys.stderr = log.open(mode, encoding="utf-8", buffering=1)
            start()
        except (Exception, SystemExit) as e:
            if isinstance(e, SystemExit) and not e.code:
                raise
            logging.exception("ClipChaser could not start")
            import ctypes

            text = f"ClipChaser açılamadı. / ClipChaser could not start.\n\n{e}\n\n{log}"
            ctypes.windll.user32.MessageBoxW(None, text, "ClipChaser", 0x10)
            sys.exit(1)
    else:
        start()


def start() -> None:
    ap = argparse.ArgumentParser(prog="clipchaser", description="Turn Kick and Twitch streams into vertical clips.")
    ap.add_argument("--port", type=int, default=4747)
    ap.add_argument("--no-browser", action="store_true", help="do not open the panel")
    ap.add_argument("--app", action="store_true", help="show the panel in its own window and end when that is closed")
    ap.add_argument("--background", action="store_true", help="open no window; Windows starts it so with the computer")
    ap.add_argument("--again", action="store_true", help=argparse.SUPPRESS)  # place.py: the panel is open already
    args = ap.parse_args()
    quiet = args.no_browser or args.background or args.again
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("faster_whisper").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    url = f"http://localhost:{args.port}"
    if wait_for_setup():
        subprocess.Popen([sys.executable, "-m", "clipchaser", *sys.argv[1:]])
        return
    if broken() and not os.environ.get(REPAIRED):
        return repair()
    if not config.DATA.is_dir() and config.DATA != config.BASE:  # an empty new one would look as if all clips were gone
        sys.exit(f"Kliplerinin klasörü bulunamadı: {config.DATA}\nDisk takılı mı? Takıp yeniden aç. Klasör artık yoksa ve "
                 f"baştan başlamak istersen şu dosyayı sil: {config.BASE / config.LOCATION}\n\n"
                 f"The folder with your clips was not found: {config.DATA}\nIs the disk connected? Connect it and try again. "
                 f"If the folder is gone and you want to start anew, delete this file: {config.BASE / config.LOCATION}")
    if not config.WEB.exists():
        sys.exit("The panel is not built. Download a release, or run `pnpm install && pnpm build` in web/.")
    if not claim(args.port) and free(args.port):  # clicked twice: the other one is still starting
        for _ in range(100):
            time.sleep(0.1)
            if not free(args.port):
                return  # and shows its window itself
    if not free(args.port) and running(url):  # show the one that is already open
        print(f"ClipChaser is already open: {url}")
        if not quiet:
            show(url, args.app)
        return
    import uvicorn

    from . import startup, tray, updates
    from .api import create_app

    print(f"ClipChaser: {url}")
    app = create_app()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=args.port, log_level="warning",
                                           timeout_graceful_shutdown=3))
    then = []

    def end(what=None) -> None:
        then.append(what)
        server.should_exit = True
        app.state.close_panels()

    news = app.state.updates
    app.state.end = lambda: end(lambda: None)  # the setup asks for this: it needs no other setup
    app.state.move.hand_over = end
    news.repair = lambda: end(repair)
    news.hand_over = lambda setup, reopen: end(lambda: updates.run_setup(setup, reopen))
    if not quiet:
        threading.Thread(target=when_up, args=(server, url, args.app), daemon=True).start()
    no_icon = lambda: None  # noqa: E731
    if args.app and not args.no_browser:
        threading.Thread(target=end_alone, args=(server, lambda: startup.on() or app.state.in_use()), daemon=True).start()
        if startup.possible():
            no_icon = tray.start(lambda: show(url, True), end)
    server.run()
    no_icon()
    # closed, so nobody waits for it now; with a scan in the middle this process may still need its files for a while
    if not any(then) and news.ready and config.load_profile().auto_update and not app.state.worker.busy():
        try:
            setup = news.begin()
            then = [lambda: updates.run_setup(setup, "")]
        except (OSError, updates.UpdateError):
            logging.exception("the update was not installed")
    if then and then[0]:
        app.state.store.close()  # the next ClipChaser may have to delete it
        unclaim()
        then[0]()


if __name__ == "__main__":
    main()
