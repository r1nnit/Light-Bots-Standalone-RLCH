"""Light Bots Standalone (r1nnit) - the relay: a thin, fast pass-through between RLBot and one bot.

    python light_bots_lite.py <settings.json>

RLBotServer starts this in the bot's place (light_bots_hook.py points the bot's run_command at it). It starts the
bot's own run_command, from the bot's own folder, pointed at this instead of the server, and passes everything
through. The bot, its strength and everything it sends are untouched. On the way to the bot two things are thinned
out, so a slow PC doesn't fall behind:

  - ball predictions (RLBot sends one of about 120 KB up to 120 times a second to every bot that asks): only
    `predictions` a second go on, the newest each time;
  - when the bot is still busy with an earlier game state, the states that came in meanwhile are not queued up:
    it is sent the newest one only, so it always acts on the game as it is now.

Every other message goes on whole and in order. RLBot's own queue to this process is read as fast as it comes, so
it never fills up ("outbound message queue is full"). Nothing here parses a message more than it must: a message's
type is read from its first bytes; each type is checked against the RLBot library once.

Counts go to the log the settings name: per minute when anything was thinned, and a summary at the end.
(Same relay as the RLC Hub Addon Manager version of Light Bots.)
"""

import json
import os
import socket
import subprocess
import sys
import threading
import time

try:
    import rlbot.flat as flat
except Exception:                       # no library: everything is passed on as it came
    flat = None


def say(msg):
    print(f"[light-bots] {msg}", flush=True)


def read_exact(sock, n):
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return None
        buf += chunk
    return bytes(buf)


def union_type(body):
    """The type byte of a CorePacket's message, read from the flatbuffer itself (no unpacking): the root table,
    its vtable, and the first field (the union's type). None if it can't be read."""
    try:
        if len(body) < 8:
            return None
        table = int.from_bytes(body[0:4], "little")
        vtable = table - int.from_bytes(body[table:table + 4], "little", signed=True)
        vt_size = int.from_bytes(body[vtable:vtable + 2], "little")
        if vt_size < 6:
            return 0
        off = int.from_bytes(body[vtable + 4:vtable + 6], "little")
        return body[table + off] if off else 0
    except (IndexError, ValueError):
        return None


class Kinds:
    """Which type byte is a GamePacket and which a BallPrediction, learnt from the first message of each type
    (unpacked once with the RLBot library). Anything not known is 'other' and is passed on untouched."""

    def __init__(self):
        self.known = {}

    def of(self, body):
        t = union_type(body)
        if t is None or flat is None:
            return "other"
        k = self.known.get(t)
        if k is None:
            try:
                msg = flat.CorePacket.unpack(body).message
                k = ("packet" if isinstance(msg, flat.GamePacket)
                     else "prediction" if isinstance(msg, flat.BallPrediction) else "other")
            except Exception:
                k = "other"
            self.known[t] = k
        return k


