import argparse
import logging
import sys
import threading
import urllib.request
import webbrowser

from . import config


def running(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/api/health", timeout=1) as answer:
            return b"ytdlp" in answer.read()
    except OSError:
        return False


def main() -> None:
    ap = argparse.ArgumentParser(prog="clipchaser", description="Turn Kick and Twitch streams into vertical clips.")
    ap.add_argument("--port", type=int, default=4747)
    ap.add_argument("--no-browser", action="store_true", help="do not open the panel")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("faster_whisper").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    url = f"http://localhost:{args.port}"
    if running(url):  # started twice: show the one that is already open
        print(f"ClipChaser is already open: {url}")
        if not args.no_browser:
            webbrowser.open(url)
        return
    if not config.WEB.exists():
        sys.exit("The panel is not built. Download a release, or run `pnpm install && pnpm build` in web/.")
    if sys.platform == "win32":  # tells the installer that ClipChaser is open; Windows drops it when we end
        import ctypes

        ctypes.windll.kernel32.CreateMutexW(None, False, "ClipChaser")
    import uvicorn

    from .api import create_app

    print(f"ClipChaser: {url}")
    if not args.no_browser:
        threading.Timer(1.5, webbrowser.open, (url,)).start()
    uvicorn.run(create_app(), host="127.0.0.1", port=args.port, log_level="warning", timeout_graceful_shutdown=3)


if __name__ == "__main__":
    main()
