#!/usr/bin/env python3
"""ClaudeVibeBro einrichten:  ./install.py      entfernen:  ./install.py --uninstall"""
import os
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "files"))
sys.dont_write_bytecode = True
from vibe import CODE, ROOM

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
LEFT = re.compile(r'(?m)^([^/\n]*?)("modules-left"\s*:\s*\[)(\s*\])?')


def patch(text):
    if '"custom/vibebro"' in text:
        return text
    return LEFT.sub(lambda m: m[1] + MODULE + m[2] + '"custom/vibebro"' + (m[3] or ", "), text)


def unpatch(text):
    text = text.replace(MODULE, "")
    return re.sub(r',\s*"custom/vibebro"(?=\s*\])|"custom/vibebro"(, ?)?', "", text)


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
        code = input(f"Code von deinem Bro einfügen (oder nur Enter = {enter}): ").strip()
        code = code or old or secrets.token_urlsafe(24)
        if CODE.fullmatch(code):
            break
        print("Der Code stimmt nicht, er hat genau 32 Zeichen.")
    ROOM.parent.mkdir(parents=True, exist_ok=True)
    ROOM.unlink(missing_ok=True)
    with os.fdopen(os.open(ROOM, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(code + "\n")
    return code


def main():
    configs = [p for p in [WAYBAR / "config", *sorted(WAYBAR.glob("config*.jsonc"))] if p.is_file()]
    style = WAYBAR / "style.css"
    if "--uninstall" in sys.argv:
        for p in configs:
            save(p, unpatch(p.read_text()))
        if style.exists():
            save(style, style.read_text().replace(IMPORT, ""))
        shutil.rmtree(DEST, ignore_errors=True)
        ROOM.unlink(missing_ok=True)
        print("ClaudeVibeBro ist entfernt.")
    else:
        if not configs or not style.exists():
            sys.exit(f"Ich brauche eine Waybar-Config und eine style.css in {WAYBAR}.")
        code = ask_room()
        DEST.mkdir(exist_ok=True)
        for name in ("vibe.py", "style.css", "solo.png", "duo.png"):
            shutil.copy(SRC / name, DEST / name)
        for p in configs:
            save(p, patch(p.read_text()))
            if '"custom/vibebro"' not in p.read_text():
                print(f'  {p}: kein "modules-left" gefunden. Bitte "custom/vibebro" selbst in eine '
                      f"Modul-Liste eintragen und das hier dazu:\n  {MODULE}")
        if IMPORT not in style.read_text():
            save(style, IMPORT + style.read_text())
        print(f"\nFertig! Dein Raum-Code, nur privat an deinen Bro schicken:\n\n  {code}\n")
    subprocess.run(["pkill", "-USR2", "-u", str(os.getuid()), "-x", "waybar"])


if __name__ == "__main__":
    main()
