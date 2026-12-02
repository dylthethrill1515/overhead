#!/usr/bin/env python3
"""Wi-Fi safety net (runs as root).

If the Pi can't join any saved Wi-Fi for 5 minutes (after trying each saved network itself),
it starts a hotspot called "Overhead-Setup". Every 5 minutes it turns the hotspot off and tries
the saved networks again, so a router restart overnight fixes itself.
Join it from a phone, open http://10.42.0.1, type the home Wi-Fi name and password, and it connects.
While the hotspot is on, the board's clock screen shows these instructions.
"""
import html
import http.server
import os
import pathlib
import subprocess
import threading
import time
import urllib.parse

SSID, PASSWORD = "Overhead-Setup", "overhead"
STATE = pathlib.Path(os.environ.get("OVERHEAD_STATE", "/home/pi/.overhead"))
NOTICE = STATE / "wifi-setup.txt"
WAIT_BOOT, WAIT_OFFLINE, RETRY_EVERY = 120, 300, 300


def run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def active() -> list[str]:
    out = run("nmcli", "-t", "-f", "NAME,TYPE", "connection", "show", "--active").stdout
    return [line.rsplit(":", 1)[0] for line in out.splitlines() if line.endswith(":802-11-wireless")]


def online() -> bool:
    """Joined a real Wi-Fi network (not our own hotspot)."""
    return any(name != SSID for name in active())


def saved() -> list[str]:
    """Saved Wi-Fi networks (not our own hotspot)."""
    out = run("nmcli", "-t", "-f", "NAME,TYPE", "connection", "show").stdout
    return [line.rsplit(":", 1)[0] for line in out.splitlines()
            if line.endswith(":802-11-wireless") and line.rsplit(":", 1)[0] != SSID]


def try_saved() -> bool:
    """Ask NetworkManager to join each saved network now (it gives up on its own after a few failures)."""
    run("nmcli", "connection", "down", SSID)
    run("nmcli", "device", "wifi", "rescan")
    time.sleep(5)
    for name in saved():
        run("nmcli", "connection", "modify", name, "connection.autoconnect-retries", "0")  # keep trying forever
        run("nmcli", "--wait", "45", "connection", "up", name)
        if online():
            return True
    return online()


def set_notice(text: str) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    if text:
        NOTICE.write_text(text)
    elif NOTICE.exists():
        NOTICE.unlink()
    user = os.environ.get("OVERHEAD_USER")
    if user:
        run("chown", "-R", f"{user}:{user}", str(STATE))


PAGE = """<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>Overhead Wi-Fi</title><body style="font-family:-apple-system,sans-serif;background:#000;color:#fff;padding:24px">
<h2>Overhead · Wi-Fi setup</h2>{msg}<form method=post>
<p>Wi-Fi name<br><input name=ssid style="font-size:18px;width:100%" value="{ssid}"></p>
<p>Password<br><input name=psk type=password style="font-size:18px;width:100%"></p>
<p><button style="font-size:18px;padding:10px 20px">Connect</button></p></form>"""


class Handler(http.server.BaseHTTPRequestHandler):
    result = ""

    def _page(self, msg="", ssid=""):
        body = PAGE.format(msg=msg, ssid=html.escape(ssid)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._page()

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        form = urllib.parse.parse_qs(self.rfile.read(n).decode())
        ssid, psk = form.get("ssid", [""])[0].strip(), form.get("psk", [""])[0]
        if not ssid:
            return self._page("<p style=color:#FF453A>Enter the Wi-Fi name.</p>")
        self._page(f"<p>Connecting to <b>{html.escape(ssid)}</b>… the hotspot will turn off. "
                   "If it comes back in 2 minutes, the name or password was wrong.</p>", ssid)
        threading.Thread(target=connect, args=(ssid, psk), daemon=True).start()

    def log_message(self, *a):
        pass


def connect(ssid: str, psk: str) -> None:
    time.sleep(2)
    run("nmcli", "connection", "down", SSID)
    run("nmcli", "connection", "delete", ssid)
    r = run("nmcli", "connection", "add", "type", "wifi", "con-name", ssid, "ifname", "wlan0", "ssid", ssid,
            "wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", psk, "connection.autoconnect", "yes")
    if r.returncode == 0:
        run("nmcli", "connection", "up", ssid)


def hotspot() -> None:
    run("nmcli", "connection", "delete", SSID)
    run("nmcli", "device", "wifi", "hotspot", "ifname", "wlan0", "con-name", SSID, "ssid", SSID, "password", PASSWORD)
    set_notice(f"Wi-Fi setup · join {SSID} · password {PASSWORD}")


def main() -> None:
    server = http.server.ThreadingHTTPServer(("0.0.0.0", 80), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    set_notice("")
    time.sleep(WAIT_BOOT)
    offline_since = None
    while True:
        if online():
            offline_since = None
            set_notice("")
        else:
            offline_since = offline_since or time.time()
            hotspot_active = SSID in active()
            if not hotspot_active and time.time() - offline_since > WAIT_OFFLINE:
                if not try_saved():
                    hotspot()
                offline_since = time.time()
            elif hotspot_active and time.time() - offline_since > RETRY_EVERY:
                # every few minutes, turn the hotspot off and try the saved networks again
                set_notice("")
                if not try_saved():
                    hotspot()
                offline_since = time.time()
        time.sleep(15)

if __name__ == "__main__":
    main()
