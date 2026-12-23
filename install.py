#!/usr/bin/env python3
"""ClaudeVibeBro einrichten:  ./install.py      entfernen:  ./install.py --uninstall
Bro ohne Code reinlassen:  ./install.py --open      Discord-Profil:  ./install.py --discord"""
import os
import re
import shlex
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "files"))
sys.dont_write_bytecode = True
import lobby
from discord import APP_ID
from vibe import CODE, DISCORD, ROOM

SRC = Path(__file__).resolve().parent / "files"
WAYBAR = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "waybar"
DEST = WAYBAR / "claude-vibe-bro"
IMPORT = '@import "claude-vibe-bro/style.css";\n'
MODULE = f'''"custom/vibebro": {{
    "exec": "python3 '{DEST}/vibe.py'",
    "return-type": "json",
    "restart-interval": 30
  }},
  '''
APPS = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "applications"
SKILLS = Path.home() / ".claude/skills"
# Skill-Name: (Befehl fuer vibe.py, Beschreibung)
COMMANDS = {
    "schneeball": ("throw", 'Wirft in der Waybar einen Schneeball auf den Vibe Bro (ClaudeVibeBro). Nutzen, wenn der Nutzer '
                   'jemanden abwerfen will, z.B. "wirf meinen Bro ab", "wirf den Max ab" oder "Schneeball!".'),
    "schneemann": ("snowman", 'Baut in der Waybar mit dem Vibe Bro einen Schneemann (ClaudeVibeBro). Nutzen, wenn der Nutzer '
                   'einen Schneemann will, z.B. "bau einen Schneemann" oder "Schneemann!".'),
}


def skill_text(name):
    word, description = COMMANDS[name]
    command = f"python3 {shlex.quote(str(DEST / 'vibe.py'))} {word}"
    return f"""---
name: {name}
description: {description}
allowed-tools: Bash({command})
---
Fuehre genau diesen Befehl einmal aus und gib die Ausgabe in einem kurzen Satz weiter:

```sh
{command}
```
"""


LEFT = re.compile(r'(?m)^([^/\n]*?)("modules-left"\s*:\s*\[)(\s*\])?')
LISTS = re.compile(r'(?m)^([^/\n]*?)("modules-(?:left|center|right)"\s*:\s*\[)([^\]]*)')
# z.B. "hyprland/workspaces" oder "sway/workspaces", aber nicht auskommentiert
SPACES = re.compile(r'(?m)^((?:(?!//).)*?)("[\w-]+/workspaces[^"\n]*")')


def beside(m):
    """Traegt den Clawd in dieser Liste direkt hinter den Workspaces ein."""
    def add(s):
        gap = "\n" + s[1] if m[3].startswith("\n") and not s[1].strip() else " "
        return f'{s[0]},{gap}"custom/vibebro"'
    items, found = SPACES.subn(add, m[3], count=1)
    return m[1] + MODULE + m[2] + items if found else m[0]


def patch(text):
    """Rechts neben die Workspaces, ohne Workspaces ganz nach links."""
    if '"custom/vibebro"' in text:
        return text
    new = LISTS.sub(beside, text)
    if new != text:
        return new
    return LEFT.sub(lambda m: m[1] + MODULE + m[2] + '"custom/vibebro"' + (m[3] or ", "), text)


def unpatch(text):
    text = text.replace(MODULE, "")
    return re.sub(r',\s*"custom/vibebro"(?!\s*:)|"custom/vibebro"(?!\s*:)(, ?)?', "", text)


def save(path, new):
    if new != path.read_text():
        backup = path.with_name(path.name + ".bak-vibebro")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(new)
        print(f"  geändert: {path}  (Backup: {backup.name})")


