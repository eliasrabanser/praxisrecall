# Entscheidungslog

Architektur- und Technologieentscheidungen von PraxisRecall in Kurzform, angelehnt an Architecture Decision Records. Das Log ist die Arbeitsgrundlage für das Kapitel „Architekturentscheidungen“ des Architekturdokuments und für die Kurzzusammenfassung der Phase 2. Quellen werden im Architekturdokument ergänzt.

| ID | Entscheidung | Datum | Status | Bezug |
|---|---|---|---|---|
| AE-01 | Schichtenarchitektur mit vier Paketen | 29.11.2026 | angenommen | NFA-21, NFA-23 |
| AE-02 | Waitress als Anwendungsserver auf 127.0.0.1 | 29.11.2026 | angenommen | NFA-07, NFA-18, NFA-19 |
| AE-03 | SQLite im WAL-Modus im Datenverzeichnis des Benutzerkontos | 29.11.2026 | angenommen | NFA-24, R12 |
| AE-04 | Eigene Transaktionssteuerung mit Unit of Work | 29.11.2026 | angenommen | GR-18, NFA-16, R04 |
| AE-05 | Optimistisches Sperren über Versionszähler | 29.11.2026 | angenommen | GR-08, NFA-16 |
| AE-06 | Auslieferung als Programmordner mit PyInstaller | 29.11.2026 | angenommen | NFA-19, R03 |
| AE-07 | Start mit Einzelinstanz-Prüfung | 29.11.2026 | angenommen | NFA-19 |
| AE-08 | Qualitätswerkzeuge pytest und Ruff, CI unter Windows | 29.11.2026 | angenommen | NFA-06, NFA-22, NFA-23 |
| AE-09 | Exakt versionierte Abhängigkeiten | 29.11.2026 | angenommen | NFA-09 |
| AE-10 | CSRF-Schutz mit eigenem Synchronizer-Token | 30.11.2026 | angenommen | NFA-06, NFA-09 |
| AE-11 | Passwort-Hashes mit scrypt über Werkzeug | 30.11.2026 | angenommen | NFA-01 |
| AE-12 | Zugriffskontrolle mit Deklaration je View (secure by default) | 30.11.2026 | angenommen | NFA-02 |
| AE-13 | Testzugänge je Rolle mit dokumentiertem Passwort | 30.11.2026 | angenommen | US-17, US-21 |
| AE-14 | Zugriffsprotokoll auch für An- und Abmeldungen | 30.11.2026 | angenommen | NFA-03, US-19 |
| AE-15 | Generische Änderungshistorie in einer Tabelle | 30.11.2026 | angenommen | GR-07, NFA-04, US-17, US-18 |
| AE-16 | Neutrale Meldung auch während einer Sperre | 30.11.2026 | angenommen | US-01, NFA-05, Ä-01 |
| AE-17 | Passwortregel nach D11, angelehnt an NIST | 30.11.2026 | angenommen | NFA-01, D11 |
| AE-18 | Patientensuche über eine normalisierte Namensspalte | 30.11.2026 | angenommen | US-04 |
| AE-19 | Gemeinsames Erfassungsformular für Akteneinträge | 30.11.2026 | angenommen | D05, US-06 bis US-11 |
| AE-20 | JavaScript nur als progressive Verbesserung | 01.12.2026 | angenommen | NFA-11, NFA-18, Ä-08 |
| AE-21 | Eine Tabelle für durchgeführte Maßnahmen | 01.12.2026 | angenommen | US-10, US-11, US-14 |
| AE-22 | Namenslisten nach DIN 5007 über eine SQLite-Sortierregel | 01.12.2026 | angenommen | US-04, Ä-12 |
| AE-23 | Export als geschützter Download ohne Zwischenspeicher | 01.12.2026 | angenommen | US-20, NFA-03 |
| AE-24 | Impfungen mit impfverantwortlicher Ärzt:in | 01.12.2026 | angenommen | US-10, GR-32, Ä-16 |
| AE-25 | Termine in UTC, Sprechzeiten als lokale Uhrzeiten | 02.12.2026 | angenommen | US-12, GR-14 bis GR-16 |
| AE-26 | Vorgeschlagene Dauer je Terminart | 02.12.2026 | angenommen | US-12, NFA-11, Ä-20 |
| AE-27 | Kalender als Tabelle in Fünf-Minuten-Zeilen mit passiver Aktualisierung | 02.12.2026 | angenommen | US-13, NFA-05, NFA-06 |
| AE-28 | Recall-Prüfung als Domänenfunktion mit gespeicherten Hinweisen | 02.12.2026 | angenommen | US-14, US-16, GR-19 bis GR-23, GR-28, GR-33, NFA-15, NFA-16 |
| AE-29 | Testdaten aus einem Generator beim ersten Start | 07.12.2026 | angenommen | US-21, NFA-15, R05 |
| AE-30 | Maßnahmen-Codes aus Standardliste und Recall-Regeln | 07.12.2026 | angenommen | US-10, US-11, US-16, Ä-09, Ä-27 |
| AE-31 | Datenbank-Updates beim Start mit Prüfung der Struktur | 07.12.2026 | angenommen | NFA-24, R12, Ä-28 |
| AE-32 | Schwachstellenprüfung mit pip-audit bei jedem Push | 07.12.2026 | angenommen | NFA-09, AE-09 |
| AE-33 | Datensicherung mit der Online-Backup-API von SQLite, Wiederherstellung im laufenden Betrieb | 07.12.2026 | angenommen | NFA-17, Ä-29, AE-03, AE-31 |
| AE-34 | Ruhiger Seitenwechsel: statische Dateien zwischenspeichern, Übergänge mit View Transitions | 09.12.2026 | angenommen | Ä-30, NFA-03, NFA-06, AE-20 |
| AE-35 | „Zuletzt geöffnet“ aus dem Zugriffsprotokoll, „Zuletzt bearbeitet“ aus der Änderungshistorie | 09.12.2026 | angenommen | Ä-33, NFA-03, NFA-15, AE-15, AE-31 |
| AE-36 | Ablehnung als Eintrag der Akte, Status des Hinweises aus der Recall-Prüfung | 09.12.2026 | angenommen | US-31, GR-07, GR-23, GR-35, AE-28, Ä-34 |
| AE-37 | Medikationsplan als Druckansicht, PDF über den Druckdialog des Browsers | 10.12.2026 | angenommen | US-26, NFA-09, NFA-18, AE-09, AE-20, Ä-35 |
| AE-38 | Einzeltasten-Kürzel der Navigation, je Konto abschaltbar | 10.12.2026 | angenommen | Ä-05, NFA-08, NFA-11, AE-05, AE-20, AE-31 |
| AE-39 | Risikofaktoren als Angaben mit Beginn, Beginn in reduzierter Genauigkeit nach ISO 8601 | 14.12.2026 | angenommen | US-24, US-25, GR-38, GR-39, AE-31, Ä-37 |
| AE-40 | Familienanamnese mit festen Listen für Verwandtschaft und Erkrankung | 14.12.2026 | angenommen | US-25, GR-40, GR-41, AE-31, AE-39, Ä-38 |
| AE-41 | Recall-Prüfung der Fälligkeitsübersicht in Teilschritten, Schreibzugriffe in einer Warteschlange | 15.12.2026 | angenommen | NFA-15, NFA-25, NFA-03, GR-33, AE-02, AE-03, AE-04, Ä-39 |

## AE-01 Schichtenarchitektur mit vier Paketen

**Kontext.** NFA-21 verlangt getrennte Darstellung, Geschäftslogik und Datenzugriff; die Geschäftslogik soll ohne Oberfläche testbar sein.

**Entscheidung.** Vier Pakete: `web` (Flask-Views, Jinja2-Templates), `services` (Anwendungsfälle, Transaktionsgrenzen), `domain` (Geschäftsregeln, später die Recall-Engine; nur Standardbibliothek) und `persistence` (Datenbank, persistente Klassen). Abhängigkeiten: web → services → domain und persistence; persistence → domain. `domain` hängt von keinem anderen Paket ab.

**Verworfen.** Logik direkt in den Flask-Views: schneller begonnen, aber Geschäftsregeln wären nur über Oberfläche und Datenbank testbar.

**Folgen.** Etwas mehr Code für die Übergabe zwischen den Schichten; Recall-Engine und Geschäftsregeln lassen sich isoliert mit Unit-Tests prüfen.

## AE-02 Waitress als Anwendungsserver auf 127.0.0.1

**Kontext.** Der Server soll nur lokal erreichbar sein (NFA-07), mehrere Sitzungen gleichzeitig bedienen (NFA-18) und unter Windows laufen (NFA-19).

**Entscheidung.** Waitress bedient die Flask-Anwendung mit acht Threads auf 127.0.0.1, bevorzugt auf Port 5000.

**Verworfen.** Flask-Entwicklungsserver (laut Flask-Dokumentation nur für die Entwicklung gedacht); Gunicorn (läuft nicht unter Windows).

**Folgen.** Der Betrieb im Praxisnetzwerk (NFA-20) erfordert später eine eigene Konfiguration mit HTTPS.

## AE-03 SQLite im WAL-Modus im Datenverzeichnis des Benutzerkontos

**Kontext.** Daten müssen Neustart, Absturz und Update überstehen (NFA-24, R12); außer der Anwendung darf nichts zu installieren sein (NFA-19).

**Entscheidung.** Eine SQLite-Datei `praxisrecall.db` unter `%LOCALAPPDATA%\PraxisRecall`, außerhalb des Programmordners. Write-Ahead-Logging, `synchronous = FULL`, Fremdschlüsselprüfung aktiv. Zeitpunkte werden in UTC gespeichert und für die Anzeige in Ortszeit umgerechnet.

**Verworfen.** Datenbank im Programmordner (ginge beim Austausch des Programmordners verloren); PostgreSQL (separater Datenbankserver mit Installation).

**Folgen.** Lesende Sitzungen blockieren schreibende nicht (Test `test_reading_does_not_block_writing`). Schreibvorgänge laufen nacheinander, was bei wenigen Arbeitsplätzen unkritisch ist.

## AE-04 Eigene Transaktionssteuerung mit Unit of Work

