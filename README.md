# ClaudeVibeBro ⛄

Ein kleiner Clawd spielt oben in deiner [Waybar](https://github.com/Alexays/Waybar) im Schnee.
Arbeiten du und dein Bro gleichzeitig mit Claude Code, treffen sich eure Clawds da oben:
winken, Schneeballschlacht, Schneemann bauen!

![Zwei Clawds im Schnee](preview.gif)

## Einrichten

Du brauchst Linux mit Waybar, Python 3 und Claude Code. Sonst nichts, auch keinen Account.

```sh
git clone https://github.com/catzeyea/ClaudeVibeBro.git
cd ClaudeVibeBro
./install.py
```

- **Der Erste** drückt nur Enter und bekommt einen Raum-Code.
- **Der Zweite** fügt genau diesen Code ein.

Den Code nur privat verschicken, er ist euer Schlüssel. Maus auf den Clawd zeigt, ob dein Bro da ist.

Vor jeder Änderung legt der Installer ein Backup an (`*.bak-vibebro`).
Update: `git pull && ./install.py`. Entfernen: `./install.py --uninstall`.

## Was gesendet wird

Nur während du mit Claude Code arbeitest, geht alle 5 Minuten eine Nachricht an [ntfy.sh](https://ntfy.sh):
eine anonyme ID, die Uhrzeit und „an“ oder „aus“. Am Ende kommt einmal „aus“.

- **Keine Inhalte:** Vom Claude-Ordner wird nur angeschaut, wann zuletzt eine Session-Datei geändert wurde.
- **Signiert:** Ohne den Raum-Code kann niemand einen Bro vortäuschen, auch ntfy.sh nicht.
- **Nichts wird ausgeführt:** Empfangenes wird nur geprüft. Es kann höchstens das Bild umschalten.
- **Der Code bleibt bei euch:** Er liegt nur für dich lesbar in `~/.config/claude-vibe-bro/room` und wird nie gesendet.

ntfy.sh sieht aber deine IP-Adresse und wann du aktiv bist. Wer den Raum-Code hat, sieht das „wann“ auch.

## Gut zu wissen

- Nach 5 Minuten ohne Claude-Aktivität giltst du als weg.
- Der zweite Clawd kommt oder geht mit bis zu etwa 30 Sekunden Verzögerung.
- Beide PCs brauchen eine halbwegs richtige Uhrzeit.

Test: `python3 test.py`. Bilder neu zeichnen: `python3 make-sprites.py` (braucht Pillow).

Inoffizielles Fanprojekt, nicht von Anthropic.
