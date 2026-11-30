# Auslieferungstest (AP 2.3)

Der Test prüft früh im Projekt die Risiken R03 (Start unter Windows) und R12 (Datenverlust) sowie NFA-07, NFA-19 und NFA-24. Am besten auf einem Windows-System ohne Python durchführen, etwa in der Windows-Sandbox (Windows 10/11 Pro, Enterprise oder Education).

**Vorbereitung:** `.\.venv\Scripts\python.exe scripts\build_exe.py` erzeugt `dist\PraxisRecall-windows.zip`.

| Nr. | Schritt | Erwartetes Ergebnis | Tatsächliches Ergebnis |
|---|---|---|---|
| A1 | ZIP an einen anderen Ort entpacken, `PraxisRecall.exe` per Doppelklick starten | Konsolenfenster mit Adresse; Browser öffnet die Startseite mit „Programmpaket (PyInstaller)“ und „Starts bisher 1“; Datenverzeichnis unter `%LOCALAPPDATA%\PraxisRecall` | |
| A2 | Konsolenfenster schließen, Programm erneut starten | Server wieder auf Port 5000, „Starts bisher 2“ | |
| A3 | Bei laufendem Server `PraxisRecall.exe` ein zweites Mal starten | Kein zweiter Server; Meldung „läuft bereits“, Browser öffnet die laufende Instanz | |
| A4 | Prozess im Task-Manager beenden, danach neu starten | „Starts bisher 3“, keine Fehlermeldung | |
| A5 | Programmordner löschen, ZIP erneut entpacken (simuliertes Update), starten | „Starts bisher 4“, „Erster Start“ unverändert | |
| A6 | Startseite in Edge, Chrome und Firefox öffnen | Vollständige Darstellung mit IBM-Plex-Schriften in allen Browsern | |
| A7 | In PowerShell `netstat -ano \| findstr :5000` ausführen | Nur `127.0.0.1:5000` im Zustand LISTENING, keine Adresse `0.0.0.0` | |

**Durchgeführt am:** &nbsp; **Windows-Version:** &nbsp; **Gesamtergebnis:**

**Hinweise und Abweichungen** (z. B. SmartScreen-Warnung, Virenscanner, Startdauer):