def ask_room():
    old = ROOM.read_text().strip() if ROOM.exists() else ""
    enter = "alten Code behalten" if old else "neuen Raum erstellen"
    while True:
        code = input(f"Code von deinem Bro einfügen, s = offene Räume suchen, nur Enter = {enter}: ").strip()
        if code.lower() == "s":
            code = lobby.find_room()
            if not code:
                continue
        code = code or old or secrets.token_urlsafe(24)
        if CODE.fullmatch(code):
            break
        print("Der Code stimmt nicht, er hat genau 32 Zeichen.")
    ROOM.parent.mkdir(parents=True, exist_ok=True)
    ROOM.unlink(missing_ok=True)
    with os.fdopen(os.open(ROOM, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(code + "\n")
    return code


def register(app_id):
    """Meldet das Programm fuer Links mit discord-<ID>:// an, sonst bleibt der Beitreten-Knopf grau.
    Zu starten gibt es nichts, Waybar laeuft ja schon. Den Klick bekommt es direkt von Discord."""
    unregister()
    APPS.mkdir(parents=True, exist_ok=True)
    entry = f"claude-vibe-bro-{app_id}.desktop"
    (APPS / entry).write_text(f"""[Desktop Entry]
Type=Application
Name=ClaudeVibeBro
Exec=true %u
NoDisplay=true
MimeType=x-scheme-handler/discord-{app_id};
""")
    try:
        subprocess.run(["xdg-mime", "default", entry, f"x-scheme-handler/discord-{app_id}"], check=False)
    except OSError:
        print("xdg-mime fehlt (Paket xdg-utils), der Beitreten-Knopf geht vielleicht nicht.")


def unregister():
    for old in APPS.glob("claude-vibe-bro-*.desktop"):
        old.unlink()


def ask_discord():
    print("""Discord-Profil einrichten (einmalig):
  1. https://discord.com/developers/applications oeffnen und "New Application" druecken.
  2. Einen Namen vergeben. Er steht spaeter im Profil hinter "Spielt ...".
  3. Unter "General Information" die Application ID kopieren.
Die ID ist nicht geheim. Dein Token oder Client Secret gehoert hier nicht rein.
Deine Discord-Freunde sehen dann, wann du mit Claude arbeitest, und einen Beitreten-Knopf.
Dein Bro muss dieselbe ID eintragen, sonst geht der Knopf bei ihm nicht.""")
    app_id = input("Application ID (nur Enter = ausschalten): ").strip()
    if not app_id:
        DISCORD.unlink(missing_ok=True)
        unregister()
        print("Discord-Anzeige ist aus.")
    elif APP_ID.fullmatch(app_id):
        DISCORD.parent.mkdir(parents=True, exist_ok=True)
        DISCORD.write_text(app_id + "\n")
        register(app_id)
        if not shutil.which("notify-send"):
            print("notify-send fehlt (Paket libnotify). Ohne kannst du niemanden reinlassen.")
        print("Discord-Anzeige ist an. Discord muss als App laufen, im Browser geht es nicht.")
    else:
        sys.exit("Das ist keine Application ID, die hat 17 bis 20 Ziffern.")


def reload_waybar():
    subprocess.run(["pkill", "-USR2", "-u", str(os.getuid()), "-x", "waybar"])


def main():
    if "--open" in sys.argv:
        code = ROOM.read_text().strip() if ROOM.exists() else ""
        if not CODE.fullmatch(code):
            sys.exit("Du hast noch keinen Raum. Erst ./install.py starten.")
        return lobby.open_room(code)
    if "--discord" in sys.argv:
        if not (DEST / "discord.py").exists():
            sys.exit("Erst einmal ./install.py starten.")
        ask_discord()
        return reload_waybar()
    configs = [p for p in [WAYBAR / "config", *sorted(WAYBAR.glob("config*.jsonc"))] if p.is_file()]
    style = WAYBAR / "style.css"
    if "--uninstall" in sys.argv:
        for p in configs:
            save(p, unpatch(p.read_text()))
        if style.exists():
            save(style, style.read_text().replace(IMPORT, ""))
        shutil.rmtree(DEST, ignore_errors=True)
        for name in COMMANDS:
            shutil.rmtree(SKILLS / name, ignore_errors=True)
        ROOM.unlink(missing_ok=True)
        DISCORD.unlink(missing_ok=True)
        ROOM.with_name("room.alt").unlink(missing_ok=True)
        unregister()
        print("ClaudeVibeBro ist entfernt.")
    else:
        if not configs or not style.exists():
            sys.exit(f"Ich brauche eine Waybar-Config und eine style.css in {WAYBAR}.")
        code = ask_room()
        DEST.mkdir(exist_ok=True)
        for f in SRC.iterdir():
            if f.is_file():
                shutil.copy(f, DEST / f.name)
        for name in COMMANDS:
            (SKILLS / name).mkdir(parents=True, exist_ok=True)
            (SKILLS / name / "SKILL.md").write_text(skill_text(name))
        for p in configs:
            save(p, patch(p.read_text()))
            if '"custom/vibebro"' not in p.read_text():
                print(f'  {p}: kein "modules-left" gefunden. Bitte "custom/vibebro" selbst in eine '
                      f"Modul-Liste eintragen und das hier dazu:\n  {MODULE}")
        if IMPORT not in style.read_text():
            save(style, IMPORT + style.read_text())
        print(f"\nFertig! Dein Raum-Code, nur privat an deinen Bro schicken:\n\n  {code}\n\nOder ohne Code: ./install.py --open\nIm Discord-Profil anzeigen: ./install.py --discord\n")
    reload_waybar()


if __name__ == "__main__":
    main()
