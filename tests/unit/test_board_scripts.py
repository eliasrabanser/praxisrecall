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
EXPECTED_NFAS = {
    *(f"NFA-{number:02d}" for number in (1, 2, 3, 4, 5, 6, 7, 8, 9)),
    *(f"NFA-{number}" for number in range(11, 20)),
    "NFA-21",
    "NFA-22",
    "NFA-23",
    "NFA-24",
}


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


def test_backlog_holds_every_must_and_should_nfa(backlog):
    """The board lists the NFAs of priority Must and Should."""
    cards = {item["id"]: item for item in backlog["quality"]}
    assert set(cards) == EXPECTED_NFAS
    assert sum(item["priority"] == "Must" for item in cards.values()) == 17
    assert all(key in backlog["order"] for key in cards)
    labels = {label["name"] for label in backlog["labels"]}
    assert {"NFA", "Should"} <= labels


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


def test_existing_issues_are_kept_and_nfas_added(scripts, backlog):
    """Stories exist already; only the NFA issues are created."""
    create_board, _ = scripts
    stories = [
        {"number": n, "title": f"US-{n:02d}: Titel", "url": f"{URL}{n}"}
        for n in range(1, 22)
    ]
    gh = FakeGh({("issue", "list"): stories})
    cards = create_board.issue_cards(backlog)
    urls = create_board.ensure_issues(gh, REPO, cards)
    created = [args for args in gh.changes if args[:2] == ("issue", "create")]
    assert len(created) == len(EXPECTED_NFAS)
    first = created[0]
    assert first[first.index("--title") + 1].startswith("NFA-01:")
    assert first[first.index("--label") + 1] == "NFA"
    assert urls["US-12"] == f"{URL}12"
    assert set(urls) >= EXPECTED_NFAS


def test_acceptances_match_the_cards(scripts, backlog):
    """Every acceptance names a card, a column and its proof."""
    _, record_acceptance = scripts
    acceptances = record_acceptance.load_acceptances(
        record_acceptance.ACCEPTANCE_FILE
    )
    checks = {item["id"]: item["check"] for item in backlog["quality"]}
    for acceptance in acceptances:
        assert acceptance["card"] in checks
        assert acceptance["status"] in COLUMNS
        assert "{commit}" in acceptance["comment"]
        if acceptance["status"] == "Fertig":
            assert f"„{checks[acceptance['card']]}“" in acceptance["comment"]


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
