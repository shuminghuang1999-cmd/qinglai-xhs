"""Drive the Windows file dialog with the keyboard only.

Usage: python autofill.py <folder>

1. find the visible dialog titled 打开
2. force it foreground
3. type the folder path (ASCII only) into the filename box
4. Enter to enter the folder, Ctrl+A to select every file, Enter to open
"""
import ctypes
import sys
import time
from ctypes import wintypes

u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
VK_RETURN = 0x0D
VK_CONTROL = 0x11
VK_A = 0x41


def find_dialog(timeout=15.0):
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
            if "\u6253\u5f00" in buf.value:
                hits.append(hwnd)
            return True

        u.EnumWindows(CB(cb), 0)
        if hits:
            return hits[-1]
        time.sleep(0.4)
    return None


def force_foreground(hwnd):
    fg = u.GetForegroundWindow()
    cur = ctypes.windll.kernel32.GetCurrentThreadId()
    t_fg = u.GetWindowThreadProcessId(fg, None)
    t_me = u.GetWindowThreadProcessId(hwnd, None)
    u.AttachThreadInput(cur, t_fg, True)
    u.AttachThreadInput(cur, t_me, True)
    u.BringWindowToTop(hwnd)
    u.SetForegroundWindow(hwnd)
    u.SetFocus(hwnd)
    u.AttachThreadInput(cur, t_me, False)
    u.AttachThreadInput(cur, t_fg, False)
    time.sleep(0.3)


def tap(vk, shift=False):
    if shift:
        u.keybd_event(0x10, 0, 0, 0)
    u.keybd_event(vk, 0, 0, 0)
    u.keybd_event(vk, 0, 2, 0)
    if shift:
        u.keybd_event(0x10, 0, 2, 0)
    time.sleep(0.03)


def type_text(text):
    for ch in text:
        res = u.VkKeyScanW(ord(ch))
        vk = res & 0xFF
        shift = bool((res >> 8) & 0x01)
        tap(vk, shift)


def main():
    folder = sys.argv[1]
    dlg = find_dialog()
    if not dlg:
        print("NO_DIALOG")
        return 1
    force_foreground(dlg)

    type_text(folder)
    time.sleep(0.5)
    tap(VK_RETURN)
    time.sleep(1.5)

    if not u.IsWindow(dlg):
        print("CLOSED_AFTER_PATH")
        return 0

    # now inside the folder: select all files and confirm
    u.keybd_event(VK_CONTROL, 0, 0, 0)
    tap(VK_A)
    u.keybd_event(VK_CONTROL, 0, 2, 0)
    time.sleep(0.5)
    tap(VK_RETURN)
    time.sleep(2.5)
    print("ALIVE", bool(u.IsWindow(dlg)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
