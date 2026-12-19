"""Mock-ups der zentralen Dialoge von PraxisRecall (Version 3, Designvorgabe des Kunden).

Schriften: IBM Plex Serif (Logo, Patientenname), IBM Plex Sans (Oberfläche), IBM Plex Mono (Daten, Codes,
Werte); OFL, über npm @fontsource 5.2.5. Farben: Seite #ECE6DA, Karten #FDFBF7, Sidebar und
Primärschaltflächen #1B2640, Akzent #D4AE68. Status nie nur über Farbe: Symbol + Chip mit Hintergrund.
Statussymbole (Dreieck, Kreis, Haken, Raute) sind SVG-Grafiken mit einheitlicher Größe, damit sie nicht von
den Ersatzschriften des Browsers abhängen (Schriftzeichen wie ▲ oder ◆ fehlen in IBM Plex).
Alle Namen und Daten sind frei erfunden; Stichtag der Beispieldaten ist der 06.11.2026.
"""
from playwright.sync_api import sync_playwright
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'mock')
os.makedirs(OUT, exist_ok=True)

FONTS = ''.join(
    f"@font-face{{font-family:'{fam}';src:url(fonts/{file}) format('woff2');font-weight:{w}}}"
    for fam, file, w in [
        ('Plex', 'ibm-plex-sans-latin-400-normal.woff2', 400), ('Plex', 'ibm-plex-sans-latin-500-normal.woff2', 500),
        ('Plex', 'ibm-plex-sans-latin-600-normal.woff2', 600), ('PlexMono', 'ibm-plex-mono-latin-400-normal.woff2', 400),
        ('PlexMono', 'ibm-plex-mono-latin-500-normal.woff2', 500), ('PlexMono', 'ibm-plex-mono-latin-600-normal.woff2', 600),
        ('PlexSerif', 'ibm-plex-serif-latin-600-normal.woff2', 600),
        ('PlexSerif', 'ibm-plex-serif-latin-700-normal.woff2', 700)])

