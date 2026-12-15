# Messung: Betrieb mit zehn gleichzeitigen Sitzungen (NFA-25, AE-41)

Durchgeführt am: 15.12.2026
Werkzeug: `tests/performance/test_concurrent_sessions.py` mit echtem Server (Waitress mit den acht Threads des Programmpakets) und zehn HTTP-Sitzungen mit eigenen Cookies, wie zehn Browser
Daten: Testdaten mit 10.000 Personen, 121.122 Einträgen und 771 Terminen (US-21), Uhr des Tests auf dem 01.12.2026

## Ablauf

Zehn Sitzungen melden sich an und arbeiten dann gleichzeitig, jede fünf Runden lang: vier ärztliche Sitzungen (je zwei mit `sabine.keller` und `miriam.lang`), fünf MFA-Sitzungen (je zwei mit `laura.weber` und `jana.roth`, eine mit `selin.arslan`) und eine der Administration (`thomas.brandt`).

- Ärztliche Runde: Startseite, Suche nach einem Nachnamen, Akte einer zufälligen Person mit Übersicht, Diagnosen, Medikation, Anamnese und Änderungshistorie, dann Vitalwerte erfassen (Formular und Speichern).
- MFA-Runde: Startseite, Fälligkeiten, Suche, Akte (Übersicht), Kalender (Woche), dann Vitalwerte erfassen.
- Runde der Administration: Zugriffsprotokoll, Benutzerverwaltung, Recall-Regeln.

Zwischen zwei Klicks wartet jede Sitzung wie eine lesende Person, im Mittel drei Sekunden (gleichverteilt zwischen 1,5 und 4,5 s). Ein zweiter Lauf mit einer Sekunde verdreifacht die Klickrate und zeigt die Reserve. Gemessen wird jede Anfrage einschließlich Weiterleitung; Kriterium ist das 95. Perzentil je Seite gegen die Grenzen von NFA-15 (Seiten 2 s, Fälligkeiten 5 s). Aufruf unter Windows:

```powershell
$env:PRAXISRECALL_LOAD_SESSIONS = "10"
.\.venv\Scripts\python.exe -m pytest tests\performance\test_concurrent_sessions.py -s
$env:PRAXISRECALL_LOAD_THINK = "1"
.\.venv\Scripts\python.exe -m pytest tests\performance\test_concurrent_sessions.py -s
Remove-Item Env:PRAXISRECALL_LOAD_SESSIONS, Env:PRAXISRECALL_LOAD_THINK
```

## Erste Messung auf dem Windows-Rechner

95. Perzentil je Seite vor AE-41, fett über der Grenze:

| Seite | Grenze | 3 s | 1 s |
| --- | --- | --- | --- |
| Startseite | 2 s | 1.353 ms | 1.180 ms |
| Suche nach Name | 2 s | 410 ms | 534 ms |
| Akte: Übersicht | 2 s | 1.713 ms | **2.850 ms** |
| Akte: Diagnosen | 2 s | 1.576 ms | 1.549 ms |
| Akte: Medikation | 2 s | 1.485 ms | **4.401 ms** |
| Akte: Anamnese | 2 s | **2.040 ms** | **2.427 ms** |
| Akte: Änderungshistorie | 2 s | 381 ms | **5.569 ms** |
| Vitalwerte: Formular | 2 s | 574 ms | **2.968 ms** |
| Vitalwerte: Speichern | 2 s | 62 ms | 520 ms |
| Kalender: Woche | 2 s | 154 ms | 686 ms |
| Fälligkeiten | 5 s | 3.810 ms | **5.114 ms** |
| Benutzerverwaltung | 2 s | 477 ms | 290 ms |
| Recall-Regeln | 2 s | 442 ms | 445 ms |
| Zugriffsprotokoll | 2 s | 39 ms | 354 ms |
| Anmeldung | 2 s | 1.185 ms | 1.124 ms |

Beide Läufe bestehen nicht. Die Mediane der Aktenseiten liegen zwischen 21 und 368 ms, die der Fälligkeiten bei 1,7 bzw. 2,2 s; einzelne Aufrufe warten aber mehrere Sekunden.

