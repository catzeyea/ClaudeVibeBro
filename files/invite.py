"""Beitreten-Knopf im Discord-Profil: der Bro klickt, kommt in den Raum, und sein Claude geht auf.

Discord bekommt nur eine Einladung, nie den Raum-Code. Sie besteht aus einem Zufallsschluessel,
der bei jedem Waybar-Start neu ist, und einem Hash, an dem man den eigenen Raum erkennt.

  Gast klickt      -> Discord gibt seinem PC die Einladung
  ask  Name, r     -> ueber ntfy.sh, signiert mit dem Schluessel aus der Einladung
  Besitzer klickt auf die Benachrichtigung
  yes  Raum-Code   -> verschluesselt mit demselben Schluessel und der Zufallszahl r

Aus dem Netz kommt nie ein Befehl. Gestartet wird immer nur das eigene Claude.
"""
import hashlib
import hmac
import os
import queue
import re
import secrets
import shutil
import subprocess
import threading
import time
from pathlib import Path

import lobby
from vibe import CODE, derive

SECRET = re.compile(r"([A-Za-z0-9_-]{32})\.([0-9a-f]{16})")
WAIT = 120  # Sekunden, so lange wartet der Gast auf ein Ja
TERMINALS = (("xdg-terminal-exec",), ("ghostty", "-e"), ("alacritty", "-e"), ("kitty",), ("foot",), ("wezterm", "start"),
             ("konsole", "-e"), ("gnome-terminal", "--"), ("xterm", "-e"))


def room_mark(code):
    return derive(code, "mark")[:16]


def topic(key):
    return "cvb-inv-" + derive(key, "topic")[:40]


def box_key(key, r):
    return hmac.new(key.encode(), f"box {r}".encode(), hashlib.sha256).digest()


def clean(name):
    """Fremder Text landet in einer Benachrichtigung, also nur harmlose Zeichen."""
    return re.sub(r"[^\w .-]", "", str(name)).strip(" .-")[:24] or "Jemand"


def find(program):
    places = os.environ.get("PATH", "") + ":" + ":".join(
        str(Path.home() / p) for p in (".local/bin", ".claude/local", ".npm-global/bin", ".bun/bin"))
    return shutil.which(program, path=places)


def claude_command():
    """Claude Code im Terminal, sonst die Desktop App. None, wenn beides fehlt."""
    claude = find("claude")
    for name, *args in TERMINALS if claude else ():
        terminal = find(name)
        if terminal:
            return [terminal, *args, claude]
    app = find("claude-desktop")
    return [app] if app else None


def start_claude():
    command = claude_command()
    if not command:
        return tell("Claude nicht gefunden", "Du bist im Raum, aber starte Claude bitte selbst.")
    subprocess.Popen(command, cwd=Path.home(), start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def tell(title, text, *extra, timeout=10):
    try:
        return subprocess.run(["notify-send", "-a", "ClaudeVibeBro", *extra, title, text],
                              capture_output=True, text=True, timeout=timeout).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def allow(name):
    """Nur ein Klick auf die Benachrichtigung laesst jemanden rein. Ignorieren heisst nein."""
    return tell(f"{name} will in deinen Vibe-Raum", "Klick hier, um ihn reinzulassen.",
                "-t", str((WAIT - 20) * 1000), "-A", "default=Reinlassen", timeout=WAIT - 15) == "default"


class Host:
    """Wartet im Hintergrund darauf, dass jemand mit der Einladung anklopft."""
    def __init__(self, code, ask=allow):
        self.key, self.code, self.ask, self.seen = secrets.token_urlsafe(24), code, ask, set()
        self.secret = f"{self.key}.{room_mark(code)}"
        self.party = derive(self.key, "party")[:32]
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while True:
            try:
                for msg in lobby.listen(topic(self.key), None):
                    self.handle(msg)
            except Exception:  # Netz weg oder ntfy zickt: spaeter weiter
                time.sleep(30)

    def handle(self, msg):
        if not lobby.has(msg, "ask", n=lobby.NAME, r=lobby.HASH, m=lobby.HASH):
            return
        name, r = msg["n"], msg["r"]
        if r in self.seen or len(self.seen) >= 20 or not hmac.compare_digest(derive(self.key, f"ask {name} {r}"), msg["m"]):
            return
        self.seen.add(r)
        if self.ask(name):
            box, mac = lobby.seal(box_key(self.key, r), self.code)
            lobby.post(topic(self.key), t="yes", to=r, v=box, m=mac)
        else:
            lobby.post(topic(self.key), t="no", to=r)


def request(key, name):
    """Klopft an und wartet. Gibt den Raum-Code zurueck oder None."""
    r = secrets.token_hex(32)
    end = time.monotonic() + WAIT
    ask = lambda: lobby.post(topic(key), t="ask", n=name, r=r, m=derive(key, f"ask {name} {r}"))
    for msg in lobby.listen(topic(key), ask):
        if msg.get("to") == r:
            if lobby.has(msg, "yes", v=lobby.HASH, m=lobby.HASH):
                code = lobby.unseal(box_key(key, r), msg["v"], msg["m"])
                if code:
                    return code
            elif lobby.has(msg, "no"):
                return None
        if time.monotonic() > end:
            return None


class Guest:
    """Verarbeitet einen Klick auf Beitreten. Ergebnis landet in done: der Code, sobald man rein darf."""
    def __init__(self):
        self.done, self.busy = queue.Queue(), False

    def click(self, secret, my_code, name):
        m = SECRET.fullmatch(secret) if isinstance(secret, str) else None
        if not m or self.busy:
            return
        if hmac.compare_digest(m[2], room_mark(my_code)):  # schon im selben Raum
            self.done.put(my_code)
            return
        self.busy = True
        threading.Thread(target=self.ask, args=(m[1], clean(name)), daemon=True).start()

    def ask(self, key, name):
        try:
            code = request(key, name)
        except Exception:
            code = None
        if code and CODE.fullmatch(code):
            self.done.put(code)
        else:
            tell("Beitreten hat nicht geklappt", "Dein Bro hat abgelehnt, nicht reagiert oder ist offline.")
        self.busy = False