CSS = FONTS + """
:root{
  --page:#ECE6DA; --card:#FDFBF7; --border:#DAD2C3; --rule:#E8E2D6;
  --ink:#1C2230; --muted:#5C574D;
  --navy:#1B2640; --navy-active:#34446B; --gold:#D4AE68; --kbd-line:#5D6884; --kbd-ink:#B3BACB; --count:#B3362F;
  --over:#8E1F1F; --over-bg:#F7DCD6; --due:#6A4A00; --due-bg:#F6E6B8; --plan:#1D4E6B; --plan-bg:#D9E9F2;
  --gap:#3F4756; --gap-bg:#E4E7EC;
  --allergy:#A3262A; --allergy-bg:#F5D8D1; --allergy-line:#D9A79E; --allergy-ink:#6B3A35;
  --r:4px; --shadow:0 1px 2px rgba(40,30,10,.05);
}
*{box-sizing:border-box}
body{margin:0;background:var(--page);color:var(--ink);font:400 15px/1.45 Plex,Arial,sans-serif}
.mono{font-family:PlexMono,monospace}
.app{display:grid;grid-template-columns:232px 1fr;min-height:100vh}
.rail{background:var(--navy);color:#E9ECF3;padding:26px 10px 20px;display:flex;flex-direction:column}
.brand{display:flex;align-items:center;gap:12px;padding:0 12px 30px}
.mark{width:28px;height:28px;border-radius:3px;background:#FDFBF7;color:var(--navy);display:grid;place-items:center;
  font:700 16px PlexSerif,serif}
.brand b{font:700 20px PlexSerif,serif;color:#fff}
.nav a{display:flex;align-items:center;justify-content:space-between;padding:10px 14px;margin-bottom:4px;
  border-radius:var(--r);color:#E9ECF3;font-size:15px;border-left:4px solid transparent}
.nav a.on{background:var(--navy-active);border-left-color:var(--gold);color:#fff;font-weight:600}
.nav .right{display:flex;gap:6px;align-items:center}
.kbd{font:500 11px PlexMono,monospace;color:var(--kbd-ink);border:1px solid var(--kbd-line);border-radius:3px;padding:0 5px}
.count{font:600 11.5px Plex;background:var(--count);color:#fff;border-radius:10px;padding:1px 7px}
.sep{margin:26px 14px 10px;font:600 11px Plex;letter-spacing:.14em;color:var(--gold);text-transform:uppercase}
.who{margin-top:auto;padding:16px 14px 0;border-top:1px solid #2C3A5C;font-size:13px;color:var(--kbd-ink)}
.who b{display:block;color:#fff;font-weight:600;font-size:15px;margin-bottom:2px}
.main{padding:24px 36px 32px}
.crumb{display:flex;justify-content:space-between;color:var(--muted);font-size:13.5px;margin-bottom:16px}
h1{font:700 34px/1.15 PlexSerif,serif;margin:0 0 8px}
.meta{color:var(--muted);font-size:14px}
.meta .mono{font-size:13.5px}
.dot{margin:0 8px;color:#9A9385}
.btn{display:inline-flex;align-items:center;justify-content:center;border-radius:var(--r);padding:8px 14px;
  font:600 14px Plex;border:1px solid var(--navy);color:var(--navy);background:var(--card);white-space:nowrap}
.btn.fill{background:var(--navy);color:#fff}
.btn.quiet{border-color:var(--border);color:var(--ink);background:var(--card)}
.card{background:var(--card);border:1px solid var(--border);border-radius:var(--r);box-shadow:var(--shadow)}
.h2{font:600 13px Plex;letter-spacing:.11em;text-transform:uppercase;color:var(--ink);margin:0 0 12px}
.th{font:600 11.5px Plex;letter-spacing:.11em;text-transform:uppercase;color:var(--muted)}
.chip{display:inline-flex;align-items:center;gap:5px;font:600 13px Plex;border-radius:10px;padding:2px 9px;white-space:nowrap}
.chip.over{background:var(--over-bg);color:var(--over)} .chip.due{background:var(--due-bg);color:var(--due)}
.chip.plan{background:var(--plan-bg);color:var(--plan)} .chip.gap{background:var(--gap-bg);color:var(--gap)}
.rest{font-size:13px;margin-top:4px} .rest.over{color:var(--over)} .rest.due{color:var(--muted)}
.sub{color:var(--muted);font-size:13.5px}
.code{font:400 12.5px PlexMono,monospace;color:var(--muted);letter-spacing:.04em}
.tabs{display:flex;gap:6px;border-bottom:1px solid var(--border);margin:20px 0 22px}
.tabs span{padding:10px 14px;color:var(--muted);font-size:15px;border-bottom:3px solid transparent;margin-bottom:-1px}
.tabs span.on{color:var(--ink);font-weight:600;border-bottom-color:var(--navy)}
.row{display:grid;grid-template-columns:150px 1fr 150px;gap:16px;padding:14px 0;border-top:1px solid var(--rule)}
.row:first-of-type{border-top:0}
.date{font:500 14.5px PlexMono,monospace}
.title{font-weight:600}
.ico{display:inline-block;flex:none;width:.78em;height:.78em;vertical-align:-.08em;fill:currentColor}
"""

# Statussymbole im Raster 12 x 12, optisch auf gleiche Größe abgestimmt (Fläche und Ausdehnung ähnlich).
ICON_SHAPES = {
    'over': '<path d="M6 1.1 11.2 10.4H.8Z"/>',                       # Dreieck: überfällig, Warnung
    'due': '<circle cx="6" cy="6" r="4.7"/>',                       # Kreis: fällig, Hinweis
    'plan': '<path d="M1.7 6.4 4.7 9.3 10.3 2.8" fill="none" stroke="currentColor" stroke-width="2.2" '
            'stroke-linecap="round" stroke-linejoin="round"/>',      # Haken: eingeplant
    'gap': '<path d="M6 .3 11.7 6 6 11.7.3 6Z"/>',                    # Raute: Daten unvollständig
}


