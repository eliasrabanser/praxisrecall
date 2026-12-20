import datetime as dt
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import FancyBboxPatch, Rectangle, Polygon

plt.rcParams['font.family'] = ['Arial', 'Liberation Sans', 'DejaVu Sans']
plt.rcParams['font.size'] = 9
D = lambda s: dt.date(2027 if int(s.split('.')[1]) < 7 else 2026, int(s.split('.')[1]), int(s.split('.')[0]))
import os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fig')

# ------------------------------------------------------------ schedule (shared with document)
WORK = [
    # id, name, start, end, hours, phase
    ('AP 1.1', 'Projektplanung', '14.11', '15.11', 11, 1),
    ('AP 1.2', 'Anforderungsermittlung', '15.11', '18.11', 16, 1),
    ('AP 1.3', 'Spezifikation', '18.11', '21.11', 18, 1),
    ('AP 1.4', 'Qualitätsprüfung und Übergabe Phase 1', '21.11', '26.11', 8, 1),
    ('W 1', 'Wartezeit Kundenfeedback Phase 1', '27.11', '03.12', 0, 0),
    ('AP 2.1', 'Kundenfeedback Phase 1 einarbeiten', '04.12', '05.12', 4, 2),
    ('AP 2.2', 'Architekturdokument', '05.12', '07.12', 14, 2),
    ('AP 2.3', 'Repository, Projektgerüst, Auslieferungstest', '07.12', '08.12', 8, 2),
    ('AP 2.4', 'Iteration 1: Benutzer, Stammdaten, Krankenakte', '08.12', '15.12', 36, 2),
    ('AP 2.5', 'Iteration 2: Kalender, Recall-Engine, Testdaten', '15.12', '21.12', 34, 2),
    ('AP 2.6', 'Dokumente aktualisieren, Übergabe Phase 2', '21.12', '23.12', 5, 2),
    ('W 2', 'Wartezeit Kundenfeedback Phase 2', '24.12', '30.12', 0, 0),
    ('AP 3.1', 'Kundenfeedback einarbeiten, Restimplementierung', '31.12', '05.01', 16, 3),
    ('AP 3.2', 'Testdurchführung und Testdokument', '04.01', '09.01', 16, 3),
    ('AP 3.3', 'Windows-Auslieferung, Benutzeranleitung', '09.01', '12.01', 10, 3),
    ('AP 3.4', 'Abstract und Gesamt-PDF', '12.01', '14.01', 6, 3),
    ('AP 3.5', 'Release, ZIP-Archiv, Übergabe Phase 3', '15.01', '15.01', 3, 3),
]
MILESTONES = [('M1', 'Übergabe Phase 1', '26.11'), ('M2', 'Übergabe Phase 2', '23.12'),
              ('M3', 'Übergabe Phase 3', '15.01')]
COL = {1: '#1D3155', 2: '#5B7BA6', 3: '#B8945A', 0: '#E3DACA'}


def gantt():
    fig, ax = plt.subplots(figsize=(9.4, 5.6), dpi=200)
    rows = WORK
    for i, (wid, name, s, e, h, ph) in enumerate(rows):
        start, end = D(s), D(e) + dt.timedelta(days=1)
        ax.barh(i, (end - start).days, left=mdates.date2num(start), height=0.6,
                color=COL[ph], hatch='//' if ph == 0 else None, edgecolor='white' if ph else '#9C8F78', linewidth=0.5)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([f'{r[0]}  {r[1]}' for r in rows])
    ax.invert_yaxis()
    for mid, name, d in MILESTONES:
        x = mdates.date2num(D(d) + dt.timedelta(days=1))
        # the line ends below its label
        ax.plot([x, x], [len(rows) - 0.4, -0.95], color='black', linewidth=0.8, linestyle='--')
        ax.text(x, -1.1, f'{mid}\n{d}.', ha='center', va='bottom', fontsize=8, fontweight='bold',
                bbox=dict(facecolor='white', edgecolor='none', pad=1.5))
    x = mdates.date2num(D('16.01'))
    # the band ends below the label of M3, like the milestone lines
    ax.axvspan(x, x + 2, ymax=(len(rows) + 0.55) / (len(rows) + 1.2), color='#F2E7CC', zorder=0)
    ax.text(x + 1, 8, 'Puffer 16.–17.01.', ha='center', va='center', fontsize=7, rotation=90)
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax.xaxis.set_minor_locator(mdates.DayLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%d.%m.'))
    ax.set_xlim(mdates.date2num(D('14.11')), mdates.date2num(D('18.01')))
    ax.set_ylim(len(rows) - 0.4, -1.6)
    ax.grid(axis='x', which='major', color='#D9D9D9', linewidth=0.6)
    ax.set_axisbelow(True)
    for sp in ('top', 'right'):
        ax.spines[sp].set_visible(False)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=COL[1], label='Phase 1: Konzeption'), Patch(color=COL[2], label='Phase 2: Erarbeitung'),
                       Patch(color=COL[3], label='Phase 3: Finalisierung'),
                       Patch(facecolor=COL[0], hatch='//', edgecolor='#9C8F78', label='Wartezeit Kundenfeedback')],
              loc='lower center', bbox_to_anchor=(0.35, -0.11), ncol=4, frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(f'{OUT}/gantt.png', bbox_inches='tight')


