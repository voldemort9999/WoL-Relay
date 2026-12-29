"""A pretend relay board, PC and message service, so the client can be tried without hardware.

    python simulator/simulator.py              # terminal 1
    python client/pc_control.py                # terminal 2, with the settings printed by terminal 1

It speaks the protocol in docs/PROTOCOL.md on 127.0.0.1 only. Nothing real is switched
on or off. This is a test double written for this repository. It is not the board firmware.
"""
import argparse
import hashlib
import hmac
import json
import os
import secrets
import socket
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_AGE = 120            # seconds a signed command stays valid
OFF = ("shutdown", "hibernate", "sleep")


class World:
    """The PC, the board, and the message service in one object."""

    def __init__(self, boot_s=3.0, off_s=1.5, pc="off"):
        self.key = secrets.token_hex(32)
        self.topic, self.reply_topic = "sim-cmd-" + secrets.token_hex(6), "sim-reply-" + secrets.token_hex(6)
        self.boot_s, self.off_s = boot_s, off_s
        self.pc, self.last, self.event = pc, "-", "-|waiting"
        self.seen, self.replies, self.cond = {}, [], threading.Condition()

    # ---- protocol ----
    def sign(self, text):
        return text + "|" + hmac.new(self.key.encode(), text.encode(), hashlib.sha256).hexdigest()

    def verify(self, line, receiver):
        """Return (cmd, route, nonce) for a genuine, fresh command, else None."""
        f = line.strip().split("|")
        if len(f) != 6 or f[0] != "v1" or not hmac.compare_digest(self.sign("|".join(f[:5])), line.strip()):
            return None
        if not f[3].isdigit() or abs(time.time() - int(f[3])) > MAX_AGE:
            return None
        return f[1], f[2], f[4]

    def reply(self, who, nonce, text):
        return self.sign(f"r1|{who}|{nonce}|{text}")

    # ---- behaviour ----
    def handle(self, line, receiver):
        """Run a command once per receiver. A repeated nonce gets the first answer again."""
        c = self.verify(line, receiver)
        if not c:
            return None
        cmd, route, nonce = c
        with self.cond:
            if (receiver, nonce) in self.seen:
                return self.seen[receiver, nonce]
            text = self._pc(cmd) if receiver == "pc" else self._board(cmd, route, nonce)
            out = self.reply(receiver, nonce, text) if text else None
            self.seen[receiver, nonce] = out
        return out

    def _pc(self, cmd):
        if self.pc != "on" or cmd == "wake":
            return None
        if cmd == "status":
            return "ok up=60 net=up"
        self._later(cmd)
        return "ok " + cmd

    def _board(self, cmd, route, nonce):
        if cmd == "status":
            return f"pc={self.pc} last={self.last}" + (" agent=[up=60 net=up]" if self.pc == "on" else "")
        self.event = nonce + "|waiting"
        if cmd == "wake":
            if self.pc == "on":
                return "ok wake sent, PC port already looks on (cable)"
            self._later("wake", nonce)
            return "ok wake sent (" + {"auto": "cable + wifi"}.get(route, route) + ")"
        if self.pc != "on":
            return "ok nothing to do, PC is already off or asleep"
        self._later(cmd, nonce)
        return "ok " + cmd

    def _later(self, cmd, nonce=None):
        """Finish the state change after a delay. Only the board reports the outcome."""
        def work():
            wait = self.boot_s if cmd in ("wake", "restart") else self.off_s
            time.sleep(wait)
            with self.cond:
                self.pc = "off" if cmd in OFF else "on"
                if cmd in OFF:
                    self.last = cmd
                if nonce:
                    text = f"done {cmd}, " + (f"PC off after {wait:.0f} s" if cmd in OFF else f"Windows ready after {wait:.0f} s")
                    self.event = f"{nonce}|{text}"
                    self._post(self.reply("esp", nonce, text))
        threading.Thread(target=work, daemon=True).start()

    def _post(self, line):
        self.replies.append((time.time(), line))
        self.cond.notify_all()

    def publish(self, line):
        """A command arriving over the internet reaches the board and, if awake, the PC."""
        for who in ("pc", "esp"):
            out = self.handle(line, who)
            if out:
                with self.cond:
                    self._post(out)


def make_handler(world):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, body, code=200):
            data = body.encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            line = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("ascii", "replace")
            if self.path == "/cmd":
                out = world.handle(line, "esp")
                self._send(out or "rejected", 200 if out else 403)
            elif self.path == "/" + world.topic:
                self._send("{}")
                world.publish(line)
            else:
                self._send("not found", 404)

        def do_GET(self):
            if self.path == "/event":
                return self._send(world.event)
            if not self.path.startswith(f"/{world.reply_topic}/raw"):
                return self._send("not found", 404)
            since = float(self.path.partition("since=")[2] or 0)
            self.send_response(200)
            self.end_headers()
            i = 0
            try:
                while True:
                    with world.cond:
                        if i >= len(world.replies):
                            world.cond.wait(5)
                        new, i = world.replies[i:], len(world.replies)
                    for t, line in new:
                        if t >= since:
                            self.wfile.write(line.encode() + b"\n")
                    self.wfile.write(b"" if new else b"\n")
                    self.wfile.flush()
            except OSError:
                pass
    return Handler


def start(world, port=0):
    """Start everything on loopback. Returns the client settings to use."""
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(world))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind(("127.0.0.1", 0))

    def pc_agent():
        while True:
            try:
                data, addr = udp.recvfrom(512)
                out = world.handle(data.decode("ascii", "replace"), "pc")
                if out:
                    udp.sendto(out.encode(), addr)
            except ConnectionError:
                continue
            except OSError:
                return
    threading.Thread(target=pc_agent, daemon=True).start()
    host = f"127.0.0.1:{srv.server_port}"
    return {"key": world.key, "ntfy_server": "http://" + host, "topic": world.topic, "reply_topic": world.reply_topic,
            "token": "", "boards": [host], "pc_ip": "127.0.0.1", "udp_port": udp.getsockname()[1]}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--boot", type=float, default=3.0, help="seconds the pretend PC needs to start")
    p.add_argument("--off", type=float, default=1.5, help="seconds the pretend PC needs to turn off")
    a = p.parse_args()
    w = World(a.boot, a.off)
    path = os.path.join(tempfile.gettempdir(), "wol-relay-sim.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(start(w), f, indent=2)
    print("Simulator running. The pretend PC is OFF.\nIn a second terminal:\n")
    print(f'  PowerShell:  $env:WOL_RELAY_CONFIG="{path}"; python client/pc_control.py')
    print(f'  bash:        WOL_RELAY_CONFIG="{path}" python client/pc_control.py\n\nCtrl+C to stop.')
    shown = None
    try:
        while True:
            if w.pc != shown:
                shown = w.pc
                print(time.strftime("%H:%M:%S"), "pretend PC is", shown.upper(), flush=True)
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
