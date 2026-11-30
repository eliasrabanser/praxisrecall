# Verwendete Drittkomponenten

PraxisRecall verwendet die folgenden Bibliotheken, Werkzeuge und Schriften. Die Begründung ihrer Auswahl steht im Architekturdokument und im Entscheidungslog (`docs/entscheidungen.md`). Die exakten Versionen enthalten `requirements.txt` und `requirements-dev.txt`.

## Laufzeit (im Programmpaket enthalten)

| Komponente | Version | Lizenz | Zweck |
|---|---|---|---|
| Flask | 3.1.3 | BSD-3-Clause | Web-Framework der Darstellungsschicht |
| Werkzeug | 3.1.9 | BSD-3-Clause | HTTP- und WSGI-Grundlage von Flask |
| Jinja2 | 3.1.6 | BSD-3-Clause | Templates mit automatischem Escaping |
| MarkupSafe | 3.0.4 | BSD-3-Clause | Escaping für Jinja2 |
| itsdangerous | 2.2.0 | BSD-3-Clause | Signierte Sitzungscookies |
| click | 8.5.1 | BSD-3-Clause | Abhängigkeit von Flask |
| blinker | 1.9.0 | MIT | Abhängigkeit von Flask |
| SQLAlchemy | 2.1.8 | MIT | Datenbankzugriff und objektrelationale Abbildung |
| typing_extensions | 4.16.0 | PSF-2.0 | Abhängigkeit von SQLAlchemy |
| Waitress | 3.0.2 | ZPL-2.1 | Anwendungsserver |
| IBM Plex Sans, Serif, Mono | 1.1.0 / 2.0.0 / 2.5.0 | SIL Open Font License 1.1 | Schriften der Oberfläche; Lizenztext in `src/praxisrecall/web/static/fonts/OFL.txt` |

## Entwicklung und Build (nicht im Programmpaket)

| Komponente | Version | Lizenz | Zweck |
|---|---|---|---|
| pytest | 9.2.0 | MIT | Automatisierte Tests |
| pytest-cov / coverage | 7.1.0 / 7.17.3 | MIT / Apache-2.0 | Testabdeckung |
| Ruff | 0.17.5 | MIT | Linter und Formatierer |
| PyInstaller | 6.22.3 | GPL-2.0-or-later mit Ausnahme für erzeugte Programme | Windows-Programmpaket |
| pyinstaller-hooks-contrib | 2026.10 | Apache-2.0 / GPL-2.0 | Hooks für PyInstaller |

Die Lizenzausnahme von PyInstaller erlaubt, mit PyInstaller erzeugte Programme unter beliebiger Lizenz weiterzugeben.
