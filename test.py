#!/usr/bin/env python3
"""Selbsttest ohne Netz:  python3 test.py"""
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.dont_write_bytecode = True
from install import COMMANDS, lobby, patch, unpatch
import discord  # erst nach install, das setzt den Pfad
import invite
from vibe import CALLS, EXPIRE, LENGTH, Stage, app_open, bro_there, last_call, pack, unpack

A, B, NOW = "a" * 32, "b" * 32, 1_790_000_000
ME, BRO = "1" * 16, "2" * 16
wire = lambda *m: [json.dumps({"event": "message", "message": x}) for x in m]

good = pack(A, BRO, NOW, True)
assert unpack(A, good, NOW) == (BRO, NOW, True)
assert unpack(B, good, NOW) is None                              # falscher Raum
assert unpack(A, good.replace(" 1 ", " 0 "), NOW) is None        # manipuliert
assert unpack(A, good, NOW + EXPIRE) is None                     # abgelaufen
assert bro_there(A, ME, wire(good), NOW)
assert not bro_there(A, BRO, wire(good), NOW)                    # man selbst zaehlt nicht
assert not bro_there(A, ME, wire(good, pack(A, BRO, NOW + 1, False)), NOW + 1)
assert not bro_there(A, ME, ["kaputt", "[]", "1", '{"message": 5}', b"\xff"], NOW)
assert bro_there(A, ME, wire(pack(A, BRO, NOW, 2)), NOW)         # wer wirft, ist da
assert last_call(A, ME, wire(pack(A, BRO, NOW, 2), pack(A, BRO, NOW + 1, 1)), NOW + 1) == (NOW, 2)
assert last_call(A, ME, wire(pack(A, BRO, NOW, 2), pack(A, BRO, NOW + 1, 3)), NOW + 1) == (NOW + 1, 3)
assert last_call(A, BRO, wire(pack(A, BRO, NOW, 2)), NOW) == (0, 0)  # eigene Befehle zaehlen nicht
assert last_call(B, ME, wire(pack(A, BRO, NOW, 3)), NOW) == (0, 0)

for cfg in ('{\n  "modules-left": [\n    "a"\n  ]\n}', '{"modules-left": []}',
            '[{\n  "modules-left": ["a"]\n}, {\n  "modules-left": ["b"]\n}]'):
    new = patch(cfg)
    json.loads(new)
    assert new.count('"custom/vibebro"') == 2 * cfg.count("modules-left")
    assert patch(new) == new and unpatch(new) == cfg
for cfg, want in (
    ('{\n  "modules-left": [\n    "a",\n    "hyprland/workspaces"\n  ]\n}', ["a", "hyprland/workspaces", "V"]),
    ('{\n  "modules-left": [\n    "sway/workspaces",\n    "a"\n  ]\n}', ["sway/workspaces", "V", "a"]),
    ('{"modules-left": ["x/workspaces#1", "a"]}', ["x/workspaces#1", "V", "a"]),
    ('{\n  "modules-left": ["a"],\n  "modules-center": ["x/workspaces"]\n}', ["x/workspaces", "V"]),
):
    new = patch(cfg)                                             # rechts neben die Workspaces
    lists = [v for k, v in json.loads(new).items() if k.startswith("modules-")]
    assert [x.replace("custom/vibebro", "V") for x in lists[-1]] == want
    assert patch(new) == new and unpatch(new) == cfg
cfg = '{\n  "modules-left": [\n    // "x/workspaces",\n    "a"\n  ]\n}'
assert '["custom/vibebro", ' in patch(cfg)                       # auskommentiert zaehlt nicht
assert unpatch('["a",\n "custom/vibebro"\n]') == '["a"\n]'
assert patch('// "modules-left": []') == '// "modules-left": []'

stage, played = Stage(), []
for i in range(200):
    stage.update(50 <= i < 150, i * LENGTH)
    played.append(stage.scene)
