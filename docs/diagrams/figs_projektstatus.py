"""Planned and actual course of phase 2 for the project documentation.

The script draws the figure of section 6.3 of the project documentation
(phase 2).  Planned periods come from the schedule of phase 1, actual
periods from the commit history of the repository.
"""

import datetime as dt
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

plt.rcParams["font.family"] = ["Arial", "Liberation Sans", "DejaVu Sans"]
plt.rcParams["font.size"] = 9

OUT = Path(__file__).resolve().parent / "fig"
PLAN_COLOR = "#A9BBD3"
ACTUAL_COLOR = "#1D3155"
EXTRA_COLOR = "#B8945A"
WAIT_COLOR = "#E3DACA"
# white background of a label above the bars, so no grid line shows through
LABEL_BOX = {"facecolor": "white", "edgecolor": "none", "pad": 1.5}

# label, planned periods, actual periods, kind of the actual bar
ROWS = [
    (
        "W 1  Wartezeit Kundenfeedback Phase 1",
        [("27.11", "03.12")],
        [("27.11", "30.11")],
        "wait",
    ),
    (
        "AP 2.2  Architekturdokument",
        [("05.12", "07.12")],
        [("29.11", "29.11"), ("16.12", "19.12")],
        "work",
    ),
    (
        "AP 2.3  Repository, Projektgerüst, Auslieferungstest",
        [("07.12", "08.12")],
        [("30.11", "30.11")],
        "work",
    ),
    (
        "AP 2.4  Iteration 1: Benutzer, Stammdaten, Krankenakte",
        [("08.12", "15.12")],
        [("28.11", "01.12")],
        "work",
    ),
    (
        "AP 2.5  Iteration 2: Kalender, Recall-Engine, Testdaten",
        [("15.12", "21.12")],
        [("02.12", "07.12")],
        "work",
    ),
    (
        "Should-Umfang und Verfeinerungen (ohne eigenes AP)",
        [],
        [("07.12", "15.12")],
        "extra",
    ),
    (
        "AP 2.1  Kundenfeedback Phase 1 einarbeiten",
        [("04.12", "05.12")],
        [("15.12", "15.12"), ("19.12", "22.12")],
        "work",
    ),
    (
        "AP 2.6  Dokumente aktualisieren, Übergabe Phase 2",
        [("21.12", "23.12")],
        [("19.12", "23.12")],
        "work",
    ),
]


def day(text: str) -> dt.date:
    """
    Convert a date of the form DD.MM into a date of the year 2026.

    input arguments:
    - text: day and month separated by a dot (str)
    dependencies:
    - none
    output arguments:
    The date in 2026
    """
    day_number, month = text.split(".")
    return dt.date(2026, int(month), int(day_number))


def draw_bars(ax, row: int, periods: list, offset: float, **style) -> None:
    """
    Draw the bars of one row.

    input arguments:
    - ax: axes to draw on
    - row: index of the row (int)
    - periods: list of (first day, last day) as DD.MM
    - offset: vertical offset of the bars within the row (float)
    - style: further arguments for the bars, such as the colour
    dependencies:
    - day
    output arguments:
    none
    """
    for first, last in periods:
        start = day(first)
        end = day(last) + dt.timedelta(days=1)
        ax.barh(
            row + offset,
            (end - start).days,
            left=mdates.date2num(start),
            height=0.34,
            **style,
        )


def planned_and_actual() -> None:
    """
    Draw planned and actual periods of the work packages of phase 2.

    input arguments:
    - none
    dependencies:
    - draw_bars, day
    output arguments:
    none; writes fig/soll_ist_phase2.png
    """
    fig, ax = plt.subplots(figsize=(9.4, 4.3), dpi=200)
    colors = {"work": ACTUAL_COLOR, "extra": EXTRA_COLOR, "wait": WAIT_COLOR}
    for index, (_, planned, actual, kind) in enumerate(ROWS):
        draw_bars(
            ax,
            index,
            planned,
            -0.19,
            color=PLAN_COLOR,
            edgecolor="white",
            linewidth=0.5,
        )
        hatch = "//" if kind == "wait" else None
        edge = "#9C8F78" if kind == "wait" else "white"
        draw_bars(
            ax,
            index,
            actual,
            0.19,
            color=colors[kind],
            hatch=hatch,
            edgecolor=edge,
            linewidth=0.5,
        )
    ax.set_yticks(range(len(ROWS)))
    ax.set_yticklabels([row[0] for row in ROWS])
    ax.invert_yaxis()
    for label, text in (("M1\n26.11.", "26.11"), ("M2\n23.12.", "23.12")):
        x = mdates.date2num(day(text) + dt.timedelta(days=1))
        # the line ends below its label
        ax.plot(
            [x, x],
            [len(ROWS) - 0.4, -0.85],
            color="black",
            linewidth=0.8,
            linestyle="--",
        )
        ax.text(
            x,
            -1.0,
            label,
            ha="center",
            va="bottom",
            fontsize=8,
            fontweight="bold",
            bbox=LABEL_BOX,
        )
    x = mdates.date2num(day("30.11") + dt.timedelta(days=1))
    ax.plot(
        [x, x],
        [len(ROWS) - 0.4, -0.85],
        color=EXTRA_COLOR,
        linewidth=0.8,
        linestyle=":",
    )
    ax.text(
        x,
        -1.0,
        "Feedback\n30.11.",
        ha="center",
        va="bottom",
        fontsize=8,
        color="#7A5E2E",
        bbox=LABEL_BOX,
    )
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax.xaxis.set_minor_locator(mdates.DayLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m."))
    ax.set_xlim(mdates.date2num(day("26.11")), mdates.date2num(day("25.12")))
    ax.set_ylim(len(ROWS) - 0.4, -1.5)
    ax.grid(axis="x", which="major", color="#D9D9D9", linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(
        handles=[
            Patch(color=PLAN_COLOR, label="Geplant in Phase 1"),
            Patch(color=ACTUAL_COLOR, label="Tatsächlich"),
            Patch(
                color=EXTRA_COLOR,
                label="Tatsächlich, ohne eigenes Arbeitspaket",
            ),
            Patch(
                facecolor=WAIT_COLOR,
                hatch="//",
                edgecolor="#9C8F78",
                label="Wartezeit",
            ),
        ],
        loc="lower center",
        bbox_to_anchor=(0.3, -0.2),
        ncol=4,
        frameon=False,
        fontsize=8,
    )
    fig.tight_layout()
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT / "soll_ist_phase2.png", bbox_inches="tight")


if __name__ == "__main__":
    planned_and_actual()
