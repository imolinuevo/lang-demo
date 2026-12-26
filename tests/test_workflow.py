from pathlib import Path
from typing import TypedDict

import pytest
from langgraph.graph import END, START, StateGraph

from lang_demo.errors import WorkflowError
from lang_demo.runtime import UseCase, run_issue
from lang_demo.use_cases.calculation import IDENTIFIER, Implementation, Plan, Review, use_case

ROOT = Path(__file__).resolve().parents[1]
BRANCH = "lang-demo/issue-42"


class FakeGitHub:
    def __init__(self):
        self.labels = ["ready-for-development", f"use-case:{IDENTIFIER}"]
        self.body = "Change the billing rounding and add a regression test."
        self.branches = {"main": "base"}
        self.commits = {"base": {path.relative_to(ROOT).as_posix(): path.read_text()
                                 for path in (ROOT / "apps").glob("*/*.py")}}
        self.pr = None
        self.comments = {}
        self.fail_after_draft = False
        self.fail_after_comment = False
        self.development_commits = []

    def issue(self, number):
        return {"number": number, "title": "Change billing", "state": "open",
                "body": self.body, "labels": [{"name": label} for label in self.labels]}

    def default_branch(self):
        return "main"

    def branch_head(self, branch):
        return self.branches.get(branch)

    def commit_tree(self, sha):
        return sha

    def tree(self, sha):
        return {path: {"type": "blob", "mode": "100644", "sha": (sha, path)} for path in self.commits[sha]}

    def blob_text(self, sha):
        return self.commits[sha[0]][sha[1]]

    def create_commit(self, parent, tree, edits, modes, message, timestamp):
        sha = f"commit-{len(self.commits)}"
        self.commits[sha] = self.commits[parent] | edits
        self.development_commits.append(sha)
        return sha

    def advance_branch(self, branch, previous, commit):
        assert self.branches.get(branch) in (previous, commit)
        self.branches[branch] = commit

    def check_draft(self, branch, base, commit):
        assert self.pr is not None and self.branches[branch] == commit

    def ensure_draft(self, issue, branch, base, commit):
        if self.pr is None:
            self.pr = {"number": 123, "url": "https://github.test/pull/123"}
        if self.fail_after_draft:
            self.fail_after_draft = False
            raise WorkflowError("Lost the response after creating the PR")
        return self.pr

    def handoff(self, issue, marker, body, *, needs_review):
        self.comments[marker] = body
        if self.fail_after_comment:
            self.fail_after_comment = False
            raise WorkflowError("Lost the response after creating the comment")
        if needs_review:
            self.labels.append("needs-human-review")


class ScriptedModel:
    def __init__(self, replies):
        self.replies = iter(replies)

    def with_structured_output(self, schema, *, method):
        self.schema = schema
        assert method == "json_schema"
        return self

    def invoke(self, messages):
        reply = next(self.replies)
        assert isinstance(reply, self.schema)
        assert messages[0][0] == "system"
        return reply


def plan():
    return Plan(criteria=["Document and test the requested calculation"], clarification="")


def implementation(pass_number=1, *, failing=False):
    path = "apps/billing/test_billing.py"
    expectation = (
        'self.assertEqual(water_bill_total(Decimal("15"), Decimal("0.1"), Decimal("2.35")), Decimal("15.24"))'
    )
    assertion = "self.assertEqual(1, 2)" if failing else expectation
    extra = f"\n    def test_regression_pass_{pass_number}(self):\n        {assertion}\n"
    return Implementation(
        edits=[{"path": path, "content": (ROOT / path).read_text() + extra}],
        changelog="Adjusted calculation and added coverage.",
    )


APPROVE = Review(approved=True, findings="Looks good")
REJECT = Review(approved=False, findings="Add coverage for the boundary case")


def run(github, model, db):
    return run_issue(42, github, {IDENTIFIER: use_case(github, lambda: model)}, db)


