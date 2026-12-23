#!/usr/bin/env python3
"""Waybar-Modul: zeigt zwei Clawds, wenn du und dein Bro gleichzeitig vibet.
Mit "vibe.py throw" wirft dein Clawd einen Schneeball auf den anderen.

Gesendet wird nur eine anonyme ID, ein Zeitstempel und "an/aus/Wurf", signiert mit
dem Raum-Code. Empfangenes wird nur geprueft, nie angezeigt oder ausgefuehrt.
"""
import fcntl
import hashlib
import hmac
import json
import os
import random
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
APP_LOCK = ROOM.parent.parent / "Claude/SingletonLock"  # Link auf "rechner-pid", solange die App laeuft
ACTIVE = 300      # so lange nach der letzten Claude-Aktivitaet giltst du als "am viben"
HEARTBEAT = 300   # ntfy.sh erlaubt gratis nur eine begrenzte Zahl Nachrichten pro Tag
EXPIRE = 420      # danach gilt der Bro als weg
POLL = 30
LENGTH = 8        # Sekunden pro Szene, wie in make-sprites.py
STATE, TRIGGER = RUN / "claude-vibe-bro.json", RUN / "claude-vibe-bro.throw"
CODE = re.compile(r"[A-Za-z0-9_-]{32}")
MESSAGE = re.compile(r"([0-9a-f]{16}) (\d{10}) ([012]) ([0-9a-f]{64})")


def derive(code, purpose):
    return hmac.new(code.encode(), purpose.encode(), hashlib.sha256).hexdigest()


def pack(code, me, now, on):
    body = f"{me} {int(now)} {int(on)}"
    return f"{body} {derive(code, 'msg ' + body)}"


def unpack(code, text, now):
    """(id, zeit, status) oder None, wenn gefaelscht, kaputt oder zu alt.
    Status: 0 = aus, 1 = an, 2 = an und wirft gerade einen Schneeball."""
    m = MESSAGE.fullmatch(text) if isinstance(text, str) else None
    if not m or not hmac.compare_digest(derive(code, "msg " + text.rsplit(" ", 1)[0]), m[4]):
        return None
    return (m[1], int(m[2]), int(m[3])) if abs(now - int(m[2])) < EXPIRE else None


def from_bros(code, me, lines, now):
    for line in lines:
        try:
            msg = unpack(code, json.loads(line).get("message"), now)
        except (ValueError, AttributeError):
            continue
        if msg and msg[0] != me:
            yield msg


def bro_there(code, me, lines, now):
    latest = {}
    for who, when, status in from_bros(code, me, lines, now):
        if when >= latest.get(who, (0,))[0]:
            latest[who] = when, status
    return any(status for _, status in latest.values())


def last_throw(code, me, lines, now):
    return max((when for _, when, status in from_bros(code, me, lines, now) if status == 2), default=0)


def http(path, data=None):
    with urllib.request.urlopen(f"{SERVER}/{path}", data=data, timeout=10) as r:
        return r.read(256 * 1024)


def app_open(lock=APP_LOCK):
    """Laeuft die Claude Desktop App? Nach einem Absturz kann der Link uebrig bleiben,
    deshalb muss die PID auch wirklich noch zu Claude gehoeren."""
    try:
        pid = int(os.readlink(lock).rpartition("-")[2])
        return b"claude" in Path(f"/proc/{pid}/cmdline").read_bytes().lower()
    except (OSError, ValueError):
        return False


def vibing():
    """App offen oder Claude Code aktiv. Schaut nur auf das Aenderungsdatum
    der Sessions, nie auf den Inhalt."""
    if app_open():
        return True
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
        self.seen, self.hit = None, False  # letzter Wurf vom Bro, gerade getroffen?

    def throw(self):
        http(self.topic, pack(self.code, self.me, time.time(), 2).encode())

    def tick(self):
        self.hit = False
        on, now = vibing(), time.time()
        if on != self.on or (on and now - self.sent >= HEARTBEAT):
            http(self.topic, pack(self.code, self.me, now, on).encode())
            self.on, self.sent = on, now
        if not on:
            return "solo", "Clawd spielt allein"
        lines = http(f"{self.topic}/json?poll=1&since={EXPIRE}s").splitlines()
        thrown = last_throw(self.code, self.me, lines, now)
        self.hit = self.seen is not None and thrown > self.seen  # alte Wuerfe beim Start zaehlen nicht
        self.seen = max(thrown, self.seen or 0)
        if bro_there(self.code, self.me, lines, now):
            return "duo", "Dein Vibe Bro ist auch da!"
        return "solo", "Du vibest, dein Bro gerade nicht"


