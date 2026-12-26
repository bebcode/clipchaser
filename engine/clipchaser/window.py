"""The panel in a window of its own on Windows. The title bar is part of the page (web/src/components/window-bar.tsx).

A program of its own, so that closing the window does not stop a scan. Where Windows cannot show it, Edge or Chrome does.
"""

import ctypes
import json
import sys
from ctypes import wintypes

from . import config
from .notify import APP

MARK = "ClipChaser window"  # a property on our window, to find it again
BACKGROUND = "#0c0c0c"  # --background in index.css, until the page is there

user32 = ctypes.WinDLL("user32") if sys.platform == "win32" else None


def find() -> wintypes.HWND | None:
    """Our window, when it is open."""
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def look(hwnd, _):
        if user32.GetPropW(wintypes.HWND(hwnd), MARK):
            found.append(wintypes.HWND(hwnd))
        return not found

    user32.EnumWindows(look, 0)
    return found[0] if found else None


def raise_open() -> bool:
    """Brings the window that is already open to the front."""
    window = find()
    if window:
        if user32.IsIconic(window):
            user32.ShowWindow(window, 9)  # SW_RESTORE
        user32.SetForegroundWindow(window)
    return bool(window)


def own_title_bar(hwnd: int):
    """Gives the page the place of the title bar. The frame stays, and with it resizing, snapping and the shadow."""
    comctl32 = ctypes.WinDLL("comctl32")
    result, pointer = ctypes.c_ssize_t, ctypes.c_size_t
    comctl32.DefSubclassProc.argtypes = [wintypes.HWND, wintypes.UINT, pointer, result]
    comctl32.DefSubclassProc.restype = result

    @ctypes.WINFUNCTYPE(result, wintypes.HWND, wintypes.UINT, pointer, result, pointer, pointer)
    def proc(hwnd, message, wparam, lparam, _id, _data):
        if message == 0x83 and wparam:  # WM_NCCALCSIZE
            area = ctypes.cast(lparam, ctypes.POINTER(wintypes.RECT)).contents
            top = area.top
            comctl32.DefSubclassProc(hwnd, message, wparam, lparam)
            if user32.IsZoomed(hwnd):  # a maximized window reaches over the edge of the screen by its frame
                dpi = user32.GetDpiForWindow(hwnd)
                top += user32.GetSystemMetricsForDpi(33, dpi) + user32.GetSystemMetricsForDpi(92, dpi)
            area.top = top
            return 0
        if message == 0x47 and not user32.IsZoomed(hwnd):  # WM_WINDOWPOSCHANGED
            before, after = wintypes.RECT(), wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(before))
            answer = comctl32.DefSubclassProc(hwnd, message, wparam, lparam)
            user32.GetWindowRect(hwnd, ctypes.byref(after))
            if after.bottom > before.bottom and after.top == before.top and not user32.IsIconic(hwnd):
                # back from maximized, Windows Forms adds the title bar that it thinks is there
                user32.SetWindowPos(hwnd, None, 0, 0, before.right - before.left, before.bottom - before.top, 0x16)
            return answer
        return comctl32.DefSubclassProc(hwnd, message, wparam, lparam)

    comctl32.SetWindowSubclass.argtypes = [wintypes.HWND, type(proc), pointer, pointer]
    comctl32.SetWindowSubclass(hwnd, proc, 1, 0)
    user32.SetWindowPos(wintypes.HWND(hwnd), None, 0, 0, 0, 0, 0x37)  # only: the frame has changed
    return proc  # Windows calls it: the caller keeps it alive


def main(url: str) -> None:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP)  # its own place in the taskbar, not Python's
    if raise_open():
        return
    import webview
    from webview.platforms import winforms

    if not winforms.is_chromium:
        sys.exit("WebView2 is missing")

    class Page(winforms.Chromium.EdgeChrome):
        def on_webview_ready(self, sender, args):
            if args.IsSuccess:
                sender.CoreWebView2.Settings.IsNonClientRegionSupportEnabled = True  # app-region: drag
            super().on_webview_ready(sender, args)
            if args.IsSuccess:
                settings = sender.CoreWebView2.Settings
                settings.AreDefaultContextMenusEnabled = True  # paste a link with the right button
                settings.AreBrowserAcceleratorKeysEnabled = True
                sender.CoreWebView2.DocumentTitleChanged += self.on_title
                sender.CoreWebView2.ContainsFullScreenElementChanged += lambda *_: self.form.toggle_fullscreen()

        def on_title(self, sender, _):
            self.form.Text = sender.DocumentTitle  # how far a scan is, in the taskbar

        def on_script_notify(self, _, args):
            """The buttons of the page. Nothing else is taken from it."""
            hwnd = wintypes.HWND(self.form.Handle.ToInt64())
            word = json.loads(args.WebMessageAsJson)
            if word == "minimize":
                user32.ShowWindow(hwnd, 6)
            elif word == "maximize":
                user32.ShowWindow(hwnd, 9 if user32.IsZoomed(hwnd) else 3)
            elif word == "close":
                self.form.Close()
            elif word == "resize":  # the upper edge lies under the page
                user32.ReleaseCapture()
                user32.SendMessageW(hwnd, 0xA1, 12, 0)  # WM_NCLBUTTONDOWN, HTTOP

    class Form(winforms.BrowserView.BrowserForm):
        def __init__(self, window, cache):
            super().__init__(window, cache)
            hwnd = self.Handle.ToInt64()
            user32.SetPropW(wintypes.HWND(hwnd), MARK, wintypes.HANDLE(1))
            self.title_bar = own_title_bar(hwnd)

    winforms.Chromium.EdgeChrome = Page
    winforms.BrowserView.BrowserForm = Form
    webview.settings["ALLOW_DOWNLOADS"] = True
    area = winforms.WinForms.Screen.PrimaryScreen.WorkingArea
    scale = user32.GetDpiForSystem() / 96
    size = min(1320, int(area.Width / scale * 0.95)), min(900, int(area.Height / scale * 0.95))
    webview.create_window("ClipChaser", url, width=size[0], height=size[1], min_size=(480, 560), shadow=False,
                          background_color=BACKGROUND)
    webview.start(gui="edgechromium", private_mode=False, storage_path=str(config.DATA / "window"),
                  icon=str(config.ASSETS / "clipchaser.ico"))


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except (Exception, SystemExit) as e:  # no WebView2 or no .NET
        print("The own window did not open:", repr(e), file=sys.stderr)
        from .__main__ import show_in_browser

        show_in_browser(sys.argv[1])
