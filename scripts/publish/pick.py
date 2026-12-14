"""Reliable file-dialog filler: focus the filename box with real clicks,
paste quoted paths from clipboard, verify, then press Enter.

Usage: python pick.py <folder> [timeout]
"""
import ctypes
import os
import sys
import time
from ctypes import wintypes

u = ctypes.windll.user32
k = ctypes.windll.kernel32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
WM_SETTEXT = 0x000C
WM_GETTEXT = 0x000D
CF_UNICODETEXT = 13


class RECT(ctypes.Structure):
    _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long),
                ("r", ctypes.c_long), ("b", ctypes.c_long)]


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
            return hits[-1]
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


k32 = ctypes.windll.kernel32
k32.GlobalAlloc.restype = ctypes.c_void_p
k32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
k32.GlobalLock.restype = ctypes.c_void_p
k32.GlobalLock.argtypes = [ctypes.c_void_p]
k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
u.SetClipboardData.restype = ctypes.c_void_p
u.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]


def set_clip(text):
    for _ in range(10):
        if u.OpenClipboard(None):
            break
        time.sleep(0.2)
    u.EmptyClipboard()
    size = (len(text) + 1) * 2
    h = k32.GlobalAlloc(0x0042, size)
    p = k32.GlobalLock(h)
    buf = ctypes.create_unicode_buffer(text, len(text) + 1)
    ctypes.memmove(p, ctypes.cast(buf, ctypes.c_void_p), size)
    k32.GlobalUnlock(h)
    u.SetClipboardData(CF_UNICODETEXT, h)
    u.CloseClipboard()


def key(vk, down=True):
    u.keybd_event(vk, 0, 0 if down else 2, 0)


def combo(keys):
    for vk in keys:
        key(vk, True)
    for vk in reversed(keys):
        key(vk, False)
    time.sleep(0.2)


def main():
    folder = sys.argv[1]
    timeout = float(sys.argv[2]) if len(sys.argv) > 2 else 20.0
    dlg = find_dialog(timeout)
    if not dlg:
        print("NO_DIALOG")
        return 1

    u.SetForegroundWindow(dlg)
    time.sleep(0.4)

    rows = children(dlg)
    edit = next((h for h, c, i in rows if c == "Edit" and i == 1148), None)
    if edit is None:
        edit = next((h for h, c, i in rows if c == "Edit"), None)
    if edit is None:
        print("NO_EDIT")
        return 1

    r = RECT()
    u.GetWindowRect(edit, ctypes.byref(r))
    cx, cy = (r.l + r.r) // 2, (r.t + r.b) // 2
    print("EDIT_RECT", r.l, r.t, r.r, r.b)

    set_clip("")
    u.SetCursorPos(cx, cy)
    time.sleep(0.15)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.25)

    files = sorted(f for f in os.listdir(folder) if f.lower().endswith(".png"))
    sep = chr(92)
    folder = folder.replace("/", sep).rstrip(sep)
    quoted = " ".join(chr(34) + folder + sep + f + chr(34) for f in files)
    set_clip(quoted)
    print("COUNT", len(files))

    combo([0x11, 0x41])
    key(0x2E, True)
    key(0x2E, False)
    combo([0x11, 0x56])
    time.sleep(0.5)

    back = ctypes.create_unicode_buffer(20000)
    u.SendMessageW(edit, WM_GETTEXT, 20000, back)
    got = back.value
    print("READ", got[:120])
    if not got.strip():
        print("PASTE_FAILED")
        return 2

    key(0x0D, True)
    key(0x0D, False)
    time.sleep(1.6)
    print("DIALOG_ALIVE", bool(u.IsWindow(dlg)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
