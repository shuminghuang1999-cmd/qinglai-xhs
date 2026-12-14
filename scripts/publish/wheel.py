import ctypes
import sys
import time
from ctypes import wintypes

u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)


class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long),
                ('r', ctypes.c_long), ('b', ctypes.c_long)]


found = []


def cb(h, _):
    if not u.IsWindowVisible(h):
        return True
    ln = u.GetWindowTextLengthW(h)
    if ln == 0:
        return True
    b = ctypes.create_unicode_buffer(ln + 1)
    u.GetWindowTextW(h, b, ln + 1)
    if 'Edge' in b.value or 'Chrome' in b.value:
        found.append((h, b.value))
    return True


u.EnumWindows(CB(cb), 0)
target = None
for h, t in found:
    if 'Edge' in t:
        target = h
        break
if target is None and found:
    target = found[0][0]
if target is None:
    print('NO WINDOW')
    sys.exit(1)

r = R()
u.GetWindowRect(target, ctypes.byref(r))
u.SetForegroundWindow(target)
time.sleep(0.2)

lx = float(sys.argv[1])
ly = float(sys.argv[2])
times = int(sys.argv[3]) if len(sys.argv) > 3 else 3

# assume browser chrome ~90px physical at top
px = int(r.l + lx)
py = int(r.t + 90 + ly)
u.SetCursorPos(px, py)
time.sleep(0.15)
for _ in range(times):
    u.mouse_event(0x0800, 0, 0, -120, 0)
    time.sleep(0.12)
print('wheel', px, py, times)
