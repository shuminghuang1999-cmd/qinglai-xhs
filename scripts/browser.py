"""跨平台找 Chromium 内核浏览器与中文字体。

出图（export_images.py）与版式校验（audit.py）都依赖一个能跑 `--headless=new` 的
Chromium 内核浏览器（Edge / Chrome / Chromium / Brave）。Windows 上默认用 Edge，
macOS / Linux 自动探测，找不到时用环境变量 XHS_BROWSER 指定可执行文件路径。

用法：
    from browser import find_browser, find_font
    edge = find_browser()      # 找不到返回 None
    font = find_font()         # 找不到返回 None
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

# 按优先级排列；%PROGRAMFILES% 等环境变量在 Windows 上展开
_WIN_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
    r"C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe",
]

_MAC_CANDIDATES = [
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
]

_LINUX_CANDIDATES = [
    "/usr/bin/microsoft-edge",
    "/usr/bin/microsoft-edge-stable",
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/usr/bin/brave-browser",
    "/snap/bin/chromium",
]

# PATH 里的命令名（Linux / macOS 常见）
_PATH_NAMES = [
    "microsoft-edge", "microsoft-edge-stable", "google-chrome", "google-chrome-stable",
    "chromium", "chromium-browser", "brave-browser", "chrome", "msedge",
]

# 中文字体：总览图/封面看板用，找不到就退到 PIL 默认字体
_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
]


def find_browser():
    """返回可用的 Chromium 内核浏览器路径（str），找不到返回 None。"""
    env = os.environ.get("XHS_BROWSER")
    if env and Path(env).exists():
        return env

    if sys.platform.startswith("win"):
        candidates = _WIN_CANDIDATES
    elif sys.platform == "darwin":
        candidates = _MAC_CANDIDATES
    else:
        candidates = _LINUX_CANDIDATES

    for c in candidates:
        if Path(c).exists():
            return c

    for name in _PATH_NAMES:
        hit = shutil.which(name)
        if hit:
            return hit
    return None


def find_font():
    """返回可用的中文字体路径（str），找不到返回 None。"""
    env = os.environ.get("XHS_FONT")
    if env and Path(env).exists():
        return env
    for c in _FONT_CANDIDATES:
        if Path(c).exists():
            return c
    return None


def browser_hint():
    return (
        "找不到 Chromium 内核浏览器。请任选其一：\n"
        "  1) 安装 Edge / Chrome / Chromium / Brave\n"
        "  2) 用环境变量指定路径：export XHS_BROWSER=/path/to/chrome\n"
        "Windows 默认找 Edge，macOS / Linux 会自动探测常见安装位置与 PATH。"
    )