**Kontext.** Konfliktprüfung und Speichern eines Termins müssen untrennbar sein (GR-18, NFA-16). Pythons sqlite3-Treiber beginnt eine Transaktion standardmäßig erst vor der ersten ändernden Anweisung; eine vorausgehende Konfliktprüfung läuft dann außerhalb. Der Test `test_naive_driver_transactions_allow_double_booking` weist die daraus entstehende Doppelbuchung nach.

**Entscheidung.** Die Anwendung sendet BEGIN selbst. Jede fachliche Operation läuft in genau einer Unit of Work: lesende beginnen mit `BEGIN DEFERRED`, schreibende mit `BEGIN IMMEDIATE` und halten damit die Schreibsperre ab der ersten Anweisung. Eine zweite schreibende Unit of Work wartet bis zu 10 Sekunden.

**Verworfen.** Sperre im Anwendungsprozess (wirkt nicht über Prozessgrenzen); Eindeutigkeitsbedingung in der Datenbank (Überschneidungen von Zeiträumen nicht abbildbar).

**Folgen.** Von zwei gleichzeitigen Buchungen wird genau eine gespeichert, die andere erhält die Konfliktmeldung (Test `test_writing_units_of_work_prevent_double_booking`).

## AE-05 Optimistisches Sperren über Versionszähler

**Kontext.** Bearbeiten zwei Personen denselben Eintrag, darf keine Änderung unbemerkt verloren gehen (GR-08, NFA-16).

**Entscheidung.** Versionierte Klassen erben von `VersionedMixin` (Spalte `version`). Formulare übertragen die Version, mit der sie geöffnet wurden; der Service vergleicht sie beim Speichern mit `ensure_version`. Zusätzlich prüft SQLAlchemy die Version in jeder UPDATE-Anweisung.

**Verworfen.** Pessimistisches Sperren beim Öffnen eines Formulars: Sperren blieben bei verlassenen Browserfenstern bestehen.

**Folgen.** Konflikte werden beim Speichern erkannt; die Oberfläche zeigt dann aktuellen Stand und eigene Eingaben (Spezifikation 3.3).

## AE-06 Auslieferung als Programmordner mit PyInstaller

**Kontext.** Start unter Windows 10/11 per Doppelklick ohne weitere Installation (NFA-19, R03).

**Entscheidung.** PyInstaller im Modus „onedir“, ausgeliefert als ZIP-Archiv. `PraxisRecall.exe` öffnet ein Konsolenfenster mit Adresse und Datenpfad; Schließen des Fensters beendet den Server.

**Verworfen.** Modus „onefile“ (entpackt bei jedem Start in ein temporäres Verzeichnis und startet langsamer); Programm ohne Konsolenfenster (Beenden nur über den Task-Manager oder ein zusätzliches Tray-Symbol).

**Folgen.** Die Programmdatei ist nicht signiert, Windows SmartScreen kann warnen; die Benutzeranleitung beschreibt das (R03).

## AE-07 Start mit Einzelinstanz-Prüfung

**Kontext.** Ein zweiter Doppelklick darf keinen zweiten Server auf derselben Datenbank starten.

**Entscheidung.** Ist der Port belegt und antwortet dort PraxisRecall (`/health`), öffnet der Starter nur den Browser. Ist der Port durch ein anderes Programm belegt, werden die nächsten neun Ports versucht.

**Folgen.** Die Adresse kann in seltenen Fällen von 5000 abweichen; sie steht immer im Konsolenfenster.

## AE-08 Qualitätswerkzeuge pytest und Ruff, CI unter Windows

**Kontext.** Automatisierte Tests (NFA-22), PEP 8 und PEP 257 (NFA-23), statische Sicherheitsprüfung (NFA-06).

**Entscheidung.** pytest mit pytest-cov für Unit- und Integrationstests. Ruff als Linter und Formatierer mit den Regelgruppen pycodestyle, Pyflakes, isort, pep8-naming, pydocstyle (Konvention PEP 257), pyupgrade, flake8-bugbear und flake8-bandit. GitHub Actions führt Codeprüfung und Tests bei jedem Push unter Windows mit Python 3.14 aus.

**Verworfen.** flake8, pydocstyle, black und bandit als Einzelwerkzeuge: gleiche Prüfungen, mehr Abhängigkeiten.

## AE-09 Exakt versionierte Abhängigkeiten

**Kontext.** Eingesetzte Bibliotheken dürfen keine bekannten schweren Schwachstellen haben (NFA-09); Fehler in der Software-Lieferkette stehen in den OWASP Top 10:2025 an dritter Stelle.

**Entscheidung.** Alle direkten und indirekten Abhängigkeiten stehen mit exakter Version in `requirements.txt` und `requirements-dev.txt`. Übernommen werden nur Versionen, die mindestens 14 Tage veröffentlicht sind. Vor jeder Abgabe folgt eine Prüfung mit einem Schwachstellenscanner.

**Folgen.** Aktualisierungen sind bewusste Schritte mit Eintrag in diesem Log.

## AE-10 CSRF-Schutz mit eigenem Synchronizer-Token

**Kontext.** Ändernde Anfragen müssen gegen Cross-Site Request Forgery geschützt sein (NFA-06); die Zahl der Abhängigkeiten soll klein bleiben (NFA-09).

**Entscheidung.** Jede Sitzung erhält ein zufälliges Token (`secrets.token_urlsafe`). Jedes Formular sendet es als verstecktes Feld; vor jeder View vergleicht der Server es bei POST-Anfragen zeitkonstant mit `hmac.compare_digest`. Nach der Anmeldung wird es erneuert.

**Verworfen.** Flask-WTF: zwei zusätzliche Bibliotheken, deren Formularfunktionen PraxisRecall nicht benötigt.

**Folgen.** Fehlt das Token oder ist es falsch, erscheint eine deutsche Fehlerseite (HTTP 400). Tests prüfen beide Fälle.

## AE-11 Passwort-Hashes mit scrypt über Werkzeug

**Kontext.** Passwörter dürfen nur als gesalzene Hashwerte eines adaptiven Verfahrens gespeichert werden (NFA-01).

**Entscheidung.** `werkzeug.security.generate_password_hash` mit der Voreinstellung scrypt. Für unbekannte, gesperrte oder deaktivierte Konten wird ein Vergleichshash geprüft, damit die Antwortzeit nicht verrät, ob ein Benutzername existiert.

**Verworfen.** bcrypt oder Argon2 als zusätzliche Bibliothek; Werkzeug ist bereits als Abhängigkeit von Flask vorhanden.

## AE-12 Zugriffskontrolle mit Deklaration je View (secure by default)

**Kontext.** Der Server prüft jeden Zugriff nach der Rechtematrix (NFA-02); ein direkter Aufruf geschützter Adressen mit falscher Rolle muss scheitern.

**Entscheidung.** Die Rechtematrix steht als Daten in `domain/permissions.py`. Jede View deklariert ihren Zugriff mit `@public`, `@login_required` oder `@requires(Permission…)`; eine zentrale Prüfung vor jeder Anfrage wertet die Deklaration aus. Views ohne Deklaration sind gesperrt (HTTP 403). Ein Test stellt sicher, dass jede Route eine Deklaration hat.

**Verworfen.** Prüfung einzeln in jeder View: Eine vergessene Prüfung würde einen Bereich öffnen.

## AE-13 Testzugänge je Rolle mit dokumentiertem Passwort

**Kontext.** Für die Abnahme braucht jede Rolle einen Testzugang (US-21); Testzugänge sind von der Pflicht zur Passwortänderung ausgenommen (US-17).

**Entscheidung.** Existiert beim Start noch kein Konto, legt PraxisRecall drei Testzugänge nach den Personas an (`sabine.keller`, `laura.weber`, `thomas.brandt`; Format nach Ä-28) mit dem in der README dokumentierten Passwort `PraxisRecall-Test`.

**Folgen.** Vertretbar nur im Prototyp mit synthetischen Daten (NFA-08), der ausschließlich auf 127.0.0.1 läuft (NFA-07). Für einen Echtbetrieb wären die Testzugänge zu entfernen.

## AE-14 Zugriffsprotokoll auch für An- und Abmeldungen

**Kontext.** Jeder Zugriff auf eine Akte wird protokolliert (NFA-03); die Administration soll unberechtigte Zugriffe erkennen können (US-19).

**Entscheidung.** Neben den Aktenzugriffen protokolliert PraxisRecall Anmeldung, fehlgeschlagene Anmeldung bekannter Konten, Kontosperre, Abmeldung, Sitzungsablauf und Passwortänderung. Einträge sind unveränderlich; Trigger in der Datenbank weisen UPDATE und DELETE zurück (GR-26).

## AE-15 Generische Änderungshistorie in einer Tabelle

**Kontext.** Jede Änderung eines Eintrags muss mit altem und neuem Inhalt, Zeitpunkt und Person nachvollziehbar bleiben (GR-07, NFA-04). Das Datenmodell sieht dafür die Klasse Änderungseintrag mit Objekttyp, Objekt-ID, altem und neuem Inhalt vor.

**Entscheidung.** Eine Tabelle `change_record` nimmt die Einträge aller Arten auf; alter und neuer Inhalt werden als JSON gespeichert. Services erzeugen den Eintrag mit `record_change` in derselben Unit of Work wie die Änderung. Trigger verhindern Änderungen und Löschungen (GR-26). Erste Nutzung sind die Benutzerkonten (US-17); Passwort-Hashes werden nie in die Historie geschrieben.

**Verworfen.** Eine Versionstabelle je Eintragsart: viel gleichartiger Code, und eine Historie über alle Arten wäre schwer abzufragen.

**Folgen.** Die Anzeige der Historie (US-18) braucht deutsche Feldbezeichnungen je Eintragsart.

## AE-16 Neutrale Meldung auch während einer Sperre

**Kontext.** US-01 AK (2) verlangt, dass eine fehlgeschlagene Anmeldung nicht verrät, welche Angabe falsch war. Nach fünf Fehlversuchen ist ein Konto für 15 Minuten gesperrt (NFA-05).

**Entscheidung.** Auch während einer Sperre erscheint die neutrale Meldung „Anmeldung nicht möglich. Bitte Eingaben prüfen.“ Ein fester Hinweis unter dem Anmeldeformular nennt die Sperrregel für alle. Die Administration kann Sperren vorzeitig aufheben (Ä-01).

