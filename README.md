# PraxisRecall

Webbasierte Praxisverwaltung mit regelbasiertem Recall-System für kleine Hausarztpraxen. Prototyp im Rahmen des Portfolios DLMCSPSE01_D „Projekt: Software Engineering“ (IU Internationale Hochschule). Die Anwendung arbeitet ausschließlich mit synthetischen Testdaten und ist nicht für den klinischen Einsatz bestimmt.

**Stand:** Phase 2, Iterationen 1 und 2 – Iteration 1: Anmeldung mit Rollen, Sitzungsablauf, Kontosperre, Rechteprüfung nach der Rechtematrix, CSRF-Schutz, Benutzerverwaltung, Zugriffsprotokoll, Änderungshistorie Stammdaten mit Patientensuche und Einwilligungen sowie die Krankenakte mit Übersicht, Diagnosen, Allergien, Medikation, Vitalwerten, Impfungen und Vorsorge. Dazu kommen die Änderungshistorie jeder Akte mit allen Versionen eines Eintrags und der Export der Akte als JSON-Datei. Iteration 2: Sprechzeiten, Terminvergabe mit Konfliktprüfung und der Kalender mit Tages- und Wochenansicht, die Recall-Prüfung mit Fälligkeitsübersicht, fälligen Maßnahmen in der Akte, Termin aus einem Hinweis und Verwaltung der Recall-Regeln, synthetische Testdaten beim ersten Start, Datensicherung und Wiederherstellung (NFA-17), die Liste der zuletzt geöffneten Akten in der Navigation (Ä-33), die Dokumentation abgelehnter Maßnahmen mit Wiedervorlage (US-31), der Medikationsplan zum Ausdrucken oder Speichern als PDF (US-26), Tastenkürzel für die Bereiche der Navigation, je Konto abschaltbar (Ä-05), Rauchen und Alkohol mit Verlauf und Packungsjahren (US-24) sowie die Familienanamnese mit Verwandten 1. und 2. Grades (US-25) im Register „Anamnese“.

## Programmpaket starten

1. `PraxisRecall-windows.zip` auf der Seite „Releases“ des Repositorys herunterladen und entpacken. Der Stand der Übergabe von Phase 2 trägt den Namen `phase-2`.
2. `PraxisRecall\PraxisRecall.exe` per Doppelklick starten. Ein Konsolenfenster zeigt Adresse und Datenpfad, der Browser öffnet die Startseite.
3. Zum Beenden das Konsolenfenster schließen.

Die Daten liegen unter `%LOCALAPPDATA%\PraxisRecall`, außerhalb des Programmordners. Ein neues Programmpaket kann den alten Programmordner daher ersetzen, ohne dass Daten verloren gehen. Weil die Programmdatei nicht signiert ist, kann Windows SmartScreen beim ersten Start warnen; „Weitere Informationen“ und „Trotzdem ausführen“ starten das Programm.

## Testzugänge

Beim ersten Start legt PraxisRecall je Rolle einen Testzugang an (US-21), mit den Testdaten außerdem die zweite Ärztin und zwei weitere MFA. So entspricht das Team der Praxis aus den Personas: zwei Ärztinnen, drei MFA und die Administration. Angemeldet wird mit `vorname.nachname`; alle verwenden das Passwort `PraxisRecall-Test`.

| Benutzername | Person | Rolle |
|---|---|---|
| `sabine.keller` | Dr. Sabine Keller | Ärzt:in |
| `miriam.lang` | Dr. Miriam Lang | Ärzt:in (aus den Testdaten) |
| `laura.weber` | Laura Weber | MFA |
| `jana.roth` | Jana Roth | MFA (aus den Testdaten) |
| `selin.arslan` | Selin Arslan | MFA (aus den Testdaten) |
| `thomas.brandt` | Thomas Brandt | Administration |

Testzugänge müssen ihr Passwort nicht ändern (US-17). Nach fünf Fehlversuchen ist die Anmeldung für 15 Minuten gesperrt; die Administration kann die Sperre in der Benutzerverwaltung vorzeitig aufheben. Nach 15 Minuten ohne Aktivität endet die Sitzung (US-01, NFA-05). Neue Passwörter brauchen mindestens 12 Zeichen und dürfen nicht dem Benutzernamen entsprechen; Passphrasen mit Leerzeichen sind erlaubt.

