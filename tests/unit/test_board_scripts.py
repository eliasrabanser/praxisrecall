"""Tests of the scripts for the Kanban board, without GitHub access."""

import importlib
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
REPO = "owner/praxisrecall"
URL = "https://github.com/owner/praxisrecall/issues/"
COLUMNS = {"Backlog": "o1", "In Arbeit": "o2", "Prüfung": "o3", "Fertig": "o4"}
#: NFA-01 to NFA-24 of phase 1 and NFA-25 from the change log (Ä-39).
EXPECTED_NFAS = {f"NFA-{number:02d}" for number in range(1, 26)}


@pytest.fixture(scope="module")
def scripts():
    """Import create_board and record_acceptance from the scripts folder."""
    sys.path.insert(0, str(SCRIPTS))
    try:
        yield (
            importlib.import_module("create_board"),
            importlib.import_module("record_acceptance"),
        )
    finally:
        sys.path.remove(str(SCRIPTS))


@pytest.fixture(scope="module")
def backlog(scripts):
    """Load the backlog file of the board."""
    create_board, _ = scripts
    return create_board.load_backlog(create_board.BACKLOG_FILE)


class FakeGh:
    """GitHub CLI double: prepared answers, recorded changes."""

    installed = True
    dry_run = False

    def __init__(self, answers: dict) -> None:
        """Keep the answers per command (first words of the arguments)."""
        self.answers = answers
        self.changes: list[tuple[str, ...]] = []

    def read(self, *args: str) -> str:
        """Return the prepared answer of a reading command."""
        key = args[:3] if args[:2] == ("issue", "view") else args[:2]
        return json.dumps(self.answers[key])

    def change(self, *args: str) -> str:
        """Record a changing command."""
        self.changes.append(args)
        return f"{URL}99"


def board_answers(body, comments=(), status="Backlog", state="OPEN"):
    """Answers of a board with the issue of NFA-07 as #28."""
    return {
        ("issue", "list"): [
            {
                "number": 28,
                "title": "NFA-07: Server nur lokal erreichbar",
                "url": f"{URL}28",
                "body": body,
                "state": state,
            }
        ],
        ("issue", "view", "28"): {
            "comments": [{"body": text} for text in comments]
        },
        ("project", "list"): {
            "projects": [{"number": 1, "id": "P1", "title": "PraxisRecall"}]
        },
        ("project", "field-list"): {
            "fields": [
                {
                    "id": "F1",
                    "name": "Status",
                    "options": [
                        {"id": key, "name": name}
                        for name, key in COLUMNS.items()
                    ],
                }
            ]
        },
        ("project", "item-list"): {
            "items": [
                {"id": "I28", "status": status, "content": {"url": f"{URL}28"}}
            ]
        },
    }


ACCEPTANCE = {
    "card": "NFA-07",
    "status": "Fertig",
    "comment": "Abgenommen am {date}: erfüllt. Stand {commit}.",
}
VALUES = {"date": "07.12.2026", "commit": "abc1234"}


def test_backlog_holds_every_requirement(backlog):
    """All user stories and NFAs are cards of the board."""
    stories = {story["id"]: story for story in backlog["stories"]}
    assert set(stories) == {f"US-{number:02d}" for number in range(1, 33)}
    cards = {item["id"]: item for item in backlog["quality"]}
    assert set(cards) == EXPECTED_NFAS
    priorities = [item["priority"] for item in cards.values()]
    assert (priorities.count("Must"), priorities.count("Could")) == (17, 2)
    assert all(key in backlog["order"] for key in [*stories, *cards])
    labels = {label["name"] for label in backlog["labels"]}
    assert {"NFA", "Should", "Could"} <= labels


def test_later_story_has_no_iteration_and_no_criteria(scripts, backlog):
    """Should and Could stories wait in the backlog for their planning."""
    create_board, _ = scripts
    cards = {card[0]: card for card in create_board.issue_cards(backlog)}
    _, title, body, labels = cards["US-32"]
    assert title.startswith("US-32: ")
    assert labels == ["User Story", "Could"]
    assert "Folgen bei der Einplanung." in body
    assert "**Priorität:** Could, **Iteration:** nicht eingeplant" in body
    assert "> **Hinweis:** Mit der Regelverwaltung" in body
    assert "Tabelle 5" in body
    assert cards["US-12"][3] == ["User Story", "Must", "Iteration 2"]