**Begründung.** Ein Hinweis, der nur bei existierenden Konten auf die Sperre aufmerksam macht, würde gültige Benutzernamen verraten. Das OWASP Authentication Cheat Sheet empfiehlt eine allgemeine Fehlermeldung auch für gesperrte oder deaktivierte Konten.

## AE-17 Passwortregel nach D11, angelehnt an NIST

**Kontext.** Die Regel für neue Passwörter legt Dialog D11 fest; gespeichert werden sie nach NFA-01 nur als gesalzene Hashes (AE-11).

**Entscheidung.** Neue Passwörter haben mindestens 12 und höchstens 200 Zeichen und entsprechen nicht dem Benutzernamen. Alle Zeichen sind erlaubt, sodass auch Passphrasen mit Leerzeichen und Umlauten möglich sind. Zusammensetzungsregeln gibt es keine; NIST SP 800-63B-4 (Abschnitt 3.1.1.2) untersagt sie, weil sie zu vorhersehbaren Mustern führen.

**Abweichungen von NIST SP 800-63B-4.** Die Mindestlänge beträgt 12 statt 15 Zeichen, wie in der Spezifikation festgelegt; die Sperre nach fünf Fehlversuchen begrenzt das Raten von Passwörtern stark. Eine Sperrliste häufiger Passwörter gibt es noch nicht; sie lässt sich nachrüsten. Passwörter werden über HTTP übertragen, aber nur über 127.0.0.1 und damit nicht über ein Netzwerk (NFA-07); für den Betrieb im Praxisnetz ist HTTPS vorgesehen (NFA-20).

## AE-18 Patientensuche über eine normalisierte Namensspalte

**Kontext.** US-04 verlangt die Suche nach Teilen des Namens ohne Unterscheidung von Groß- und Kleinschreibung, einschließlich der Umlaute, und Ergebnisse innerhalb einer Sekunde bei 1.000 Datensätzen. Die SQLite-Funktionen `LOWER` und `LIKE` behandeln Groß- und Kleinschreibung nur für ASCII-Zeichen.

**Entscheidung.** Jede Akte speichert zusätzlich den Namen in normalisierter Form (Python `str.casefold`, z. B. „müller jürgen“; „ß“ wird zu „ss“). Der Suchbegriff wird genauso normalisiert; jedes seiner Wörter muss im Namen vorkommen, unabhängig von der Reihenfolge von Vor- und Nachname. Ein Suchbegriff im Format TT.MM.JJJJ findet zusätzlich das Geburtsdatum, eine Versichertennummer wird exakt verglichen. Die Spalte wird bei jeder Änderung der Stammdaten neu berechnet.

**Verworfen.** Volltextsuche mit SQLite FTS5: findet Wortanfänge, aber keine beliebigen Teilbegriffe, und braucht eine zweite Tabelle. Normalisierung in der Datenbank über eine eigene SQL-Funktion: an die Verbindung gebunden und schwerer zu testen.

**Folgen.** Ein Test mit 1.000 Datensätzen prüft die Antwortzeit (US-04 AK 3).

## AE-19 Gemeinsames Erfassungsformular für Akteneinträge

**Kontext.** Dialog D05 erfasst und bearbeitet Einträge unterschiedlicher Art: Diagnosen, Medikation und später Vitalwerte, Impfungen und Vorsorgeuntersuchungen. Die Formulare unterscheiden sich nur in ihren Feldern.

**Entscheidung.** Eine Vorlage (`entry_form.html`) stellt alle Eintragsarten dar. Jede View beschreibt ihre Felder als Liste mit Name, Beschriftung, Art (Text, Datum, Auswahl), Pflicht und Hinweis. Fehlermeldungen, Versionsfeld (GR-08) und Gestaltung sind damit für alle Eintragsarten gleich.

**Verworfen.** Eine Vorlage je Eintragsart: mehr gleichartiger Code, und Abweichungen bei Meldungen oder Pflichtkennzeichnung wären wahrscheinlicher.

**Folgen.** Neue Eintragsarten brauchen nur eine Feldbeschreibung, Fachregeln in der Domäne und einen Service.

## AE-20 JavaScript nur als progressive Verbesserung

**Kontext.** Alle Seiten werden auf dem Server erzeugt und funktionieren ohne JavaScript. Beim Test von Iteration 1 fiel auf, dass Eingaben in einem Formular ohne Rückfrage verloren gehen, wenn man die Seite verlässt (Ä-08). Das lässt sich nur im Browser erkennen.

**Entscheidung.** Eine einzelne Skriptdatei (`static/js/app.js`, ohne Bibliotheken) beobachtet Formulare mit dem Attribut `data-unsaved-warning`. Verlässt man die Seite mit ungespeicherten Änderungen über einen Link oder ein anderes Formular, erscheint ein Dialog mit den Wahlmöglichkeiten „Weiter bearbeiten“ und „Änderungen verwerfen“; beim Neuladen, Schließen oder Zurückgehen erscheint die Warnung des Browsers. Ohne JavaScript arbeiten alle Formulare unverändert. Die Sicherheitsrichtlinie bleibt bei `script-src 'self'`: kein Inline-Skript, keine fremde Quelle.

**Verworfen.** Ein JavaScript-Framework: unverhältnismäßig für eine einzelne Funktion. Zwischenspeichern von Entwürfen im Browser: Gesundheitsdaten sollen nicht im Browserspeicher liegen.

**Folgen.** Die Logik wird außerhalb der Python-Tests in einer simulierten Browser-Umgebung geprüft; die Python-Tests prüfen Einbindung und Markierung der Formulare.

## AE-21 Eine Tabelle für durchgeführte Maßnahmen

**Kontext.** Im Datenmodell spezialisieren Impfung und Vorsorgeuntersuchung die abstrakte Klasse Durchgeführte Maßnahme. Die Recall-Prüfung (US-14) sucht die letzte Maßnahme mit dem Code einer Regel, ohne die Art zu unterscheiden.

**Entscheidung.** Beide Spezialisierungen liegen mit einem Unterscheidungsmerkmal `kind` in einer Tabelle `performed_measure` (Single Table Inheritance mit SQLAlchemy). Die gemeinsame Oberklasse ist abstrakt und trägt Maßnahmen-Code, Datum und Version. Die Recall-Prüfung fragt damit eine einzige Tabelle ab.

**Verworfen.** Eine Tabelle je Spezialisierung: Die Suche nach der letzten Maßnahme eines Codes bräuchte eine Vereinigung beider Tabellen. Eine Tabelle für die Oberklasse mit verbundenen Tabellen je Spezialisierung: zusätzliche Verknüpfung bei jedem Zugriff ohne Nutzen für den Prototyp.

**Folgen.** Die Spalten der Spezialisierungen sind in der Datenbank optional; Pflichtfelder prüft die Domäne (Tabelle 6). Die Beschreibung eines Eintrags für die Änderungshistorie liest nur die Attribute seiner eigenen Klasse.

## AE-22 Namenslisten nach DIN 5007 über eine SQLite-Sortierregel

**Kontext.** Die Patientenliste wird alphabetisch nach Nachname sortiert und seitenweise angezeigt (Ä-12). SQLite vergleicht Texte standardmäßig nach Zeichencodes; „Müller“ stünde damit hinter allen Namen mit „Mu“ bis „Mz“.

**Entscheidung.** Die Anwendung registriert auf jeder Datenbankverbindung die Sortierregel `GERMAN_NAMES`. Sie vergleicht Namen nach DIN 5007, Variante 2, die für Namenslisten üblich ist: „ä“, „ö“ und „ü“ zählen als „ae“, „oe“ und „ue“, „ß“ als „ss“, Groß- und Kleinschreibung spielen keine Rolle. Die Regel ist eine reine Funktion der Domäne (`name_sort_key`), die Datenbank sortiert und blättert damit selbst (`ORDER BY … COLLATE GERMAN_NAMES`, `LIMIT`, `OFFSET`).

**Verworfen.** Eine zusätzliche Spalte mit einem Sortierschlüssel: Sie bräuchte eine Änderung bestehender Datenbanken. Sortieren in Python: Für jede Seite müssten alle Akten geladen werden.

**Folgen.** Die Sortierregel ist an die Verbindungen der Anwendung gebunden; andere Werkzeuge, die die Datenbankdatei öffnen, kennen sie nicht und sortieren nach Zeichencodes.

## AE-23 Export als geschützter Download ohne Zwischenspeicher

**Kontext.** Der Export enthält die gesamte Akte einer Person (US-20) und wird protokolliert. Ein Aufruf über eine einfache Adresse könnte von einer fremden Seite oder durch ein Vorausladen des Browsers ausgelöst werden und würde dann einen Export protokollieren, den niemand angefordert hat.

**Entscheidung.** Die Schaltfläche „Akte exportieren“ sendet ein Formular mit CSRF-Token per POST (AE-10). Die Antwort ist eine JSON-Datei als Download mit dem Namen aus der Spezifikation und dem Kopf `Cache-Control: no-store`, damit der Browser die Gesundheitsdaten nicht zwischenspeichert. Zeitstempel tragen die lokale Zeitzonenangabe nach RFC 3339; der BMI wird wie in der Anzeige aus Gewicht und zuletzt erfasster Größe abgeleitet. Das Formular ist von der Warnung vor ungespeicherten Änderungen ausgenommen (AE-20), weil ein Download die Seite nicht verlässt.

**Verworfen.** Export über einen Link (GET): einfacher, aber ohne Schutz vor ungewollten Aufrufen.

**Folgen.** Jeder Export erzeugt genau einen Eintrag „Akte exportiert“ im Zugriffsprotokoll.

## AE-24 Impfungen mit impfverantwortlicher Ärzt:in

**Kontext.** Nach US-10 dokumentieren MFA und Ärzt:innen Impfungen; GR-32 ordnet jede Impfung der Praxis einer „impfenden Person der Praxis“ zu. MFA dürfen die Injektion auf ärztliche Anordnung übernehmen; Indikation, Aufklärung und Haftung bleiben ärztlich (Robert Koch-Institut, FAQ „Rechtliche Fragen zum Impfen“). § 22 Abs. 2 IfSG verlangt in der Impfdokumentation Name und Anschrift der für die Durchführung verantwortlichen Person und deren Bestätigung, die nicht an Assistenzpersonal delegiert werden kann.