## Testdaten

Beim ersten Start mit einem leeren Datenverzeichnis erzeugt PraxisRecall synthetische Testdaten relativ zum aktuellen Datum (US-21):

- 60 erfundene Personen jeden Alters mit Diagnosen, Medikation, Allergien, Vitalwerten, Impfungen, Vorsorgeuntersuchungen und Einwilligungen, bei den meisten Erwachsenen auch mit Angaben zu Rauchen und Alkohol (US-24), bei etwa zwei Dritteln mit Familienanamnese, teils als „keine bekannt“ (US-25); jeder Eintrag steht auch in der Änderungshistorie.
- Das Praxisteam der Personas: Dr. Lang als zweite Ärztin, Jana Roth und Selin Arslan als weitere MFA; die drei MFA teilen sich Terminvergabe und Dokumentation am Empfang tageweise.
- Sprechzeiten von Dr. Keller und Dr. Lang, Termine von vier Wochen zurück bis zum Ende der folgenden Woche, ohne Überschneidungen und ohne Termine an gesetzlichen Feiertagen in Berlin; vergangene Termine sind abgeschlossen, einzelne abgesagt.
- Fällige, überfällige und eingeplante Maßnahmen sowie fehlende Impfungen („Daten unvollständig“).
- Einige nach Aufklärung abgelehnte Maßnahmen mit Wiedervorlage, eine davon mit bereits erreichter Wiedervorlage (US-31).

E-Mail-Adressen verwenden die Beispieldomain `example.org`, Telefonnummern den Berliner Bereich 030 23125 000 bis 999, den die Bundesnetzagentur für Medienproduktionen bereitstellt. Ein fester Startwert macht die Daten reproduzierbar; die Personen sind an jedem Starttag dieselben, nur die Datumsangaben richten sich nach dem Tag. Ein weiterer Start ändert die Daten nicht; neue Testdaten entstehen mit einem neuen, leeren Datenverzeichnis (siehe Umgebungsvariablen). Die Antwortzeiten nach NFA-15 misst `.\.venv\Scripts\python.exe -m pytest tests\performance -s` mit 1.000 Personen. Den Betrieb mit mehreren Sitzungen (NFA-25) misst `tests\performance\test_concurrent_sessions.py` gegen einen echten Server mit den Threads des Programmpakets: zehn Sitzungen (vier ärztliche, fünf MFA, eine Administration) arbeiten gleichzeitig mit 10.000 Personen und drei Sekunden Denkpause zwischen zwei Klicks; je Seite muss das 95. Perzentil die Grenzen von NFA-15 einhalten. Der Test läuft nur, wenn `PRAXISRECALL_LOAD_SESSIONS` gesetzt ist (z. B. `$env:PRAXISRECALL_LOAD_SESSIONS = "10"`); `PRAXISRECALL_LOAD_PATIENTS`, `PRAXISRECALL_LOAD_ROUNDS` und `PRAXISRECALL_LOAD_THINK` ändern Personen, Runden und Denkpause.

## Datensicherung

Im Dialog „Datensicherung“ erstellt die Administration eine vollständige Kopie der Datenbank in einem Sicherungsordner, am besten auf einem anderen Laufwerk wie einer USB-Festplatte oder einem Netzlaufwerk (NFA-17). Jede Sicherung ist eine einzelne Datei `praxisrecall-sicherung-JJJJ-MM-TT-hhmmss.db`; die Arbeitsplätze arbeiten währenddessen weiter. Liegt der Ordner auf dem Laufwerk der Praxisdaten, weist der Dialog darauf hin.

Jede Sicherung der Liste lässt sich wiederherstellen. PraxisRecall prüft die Datei, sichert vorher automatisch den aktuellen Stand (`…-vor-wiederherstellung.db`) und ersetzt dann alle Daten im laufenden Betrieb; danach melden sich alle neu an. Sicherungen einer früheren Programmversion werden dabei auf den aktuellen Stand gebracht (AE-31, AE-33). Sicherungen enthalten alle Patientendaten unverschlüsselt und gehören auf geschützte Datenträger.

## Tastenkürzel

