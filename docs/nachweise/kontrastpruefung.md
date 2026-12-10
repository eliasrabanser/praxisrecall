# Kontrastprüfung (NFA-13)

**Prüfkriterium:** Prüfung mit Kontrastwerkzeug. Text hat ein Kontrastverhältnis von mindestens 4,5 : 1 (WCAG 2.2, Erfolgskriterium 1.4.3); Informationen werden nie ausschließlich über Farbe vermittelt (1.4.1).

**Durchgeführt am:** 07.12.2026 &nbsp; **Werkzeug:** axe-core 4.14.1, Regeln `color-contrast` und `link-in-text-block`, in Chrome &nbsp; **Daten:** Testdaten mit 60 Personen (AE-29)

## Geprüfte Seiten

| Rolle | Seiten und Zustände |
|---|---|
| ohne Anmeldung | Anmeldung, Anmeldung mit Fehlermeldung |
| Ärztin (`sabine.keller`) | Startseite, Patientenliste, Suche, alle zehn Register der Akte, Erfassungsformular leer und mit Fehlermeldungen, Kalender in Tages- und Wochenansicht, Termin anlegen, Sprechzeiten, Fälligkeiten (alle und eingeplant), Passwort ändern |
| MFA (`laura.weber`) | Startseite, Akte |
| Administration (`thomas.brandt`) | Startseite, Benutzerverwaltung, Konto anlegen und bearbeiten, Recall-Regeln, Regel mit Vorschau, Zugriffsprotokoll, Systemstatus |

## Ergebnis

34 Seiten und Zustände mit 3.649 geprüften Textelementen, **kein Verstoß**.

92 Elemente konnte axe-core nicht selbst bewerten:

- 40 Namen von Terminen in der Wochenansicht, weil die Terminzellen benachbarte Zeilen überlagern. Ihre Farben prüft der Test `tests/unit/test_contrast.py`, auch für abgeschlossene Termine, die mit 75 % Deckkraft erscheinen; der niedrigste Wert liegt bei 5,75 : 1.
- 52 Trennzeichen „·“ und Pfeile „→“, die für Screenreader ausgeblendet sind. Als reine Dekoration fallen sie nicht unter 1.4.3.

## Nachtrag: Datensicherung (D14)

Am 07.12.2026 mit demselben Werkzeug und denselben Regeln geprüft: Datensicherung ohne Ordner, mit Fehlermeldung am Feld, mit Liste, Hinweis zum Laufwerk und Plakette „Vor Wiederherstellung“, Bestätigung der Wiederherstellung und Ablehnung einer ungültigen Datei. 5 Zustände mit 134 geprüften Textelementen, **kein Verstoß**, kein Element ohne Bewertung. Der Dialog verwendet nur Farbpaare, die der Test des Stylesheets bereits abdeckt.

## Nachtrag: Kalender und Allergieleiste (Ä-36)

Am 10.12.2026 mit demselben Werkzeug und denselben Regeln geprüft: Kalender in Wochen- und Tagesansicht (laufende und folgende Woche), Akte mit drei Allergien (Übersicht und Register „Allergien“), Akte ohne erfasste Allergie und Medikationsplan als Ärztin sowie Kalender und Akte als MFA. 9 Zustände mit 1.271 geprüften Textelementen, **kein Verstoß**. Die Namen der Termine bewertet axe-core jetzt selbst, auch in der Wochenansicht; ohne Bewertung bleiben nur 9 Trennzeichen „·“ (Dekoration, siehe oben).

Abgeschlossene Termine erscheinen seit Ä-36 nicht mehr mit 75 % Deckkraft, sondern auf neutralem Grund in gedämpfter Schrift. `tests/unit/test_contrast.py` prüft dafür die Namen in Textfarbe sowie Uhrzeit und Terminart in gedämpfter Farbe auf allen fünf Terminfarben und die gedämpfte Schrift auf dem neutralen Grund; der niedrigste Wert liegt bei 5,43 : 1 (Uhrzeit auf der Farbe der Vorsorge). Dass ein Termin abgeschlossen ist, zeigt zusätzlich ein Häkchen, das die Legende erklärt; Screenreader hören „abgeschlossen“ als Text (1.4.1).

## Fortlaufende Prüfung

`tests/unit/test_contrast.py` berechnet bei jedem Push die Kontrastverhältnisse aller 134 Paare aus Text- und Hintergrundfarbe des Stylesheets nach der Formel der WCAG. Der niedrigste Wert liegt bei 4,73 : 1 (Rollenbezeichnung in der Navigation). Stand 10.12.2026: 151 Paare, niedrigster Wert 4,60 : 1 (Überschrift „Zuletzt geöffnet“ in der Navigation, Ä-33).

## Nicht nur Farbe

Art und Status stehen immer als Text: Fälligkeiten als „überfällig“, „fällig“ oder „eingeplant“, Termine mit Terminart und Status, Messwerte mit Markierungen wie „Übergewicht“. Im Kalender haben Pausen und Zeiten ohne Sprechstunde ein Streifenmuster und eine Beschriftung. Fehlermeldungen stehen als Text am Feld. Links in Fließtext sind unterstrichen (Regel `link-in-text-block` ohne Befund).

## Wiederholung

Im Systemtest der Phase 3 mit der Browsererweiterung axe DevTools oder dem Kontrastprüfer der Entwicklerwerkzeuge von Chrome und Edge.
