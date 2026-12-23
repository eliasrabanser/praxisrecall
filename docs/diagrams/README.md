# Abbildungen von PraxisRecall – Quellen und Reproduktion

Stand: 21.12.2026 (Phase 2: neun Abbildungen und Anhang A des Architekturdokuments ergänzt, siehe Übersicht und Abschnitt 5; in den Klassendiagrammen `klassen_recall.puml` und `klassen_persistenz.puml` die Multiplizität zwischen Fälligkeitshinweis und Termin (0..1) und die Assoziation „verantwortet von“ zwischen Impfung und Benutzer an das fachliche Datenmodell angeglichen; Beschriftungen dieser neun Abbildungen sowie des Kontext-, des Use-Case- und des fachlichen Klassendiagramms von den Linien abgerückt, siehe Abschnitt 1; Pfeilspitzen im Dialogfluss an D04 getrennt, siehe Abschnitt 7; Linien im Gantt-Diagramm und im Soll-Ist-Vergleich enden unter den Beschriftungen der Meilensteine, siehe Abschnitte 2 und 6; Soll-Ist-Vergleich der Projektdokumentation ergänzt, siehe Abschnitt 6; Klassendiagramm, Aktivitätsdiagramm und Dialogflüsse des Spezifikationsdokuments fortgeschrieben, siehe Abschnitt 7; Bildschirmfotos der Anwendung, siehe Abschnitt 8).

Phase 1, Stand 26.11.2026 (Abgabefassung; Bezeichnung „Ärzt:in“ vereinheitlicht in `kontext.puml`, `usecases.puml`, `dialogfluss.puml` und im Mock-up D08 (`mockups.py`); abstrakter Akteur „Praxisteam“ im Use-Case-Diagramm kursiv; Attribut `adresse` im Klassendiagramm optional ([0..1]) wie in US-02/GR-01; Feinschliff: Leerzeilen nach den Klassen-Docstrings in `recall_example.py` gemäß PEP 257, Spalte „Fällig am“ in D09 und präzisierte Checkbox in D12; Übergabe Phase 1 auf 26.11.2026 verschoben, Zeitplan und Gantt-Diagramm angepasst; Risiko R12 zur Datenhaltung ergänzt; Review-Korrekturen: «extend» von UC-12 auch an UC-04 im Use-Case-Diagramm, Assoziation „geimpft von“ zwischen Impfung und Benutzer im Klassendiagramm, Pflichtfeld-Kennzeichnung in den Mock-ups D08 und D12, explizite Merge-Knoten im Aktivitätsdiagramm, Gegenmaßnahme zu R07 in `figs_projektdoku.py` präzisiert)

Überarbeitung vom 26.11.2026 vor der Abgabe: Statussymbole der Mock-ups (▲ überfällig, ● fällig, ✓ eingeplant,
◆ Daten unvollständig) als SVG-Grafiken in einheitlicher Größe statt als Schriftzeichen aus Ersatzschriften
(`mockups.py`, Funktion `icon`); Klassendiagramm um die externe Stelle bei Impfung und Medikation, die optionale
Chargennummer und das Aufheben von Allergien (`aufgehobenAm`) ergänzt, Assoziationen „verordnet von“ und
„geimpft von“ mit Multiplizität 0..1 (`klassen_fachlich.puml`); Gegenmaßnahme zu R03 ergänzt
(`figs_projektdoku.py`, die Abbildungen bleiben unverändert).

Präzisierung vom 26.11.2026 vor der Abgabe: Im Klassendiagramm sind `Allergie.reaktion` und
`Aenderungseintrag.alterInhalt` optional ([0..1]) (`klassen_fachlich.puml`); im Dialogfluss ist am Kalender (D07)
der Übergang „Termin absagen, abschließen“ ergänzt (`dialogfluss.puml`).

Alle Abbildungen der Projektdokumente werden aus den Quelldateien in diesem Ordner erzeugt.
Bei gleichen Programmversionen entstehen bitgenau identische Bilddateien.
In allen Abbildungen wird die Schriftart **Arial** verwendet (unter Windows vorinstalliert).

## Übersicht

