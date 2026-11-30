# Änderungsverzeichnis gegenüber Phase 1

Änderungen und Verfeinerungen an Anforderungen und Spezifikation aus der Konzeptionsphase. Die Einträge werden in AP 2.6 in die P2-Fassungen der Dokumente übernommen und dort mit Anlass und Begründung dokumentiert. Signifikante Änderungen sind zusätzlich im Entscheidungslog (`docs/entscheidungen.md`) begründet.

| Nr. | Datum | Dokument und Stelle | Änderung | Anlass und Begründung |
|---|---|---|---|---|
| Ä-01 | 30.11.2026 | Anforderungsdokument, US-17; Spezifikationsdokument, D11 | Die Administration kann eine Sperre nach Fehlversuchen vorzeitig aufheben, in der Benutzerliste und im Bearbeitungsdialog. Gesperrte Konten sind dort gekennzeichnet. | Ergebnis des Tests von Iteration 1: Gesperrte Personen müssen nicht die vollen 15 Minuten warten. |
| Ä-02 | 30.11.2026 | Spezifikationsdokument, Abschnitt 2.1 (Benutzer) | Technische Attribute ergänzt: Passwort-Hash, Pflicht zum Passwortwechsel, Kennzeichen Testzugang, Fehlversuche, Sperre bis, Anlagezeitpunkt, Versionszähler. | Umsetzung von NFA-01, NFA-05, US-17 und GR-08 |
| Ä-03 | 30.11.2026 | Anforderungsdokument, Tabelle 7 | Berechtigung „Systemstatus“ für die Administration ergänzt: technische Angaben zur Installation ohne Patientendaten. | Unterstützung von Auslieferungstest und Betrieb (NFA-24) |
| Ä-04 | 30.11.2026 | Anforderungsdokument, NFA-03 und US-19 | Das Zugriffsprotokoll erfasst zusätzlich Anmeldungen, fehlgeschlagene Anmeldungen, Sperren, Abmeldungen, Sitzungsabläufe und Passwortänderungen. | Erkennen unberechtigter Zugriffsversuche (US-19); AE-14 |
| Ä-05 | offen | Spezifikationsdokument, Mock-ups (Navigation) | Umgang mit den Einzeltasten-Kürzeln der Navigation (H, P, K, F, B, R, Z) | Entscheidung offen: WCAG 2.2, Erfolgskriterium 2.1.4 verlangt abschaltbare oder umbelegbare Einzeltasten-Kürzel |
