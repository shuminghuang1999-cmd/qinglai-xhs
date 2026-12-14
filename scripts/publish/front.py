"""强制前置指定窗口（AttachThreadInput 法）。用法: python front.py <hwnd>"""
import ctypes, sys, time
from ctypes import wintypes
u = ctypes.windll.user32
k = ctypes.windll.kernel32

hwnd = int(sys.argv[1])
if u.IsIconic(hwnd):
    u.ShowWindow(hwnd, 9)
time.sleep(0.2)
fg = u.GetForegroundWindow()
tid_fg = u.GetWindowThreadProcessId(fg, None)
tid_me = k.GetCurrentThreadId()
tid_tg = u.GetWindowThreadProcessId(hwnd, None)
attached = []
try:
    if tid_fg and tid_fg != tid_me:
        attached.append(tid_fg); u.AttachThreadInput(tid_me, tid_fg, True)
    if tid_tg and tid_tg != tid_me:
        attached.append(tid_tg); u.AttachThreadInput(tid_me, tid_tg, True)
    u.BringWindowToTop(hwnd)
    u.SetForegroundWindow(hwnd)
    u.SetActiveWindow(hwnd)
    u.SetFocus(hwnd)
finally:
    for t in attached:
        u.AttachThreadInput(tid_me, t, False)
time.sleep(0.6)
print("FRONT_OK", u.GetForegroundWindow() == hwnd)