**Entscheidung.** Die einer Impfung zugeordnete Person ist die impfverantwortliche Ärzt:in; Formular, Register, Änderungshistorie und Export bezeichnen sie als „impfverantwortlich“. Auswählbar sind nur aktive Ärzt:innen; dokumentiert eine Ärzt:in, ist sie vorausgewählt. MFA dokumentieren weiterhin und wählen die verantwortliche Ärzt:in. Wer einen Eintrag erfasst hat, zeigt die Änderungshistorie. Die Datenbank bleibt unverändert.

**Verworfen.** Ein zusätzliches Feld für die durchführende Person neben der verantwortlichen Ärzt:in: bildet die Delegation vollständig ab, braucht aber eine neue Spalte und eine Änderung des Datenmodells aus Phase 1.

**Folgen.** Nicht festgehalten wird, wer die Injektion tatsächlich verabreicht hat; das ist eine bewusste Grenze des Prototyps. Termine bleiben nach US-12 einer Ärzt:in zugeordnet; eigene Impfsprechstunden von MFA sind nicht vorgesehen.

## AE-25 Termine in UTC, Sprechzeiten als lokale Uhrzeiten

**Kontext.** PraxisRecall speichert alle Zeitpunkte in UTC und zeigt sie in der Zeitzone des Rechners an. Sprechzeiten sind dagegen wiederkehrende Uhrzeiten je Wochentag, etwa „Montag 08:00–12:00“, und gelten im Sommer wie im Winter zur selben Ortszeit. Die Prüfungen nach GR-14 bis GR-16 vergleichen Termine mit diesen Uhrzeiten.

**Entscheidung.** Der Beginn eines Termins wird wie jeder Zeitpunkt in UTC gespeichert, die Dauer in Minuten. Sprechzeiten werden als lokale Uhrzeiten mit Wochentag ohne Datum gespeichert. Der `CalendarService` rechnet beim Lesen und Speichern um; die Regeln im Paket `domain` arbeiten durchgehend mit lokaler Zeit.

**Verworfen.** Termine in lokaler Zeit speichern: einfacher, aber abweichend von allen übrigen Zeitstempeln und in der Stunde der Umstellung auf Winterzeit mehrdeutig. Sprechzeiten in UTC speichern: Sie würden sich bei jeder Zeitumstellung um eine Stunde verschieben.

**Folgen.** Die Umrechnung liegt an einer Stelle im Service. Tagesgrenzen für Kalender und Startseite bestimmt dieselbe Funktion wie bei den übrigen Datumsanzeigen.

## AE-26 Vorgeschlagene Dauer je Terminart

**Kontext.** Die Dauer ist in D08 ein Pflichtfeld (GR-14). Termine derselben Art dauern meist gleich lang, und die Terminvergabe soll mit wenigen Interaktionen möglich sein (NFA-11).

**Entscheidung.** Jede Terminart hat eine vorgeschlagene Dauer: Akutsprechstunde 10, Check-up 30, Impfung 15, Kontrolle 20 und Vorsorge 30 Minuten. Wird D08 mit einer Terminart aufgerufen, etwa aus einem Fälligkeitshinweis (US-15), ist die Dauer vorbelegt. Wählt man die Terminart im Dialog, setzt ein Skript die vorgeschlagene Dauer, solange keine andere gewählt wurde. Die Dauer bleibt in 5-Minuten-Schritten änderbar.

**Verworfen.** Feste Dauer je Terminart: zu starr für Einzelfälle. Dauer je Terminart als Einstellung der Praxis: flexibler, aber ein zusätzlicher Dialog ohne Anforderung im Prototyp.

**Folgen.** Die Werte stehen in der Aufzählung `AppointmentKind`; eine Änderung erfordert eine neue Programmversion. Ohne JavaScript wählt man die Dauer selbst (AE-20).

## AE-27 Kalender als Tabelle in Fünf-Minuten-Zeilen mit passiver Aktualisierung

**Kontext.** Die Content Security Policy erlaubt Stile nur aus eigenen Dateien (`style-src 'self'`, NFA-06). Kalender positionieren Termine üblicherweise mit berechneten Inline-Stilen für Lage und Höhe; das ist damit ausgeschlossen. Außerdem sollen Änderungen anderer Arbeitsplätze spätestens nach 30 Sekunden erscheinen, ohne dass die Aktualisierung die Sitzung verlängert (US-13, NFA-05).

**Entscheidung.** Der Server berechnet ein Raster: eine Tabelle mit einer Zeile je fünf Minuten, in der jeder Termin eine Zelle über so viele Zeilen belegt, wie seine Dauer verlangt (`rowspan`). Die Zeitleiste der Konfliktmeldung in D08 entsteht ebenso mit `colspan`. Das Raster ist zusätzlich als HTML-Fragment unter einer eigenen Adresse abrufbar. Ein Skript lädt es alle 15 Sekunden und ersetzt es nur, wenn sich etwas geändert hat. Die Adresse ist als passiv gekennzeichnet und zählt nicht als Aktivität; ist die Sitzung abgelaufen, wechselt die Seite zur Anmeldung.

**Verworfen.** `'unsafe-inline'` für Stile: schwächt den Schutz gegen eingeschleuste Inhalte. Server-Sent Events oder WebSockets: Änderungen erschienen sofort, aber jede offene Verbindung belegt bei Waitress dauerhaft einen Thread, und die geforderten 30 Sekunden erreicht auch die regelmäßige Abfrage.

**Folgen.** Der Kalender funktioniert vollständig ohne JavaScript, dann mit Aktualisierung durch Neuladen (AE-20). Die Rasterberechnung ist eine reine Funktion und mit Unit-Tests prüfbar. Abgesagte Termine stehen in einer Liste unter dem Raster.

## AE-28 Recall-Prüfung als Domänenfunktion mit gespeicherten Hinweisen

**Kontext.** Die Recall-Prüfung läuft beim Öffnen der Fälligkeitsübersicht für alle Personen und beim Öffnen einer Akte für eine Person (Spezifikation, Abschnitt 3.1). Mehrere Arbeitsplätze können sie gleichzeitig anstoßen, ohne dass doppelte Hinweise entstehen dürfen (GR-33, NFA-16). Die Zahl überfälliger Hinweise in der Navigation soll ohne eigene Prüfung auskommen (GR-28, NFA-15), und die Vorschau der Regelverwaltung (D12) braucht dieselbe Logik, ohne etwas zu speichern.

**Entscheidung.** Die Regeln GR-19 bis GR-22 bilden eine Funktion im Paket `domain`, die eine Regel für die Daten einer Person bewertet und keine Datenbank kennt. Der Service lädt die Daten aller zu prüfenden Personen mit drei Abfragen (Personen, offene Diagnosen, letzte Maßnahme je Code), unabhängig von ihrer Zahl, und speichert das Ergebnis als Fälligkeitshinweis. Die Prüfung läuft in einer schreibenden Transaktion, die parallele Prüfungen nacheinander ausführt; ein Teilindex über Person und Regel für nicht geschlossene Hinweise schließt Dubletten zusätzlich in der Datenbank aus. Hinweise, deren Grundlage entfallen ist, werden mit Zeitpunkt geschlossen und bleiben erhalten.

**Verworfen.** Hinweise nur berechnen und nicht speichern: Die Navigation müsste bei jedem Seitenaufruf alle Akten prüfen, und der Status „eingeplant“ braucht eine dauerhafte Verknüpfung mit dem Termin (GR-23). Prüfung durch einen zeitgesteuerten Hintergrundprozess: zusätzliche Komponente, und die Übersicht wäre beim Öffnen nicht aktuell.

**Folgen.** Fälligkeitsübersicht, Akte und Vorschau rechnen mit derselben Funktion und stimmen deshalb überein. Mit 5.000 Personen dauert die Prüfung aller Akten im Test unter einer Sekunde. Damit die gespeicherten Hinweise auch zwischen zwei Aufrufen der Übersicht stimmen, prüft die Anwendung eine Person zusätzlich nach jeder Änderung ihrer Akte (Ä-22).

## AE-29 Testdaten aus einem Generator beim ersten Start

**Kontext.** Die Anwendung soll bei der Abnahme mit realistischen Testdaten starten (US-21). Termine und Fälligkeiten hängen vom aktuellen Datum ab und müssen auch zutreffen, wenn das Programm erst Wochen nach seiner Erstellung zum ersten Mal startet (AK 5). Die Messung der Antwortzeiten braucht einen Datenbestand mit 1.000 Personen (NFA-15). Keine Angabe darf einer realen Person gehören (R05).

**Entscheidung.** Ein Generator im Paket `services` erzeugt die Testdaten beim ersten Start mit leerem Datenverzeichnis. Er legt Personen in fünf Altersgruppen an und ergänzt nach Alter chronische Diagnosen mit passender Medikation, akute Diagnosen, Allergien, Vitalwerte, Impfungen, Vorsorgeuntersuchungen und Einwilligungen, dazu die Sprechzeiten zweier Ärzt:innen und deren Termine montags bis freitags außerhalb der gesetzlichen Feiertage in Berlin, wo die Adressen der Testdaten liegen. Alle Datumsangaben rechnet er vom Tag des ersten Starts aus. Szenarien je Maßnahme sorgen dafür, dass aktuelle, fällige, überfällige und fehlende Maßnahmen vorkommen; einige Hinweise werden über die Terminvergabe eingeplant. Gespeichert wird über dieselben Modelle und Services wie in den Dialogen, und jeder Eintrag erhält seinen Eintrag in der Änderungshistorie. Ein fester Startwert des Zufallsgenerators macht die Daten reproduzierbar. E-Mail-Adressen verwenden die Beispieldomain `example.org`, Telefonnummern den Bereich 030 23125 000 bis 999, den die Bundesnetzagentur für Medienproduktionen bereitstellt. Die Erzeugung ist in den Einstellungen standardmäßig aus; erst die Einstellungen aus der Umgebung beim Programmstart schalten sie ein, `PRAXISRECALL_NO_TEST_DATA` schaltet sie ab.

