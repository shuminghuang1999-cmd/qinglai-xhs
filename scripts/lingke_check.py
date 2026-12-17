# -*- coding: utf-8 -*-
"""零克查词（lingkechaci.com）发布前检测。

用法：
    python scripts/lingke_check.py --login          # 首次：打开浏览器登录一次，状态保存在本机 profile
    python scripts/lingke_check.py --posts 03       # 检查 posts.json 第 3 篇（标题 + 正文 + 标签）
    python scripts/lingke_check.py --all            # 检查 posts.json 全部
    python scripts/lingke_check.py --file 文案.txt   # 检查一个纯文本文件（标题与正文用空行分开）
    python scripts/lingke_check.py --text "标题\n正文"  # 直接检查一段文案
可选：--headed 显示浏览器窗口（首次调 DOM 时用）；--timeout 45 等待秒数。

设计：不依赖第三方库，用系统 Chromium/Edge 的 DevTools 协议驱动真实页面。
第一次需要登录（手机号/邮箱验证），之后用同一个 profile 自动带着登录态检测。
结果截图与文本存到 reports/lingke/ 下，发笔记前留档。
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import socket
import struct
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(os.environ.get("XHS_ROOT", Path(__file__).resolve().parents[1])).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
from browser import find_browser, browser_hint  # noqa: E402

SITE = "https://www.lingkechaci.com/review"
PROFILE = Path(os.environ.get("XHS_LINGKE_PROFILE", Path.home() / ".workbuddy" / "lingke_profile"))
REPORT_DIR = ROOT / "reports" / "lingke"


# --------------------------------------------------------------------------- CDP over stdlib websocket
class WS:
    """最小 websocket 客户端（仅用于本机 CDP，text frame + ping/pong）。"""

    def __init__(self, url: str, timeout: float = 60):
        u = urllib.parse.urlparse(url)
        self.sock = socket.create_connection((u.hostname, u.port), timeout=timeout)
        self.sock.settimeout(timeout)
        path = u.path + (("?" + u.query) if u.query else "")
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            f"GET {path} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("CDP websocket handshake failed")
            buf += chunk
        head, self.buf = buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise ConnectionError("CDP websocket upgrade rejected: " + head.decode("latin1", "ignore")[:120])
        self._frag = []

    def _raw(self, opcode: int, payload: bytes):
        mask = os.urandom(4)
        head = bytearray([0x80 | opcode])
        n = len(payload)
        if n < 126:
            head.append(0x80 | n)
        elif n < 65536:
            head.append(0x80 | 126)
            head += struct.pack(">H", n)
        else:
            head.append(0x80 | 127)
            head += struct.pack(">Q", n)
        head += mask
        self.sock.sendall(bytes(head) + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))

    def send(self, text: str):
        self._raw(0x1, text.encode("utf-8"))

    def _read(self, n: int) -> bytes:
        while len(self.buf) < n:
            chunk = self.sock.recv(max(4096, n - len(self.buf)))
            if not chunk:
                raise EOFError("CDP connection closed")
            self.buf += chunk
        data, self.buf = self.buf[:n], self.buf[n:]
        return data

    def recv(self) -> str:
        assembled = b""
        while True:
            b1, b2 = self._read(2)
            fin, opcode, masked, ln = bool(b1 & 0x80), b1 & 0x0F, bool(b2 & 0x80), b2 & 0x7F
            if ln == 126:
                ln = struct.unpack(">H", self._read(2))[0]
            elif ln == 127:
                ln = struct.unpack(">Q", self._read(8))[0]
            mask = self._read(4) if masked else None
            payload = self._read(ln)
            if mask:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x9:  # ping
                self._raw(0xA, payload)
                continue
            if opcode == 0xA:
                continue
            if opcode == 0x8:
                raise EOFError("CDP websocket closed by browser")
            if opcode in (0x1, 0x2, 0x0):
                assembled += payload
                if fin:
                    return assembled.decode("utf-8", "replace")

    def close(self):
        try:
            self._raw(0x8, b"")
        except Exception:
            pass
        try:
            self.sock.close()
        except Exception:
            pass


class CDP:
    def __init__(self, ws: WS):
        self.ws = ws
        self.next_id = 0

    def call(self, method: str, params: dict | None = None, timeout: float = 60) -> dict:
        self.next_id += 1
        mid = self.next_id
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        end = time.time() + timeout
        while time.time() < end:
            try:
                msg = json.loads(self.ws.recv())
            except socket.timeout:
                break
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(msg["error"].get("message", str(msg["error"])))
                return msg.get("result", {})
        raise TimeoutError(f"CDP timeout: {method}")

    def eval(self, expr: str, timeout: float = 60):
        r = self.call("Runtime.evaluate", {
            "expression": expr, "awaitPromise": True,
            "returnByValue": True, "userGesture": True,
        }, timeout=timeout)
        if "exceptionDetails" in r:
            raise RuntimeError("JS error: " + json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300])
        return r.get("result", {}).get("value")


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def wait_target(port: int, timeout: float = 30) -> dict:
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=3) as r:
                items = json.loads(r.read().decode("utf-8"))
            for it in items:
                if it.get("type") == "page" and it.get("webSocketDebuggerUrl"):
                    if "lingkechaci" in (it.get("url") or "") or it.get("title", ""):
                        return it
            last = items
        except Exception as exc:  # browser still starting
            last = exc
        time.sleep(0.4)
    raise TimeoutError(f"浏览器调试端口未就绪：{last}")


def launch(port: int, headed: bool = False) -> subprocess.Popen:
    edge = find_browser()
    if not edge:
        raise SystemExit(browser_hint())
    PROFILE.mkdir(parents=True, exist_ok=True)
    args = [
        str(edge), f"--remote-debugging-port={port}", f"--user-data-dir={PROFILE}",
        "--no-first-run", "--no-default-browser-check", "--disable-features=msEdgeFirstRunExperience",
        "--disable-background-networking", "--disable-sync",
    ]
    if not headed:
        args += ["--headless=new", "--disable-gpu", "--window-size=1440,1080"]
    args.append(SITE)
    return subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def connect(port: int) -> tuple[subprocess.Popen, CDP, WS]:
    proc = launch(port, headed=False)
    target = wait_target(port)
    ws = WS(target["webSocketDebuggerUrl"])
    cdp = CDP(ws)
    cdp.call("Runtime.enable")
    cdp.call("Page.enable")
    # 等编辑器出现
    end = time.time() + 30
    while time.time() < end:
        try:
            if cdp.eval("!!document.querySelector('textarea')"):
                break
        except Exception:
            pass
        time.sleep(0.5)
    time.sleep(1.0)
    return proc, cdp, ws


SET_JS = """
(function(){
  var el = document.querySelector('textarea');
  if(!el) return 'no-textarea';
  try{ el.removeAttribute('readonly'); }catch(e){}
  var d = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value');
  d.set.call(el, %s);
  el.dispatchEvent(new Event('input', {bubbles:true}));
  el.dispatchEvent(new Event('change', {bubbles:true}));
  el.focus();
  return el.value.length;
})()
"""

CLICK_JS = """
(function(){
  var btn = Array.prototype.slice.call(document.querySelectorAll('button')).filter(function(b){
    return (b.innerText||'').replace(/\\s/g,'').indexOf('立即检测') >= 0;
  })[0];
  if(!btn) return 'no-button';
  if(btn.disabled) return 'disabled';
  btn.click();
  return 'clicked';
})()
"""

STATUS_JS = """
(function(){
  var txt = document.body.innerText || '';
  var busy = /正在查词|正在检查|正在准备/.test(txt);
  var loginNeed = /邮箱登录|手机号登录|扫码登录|验证码登录|请输入邮箱地址|微信扫码/.test(txt)
      || (document.querySelector('[role="dialog"]') && /登录/.test(document.querySelector('[role="dialog"]').innerText || ''));
  if(loginNeed && !busy) return JSON.stringify({state:'login'});
  var placeholder = txt.indexOf('检测结果将在这里显示') >= 0;
  var nodes = Array.prototype.slice.call(document.querySelectorAll('[class*="review-result"]'))
      .map(function(e){ return (e.innerText||'').trim(); })
      .filter(function(t){
        return t.length > 20 && t.indexOf('检测结果将在这里显示') < 0
            && /违禁词|敏感词|未发现|未命中|未检出|全文/.test(t);
      });
  if(nodes.length && !busy){
    nodes.sort(function(a,b){ return b.length - a.length; });
    return JSON.stringify({state:'done', text:nodes[0]});
  }
  if(!placeholder && !busy && /违禁词|敏感词|未发现|未命中|未检出/.test(txt)){
    return JSON.stringify({state:'done', text:txt});
  }
  return JSON.stringify({state:'waiting', busy:busy});
})()
"""


def wait_result(cdp: CDP, timeout: float = 45) -> dict:
    end = time.time() + timeout
    last = {"state": "waiting"}
    while time.time() < end:
        try:
            raw = cdp.eval(STATUS_JS)
            last = json.loads(raw) if isinstance(raw, str) else {"state": "waiting"}
            if last.get("state") != "waiting":
                return last
        except Exception:
            pass
        time.sleep(1.0)
    return last


def screenshot(cdp: CDP, path: Path):
    r = cdp.call("Page.captureScreenshot", {"format": "png"})
    path.write_bytes(base64.b64decode(r.get("data", "")))


def run_check(cdp: CDP, name: str, content: str, timeout: float = 45) -> dict:
    ok = cdp.eval(SET_JS % json.dumps(content, ensure_ascii=False))
    if ok == "no-textarea":
        return {"name": name, "status": "error", "message": "页面上没找到输入框，零克查词可能改版了"}
    time.sleep(0.6)
    click = cdp.eval(CLICK_JS)
    if click == "disabled":
        # 等一拍再试一次（Vue 状态同步）
        time.sleep(1.2)
        click = cdp.eval(CLICK_JS)
    if click == "no-button":
        return {"name": name, "status": "error", "message": "没找到「立即检测」按钮"}
    if click == "disabled":
        return {"name": name, "status": "login_required",
                "message": "「立即检测」不可用，通常是没有登录。请先运行：python scripts/lingke_check.py --login"}
    res = wait_result(cdp, timeout)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)[:40]
    if res.get("state") == "done":
        text = res.get("text", "")
        (REPORT_DIR / f"{stamp}_{safe}.txt").write_text(text, encoding="utf-8")
        try:
            screenshot(cdp, REPORT_DIR / f"{stamp}_{safe}.png")
        except Exception:
            pass
        return {"name": name, "status": "done", "result": text, "report": f"{stamp}_{safe}"}
    if res.get("state") == "login":
        return {"name": name, "status": "login_required",
                "message": "当前未登录零克查词。请先运行：python scripts/lingke_check.py --login"}
    # 超时：留一张图帮排查
    try:
        screenshot(cdp, REPORT_DIR / f"{stamp}_{safe}_timeout.png")
    except Exception:
        pass
    return {"name": name, "status": "timeout", "message": f"等了 {timeout:.0f} 秒没出结果；可加 --headed 看一眼页面"}


def post_text(post: dict) -> str:
    cap = post.get("caption") or []
    if isinstance(cap, list):
        body = "\n\n".join(str(x) for x in cap)
    else:
        body = str(cap)
    tags = " ".join(post.get("tags") or [])
    return f"{post.get('title', '')}\n\n{body}\n\n{tags}".strip()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="零克查词发布前检测（小红书文案）")
    ap.add_argument("--login", action="store_true", help="打开浏览器登录零克查词（只需一次）")
    ap.add_argument("--posts", nargs="*", help="检查 posts.json 指定篇号，如 03 07；留空配合 --all")
    ap.add_argument("--all", action="store_true", help="检查 posts.json 全部篇目")
    ap.add_argument("--file", help="检查文本文件")
    ap.add_argument("--text", help="直接传入一段文案")
    ap.add_argument("--headed", action="store_true", help="显示浏览器窗口")
    ap.add_argument("--timeout", type=float, default=45, help="单篇等待检测结果秒数")
    args = ap.parse_args(argv)

    if args.login:
        port = free_port()
        print(f"正在打开零克查词登录页（profile: {PROFILE}）…")
        print("在打开的浏览器里完成登录；登录成功后关闭浏览器窗口，脚本会自动继续。")
        proc = launch(port, headed=True)
        try:
            proc.wait()
        except KeyboardInterrupt:
            proc.terminate()
        print("登录窗口已关闭。现在可以跑：python scripts/lingke_check.py --posts 03")
        return 0

    items: list[tuple[str, str]] = []
    if args.all:
        posts = json.loads((ROOT / "posts.json").read_text(encoding="utf-8"))
        for p in posts:
            items.append((f"{int(p.get('no', 0)):02d}_{p.get('title', '')[:16]}", post_text(p)))
    elif args.posts:
        posts = json.loads((ROOT / "posts.json").read_text(encoding="utf-8"))
        by_no = {int(p.get("no", 0)): p for p in posts}
        for n in args.posts:
            try:
                no = int(str(n).lstrip("0") or "0")
            except ValueError:
                print(f"篇号不对：{n}")
                return 2
            if no not in by_no:
                print(f"posts.json 里没有第 {n} 篇")
                return 2
            p = by_no[no]
            items.append((f"{no:02d}_{p.get('title', '')[:16]}", post_text(p)))
    elif args.file:
        fp = Path(args.file)
        if not fp.exists():
            print(f"文件不存在：{fp}")
            return 2
        items.append((fp.stem, fp.read_text(encoding="utf-8")))
    elif args.text:
        items.append(("text", args.text))
    else:
        ap.print_help()
        print("\n首次使用先跑：python scripts/lingke_check.py --login")
        return 0

    if not PROFILE.exists():
        print("还没登录过零克查词。先运行：python scripts/lingke_check.py --login")
        return 2

    port = free_port()
    proc = None
    ws = None
    results = []
    try:
        if args.headed:
            proc = launch(port, headed=True)
            target = wait_target(port)
            ws = WS(target["webSocketDebuggerUrl"])
            cdp = CDP(ws)
            cdp.call("Runtime.enable")
            cdp.call("Page.enable")
            end = time.time() + 30
            while time.time() < end:
                try:
                    if cdp.eval("!!document.querySelector('textarea')"):
                        break
                except Exception:
                    pass
                time.sleep(0.5)
        else:
            proc, cdp, ws = connect(port)
        for name, content in items:
            if len(content) > 1500:
                print(f"[提示] {name} 文案 {len(content)} 字，标准查词上限 1500 字，网站会截断或拒绝")
            r = run_check(cdp, name, content, timeout=args.timeout)
            results.append(r)
            icon = {"done": "OK", "login_required": "LOGIN", "timeout": "TIMEOUT"}.get(r["status"], "ERR")
            print(f"\n===== [{icon}] {name} =====")
            if r["status"] == "done":
                out = r.get("result", "")
                print(out[:1600] + ("\n…（已截断，完整结果见报告文件）" if len(out) > 1600 else ""))
                print(f"报告：reports/lingke/{r['report']}.txt / .png")
            else:
                print(r.get("message", ""))
            time.sleep(1.2)
    finally:
        if ws:
            ws.close()
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except Exception:
                proc.kill()

    done = sum(1 for r in results if r["status"] == "done")
    login_req = sum(1 for r in results if r["status"] == "login_required")
    bad = len(results) - done
    print(f"\n零克查词：完成 {done}/{len(results)} 篇" + (f"，{bad} 篇未完成" if bad else ""))
    if login_req:
        print("有检测未登录：先运行 python scripts/lingke_check.py --login 登录一次后再跑。")
        return 3
    return 0 if done == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
