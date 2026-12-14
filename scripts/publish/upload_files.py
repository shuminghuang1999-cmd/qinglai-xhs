"""Fill a Windows file dialog with a list of files and confirm it.

Usage: python upload_files.py <folder> [timeout_seconds]

Finds the top-level "#32770" dialog titled 打开/Open, writes every *.png
in <folder> into the filename edit as quoted paths, then clicks 打开.
"""
import ctypes
import os
import sys
import time
from ctypes import wintypes

u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

WM_SETTEXT = 0x000C
WM_GETTEXT = 0x000D
BM_CLICK = 0x00F5


def find_dialog(timeout=20.0):
    end = time.time() + timeout
    while time.time() < end:
        hits = []

        def cb(hwnd, _):
            if not u.IsWindowVisible(hwnd):
                return True
            cls = ctypes.create_unicode_buffer(256)
            u.GetClassNameW(hwnd, cls, 256)
            if cls.value != "#32770":
                return True
            n = u.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(hwnd, buf, n + 1)
            if "打开" in buf.value or "Open" in buf.value:
                hits.append(hwnd)
            return True

        u.EnumWindows(CB(cb), 0)
        if hits:
            return hits[0]
        time.sleep(0.4)
    return None


def children(hwnd):
    rows = []

    def cb(h, _):
        cls = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(h, cls, 256)
        rows.append((h, cls.value, u.GetDlgCtrlID(h)))
        return True

    u.EnumChildWindows(hwnd, CB(cb), 0)
    return rows


def main():
    folder = sys.argv[1]
    timeout = float(sys.argv[2]) if len(sys.argv) > 2 else 20.0
    dlg = find_dialog(timeout)
    if not dlg:
        print("NO_DIALOG")
        return 1

    rows = children(dlg)
    edit = next((h for h, c, i in rows if c == "Edit" and i == 1148), None)
    if edit is None:
        edit = next((h for h, c, i in rows if c == "Edit"), None)
    btn = next((h for h, c, i in rows if c == "Button" and i == 1), None)
    if edit is None or btn is None:
        print("NO_CONTROL", [(c, i) for _, c, i in rows][:20])
        return 1

    files = sorted(f for f in os.listdir(folder) if f.lower().endswith(".png"))
    sep = chr(92)
    folder = folder.replace("/", sep).rstrip(sep)
    quoted = " ".join(chr(34) + folder + sep + f + chr(34) for f in files)
    u.SendMessageW(edit, WM_SETTEXT, 0, ctypes.c_wchar_p(quoted))
    time.sleep(0.3)

    back = ctypes.create_unicode_buffer(8192)
    u.SendMessageW(edit, WM_GETTEXT, 8192, back)
    print("COUNT", len(files))
    print("READ", back.value[:160])

    u.SendMessageW(btn, BM_CLICK, 0, 0)
    time.sleep(1.2)
    print("DIALOG_ALIVE", bool(u.IsWindow(dlg)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