class Stage:
    """Sucht aus, was die Clawds gerade spielen: zufaellig, aber nie zweimal dasselbe hintereinander.
    Jede Datei solo*.png oder duo*.png neben diesem Script ist eine Szene."""
    def __init__(self, folder=Path(__file__).resolve().parent):
        self.solos, self.duos = ([p.stem for p in sorted(folder.glob(k))] or [k[:-5]] for k in ("solo*.png", "duo*.png"))
        self.scene, self.until, self.duo = "solo", 0, False

    def play(self, scene, now):
        self.scene, self.until = scene, now + LENGTH

    def interrupt(self, scene, now):  # Wuerfe warten nicht, bis die Szene zu Ende ist
        self.duo = True
        self.play(scene, now)

    def update(self, duo, now):
        if now < self.until:
            return
        if duo != self.duo:
            self.duo = duo
            self.play("arrive" if duo else "leave", now)
        else:
            pool = self.duos if duo else self.solos
            self.play(random.choice([s for s in pool if s != self.scene] or pool), now)


def shown_class():
    try:
        return json.loads(STATE.read_text())["class"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def throw():
    """Bittet das laufende Waybar-Modul um einen Wurf und wartet auf die Szene."""
    now = shown_class()
    if now == "throw":
        return "Langsam, dein Clawd wirft gerade noch."
    if not now or not now.startswith(("duo", "arrive", "hit")):
        return "Dein Bro ist gerade nicht da, kein Ziel in Sicht."
    TRIGGER.touch()
    for _ in range(30):
        time.sleep(0.5)
        if shown_class() == "throw":
            return "Schneeball ist unterwegs! Dein Bro sieht ihn in bis zu 30 Sekunden."
    TRIGGER.unlink(missing_ok=True)
    return "Der Wurf hat nicht geklappt. Läuft Waybar, und bist du online?"


def main():
    lock = open(RUN / "claude-vibe-bro.lock", "w")
    vibe, leader, due, shown, written = None, False, 0, None, None
    base, stage = ("solo", "Clawd spielt allein"), Stage()
    closed = select.poll()
    closed.register(sys.stdout, 0)  # meldet sich, sobald Waybar weg ist
    while not closed.poll(0):
        # Waybar startet das Modul pro Monitor, nur einer darf ins Netz.
        if not leader:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                leader = True
                TRIGGER.unlink(missing_ok=True)  # liegengebliebener Wurf
            except OSError:
                pass
        if leader and vibe and TRIGGER.exists():
            TRIGGER.unlink(missing_ok=True)
            try:
                vibe.throw()
                stage.interrupt("throw", time.monotonic())
            except OSError:
                pass  # "vibe.py throw" meldet den Fehlschlag
        if leader and time.monotonic() >= due:
            wait = POLL
            try:
                if not vibe:
                    code = ROOM.read_text().strip()
                    if not CODE.fullmatch(code):
                        raise ValueError
                    me = derive(code, "id " + Path("/etc/machine-id").read_text())[:16]
                    vibe = Vibe(code, me)
                base = vibe.tick()
                if vibe.hit:
                    stage.interrupt("hit", time.monotonic())
            except ValueError:
                base = "solo", "Raum-Code ungültig, install.py nochmal starten"
            except OSError:  # auch alle Netzfehler
                base, wait = ("solo", "Keine Verbindung zum Vibe-Raum"), 120
            due = time.monotonic() + wait
        stage.update(base[0] == "duo", time.monotonic())
        tip = {"throw": "Volltreffer!", "hit": "Dein Bro hat dich abgeworfen!"}.get(stage.scene, base[1])
        now = stage.scene, tip
        if leader and now != written:
            tmp = STATE.with_suffix(".tmp")
            tmp.write_text(json.dumps({"text": " ", "class": now[0], "tooltip": now[1]}))
            tmp.replace(STATE)
            written = now
        try:
            line = STATE.read_text()
        except OSError:
            line = '{"text": " ", "class": "solo"}'
        if line != shown:
            print(line, flush=True)
            shown = line
        time.sleep(0.5)


if __name__ == "__main__":
    if sys.argv[1:] == ["throw"]:
        print(throw())
    else:
        main()
