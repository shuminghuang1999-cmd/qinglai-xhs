import ctypes
from ctypes import wintypes

u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

found = []


def cb(h, _):
    if not u.IsWindowVisible(h):
        return True
    ln = u.GetWindowTextLengthW(h)
    if ln == 0:
        return True
    b = ctypes.create_unicode_buffer(ln + 1)
    u.GetWindowTextW(h, b, ln + 1)
    t = b.value
    if "小红书" in t or "Microsoft Edge" in t or "Edge" in t:
        found.append((h, t))
    return True


u.EnumWindows(CB(cb), 0)
for h, t in found:
    print(h, repr(t))

if found:
    h = found[0][0]
    u.ShowWindow(h, 3)
    u.SetForegroundWindow(h)
    class R(ctypes.Structure):
        _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
    r = R()
    u.GetWindowRect(h, ctypes.byref(r))
    print("RECT", r.l, r.t, r.r, r.b)