def icon(kind):
    """Return the status symbol as inline SVG; size follows the font size (.78em)."""
    return f'<svg class="ico" viewBox="0 0 12 12" aria-hidden="true">{ICON_SHAPES[kind]}</svg>'


SYM = {'over': icon('over') + 'überfällig', 'due': icon('due') + 'fällig', 'plan': icon('plan') + 'eingeplant',
       'gap': icon('gap') + 'Daten unvollständig'}


def rail(active, who, role, admin=False):
    items = ([('Heute', 'H', ''), ('Benutzer', 'B', ''), ('Recall-Regeln', 'R', ''), ('Zugriffsprotokoll', 'Z', '')]
             if admin else [('Heute', 'H', ''), ('Patient:innen', 'P', ''), ('Kalender', 'K', ''),
                            ('Fälligkeiten', 'F', '<span class="count">12</span>')])
    nav = ''.join(f'<a class="{"on" if n == active else ""}">{n}<span class="right">{c}<span class="kbd">{k}</span></span></a>'
                  for n, k, c in items)
    recent = '' if admin else ('<div class="sep">Zuletzt geöffnet</div><a>Berger, Anna</a><a>Hoffmann, Klaus</a>'
                               '<a>Yilmaz, Murat</a>')
    return (f'<aside class="rail"><div class="brand"><div class="mark">P</div><b>PraxisRecall</b></div>'
            f'<nav class="nav">{nav}{recent}</nav><div class="who"><b>{who}</b>{role} · Abmelden</div></aside>')


def measure(date, status, rest, title, why, code, action):
    rest_html = f'<div class="rest {status}">{rest}</div>' if rest else ''
    return (f'<div class="row"><div><div class="date">{date}</div><div style="margin-top:6px">'
            f'<span class="chip {status}">{SYM[status]}</span></div>{rest_html}</div>'
            f'<div><div class="title">{title}</div><div class="sub" style="margin-top:4px">{why}</div>'
            f'<div class="code" style="margin-top:4px">{code}</div></div>'
            f'<div style="text-align:right">{action}</div></div>')


PLANNED = lambda when: (f'<div class="sub">Termin</div><div class="date" style="margin-top:2px">{when}</div>')

