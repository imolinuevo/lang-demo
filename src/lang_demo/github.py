import base64
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import httpx
import jwt

from .errors import WorkflowError

REPOSITORY = "imolinuevo/lang-demo"
OWNER, REPO_NAME = REPOSITORY.split("/")
API = f"/repos/{REPOSITORY}"
BOT = {"name": "lang-demo-poc", "email": "lang-demo-poc@users.noreply.github.com"}


class GitHub:
    def __init__(self, client: httpx.Client, app_id: str, installation_id: str, private_key: bytes):
        self.client = client
        self.app_id = app_id
        self.installation_id = installation_id
        self.private_key = private_key
        self.token = ""
        self.token_expires = datetime.min.replace(tzinfo=timezone.utc)

    def _request(self, method, path, *, bearer, body=None, params=None, missing_ok=False):
        try:
            response = self.client.request(
                method, path, json=body, params=params,
                headers={"Authorization": f"Bearer {bearer}"},
            )
        except httpx.RequestError as error:
            raise WorkflowError(f"GitHub request failed ({type(error).__name__}). Retry the same command.") from error
        if missing_ok and response.status_code == 404:
            return None
        if not response.is_success:
            raise WorkflowError(f"GitHub returned HTTP {response.status_code} for {method} {path}.")
        return response.json() if response.content else None

    def _call(self, method, path, **kwargs):
        if datetime.now(timezone.utc) + timedelta(minutes=2) >= self.token_expires:
            now = int(time.time())
            try:
                app_token = jwt.encode(
                    {"iat": now - 30, "exp": now + 540, "iss": self.app_id},
                    self.private_key, algorithm="RS256",
                )
            except (jwt.PyJWTError, ValueError) as error:
                raise WorkflowError("Could not sign a GitHub App token. Check the private key.") from error
            installation = self._request(
                "POST", f"/app/installations/{self.installation_id}/access_tokens",
                bearer=app_token, body={"repositories": [REPO_NAME]},
            )
            self.token = installation["token"]
            self.token_expires = datetime.fromisoformat(installation["expires_at"])
        return self._request(method, API + path, bearer=self.token, **kwargs)

    def _pages(self, path, **params):
        for page in range(1, 101):
            items = self._call("GET", path, params={**params, "page": page, "per_page": 100})
            yield from items
            if len(items) < 100:
                return
        raise WorkflowError("Too many GitHub results to reconcile safely.")

    def issue(self, number):
        return self._call("GET", f"/issues/{number}")

    def default_branch(self):
        return self._call("GET", "")["default_branch"]

    def branch_head(self, branch):
        ref = self._call("GET", f"/git/ref/heads/{quote(branch, safe='/')}", missing_ok=True)
        return ref["object"]["sha"] if ref else None

    def commit_tree(self, sha):
        return self._call("GET", f"/git/commits/{sha}")["tree"]["sha"]

    def tree(self, sha):
        result = self._call("GET", f"/git/trees/{sha}", params={"recursive": "1"})
        if result["truncated"]:
            raise WorkflowError("The GitHub tree was truncated; cannot prepare a complete working copy.")
        return {item["path"]: item for item in result["tree"]}

    def blob_text(self, sha):
        blob = self._call("GET", f"/git/blobs/{sha}")
        try:
            return base64.b64decode(blob["content"]).decode("utf-8")
        except (ValueError, UnicodeError) as error:
            raise WorkflowError("An application file is not UTF-8 text.") from error

    def create_commit(self, parent, tree, edits, modes, message, timestamp):
        # An identical request creates the same Git objects after a retry.
        new_tree = self._call("POST", "/git/trees", body={
            "base_tree": tree,
            "tree": [
                {"path": path, "mode": modes.get(path, "100644"), "type": "blob", "content": text}
                for path, text in sorted(edits.items())
            ],
        })
        identity = {**BOT, "date": timestamp}
        return self._call("POST", "/git/commits", body={
            "message": message, "tree": new_tree["sha"], "parents": [parent],
            "author": identity, "committer": identity,
        })["sha"]

    def advance_branch(self, branch, previous, commit):
        current = self.branch_head(branch)
        if current == commit:
            return
        if current != previous:
            raise WorkflowError(f"Branch {branch} changed unexpectedly. Human review is required.")
        if current is None:
            self._call("POST", "/git/refs", body={"ref": f"refs/heads/{branch}", "sha": commit})
        else:
            self._call("PATCH", f"/git/refs/heads/{quote(branch, safe='/')}", body={
                "sha": commit, "force": False,
            })

    def _pull_request(self, branch):
        pulls = self._pages("/pulls", head=f"{OWNER}:{branch}", state="all")
        matching = [pull for pull in pulls if pull["head"]["ref"] == branch
                    and (pull["head"]["repo"] or {}).get("full_name", "").casefold() == REPOSITORY.casefold()]
        if len(matching) > 1:
            raise WorkflowError(f"Multiple pull requests use {branch}. Human review is required.")
        return matching[0] if matching else None

    def check_draft(self, branch, base, commit, *, required=True):
        pull = self._pull_request(branch)
        if not pull and not required:
            return None
        if (not pull or pull["state"] != "open" or not pull["draft"]
                or pull["base"]["ref"] != base or pull["head"]["sha"] != commit):
            raise WorkflowError(f"Draft PR for {branch} is missing or changed. Human review is required.")
        return pull

    def ensure_draft(self, issue, branch, base, commit):
        pull = self.check_draft(branch, base, commit, required=False)
        if pull is None:
            pull = self._call("POST", "/pulls", body={
                "title": f"Calculation change for #{issue}", "head": branch,
                "base": base, "draft": True,
                "body": f"Work for #{issue}. Human validation and merge are required.",
            })
        return {"number": pull["number"], "url": pull["html_url"]}

    def handoff(self, issue, marker, body, *, needs_review):
        comments = self._pages(f"/issues/{issue}/comments")
        authored = [comment for comment in comments if comment["body"].startswith(marker + "\n")
                    and str((comment.get("performed_via_github_app") or {}).get("id")) == self.app_id]
        if len(authored) > 1:
            raise WorkflowError("Multiple workflow comments found; human review is required.")
        message = f"{marker}\n{body}"
        if not authored:
            self._call("POST", f"/issues/{issue}/comments", body={"body": message})
        elif authored[0]["body"] != message:
            self._call("PATCH", f"/issues/comments/{authored[0]['id']}", body={"body": message})
        if needs_review:
            self._call("POST", f"/issues/{issue}/labels", body={"labels": ["needs-human-review"]})
