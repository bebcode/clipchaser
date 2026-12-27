"""Windows opens ClipChaser with the computer, without a window, when the streamer said yes. The uninstaller takes it back."""

import sys
from pathlib import Path

from . import config

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
SWITCH = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"  # the one in the Task Manager
NAME = "ClipChaser"


def possible() -> bool:
    return sys.platform == "win32" and not config.STORE  # Windows ignores what a package writes to the registry


def on() -> bool:
    if not possible():
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            winreg.QueryValueEx(key, NAME)
    except OSError:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SWITCH) as key:
            return not winreg.QueryValueEx(key, NAME)[0][0] & 1  # odd: switched off there
    except (OSError, IndexError, TypeError):
        return True


def switch(on: bool) -> None:
    import winreg

    def forget(path: str) -> None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, NAME)
        except FileNotFoundError:
            pass

    forget(SWITCH)
    if not on:
        return forget(RUN)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        program = Path(sys.executable).with_name("pythonw.exe")
        winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, f'"{program}" -m clipchaser --app --background')
