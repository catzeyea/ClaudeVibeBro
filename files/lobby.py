"""Offene Raeume finden und beitreten, ohne den Raum-Code zu verschicken.

Der Raum steht mit Name und einem Wegwerf-Schluessel in einer oeffentlichen Lobby auf
ntfy.sh. Wer beitreten will, klopft an. Beide sehen dann eine Zahl. Nur wenn sie gleich
ist, sitzt niemand dazwischen, und erst nach dem Ja geht der Code verschluesselt raus.

  Lobby:  open   Raumname, Schluessel A          (Besitzer)
  Raum:   knock  Name, Schluessel B, Hash(Nb)    (Gast legt sich auf Nb fest)
          na     Zufallswert Na                  (Besitzer)
          nb     Zufallswert Nb                  (Gast, muss zum Hash passen)
          code   verschluesselter Raum-Code      (Besitzer, nach dem Vergleich)

Weil sich der Gast vorher festlegt, kann ein Angreifer die Zahl nicht passend
ausprobieren. Er haette genau einen Versuch mit 1 zu 1 Million.
"""
import hashlib
import hmac
import json
import re
import secrets
import time
import urllib.request

import vibe

LOBBY = "claude-vibe-bro-lobby-v1"
OPEN = 600  # Sekunden, so lange bleibt ein Raum in der Lobby
# Diffie-Hellman, 2048 Bit, Gruppe 14 aus RFC 3526
P = int(
    "ffffffffffffffffc90fdaa22168c234c4c6628b80dc1cd129024e088a67cc74020bbea63b139b22514a08798e3404dd"
    "ef9519b3cd3a431b302b0a6df25f14374fe1356d6d51c245e485b576625e7ec6f44c42e9a637ed6b0bff5cb6f406b7ed"
    "ee386bfb5a899fa5ae9f24117c4b1fe649286651ece45b3dc2007cb8a163bf0598da48361c55d39a69163fa8fd24cf5f"
    "83655d23dca3ad961c62f356208552bb9ed529077096966d670c354e4abc9804f1746c08ca18217c32905e462e36ce3b"
    "e39e772c180e86039b2783a2ec07a28fb5c55df06f4c52c9de2bcbf6955817183995497cea956ae515d2261898fa0510"
    "15728e5a8aacaa68ffffffffffffffff", 16)
PUB = re.compile(r"[0-9a-f]{512}")
HASH = re.compile(r"[0-9a-f]{64}")
NAME = re.compile(r"[\w-][\w .-]{0,23}")  # keine Steuerzeichen, das landet im Terminal


def digest(*parts):
    return hashlib.sha256(" ".join(parts).encode()).hexdigest()


def keypair():
    private = secrets.randbits(256) | 1 << 255
    return private, f"{pow(2, private, P):0512x}"


def number(a, b, na, nb):
    n = int(digest("zahl", a, b, na, nb), 16) % 10**6
    return f"{n // 1000:03d} {n % 1000:03d}"


def session_key(private, other, *transcript):
    other = int(other, 16)
    if not 1 < other < P - 1:
        raise ValueError("ungueltiger Schluessel")
    shared = pow(other, private, P)
    return hashlib.sha256(shared.to_bytes(256, "big") + digest(*transcript).encode()).digest()


def seal(key, code):
    """Der Schluessel gilt nur fuer diesen einen Code, deshalb reicht ein XOR."""
    pad = hmac.new(key, b"pad", hashlib.sha256).digest()
    box = bytes(x ^ y for x, y in zip(code.encode(), pad))
    return box.hex(), hmac.new(key, b"mac" + box, hashlib.sha256).hexdigest()


def unseal(key, box, mac):
    box = bytes.fromhex(box)
    if not hmac.compare_digest(hmac.new(key, b"mac" + box, hashlib.sha256).hexdigest(), mac):
        return None
    pad = hmac.new(key, b"pad", hashlib.sha256).digest()
    code = bytes(x ^ y for x, y in zip(box, pad)).decode("ascii", "replace")
    return code if vibe.CODE.fullmatch(code) else None


def messages(lines):
    for line in lines:
        try:
            msg = json.loads(json.loads(line)["message"])
        except (ValueError, KeyError, TypeError, RecursionError):
            continue
        if isinstance(msg, dict):
            yield msg


def has(msg, kind, **fields):
    return msg.get("t") == kind and all(
        isinstance(msg.get(k), str) and rx.fullmatch(msg[k]) for k, rx in fields.items())


def post(topic, **msg):
    vibe.http(topic, json.dumps(msg).encode())


def listen(topic, ready):
    """Haelt eine Verbindung offen, statt staendig zu fragen (ntfy.sh begrenzt Anfragen).
    ready() laeuft erst, wenn die Verbindung steht. Sonst geht eine schnelle Antwort verloren."""
    end = time.monotonic() + OPEN
    with urllib.request.urlopen(f"{vibe.SERVER}/{topic}/json?since=all", timeout=90) as r:
        while time.monotonic() < end:  # ntfy schickt etwa alle 45 Sekunden ein Lebenszeichen
            line = r.readline(16384)
            if not line:
                raise OSError("Verbindung beendet")
            if ready:  # die erste Zeile meldet, dass ntfy jetzt zustellt
                ready()
                ready = None
            yield from messages([line])


