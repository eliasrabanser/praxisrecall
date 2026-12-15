"""
Create the Kanban board of PraxisRecall on GitHub (AP 2.3).

The script reads the backlog from board_backlog.json and uses the GitHub
CLI (gh) to create the labels, one issue per user story and per
non-functional requirement of all priorities and a GitHub project with
these cards and the work packages of phase 2 in the planned order
(project documentation, section 3.1).
Existing labels, issues, project items and the project itself are
reused, so the script can safely be run again; new cards start in the
first column. Acceptances are recorded by record_acceptance.py.

Usage in the project folder (Windows):

    .venv/Scripts/python.exe scripts/create_board.py --dry-run
    .venv/Scripts/python.exe scripts/create_board.py
"""

import argparse
import json
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

BACKLOG_FILE = Path(__file__).with_name("board_backlog.json")
STATUS_FIELD = "Status"
DEFAULT_OWNER = "@me"
DEFAULT_DELAY_SECONDS = 1.0
_LIST_LIMIT = "500"
_PREVIEW_LENGTH = 50
#: Network errors that occur before a request reaches GitHub; repeating
#: the command therefore cannot create anything twice.
_TRANSIENT_ERRORS = ("TLS handshake timeout", "dial tcp")
_ATTEMPTS = 3
_RETRY_PAUSE_SECONDS = 5.0


class GhError(RuntimeError):
    """A call of the GitHub CLI failed."""