AKTE = rail('Patient:innen', 'Dr. Sabine Keller', 'Ärztin') + """
<main class="main">
  <div class="crumb"><span>Patient:innen / Berger, Anna</span><span>Freitag, 6. November 2026 · Sprechzimmer 1</span></div>
  <div style="display:flex;justify-content:space-between;align-items:flex-end;gap:24px">
    <div><h1>Anna Berger</h1>
      <div class="meta">58 Jahre, weiblich<span class="dot">·</span>geb. <span class="mono">12.04.1968</span>
        <span class="dot">·</span>gesetzlich <span class="mono">A123456789</span><span class="dot">·</span>Tel. <span class="mono">0151 2345678</span></div></div>
    <div style="display:flex;gap:10px"><span class="btn quiet">Akte exportieren</span><span class="btn fill">Eintrag hinzufügen</span></div>
  </div>
  <div style="margin-top:20px;display:flex;align-items:center;gap:18px;padding:12px 16px;background:var(--allergy-bg);
       border:1px solid var(--allergy-line);border-left:5px solid var(--allergy);border-radius:var(--r)">
    <span style="display:inline-flex;align-items:center;gap:6px;background:var(--allergy);color:#fff;font:600 12px Plex;letter-spacing:.14em;padding:5px 10px;border-radius:2px">""" + icon('over') + """ALLERGIEN</span>
    <span><b>Penicillin</b> <span style="color:var(--allergy-ink)">– Exanthem</span></span>
    <span style="width:1px;height:20px;background:var(--allergy-line)"></span>
    <span><b>Latex</b> <span style="color:var(--allergy-ink)">– Kontaktdermatitis</span></span>
  </div>
  <div class="tabs"><span class="on">Übersicht</span><span>Diagnosen</span><span>Medikation</span><span>Vitalwerte</span>
    <span>Impfungen</span><span>Vorsorge</span><span>Termine</span><span>Änderungshistorie</span></div>
  <div style="display:grid;grid-template-columns:1.8fr 1fr;gap:24px;align-items:start">
    <section class="card" style="padding:20px 20px 8px">
      <div class="h2">Fällige Maßnahmen</div>
      <div style="display:grid;grid-template-columns:150px 1fr 150px;gap:16px;padding-bottom:8px;border-bottom:1px solid var(--rule)">
        <span class="th">Fällig</span><span class="th">Maßnahme und Begründung</span><span></span></div>
""" + measure('12.03.2025', 'over', 'seit 19 Monaten', 'Tetanus-Auffrischimpfung',
              'Letzte Impfung <span class="mono">12.03.2015</span>, Intervall 120 Monate', 'RR-03',
              '<span class="btn fill">Termin anlegen</span>') + \
    measure('02.12.2026', 'due', 'in 26 Tagen', 'Gesundheitsuntersuchung',
            'Letzter Check-up <span class="mono">02.12.2023</span>, Intervall 36 Monate', 'RR-02',
            '<span class="btn">Termin anlegen</span>') + \
    measure('20.11.2026', 'plan', '', 'Diabetes-Kontrolle',
            'Letzte Kontrolle <span class="mono">20.08.2026</span>, Intervall 3 Monate', 'RR-05',
            PLANNED('19.11. · 08:40')) + """
    </section>
    <div style="display:grid;gap:24px">
      <section class="card" style="padding:20px">
        <div class="h2">Aktuelle Diagnosen</div>
        <div style="display:grid;grid-template-columns:80px 1fr;gap:4px 12px">
          <span class="mono" style="padding:8px 0">E11.9</span><div style="padding:8px 0;border-bottom:1px solid var(--rule)">Diabetes mellitus Typ 2<div class="sub">chronisch · seit 03/2019</div></div>
          <span class="mono" style="padding:8px 0">I10.90</span><div style="padding:8px 0">Essentielle Hypertonie<div class="sub">chronisch · seit 11/2017</div></div>
        </div>
      </section>
      <section class="card" style="padding:20px">
        <div class="h2">Medikation</div>
        <div style="display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--rule)">
          <span>Metformin <span class="sub">1000 mg</span></span><span class="mono">1-0-1</span></div>
        <div style="display:flex;justify-content:space-between;padding:8px 0">
          <span>Ramipril <span class="sub">5 mg</span></span><span class="mono">1-0-0</span></div>
        <div class="sub" style="margin-top:8px;text-decoration:underline;text-underline-offset:3px">2 abgesetzte Medikamente in der Historie</div>
      </section>
      <section class="card" style="padding:20px">
        <div class="h2">Vitalwerte · <span class="mono" style="letter-spacing:.04em">04.11.2026</span></div>
        <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px">
          <div><div class="sub">Größe</div><div class="date">168 cm</div></div>
          <div><div class="sub">Gewicht</div><div class="date">81,5 kg</div></div>
          <div><div class="sub">BMI</div><div class="date" style="color:var(--due)">28,9 """ + icon('due') + """</div><div style="color:var(--due);font-size:13px">Übergewicht</div></div>
          <div><div class="sub">Blutdruck</div><div class="date" style="color:var(--due)">138/86 """ + icon('due') + """</div><div style="color:var(--due);font-size:13px">hochnormal</div></div>
        </div>
      </section>
    </div>
  </div>
</main>"""


def lrow(status, rest, date, name, age, title, why, action):
    rest_html = f'<div class="rest {status}">{rest}</div>' if rest else ''
    return (f'<div style="display:grid;grid-template-columns:190px 120px 180px 1fr 150px;gap:16px;padding:14px 0;'
            f'border-top:1px solid var(--rule)"><div><span class="chip {status}">{SYM[status]}</span>{rest_html}</div>'
            f'<div class="date">{date}</div><div><div class="title">{name}</div><div class="sub">{age} Jahre</div></div>'
            f'<div><div>{title}</div><div class="sub" style="margin-top:3px">{why}</div></div>'
            f'<div style="text-align:right">{action}</div></div>')