**Verworfen.** Eine mitgelieferte Beispieldatenbank: Termine und Fälligkeiten wären auf ihr Erstellungsdatum festgelegt und bei der Abnahme veraltet, und jede Schemaänderung verlangte eine neue Datei. Eine Bibliothek für Zufallsdaten wie Faker: eine zusätzliche Abhängigkeit, die Zusammenhänge zwischen Alter, Diagnose, Medikation und Maßnahmen wären trotzdem selbst zu programmieren, und erzeugte Telefonnummern könnten realen Anschlüssen gehören. Ein eigener Befehl zum Erzeugen: ein zusätzlicher Schritt vor der Abnahme, den US-21 gerade vermeiden soll.

**Folgen.** Neue Testdaten entstehen nur mit einem neuen, leeren Datenverzeichnis; ein Update des Programmordners lässt vorhandene Daten unverändert. Die automatisierten Tests beginnen ohne Testdaten und prüfen den Generator in eigenen Integrationstests, auch mit verschiedenen Startdaten. Die Messung nach NFA-15 in `tests/performance` erzeugt ihre 1.000 Personen mit demselben Generator. Die Verteilung von Diagnosen und Maßnahmen ist plausibel, aber nicht epidemiologisch repräsentativ. Feiertage kennt nur der Generator; die Anwendung selbst bietet auch an Feiertagen die Sprechzeiten zur Terminvergabe an.

## AE-30 Maßnahmen-Codes aus Standardliste und Recall-Regeln

**Kontext.** Maßnahmen-Codes verbinden dokumentierte Impfungen und Untersuchungen mit den Recall-Regeln; die Formulare lassen jeden Code im festgelegten Format zu (Ä-09). Vorschläge und Namen kamen bisher nur aus einer festen Liste im Programm. Legte die Administration eine Regel mit einem neuen Code an (US-16), erschien dieser weder in den Vorschlägen noch mit Namen in der Akte. Die Persona der Administration will Änderungen ohne Programmierung vornehmen (Anforderungsdokument, Tab. 2).

**Entscheidung.** Die Vorschläge bestehen aus der festen Liste der Standardmaßnahmen und den Codes aller aktiven Recall-Regeln. Einen Code, der nicht in der Liste steht, benennt seine Regel; haben mehrere Regeln denselben Code, gilt der Name der ältesten aktiven Regel, sonst der ältesten Regel. Die Funktionen im Paket `domain` erhalten diese Namen als Parameter, der Service lädt sie mit einer Abfrage.

**Verworfen.** Ein eigener Katalog der Maßnahmen mit Verwaltungsdialog: erlaubt auch Codes ohne Regel, braucht aber eine weitere Tabelle und einen Dialog, für die es keine Anforderung gibt. Nur die feste Liste: Jede neue Maßnahme erforderte eine neue Programmversion.

**Folgen.** Ein neuer Code wird mit seiner ersten Regel vorgeschlagen; ohne Regel bleibt er frei eingebbar und erscheint als Code. Der Regelname benennt damit auch die Maßnahme und sollte sie bezeichnen, nicht nur die Bedingung; eine Umbenennung der Regel ändert die Anzeige auch bereits dokumentierter Maßnahmen. Codes deaktivierter Regeln werden nicht mehr vorgeschlagen, behalten aber ihren Namen.

## AE-31 Datenbank-Updates beim Start mit Prüfung der Struktur

**Kontext.** Beim Start legt PraxisRecall fehlende Tabellen an (AE-03); fehlende Spalten bestehender Tabellen ergänzt das nicht. Mit Ä-28 erhält die Tabelle der Benutzerkonten erstmals neue Spalten. Die Daten einer Installation müssen bei einer Aktualisierung erhalten bleiben (NFA-24, R12).

**Entscheidung.** Ein Modul `migrations` im Paket `persistence` enthält je Schemaänderung einen Schritt. Jeder Schritt prüft zuerst die Struktur der Datenbank, hier mit `PRAGMA table_info`, und ändert sie nur, wenn sie fehlt; alle Schritte laufen beim Start in einer schreibenden Transaktion, bevor die Anwendung auf die Daten zugreift. Der erste Schritt (Schemaversion 9) ergänzt Titel, Vor- und Nachname, teilt das bisherige Namensfeld auf und stellt die Benutzernamen auf `vorname.nachname` um. Die neuen Namen werden in zwei Durchgängen gesetzt, damit ein Name, den ein anderes Konto im selben Update abgibt, nie mit dem eindeutigen Index kollidiert. Die Umstellung steht im Protokoll der Anwendung.

**Verworfen.** Alembic: verbreitetes Werkzeug für Migrationen, aber eine weitere Abhängigkeit (AE-09) mit eigener Konfiguration und Versionstabelle für bisher eine Änderung. Neues Datenverzeichnis bei Schemaänderungen: einfach, verletzt aber NFA-24.

**Folgen.** Neue Installationen brauchen keinen Schritt, weil die Tabellen sofort vollständig entstehen; ein erneuter Start ändert nichts. Jede künftige Spaltenänderung braucht einen eigenen Schritt mit Test gegen eine Datenbank des Vorgängerstands. Die Umstellung schreibt keine Einträge in die Änderungshistorie, weil sie keine fachliche Änderung ist.

## AE-32 Schwachstellenprüfung mit pip-audit bei jedem Push

**Kontext.** Zum Abgabezeitpunkt dürfen die eingesetzten Bibliotheken keine bekannten Schwachstellen hoher oder kritischer Schwere haben (NFA-09). AE-09 sieht eine Prüfung mit einem Schwachstellenscanner vor jeder Abgabe vor; eine Prüfung, die nur von Hand läuft, kann vergessen werden.

**Entscheidung.** Die CI prüft bei jedem Push mit pip-audit 2.10.1 alle exakt versionierten Abhängigkeiten aus `requirements.txt` und `requirements-dev.txt` gegen die Schwachstellendatenbank des Python Package Index. Weil die Dateien auch alle indirekten Abhängigkeiten enthalten, prüft pip-audit sie ohne eigene Auflösung (`--no-deps`). Jede bekannte Schwachstelle lässt die CI fehlschlagen, unabhängig von ihrer Schwere. pip-audit ist ein Werkzeug der CI und keine Abhängigkeit der Anwendung.

**Verworfen.** Safety: für die Schwachstellendatenbank ist ein Konto nötig. Dependabot: meldet Schwachstellen im Repository, liefert aber kein Prüfergebnis zu einem bestimmten Stand wie dem Abgabestand.

**Folgen.** Auch der Abgabestand wird geprüft, das Ergebnis steht in der CI. Ist eine Schwachstelle gemeldet, wird die Bibliothek nach AE-09 auf eine Version ohne Schwachstelle aktualisiert; ist das nicht möglich, wird die Ausnahme mit Begründung in diesem Log festgehalten.

## AE-33 Datensicherung mit der Online-Backup-API von SQLite, Wiederherstellung im laufenden Betrieb

**Kontext.** Die Administration soll eine vollständige Sicherungskopie der Datenbank auf ein anderes Laufwerk erstellen und den Datenbestand daraus wiederherstellen können (NFA-17). Währenddessen arbeiten andere Arbeitsplätze weiter. Im WAL-Modus (AE-03) liegen bestätigte Änderungen zeitweise nur in der Datei `-wal`; eine einfache Kopie der Datenbankdatei kann sie verlieren oder einen halb geschriebenen Stand erfassen. Auf Netzlaufwerken sind die Dateisperren, die SQLite braucht, nicht zuverlässig.

**Entscheidung.** Die Online-Backup-API von SQLite kopiert die Datenbank in eine Zwischendatei im Datenverzeichnis; die Kopie zeigt den Stand eines Zeitpunkts, auch wenn andere Arbeitsplätze gleichzeitig schreiben. Die Kopie wird auf das Rollback-Journal umgestellt, damit sie eine einzelne Datei ohne `-wal` und `-shm` ist, und mit `PRAGMA integrity_check` geprüft. In den Sicherungsordner gelangt sie als einfache Dateikopie, unter ihrem endgültigen Namen `praxisrecall-sicherung-JJJJ-MM-TT-hhmmss.db` erst vollständig und auf den Datenträger geschrieben. SQLite arbeitet so nie auf dem Sicherungsmedium. Den Ordner merkt sich PraxisRecall in `backup_folder.txt` im Datenverzeichnis, außerhalb der Datenbank, damit eine Wiederherstellung ihn nicht verändert. Liegt er auf demselben Gerät wie das Datenverzeichnis, weist D14 darauf hin, erstellt die Sicherung aber.

Die Wiederherstellung erfolgt sofort im laufenden Betrieb. Die gewählte Sicherung wird ins Datenverzeichnis kopiert und geprüft: SQLite-Datei im Rollback-Modus, Integrität, alle Tabellen von PraxisRecall, Schemaversion nicht neuer als die des Programms, mindestens ein aktives Konto der Administration. Danach schließt ein Tor in der Persistenzschicht die Datenbank für neue Arbeitseinheiten und wartet höchstens 30 Sekunden, bis die laufenden beendet sind. In diesem Zustand

1. sichert PraxisRecall den aktuellen Stand als `…-vor-wiederherstellung.db` in den Sicherungsordner; misslingt das, beginnt die Wiederherstellung nicht,
2. ersetzt die Online-Backup-API den Inhalt der Datenbank in einer Transaktion, also ganz oder gar nicht,
3. bringen die Schritte aus AE-31 eine Sicherung einer früheren Version auf das aktuelle Schema; misslingt das, spielt PraxisRecall den eben gesicherten Stand zurück.

Anfragen, die währenddessen eintreffen, warten am Tor und arbeiten danach mit den wiederhergestellten Daten. Anschließend ersetzt ein neuer geheimer Schlüssel den alten, auch in `secret.key`. Jede Sitzung trägt eine aus dem Schlüssel abgeleitete Kennung (HMAC); so enden alle Sitzungen, auch solche, deren Anfrage am Tor gewartet hat, spätestens mit ihrer nächsten Anfrage. Bis zum nächsten Start bleibt der alte Schlüssel zum Lesen der Sitzungscookies gültig (`SECRET_KEY_FALLBACKS` von Flask), damit beendete Sitzungen erkannt werden und die Anmeldeseite den Grund nennt. Sicherung und Wiederherstellung stehen im Zugriffsprotokoll, die Wiederherstellung im wiederhergestellten Protokoll, sofern das Konto dort besteht; Dateinamen stehen im technischen Protokoll.

