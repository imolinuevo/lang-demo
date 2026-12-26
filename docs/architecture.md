# POC architecture

## Scope and responsibilities

The POC is a local Python process. A manual CLI command stands in for the development signal in [the workflow requirements](requirements-workflow.txt). The issue, branch, draft PR, and issue updates in live runs are all real and belong to `imolinuevo/lang-demo`.

| Component | Responsibility |
| --- | --- |
| **CLI and shared runtime** | Fetch the issue, validate readiness, select a use case, and start or resume its run. The orchestration role is deterministic. |
| **Use-case registry** | Map each stable use-case ID to a graph version, input validation, and a graph factory. |
| **LangGraph** | Execute the selected graph, persist its progress, and route decisions such as approval, revision, and human review. |
| **LangChain** | Provide model calls, structured outputs, and the tool interfaces each use case needs. |
| **Shared services** | Provide GitHub operations, isolated working copies, test execution, and SQLite checkpointing. |

Each use case owns its graph, state schema, prompts, tools, and outcomes. To add one, define its graph and input contract, register its ID, and document its trigger and handoff. The registry and shared services should work without changes to existing graphs. The first graph is [calculation change](use-cases/calculation-change.md).

No custom skills or MCP servers are required for the POC. A future use case can declare an MCP-backed tool where useful; its graph should receive the tool through the same dependency boundary used for test fakes.

## Local entry point

Run `python -m lang_demo run --issue 42`. The CLI runs the following steps:

1. Fetch issue `#42` from the configured repository, which is fixed to `imolinuevo/lang-demo` for this POC.
2. Require an open issue with `ready-for-development` and exactly one recognized `use-case:*` label. Missing readiness, missing or ambiguous use-case labels, and unknown IDs produce a clear local error without creating a run or changing GitHub state.
3. Check for an existing run and load its checkpoint, or record the approved issue snapshot and start a new run. The use case validates its own input after routing.

The runtime does not listen for inbound traffic. There is no webhook, HTTP listener, or tunnel. An operator runs the command after the human analyst marks the issue ready.

## Persistence and recovery

- Use a local SQLite database and one worker. Record the repository and issue number, use-case ID, graph version, and approved issue snapshot. The use-case graph persists its own state under that run’s checkpoint. Prevent concurrent runs for the same issue.
- Re-running the command resumes an incomplete run. For a completed run it reports the outcome without creating another branch, PR, or handoff comment. When a stored graph version cannot be resumed, stop and report a version mismatch rather than loading the checkpoint with an incompatible graph.
- Recheck the open status, readiness and use-case labels, and approved issue contents on resume and before publishing changes. If the human analyst changed the approved scope or removed readiness, pause the run and surface the reason. The command can resume when the original scope and readiness are restored. If the requirements changed, hand the existing work back to the human analyst; the POC does not automatically start a new run for the revised scope.
- Checkpointing does not make GitHub writes atomic. Reconcile remote state on retry: use a stable issue branch, find its existing PR, and identify the workflow’s handoff comment so it can be updated instead of duplicated. If the branch has advanced unexpectedly, stop for human review instead of overwriting someone else’s commits.
- Technical retries, including model timeouts and GitHub errors, do not consume a review revision. If a technical failure prevents progress, report it separately from an analyst rejection and retain the checkpoint for recovery.

## GitHub and workspace boundaries

The live runtime authenticates as a GitHub App installed only on `imolinuevo/lang-demo`. Register it with webhooks disabled. Configure the app ID, installation ID, and a reference to a private key stored outside the repository. The runtime uses short-lived installation tokens. The app needs repository contents access to push an issue branch, pull request access to open and update a draft PR, and issues access to read issues, comment, and apply workflow labels. Grant write access for those operations and keep the default branch protected.

The runtime retrieves the selected application files from GitHub by commit and tests proposed edits in a temporary working copy. The calculation use case supports regular Python files under `apps/billing/` and `apps/shipping/`. The apps are independent; there is no shared application code in the POC. The runtime validates paths before publishing and uses GitHub's Git data API to create commits and move the issue branch forward.

The test runner uses Landlock and seccomp to run `unittest` with read-only access to the working copy and Python runtime, no network access, and a minimal environment. If isolation cannot be initialized, the check stops with an operational error. The model can propose file content and review it; it does not get GitHub credentials or command access.

## Test strategy

Use `pytest` for tests of the runtime, services, and use-case graphs. The suite executes the real graph with scripted model responses and fake GitHub operations, and uses a temporary SQLite database for checkpoint tests. A mock HTTP transport exercises the GitHub client.

| Test area | Coverage |
| --- | --- |
| Intake and registry | Valid labels select the right use case. Invalid labels have no side effects. A second test graph can register and run without changing the first graph. |
| GitHub and workspace boundaries | A run stays in the configured repository. Out-of-scope changes are rejected before publishing. Check results reflect the actual test process outcome. |
| Persistence and recovery | A process restart resumes the persisted run. Retrying after a successful remote write but before a checkpoint does not duplicate the PR or comment. Changed scope pauses execution. A technical retry does not spend a revision. |
| Live smoke test | Run the local CLI explicitly against a prepared issue in this repository. Confirm the real draft PR, issue update, and behavior when the command is repeated. Keep this outside the default test suite. |

Use-case-specific paths are documented with each graph. The developer agent runs application checks on its proposed changes; the human developer separately runs the full suite in the relevant environments before merge.
