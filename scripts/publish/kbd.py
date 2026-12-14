"""系统级键盘/鼠标操作：python kbd.py key ctrl+t | click x y"""
import ctypes, sys, time
u = ctypes.windll.user32

VK = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "enter": 0x0D, "tab": 0x09,
      "esc": 0x1B, "home": 0x24, "end": 0x23, "a": 0x41, "c": 0x43, "v": 0x56,
      "t": 0x54, "l": 0x4C, "delete": 0x2E, "pagedown": 0x22, "pageup": 0x21,
      "space": 0x20, "backspace": 0x08, "f5": 0x74, "0": 0x30,
      "1": 0x31, "2": 0x32, "3": 0x33, "9": 0x39, "n": 0x4E, "w": 0x57,
      "r": 0x52, "d": 0x44, "e": 0x45, "s": 0x53, "x": 0x58}


def tap(vk):
    u.keybd_event(vk, 0, 0, 0)
    time.sleep(0.04)
    u.keybd_event(vk, 0, 2, 0)
    time.sleep(0.06)


def combo(spec):
    vks = [VK[k.strip().lower()] for k in spec.split("+") if k.strip()]
    for vk in vks:
        u.keybd_event(vk, 0, 0, 0)
        time.sleep(0.04)
    for vk in reversed(vks):
        u.keybd_event(vk, 0, 2, 0)
        time.sleep(0.04)


cmd = sys.argv[1]
if cmd == "key":
    spec = sys.argv[2]
    if "+" in spec:
        combo(spec)
    else:
        tap(VK[spec.lower()])
    print("key", spec)
elif cmd == "click":
    x, y = int(sys.argv[2]), int(sys.argv[3])
    u.SetCursorPos(x, y)
    time.sleep(0.25)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.12)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    print("clicked", x, y)
