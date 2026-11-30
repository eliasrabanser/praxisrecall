# Auslieferungstest (AP 2.3)

Der Test prüft früh im Projekt die Risiken R03 (Start unter Windows) und R12 (Datenverlust) sowie NFA-07, NFA-19 und NFA-24.

**Vorbereitung:** `.\.venv\Scripts\python.exe scripts\build_exe.py` erzeugt `dist\PraxisRecall-windows.zip`.

| Nr. | Schritt | Erwartetes Ergebnis | Tatsächliches Ergebnis |
|---|---|---|---|
| A1 | ZIP an einen anderen Ort entpacken, `PraxisRecall.exe` per Doppelklick starten | Konsolenfenster mit Adresse; Browser öffnet die Startseite mit „Programmpaket (PyInstaller)“ und „Starts bisher 1“; Datenverzeichnis unter `%LOCALAPPDATA%\PraxisRecall` | Bestanden. Programmordner `C:\Test\PraxisRecall`, Datenverzeichnis `C:\Users\…\AppData\Local\PraxisRecall` |
| A2 | Konsolenfenster schließen, Programm erneut starten | Server wieder auf Port 5000, „Starts bisher 2“ | Bestanden |
| A3 | Bei laufendem Server `PraxisRecall.exe` ein zweites Mal starten | Kein zweiter Server; Meldung „läuft bereits“, Browser öffnet die laufende Instanz | Bestanden |
| A4 | Prozess im Task-Manager beenden, danach neu starten | „Starts bisher 3“, keine Fehlermeldung | Bestanden |
| A5 | Programmordner löschen, ZIP erneut entpacken (simuliertes Update), starten | „Starts bisher 4“, „Erster Start“ unverändert | Bestanden. „Starts bisher 4“, erster Start unverändert 30.11.2026, 10:13 Uhr |
| A6 | Startseite in Edge, Chrome und Firefox öffnen | Vollständige Darstellung mit IBM-Plex-Schriften in allen Browsern | Bestanden in Edge; Chrome und Firefox nicht getestet |
| A7 | In der Eingabeaufforderung `netstat -ano \| findstr :5000` ausführen | Als lokale Adresse nur `127.0.0.1:5000` im Zustand ABHÖREN (LISTENING), nicht `0.0.0.0:5000` | Bestanden. Lokal nur `127.0.0.1:5000` im Zustand ABHÖREN; die übrigen Einträge sind bereits geschlossene Verbindungen im Zustand WARTEND (TIME_WAIT) |

**Durchgeführt am:** 30.11.2026 &nbsp; **Windows-Version:** Windows 11, Version 25H2 &nbsp; **Gesamtergebnis:** bestanden (A6 nur in Edge, siehe Hinweise)

**Nachweise:**

- `docs/nachweise/auslieferungstest-statusseite.png` – Statusseite nach A5
- `docs/nachweise/auslieferungstest-konsole.png` – Konsolenfenster des Programmpakets
- `docs/nachweise/auslieferungstest-netstat.png` – Ausgabe von A7

**Hinweise und Abweichungen:**

- Durchführung auf dem Entwicklungsrechner; das Programmpaket nutzt das dort installierte Python nicht.
- Kein SmartScreen-Hinweis beim ersten Start.
- A6 nur in Edge durchgeführt; Chrome und Firefox werden im Systemtest der Phase 3 nachgeholt.