| Abbildung | Dokument | Quelldatei | Werkzeug |
|---|---|---|---|
| Hybrides Vorgehensmodell | Projektdokumentation | `figs_projektdoku.py` → `fig/vorgehensmodell.png` | Python, Matplotlib |
| Risikomatrix | Projektdokumentation | `figs_projektdoku.py` → `fig/risikomatrix.png` | Python, Matplotlib |
| Gantt-Diagramm | Projektdokumentation | `figs_projektdoku.py` → `fig/gantt.png` | Python, Matplotlib |
| Geplanter und tatsächlicher Verlauf von Phase 2 | Projektdokumentation | `figs_projektstatus.py` → `fig/soll_ist_phase2.png` | Python, Matplotlib |
| Geschäftsprozessdiagramm | Anforderungsdokument | `uml/geschaeftsprozesse.puml` | PlantUML |
| Kontextdiagramm | Anforderungsdokument | `uml/kontext.puml` | PlantUML |
| Verteilungsdiagramm | Anforderungsdokument | `uml/verteilung.puml` | PlantUML |
| Use-Case-Diagramm | Anforderungsdokument | `uml/usecases.puml` | PlantUML |
| Klassendiagramm (fachlich) | Spezifikationsdokument | `uml/klassen_fachlich.puml` | PlantUML |
| Aktivitätsdiagramm Recall-Prüfung | Spezifikationsdokument | `uml/aktivitaet_recall.puml` | PlantUML |
| Dialogflüsse (Zustandsdiagramm) | Spezifikationsdokument | `uml/dialogfluss.puml` | PlantUML |
| Mock-ups D04, D08, D09, D12 | Spezifikationsdokument | `mock/mock_*.html` | HTML/CSS, Browser |
| Bildschirmfotos der Anwendung (Phase 2) | Projektdokumentation, Spezifikationsdokument | laufende Anwendung mit Testdaten, siehe Abschnitt 8 | Browser |
| Paketdiagramm | Architekturdokument | `uml/pakete.puml` | PlantUML, Graphviz |
| Verteilungsdiagramm (technisch) | Architekturdokument | `uml/verteilung_technisch.puml` | PlantUML, Graphviz |
| Klassendiagramm Serviceschicht und Transaktionssteuerung | Architekturdokument | `uml/klassen_schichten.puml` | PlantUML, Graphviz |
| Klassendiagramm Recall-Prüfung | Architekturdokument | `uml/klassen_recall.puml` | PlantUML, Graphviz |
| Klassendiagramm Terminvergabe | Architekturdokument | `uml/klassen_termin.puml` | PlantUML, Graphviz |
| Klassendiagramm persistente Klassen | Architekturdokument | `uml/klassen_persistenz.puml` | PlantUML, Graphviz |
| Sequenzdiagramm Termin aus einem Fälligkeitshinweis | Architekturdokument | `uml/sequenz_termin_aus_hinweis.puml` | PlantUML |
| Sequenzdiagramm Fälligkeitsübersicht | Architekturdokument | `uml/sequenz_faelligkeiten.puml` | PlantUML |
| Aktivitätsdiagramm Verarbeitung einer Anfrage | Architekturdokument | `uml/aktivitaet_anfrage.puml` | PlantUML |

Gemeinsame Gestaltung aller UML-Diagramme (Schrift, Farben): `uml/skin_basis.iuml`. `uml/skin.iuml` bindet diese Datei ein und wählt zusätzlich die Layout-Engine Smetana.

## Verwendete Versionen

| Programm | Version |
|---|---|
| PlantUML | 1.2025.4 (Layout-Engine Smetana, in PlantUML enthalten) |
| Graphviz | 2.43.0 (für Use-Case-, Geschäftsprozess- und Kontextdiagramm sowie die Klassen-, Paket- und Verteilungsdiagramme des Architekturdokuments) |
| Java | 21 (jede Version ab 8 ist ausreichend) |
| Python | 3.12 (Abbildungen der Phase 1), 3.14 (`anhang_schichten.py`, lauffähig ab 3.12) |
| Matplotlib | 3.11.2 |
| Playwright / Chromium | 1.63.0 / 153 (nur für automatische Bildschirmfotos) |
| Schriften der Mock-ups | @fontsource 5.2.5 (IBM Plex Serif, IBM Plex Sans, IBM Plex Mono) |

