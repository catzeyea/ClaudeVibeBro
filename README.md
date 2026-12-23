# ClaudeVibeBro ⛄

Ein kleiner Clawd spielt oben in deiner [Waybar](https://github.com/Alexays/Waybar) im Schnee.
Arbeiten du und dein Bro gleichzeitig mit Claude Code oder habt die Claude Desktop App offen, treffen sich eure Clawds da oben:
winken, bockspringen, Schneemann bauen. Was sie treiben, wird jedes Mal neu gewürfelt.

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

**Ohne Code verschicken:** Der Erste startet `./install.py --open` und gibt seinem Raum einen Namen.
Der Zweite tippt bei `./install.py` ein `s` und wählt den Raum aus. Beide sehen dann eine Zahl.
Vergleicht sie am Telefon oder im Voice-Chat und bestätigt nur, wenn sie gleich ist.

Den Code nur privat verschicken, er ist euer Schlüssel. Maus auf den Clawd zeigt, ob dein Bro da ist.

Der Clawd landet rechts neben deinen Workspaces, ohne Workspaces ganz links.
Vor jeder Änderung legt der Installer ein Backup an (`*.bak-vibebro`).
Update: `git pull && ./install.py`. Entfernen: `./install.py --uninstall`.

## Schneeball und Schneemann

Sag in Claude Code einfach „wirf meinen Bro ab“ (oder seinen Namen) oder „bau einen Schneemann“.
`/schneeball` und `/schneemann` gehen auch. Schneebälle fliegen nur auf Zuruf, nie von allein.
Bei dir geht es sofort los, dein Bro sieht es in bis zu 30 Sekunden. Er muss dafür gerade da sein.
Der Installer legt dafür zwei kleine Skills in `~/.claude/skills` an.

## Im Discord-Profil

![Lagerfeuer zu zweit](discord/duo.gif)

`./install.py --discord` zeigt in deinem Discord-Profil, was dein Clawd gerade treibt, mit animiertem Bild.
Dafür legst du einmal eine kostenlose Anwendung im Discord Developer Portal an, der Installer erklärt es.
Discord muss als App laufen.

**Beitreten-Knopf:** Klickt dein Bro in deinem Profil auf „Beitreten“, geht bei ihm Claude auf und er kommt in deinen Raum.
Seid ihr schon im selben Raum, öffnet sich nur sein Claude. Sonst fragt dich erst eine Benachrichtigung:
Klick drauf heißt ja, ignorieren heißt nein. Deine eigene Claude-Session ist davon nicht betroffen.
Dein Bro braucht ClaudeVibeBro und muss dieselbe Application ID eintragen.

Ausschalten: nochmal starten und nur Enter drücken.

## Was gesendet wird

Nur während du mit Claude Code arbeitest oder die Claude Desktop App offen ist, geht alle 5 Minuten eine Nachricht an [ntfy.sh](https://ntfy.sh):
eine anonyme ID, die Uhrzeit und „an“ oder „aus“. Am Ende kommt einmal „aus“, und pro Zuruf einmal „Wurf“ oder „Schneemann“.

- **Keine Inhalte:** Vom Claude-Ordner wird nur angeschaut, wann zuletzt eine Session-Datei geändert wurde.
  Von der Desktop App nur, ob sie läuft.
- **Signiert:** Ohne den Raum-Code kann niemand einen Bro vortäuschen, auch ntfy.sh nicht.
- **Nichts wird ausgeführt:** Empfangenes wird nur geprüft. Es kann höchstens das Bild umschalten.
- **Der Code bleibt bei euch:** Er liegt nur für dich lesbar in `~/.config/claude-vibe-bro/room`.
  Gesendet wird er nur, wenn du mit `--open` jemanden reinlässt, und dann verschlüsselt für genau diese Person.
- **Lobby ist öffentlich:** Mit `--open` kann jeder bis zu 10 Minuten lang den Raumnamen sehen und anklopfen.
  Auch der Name, den man beim Anklopfen angibt, ist nicht geheim. Ohne dein Ja kommt niemand rein.

- **Discord nur auf Wunsch:** Dann sehen andere in deinem Profil, dass du mit Claude arbeitest, seit wann,
  und ob dein Bro da ist, aber nicht wer er ist. Discord bekommt für den Beitreten-Knopf eine Einladung,
  aber nie den Raum-Code. Wer anklopft, schickt dir seinen Discord-Namen über ntfy.sh, für ntfy.sh lesbar.

ntfy.sh sieht aber deine IP-Adresse und wann du aktiv bist. Wer den Raum-Code hat, sieht das „wann“ auch.

## Gut zu wissen

- Nach 5 Minuten ohne Claude-Aktivität giltst du als weg, außer die Desktop App ist offen.
- Die Desktop App zählt auch, wenn sie nur im Hintergrund oder im Tray läuft.
- Der zweite Clawd kommt oder geht mit bis zu etwa 40 Sekunden Verzögerung.
- Zu dritt in einem Raum geht auch, oben sind aber höchstens zwei Clawds zu sehen.
  Ein Schneeball trifft dann alle anderen im Raum.
- Wechselst du per Beitreten den Raum, liegt der alte Code noch in `~/.config/claude-vibe-bro/room.alt`.
- Beide PCs brauchen eine halbwegs richtige Uhrzeit.

Test: `python3 test.py`. Bilder neu zeichnen: `python3 make-sprites.py` und `python3 make-gifs.py` (braucht Pillow).

Inoffizielles Fanprojekt, nicht von Anthropic.
