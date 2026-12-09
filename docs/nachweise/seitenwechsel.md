# Messung: ruhiger Seitenwechsel (Ä-30, AE-34)

Durchgeführt am: 09.12.2026
Gegenstand: Seitenwechsel über die Navigation und die Register einer Akte, Stand vor und nach Ä-30
Werkzeug: Google Chrome (gesteuert mit Playwright), Testdaten mit 60 Personen, angemeldet als Ärztin, Bildlaufleisten wie unter Windows (nicht überlagernd)

## Vorgehen

Ein Skript ruft nacheinander neun Seiten auf und liest auf jeder Seite drei Werte aus:

- **Layoutverschiebung:** Summe der `layout-shift`-Einträge der Seite (Cumulative Layout Shift). 0 bedeutet, dass sich nach dem ersten Bild nichts mehr verschiebt.
- **Erstes Bild:** Zeitpunkt des First Contentful Paint nach Beginn des Seitenaufrufs in Millisekunden.
- **Herkunft von Stylesheet und Schriften:** aus dem Netz (erneute Anfrage beim Server) oder aus dem Zwischenspeicher des Browsers.

Zusätzlich vergleicht ein zweites Skript die Lage aller Register auf jedem der zehn Register einer Akte bei verschiedenen Fensterbreiten, und ein drittes prüft, ob Chrome die Seitenwechsel als View Transition ausführt.

## Ergebnis

| Seite | Verschiebung vorher | Verschiebung nachher | Erstes Bild vorher | Erstes Bild nachher |
| --- | --- | --- | --- | --- |
| Heute | 0,0024 | 0 | 148 ms | 88 ms |
| Patient:innen | 0,0013 | 0 | 156 ms | 72 ms |
| Kalender | 0 | 0 | 228 ms | 156 ms |
| Fälligkeiten | 0,0222 | 0 | 292 ms | 100 ms |
| Akte, Übersicht | 0,0670 | 0 | 144 ms | 60 ms |
| Akte, Diagnosen | 0,0935 | 0 | 92 ms | 56 ms |
| Akte, Medikation | 0,0411 | 0 | 84 ms | 64 ms |
| Akte, Termine | 0,1795 | 0 | 80 ms | 72 ms |
| Heute | 0,0037 | 0 | 288 ms | 72 ms |

Vorher fragte der Browser Stylesheet und alle Schriften bei jedem Seitenwechsel neu an; die verschobenen Elemente waren Text, Tabellenköpfe und Links, also Umbrüche durch die nachträglich angewendete Schrift. Nachher kommen Stylesheet und Schriften auf allen Seiten aus dem Zwischenspeicher.

**Register der Akte.** Vorher ergab jedes der zehn Register eine andere Anordnung der Registerleiste, weil der fett gesetzte Name breiter ist. Bei 1440 Pixel Fensterbreite brach die Leiste je nach Register in eine zweite Zeile um, und der Inhalt begann einmal bei 264 und einmal bei 311 Pixel. Nachher ist die Anordnung auf allen zehn Registern gleich, geprüft bei 1280, 1366, 1440 und 1920 Pixel.

**Bildlaufleiste.** Vorher endete die Registerleiste auf kurzen Seiten bei 1240 und auf langen bei 1225 Pixel, weil die Bildlaufleiste nur auf langen Seiten Platz belegte. Nachher endet sie auf allen Seiten bei 1225 Pixel.

**Kontrastmodus von Windows** (in Chrome nachgebildet). Vorher erschienen die unsichtbaren Rahmen aller Navigationspunkte und Register als Linien, sodass der geöffnete Eintrag nur an der fetten Schrift erkennbar war. Nachher trägt nur der geöffnete Eintrag eine Linie.

**Übergänge.** Chrome führte alle sieben geprüften Wechsel als View Transition aus und schloss sie fehlerfrei ab: Navigation, Öffnen einer Akte, Wechsel der Register und „Zurück“ im Browser. Mit der Einstellung „Bewegung reduzieren“ gab es keinen Übergang. Die Konsole zeigte keine Fehler.

## Grenzen

Firefox unterstützt View Transitions zwischen Dokumenten noch nicht und war in der Messumgebung nicht verfügbar. Dort wechseln die Seiten ohne Übergang; Zwischenspeicher, reservierte Bildlaufleiste und feste Registerbreite wirken unabhängig vom Browser. Die Sichtprüfung in Edge, Chrome und Firefox gehört zum Systemtest von NFA-18.