def test_billing_approval_and_repeat(tmp_path):
    github = FakeGitHub()
    model = ScriptedModel([plan(), implementation(), APPROVE])
    db = tmp_path / "runs.sqlite3"
    result = run(github, model, db)
    assert result["outcome"] == "ready-for-human-validation"
    [check] = result["checks"]
    assert check["command"] == "python -m unittest discover -s apps/billing -v"
    assert check["passed"]
    assert "Draft PR: [#123](https://github.test/pull/123)" in next(iter(github.comments.values()))
    github.labels.clear()  # A completed run does not reopen work.
    assert run(github, model, db)["pr"] == github.pr
    assert len(github.development_commits) == len(github.comments) == 1


def test_failed_checks_require_revision_even_if_model_approves(tmp_path):
    github = FakeGitHub()
    model = ScriptedModel([plan(), implementation(failing=True), APPROVE, implementation(2), APPROVE])
    result = run(github, model, tmp_path / "runs.sqlite3")
    assert result["outcome"] == "ready-for-human-validation"
    assert result["revision"] == 1
    assert result["pr"]["number"] == 123
    assert github.branches[BRANCH] == github.development_commits[-1]


def test_exhausts_three_revisions(tmp_path):
    github = FakeGitHub()
    replies = [plan()]
    for number in range(1, 5):
        replies.extend([implementation(number), REJECT])
    result = run(github, ScriptedModel(replies), tmp_path / "runs.sqlite3")
    assert result["revision"] == 3
    assert result["outcome"] == "needs-human-review"
    assert len(github.development_commits) == 4
    assert "needs-human-review" in github.labels
    assert REJECT.findings in next(iter(github.comments.values()))


def test_recovers_after_remote_writes_and_pauses_on_changed_scope(tmp_path):
    github = FakeGitHub()
    db = tmp_path / "runs.sqlite3"
    github.fail_after_draft = True
    with pytest.raises(WorkflowError, match="creating the PR"):
        run(github, ScriptedModel([plan(), implementation()]), db)
    original = github.body
    github.body = "Changed approved description"
    with pytest.raises(WorkflowError, match="scope"):
        run(github, ScriptedModel([]), db)
    github.body = original
    github.fail_after_comment = True
    with pytest.raises(WorkflowError, match="creating the comment"):
        run(github, ScriptedModel([APPROVE]), db)
    result = run(github, ScriptedModel([]), db)
    assert result["revision"] == 0
    assert result["outcome"] == "ready-for-human-validation"
    assert len(github.development_commits) == len(github.comments) == 1


def test_clarification_does_not_create_a_branch(tmp_path):
    github = FakeGitHub()
    github.body = ""
    result = run(github, ScriptedModel([]), tmp_path / "runs.sqlite3")
    assert result["outcome"] == "needs-human-review"
    assert BRANCH not in github.branches
    assert github.pr is None


def test_path_traversal_cannot_publish_changes(tmp_path):
    github = FakeGitHub()
    bad_edit = Implementation(edits=[{"path": "apps/billing/../../src/lang_demo/runtime.py", "content": "bad"}], changelog="")
    result = run(github, ScriptedModel([plan(), *([bad_edit] * 4)]), tmp_path / "runs.sqlite3")
    assert result["outcome"] == "needs-human-review"
    assert not github.development_commits


def test_dispatches_only_one_recognized_use_case(tmp_path):
    class State(TypedDict, total=False):
        issue: dict
        outcome: str

    def build(saver, verify):
        graph = StateGraph(State)
        graph.add_node("finish", lambda state: {"outcome": state["issue"]["use_case"]})
        graph.add_edge(START, "finish")
        graph.add_edge("finish", END)
        return graph.compile(checkpointer=saver)

    github = FakeGitHub()
    registry = {IDENTIFIER: use_case(github, lambda: None), "other": UseCase(1, lambda issue: None, build)}
    db = tmp_path / "runs.sqlite3"
    github.labels.append("use-case:other")
    with pytest.raises(WorkflowError, match="exactly one"):
        run_issue(42, github, registry, db)
    github.labels.remove(f"use-case:{IDENTIFIER}")
    assert run_issue(42, github, registry, db)["outcome"] == "other"