## Ursache

Die Fälligkeitsübersicht prüfte alle 10.000 Akten in einer schreibenden Unit of Work (BEGIN IMMEDIATE, AE-04) und hielt die Schreibsperre von SQLite dabei rund eine Sekunde. Jeder Aktenaufruf schreibt einen Eintrag ins Zugriffsprotokoll (NFA-03) und musste so lange warten; öffneten mehrere MFA die Übersicht kurz nacheinander, summierten sich die Wartezeiten. Gegenprobe im Container: derselbe Lauf mit einer Sekunde Denkpause, aber ohne Fälligkeiten, ergab für alle Aktenseiten höchstens 82 ms im 95. Perzentil.

Eine Prüfung in Teilschritten allein genügte nicht: Die Wartezeit auf BEGIN IMMEDIATE betrug dann im 95. Perzentil 730 ms, im Höchstfall 2,9 s. Wer bei SQLite auf die Sperre wartet, versucht es nach Pausen von bis zu 100 ms erneut und verliert gegen die Prüfung, die die Sperre nach jedem Teilschritt sofort wieder nimmt. Mit der Warteschlange aus AE-41 sank die Wartezeit auf 1 ms im 95. Perzentil und 27 ms im Höchstfall.

## Messung im Container vor und nach AE-41

Derselbe Rechner (Linux, zwei Kerne), 95. Perzentil je Seite, fett über der Grenze:

| Seite | Grenze | 3 s vorher | 3 s nachher | 1 s vorher | 1 s nachher |
| --- | --- | --- | --- | --- | --- |
| Startseite | 2 s | 525 ms | 567 ms | 491 ms | 688 ms |
| Suche nach Name | 2 s | 234 ms | 150 ms | 344 ms | 375 ms |
| Akte: Übersicht | 2 s | 475 ms | 55 ms | **2.355 ms** | 251 ms |
| Akte: Diagnosen | 2 s | 148 ms | 39 ms | **2.248 ms** | 407 ms |
| Akte: Medikation | 2 s | 500 ms | 19 ms | 800 ms | 285 ms |
| Akte: Anamnese | 2 s | 375 ms | 36 ms | 697 ms | 173 ms |
| Akte: Änderungshistorie | 2 s | 1.369 ms | 36 ms | **3.187 ms** | 58 ms |
| Vitalwerte: Formular | 2 s | 33 ms | 38 ms | 1.477 ms | 299 ms |
| Vitalwerte: Speichern | 2 s | 25 ms | 30 ms | 36 ms | 224 ms |
| Kalender: Woche | 2 s | 45 ms | 42 ms | 175 ms | 185 ms |
| Fälligkeiten | 5 s | 1.729 ms | 1.902 ms | 3.240 ms | 2.881 ms |
| Benutzerverwaltung | 2 s | 50 ms | 11 ms | 30 ms | 21 ms |
| Recall-Regeln | 2 s | 31 ms | 29 ms | 48 ms | 18 ms |
| Zugriffsprotokoll | 2 s | 44 ms | 130 ms | 154 ms | 96 ms |
| Anmeldung | 2 s | 929 ms | 917 ms | 839 ms | 894 ms |

Nach AE-41 bestehen beide Läufe. Die Aktenseiten liegen bei drei Sekunden Denkpause im 95. Perzentil bei höchstens 55 ms, bei einer Sekunde bei höchstens 407 ms. Die Fälligkeiten brauchen im Median 1,2 bzw. 1,9 s, weil ihre Teilschritte nun anderen Schreibzugriffen den Vortritt lassen. Eine einzelne Sitzung braucht für die Fälligkeiten bei 10.000 Personen 0,82 statt 0,75 s (NFA-15, `tests/performance/test_response_times.py`), bei 1.000 Personen 78 ms. Die Anmeldung dauert wegen der absichtlich aufwendigen Passwortprüfung (NFA-01, AE-11) bis zu 0,9 s.

## Messung auf dem Windows-Rechner nach AE-41

Lauf nach dem Prüfkriterium mit drei Sekunden Denkpause, 95. Perzentil je Seite, zum Vergleich der Lauf vor AE-41, fett über der Grenze:

| Seite | Grenze | vor AE-41 | nach AE-41 |
| --- | --- | --- | --- |
| Startseite | 2 s | 1.353 ms | 1.428 ms |
| Suche nach Name | 2 s | 410 ms | 210 ms |
| Akte: Übersicht | 2 s | 1.713 ms | 82 ms |
| Akte: Diagnosen | 2 s | 1.576 ms | 95 ms |
| Akte: Medikation | 2 s | 1.485 ms | 103 ms |
| Akte: Anamnese | 2 s | **2.040 ms** | 74 ms |
| Akte: Änderungshistorie | 2 s | 381 ms | 54 ms |
| Vitalwerte: Formular | 2 s | 574 ms | 38 ms |
| Vitalwerte: Speichern | 2 s | 62 ms | 97 ms |
| Kalender: Woche | 2 s | 154 ms | 69 ms |
| Fälligkeiten | 5 s | 3.810 ms | 2.208 ms |
| Benutzerverwaltung | 2 s | 477 ms | 26 ms |
| Recall-Regeln | 2 s | 442 ms | 21 ms |
| Zugriffsprotokoll | 2 s | 39 ms | 40 ms |
| Anmeldung | 2 s | 1.185 ms | 1.074 ms |

Der Lauf besteht; damit ist das Prüfkriterium von NFA-25 erfüllt. Die Aktenseiten liegen im 95. Perzentil bei höchstens 103 ms (vorher bis 2.040 ms), die Fälligkeiten bei 2,2 s (vorher 3,8 s) mit einem Median von 1,1 s. Am knappsten unter ihrer Grenze bleibt die Startseite mit 1,4 s; die Anmeldung braucht wegen der Passwortprüfung bis zu 1,2 s.

Dazu zwei Läufe mit einer Sekunde Denkpause, also der dreifachen Klickrate von NFA-25, ebenfalls mit dem Lauf vor AE-41 zum Vergleich:

| Seite | Grenze | vor AE-41 | nach AE-41, Lauf 1 | nach AE-41, Lauf 2 |
| --- | --- | --- | --- | --- |
| Startseite | 2 s | 1.180 ms | 1.366 ms | 1.675 ms |
| Suche nach Name | 2 s | 534 ms | 272 ms | 357 ms |
| Akte: Übersicht | 2 s | **2.850 ms** | 342 ms | 165 ms |
| Akte: Diagnosen | 2 s | 1.549 ms | 157 ms | 279 ms |
| Akte: Medikation | 2 s | **4.401 ms** | 132 ms | 1.225 ms |
| Akte: Anamnese | 2 s | **2.427 ms** | 162 ms | 36 ms |
| Akte: Änderungshistorie | 2 s | **5.569 ms** | 77 ms | 251 ms |
| Vitalwerte: Formular | 2 s | **2.968 ms** | 195 ms | 79 ms |
| Vitalwerte: Speichern | 2 s | 520 ms | 112 ms | 80 ms |
| Kalender: Woche | 2 s | 686 ms | 314 ms | 68 ms |
| Fälligkeiten | 5 s | **5.114 ms** | 3.268 ms | 4.743 ms |
| Benutzerverwaltung | 2 s | 290 ms | 171 ms | 185 ms |
| Recall-Regeln | 2 s | 445 ms | 455 ms | 305 ms |
| Zugriffsprotokoll | 2 s | 354 ms | 293 ms | 457 ms |
| Anmeldung | 2 s | 1.124 ms | 1.047 ms | 1.498 ms |

Beide Läufe bestehen. Die Aktenseiten liegen im 95. Perzentil bei höchstens 342 ms bzw. 1.225 ms (vorher bis 5.569 ms), die Fälligkeiten brauchen im Median 1,2 s statt 2,2 s und im Höchstfall 4,3 bzw. 4,9 s. Am knappsten unter ihrer Grenze bleiben die Startseite mit 1,7 s und die Fälligkeiten mit 4,7 s im 95. Perzentil. Auch bei dreifacher Klickrate hält die Anwendung damit die Grenzen ein.