class Link:
    """One connection from the bot, and its own connection on to the server."""

    def __init__(self, bot, server, cfg, log, label):
        self.bot, self.server = bot, server
        self.log, self.label = log, label
        rate = float(cfg.get("predictions") or 0)
        self.pred_gap = 1.0 / rate if rate > 0 else 0.0
        self.kinds = Kinds()
        self.cv = threading.Condition()
        self.queue = []                  # [kind, bytes] in order; at most one unsent packet and one prediction
        self.closed = False
        self.last_pred = 0.0
        self.n = {"packets": 0, "packets skipped": 0, "predictions": 0, "predictions sent": 0}
        self.minute = dict(self.n)
        self.minute_at = time.monotonic()
        for s in (bot, server):
            try:
                s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError:
                pass
        for fn in (self.upstream, self.reader, self.writer):
            threading.Thread(target=fn, daemon=True).start()

    def close(self):
        with self.cv:
            if self.closed:
                return
            self.closed = True
            self.cv.notify_all()
        for s in (self.bot, self.server):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            s.close()

    def upstream(self):
        """Bot -> server: byte for byte."""
        try:
            while True:
                data = self.bot.recv(65536)
                if not data:
                    break
                self.server.sendall(data)
        except OSError:
            pass
        self.close()

    def put(self, kind, frame):
        with self.cv:
            if kind == "packet":
                self.n["packets"] += 1
                for e in self.queue:
                    if e[0] == "packet":         # the bot hasn't had the last one yet: this replaces it
                        e[1] = frame
                        self.n["packets skipped"] += 1
                        break
                else:
                    self.queue.append(["packet", frame])
            elif kind == "prediction":
                self.n["predictions"] += 1
                now = time.monotonic()
                waiting = next((e for e in self.queue if e[0] == "prediction"), None)
                if waiting is not None:
                    waiting[1] = frame           # newer one in the same place
                elif now - self.last_pred >= self.pred_gap:
                    self.last_pred = now
                    self.queue.append(["prediction", frame])
            else:
                self.queue.append(["other", frame])
            self.cv.notify()

    def reader(self):
        """Server -> here: as fast as it comes, so RLBot's queue never fills."""
        try:
            while True:
                head = read_exact(self.server, 2)
                if head is None:
                    break
                body = read_exact(self.server, int.from_bytes(head, "big"))
                if body is None:
                    break
                try:
                    kind = self.kinds.of(body)
                except Exception:
                    kind = "other"
                self.put(kind, head + body)
                self.tally()
        except OSError:
            pass
        self.close()

    def writer(self):
        """Here -> bot: as fast as the bot takes it, newest state first."""
        try:
            while True:
                with self.cv:
                    while not self.queue and not self.closed:
                        self.cv.wait()
                    if self.closed:
                        break
                    kind, frame = self.queue.pop(0)
                    if kind == "prediction":
                        self.n["predictions sent"] += 1
                self.bot.sendall(frame)
        except OSError:
            pass
        self.close()

    def tally(self):
        now = time.monotonic()
        if now - self.minute_at < 60:
            return
        with self.cv:
            d = {k: self.n[k] - self.minute[k] for k in self.n}
            self.minute, self.minute_at = dict(self.n), now
        if d["packets skipped"]:
            self.log(f"{self.label}: behind for {d['packets skipped']} of {d['packets']} game states in the last "
                     f"minute (sent the newest instead)")

    def summary(self):
        n = self.n
        part = f"{n['packets skipped']} of {n['packets']} game states skipped as stale"
        if n["predictions"]:
            part += f", {n['predictions sent']} of {n['predictions']} ball predictions sent"
        return part


def kill_tree(proc):
    try:
        import psutil
        for child in psutil.Process(proc.pid).children(recursive=True):
            try:
                child.kill()
            except psutil.Error:
                pass
    except Exception:
        pass
    try:
        proc.kill()
    except OSError:
        pass


def make_log(path):
    lock = threading.Lock()

    def log(line):
        say(line)
        if not path:
            return
        with lock:
            try:
                with open(path, "a", encoding="utf-8") as f:
                    f.write(time.strftime("%H:%M:%S ") + line + "\n")
            except OSError:
                pass
    return log


def main():
    cfg = json.loads(open(sys.argv[1], encoding="utf-8").read())
    log = make_log(cfg.get("log"))
    label = cfg.get("label") or "bot"
    server = (os.environ.get("RLBOT_SERVER_IP", "127.0.0.1"),
              int(os.environ.get("RLBOT_SERVER_PORT", "23234")))
    listener = socket.create_server(("127.0.0.1", 0))
    listener.settimeout(0.5)
    port = listener.getsockname()[1]
    env = dict(os.environ, RLBOT_SERVER_IP="127.0.0.1", RLBOT_SERVER_PORT=str(port))
    say(f"{label}: ball predictions {cfg.get('predictions') or 'all'} a second; port {port} -> server {server[1]}")
    child = subprocess.Popen(cfg["cmd"], cwd=cfg["cwd"], env=env, shell=True)
    links = []
    logged = False
    try:
        while child.poll() is None:
            try:
                bot, _ = listener.accept()
            except socket.timeout:
                if links and all(l.closed for l in links):
                    # Written now: the launcher often ends this process (and the bot) soon after the game ends.
                    for l in links:
                        log(f"{label}: game over - {l.summary()}")
                    logged = True
                    time.sleep(2.0)
                    break
                continue
            links.append(Link(bot, socket.create_connection(server), cfg, log, label))
    finally:
        exit_status = child.poll()
        if exit_status is None:
            kill_tree(child)
        for l in links:
            l.close()
        listener.close()
        if not logged:
            for l in links:
                log(f"{label}: game over - {l.summary()}")
    if not links and exit_status is not None:
        say(f"Bot process exited before connecting (exit status 0x{exit_status & 0xFFFFFFFF:08X}).")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
