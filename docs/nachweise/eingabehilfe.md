# Prüfung: Eingabehilfe für Datum und Uhrzeit (Ä-31)

Durchgeführt am: 09.12.2026
Werkzeug: Google Chrome (gesteuert mit Playwright), echte Tastatureingaben in die Formulare von PraxisRecall, angemeldet als Ärztin

## Ergebnis

| Dialog | Eingabe | Anzeige |
| --- | --- | --- |
| Termin anlegen, Datum | 09122026 | 09.12.2026 |
| Termin anlegen, Beginn | 830 | 08:30 |
| Termin anlegen, Beginn | 1415 | 14:15 |
| Termin anlegen, Datum | 2026-12-09 eingefügt | 09.12.2026 |
| Patient:in anlegen, Geburtsdatum | 19041983 | 19.04.1983 |
| Patient:in anlegen, Geburtsdatum | 1.4.1983 | 01.04.1983 |
| Sprechzeiten, Beginn | 745 | 07:45 |
| Sprechzeiten, Ende | 17.30 | 17:30 |
| Vitalwerte, Gemessen am | 8122026 | 08.12.2026 |
| Vitalwerte, Uhrzeit | 0905 | 09:05 |
| Medikation, Enddatum | 0912, dann Rücktaste | 09.12 (der gelöschte Punkt kommt nicht zurück) |
| Medikation, Enddatum | 0912, Rücktaste, 2 | 09.12.2 |
| Medikation, Startdatum | erste Ziffer von 09.12.2026 durch 1 ersetzt | 19.12.2026 (Eingabe mitten im Text bleibt unverändert) |
| Medikation | Startdatum 01122026, speichern | gespeichert mit 01.12.2026 |

Alle Fälle verhielten sich wie erwartet; die Konsole zeigte keine Fehler. Ein automatischer Test (`tests/integration/test_input_formats.py`) prüft zusätzlich, dass jedes Datums- und Uhrzeitfeld der Dialoge die Markierung trägt, auf die die Eingabehilfe reagiert, und dass das Suchfeld ausgenommen ist.