Eine einzelne Taste öffnet einen Bereich der Navigation: `H` Heute, `P` Patient:innen, `K` Kalender, `F` Fälligkeiten, für die Administration `B` Benutzer, `R` Recall-Regeln, `Z` Zugriffsprotokoll und `D` Datensicherung. In Feldern und Auswahllisten schreibt die Taste wie gewohnt; `Esc` verlässt das Feld. Unter „Tastenkürzel“ (unter dem eigenen Namen in der Navigation) schaltet jede Person die Kürzel für ihr Konto aus und wieder ein, etwa bei Spracheingabe (WCAG 2.2, Erfolgskriterium 2.1.4; AE-38).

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
| Tests mit Abdeckung (mindestens 80 %, NFA-22) | `.\.venv\Scripts\python.exe -m pytest --cov` |
| Codeprüfung (PEP 8, PEP 257, Sicherheit) | `.\.venv\Scripts\python.exe -m ruff check .` |
| Formatierung | `.\.venv\Scripts\python.exe -m ruff format .` |
| Programmpaket bauen | `.\.venv\Scripts\python.exe scripts\build_exe.py` |
| Schwachstellenprüfung (NFA-09; sonst in der CI) | `.\.venv\Scripts\python.exe -m pip install pip-audit==2.10.1`, dann `.\.venv\Scripts\python.exe -m pip_audit -r requirements.txt --no-deps --disable-pip` |
| Kanban-Board anlegen und ergänzen | `.\.venv\Scripts\python.exe scripts\create_board.py` |
| Abnahmen im Kanban-Board eintragen | `.\.venv\Scripts\python.exe scripts\record_acceptance.py` |

Das Programmpaket entsteht in `dist\PraxisRecall\` und als `dist\PraxisRecall-windows.zip`. PyInstaller baut immer für das Betriebssystem, auf dem es läuft; das Windows-Paket entsteht also unter Windows. Den Ablauf des Auslieferungstests beschreibt `docs/auslieferungstest.md`.

### Umgebungsvariablen

| Variable | Bedeutung |
|---|---|
| `PRAXISRECALL_DATA_DIR` | Anderes Datenverzeichnis, z. B. für Versuche mit leerer Datenbank |
| `PRAXISRECALL_PORT` | Bevorzugter Port (Standard 5000) |
| `PRAXISRECALL_NO_BROWSER` | `1` = Browser beim Start nicht öffnen |
| `PRAXISRECALL_NO_TEST_DATA` | `1` = beim ersten Start keine Testdaten erzeugen |
| `PRAXISRECALL_TEST_PATIENTS` | Zahl der Personen in den Testdaten, 50 bis 10.000 (Standard 60) |
| `PRAXISRECALL_LOAD_PATIENTS` | Zahl der Personen der Messung in `tests\performance` (Standard 1.000) |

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
  performance/   Messung der Antwortzeiten (NFA-15)
docs/            Entscheidungslog, Auslieferungstest, Projektdokumente
scripts/         Build des Programmpakets, Kanban-Board und Abnahmen
packaging/       Programmsymbol
```

## Dokumentation

- `docs/entscheidungen.md` – Architektur- und Technologieentscheidungen (AE-01 bis AE-41)
- `docs/aenderungen.md` – Änderungen an Anforderungen und Spezifikation gegenüber Phase 1
- `docs/auslieferungstest.md` – Prüfprotokoll des Windows-Auslieferungstests
- `docs/nachweise/kontrastpruefung.md` – Kontrastprüfung aller Seiten (NFA-13)
- `docs/nachweise/seitenwechsel.md` – Messung des ruhigen Seitenwechsels (Ä-30)
- `docs/nachweise/eingabehilfe.md` – Prüfung der Eingabehilfe für Datum und Uhrzeit (Ä-31)
- `docs/nachweise/tastenkuerzel.md` – Prüfung der Tastenkürzel mit echten Tastendrücken (Ä-05)
- `docs/nachweise/lasttest.md` – Messung mit 10.000 Personen und zehn gleichzeitigen Sitzungen (NFA-25, AE-41)
- `docs/diagrams/README.md` – Quellen aller Abbildungen der Projektdokumente und ihre Reproduktion
- `docs/abgaben/` – Dokumente der Übergaben als PDF
- `THIRD_PARTY_NOTICES.md` – verwendete Bibliotheken, Werkzeuge, Schriften und ihre Lizenzen

Konventionen nach NFA-23: Bezeichner, Kommentare und Docstrings englisch, Texte der Oberfläche deutsch.