FAELLIG = rail('Fälligkeiten', 'Laura Weber', 'MFA') + """
<main class="main">
  <div class="crumb"><span>Fälligkeiten</span><span>Freitag, 6. November 2026 · Empfang</span></div>
  <div style="display:flex;flex-direction:column;align-items:flex-start;gap:16px">
    <div><h1>Fälligkeiten</h1><div class="meta">Berechnet um <span class="mono">08:14</span><span class="dot">·</span>5 aktive Regeln<span class="dot">·</span>Vorlauf 30 Tage</div></div>
    <div class="card" style="display:flex;padding:4px;gap:4px">
      <span class="btn fill">Alle</span>
      <span class="btn quiet" style="border-color:transparent">Überfällig <span class="mono" style="margin-left:6px;color:var(--over);font-weight:700">12</span></span>
      <span class="btn quiet" style="border-color:transparent">Diese Woche <span class="mono" style="margin-left:6px">8</span></span>
      <span class="btn quiet" style="border-color:transparent">Diesen Monat <span class="mono" style="margin-left:6px">21</span></span>
      <span class="btn quiet" style="border-color:transparent">Daten unvollständig <span class="mono" style="margin-left:6px">5</span></span>
      <span class="btn quiet" style="border-color:transparent">Eingeplant <span class="mono" style="margin-left:6px">9</span></span>
    </div>
  </div>
  <section class="card" style="margin-top:22px;padding:18px 20px 6px">
    <div style="display:grid;grid-template-columns:190px 120px 180px 1fr 150px;gap:16px;padding-bottom:8px">
      <span class="th">Status</span><span class="th">Fällig am</span><span class="th">Patient:in</span><span class="th">Maßnahme und Begründung</span><span></span></div>
""" + lrow('over', 'seit 19 Monaten', '12.03.2025', 'Berger, Anna', 58, 'Tetanus-Auffrischimpfung',
           'Letzte Impfung <span class="mono">12.03.2015</span>, Intervall 120 Monate', '<span class="btn fill">Termin anlegen</span>') + \
    lrow('over', 'seit 4 Monaten', '15.06.2026', 'Yilmaz, Murat', 47, 'Gesundheitsuntersuchung',
         'Letzter Check-up <span class="mono">15.06.2023</span>, Intervall 36 Monate', '<span class="btn fill">Termin anlegen</span>') + \
    lrow('over', 'seit 36 Tagen', '01.10.2026', 'Schulz, Petra', 71, 'Grippeschutzimpfung',
         'Ab 60 Jahren jährlich; letzte Impfung <span class="mono">01.10.2025</span>', '<span class="btn fill">Termin anlegen</span>') + \
    lrow('gap', '', '–', 'Krüger, Jonas', 34, 'Tetanus-Auffrischimpfung',
         'Keine Tetanusimpfung dokumentiert. Impfpass prüfen und nachtragen.', '<span class="btn">Akte öffnen</span>') + \
    lrow('plan', '', '10.10.2026', 'Hoffmann, Klaus', 63, 'Diabetes-Kontrolle',
         'Letzte Kontrolle <span class="mono">10.07.2026</span>, Intervall 3 Monate', PLANNED('18.11. · 09:00')) + """
  </section>
  <p class="sub" style="margin-top:14px">Medizinische Einträge sind für MFA schreibgeschützt; Termine lassen sich direkt aus der Liste anlegen.</p>
</main>"""

EVENTS = [(0, 8.0, .33, 'Akutsprechstunde'), (0, 9.0, .5, 'Check-up'), (1, 8.5, .33, 'Kontrolle'),
          (2, 9.0, .33, 'Kontrolle · Hoffmann'), (2, 8.0, .5, 'Check-up'), (2, 10.0, .25, 'Akut'),
          (3, 8.33, .5, 'Kontrolle'), (4, 9.5, .33, 'Impfung'), (1, 10.25, .5, 'Check-up'), (3, 10.5, .33, 'Akut')]