RISKS = [
    ('R01', 'Umfangsausweitung (Scope Creep)', 3, 3,
     'MoSCoW-Priorisierung; Must-Umfang wird mit der Übergabe von Phase 1 eingefroren; Änderungen nur mit dokumentierter Begründung'),
    ('R02', 'Zeitengpass in den Phasen 2 und 3', 2, 3,
     'Must-Funktionen bis M2 fertigstellen; Unit-Tests begleitend schreiben; Should-Umfang bei Verzug zurückstellen'),
    ('R03', 'Anwendung startet auf dem Windows-Zielrechner nicht', 2, 3,
     'Auslieferungstest bereits in AP 2.3; Test auf sauberem Windows-System; Rückfalloption Start über Python-Interpreter; '
     'Hinweis zur SmartScreen-Warnung bei unsignierter Programmdatei in der Benutzeranleitung'),
    ('R04', 'Nebenläufigkeitsfehler im Mehrplatzbetrieb (Doppelbuchung, verlorene Änderungen)', 2, 3,
     'Transaktionen und optimistisches Sperren; Integrationstest mit zwei parallelen Sitzungen'),
    ('R05', 'Sicherheits- oder Datenschutzmängel bei Gesundheitsdaten', 2, 3,
     'Ausschließlich synthetische Testdaten; Rollenmodell, Passwort-Hashing, Zugriffsprotokoll; statische Codeanalyse'),
    ('R06', 'Kundenfeedback trifft verzögert ein', 2, 2,
     'Wartezeiten von je sieben Tagen und zwei Puffertage sind eingeplant'),
    ('R07', 'Fehlerhafte oder inkonsistente UML-Diagramme', 2, 2,
     'Syntaxprüfung durch PlantUML; manuelle Prüfung der UML-Notation vor jeder Übergabe; '
     'Abgleich mit Anforderungs-IDs; Einarbeitung des Feedbacks'),
    ('R08', 'Fachlich fehlerhafte Recall-Regeln', 2, 2,
     'Regeln aus Veröffentlichungen von IQWiG und RKI ableiten; Regeln konfigurierbar statt fest programmiert'),
    ('R09', 'Einarbeitungsaufwand in Web-Framework und Bibliotheken', 2, 2,
     'Verwendung bekannter Technologien (Python); technischer Prototyp in AP 2.3'),
    ('R10', 'Ausfall durch Krankheit oder berufliche Termine', 1, 3,
     'Puffertage; Priorisierung erlaubt Verzicht auf Should- und Could-Anforderungen'),
    ('R11', 'Verlust von Quellcode oder Dokumenten', 1, 3,
     'Versionsverwaltung auf GitHub mit regelmäßigen Commits; zusätzliche lokale Sicherung'),
    ('R12', 'Verlust von Praxisdaten durch ungeeigneten Ablageort der Datenbank oder fehlende Sicherung', 2, 3,
     'Datenbank in festem Datenverzeichnis außerhalb des Programmpakets (NFA-24); Neustart- und Updatetest im Auslieferungstest (AP 2.3); Sicherungsfunktion (NFA-17)'),
]


