"""A Windows notification when a scan has ended, also when the window is closed. Only after the streamer said yes."""

import os
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from . import config
from .media import NO_WINDOW

APP = f"{config.STORE}!ClipChaser" if config.STORE else "BEBCODE.ClipChaser"
TEXTS = {
    "tr": {"done": "{n} an bulundu", "none": "Klip olacak bir an bulunamadı", "failed": "Tarama tamamlanamadı"},
    "en": {"done": "Moments found: {n}", "none": "No moments found for a clip", "failed": "The scan could not be finished"},
}
# the text comes from the environment, never from the command: titles are written by strangers
SHOW = """
$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$null = [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime]
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml($env:CLIPCHASER_TOAST)
$toast = New-Object Windows.UI.Notifications.ToastNotification $xml
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($env:CLIPCHASER_APP).Show($toast)
"""


def possible() -> bool:
    return sys.platform == "win32"


def message(language: str, state: str, clips: int, title: str) -> str:
    text = TEXTS[language][state if clips or state == "failed" else "none"].format(n=clips)
    return ('<toast activationType="protocol" launch="clipchaser:"><visual><binding template="ToastGeneric">'
            f"<text>{escape(text)}</text><text>{escape(title)}</text></binding></visual></toast>")


def _register() -> None:
    """Gives the notification our name and icon, and opens ClipChaser when it is clicked. The uninstaller removes both."""
    import winreg

    def put(key: str, **values: str) -> None:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{key}") as k:
            for name, value in values.items():
                winreg.SetValueEx(k, name.replace("_", " ").strip(), 0, winreg.REG_SZ, value)

    put(rf"AppUserModelId\{APP}", DisplayName="ClipChaser", IconUri=str(config.ASSETS / "icon.png"))
    put("clipchaser", _="URL:ClipChaser", URL_Protocol="")
    # nothing of the address is passed on, so a website can at most open the window
    put(r"clipchaser\shell\open\command", _=f'"{Path(sys.executable).with_name("pythonw.exe")}" -m clipchaser --app')


def scan_ended(state: str, clips: int, title: str) -> None:
    language = config.load_profile().notify
    if not language or not possible():
        return
    if not config.STORE:  # its manifest has all of that
        _register()
    subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", SHOW], creationflags=NO_WINDOW,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     env={**os.environ, "CLIPCHASER_TOAST": message(language, state, clips, title), "CLIPCHASER_APP": APP})