def calendar():
    days = ['Mo 16.11.', 'Di 17.11.', 'Mi 18.11.', 'Do 19.11.', 'Fr 20.11.']
    top0, hh = 38, 118
    cols = ''.join(f'<div style="position:absolute;left:{64 + i * 150}px;top:0;width:150px;height:100%;border-left:1px solid var(--rule)">'
                   f'<div style="padding:9px 10px;font-weight:600;font-size:13.5px;border-bottom:1px solid var(--border)">{d}</div></div>'
                   for i, d in enumerate(days))
    rows = ''.join(f'<div class="mono" style="position:absolute;left:12px;top:{top0 + (h - 8) * hh}px;color:var(--muted);font-size:12.5px">'
                   f'{h:02d}:00</div><div style="position:absolute;left:64px;right:0;top:{top0 + (h - 8) * hh}px;border-top:1px solid var(--rule)"></div>'
                   for h in (8, 9, 10, 11))
    ev = ''.join(f'<div style="position:absolute;left:{68 + d * 150}px;width:142px;top:{top0 + (s - 8) * hh}px;height:{dur * hh - 3}px;'
                 f'background:#E3E7F0;border-left:3px solid var(--navy);border-radius:3px;padding:3px 7px;font-size:12px;overflow:hidden">{lab}</div>'
                 for d, s, dur, lab in EVENTS)
    return f'<div class="card" style="position:relative;height:540px;overflow:hidden">{cols}{rows}{ev}</div>'


def timeline():
    w, start = 460, 8.0
    px = lambda h: (h - start) / 2.5 * w
    html = ''.join(f'<div style="position:absolute;left:{px(s)}px;width:{px(s + d) - px(s)}px;top:20px;height:30px;background:#E3E7F0;'
                   f'border-left:3px solid var(--navy);border-radius:3px;font-size:11.5px;padding:6px;overflow:hidden;white-space:nowrap">{lab}</div>'
                   for s, d, lab in [(8.0, .5, 'Check-up'), (9.0, .333, 'Kontrolle'), (10.0, .25, 'Akut')])
    html += (f'<div style="position:absolute;left:{px(9.0)}px;width:{px(9.25) - px(9.0)}px;top:56px;height:24px;border:2px dashed var(--over);'
             f'background:var(--over-bg);border-radius:3px;font:600 11px Plex;padding:2px 3px;white-space:nowrap;overflow:hidden;color:var(--over);display:flex;align-items:center;gap:3px">'
             f'{icon("over")}neu</div>')
    html += (f'<div style="position:absolute;left:{px(9.333)}px;width:{px(9.583) - px(9.333)}px;top:56px;height:24px;border:2px solid var(--plan);'
             f'background:var(--plan-bg);border-radius:3px;font:600 11px Plex;padding:2px 3px;white-space:nowrap;overflow:hidden;color:var(--plan);display:flex;align-items:center;gap:3px">'
             f'{icon("plan")}frei</div>')
    ticks = ''.join(f'<div class="mono" style="position:absolute;left:{min(max(0, px(h) - 18), w - 38)}px;top:0;font-size:11px;color:var(--muted)">'
                    f'{int(h):02d}:{int(round((h % 1) * 60)):02d}</div>' for h in (8.0, 8.5, 9.0, 9.5, 10.0, 10.5))
    return f'<div style="position:relative;height:88px;width:{w}px;margin-top:8px">{ticks}{html}</div>'


REQ = '<span style="color:var(--over)"> *</span>'  # Pflichtfeld-Kennzeichnung (Spezifikation, Abschnitt 6.3)
FIELD = lambda label, value, extra='', req=False: (f'<label style="display:block"><span style="display:block;font:600 12.5px Plex;color:var(--muted);'
                                         f'margin-bottom:5px">{label}{REQ if req else ""}</span><div style="border:1px solid var(--border);background:#fff;'
                                         f'border-radius:var(--r);padding:9px 11px;{extra}">{value}</div></label>')

