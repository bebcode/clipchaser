"""The icon next to the clock. While ClipChaser starts with the computer it stays open without a window: this shows it."""

import ctypes
import logging
import threading
from collections.abc import Callable

from . import config, startup

TEXTS = {"tr": ("ClipChaser'ı aç", "Kapat"), "en": ("Open ClipChaser", "Quit")}


def _texts() -> tuple[str, str]:
    turkish = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x1F
    return TEXTS["tr" if turkish else "en"]


def _show(open: Callable[[], None], quit: Callable[[], None], ending: threading.Event) -> None:
    import clr

    clr.AddReference("System.Windows.Forms")
    clr.AddReference("System.Drawing")
    from System.Drawing import Icon
    from System.Windows.Forms import Application, ContextMenuStrip, NotifyIcon, Timer

    icon, menu, timer = NotifyIcon(), ContextMenuStrip(), Timer()
    icon.Icon = Icon(str(config.ASSETS / "clipchaser.ico"))
    icon.Text = "ClipChaser"
    for text, action in zip(_texts(), (open, quit), strict=True):
        menu.Items.Add(text).Click += lambda *_, action=action: action()
    icon.ContextMenuStrip = menu
    icon.DoubleClick += lambda *_: open()

    def look(*_):
        if ending.is_set():
            icon.Visible = False  # or it stays there until the mouse moves over it
            Application.ExitThread()
        else:
            icon.Visible = startup.on()

    timer.Interval = 1000
    timer.Tick += look
    timer.Start()
    look()
    Application.Run()


def start(open: Callable[[], None], quit: Callable[[], None]) -> Callable[[], None]:
    """Returns what takes the icon away."""
    ending = threading.Event()

    def run():
        try:
            _show(open, quit, ending)
        except Exception:  # without the icon everything else still works
            logging.getLogger("clipchaser").exception("no icon next to the clock")

    thread = threading.Thread(target=run, daemon=True, name="clipchaser-tray")
    thread.start()

    def end():
        ending.set()
        thread.join(3)

    return end