assert played[50] == "arrive" and played[150] == "leave"
assert all(s.startswith("solo") for s in played[:50] + played[151:]) and all(s.startswith("duo") for s in played[51:150])
assert all(a != b for a, b in zip(played, played[1:]))           # nie zweimal hintereinander
assert len(set(played)) > 15                                     # und wirklich gemischt
files = Path(__file__).resolve().parent / "files"
css = (files / "style.css").read_text()
for name in {*stage.solos, *stage.duos, "arrive", "leave", "throw", "hit", "snowman"}:
    assert f"#custom-vibebro.{name} {{" in css and (files / f"{name}.png").exists()

assert not {*played} & {'throw', 'hit', 'snowman'}               # die gibt es nur auf Zuruf
assert {word for word, _ in COMMANDS.values()} == {*CALLS}

# Lobby: Besitzer und Gast reden ueber ein nachgebautes ntfy im Speicher
def meet(owner=lambda g, n: True, guest=lambda n: True, tamper=lambda who, m: m):
    log, shown, out = {}, {}, {}

    def post(topic, **m):
        m = tamper(threading.current_thread().name, m)
        log.setdefault(topic, []).append(json.dumps({"message": json.dumps(m)}))

    def listen(topic, ready):
        ready()
        i, end = 0, time.monotonic() + 1
        while time.monotonic() < end:
            new = log.get(topic, [])[i:]
            i += len(new)
            yield from lobby.messages(new)
            time.sleep(0.01)

    def ask(who, answer):
        return lambda *x: (shown.__setitem__(who, x[-1]), answer(*x))[1]

    lobby.post, lobby.listen = post, listen
    h = threading.Thread(name="host", target=lambda: out.update(host=lobby.host("Raum", A, ask("host", owner))))
    h.start()
    while not lobby.rooms(log.get(lobby.LOBBY, [])):
        time.sleep(0.01)
    room, = lobby.rooms(log[lobby.LOBBY])
    out["join"] = lobby.join(room, "Gast", ask("join", guest))
    h.join()
    assert not lobby.rooms(log[lobby.LOBBY])                     # danach ist der Raum zu
    assert A not in json.dumps(log)                              # Code nie im Klartext
    return out, shown


out, shown = meet()
assert out == {"host": True, "join": A} and shown["host"] == shown["join"]
assert meet(owner=lambda g, n: False)[0] == {"host": False, "join": None}
assert meet(guest=lambda n: False)[0]["join"] is None
fake = lobby.keypair()[1]                                        # Angreifer tauscht Schluessel
out, shown = meet(tamper=lambda w, m: {**m, "c": lobby.digest("nb", m["a"] if "a" in m else "", fake, "0" * 64), "b": fake}
                  if m["t"] == "knock" else m)
assert out == {"host": False, "join": None} and "host" not in shown
out, shown = meet(tamper=lambda w, m: {**m, "v": "0" * 64} if m["t"] == "na" else m)
assert shown["host"] != shown["join"] and out["join"] is None    # Zahl verraet Manipulation
out, _ = meet(tamper=lambda w, m: {**m, "v": "0" * 64} if m["t"] == "code" else m)
assert out["join"] is None
evil = [json.dumps({"message": json.dumps({"t": "open", "a": "1" * 512, "n": n})})
        for n in ("\x1b[2J", "a\nb", "", "x" * 25)]
assert not lobby.rooms([*evil, '{"message": "[1]"}', '{"message": 5}', "kaputt", b"\xff"])
for bad in (0, 1, lobby.P - 1, lobby.P):
    try:
        lobby.session_key(5, f"{bad:0512x}")
        assert False
    except ValueError:
        pass