TERMIN = rail('Kalender', 'Laura Weber', 'MFA') + """
<main class="main" style="position:relative">
  <div class="crumb"><span>Kalender · Dr. Keller</span><span>Woche 47</span></div>
  <h1>Woche vom 16. November</h1>
  <div style="margin-top:18px">""" + calendar() + """</div>
  <div style="position:absolute;inset:0;background:rgba(27,38,64,.40)"></div>
  <aside style="position:absolute;top:0;right:0;bottom:0;width:520px;background:var(--card);border-left:1px solid var(--border);
         padding:26px 30px;display:flex;flex-direction:column;gap:16px">
    <div style="display:flex;justify-content:space-between;align-items:baseline"><h1 style="font-size:26px">Termin anlegen</h1>
      <span class="sub">Esc schließt</span></div>
    <div style="padding:10px 12px;background:var(--page);border:1px solid var(--border);border-radius:var(--r);font-size:14px;display:flex;gap:10px;align-items:center">
      <span class="chip over">""" + SYM['over'] + """</span><span>Aus dem Hinweis <b>Tetanus-Auffrischimpfung</b> · seit <span class="mono">12.03.2025</span></span></div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px">
      """ + FIELD('Patient:in', 'Berger, Anna <span class="sub">· 58 J.</span>', 'background:var(--page)', True) + \
      FIELD('Terminart', 'Impfung', 'background:var(--page)', True) + FIELD('Ärzt:in', 'Dr. Sabine Keller ▾', req=True) + \
      FIELD('Datum', '<span class="mono">18.11.2026</span>', req=True) + \
      FIELD('Beginn', '<span class="mono">09:00</span>', 'border:2px solid var(--over)', True) + \
      FIELD('Dauer', '<span class="mono">15</span> Minuten ▾', req=True) + """
    </div>
    <div style="border-top:1px solid var(--rule);padding-top:14px">
      <div style="color:var(--over);font-weight:600;font-size:14px">""" + icon('over') + """ Überschneidung mit „Kontrolle · Hoffmann“, <span class="mono">09:00–09:20</span></div>
      """ + timeline() + """
      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:6px">
        <span style="font-size:14px">Nächstes freies Fenster: <b class="mono" style="font-weight:600">09:20–09:35</b></span>
        <span class="btn">Vorschlag übernehmen</span></div>
    </div>
    <div style="margin-top:auto;display:flex;justify-content:flex-end;align-items:center;gap:10px">
      <span class="sub" style="margin-right:auto"><span style="color:var(--over)">*</span> Pflichtfeld</span>
      <span class="btn quiet">Abbrechen</span><span class="btn fill">Termin speichern</span></div>
  </aside>
</main>"""

