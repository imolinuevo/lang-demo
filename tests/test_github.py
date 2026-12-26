import json

import httpx
import pytest

from lang_demo.errors import WorkflowError
from lang_demo.github import API, GitHub


def test_reconciles_existing_draft_and_bot_comment(monkeypatch):
    branch = "lang-demo/issue-42"
    marker = "<!-- lang-demo:calculation-change:42 -->"
    requests = []
    monkeypatch.setattr("lang_demo.github.jwt.encode", lambda *args, **kwargs: "app-jwt")

    def handle(request):
        requests.append((request.method, request.url.path))
        if request.url.path == "/app/installations/11/access_tokens":
            assert request.headers["Authorization"] == "Bearer app-jwt"
            assert json.loads(request.content) == {"repositories": ["lang-demo"]}
            return httpx.Response(201, json={"token": "token", "expires_at": "2099-01-01T00:00:00Z"})
        assert request.headers["Authorization"] == "Bearer token"
        assert request.url.path.startswith(API + "/")
        if request.url.path.endswith("/git/ref/heads/" + branch):
            return httpx.Response(200, json={"object": {"sha": "commit"}})
        if request.url.path.endswith("/pulls"):
            assert request.method == "GET"
            assert request.url.params["head"] == f"imolinuevo:{branch}"
            return httpx.Response(200, json=[{
                "number": 123, "html_url": "https://github.test/pull/123", "state": "open", "draft": True,
                "base": {"ref": "main"}, "head": {"ref": branch, "sha": "commit",
                                                  "repo": {"full_name": "imolinuevo/lang-demo"}},
            }])
        if request.url.path.endswith("/issues/42/comments"):
            assert request.method == "GET"
            return httpx.Response(200, json=[
                {"id": 1, "body": f"{marker}\nNeeds review", "performed_via_github_app": None},
                {"id": 2, "body": f"{marker}\nNeeds review", "performed_via_github_app": {"id": 10}},
            ])
        assert request.url.path.endswith("/issues/42/labels")
        assert request.method == "POST"
        assert json.loads(request.content) == {"labels": ["needs-human-review"]}
        return httpx.Response(200, json=[])

    with httpx.Client(base_url="https://api.github.test", transport=httpx.MockTransport(handle)) as client:
        github = GitHub(client, "10", "11", b"private key")
        github.advance_branch(branch, None, "commit")
        assert github.ensure_draft(42, branch, "main", "commit")["number"] == 123
        github.handoff(42, marker, "Needs review", needs_review=True)
        with pytest.raises(WorkflowError, match="changed unexpectedly"):
            github.advance_branch(branch, "old", "new")
    assert [path for method, path in requests if method != "GET"] == [
        "/app/installations/11/access_tokens", API + "/issues/42/labels",
    ]