def risk_matrix():
    fig, ax = plt.subplots(figsize=(6.2, 4.6), dpi=200)
    level = lambda v: '#DCE8E1' if v <= 2 else ('#F2E7CC' if v <= 4 else '#F1D9D4')
    for w in (1, 2, 3):
        for s in (1, 2, 3):
            ax.add_patch(Rectangle((s - 0.5, w - 0.5), 1, 1, facecolor=level(w * s), edgecolor='white', linewidth=2))
            ax.text(s + 0.42, w + 0.38, str(w * s), ha='right', va='top', fontsize=7, color='#595959')
    cells = {}
    for rid, _, w, s, _ in RISKS:
        cells.setdefault((w, s), []).append(rid)
    for (w, s), ids in cells.items():
        txt = '\n'.join(', '.join(ids[i:i + 3]) for i in range(0, len(ids), 3))
        ax.text(s, w, txt, ha='center', va='center', fontsize=9, fontweight='bold')
    ax.set_xlim(0.5, 3.5)
    ax.set_ylim(0.5, 3.5)
    ax.set_xticks([1, 2, 3])
    ax.set_xticklabels(['1 gering', '2 mittel', '3 schwer'])
    ax.set_yticks([1, 2, 3])
    ax.set_yticklabels(['1 unwahrscheinlich', '2 möglich', '3 wahrscheinlich'])
    ax.set_xlabel('Schwere der Auswirkung (S)')
    ax.set_ylabel('Eintrittswahrscheinlichkeit (W)')
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.tick_params(length=0)
    fig.tight_layout()
    fig.savefig(f'{OUT}/risikomatrix.png', bbox_inches='tight')


def process_model():
    fig, ax = plt.subplots(figsize=(8.6, 4.6), dpi=200)
    ax.set_xlim(0, 104)
    ax.set_ylim(0, 60)
    ax.axis('off')

    def box(x, y, w, h, text, fc):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.3,rounding_size=1.2', facecolor=fc,
                                    edgecolor='#1D3155', linewidth=0.8))
        ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=8.5)

    def gate(x, y, label):
        ax.add_patch(Polygon([(x, y + 3), (x + 2.2, y), (x, y - 3), (x - 2.2, y)], closed=True, facecolor='#14233C'))
        ax.text(x, y - 4.2, label, ha='center', va='top', fontsize=7.5, fontweight='bold')

    y = 36
    box(1, y - 5, 25, 10, 'Phase 1: Konzeption\nPlanung, Anforderungen,\nSpezifikation', '#DCE3EE')
    gate(30, y, 'M1\nReview')
    box(34, y - 5, 31, 10, 'Phase 2: Erarbeitung\nArchitektur und\niterative Implementierung', '#E8EDF4')
    gate(69, y, 'M2\nReview')
    box(73, y - 5, 25, 10, 'Phase 3: Finalisierung\nTests, Auslieferung,\nReflexion', '#F2E7CC')
    gate(101.5, y, 'M3')

    ax.annotate('', xy=(85.5, y + 5.8), xytext=(13.5, y + 5.8),
                arrowprops=dict(arrowstyle='-|>', color='#7F7F7F', lw=0.9, linestyle='--',
                                connectionstyle='arc3,rad=-0.22'))
    ax.text(49.5, 53, 'Akzeptanzkriterien der User Stories werden zu Systemtestfällen (V-Modell-Prinzip)',
            ha='center', va='center', fontsize=7.8, color='#404040')

    bx, by, cw = 31.5, 3, 9
    cols = ['Backlog', 'In Arbeit\n(WIP ≤ 2)', 'Test/\nReview', 'Erledigt']
    for i, c in enumerate(cols):
        ax.add_patch(Rectangle((bx + i * cw, by), cw - 0.6, 17, facecolor='#FBF8F1', edgecolor='#C9BCA3', linewidth=0.6))
        ax.text(bx + i * cw + (cw - 0.6) / 2, by + 15, c, ha='center', va='center', fontsize=7)
        for k in range(2):
            ax.add_patch(Rectangle((bx + i * cw + 1.2, by + 2 + k * 5), cw - 3, 3.6, facecolor='#F2E7CC',
                                   edgecolor='#B8945A', linewidth=0.5))
    ax.annotate('', xy=(49.5, by + 17.6), xytext=(49.5, y - 5.6),
                arrowprops=dict(arrowstyle='-|>', color='#595959', lw=0.8))
    ax.text(bx + 4 * cw + 1.5, by + 8.5, 'Kanban-Board\n(GitHub Projects)\nUser Stories als Karten,\nzwei Iterationen',
            ha='left', va='center', fontsize=7.5, style='italic')
    fig.savefig(f'{OUT}/vorgehensmodell.png', bbox_inches='tight')


if __name__ == '__main__':
    import os
    os.makedirs(OUT, exist_ok=True)
    gantt()
    risk_matrix()
    process_model()
    print(sum(w[4] for w in WORK))