def room_topic(a):
    return "cvb-join-" + digest("raum", a)[:40]


def rooms(lines):
    """{Schluessel: Name} aller gerade offenen Raeume."""
    found = {}
    for msg in messages(lines):
        if has(msg, "open", a=PUB, n=NAME):
            found[msg["a"]] = msg["n"]
        elif has(msg, "close", a=PUB):
            found.pop(msg["a"], None)
    return found


def host(name, code, same):
    """Oeffnet den Raum. same(name, zahl) fragt den Besitzer. True, wenn jemand drin ist."""
    private, a = keypair()
    topic, waiting, seen = room_topic(a), {}, set()
    try:
        for msg in listen(topic, lambda: post(LOBBY, t="open", a=a, n=name)):
            if has(msg, "knock", b=PUB, c=HASH, n=NAME) and msg["b"] not in seen and len(seen) < 20:
                seen.add(msg["b"])
                na = secrets.token_hex(32)
                waiting[digest(msg["b"])] = (msg["b"], msg["c"], msg["n"], na)
                post(topic, t="na", to=digest(msg["b"]), v=na)
            elif has(msg, "nb", to=HASH, v=HASH) and msg["to"] in waiting:
                b, commit, guest, na = waiting[msg["to"]]
                nb = msg["v"]
                if not hmac.compare_digest(digest("nb", a, b, nb), commit):
                    continue
                del waiting[msg["to"]]
                try:
                    key = session_key(private, b, a, b, na, nb)
                except ValueError:
                    continue
                if same(guest, number(a, b, na, nb)):
                    box, mac = seal(key, code)
                    post(topic, t="code", to=msg["to"], v=box, m=mac)
                    return True
                post(topic, t="no", to=msg["to"])
        return False
    finally:
        try:
            post(LOBBY, t="close", a=a)
        except OSError:
            pass  # verschwindet nach OPEN Sekunden von selbst


def join(a, name, same):
    """Klopft beim Raum a an. Gibt den Raum-Code zurueck oder None."""
    private, b = keypair()
    topic, me, nb, key = room_topic(a), digest(b), secrets.token_hex(32), None
    for msg in listen(topic, lambda: post(topic, t="knock", b=b, c=digest("nb", a, b, nb), n=name)):
        if msg.get("to") != me:
            continue
        if not key and has(msg, "na", v=HASH):
            na = msg["v"]
            key = session_key(private, a, a, b, na, nb)
            post(topic, t="nb", to=me, v=nb)
            if not same(number(a, b, na, nb)):
                return None
        elif key and has(msg, "code", v=HASH, m=HASH):
            code = unseal(key, msg["v"], msg["m"])
            if code:
                return code
        elif has(msg, "no"):
            return None
    return None


# --- Fragen im Terminal ---

def ask_name(question):
    while True:
        name = input(question).strip()
        if NAME.fullmatch(name):
            return name
        print("Bitte 1 bis 24 Zeichen: Buchstaben, Zahlen, Leerzeichen, Punkt oder Strich.")


def yes(question):
    return input(question + " (j/N): ").strip().lower() in ("j", "ja")


def open_room(code):
    name = ask_name("Wie soll dein Raum in der Lobby heißen? Den Namen kann jeder sehen: ")

    def same(guest, n):
        print(f"\n{guest} klopft an. Eure Zahl:  {n}")
        return yes("Lass dir seine Zahl sagen, z.B. am Telefon. Ist sie gleich und willst du ihn reinlassen?")

    print(f"Dein Raum ist {OPEN // 60} Minuten offen. Dein Bro startet ./install.py und tippt s. Abbrechen: Strg+C")
    try:
        done = host(name, code, same)
    except KeyboardInterrupt:
        done = False
    except OSError as e:
        print(f"Keine Verbindung zur Lobby: {e}")
        done = False
    print("Dein Bro ist drin! Der Raum ist wieder zu." if done else "\nDer Raum ist wieder zu, niemand ist beigetreten.")


def find_room():
    """Zeigt offene Raeume und tritt einem bei. Gibt den Raum-Code zurueck oder None."""
    try:
        found = list(rooms(vibe.http(f"{LOBBY}/json?poll=1&since={OPEN}s").splitlines()).items())[-20:]
        if not found:
            print("Gerade ist kein Raum offen. Dein Bro öffnet seinen mit:  ./install.py --open")
            return None
        for i, (_, name) in enumerate(found, 1):
            print(f"  {i}) {name}")
        pick = input("Welche Nummer? (nur Enter = zurück): ").strip()
        if not re.fullmatch(r"[0-9]{1,2}", pick) or not 1 <= int(pick) <= len(found):
            return None
        name = ask_name("Wie heißt du? Das sieht der Besitzer: ")

        def same(n):
            print(f"\nEure Zahl:  {n}")
            return yes("Vergleich sie mit deinem Bro, z.B. am Telefon. Ist sie gleich?")

        print("Angeklopft, warte auf deinen Bro ...")
        code = join(found[int(pick) - 1][0], name, same)
        print("Du bist drin!" if code else "Beitritt hat nicht geklappt oder wurde abgelehnt.")
        return code
    except (OSError, ValueError) as e:
        print(f"Beitritt fehlgeschlagen: {e}")
        return None
