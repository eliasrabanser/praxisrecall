# Prüfung: Tastenkürzel der Navigation (Ä-05, AE-38)

Durchgeführt am: 10.12.2026
Werkzeug: Google Chrome (gesteuert mit Playwright), echte Tastendrücke auf den Seiten von PraxisRecall, angemeldet mit den Testzugängen der drei Rollen; Barrierefreiheit mit axe-core 4.14.1 (Regeln für WCAG 2.0, 2.1 und 2.2, Stufen A und AA)
Daten: Testdaten mit 60 Personen (AE-29), Datenbank vorher mit Schemaversion 11 angelegt und beim Start auf Version 12 gebracht

## Ergebnis

| Rolle | Ausgangslage und Eingabe | Erwartet | Ergebnis |
| --- | --- | --- | --- |
| Ärztin | Startseite, Taste K | Kalender öffnet sich | wie erwartet |
| Ärztin | Taste F | Fälligkeiten öffnen sich | wie erwartet |
| Ärztin | Taste P | Patientensuche öffnet sich, Fokus im Suchfeld | wie erwartet |
| Ärztin | „Kraft“ im Suchfeld tippen | Text steht im Feld, kein Bereichswechsel | wie erwartet |
| Ärztin | Esc im Suchfeld | Feld verlassen, „Kraft“ bleibt stehen | wie erwartet |
| Ärztin | danach Taste H | Startseite öffnet sich | wie erwartet |
| Ärztin | Umschalt+K (wirkt wie bei eingeschalteter Feststelltaste) | Kalender öffnet sich | wie erwartet |
| Ärztin | Kalender, Fokus in der Auswahlliste, Taste H | Auswahl in der Liste, kein Bereichswechsel | wie erwartet |
| Ärztin | Strg+K und Alt+H | kein Bereichswechsel | wie erwartet |
| Ärztin | „Patient:in anlegen“ mit ungespeicherter Eingabe, Taste K | Rückfrage „Ungespeicherte Änderungen“ (Ä-08), Seite bleibt | wie erwartet |
| Ärztin | bei offener Rückfrage Taste H | kein Bereichswechsel | wie erwartet |
| Ärztin | „Weiter bearbeiten“ | Eingabe bleibt erhalten | wie erwartet |
| Ärztin | „Termin anlegen“ als Seitenpanel, Fokus im ersten Feld, Esc | Panel schließt sich wie bisher | wie erwartet |
| Ärztin | Tastenkürzel (D16), „Tastenkürzel ausschalten“ | Meldung „Die Tastenkürzel sind ausgeschaltet.“, Navigation ohne Tasten | wie erwartet |
| Ärztin | danach Taste K | kein Bereichswechsel | wie erwartet |
| Ärztin | „Tastenkürzel einschalten“, danach Taste K | Kalender öffnet sich | wie erwartet |
| MFA | Taste P, direkt danach K | Patientensuche, „k“ steht im Suchfeld | wie erwartet |
| MFA | Rücktaste, Esc, dann K, F und H | Kalender, Fälligkeiten, Startseite | wie erwartet |
| MFA | Taste D | kein Bereichswechsel (kein Bereich der MFA) | wie erwartet |
| Administration | Tasten B, R, Z, D und H | Benutzer, Recall-Regeln, Zugriffsprotokoll, Datensicherung, Startseite | wie erwartet |
| Administration | Taste K | kein Bereichswechsel (kein Bereich der Administration) | wie erwartet |

Alle 31 Einzelprüfungen verhielten sich wie erwartet; die Konsole zeigte keine Fehler. Die Datenbank mit Schemaversion 11 erhielt beim Start die neue Einstellung, eingeschaltet für alle sechs Konten.

## Barrierefreiheit

axe-core meldete auf dem Dialog „Tastenkürzel“ (eingeschaltet und ausgeschaltet) und auf der Datensicherung der Administration keinen Verstoß. Im Kalender meldet die Regel `target-size` (WCAG 2.2, 2.5.8) wie vor dieser Änderung Termine unter 15 Minuten, die im 5-Minuten-Raster (AE-27) weniger als 24 px hoch sind; die Navigation ist davon nicht betroffen. Die Taste neben jedem Bereich ist für Screenreader ausgeblendet, die Links nennen sie über `aria-keyshortcuts`. Ihre Schriftfarbe erreicht auf dem Grund der Navigation mindestens 4,5 : 1; `tests/unit/test_contrast.py` prüft das bei jedem Push.

## Automatische Tests

`tests/integration/test_shortcuts.py` prüft die Tasten und Attribute der Navigation je Rolle, das Aus- und Einschalten im Dialog D16, dass die Einstellung zum Konto gehört und den Versionszähler nicht verändert, die Ablehnung fremder Formulare (CSRF) und den Vorrang des Passwortwechsels. `tests/unit/test_navigation.py` prüft, dass jede Rolle für jeden Bereich eine eigene Taste hat, `tests/integration/test_migrations.py` das Datenbank-Update auf Version 12.

## Offen für Phase 3

Im Systemtest die Kürzel zusätzlich in Edge und Firefox prüfen (NFA-18).
