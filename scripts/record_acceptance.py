"""
Record acceptances on the Kanban board of PraxisRecall.

The script reads the acceptances from board_acceptance.json. For every
card it writes the acceptance as a comment into the issue, ticks the
check criteria of finished cards and moves the card into its column of
the board. The placeholders {date} and {commit} in a comment become the
current date and the current commit of the project folder.

Each comment ends with an invisible marker. A card whose issue already
carries the marker of an acceptance is not commented again, so the
script can safely be run again. If a card has several acceptances, e.g.
first "Prüfung" and later "Fertig", the last one decides its column.
With --close-done the script finally closes the open issues of all
cards in the column "Fertig". Cards are created by create_board.py.

Usage in the project folder (Windows):

    .venv/Scripts/python.exe scripts/record_acceptance.py --dry-run
    .venv/Scripts/python.exe scripts/record_acceptance.py
"""

import argparse
import json
import shutil
import subprocess
import unicodedata
from datetime import date
from pathlib import Path

from create_board import (
    _LIST_LIMIT,
    DEFAULT_DELAY_SECONDS,
    DEFAULT_OWNER,
    STATUS_FIELD,
    GhError,
    GitHubCli,
    _entries,
    _parse,
    detect_repo,
    load_backlog,
)

ACCEPTANCE_FILE = Path(__file__).with_name("board_acceptance.json")
BACKLOG_FILE = Path(__file__).with_name("board_backlog.json")
#: Column of finished cards; their check criteria are ticked.
DONE_STATUS = "Fertig"


def load_acceptances(path: Path) -> list[dict[str, str]]:
    """
    Load the acceptances to record.

    input arguments:
    - path: path of board_acceptance.json
    dependencies:
    - none
    output arguments:
    Acceptances with card, status and comment (list of dict)
    """
    with path.open(encoding="utf-8") as file:
        return json.load(file)["acceptances"]


def marker(acceptance: dict[str, str]) -> str:
    """
    Build the invisible marker that identifies an acceptance.

    A card can receive several comments, e.g. a later supplement; an
    optional key distinguishes them.

    input arguments:
    - acceptance: card, status, comment and optional key of an acceptance
    dependencies:
    - none
    output arguments:
    HTML comment, e.g. "<!-- abnahme NFA-07 Fertig -->"
    """
    key = (
        acceptance.get("key") or f"{acceptance['card']} {acceptance['status']}"
    )
    return f"<!-- abnahme {key} -->"


def fill(text: str, values: dict[str, str]) -> str:
    """
    Replace the placeholders of a comment.

    input arguments:
    - text: comment with placeholders such as {date}
    - values: value per placeholder name
    dependencies:
    - none
    output arguments:
    Comment with the values (str)
    """
    for name, value in values.items():
        text = text.replace("{" + name + "}", value)
    return text


def tick(body: str) -> str:
    """
    Tick all open tasks of an issue text.

    input arguments:
    - body: Markdown text of the issue
    dependencies:
    - none
    output arguments:
    Text with ticked tasks (str)
    """
    return body.replace("- [ ] ", "- [x] ")


def same_name(first: str, second: str) -> bool:
    """
    Compare two column names regardless of case and umlaut encoding.

    input arguments:
    - first, second: names to compare
    dependencies:
    - none
    output arguments:
    True if both names are equal (bool)
    """

    def normal(text: str) -> str:
        return unicodedata.normalize("NFC", text).strip().casefold()

    return normal(first) == normal(second)


