# PraxisRecall

Webbasierte Praxisverwaltung mit regelbasiertem Recall-System für kleine Hausarztpraxen. Prototyp im Rahmen des Portfolios DLMCSPSE01_D „Projekt: Software Engineering“ (IU Internationale Hochschule). Die Anwendung arbeitet ausschließlich mit synthetischen Testdaten und ist nicht für den klinischen Einsatz bestimmt.

**Stand:** Phase 2, Iteration 1 – Anmeldung mit Rollen, Sitzungsablauf, Kontosperre, Rechteprüfung nach der Rechtematrix, CSRF-Schutz, Benutzerverwaltung, Zugriffsprotokoll, Änderungshistorie Stammdaten mit Patientensuche und Einwilligungen sowie die Krankenakte mit Übersicht, Diagnosen, Allergien, Medikation, Vitalwerten, Impfungen und Vorsorge. Dazu kommen die Änderungshistorie jeder Akte mit allen Versionen eines Eintrags und der Export der Akte als JSON-Datei. Aus Iteration 2 sind Sprechzeiten, Terminvergabe mit Konfliktprüfung und der Kalender mit Tages- und Wochenansicht umgesetzt, dazu die Recall-Prüfung mit Fälligkeitsübersicht, fälligen Maßnahmen in der Akte, Termin aus einem Hinweis und Verwaltung der Recall-Regeln. Die Testdaten folgen.

## Programmpaket starten

1. `PraxisRecall-windows.zip` entpacken.
2. `PraxisRecall\PraxisRecall.exe` per Doppelklick starten. Ein Konsolenfenster zeigt Adresse und Datenpfad, der Browser öffnet die Startseite.
3. Zum Beenden das Konsolenfenster schließen.

Die Daten liegen unter `%LOCALAPPDATA%\PraxisRecall`, außerhalb des Programmordners. Ein neues Programmpaket kann den alten Programmordner daher ersetzen, ohne dass Daten verloren gehen. Weil die Programmdatei nicht signiert ist, kann Windows SmartScreen beim ersten Start warnen; „Weitere Informationen“ und „Trotzdem ausführen“ starten das Programm.

## Testzugänge

Beim ersten Start legt PraxisRecall je Rolle einen Testzugang an (US-21). Alle verwenden das Passwort `PraxisRecall-Test`.

| Benutzername | Person | Rolle |
|---|---|---|
| `keller` | Dr. Sabine Keller | Ärzt:in |
| `weber` | Laura Weber | MFA |
| `brandt` | Thomas Brandt | Administration |

Testzugänge müssen ihr Passwort nicht ändern (US-17). Nach fünf Fehlversuchen ist die Anmeldung für 15 Minuten gesperrt; die Administration kann die Sperre in der Benutzerverwaltung vorzeitig aufheben. Nach 15 Minuten ohne Aktivität endet die Sitzung (US-01, NFA-05). Neue Passwörter brauchen mindestens 12 Zeichen und dürfen nicht dem Benutzernamen entsprechen; Passphrasen mit Leerzeichen sind erlaubt.

## Entwicklung

Voraussetzungen: Windows 10/11, Python 3.14, Git. Einrichtung in PowerShell im Projektordner:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

`requirements-dev.txt` installiert alle Abhängigkeiten in exakten Versionen und PraxisRecall selbst im Bearbeitungsmodus. In VS Code danach „Python: Select Interpreter“ → `.venv` wählen; Tests erscheinen in der Testansicht.

| Aufgabe | Befehl |
|---|---|
| Anwendung starten | `.\.venv\Scripts\python.exe -m praxisrecall` |
| Tests | `.\.venv\Scripts\python.exe -m pytest` |
| Tests mit Abdeckung | `.\.venv\Scripts\python.exe -m pytest --cov` |
| Codeprüfung (PEP 8, PEP 257, Sicherheit) | `.\.venv\Scripts\python.exe -m ruff check .` |
| Formatierung | `.\.venv\Scripts\python.exe -m ruff format .` |
| Programmpaket bauen | `.\.venv\Scripts\python.exe scripts\build_exe.py` |

Das Programmpaket entsteht in `dist\PraxisRecall\` und als `dist\PraxisRecall-windows.zip`. PyInstaller baut immer für das Betriebssystem, auf dem es läuft; das Windows-Paket entsteht also unter Windows. Den Ablauf des Auslieferungstests beschreibt `docs/auslieferungstest.md`.

### Umgebungsvariablen

| Variable | Bedeutung |
|---|---|
| `PRAXISRECALL_DATA_DIR` | Anderes Datenverzeichnis, z. B. für Versuche mit leerer Datenbank |
| `PRAXISRECALL_PORT` | Bevorzugter Port (Standard 5000) |
| `PRAXISRECALL_NO_BROWSER` | `1` = Browser beim Start nicht öffnen |

## Projektstruktur

```
src/praxisrecall/
  web/           Darstellung: Flask-Views, Templates, Stylesheet, Schriften
  services/      Anwendungsfälle mit Transaktionsgrenzen
  domain/        Geschäftsregeln ohne Framework-Abhängigkeit
  persistence/   Datenbank, Unit of Work, optimistisches Sperren
  launcher.py    Start des Servers (Doppelklick)
  config.py      Einstellungen und Datenverzeichnis
tests/
  unit/          Unit-Tests
  integration/   Integrationstests mit echter Datenbank
docs/            Entscheidungslog, Auslieferungstest, Projektdokumente
scripts/         Build des Programmpakets
packaging/       Programmsymbol
```

## Dokumentation

- `docs/entscheidungen.md` – Architektur- und Technologieentscheidungen (AE-01 bis AE-09)
- `docs/auslieferungstest.md` – Prüfprotokoll des Windows-Auslieferungstests
- `THIRD_PARTY_NOTICES.md` – verwendete Bibliotheken, Werkzeuge, Schriften und ihre Lizenzen

Konventionen nach NFA-23: Bezeichner, Kommentare und Docstrings englisch, Texte der Oberfläche deutsch.
