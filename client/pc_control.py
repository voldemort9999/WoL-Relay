"""Turn a PC on and off from anywhere, through the WoL-Relay board.

Interactive menu:   python pc_control.py
One-shot command:   python pc_control.py status
                    python pc_control.py wake --route cable
                    python pc_control.py shutdown --yes

Standard library only. Settings come from config.json next to this file (copy
config.example.json), or from the path in the WOL_RELAY_CONFIG variable.
The wire format is described in docs/PROTOCOL.md.
"""
import argparse
import datetime
import hashlib
import hmac
import json
import os
import queue
import secrets
import socket
import sys
import threading
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.environ.get("WOL_RELAY_CONFIG", os.path.join(HERE, "config.json"))
LOG_FILE = os.path.join(HERE, "pc_control.log")
NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))
OFF = {"shutdown": "SHUTDOWN", "restart": "RESTART", "hibernate": "HIBERNATE", "sleep": "SLEEP"}
CFG = {}


def load_config(path=CONFIG_FILE):
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except FileNotFoundError:
        sys.exit(f"No settings file at {path}\nCopy config.example.json to config.json and fill it in.")
    if "REPLACE_WITH" in json.dumps(cfg):
        sys.exit(f"{path} still has placeholder values. Fill in your own key and topics.")
    CFG.clear()
    CFG.update(cfg)


