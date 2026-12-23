"""Discord Rich Presence: zeigt im Discord-Profil, was die Clawds gerade treiben.

Discord oeffnet auf dem eigenen PC einen Socket. Dort meldet man sich mit einer Application
ID an und schickt JSON. Ins Internet geht von hier nichts, das macht die Discord-App.
"""
import json
import os
import re
import select
import socket
import struct
import time

GIFS = "https://raw.githubusercontent.com/catzeyea/ClaudeVibeBro/main/discord"
APP_ID = re.compile(r"\d{17,20}")
HOLD = 20   # Sekunden, so lange bleibt ein Wurf stehen. Discord mag keine schnellen Wechsel
PARTY = 5   # so viele passen laut Anzeige in den Raum
RETRY = 30  # Discord ist aus? Spaeter nochmal versuchen
FOLDERS = ("", "app/com.discordapp.Discord/", "app/dev.vencord.Vesktop/", ".flatpak/dev.vencord.Vesktop/xdg-run/",
           "snap.discord/")
TEXTS = {   # Szene: (obere Zeile, untere Zeile), das GIF heisst wie die Szene
    "solo": ("Vibet mit Claude", "Allein im Schnee"),
    "duo": ("Vibet mit Claude", "Zu zweit im Schnee"),
    "throw": ("Schneeballschlacht!", "Volltreffer beim Bro"),
    "hit": ("Schneeballschlacht!", "Wurde gerade abgeworfen"),
    "snowman": ("Vibet mit Claude", "Baut einen Schneemann"),
}


def activity(mood, since, host):
    """host liefert die Einladung. Eigene Knoepfe erlaubt Discord daneben nicht."""
    details, state = TEXTS[mood]
    return {"type": 0, "details": details, "state": state, "timestamps": {"start": int(since)},
            "assets": {"large_image": f"{GIFS}/{mood}.gif", "large_text": "ClaudeVibeBro"},
            "party": {"id": host.party, "size": [1 if mood == "solo" else 2, PARTY]},
            "secrets": {"join": host.secret}}


class Discord:
    def __init__(self, app_id, run, host):
        self.app_id, self.run, self.host = app_id, run, host
        self.user, self.clicks = "Jemand", []  # wer hier angemeldet ist, Klicks auf Beitreten
        self.sock, self.shown, self.since = None, None, 0
        self.mood, self.hold, self.retry = None, 0, 0

    def send(self, op, data):
        raw = json.dumps(data).encode()
        self.sock.sendall(struct.pack("<II", op, len(raw)) + raw)  # Kopf: Art und Laenge

    def receive(self):
        """Liest eine Nachricht. Klicks auf Beitreten kommen jederzeit, auch zwischen zwei Antworten."""
        op, size = struct.unpack("<II", self.read(8))
        body = self.read(min(size, 1 << 20))
        if op == 3:                                                # Ping
            self.sock.sendall(struct.pack("<II", 4, len(body)) + body)
            return {}
        if op == 2:                                                # Discord legt auf, z.B. falsche ID
            raise OSError("Discord hat abgelehnt: " + body.decode(errors="replace")[:200])
        msg = json.loads(body)
        if msg.get("evt") == "ACTIVITY_JOIN":
            self.clicks.append((msg.get("data") or {}).get("secret"))
            return {}
        return msg

    def call(self, cmd, **fields):
        nonce = str(time.time_ns())
        self.send(1, {"cmd": cmd, "nonce": nonce, **fields})
        while (reply := self.receive()).get("nonce") != nonce:
            pass
        if reply.get("evt") == "ERROR":
            raise OSError(str(reply.get("data"))[:200])

    def read(self, n):
        data = b""
        while len(data) < n:
            part = self.sock.recv(n - len(data))
            if not part:
                raise OSError("Discord ist weg")
            data += part
        return data

    def connect(self):
        for folder in FOLDERS:
            for i in range(10):
                path = os.path.join(self.run, f"{folder}discord-ipc-{i}")
                if not os.path.exists(path):
                    continue
                self.sock = socket.socket(socket.AF_UNIX)
                self.sock.settimeout(2)
                try:
                    self.sock.connect(path)
                    self.send(0, {"v": 1, "client_id": self.app_id})
                    while (ready := self.receive()).get("evt") != "READY":
                        pass
                    self.user = ((ready.get("data") or {}).get("user") or {}).get("username") or self.user
                    self.call("SUBSCRIBE", evt="ACTIVITY_JOIN")
                    return
                except ConnectionRefusedError:                     # Socket von einem alten Discord
                    self.close()
        raise OSError("Discord laeuft nicht")

    def close(self):
        if self.sock:
            self.sock.close()
        self.sock, self.shown = None, None

    def show(self, mood):
        """mood = Schluessel aus TEXTS oder None fuer keine Anzeige."""
        self.call("SET_ACTIVITY", args={"pid": os.getpid(),
                                        "activity": activity(mood, self.since, self.host) if mood else None})
        self.shown = mood

    def update(self, on, scene):
        """Wird staendig aufgerufen, redet aber nur bei Aenderungen mit Discord. Verbunden bleibt es
        auch, wenn du gerade nicht vibest, sonst kaeme dein Klick auf Beitreten hier nicht an."""
        now = time.monotonic()
        if not on:
            self.mood, self.since, self.hold = None, 0, 0
        else:
            self.since = self.since or time.time()
            if scene in ("throw", "hit", "snowman"):
                if scene != self.mood:
                    self.mood, self.hold = scene, now + HOLD
            elif now >= self.hold:
                self.mood = "solo" if scene.startswith(("solo", "leave")) else "duo"
        if now < self.retry:
            return
        try:
            if not self.sock:
                self.connect()
            while select.select([self.sock], [], [], 0)[0]:
                self.receive()
            if self.mood != self.shown:
                self.show(self.mood)
        except (OSError, ValueError, struct.error):
            self.close()
            self.retry = now + RETRY