class GitHubCli:
    """
    Wrapper around the GitHub CLI with an optional dry run.

    In a dry run, changing calls are only printed. Reading calls still
    run if the GitHub CLI is installed, so that the preview shows what
    would really be created.

    attributes:
    - dry_run: True if changing calls are only printed
    - delay: pause in seconds after each changing call; it keeps the
      script below the secondary rate limits of GitHub
    """

    def __init__(self, dry_run: bool, delay: float) -> None:
        """
        Locate the GitHub CLI.

        input arguments:
        - dry_run: True for a preview without changes
        - delay: pause in seconds after each changing call
        dependencies:
        - shutil.which
        output arguments:
        none
        """
        self.dry_run = dry_run
        self.delay = delay
        self._executable = shutil.which("gh")
        self._dry_run_counter = 0

    @property
    def installed(self) -> bool:
        """Return True if the GitHub CLI is installed."""
        return self._executable is not None

    def read(self, *args: str) -> str:
        """
        Run a reading command.

        input arguments:
        - args: arguments of the gh command
        dependencies:
        - _run
        output arguments:
        Output of the command; empty in a dry run without GitHub CLI
        """
        if self.dry_run and not self.installed:
            return ""
        return self._run(args)

    def change(self, *args: str) -> str:
        """
        Run a changing command, or only print it in a dry run.

        input arguments:
        - args: arguments of the gh command
        dependencies:
        - _run, _preview
        output arguments:
        Output of the command; a placeholder object in a dry run
        """
        if self.dry_run:
            self._dry_run_counter += 1
            print(f"    [Probelauf] gh {_preview(args)}")
            number = self._dry_run_counter
            return json.dumps(
                {
                    "id": f"PROBELAUF-{number}",
                    "number": number,
                    "url": f"https://github.invalid/probelauf/{number}",
                }
            )
        output = self._run(args)
        time.sleep(self.delay)
        return output

    def _run(self, args: tuple[str, ...]) -> str:
        """
        Execute the GitHub CLI and repeat it after short network errors.

        input arguments:
        - args: arguments of the gh command
        dependencies:
        - GitHub CLI
        output arguments:
        Standard output of the command; raises GhError on failure
        """
        if self._executable is None:
            raise GhError("Die GitHub CLI (gh) ist nicht installiert.")
        attempt = 1
        while True:
            # The arguments come from the backlog file of this repository.
            completed = subprocess.run(  # noqa: S603
                [self._executable, *args],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            if completed.returncode == 0:
                return completed.stdout
            message = completed.stderr.strip() or completed.stdout.strip()
            transient = any(text in message for text in _TRANSIENT_ERRORS)
            if not transient or attempt >= _ATTEMPTS:
                raise GhError(f"gh {' '.join(args[:2])}: {message}")
            print(
                "    Netzwerkfehler, neuer Versuch in "
                f"{_RETRY_PAUSE_SECONDS:.0f} Sekunden ..."
            )
            time.sleep(_RETRY_PAUSE_SECONDS)
            attempt += 1


def _preview(args: tuple[str, ...]) -> str:
    """
    Shorten the arguments of a command for the preview output.

    input arguments:
    - args: arguments of the gh command
    dependencies:
    - none
    output arguments:
    Arguments as one line; long texts are shortened
    """
    parts = []
    for arg in args:
        text = arg.replace("\n", " ")
        if len(text) > _PREVIEW_LENGTH:
            text = text[: _PREVIEW_LENGTH - 3] + "..."
        parts.append(f'"{text}"' if " " in text else text)
    return " ".join(parts)


def _parse(output: str, default: Any) -> Any:
    """
    Parse the JSON output of the GitHub CLI.

    input arguments:
    - output: output of a gh command
    - default: value for an empty output
    dependencies:
    - none
    output arguments:
    The parsed JSON value or the default
    """
    return json.loads(output) if output.strip() else default


def _entries(data: Any, key: str) -> list[dict[str, Any]]:
    """
    Return the entries of a JSON answer, given as object or as list.

    input arguments:
    - data: parsed JSON answer
    - key: key of the list inside a JSON object
    dependencies:
    - none
    output arguments:
    List of entries (list of dict)
    """
    if isinstance(data, dict):
        return list(data.get(key, []))
    return list(data or [])


def load_backlog(path: Path) -> dict[str, Any]:
    """
    Load the backlog file.

    input arguments:
    - path: path of board_backlog.json
    dependencies:
    - none
    output arguments:
    Content of the backlog file (dict)
    """
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def story_title(story: dict[str, Any]) -> str:
    """
    Build the issue title of a user story, e.g. "US-12: Termine vergeben".

    input arguments:
    - story: user story from the backlog file
    dependencies:
    - none
    output arguments:
    Title of the issue (str)
    """
    return f"{story['id']}: {story['title']}"


def story_body(story: dict[str, Any]) -> str:
    """
    Build the Markdown text of a user story issue.

    The acceptance criteria become a task list, so that GitHub shows
    how many of them are already checked. Stories of the priorities
    Should and Could have no criteria and no iteration yet.

    input arguments:
    - story: user story from the backlog file
    dependencies:
    - none
    output arguments:
    Body of the issue in Markdown (str)
    """
    priority = story.get("priority", "Must")
    lines = ["**User Story**", "", story["story"], ""]
    lines += ["**Akzeptanzkriterien**", ""]
    lines += [
        f"- [ ] ({number}) {criterion}"
        for number, criterion in enumerate(story["criteria"], start=1)
    ] or ["Folgen bei der Einplanung."]
    references = (
        ("Anwendungsfälle", "use_cases"),
        ("Geschäftsregeln", "rules"),
        ("Nichtfunktionale Anforderungen", "nfr"),
    )
    found = [
        f"- {label}: {', '.join(story[key])}"
        for label, key in references
        if story.get(key)
    ]
    if found:
        lines += ["", "**Bezug**", "", *found]
    iteration = story.get("iteration", "nicht eingeplant")
    lines += ["", f"**Priorität:** {priority}, **Iteration:** {iteration}"]
    for note in story.get("notes", []):
        lines += ["", f"> **Hinweis:** {note}"]
    table = 4 if priority == "Must" else 5
    lines += [
        "",
        f"_Quelle: Anforderungsdokument, Tabelle {table} (Phase 1)._",
    ]
    return "\n".join(lines)


def quality_title(requirement: dict[str, Any]) -> str:
    """
    Build the issue title of a non-functional requirement.

    input arguments:
    - requirement: non-functional requirement from the backlog file
    dependencies:
    - none
    output arguments:
    Title of the issue, e.g. "NFA-07: Server nur lokal erreichbar"
    """
    return f"{requirement['id']}: {requirement['title']}"


def quality_body(requirement: dict[str, Any]) -> str:
    """
    Build the Markdown text of a non-functional requirement issue.

    The check criterion becomes a task, which is ticked when its proof is
    recorded (record_acceptance.py). A requirement added in phase 2 names
    its source in the backlog file, e.g. its entry in the change log.

    input arguments:
    - requirement: non-functional requirement from the backlog file
    dependencies:
    - none
    output arguments:
    Body of the issue in Markdown (str)
    """
    lines = [
        f"**Nichtfunktionale Anforderung** ({requirement['characteristic']})",
        "",
        requirement["requirement"],
        "",
        "**Prüfkriterium**",
        "",
        f"- [ ] {requirement['check']}",
    ]
    references = (
        ("User Stories", "stories"),
        ("Architekturentscheidungen", "decisions"),
    )
    found = [
        f"- {label}: {', '.join(requirement[key])}"
        for label, key in references
        if requirement.get(key)
    ]
    if found:
        lines += ["", "**Bezug**", "", *found]
    lines += ["", f"**Priorität:** {requirement['priority']}"]
    table = requirement["table"]
    source = requirement.get(
        "source", f"Anforderungsdokument, Tabelle {table} (Phase 1)"
    )
    lines += ["", f"_Quelle: {source}._"]
    return "\n".join(lines)


def issue_cards(backlog: dict[str, Any]) -> list[tuple[str, str, str, list]]:
    """
    List the issues of the board: user stories first, then the NFAs.

    input arguments:
    - backlog: content of the backlog file
    dependencies:
    - story_title, story_body, quality_title, quality_body
    output arguments:
    Tuples of card ID, title, body and labels (list)
    """
    cards = [
        (
            story["id"],
            story_title(story),
            story_body(story),
            ["User Story", story.get("priority", "Must")]
            + (
                [f"Iteration {story['iteration']}"]
                if "iteration" in story
                else []
            ),
        )
        for story in sorted(backlog["stories"], key=lambda entry: entry["id"])
    ]
    cards += [
        (
            item["id"],
            quality_title(item),
            quality_body(item),
            ["NFA", item["priority"]],
        )
        for item in sorted(
            backlog.get("quality", []), key=lambda entry: entry["id"]
        )
    ]
    return cards


def _issue_url(output: str) -> str:
    """
    Extract the URL of a new issue from the output of gh issue create.

    input arguments:
    - output: output of the command (URL or dry-run placeholder)
    dependencies:
    - none
    output arguments:
    URL of the issue (str)
    """
    text = output.strip()
    if text.startswith("{"):
        return json.loads(text)["url"]
    return text.splitlines()[-1].strip()


def detect_repo(gh: GitHubCli) -> str:
    """
    Determine the GitHub repository of the current project folder.

    input arguments:
    - gh: GitHub CLI wrapper
    dependencies:
    - gh repo view
    output arguments:
    Repository as OWNER/NAME
    """
    output = gh.read(
        "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"
    )
    return output.strip() or "OWNER/REPOSITORY"


def ensure_labels(
    gh: GitHubCli, repo: str, labels: list[dict[str, str]]
) -> None:
    """
    Create or update the labels of the board.

    input arguments:
    - gh: GitHub CLI wrapper
    - repo: repository as OWNER/NAME
    - labels: labels from the backlog file
    dependencies:
    - gh label create
    output arguments:
    none
    """
    print("Labels")
    for label in labels:
        gh.change(
            "label",
            "create",
            label["name"],
            "--repo",
            repo,
            "--color",
            label["color"],
            "--description",
            label["description"],
            "--force",
        )
        print(f"  {label['name']}")


def ensure_issues(
    gh: GitHubCli, repo: str, cards: list[tuple[str, str, str, list]]
) -> dict[str, str]:
    """
    Create one issue per card unless it already exists.

    The issues are created in the order of the cards, so that in a new
    repository issue #12 belongs to US-12. An issue belongs to a card if
    its title begins with the card ID.

    input arguments:
    - gh: GitHub CLI wrapper
    - repo: repository as OWNER/NAME
    - cards: ID, title, body and labels per card (issue_cards)
    dependencies:
    - gh issue list, gh issue create
    output arguments:
    URL of the issue per card ID (dict)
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
        "number,title,url",
    )
    existing = {}
    for issue in _parse(output, []):
        card_id = issue["title"].split(":", 1)[0].strip()
        existing.setdefault(card_id, issue)
    urls = {}
    print("Issues")
    for card_id, title, body, labels in cards:
        if card_id in existing:
            issue = existing[card_id]
            urls[card_id] = issue["url"]
            print(f"  vorhanden: #{issue['number']} {issue['title']}")
            continue
        args = ["issue", "create", "--repo", repo, "--title", title]
        args += ["--body", body]
        for label in labels:
            args += ["--label", label]
        url = _issue_url(gh.change(*args))
        urls[card_id] = url
        print(f"  angelegt: {title} ({url})")
    return urls


def ensure_project(
    gh: GitHubCli, owner: str, config: dict[str, Any]
) -> tuple[str, str, str]:
    """
    Find the project by its title or create it.

    input arguments:
    - gh: GitHub CLI wrapper
    - owner: owner of the project, e.g. @me
    - config: project settings from the backlog file
    dependencies:
    - gh project list, gh project create
    output arguments:
    Tuple of project number, project ID and project URL
    """
    output = gh.read("project", "list", "--owner", owner, "--format", "json")
    for project in _entries(_parse(output, {}), "projects"):
        if project.get("title") == config["title"]:
            print(f"Projekt vorhanden: {project.get('url', '')}")
            return str(project["number"]), project["id"], project.get("url")
    output = gh.change(
        "project",
        "create",
        "--owner",
        owner,
        "--title",
        config["title"],
        "--format",
        "json",
    )
    project = _parse(output, {})
    print(f"Projekt angelegt: {project.get('url', '')}")
    return str(project["number"]), project["id"], project.get("url", "")


def _try_change(gh: GitHubCli, args: list[str], purpose: str) -> None:
    """
    Run a changing command whose failure does not stop the script.

    input arguments:
    - gh: GitHub CLI wrapper
    - args: arguments of the gh command
    - purpose: German description of the step for the message
    dependencies:
    - GitHubCli.change
    output arguments:
    none
    """
    try:
        gh.change(*args)
    except GhError as error:
        print(f"  Hinweis: {purpose} nicht möglich ({error}).")


def configure_project(
    gh: GitHubCli,
    owner: str,
    number: str,
    repo: str,
    config: dict[str, Any],
) -> None:
    """
    Set description, readme and visibility and link the repository.

    input arguments:
    - gh: GitHub CLI wrapper
    - owner: owner of the project
    - number: number of the project
    - repo: repository as OWNER/NAME
    - config: project settings from the backlog file
    dependencies:
    - gh project edit, gh project link
    output arguments:
    none
    """
    print("Projekteinstellungen")
    args = [
        "project",
        "edit",
        number,
        "--owner",
        owner,
        "--description",
        config["description"],
        "--readme",
        config["readme"],
    ]
    if config.get("public"):
        args += ["--visibility", "PUBLIC"]
    _try_change(gh, args, "Beschreibung und Sichtbarkeit setzen")
    # gh compares the owner literally, so "@me" does not match the
    # owner part of OWNER/NAME; the project belongs to the repo owner.
    repo_owner = repo.split("/", 1)[0]
    _try_change(
        gh,
        ["project", "link", number, "--owner", repo_owner, "--repo", repo],
        "Projekt mit dem Repository verknüpfen",
    )


def ensure_items(
    gh: GitHubCli,
    owner: str,
    number: str,
    backlog: dict[str, Any],
    issue_urls: dict[str, str],
) -> None:
    """
    Add stories, NFAs and work packages to the project in backlog order.

    input arguments:
    - gh: GitHub CLI wrapper
    - owner: owner of the project
    - number: number of the project
    - backlog: content of the backlog file
    - issue_urls: URL of the issue per card ID
    dependencies:
    - gh project item-list, gh project item-add, gh project item-create
    output arguments:
    none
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
    present_urls, present_titles = set(), set()
    for item in _entries(_parse(output, {}), "items"):
        content = item.get("content") or {}
        if content.get("url"):
            present_urls.add(content["url"])
        title = item.get("title") or content.get("title")
        if title:
            present_titles.add(title)
    packages = {
        package["key"]: package for package in backlog["work_packages"]
    }
    print("Karten im Board")
    for key in backlog["order"]:
        if key in packages:
            package = packages[key]
            if package["title"] in present_titles:
                print(f"  vorhanden: {package['title']}")
                continue
            gh.change(
                "project",
                "item-create",
                number,
                "--owner",
                owner,
                "--title",
                package["title"],
                "--body",
                package["body"],
                "--format",
                "json",
            )
        else:
            if issue_urls[key] in present_urls:
                print(f"  vorhanden: {key}")
                continue
            gh.change(
                "project",
                "item-add",
                number,
                "--owner",
                owner,
                "--url",
                issue_urls[key],
                "--format",
                "json",
            )
        print(f"  hinzugefügt: {key}")


def set_initial_status(
    gh: GitHubCli, owner: str, number: str, project_id: str
) -> str | None:
    """
    Put all cards without status into the first column of the board.

    Cards that already have a status keep it. The script is meant for the
    initial setup, so it should not run again after cards were sorted.

    input arguments:
    - gh: GitHub CLI wrapper
    - owner: owner of the project
    - number: number of the project
    - project_id: node ID of the project
    dependencies:
    - gh project field-list, gh project item-list, gh project item-edit
    output arguments:
    Name of the first status column, or None if not found
    """
    output = gh.read(
        "project", "field-list", number, "--owner", owner, "--format", "json"
    )
    fields = _entries(_parse(output, {}), "fields")
    status = next((f for f in fields if f.get("name") == STATUS_FIELD), None)
    if status is None or not status.get("options"):
        print("  Hinweis: Statusfeld nicht gefunden, Status im Board setzen.")
        return None
    option = status["options"][0]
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
    items = _entries(_parse(output, {}), "items")
    without_status = [item["id"] for item in items if not item.get("status")]
    print(f"Status „{option['name']}“ für {len(without_status)} Karten")
    for item_id in without_status:
        gh.change(
            "project",
            "item-edit",
            "--id",
            item_id,
            "--project-id",
            project_id,
            "--field-id",
            status["id"],
            "--single-select-option-id",
            option["id"],
        )
    return option["name"]


def print_next_steps(url: str, first_status: str | None) -> None:
    """
    Print the steps that have to be done in the browser.

    input arguments:
    - url: URL of the project
    - first_status: name of the first status column, if known
    dependencies:
    - none
    output arguments:
    none
    """
    first = first_status or "Todo"
    print()
    print(f"Fertig. Board: {url}")
    print("Noch im Browser einrichten:")
    print("  1. Ansicht auf Layout „Board“ umstellen.")
    print(f"  2. Spalten umbenennen: „{first}“ -> „Backlog“, „In Progress“")
    print("     -> „In Arbeit“, „Done“ -> „Fertig“; Spalte „Prüfung“ vor")
    print("     „Fertig“ ergänzen.")
    print("  3. Spalte „In Arbeit“: Menü ... -> Set limit -> 2.")


def main(argv: list[str] | None = None) -> int:
    """
    Create labels, issues and the project board.

    input arguments:
    - argv: command line arguments; sys.argv if None
    dependencies:
    - all functions of this module
    output arguments:
    Exit code (0 = success, 1 = error)
    """
    parser = argparse.ArgumentParser(
        description="Kanban-Board von PraxisRecall auf GitHub anlegen."
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="nur anzeigen, nichts ändern"
    )
    parser.add_argument("--repo", help="Repository als OWNER/NAME")
    parser.add_argument(
        "--owner", default=DEFAULT_OWNER, help="Besitzer des Projekts"
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY_SECONDS,
        help="Pause nach jeder Änderung in Sekunden",
    )
    args = parser.parse_args(argv)
    gh = GitHubCli(args.dry_run, args.delay)
    if not gh.installed and not args.dry_run:
        print("Die GitHub CLI fehlt: winget install --id GitHub.cli")
        return 1
    backlog = load_backlog(BACKLOG_FILE)
    try:
        repo = args.repo or detect_repo(gh)
        mode = " (Probelauf, es wird nichts geändert)" if args.dry_run else ""
        print(f"Repository: {repo}{mode}")
        ensure_labels(gh, repo, backlog["labels"])
        issue_urls = ensure_issues(gh, repo, issue_cards(backlog))
        number, project_id, url = ensure_project(
            gh, args.owner, backlog["project"]
        )
        configure_project(gh, args.owner, number, repo, backlog["project"])
        ensure_items(gh, args.owner, number, backlog, issue_urls)
        first_status = set_initial_status(gh, args.owner, number, project_id)
    except GhError as error:
        print(f"Abbruch: {error}")
        print("Anmeldung prüfen mit: gh auth status")
        print("Für Projekte nötig: gh auth refresh -s project")
        return 1
    print_next_steps(url, first_status)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
