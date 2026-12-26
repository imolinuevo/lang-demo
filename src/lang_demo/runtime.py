import fcntl
import json
import sqlite3
from collections.abc import Callable
from contextlib import closing, contextmanager
from dataclasses import dataclass

from langgraph.checkpoint.sqlite import SqliteSaver

from .errors import WorkflowError
from .github import REPOSITORY

READY = "ready-for-development"
USE_CASE_PREFIX = "use-case:"


@dataclass(frozen=True)
class UseCase:
    version: int
    validate_input: Callable
    build_graph: Callable


def approved_issue(issue, registry):
    labels = {label["name"] for label in issue["labels"]}
    if "pull_request" in issue or issue["state"] != "open" or READY not in labels:
        raise WorkflowError(f"#{issue['number']} must be an open issue labeled {READY}.")
    selected = [label.removeprefix(USE_CASE_PREFIX) for label in labels if label.startswith(USE_CASE_PREFIX)]
    if len(selected) != 1 or selected[0] not in registry:
        supported = ", ".join(sorted(registry))
        raise WorkflowError(f"Apply exactly one recognized {USE_CASE_PREFIX}* label. Supported: {supported}.")
    return {
        "number": issue["number"], "title": issue["title"],
        "body": issue["body"] or "", "use_case": selected[0],
    }


@contextmanager
def single_worker(database):
    database.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with database.with_suffix(database.suffix + ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise WorkflowError("Another local workflow is running. Try again when it finishes.") from error
        yield


def run_issue(number, github, registry, database):
    with single_worker(database), closing(sqlite3.connect(database, check_same_thread=False)) as connection:
        connection.execute("""CREATE TABLE IF NOT EXISTS issue_runs (
            thread TEXT PRIMARY KEY, version INTEGER NOT NULL, snapshot TEXT NOT NULL
        )""")
        thread = f"{REPOSITORY}#{number}"
        record = connection.execute("SELECT version, snapshot FROM issue_runs WHERE thread = ?", (thread,)).fetchone()
        if record:
            version, stored_snapshot = record
            snapshot = json.loads(stored_snapshot)
            use_case = registry.get(snapshot["use_case"])
            if use_case is None or use_case.version != version:
                raise WorkflowError("This run uses an unavailable graph version. Human review is required.")
        else:
            snapshot = approved_issue(github.issue(number), registry)
            use_case = registry[snapshot["use_case"]]
            use_case.validate_input(snapshot)
            with connection:
                connection.execute("INSERT INTO issue_runs VALUES (?, ?, ?)", (thread, use_case.version, json.dumps(snapshot)))

        def verify_scope():
            current = approved_issue(github.issue(number), registry)
            if current != snapshot:
                raise WorkflowError(f"The approved scope of #{number} changed. Restore it or hand the run back to the analyst.")

        graph = use_case.build_graph(SqliteSaver(connection), verify_scope)
        config = {"configurable": {"thread_id": thread}, "recursion_limit": 50}
        checkpoint = graph.get_state(config)
        if checkpoint.values.get("outcome") and not checkpoint.next:
            return checkpoint.values
        verify_scope()
        return graph.invoke(None if checkpoint.next else {"issue": snapshot}, config, durability="sync")
