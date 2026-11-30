# Hinweise für Claude Code – PraxisRecall

PraxisRecall ist ein Prototyp für das Portfolio DLMCSPSE01_D (IU): webbasierte Praxisverwaltung mit regelbasiertem Recall-System, ausschließlich mit synthetischen Testdaten. Maßgeblich sind Anforderungsdokument (UC-xx, US-xx, NFA-xx), Spezifikation (GR-xx, RR-xx, D-xx) und das Entscheidungslog `docs/entscheidungen.md` (AE-xx).

## Befehle (Windows, PowerShell)

- Tests: `.\.venv\Scripts\python.exe -m pytest`
- Codeprüfung: `.\.venv\Scripts\python.exe -m ruff check .`
- Formatierung: `.\.venv\Scripts\python.exe -m ruff format .`
- Start: `.\.venv\Scripts\python.exe -m praxisrecall`

## Architekturregeln

- Pakete: web → services → domain und persistence; persistence → domain. `domain` importiert weder Flask noch SQLAlchemy (AE-01).
- Jede fachliche Operation läuft in genau einer Unit of Work: `with database.unit_of_work(write=True) as uow:` für Änderungen, ohne `write` zum Lesen (AE-04).
- Services liefern vollständig geladene Daten; Templates lösen keine Datenbankzugriffe aus.
- Versionierte Klassen erben von `VersionedMixin`; Formulare übertragen die Version, Services prüfen sie mit `ensure_version` (AE-05, GR-08).
- Akteneinträge, Termine und Benutzerkonten werden nie gelöscht (GR-06, GR-17, GR-25); jede Anlage und Änderung erzeugt mit `record_change` aus `services/history_service.py` einen Änderungseintrag in derselben Unit of Work (GR-07, AE-15).
- Jeder lesende und schreibende Zugriff auf eine Akte wird mit `add_access_entry(..., patient_id=...)` in derselben Unit of Work protokolliert (NFA-03).
- Verstöße gegen Geschäftsregeln als Unterklassen von `DomainError` mit deutscher Meldung (NFA-12).
- Jede View deklariert ihren Zugriff mit `@public`, `@login_required` oder `@requires(Permission.…)` aus `web/access.py`; ohne Deklaration ist sie gesperrt (AE-12). Die Rechte stehen in `domain/permissions.py` (Tabelle 7).
- Jedes Formular enthält `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">` (AE-10).

## Code-Konventionen (NFA-23)

- PEP 8 mit höchstens 79 Zeichen je Zeile; Ruff muss ohne Befund durchlaufen.
- Bezeichner, Kommentare und Docstrings englisch; Texte der Oberfläche und Meldungen deutsch.
- Jede Klasse und Funktion hat einen Docstring im Projektformat; Klassen beschreiben ihre Attribute unter `attributes:`, Testfunktionen haben einen einzeiligen Docstring:

```python
def add_months(start: date, months: int) -> date:
    """
    Add a number of months to a date.

    input arguments:
    - start: date to start from
    - months: number of months to add (int)
    dependencies:
    - none
    output arguments:
    The shifted date
    """
```

- Setzt Code eine Anforderung um, nennt der Docstring ihre Kennung (z. B. GR-16).

## Arbeitsweise

- Tests begleitend schreiben: Unit-Tests ohne Datenbank, Integrationstests mit den Fixtures `database`, `app`, `client` oder `web`. `web.login("keller")` meldet einen Testzugang an, `web.post(url, daten)` sendet Formulare mit Token, `clock.advance(minutes=15)` steuert die Zeit.
- Commit-Nachrichten: `<US- oder AP-Kennung>: <Beschreibung>`, z. B. `US-12: Konfliktprüfung bei der Terminvergabe`.
- Neue Abhängigkeiten nur mit Eintrag im Entscheidungslog und exakter Version in den requirements-Dateien (AE-09).
- Keine IU-Unterlagen (Aufgabenstellung, Leitfäden, Skripte) ins Repository.