def current_commit() -> str:
    """
    Determine the abbreviated hash of the current commit.

    input arguments:
    - none
    dependencies:
    - git
    output arguments:
    Commit hash such as "a9e7d0c"; raises GhError without git
    """
    executable = shutil.which("git")
    if executable is None:
        raise GhError("Git ist nicht installiert.")
    # Fixed arguments, no user input.
    completed = subprocess.run(  # noqa: S603
        [executable, "rev-parse", "--short", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise GhError("Der aktuelle Commit ist nicht bestimmbar.")
    return completed.stdout.strip()


def find_project(gh: GitHubCli, owner: str, title: str) -> tuple[str, str]:
    """
    Find the project of the board by its title.

    input arguments:
    - gh: GitHub CLI wrapper
    - owner: owner of the project, e.g. @me
    - title: title of the project
    dependencies:
    - gh project list
    output arguments:
    Tuple of project number and project ID; raises GhError if missing
    """
    output = gh.read("project", "list", "--owner", owner, "--format", "json")
    for project in _entries(_parse(output, {}), "projects"):
        if project.get("title") == title:
            return str(project["number"]), project["id"]
    raise GhError(f"Projekt „{title}“ nicht gefunden (create_board.py).")


def status_field(
    gh: GitHubCli, owner: str, number: str
) -> tuple[str, dict[str, str]]:
    """
    Read the status field of the board and its columns.

    input arguments:
    - gh: GitHub CLI wrapper
    - owner: owner of the project
    - number: number of the project
    dependencies:
    - gh project field-list
    output arguments:
    Tuple of field ID and option ID per column name; raises GhError
    """
    output = gh.read(
        "project", "field-list", number, "--owner", owner, "--format", "json"
    )
    for field in _entries(_parse(output, {}), "fields"):
        if field.get("name") == STATUS_FIELD and field.get("options"):
            options = {item["name"]: item["id"] for item in field["options"]}
            return field["id"], options
    raise GhError("Statusfeld des Boards nicht gefunden.")


def board_items(gh: GitHubCli, owner: str, number: str) -> dict[str, dict]:
    """
    Read the cards of the board.

    input arguments:
    - gh: GitHub CLI wrapper
    - owner: owner of the project
    - number: number of the project
    dependencies:
    - gh project item-list
    output arguments:
    Card per issue URL with its ID and status (dict)
    """
    output = gh.read(
        "project",
        "item-list",
        number,
        "--owner",
        owner,
        "--format",
        "json",
        "--limit",
        _LIST_LIMIT,
    )
    items = {}
    for item in _entries(_parse(output, {}), "items"):
        url = (item.get("content") or {}).get("url")
        if url:
            items[url] = {"id": item["id"], "status": item.get("status")}
    return items


def read_issues(gh: GitHubCli, repo: str) -> list[dict]:
    """
    Read all issues of the repository.

    input arguments:
    - gh: GitHub CLI wrapper
    - repo: repository as OWNER/NAME
    dependencies:
    - gh issue list
    output arguments:
    Issues with number, title, URL, text and state (list of dict)
    """
    output = gh.read(
        "issue",
        "list",
        "--repo",
        repo,
        "--state",
        "all",
        "--limit",
        _LIST_LIMIT,
        "--json",
        "number,title,url,body,state",
    )
    return _parse(output, [])


def close_finished(
    gh: GitHubCli,
    repo: str,
    items: dict[str, dict],
    issues: dict[str, dict],
) -> int:
    """
    Close the open issues of all cards in the column "Fertig".

    input arguments:
    - gh: GitHub CLI wrapper
    - repo: repository as OWNER/NAME
    - items: card per issue URL with its current column
    - issues: issue per URL
    dependencies:
    - gh issue close
    output arguments:
    Number of closed issues (int)
    """
    closed = 0
    for url, item in items.items():
        issue = issues.get(url)
        finished = same_name(item.get("status") or "", DONE_STATUS)
        if issue is None or not finished or issue.get("state") != "OPEN":
            continue
        gh.change(
            "issue",
            "close",
            str(issue["number"]),
            "--repo",
            repo,
            "--reason",
            "completed",
        )
        print(f"  geschlossen: #{issue['number']} {issue['title']}")
        closed += 1
    return closed


def record(
    gh: GitHubCli,
    repo: str,
    owner: str,
    project_title: str,
    acceptances: list[dict[str, str]],
    values: dict[str, str],
    close_done: bool = False,
) -> int:
    """
    Record every acceptance: comment, ticked criteria and column.

    input arguments:
    - gh: GitHub CLI wrapper
    - repo: repository as OWNER/NAME
    - owner: owner of the project
    - project_title: title of the project
    - acceptances: card, status and comment per acceptance
    - values: values of the placeholders {date} and {commit}
    - close_done: True to close the issues of all finished cards
    dependencies:
    - read_issues, find_project, status_field, board_items,
      close_finished
    output arguments:
    Number of acceptances that could not be recorded (int)
    """
    all_issues = read_issues(gh, repo)
    issues = {}
    for issue in all_issues:
        issues.setdefault(issue["title"].split(":", 1)[0].strip(), issue)
    number, project_id = find_project(gh, owner, project_title)
    field_id, options = status_field(gh, owner, number)
    items = board_items(gh, owner, number)
    last = {entry["card"]: index for index, entry in enumerate(acceptances)}
    missing = 0
    for index, acceptance in enumerate(acceptances):
        card, status = acceptance["card"], acceptance["status"]
        decides = last[card] == index
        issue = issues.get(card)
        option = next(
            (key for name, key in options.items() if same_name(name, status)),
            None,
        )
        if issue is None or option is None:
            reason = "Issue fehlt" if issue is None else "Spalte fehlt"
            print(f"  {card}: übersprungen ({reason}: {status})")
            missing += 1
            continue
        issue_number = str(issue["number"])
        print(f"  {card} → {status}")
        output = gh.read(
            "issue", "view", issue_number, "--repo", repo, "--json", "comments"
        )
        comments = _entries(_parse(output, {}), "comments")
        if any(marker(acceptance) in entry["body"] for entry in comments):
            print("    Kommentar vorhanden")
        else:
            text = fill(acceptance["comment"], values)
            gh.change(
                "issue",
                "comment",
                issue_number,
                "--repo",
                repo,
                "--body",
                f"{text}\n\n{marker(acceptance)}",
            )
            print("    Kommentar geschrieben")
        done = same_name(status, DONE_STATUS)
        if decides and done and "- [ ] " in (issue.get("body") or ""):
            gh.change(
                "issue",
                "edit",
                issue_number,
                "--repo",
                repo,
                "--body",
                tick(issue["body"]),
            )
            print("    Prüfkriterien abgehakt")
        item = items.get(issue["url"])
        if item is None:
            print("    Hinweis: Karte nicht im Board (create_board.py)")
        elif decides and not same_name(item.get("status") or "", status):
            gh.change(
                "project",
                "item-edit",
                "--id",
                item["id"],
                "--project-id",
                project_id,
                "--field-id",
                field_id,
                "--single-select-option-id",
                option,
            )
            item["status"] = status
            print(f"    Spalte „{status}“")
    if close_done:
        print("Fertige Karten")
        by_url = {issue["url"]: issue for issue in all_issues}
        closed = close_finished(gh, repo, items, by_url)
        print(f"  {closed} Issues geschlossen")
    return missing


def main(argv: list[str] | None = None) -> int:
    """
    Record the acceptances of board_acceptance.json on the board.

    input arguments:
    - argv: command line arguments; sys.argv if None
    dependencies:
    - all functions of this module
    output arguments:
    Exit code (0 = success, 1 = error or skipped acceptances)
    """
    parser = argparse.ArgumentParser(
        description="Abnahmen auf dem Kanban-Board von PraxisRecall eintragen."
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="nur anzeigen, nichts ändern"
    )
    parser.add_argument("--repo", help="Repository als OWNER/NAME")
    parser.add_argument(
        "--owner", default=DEFAULT_OWNER, help="Besitzer des Projekts"
    )
    parser.add_argument(
        "--close-done",
        action="store_true",
        help="Issues aller Karten in „Fertig“ schließen",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY_SECONDS,
        help="Pause nach jeder Änderung in Sekunden",
    )
    args = parser.parse_args(argv)
    gh = GitHubCli(args.dry_run, args.delay)
    if not gh.installed:
        print("Die GitHub CLI fehlt: winget install --id GitHub.cli")
        return 1
    title = load_backlog(BACKLOG_FILE)["project"]["title"]
    try:
        values = {
            "date": date.today().strftime("%d.%m.%Y"),
            "commit": current_commit(),
        }
        repo = args.repo or detect_repo(gh)
        mode = " (Probelauf, es wird nichts geändert)" if args.dry_run else ""
        print(f"Repository: {repo}, Commit {values['commit']}{mode}")
        missing = record(
            gh,
            repo,
            args.owner,
            title,
            load_acceptances(ACCEPTANCE_FILE),
            values,
            args.close_done,
        )
    except GhError as error:
        print(f"Abbruch: {error}")
        print("Anmeldung prüfen mit: gh auth status")
        print("Für Projekte nötig: gh auth refresh -s project")
        return 1
    if missing:
        print(f"{missing} Abnahmen übersprungen, Hinweise oben beachten.")
        return 1
    print("Fertig.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