**Verworfen.** Wiederherstellung beim nächsten Start: einfacher, weil dann keine Anfrage läuft, verlangt aber einen Neustart am Rechner der Praxis und lässt alle Arbeitsplätze bis dahin mit dem alten Stand weiterarbeiten. Kopieren der Datenbankdatei: im WAL-Modus nicht konsistent, solange geschrieben wird. `VACUUM INTO`: erzeugt ebenfalls eine konsistente Kopie, deckt aber nur die Sicherung ab; die Online-Backup-API dient beiden Richtungen. Sitzungen ohne neuen Schlüssel zu beenden, etwa über eine Liste beendeter Sitzungen: Flask speichert Sitzungen im signierten Cookie, eine solche Liste müsste in jeder Anfrage geprüft und über Neustarts hinweg gespeichert werden.

**Folgen.** Eine Wiederherstellung setzt auch Zugriffsprotokoll und Änderungshistorie auf den Stand der Sicherung zurück. Die Einträge seit der Sicherung verschwinden damit aus dem laufenden Bestand, bleiben aber vollständig in der Sicherung „vor Wiederherstellung“ erhalten, die sich mit D14 ebenso wiederherstellen lässt. Einzelne Einträge werden weiterhin nie geändert oder gelöscht (GR-26); eingespielt wird nur der Gesamtstand eines früheren Zeitpunkts, und die Wiederherstellung selbst steht im Protokoll. Sicherungen enthalten alle Patientendaten unverschlüsselt (NFA-10 ist nicht umgesetzt); D14 weist darauf hin, Aufbewahrung und Löschung alter Sicherungen liegen bei der Administration. Während einer Wiederherstellung warten die übrigen Arbeitsplätze; mit den Testdaten (60 Personen) dauerte sie im Test unter 0,2 Sekunden. Das Laufwerk wird über das Gerät im Dateisystem erkannt: Zwei Partitionen derselben Festplatte gelten als verschiedene Laufwerke.

## AE-34 Ruhiger Seitenwechsel: statische Dateien zwischenspeichern, Übergänge mit View Transitions

**Kontext.** PraxisRecall ist eine klassische Mehrseitenanwendung: Jeder Klick in der Navigation oder auf ein Register der Akte lädt eine neue Seite vom Server. Dabei zitterten Titel und Navigation sichtbar. Eine Messung mit Chrome (`docs/nachweise/seitenwechsel.md`) ergab drei Ursachen: Flask lieferte Stylesheet, Skript und Schriften mit `Cache-Control: no-cache` aus, der Browser fragte sie bei jedem Seitenwechsel erneut an, und die Schriften wurden erst nach dem ersten Bild angewendet (`font-display: swap`), sodass Text kurz in der Ersatzschrift erschien und dann umbrach (Layoutverschiebung bis 0,18). Die Bildlaufleiste erschien nur auf langen Seiten und verschmälerte dann das Layout um ihre Breite. Das fett gesetzte aktive Register war breiter als im Normalschnitt und verschob die übrigen Register; je nach geöffnetem Register brach die Registerleiste anders um, und der Inhalt sprang bei 1440 Pixel Fensterbreite um 47 Pixel.

**Entscheidung.** Die Ursachen werden beseitigt, und Browser, die es können, blenden die Seiten ineinander über:

1. Statische Dateien darf der Browser ein Jahr lang zwischenspeichern (`Cache-Control: public, max-age=31536000`); Seiten bleiben `no-store` (NFA-06). Jede mit `url_for` erzeugte Adresse einer statischen Datei trägt einen Fingerabdruck ihres Inhalts (`?v=` und die ersten zehn Stellen des SHA-256-Werts), sodass eine geänderte Datei nach einem Update eine neue Adresse erhält.
2. Der Platz der Bildlaufleiste ist immer reserviert (`scrollbar-gutter: stable`).
3. Jedes Register ist so breit wie sein Name in fetter Schrift.
4. Seitenwechsel nutzen die View Transitions zwischen Dokumenten (`@view-transition { navigation: auto; }`), allein mit CSS. Unveränderte Teile wie Navigation und Kopf der Akte bleiben dabei unbewegt, geänderter Inhalt blendet in 0,2 Sekunden über, und die goldenen Markierungen des aktiven Navigationspunkts und des geöffneten Registers gleiten als eigene Elemente zum neuen Eintrag. Bei der Einstellung „Bewegung reduzieren“ gibt es keinen Übergang (`prefers-reduced-motion`).

**Verworfen.** Eine Einzelseitenanwendung oder das Nachladen von Seitenteilen per Skript (etwa mit htmx oder Turbo): Jede Navigation hinge von JavaScript ab, Verlauf, Fokus und Bildschirmleser-Ansagen müssten nachgebaut und die Skripte (Warnung vor ungespeicherten Änderungen, Kalender, Filter) nach jedem Austausch neu gestartet werden; das widerspricht der progressiven Verbesserung (AE-20) und brächte eine weitere Abhängigkeit. Vorabladen von Seiten beim Überfahren eines Links (Speculation Rules): Das Zugriffsprotokoll verzeichnete dann Akten, die niemand geöffnet hat (NFA-03). `font-display: block` oder `optional`: verdeckt die Ursache nur und zeigt beim ersten Start unsichtbaren Text oder die Ersatzschrift.

**Folgen.** Nach der Änderung kommen Stylesheet und Schriften beim Seitenwechsel aus dem Zwischenspeicher, auf keiner gemessenen Seite verschiebt sich das Layout, und das erste Bild steht schneller (Messung). Ändert sich eine Schriftdatei, braucht sie einen neuen Dateinamen, weil das Stylesheet sie ohne Fingerabdruck lädt. Firefox unterstützt View Transitions zwischen Dokumenten noch nicht (Stand Dezember 2026); dort wechseln die Seiten ohne Übergang, aber ebenfalls ohne Zittern. Technisch bleibt jeder Seitenwechsel ein gewöhnlicher Seitenaufruf; die Übergänge brauchen kein JavaScript.

## AE-35 „Zuletzt geöffnet“ aus dem Zugriffsprotokoll, „Zuletzt bearbeitet“ aus der Änderungshistorie

**Kontext.** Die Mock-ups der Spezifikation zeigen unter der Navigation die zuletzt geöffneten Akten der angemeldeten Person (Ä-33). Dafür muss PraxisRecall je Person wissen, welche Akten sie zuletzt geöffnet hat. Diese Information entsteht bereits: Das Zugriffsprotokoll verzeichnet jedes Öffnen eines Registers einer Akte mit Person und Zeitpunkt (NFA-03, Ä-14). Ebenso verzeichnet die Änderungshistorie jedes Anlegen und Ändern von Recall-Regeln und Benutzerkonten mit der ausführenden Person (US-16 AK 4, US-17, AE-15).

**Entscheidung.** Die Liste „Zuletzt geöffnet“ liest die eigenen Einträge der angemeldeten Person im Zugriffsprotokoll, und zwar nur Öffnungen von Registern einer Akte (`RECORD_VIEWS`). Aus den neuesten 200 dieser Einträge nimmt sie die ersten drei verschiedenen Akten. Die Liste „Zuletzt bearbeitet“ der Administration liest auf dieselbe Weise ihre eigenen Einträge der Änderungshistorie zu Recall-Regeln und Benutzerkonten. Damit beide Abfragen bei jedem Seitenaufbau schnell bleiben, erhalten Zugriffsprotokoll und Änderungshistorie je einen Index über Person und laufende Nummer (Schemaversion 10). Bestehende Datenbanken erhalten fehlende Indizes beim Start, wiederhergestellte Sicherungen einer früheren Version bei der Wiederherstellung (AE-31, AE-33). Seiten zu Serverfehlern lesen für die Navigation nichts aus der Datenbank, weder die Listen noch die Zahl überfälliger Hinweise, weil die Datenbank selbst die Ursache des Fehlers sein kann.

**Verworfen.** Speichern in der Sitzung: Die Liste wäre nach jeder Abmeldung und jeder automatischen Abmeldung wegen Inaktivität (NFA-05) leer, also gerade nach einer Pause, und Patientennummern stünden im Sitzungscookie. Eigene Tabelle „zuletzt geöffnet“: wiederholt Daten des Zugriffsprotokolls und schafft einen zweiten Bestand darüber, wer welche Akte geöffnet hat, für den eigene Lösch- und Prüfregeln nötig wären. Speicher des Browsers (`localStorage`): Die Namen blieben auf dem Arbeitsplatz und wären für die nächste Person am selben Browser sichtbar.

**Folgen.** Es entstehen keine neuen Daten über die Arbeit der Personen. Jede Person sieht nur, was sie selbst geöffnet oder geändert hat, und Namen von Akten nur mit dem Recht, Akten zu lesen; Einträge anderer Personen erscheinen nie. Die Navigation nutzt das Protokoll damit zu einem weiteren Zweck neben der Kontrolle der Zugriffe. Für die Vereinbarkeit beider Zwecke nach Art. 6 Abs. 4 DSGVO spricht, dass die Liste einer Person nur zeigt, was sie selbst getan hat, und niemandem sonst etwas offenlegt. Bei 300.000 Protokolleinträgen dauert das Ermitteln der Liste mit Index für jede Person rund eine Millisekunde (Messung mit 1.000 Testpersonen und sechs Konten, Median aus 20 Abfragen). Ohne Index waren es für eine Person mit wenigen eigenen Einträgen rund 15 Millisekunden, weil SQLite dann das ganze Protokoll durchsucht, und die Dauer wüchse mit dem Protokoll. Die Leistungsmessung zu NFA-15 mit 1.000 Personen ergibt mit der Liste im Median höchstens 23 Millisekunden je Seite und 84 Millisekunden für die Fälligkeitsübersicht (Grenzen zwei und fünf Sekunden). Wer mehr als 200 Register nacheinander in weniger als drei verschiedenen Akten öffnet, sieht entsprechend weniger Einträge. Weil die Listen aus den Daten stammen, setzt eine Wiederherstellung sie auf den Stand der Sicherung zurück. Das bloße Ansehen einer Regel oder eines Kontos wird nicht protokolliert und erscheint deshalb nicht in „Zuletzt bearbeitet“.

## AE-36 Ablehnung als Eintrag der Akte, Status des Hinweises aus der Recall-Prüfung