def test_nfa_issue_names_requirement_and_open_criterion(scripts, backlog):
    """The criterion becomes a task that the acceptance ticks."""
    create_board, _ = scripts
    item = next(i for i in backlog["quality"] if i["id"] == "NFA-07")
    body = create_board.quality_body(item)
    assert item["requirement"] in body
    assert "- [ ] Zugriff von einem anderen Rechner scheitert" in body
    assert "AE-02" in body
    assert "Tabelle 6" in body
    title = create_board.quality_title(item)
    assert title == "NFA-07: Server nur lokal erreichbar"


def test_later_nfa_names_its_change(scripts, backlog):
    """NFA-25 cites the change log of phase 2 as its source (Ä-39)."""
    create_board, _ = scripts
    item = next(i for i in backlog["quality"] if i["id"] == "NFA-25")
    body = create_board.quality_body(item)
    assert "**Priorität:** Should" in body
    assert "_Quelle: Änderungsverzeichnis, Ä-39" in body
    assert "(Phase 1)" not in body
    assert backlog["order"].index("NFA-25") == (
        backlog["order"].index("NFA-24") + 1
    )


def test_existing_issues_are_kept_and_new_cards_added(scripts, backlog):
    """Must stories exist already; the other cards are created."""
    create_board, _ = scripts
    stories = [
        {"number": n, "title": f"US-{n:02d}: Titel", "url": f"{URL}{n}"}
        for n in range(1, 22)
    ]
    gh = FakeGh({("issue", "list"): stories})
    cards = create_board.issue_cards(backlog)
    urls = create_board.ensure_issues(gh, REPO, cards)
    created = [args for args in gh.changes if args[:2] == ("issue", "create")]
    assert len(created) == 11 + len(EXPECTED_NFAS)
    first, nfa = created[0], created[11]
    assert first[first.index("--title") + 1].startswith("US-22:")
    assert nfa[nfa.index("--title") + 1].startswith("NFA-01:")
    assert nfa[nfa.index("--label") + 1] == "NFA"
    assert urls["US-12"] == f"{URL}12"
    assert set(urls) >= EXPECTED_NFAS


def test_acceptances_match_the_cards(scripts, backlog):
    """Every acceptance names a card, a column and its proof."""
    _, record_acceptance = scripts
    acceptances = record_acceptance.load_acceptances(
        record_acceptance.ACCEPTANCE_FILE
    )
    checks = {item["id"]: item["check"] for item in backlog["quality"]}
    stories = {story["id"] for story in backlog["stories"]}
    markers = [record_acceptance.marker(entry) for entry in acceptances]
    assert len(set(markers)) == len(markers)
    for acceptance in acceptances:
        assert acceptance["card"] in checks or acceptance["card"] in stories
        assert acceptance["status"] in COLUMNS
        assert "{commit}" in acceptance["comment"]
        card = acceptance["card"]
        first = "key" not in acceptance
        if acceptance["status"] == "Fertig" and card in checks and first:
            assert f"„{checks[card]}“" in acceptance["comment"]


def test_finished_card_is_commented_ticked_and_moved(scripts):
    """Comment with marker, ticked criterion and column Fertig."""
    _, record_acceptance = scripts
    gh = FakeGh(board_answers("- [ ] Zugriff scheitert"))
    missing = record_acceptance.record(
        gh, REPO, "@me", "PraxisRecall", [ACCEPTANCE], VALUES
    )
    assert missing == 0
    comment, edit, move = gh.changes
    body = comment[comment.index("--body") + 1]
    assert body.startswith("Abgenommen am 07.12.2026: erfüllt. Stand abc1234.")
    assert body.endswith("<!-- abnahme NFA-07 Fertig -->")
    assert edit[edit.index("--body") + 1] == "- [x] Zugriff scheitert"
    assert move[move.index("--single-select-option-id") + 1] == "o4"


def test_recorded_acceptance_is_not_repeated(scripts):
    """A second run changes nothing."""
    _, record_acceptance = scripts
    gh = FakeGh(
        board_answers(
            "- [x] Zugriff scheitert",
            comments=["Text\n\n<!-- abnahme NFA-07 Fertig -->"],
            status="Fertig",
            state="CLOSED",
        )
    )
    record_acceptance.record(
        gh, REPO, "@me", "PraxisRecall", [ACCEPTANCE], VALUES, close_done=True
    )
    assert gh.changes == []