def say(text):
    line = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S  ") + text
    print("  " + line, flush=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sign(text):
    return text + "|" + hmac.new(CFG["key"].encode(), text.encode(), hashlib.sha256).hexdigest()


def open_reply(line, nonce):
    """Return (who, text) if the line is a genuine reply to this nonce, else None."""
    line = line.strip()
    f = line.split("|")
    if len(f) != 5 or f[0] != "r1" or f[2] != nonce:
        return None
    return (f[1], f[3]) if hmac.compare_digest(sign("|".join(f[:4])), line) else None


class Command:
    """One command, sent over every selected path at once. Replies arrive in self.q."""

    def __init__(self, cmd, route="auto", net=True, lan=True):
        self.cmd, self.nonce, self.t0 = cmd, secrets.token_hex(8), time.time()
        self.line = sign(f"v1|{cmd}|{route}|{int(self.t0)}|{self.nonce}")
        self.q, self.stop = queue.Queue(), False
        self.net_sent = self.board = None      # None = not known yet, False = failed
        jobs = []
        if net:
            jobs += [self._listen, self._publish]
        if lan:
            jobs += [self._board]
            if route == "auto" and cmd != "wake":
                jobs += [self._direct]
        for job in jobs:
            threading.Thread(target=job, daemon=True).start()

    def _got(self, path, line):
        r = open_reply(line, self.nonce)
        if r:
            self.q.put((path, r[0], r[1], time.time() - self.t0))

    def _req(self, topic, data=None):
        r = urllib.request.Request(f"{CFG['ntfy_server']}/{topic}", data=data)
        if CFG.get("token"):
            r.add_header("Authorization", "Bearer " + CFG["token"])
        return r

    def _publish(self):
        r = self._req(CFG["topic"], self.line.encode())
        r.add_header("Cache", "no")
        try:
            urllib.request.urlopen(r, timeout=15).close()
            self.net_sent = True
        except OSError as e:
            self.net_sent = False
            self.q.put(("internet", "laptop", f"err could not reach the internet ({e})", time.time() - self.t0))

    def _listen(self):
        while not self.stop and time.time() - self.t0 < 200:
            try:
                url = f"{CFG['reply_topic']}/raw?since={int(self.t0) - 2}"
                with urllib.request.urlopen(self._req(url), timeout=60) as r:
                    for raw in r:
                        if self.stop:
                            return
                        self._got("internet", raw.decode("ascii", "replace"))
            except OSError:
                time.sleep(2)

    def _board(self):
        for host in CFG["boards"]:
            try:
                r = urllib.request.Request(f"http://{host}/cmd", data=self.line.encode(),
                                           headers={"Content-Type": "text/plain"})
                with NO_PROXY.open(r, timeout=12) as resp:
                    self.board = host
                    self._got("Wi-Fi", resp.read().decode("ascii", "replace"))
            except (OSError, ValueError):
                continue
            if self.cmd != "status":
                self._watch_event(host)
            return
        self.board = False

    def _watch_event(self, host):
        while not self.stop and time.time() - self.t0 < 200:
            time.sleep(1)
            try:
                with NO_PROXY.open(f"http://{host}/event", timeout=5) as r:
                    n, _, text = r.read().decode("ascii", "replace").partition("|")
            except (OSError, ValueError):
                continue
            if n == self.nonce and text != "waiting":
                self.q.put(("Wi-Fi", "esp", text, time.time() - self.t0))
                return

    def _direct(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.5)
            for _ in range(6):
                try:
                    s.sendto(self.line.encode(), (CFG["pc_ip"], CFG["udp_port"]))
                    self._got("Wi-Fi", s.recv(512).decode("ascii", "replace"))
                    return
                except OSError:
                    time.sleep(0.1)


def fields(text):
    """'pc=on last=wake agent=[up=60]' -> {'pc': 'on', 'last': 'wake', 'pc_up': '60'}"""
    head, _, agent = text.partition("agent=[")
    out = {}
    for prefix, part in (("", head), ("pc_", agent.rstrip("]"))):
        for item in part.split():
            k, _, v = item.partition("=")
            out[prefix + k] = v
    return out


def status(net=True, lan=True):
    """Return (state, explanation).

    State is 'on', 'off', 'silent', 'nopower', 'unreachable' or 'offline'.
    """
    c = Command("status", net=net, lan=lan)
    end, esp, pc = time.time() + 12, None, None
    while time.time() < end and not esp:
        try:
            _, who, text, _ = c.q.get(timeout=0.3)
        except queue.Empty:
            if c.net_sent is False and c.board is False:
                break
            continue
        if who == "esp":
            esp = text
        elif who == "pc":
            pc = text
            end = min(end, time.time() + 5)      # give the board a little longer
    c.stop = True
    if esp and esp.startswith("err"):
        return "silent", esp
    if esp:
        f = fields(esp)
        state = f.get("pc", "silent")
        up = f" (up {int(f['pc_up']) // 60} min)" if f.get("pc_up", "").isdigit() else ""
        no_net = ". The PC has no internet, the board will use the cable" if f.get("pc_net") == "down" else ""
        return state, {
            "on": f"PC is ON and Windows is running{up}{no_net}",
            "off": "PC is OFF (shut down, asleep or hibernating). Last off command: " + f.get("last", "-"),
            "silent": "PC is ON but Windows is not answering (still booting, or stuck)",
            "nopower": "PC network port is dead: no mains power, or the cable is out",
        }.get(state, esp)
    if pc:
        return "on", "PC is ON. The relay board is not answering"
    if c.net_sent is False:
        return "offline", "This laptop has no internet, and the board is not on this Wi-Fi"
    return "unreachable", "NOT REACHABLE: mains power or internet may be down at the relay"


def run(cmd, route="auto", net=True, lan=True, limit=200):
    say(f"{cmd.upper()} sent (route: {route}, internet {'yes' if net else 'no'}, Wi-Fi {'yes' if lan else 'no'})")
    c = Command(cmd, route, net, lan)
    accepted, final, end = False, None, time.time() + 15
    while time.time() < end:
        try:
            path, who, text, dt = c.q.get(timeout=0.3)
        except queue.Empty:
            continue
        name = {"pc": "PC", "esp": "Board"}.get(who, who)
        say(f"   {dt:5.1f}s  {path} -> {name}: {text}")
        if text.startswith("ok") and not accepted:
            accepted = True
            end = time.time() + (5 if "nothing to do" in text or "looks on" in text else limit)
        if text.startswith(("done", "fail")):
            final = text
            break
    c.stop = True
    if final:
        say("RESULT: " + ("DONE, " if final.startswith("done") else "FAILED, ") + final[5:])
    elif not accepted:
        say("RESULT: no reply on any path. " + status(net, lan)[1])
    return final


def ask_off(cmd, **kw):
    print(f"\n  {OFF[cmd]}: every app is closed by force, unsaved work is lost.")
    if input("  Sure? Type y and press Enter: ").strip().lower() == "y":
        run(cmd, **kw)
    else:
        print("  Cancelled")


ROUTES = {
    "1": ("Internet -> PC (without the board)", dict(route="net", lan=False)),
    "2": ("Internet -> Board -> Ethernet cable -> PC", dict(route="cable", lan=False)),
    "3": ("Wi-Fi -> Board -> Ethernet cable -> PC (no internet needed)", dict(route="cable", net=False)),
    "4": ("Internet -> Board -> Wi-Fi -> PC", dict(route="wifi", lan=False)),
}


def test_menu():
    print("\n  --- TEST ONE ROUTE ---")
    for k, (name, _) in ROUTES.items():
        print(f"  {k} = {name}")
    r = ROUTES.get(input("  Route: ").strip())
    if not r:
        return
    print("  1 = Wake   2 = Shutdown   3 = Restart   4 = Hibernate   5 = Sleep")
    cmd = {"1": "wake", "2": "shutdown", "3": "restart", "4": "hibernate", "5": "sleep"}.get(input("  Command: ").strip())
    if cmd == "wake":
        if r[1]["route"] == "net":
            print("  A PC that is off cannot hear the internet. Pick a route through the board.")
        else:
            run("wake", **r[1])
    elif cmd:
        ask_off(cmd, **r[1])


def menu():
    while True:
        print("\n============ PC CONTROL ============")
        print("  1 = WAKE")
        print("  2 = SHUTDOWN   (S5)")
        print("  3 = HIBERNATE  (S4)")
        print("  4 = SLEEP      (S3)")
        print("  5 = RESTART")
        print("  6 = Is the PC on or off?")
        print("  7 = Test one route at a time")
        print("  0 = Exit")
        try:
            ch = input("Type a number and press Enter: ").strip()
            if ch == "0":
                return
            if ch == "1":
                run("wake")
            elif ch in ("2", "3", "4", "5"):
                ask_off({"2": "shutdown", "3": "hibernate", "4": "sleep", "5": "restart"}[ch])
            elif ch == "6":
                say("STATUS: " + status()[1])
            elif ch == "7":
                test_menu()
            else:
                print("  Pick a number from 0 to 7")
        except (EOFError, KeyboardInterrupt):
            return


def main():
    p = argparse.ArgumentParser(description="Control a PC through the WoL-Relay board.")
    p.add_argument("command", nargs="?", choices=["status", "wake", *OFF], help="leave out for the menu")
    p.add_argument("--route", choices=["auto", "net", "cable", "wifi"], default="auto")
    p.add_argument("--no-internet", action="store_true", help="use the local network only")
    p.add_argument("--no-lan", action="store_true", help="use the internet only")
    p.add_argument("--yes", action="store_true", help="do not ask before turning the PC off")
    a = p.parse_args()
    load_config()
    if not a.command:
        return menu()
    kw = dict(net=not a.no_internet, lan=not a.no_lan)
    if a.command == "status":
        state, text = status(**kw)
        say("STATUS: " + text)
        return 0 if state in ("on", "off") else 1
    if a.command in OFF and not a.yes:
        return ask_off(a.command, route=a.route, **kw)
    return 0 if (run(a.command, a.route, **kw) or "").startswith("done") else 1


if __name__ == "__main__":
    sys.exit(main())