REGEL = rail('Recall-Regeln', 'Thomas Brandt', 'Administration', admin=True) + """
<main class="main">
  <div class="crumb"><span>Recall-Regeln / <span class="mono">RR-03</span></span><span>zuletzt geändert <span class="mono">02.11.2026</span> · T. Brandt</span></div>
  <h1>Tetanus-Auffrischimpfung</h1>
  <p style="font:600 19px/1.55 PlexSerif,serif;margin:10px 0 22px;max-width:860px">
    Für alle Personen <u style="text-decoration-color:var(--gold);text-decoration-thickness:2px">ab 18 Jahren</u> ist die Maßnahme
    <span class="mono" style="font-size:15px;background:#E3E7F0;padding:1px 6px;border-radius:3px">IMPF_TETANUS</span>
    <u style="text-decoration-color:var(--gold);text-decoration-thickness:2px">120 Monate</u> nach der letzten dokumentierten Impfung fällig.
    Fehlt eine Vorimpfung, entsteht der Hinweis „Daten unvollständig“.</p>
  <div style="display:grid;grid-template-columns:1.5fr 1fr;gap:24px;align-items:start">
    <section class="card" style="padding:20px;display:grid;grid-template-columns:1fr 1fr;gap:16px">
      """ + FIELD('Bezeichnung', 'Tetanus-Auffrischimpfung', req=True) + FIELD('Maßnahmen-Code', '<span class="mono">IMPF_TETANUS</span>', req=True) + \
      FIELD('Alter ab', '<span class="mono">18</span> Jahre', req=True) + FIELD('Alter bis', '<span class="sub">ohne Obergrenze</span>') + \
      FIELD('Geschlecht', 'alle ▾') + FIELD('Diagnose (ICD-10-Präfix)', '<span class="sub">keine</span>') + \
      FIELD('Intervall', '<span class="mono">120</span> Monate', req=True) + FIELD('Terminart', 'Impfung ▾', req=True) + """
      <div style="grid-column:1/-1;display:grid;gap:9px;font-size:14.5px">
        <span>☐ Einmalige Maßnahme im Altersbereich</span><span>☐ Ohne Vorereignis fällig (ab Altersgrenze, bei Diagnoseregeln ab Diagnosedatum + Intervall)</span>
        <span>☑ Regel aktiv</span></div>
      <div style="grid-column:1/-1;display:flex;justify-content:flex-end;align-items:center;gap:10px;border-top:1px solid var(--rule);padding-top:16px">
        <span class="sub" style="margin-right:auto"><span style="color:var(--over)">*</span> Pflichtfeld</span>
        <span class="btn quiet">Verwerfen</span><span class="btn fill">Regel speichern</span></div>
    </section>
    <section class="card" style="padding:20px">
      <div class="h2">Auswirkung bei Speichern</div>
      <div style="display:flex;align-items:baseline;gap:10px;margin-bottom:14px">
        <span style="font:700 46px PlexSerif,serif">48</span><span class="sub">Personen betroffen</span></div>
      <div style="display:flex;height:12px;border-radius:3px;overflow:hidden;margin-bottom:14px">
        <span style="flex:7;background:var(--over)"></span><span style="flex:2;background:#B08A2E"></span>
        <span style="flex:5;background:var(--gap)"></span><span style="flex:34;background:var(--border)"></span></div>
      <div style="display:grid;grid-template-columns:1fr auto;row-gap:10px;align-items:center">
        <span class="chip over" style="justify-self:start">""" + SYM['over'] + """</span><span class="date">7</span>
        <span class="chip due" style="justify-self:start">""" + icon('due') + """fällig in 30 Tagen</span><span class="date">2</span>
        <span class="chip gap" style="justify-self:start">""" + SYM['gap'] + """</span><span class="date">5</span>
        <span class="sub">ohne Hinweis</span><span class="date">34</span></div>
      <p class="sub" style="margin:14px 0 0">Nur Anzahlen; Akteninhalte sind für die Administration nicht sichtbar.</p>
    </section>
  </div>
</main>"""

PAGES = {'mock_akte': AKTE, 'mock_faelligkeiten': FAELLIG, 'mock_termin': TERMIN, 'mock_regel': REGEL}
SIZES = {'mock_akte': (1440, 900), 'mock_faelligkeiten': (1440, 780), 'mock_termin': (1440, 740), 'mock_regel': (1440, 780)}

if __name__ == '__main__':
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, body in PAGES.items():
            html = (f'<!DOCTYPE html>\n<html lang="de"><head><meta charset="utf-8"><title>{name}</title>'
                    f'<style>{CSS}</style></head><body><div class="app">{body}</div></body></html>')
            path = os.path.join(OUT, f'{name}.html')
            open(path, 'w', encoding='utf8').write(html)
            w, h = SIZES[name]
            pg = b.new_page(viewport={'width': w, 'height': h}, device_scale_factor=1.5)
            pg.goto('file://' + path)
            pg.wait_for_timeout(300)
            pg.screenshot(path=os.path.join(OUT, f'{name}.png'), full_page=False)
        b.close()
    print(sorted(os.listdir(OUT)))