def test_issues_are_closed_only_on_request(scripts):
    """Option --close-done closes the issue of a finished card."""
    _, record_acceptance = scripts
    gh = FakeGh(board_answers("- [ ] Zugriff scheitert"))
    record_acceptance.record(
        gh, REPO, "@me", "PraxisRecall", [ACCEPTANCE], VALUES, close_done=True
    )
    assert gh.changes[-1][:2] == ("issue", "close")


def test_card_in_review_keeps_its_criterion_open(scripts):
    """Cards in Prüfung are commented and moved, not ticked."""
    _, record_acceptance = scripts
    gh = FakeGh(board_answers("- [ ] Zugriff scheitert"))
    review = {**ACCEPTANCE, "status": "Prüfung"}
    record_acceptance.record(gh, REPO, "@me", "PraxisRecall", [review], VALUES)
    assert [args[:2] for args in gh.changes] == [
        ("issue", "comment"),
        ("project", "item-edit"),
    ]
    move = gh.changes[-1]
    assert move[move.index("--single-select-option-id") + 1] == "o3"


def test_unknown_card_is_reported(scripts):
    """An acceptance without issue is skipped and counted."""
    _, record_acceptance = scripts
    gh = FakeGh(board_answers("- [ ] Zugriff scheitert"))
    unknown = {**ACCEPTANCE, "card": "NFA-99"}
    missing = record_acceptance.record(
        gh, REPO, "@me", "PraxisRecall", [unknown], VALUES
    )
    assert missing == 1
    assert gh.changes == []


def test_column_names_match_in_any_umlaut_encoding(scripts):
    """Decomposed umlauts as typed in some browsers still match."""
    _, record_acceptance = scripts
    assert record_acceptance.same_name("Prüfung", "Prüfung")
    assert not record_acceptance.same_name("Prüfung", "Fertig")


def test_close_done_closes_every_finished_card(scripts):
    """Finished cards are closed, cards in other columns stay open."""
    _, record_acceptance = scripts
    answers = board_answers("- [ ] Zugriff scheitert", status="Prüfung")
    answers[("issue", "list")].append(
        {
            "number": 12,
            "title": "US-12: Termine vergeben",
            "url": f"{URL}12",
            "body": "- [x] (1) Termin",
            "state": "OPEN",
        }
    )
    answers[("project", "item-list")]["items"].append(
        {"id": "I12", "status": "Fertig", "content": {"url": f"{URL}12"}}
    )
    gh = FakeGh(answers)
    record_acceptance.record(
        gh, REPO, "@me", "PraxisRecall", [], VALUES, close_done=True
    )
    assert gh.changes == [
        ("issue", "close", "12", "--repo", REPO, "--reason", "completed")
    ]


def test_supplement_gets_a_marker_of_its_own(scripts):
    """A key distinguishes a supplement from the first acceptance."""
    _, record_acceptance = scripts
    supplement = {**ACCEPTANCE, "key": "NFA-07 Nachtrag"}
    assert record_acceptance.marker(ACCEPTANCE) == (
        "<!-- abnahme NFA-07 Fertig -->"
    )
    assert record_acceptance.marker(supplement) == (
        "<!-- abnahme NFA-07 Nachtrag -->"
    )


def test_last_acceptance_of_a_card_decides_its_column(scripts):
    """Prüfung, then Fertig: the card ends in Fertig without detour."""
    _, record_acceptance = scripts
    review = {**ACCEPTANCE, "status": "Prüfung"}
    gh = FakeGh(
        board_answers(
            "- [ ] Zugriff scheitert",
            comments=["Text\n\n<!-- abnahme NFA-07 Prüfung -->"],
            status="Prüfung",
        )
    )
    record_acceptance.record(
        gh, REPO, "@me", "PraxisRecall", [review, ACCEPTANCE], VALUES
    )
    assert [args[:2] for args in gh.changes] == [
        ("issue", "comment"),
        ("issue", "edit"),
        ("project", "item-edit"),
    ]
    move = gh.changes[-1]
    assert move[move.index("--single-select-option-id") + 1] == "o4"
    finished = FakeGh(
        board_answers(
            "- [x] Zugriff scheitert",
            comments=[
                "Text\n\n<!-- abnahme NFA-07 Prüfung -->",
                "Text\n\n<!-- abnahme NFA-07 Fertig -->",
            ],
            status="Fertig",
        )
    )
    record_acceptance.record(
        finished, REPO, "@me", "PraxisRecall", [review, ACCEPTANCE], VALUES
    )
    assert finished.changes == []