**Kontext.** US-31 verlangt, die Ablehnung einer fälligen Maßnahme nach Aufklärung zu dokumentieren und den Hinweis bis zur Wiedervorlage ruhen zu lassen (Ä-34). Hinweise sind berechnete Daten: Die Recall-Prüfung erzeugt, aktualisiert und schließt sie bei jedem Lauf (AE-28, GR-33). Den Status eines Hinweises bestimmte bisher allein der Termin, der ihn einplant (GR-23). Eine Aufklärung gehört dagegen in die Akte (§ 630f Abs. 2 S. 1 BGB) und muss wie jeder Eintrag nachvollziehbar bleiben (GR-07).

**Entscheidung.** Die Ablehnung ist ein eigener Eintrag der Akte (Tabelle `measure_refusal`) mit Maßnahmen-Code, Tag der Ablehnung, Wiedervorlage, Aufklärung und Begründung, aufklärender Ärzt:in und gegebenenfalls Tag der Rücknahme, mit Versionszähler und Änderungshistorie. Die Recall-Prüfung liest die geltenden Ablehnungen zusammen mit den Vorereignissen und entscheidet den Status jedes Hinweises: Ein eingeplanter Termin geht vor (GR-23), eine geltende Ablehnung macht einen fälligen oder überfälligen Hinweis „abgelehnt“, sonst ist er offen (GR-35). Wie beim Termin merkt sich der Hinweis die Ablehnung (`refusal_id`), damit D04 und D09 Ablehnung und Wiedervorlage ohne weitere Abfrage zeigen. Die Ablehnung gilt für den Maßnahmen-Code und nicht für eine Regel, weil auch durchgeführte Maßnahmen über den Code mit den Regeln verbunden sind (Ä-09); sie wirkt damit auch, wenn eine andere Regel derselben Maßnahme greift. Hinweise „Daten unvollständig“ ruhen nicht, weil fehlende Angaben unabhängig von einer Ablehnung zu ergänzen sind. Schemaversion 11 ergänzt Tabelle und Spalte; bestehende Datenbanken erhalten sie beim Start, ältere Sicherungen bei der Wiederherstellung (AE-31, AE-33).

**Verworfen.** Status direkt am Hinweis setzen: Die nächste Recall-Prüfung überschriebe ihn, und die Ablehnung stünde weder in der Akte noch in der Historie oder im Export. Ablehnung als Untersuchung mit besonderem Ergebnis: Sie zählte als Vorereignis und verschöbe die Fälligkeit, als sei die Maßnahme durchgeführt worden (GR-20). Hinweis bis zur Wiedervorlage schließen: Die Praxis sähe nicht mehr, dass die Maßnahme aussteht und warum.

**Folgen.** Abgelehnte Hinweise stehen in D09 nur unter „Alle“ und „Abgelehnt“ und zählen in der Navigation nicht (GR-28). Wird die Maßnahme nach der Ablehnung doch durchgeführt, endet die Ablehnung von selbst; eine Rücknahme ohne Durchführung trägt die Ärzt:in ein. Die Wiedervorlage ist eine Frist für die Recall-Prüfung, keine Nachricht an die Person. Ab diesem Tag ist der Hinweis wieder offen und, weil sein Fälligkeitsdatum bleibt, meist überfällig. Die Testdaten enthalten Ablehnungen verschiedener Maßnahmen, eine davon mit erreichter Wiedervorlage. Der Export trägt die Formatversion 1.1.

## AE-37 Medikationsplan als Druckansicht, PDF über den Druckdialog des Browsers

**Kontext.** US-26 verlangt, den Medikationsplan als PDF auszugeben, damit Patient:innen ihn mitnehmen können (Ä-35). Die Standardbibliothek von Python erzeugt keine PDF-Dateien. Die beiden geprüften Bibliotheken setzen Pillow voraus: reportlab 5.1.3 (BSD-Lizenz) zusätzlich charset-normalizer, fpdf2 2.9.0 (LGPL-3.0) zusätzlich fontTools. Jede brächte damit mindestens drei weitere Abhängigkeiten, Pillow mit nativen Bestandteilen, in `requirements.txt`, die Schwachstellenprüfung (AE-32) und das Programmpaket.

**Entscheidung.** PraxisRecall zeigt den Plan als eigene Seite ohne Navigation. Ihr Druckstil gibt nur den Plan aus, über eine benannte Druckseite im Querformat A4 wie beim bundeseinheitlichen Medikationsplan; die übrigen Seiten bleiben davon unberührt. Die Schaltfläche „Drucken“ öffnet den Druckdialog des Browsers, in dem die ausdruckende Person einen Drucker oder „Als PDF speichern“ wählt. Edge, Chrome und Firefox (NFA-18) bringen diese Funktion mit. Ohne JavaScript ist die Schaltfläche ausgeblendet, und die Seite nennt den Weg über Strg+P (AE-20).

**Verworfen.** reportlab oder fpdf2: zusätzliche Abhängigkeiten, ein Layout in Python-Code statt in Vorlage und Stylesheet, und die Schriften der Oberfläche müssten eigens eingebettet werden. Ein eigener PDF-Schreiber ohne Bibliothek: Für Zeilenumbrüche in Tabellenzellen bräuchte er die Laufweiten der Schrift, der Aufwand stünde in keinem Verhältnis zum Nutzen.

**Folgen.** Es kommt keine Abhängigkeit hinzu; Plan und Oberfläche verwenden dieselben Schriften und Farben. Der Plan wird nicht gespeichert. Eine PDF-Datei entsteht nur, wenn die ausdruckende Person sie im Druckdialog ausdrücklich speichert, sodass keine Gesundheitsdaten ungefragt im Download-Ordner liegen. Das Erstellen steht im Zugriffsprotokoll; ob gedruckt wurde, kann die Anwendung nicht feststellen. Kopf- und Fußzeilen des Browsers mit Adresse und Datum lassen sich im Druckdialog ausschalten, die Seite weist darauf hin. Die automatischen Tests prüfen den Inhalt der Seite; die Druckausgabe wurde mit Chrome als PDF geprüft (A4 quer).

## AE-38 Einzeltasten-Kürzel der Navigation, je Konto abschaltbar

**Kontext.** Die Mock-ups der Phase 1 zeigen neben jedem Bereich der Navigation eine Taste (Ä-05). Kürzel aus einer einzelnen Zeichentaste sind schnell, lösen aber leicht ungewollt aus, besonders bei Spracheingabe: Ein diktiertes Wort wird zu einer Folge von Tastendrücken und wechselt den Bereich. WCAG 2.2, Erfolgskriterium 2.1.4 (Stufe A), verlangt deshalb, dass sich solche Kürzel ausschalten, auf eine Kombination mit einer Taste wie Strg oder Alt umlegen oder nur bei Fokus auf dem Bedienelement nutzen lassen; das gilt auch für Folgen von Zeichentasten. In der Praxis teilen sich mehrere Personen die Arbeitsplätze am Empfang und in den Behandlungsräumen.

**Entscheidung.** Die Bereiche behalten die Einzeltasten der Mock-ups, die Datensicherung (D14) erhält D. Jede Person kann die Kürzel im neuen Dialog D16 für ihr Konto aus- und wieder einschalten; die Einstellung steht beim Konto (Schemaversion 12), gilt an jedem Arbeitsplatz und ist voreingestellt eingeschaltet. Nur für Personen mit eingeschalteten Kürzeln schreibt der Server die Taste, `aria-keyshortcuts` und `data-shortcut` in die Navigation. Ein kleines Skript wertet eine Taste nur aus, wenn weder Strg, Alt noch die Windows-Taste gedrückt ist, kein Feld und keine Auswahlliste den Fokus hat und kein Dialog offen ist. Es klickt dann den Link, sodass die Rückfrage bei ungespeicherten Eingaben greift (Ä-08). Esc verlässt ein Feld, etwa das Suchfeld, das beim Öffnen der Patientensuche den Fokus hat. Das Umschalten erhöht den Versionszähler des Kontos nicht, weil es keine fachliche Änderung ist; ein gleichzeitig geöffnetes Formular der Benutzerverwaltung bleibt gültig (AE-05).

**Verworfen.** Kombinationen mit Alt oder das HTML-Attribut `accesskey`: In Chrome öffnet Alt+F das Browsermenü und Alt+D springt in die Adressleiste; `accesskey` verlangt in Firefox zusätzlich die Umschalttaste, dieselbe Taste wäre also je Browser anders zu drücken. Kombinationen mit Strg sind weitgehend vom Browser belegt, etwa Strg+K, Strg+F und Strg+P. Kürzel nur bei Fokus in der Navigation: Sie sparen keinen Weg. Tastenfolgen wie G, dann K: Sie fallen ebenfalls unter 2.1.4 und sind langsamer. Die Einstellung im Browser (`localStorage`): Sie gälte für alle, die einen Arbeitsplatz teilen, und folgte der Person nicht an einen anderen. Frei belegbare Tasten: Das Ausschalten genügt dem Kriterium, eine Belegungsseite wäre Aufwand ohne erkennbaren Bedarf. Die Kürzel ganz streichen: Die Mock-ups sehen sie vor, und sie verkürzen die häufigen Wechsel zwischen Kalender, Akten und Fälligkeiten (NFA-11).

**Folgen.** Die Klasse Benutzer erhält ein Attribut, das allein der Bedienbarkeit dient (NFA-08). Ältere Datenbanken und Sicherungen erhalten es beim Start bzw. bei der Wiederherstellung, eingeschaltet (AE-31). Screenreader fangen im Lesemodus einzelne Buchstaben selbst ab, die Kürzel stören sie dort nicht; `aria-keyshortcuts` nennt die Taste. Ohne JavaScript bleibt die Navigation unverändert bedienbar (AE-20). Die automatischen Tests prüfen die Attribute der Navigation, den Schalter und das Datenbank-Update; das Verhalten im Browser ist mit echten Tastendrücken geprüft (`docs/nachweise/tastenkuerzel.md`).

## AE-39 Risikofaktoren als Angaben mit Beginn, Beginn in reduzierter Genauigkeit nach ISO 8601