# Discord: nachgebauter Socket, der alles mitschreibt
with tempfile.TemporaryDirectory() as tmp:
    invite.Host.run = lambda self: None                          # ohne Netz
    host = invite.Host(A)
    assert A not in host.secret and len(host.secret) <= 128
    dc, got = discord.Discord("1" * 18, tmp, host), []
    dc.update(True, "solo3")                                     # Discord aus: kein Absturz
    assert dc.shown is None and dc.retry > 0
    dc.retry = 0
    server = socket.socket(socket.AF_UNIX)
    server.bind(os.path.join(tmp, "discord-ipc-0"))
    server.listen(1)

    def fake_discord():
        con = server.accept()[0]
        say = lambda op, m: con.sendall(struct.pack("<II", op, len(json.dumps(m))) + json.dumps(m).encode())
        while head := con.recv(8):
            op, size = struct.unpack("<II", head)
            msg = json.loads(con.recv(size))
            if op == 4:
                continue
            got.append((op, msg))
            say(3, {})                                           # erst ein Ping
            if op == 0:
                say(1, {"cmd": "DISPATCH", "evt": "READY", "data": {"user": {"username": "jonas"}}})
            else:                                                # Klick kommt mitten vor der Antwort
                if msg["cmd"] == "SUBSCRIBE":
                    say(1, {"cmd": "DISPATCH", "evt": "ACTIVITY_JOIN", "data": {"secret": host.secret}})
                say(1, {"cmd": msg["cmd"], "nonce": msg["nonce"]})

    t = threading.Thread(target=fake_discord)
    t.start()
    dc.update(False, "solo")                                     # verbunden auch ohne Vibe, fuer Klicks
    assert [op for op, _ in got] == [0, 1] and dc.clicks == [host.secret] and dc.user == "jonas"
    dc.update(True, "solo3")
    dc.update(True, "solo5")                                     # gleiche Stimmung, keine Nachricht
    assert len(got) == 3 and got[0][1]["client_id"] == "1" * 18
    act = got[2][1]["args"]["activity"]
    assert act["assets"]["large_image"].endswith("/solo.gif") and A not in json.dumps(act)
    assert act["party"]["size"] == [1, discord.PARTY] and act["secrets"]["join"] == host.secret and "buttons" not in act
    dc.update(True, "throw")
    dc.update(True, "duo2")                                      # Wurf bleibt eine Weile stehen
    assert dc.shown == "throw" and len(got) == 4
    dc.hold = 0
    dc.update(True, "duo2")
    assert dc.shown == "duo"
    dc.update(False, "solo")
    assert got[-1][1]["args"]["activity"] is None                # weg, wenn du nicht vibest
    dc.close()
    t.join()
    server.close()
# Beitreten: Einladung, Nachfrage, Code
def knock(allow, secret=lambda s: s, my_code=B):
    log, asked = [], []
    host = invite.Host(A, lambda name: asked.append(name) or allow)

    def post(topic, **m):
        log.append(m)
        if m["t"] == "ask":
            host.handle(m)
            host.handle(m)                                       # Wiederholung zaehlt nicht

    def listen(topic, ready):
        ready()
        yield from log

    invite.lobby.post, invite.lobby.listen, invite.tell = post, listen, lambda *a, **k: ""
    guest = invite.Guest()
    guest.click(secret(host.secret), my_code, "<b>ALNO</b>\x1b")
    while guest.busy:
        time.sleep(0.01)
    assert A not in json.dumps(log)
    return None if guest.done.empty() else guest.done.get(), asked


assert knock(True) == (A, ["bALNOb"])                            # rein, Name ohne Sonderzeichen
assert knock(False) == (None, ["bALNOb"])
assert knock(True, my_code=A) == (A, [])                         # schon im selben Raum: keine Frage
assert knock(True, lambda s: "x" * 32 + s[32:]) == (None, [])    # falscher Schluessel
assert knock(True, lambda s: s + "; rm -rf") == (None, []) and knock(True, lambda s: None) == (None, [])

for mood in discord.TEXTS:
    assert (Path(__file__).resolve().parent / f"discord/{mood}.gif").exists()

with tempfile.TemporaryDirectory() as tmp:
    lock = os.path.join(tmp, "SingletonLock")
    assert not app_open(lock)                                    # App nie gestartet
    wait = [sys.executable, "-c", "print(flush=True); input()"]
    for args, want in ((wait + ["/usr/lib/claude-desktop/app.asar"], True), (wait, False)):
        app = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        app.stdout.readline()                                    # erst pruefen, wenn er laeuft
        os.symlink(f"mein-pc-{app.pid}", lock)
        assert app_open(lock) == want                            # fremde PID zaehlt nicht
        app.communicate(b"\n")
        assert not app_open(lock)                                # Link nach Absturz uebrig
        os.unlink(lock)
    os.symlink("kaputt", lock)
    assert not app_open(lock)
print("ok")
