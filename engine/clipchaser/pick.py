"""Asks for a folder in the window of the system. A program of its own: Tk wants the first thread."""

import sys
import tkinter
from tkinter import filedialog

if sys.platform == "win32":
    import ctypes

    ctypes.windll.shcore.SetProcessDpiAwareness(1)

if __name__ == "__main__":
    root = tkinter.Tk()
    root.withdraw()
    root.attributes("-topmost", True)  # in front of our own window
    sys.stdout.buffer.write((filedialog.askdirectory(parent=root, mustexist=True) or "").encode())