**Kontext.** US-24 verlangt, Risikofaktoren wie Rauchen messbar zu erfassen, etwa Zigaretten pro Tag seit einem Datum, damit Veränderungen nachvollziehbar sind (Ä-37). Eine Person kann mehrmals die Menge ändern, aufhören und wieder beginnen. Wann sie begonnen oder aufgehört hat, weiß sie oft nur auf das Jahr oder den Monat genau. Aus dem Verlauf sollen Stand und Packungsjahre folgen.

**Entscheidung.** Eine Angabe besteht aus Art, Menge und Beginn; sie gilt bis zum Beginn der nächsten Angabe derselben Art (GR-38). Ein Ende wird nicht gespeichert, so entstehen weder Lücken noch Überschneidungen, und eine neue Angabe genügt, um eine Veränderung festzuhalten. Den Beginn speichert die Anwendung als Text im Format ISO 8601 in der Genauigkeit der Eingabe, also „2005“, „2020-03“ oder „2024-06-12“. Angezeigt wird er in derselben Genauigkeit („2005“, „03.2020“, „12.06.2024“); Sortierung und Berechnung gehen vom ersten Tag des Jahres bzw. Monats aus. Stand und Packungsjahre werden beim Lesen berechnet (GR-39). Die Angaben stehen im neuen Register „Anamnese“, das auch die Familienanamnese (US-25) aufnehmen kann.

**Verworfen.** Zeiträume mit gespeichertem Beginn und Ende: Bei jeder neuen Angabe müsste das Ende der vorherigen nachgetragen werden, Lücken und Überschneidungen wären möglich und müssten geprüft werden. Ein Datum mit eigener Spalte für die Genauigkeit: zwei Spalten für einen Wert, die Änderungshistorie zeigte sie getrennt. Stets ein vollständiges Datum: Es täuscht eine Genauigkeit vor, die die Anamnese nicht hat. Gespeicherte Packungsjahre: Bei aktuellem Rauchen veralten sie täglich. Ein eigenes Register „Risikofaktoren“ und später eines für die Familienanamnese: Die Registerleiste wüchse auf zwölf Einträge.

**Folgen.** Schemaversion 13 mit der neuen Tabelle `risk_factor`, die beim Start und nach einer Wiederherstellung angelegt wird (AE-31). Der Export erhält die Liste „risikofaktoren“ (Formatversion 1.2). Die Testdaten erzeugen Risikofaktoren mit einem eigenen Zufallsgenerator, sodass alle übrigen Testdaten unverändert bleiben. Damit die elf Register ab einer Fensterbreite von 1366 Pixeln in eine Zeile passen, sind ihre Beschriftungen etwas kleiner (15 statt 16 Pixel) und enger gesetzt.

## AE-40 Familienanamnese mit festen Listen für Verwandtschaft und Erkrankung

**Kontext.** US-25 verlangt, die Familienanamnese zu erfassen, damit erbliche Risiken berücksichtigt werden (Ä-38). Eine Angabe beschreibt, welche verwandte Person an welcher Erkrankung und in welchem Alter erkrankt ist. Damit die Angaben in der Akte einheitlich erscheinen und später ausgewertet werden können, etwa von der Recall-Prüfung, müssen Verwandtschaft und Erkrankung vergleichbar gespeichert sein. Erfasst wird im Gespräch, oft von MFA bei der Vorbereitung des Check-ups.

**Entscheidung.** Verwandtschaft und Erkrankung sind Aufzählungstypen und werden wie die übrigen Aufzählungstypen als Text ohne Prüfbedingung der Datenbank gespeichert. Die Verwandtschaft umfasst den 1. Grad (Eltern, Geschwister, Kinder) und den 2. Grad (Großeltern, Tanten, Onkel), bei diesen mit der Seite, mütterlicher- oder väterlicherseits. Der Grad folgt aus der Verwandtschaft und wird nicht gespeichert. Die Erkrankungen folgen der Eigen- und Familienanamnese der Gesundheitsuntersuchung (Anlage 1 der Gesundheitsuntersuchungs-Richtlinie), ergänzt um Schlaganfall, Eierstock- und Prostatakrebs; „Andere Krebserkrankung“ und „Andere Erkrankung“ fangen den Rest auf. Eine Bezeichnung ist bei „Andere Erkrankung“ Pflicht und sonst eine freiwillige Ergänzung, etwa „Typ 2“. „Keine bekannt“ ist ein eigener Eintrag ohne Verwandtschaft; aufgehoben wird mit Datum wie bei den Allergien (GR-34, GR-41). Die Angaben stehen im Register „Anamnese“ unter den Risikofaktoren (AE-39).

**Verworfen.** Freitext je Angabe: schnell umgesetzt, aber uneinheitlich geschrieben und nicht auswertbar. ICD-10-Codes wie bei den Diagnosen: Für Erkrankungen von Verwandten sind sie unüblich, und MFA müssten sie nachschlagen. Ein Stammbaum mit einzelnen Personen: genauer, für eine Hausarztpraxis aber zu aufwendig; zwei erkrankte Schwestern sind auch so zwei Angaben. Ein gespeicherter Grad: Er wäre eine zweite Angabe neben der Verwandtschaft, die ihr widersprechen könnte.

**Folgen.** Schemaversion 14 mit der neuen Tabelle `family_history_entry`, die beim Start und nach einer Wiederherstellung angelegt wird (AE-31). Eine neue Erkrankung in der Liste erfordert eine Programmänderung, aber keine Migration. Geschwister, Kinder, Tanten und Onkel unterscheidet die Anwendung nicht als Personen; für sie sind mehrere gleiche Angaben zulässig, für Eltern und Großeltern nicht (GR-40). Der Export erhält die Liste „familienanamnese“ (Formatversion 1.3). Die Testdaten erzeugen die Familienanamnese mit einem eigenen Zufallsgenerator, bei Personen mit Risikofaktoren im selben Gespräch, sodass alle übrigen Testdaten unverändert bleiben. Die Recall-Prüfung wertet die Angaben noch nicht aus; über Grad und Erkrankung wäre das ohne Änderung des Datenmodells möglich.

## AE-41 Recall-Prüfung der Fälligkeitsübersicht in Teilschritten, Schreibzugriffe in einer Warteschlange

**Kontext.** NFA-25 verlangt die Antwortzeiten von NFA-15 auch bei 10.000 Personen und zehn gleichzeitigen Sitzungen (Ä-39). Der erste Lasttest auf dem Windows-Rechner bestand nicht: Bei drei Sekunden zwischen zwei Klicks lag das Register „Anamnese“ im 95. Perzentil bei 2,0 s, bei einer Sekunde lagen Aktenseiten bei bis zu 5,6 s und die Fälligkeitsübersicht bei 5,1 s (`docs/nachweise/lasttest.md`). Die Fälligkeitsübersicht prüfte alle Akten in einer schreibenden Unit of Work und hielt die Schreibsperre von SQLite dabei rund eine Sekunde (AE-04). Jeder Aktenaufruf schreibt einen Eintrag ins Zugriffsprotokoll (NFA-03) und musste warten. Wer bei SQLite auf die Sperre wartet, versucht es nach Pausen von bis zu 100 Millisekunden erneut und verliert gegen Schreiber, die die Sperre sofort wieder nehmen.

**Entscheidung.** Die Fälligkeitsübersicht prüft die Akten in Teilschritten zu je 500 Personen, jeden in einer eigenen schreibenden Unit of Work; zwischen zwei Teilschritten ist die Schreibsperre frei. Ein Teilschritt prüft ganze Personen, deren Hinweise deshalb stimmig bleiben (GR-33). Schreibende Units of Work warten innerhalb der Anwendung in einer Warteschlange und kommen in der Reihenfolge ihres Eintreffens an die Reihe; wer fertig ist, übergibt direkt an den nächsten, und ein Thread, der schon an der Reihe ist, darf erneut eintreten. Wartet eine Unit of Work so lange wie das Zeitlimit von SQLite (10 s), geht sie ohne ihren Platz weiter und SQLite entscheidet wie bisher. Wer die Fälligkeitsübersicht öffnet, während eine Prüfung läuft, wartet auf deren Ergebnis, statt eine zweite zu starten; scheitert sie, prüft er selbst. Die Hinweise liest die Übersicht danach ohne Schreibsperre. Änderungen an einer Akte prüft die Anwendung wie bisher sofort für die betroffene Person.

**Verworfen.** Die Prüfung lesend berechnen und nur die Änderungen schreiben: Hinweise, die eine andere Sitzung inzwischen geändert hat, müssten erkannt und übersprungen werden; das ist fehleranfällig. Die volle Prüfung höchstens einmal je Minute: Hinweise, deren Termin vergangen ist (GR-23), würden bis zu einer Minute zu spät umgestellt. Mehr Threads für den Server: Sie ändern nichts an der einen Schreibsperre. Ein Datenbankserver wie PostgreSQL: Er widerspricht der Auslieferung ohne Installation (AE-03, NFA-19).

**Folgen.** Im Container mit zwei Kernen bestehen nach der Änderung beide Läufe: Aktenseiten im 95. Perzentil höchstens 55 ms bei drei Sekunden Denkpause (vorher bis 1,4 s) und höchstens 407 ms bei einer Sekunde (vorher bis 3,2 s); die Fälligkeiten brauchen im Median 1,2 bzw. 1,9 s. Auf dem Windows-Rechner besteht danach der Lauf nach dem Prüfkriterium mit drei Sekunden Denkpause (Aktenseiten im 95. Perzentil höchstens 103 ms statt bis 2,0 s, Fälligkeiten 2,2 s), und auch zwei Läufe mit einer Sekunde bestehen (Aktenseiten höchstens 1,2 s statt bis 5,6 s, Fälligkeiten 4,7 s). Eine einzelne Sitzung braucht für die Fälligkeiten bei 10.000 Personen 0,82 statt 0,75 s, weil jeder Teilschritt Regeln und Hinweise neu lädt. Die Prüfung aller Akten ist keine einzelne Transaktion mehr; da jeder Hinweis nur von seiner Person abhängt, ändert das ihr Ergebnis nicht. Beginnt eine Wiederherstellung (NFA-17) zwischen zwei Teilschritten, prüfen die restlichen Teilschritte den wiederhergestellten Bestand; die nächste Prüfung erfasst ihn vollständig. Warteschlange und gemeinsame Prüfung wirken innerhalb eines Prozesses; das genügt, weil die Anwendung als ein Prozess mit mehreren Threads läuft (AE-02).
