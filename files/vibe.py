#!/usr/bin/env python3
"""Waybar-Modul: zeigt zwei Clawds, wenn du und dein Bro gleichzeitig vibet.

Gesendet wird nur eine anonyme ID, ein Zeitstempel und "an/aus", signiert mit
dem Raum-Code. Empfangenes wird nur geprueft, nie angezeigt oder ausgefuehrt.
"""
import fcntl
import hashlib
import hmac
import json
import os
import re
import select
import sys
import time
import urllib.request
from pathlib import Path

SERVER = "https://ntfy.sh"
ROOM = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "claude-vibe-bro/room"
RUN = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
SESSIONS = Path.home() / ".claude/projects"
ACTIVE = 300      # so lange nach der letzten Claude-Aktivitaet giltst du als "am viben"
HEARTBEAT = 300   # ntfy.sh erlaubt gratis nur eine begrenzte Zahl Nachrichten pro Tag
EXPIRE = 420      # danach gilt der Bro als weg
POLL = 30
CODE = re.compile(r"[A-Za-z0-9_-]{32}")
MESSAGE = re.compile(r"([0-9a-f]{16}) (\d{10}) ([01]) ([0-9a-f]{64})")


def derive(code, purpose):
    return hmac.new(code.encode(), purpose.encode(), hashlib.sha256).hexdigest()


def pack(code, me, now, on):
    body = f"{me} {int(now)} {int(on)}"
    return f"{body} {derive(code, 'msg ' + body)}"


def unpack(code, text, now):
    """(id, zeit, an) oder None, wenn gefaelscht, kaputt oder zu alt."""
    m = MESSAGE.fullmatch(text) if isinstance(text, str) else None
    if not m or not hmac.compare_digest(derive(code, "msg " + text.rsplit(" ", 1)[0]), m[4]):
        return None
    return (m[1], int(m[2]), m[3] == "1") if abs(now - int(m[2])) < EXPIRE else None


def bro_there(code, me, lines, now):
    latest = {}
    for line in lines:
        try:
            msg = unpack(code, json.loads(line).get("message"), now)
        except (ValueError, AttributeError):
            continue
        if msg and msg[0] != me and msg[1] >= latest.get(msg[0], (0,))[0]:
            latest[msg[0]] = msg[1:]
    return any(on for _, on in latest.values())


def http(path, data=None):
    with urllib.request.urlopen(f"{SERVER}/{path}", data=data, timeout=10) as r:
        return r.read(256 * 1024)


def vibing():
    """Schaut nur auf das Aenderungsdatum der Sessions, nie auf den Inhalt."""
    limit = time.time() - ACTIVE
    for f in SESSIONS.rglob("*.jsonl"):
        try:
            if f.stat().st_mtime > limit:
                return True
        except OSError:
            pass
    return False


class Vibe:
    def __init__(self, code, me):
        self.code, self.me = code, me
        self.topic = "cvb-" + derive(code, "topic")[:40]
        self.on, self.sent = False, 0

    def tick(self):
        on, now = vibing(), time.time()
        if on != self.on or (on and now - self.sent >= HEARTBEAT):
            http(self.topic, pack(self.code, self.me, now, on).encode())
            self.on, self.sent = on, now
        if not on:
            return "solo", "Clawd spielt allein"
        lines = http(f"{self.topic}/json?poll=1&since={EXPIRE}s").splitlines()
        if bro_there(self.code, self.me, lines, now):
            return "duo", "Dein Vibe Bro ist auch da!"
        return "solo", "Du vibest, dein Bro gerade nicht"


def main():
    state = RUN / "claude-vibe-bro.json"
    lock = open(RUN / "claude-vibe-bro.lock", "w")
    vibe, leader, due, shown = None, False, 0, None
    closed = select.poll()
    closed.register(sys.stdout, 0)  # meldet sich, sobald Waybar weg ist
    while not closed.poll(0):
        # Waybar startet das Modul pro Monitor, nur einer darf ins Netz.
        if not leader:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                leader = True
            except OSError:
                pass
        if leader and time.monotonic() >= due:
            wait = POLL
            try:
                if not vibe:
                    code = ROOM.read_text().strip()
                    if not CODE.fullmatch(code):
                        raise ValueError
                    me = derive(code, "id " + Path("/etc/machine-id").read_text())[:16]
                    vibe = Vibe(code, me)
                css, tip = vibe.tick()
            except ValueError:
                css, tip = "solo", "Raum-Code ungültig, install.py nochmal starten"
            except OSError:  # auch alle Netzfehler
                css, tip, wait = "solo", "Keine Verbindung zum Vibe-Raum", 120
            due = time.monotonic() + wait
            tmp = state.with_suffix(".tmp")
            tmp.write_text(json.dumps({"text": " ", "class": css, "tooltip": tip}))
            tmp.replace(state)
        try:
            line = state.read_text()
        except OSError:
            line = '{"text": " ", "class": "solo"}'
        if line != shown:
            print(line, flush=True)
            shown = line
        time.sleep(3)


if __name__ == "__main__":
    main()