## 1 UML-Diagramme (PlantUML)

1. Java installieren (z. B. Eclipse Temurin).
2. `plantuml-1.2025.4.jar` herunterladen:
   https://github.com/plantuml/plantuml/releases/download/v1.2025.4/plantuml-1.2025.4.jar
3. Im Ordner `uml` ausführen:

```
java -jar plantuml-1.2025.4.jar -charset UTF-8 -tpng *.puml
```

Klassen-, Aktivitäts-, Zustands- und Verteilungsdiagramm binden `skin.iuml` ein und verwenden über
`!pragma layout smetana` die in PlantUML enthaltene Layout-Engine. Ihr Layout hängt nur von der
PlantUML-Version ab.

Use-Case-, Geschäftsprozess- und Kontextdiagramm binden stattdessen `skin_basis.iuml` ein und werden
mit Graphviz (`dot`) gesetzt. Smetana beendet Verbindungslinien am umgebenden Rechteck statt an der
Ellipse eines Anwendungsfalls und platziert Kantenbeschriftungen im Kontextdiagramm nicht eindeutig.
Für diese drei Diagramme muss Graphviz installiert sein (https://graphviz.org), und ihr Layout hängt
zusätzlich von der Graphviz-Version ab. Andere PlantUML-Versionen (auch der Online-Editor) können das Layout leicht verändern.

Die Abbildungen des Architekturdokuments (Phase 2) binden mit Ausnahme des Aktivitätsdiagramms
`skin_basis.iuml` ein. Klassen-, Paket- und Verteilungsdiagramme werden damit von Graphviz gesetzt,
weil Smetana diese größeren Diagramme deutlich breiter anordnet; Sequenzdiagramme setzt PlantUML
ohne Layout-Engine. Das Aktivitätsdiagramm `aktivitaet_anfrage.puml` verwendet wie in Phase 1
`skin.iuml` und damit Smetana.

Die neun Abbildungen des Architekturdokuments sowie das Kontext-, das Use-Case- und das fachliche
Klassendiagramm binden zusätzlich `labels.iuml` ein. PlantUML setzt Multiplizitäten und andere
Beschriftungen neben den Endpunkt oder die Mitte ihrer Linie und berücksichtigt dabei keine
benachbarten Linien. Wo eine Beschriftung deshalb auf einer Linie lag, rücken die Funktionen `$sp`,
`$above` und `$below` sie mit geschützten Leerzeichen und niedrigen Leerzeilen ab. In den
Sequenzdiagrammen schreibt `$guard` die Bedingung eines Operanden eingerückt neben die Lebenslinien.
Die Werte sind auf das Layout der oben genannten Versionen von PlantUML und Graphviz abgestimmt. Mit
anderen Versionen kann sich das Layout verschieben, sodass einzelne Werte anzupassen wären.

## 2 Gantt-Diagramm, Risikomatrix, Vorgehensmodell (Matplotlib)

```
pip install matplotlib==3.11.2
python figs_projektdoku.py
```

Die Daten der Arbeitspakete, Meilensteine und Risiken stehen in den Listen `WORK`, `MILESTONES` und
`RISKS` am Anfang des Skripts. Dieselben Daten werden für die Tabellen 4 bis 6 der
Projektdokumentation verwendet (in der Fassung für Phase 2 die Tabellen 7 bis 9). Ergebnis: Ordner `fig`.

Im Gantt-Diagramm enden die Linien der Meilensteine und das Band der Puffertage seit Phase 2 unter
den Beschriftungen der Meilensteine. Zeitplan und Daten sind unverändert.

## 3 Mock-ups (HTML/CSS)

Die Mock-ups verwenden die Schriften IBM Plex Serif, IBM Plex Sans und IBM Plex Mono (SIL Open Font
License). Die Schriftdateien liegen in `mock/fonts` und stammen aus den npm-Paketen
`@fontsource/ibm-plex-serif@5.2.5`, `@fontsource/ibm-plex-sans@5.2.5` und `@fontsource/ibm-plex-mono@5.2.5`.

**Manuell:** Die Dateien `mock/mock_*.html` in Microsoft Edge oder Google Chrome öffnen (der Ordner
`mock/fonts` muss daneben liegen), das Fenster auf 1440 Pixel Breite einstellen
(Entwicklertools → Gerätesymbolleiste; Höhen: Akte 900, Fälligkeiten 780, Termin 740, Regel 780)
und ein Bildschirmfoto erstellen.

**Automatisch (bitgenau):**

```
pip install playwright==1.63.0
playwright install chromium
python mockups.py
```

Alle Namen und Daten in den Mock-ups sind frei erfunden.

## 4 Anhang A des Spezifikationsdokuments

`recall_example.py` ist der vereinfachte Beispielcode aus Anhang A, wortgleich mit dem Dokument. Er ist lauffähig:

```
python recall_example.py
```

## 5 Anhang A des Architekturdokuments

`anhang_schichten.py` ist der vereinfachte Code der Schichten aus Anhang A des Architekturdokuments,
wortgleich mit dem Dokument. Er ist lauffähig und benötigt nur die Standardbibliothek:

```
python anhang_schichten.py
```

Das Beispiel bucht denselben Zeitraum gleichzeitig aus zwei Threads und gibt
„Der Termin wurde gespeichert.“ und „Nicht gespeichert: Der Zeitraum ist bereits belegt.“ aus.

## 6 Soll-Ist-Vergleich der Phase 2 (Matplotlib)

```
python figs_projektstatus.py
```

Das Skript zeichnet den geplanten und den tatsächlichen Verlauf der Arbeitspakete von Phase 2
(Abbildung 5 der Projektdokumentation, Fassung für Phase 2). Die Zeiträume stehen in der Liste `ROWS`
am Anfang des Skripts und entsprechen Tabelle 12 der Projektdokumentation. Ergebnis:
`fig/soll_ist_phase2.png`.

Die Linien der Meilensteine und des Feedbacks enden unter ihren Beschriftungen.

## 7 Fortschreibung der Diagramme des Spezifikationsdokuments in Phase 2

Drei Diagramme der Phase 1 wurden für die Fassung der Phase 2 an den Stand der Implementierung
angepasst. Die Nummern der Abbildungen bleiben gleich.

- `uml/klassen_fachlich.puml`: neue Klassen Risikofaktor, Familienanamnese und Ablehnung (US-24, US-25,
  US-31), ergänzte Attribute des Benutzers, Assoziation „verantwortet von“ zwischen Impfung und
  Benutzer (Ä-16). Familienanamnese, Einwilligung, Diagnose, Allergie und Risikofaktor stehen links
  von der Klasse Patient, damit jede Komposition an einer eigenen Stelle der Klasse endet.
- `uml/aktivitaet_recall.puml`: Auslöser der Prüfung in der ersten Aktion und die Entscheidung, ob eine
  Ablehnung der Maßnahme gilt (US-31).
- `uml/dialogfluss.puml`: Dialoge D14 Datensicherung, D15 Medikationsplan und D16 Tastenkürzel mit
  ihren Übergängen. Drei unsichtbare Verbindungen (`-[hidden]->`) zwischen D04, D06 und D15 legen
  fest, wie die Übergänge an D04 angeordnet sind. Dadurch endet jede Pfeilspitze an einer eigenen
  Stelle der Patientenakte.

Im fachlichen Klassendiagramm, im Kontextdiagramm und im Use-Case-Diagramm wurden außerdem
Beschriftungen von den Linien abgerückt (Abschnitt 1). Der Inhalt der beiden Diagramme des
Anforderungsdokuments ist gegenüber Phase 1 unverändert.

## 8 Bildschirmfotos der Anwendung (Phase 2)

Abbildung 4 der Projektdokumentation und die Abbildungen 8 bis 10 des Spezifikationsdokuments sind
Bildschirmfotos der laufenden Anwendung mit den mitgelieferten Testdaten. Sie entstanden in Google
Chrome bei einer Fensterbreite von 1366 Pixeln: Fälligkeitsübersicht, Register „Anamnese“ und
Medikationsplan mit dem Testzugang `sabine.keller`, die Datensicherung vor der ersten Sicherung mit
`thomas.brandt`. Die Testdaten hängen vom Tagesdatum ab, deshalb zeigen neue Bildschirmfotos andere
Fälligkeiten.
