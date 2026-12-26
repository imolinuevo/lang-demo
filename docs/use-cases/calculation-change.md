# Calculation change

- **Use-case ID:** `calculation-change`
- **Trigger:** An operator runs the local CLI for an open issue in `imolinuevo/lang-demo` with the labels `use-case:calculation-change` and `ready-for-development`.

This use case implements [the calculation workflow requirements](../requirements-workflow.txt) using a local development signal. The business team creates the issue and assigns a human analyst. The analyst corrects the description, clarifies the expected calculation, and applies the readiness label.

## Graph

```mermaid
flowchart TD
    Start([Local CLI starts the use case]) --> Plan[Analyst plans the change]
    Plan -->|Requirements or app ownership unclear| Human[Mark as needing human review]
    Plan -->|Plan ready| Develop[Developer edits, tests, and updates draft PR]
    Develop --> Review[Analyst reviews the diff and check results]
    Review -->|Approved| Publish[Post PR link, changelog, and check results]
    Review -->|Changes requested and revisions remain| Develop
    Review -->|Changes requested and limit reached| Human
```

1. **Plan.** The analyst agent extracts acceptance criteria and identifies the application directories affected. The plan states the expected calculation and examples or edge cases relevant to the issue. If the request is ambiguous or the affected application cannot be identified, the workflow explains what needs clarification and requests human review.
2. **Develop.** The developer agent changes the planned applications in an isolated working copy, adds or updates regression tests, and runs `unittest` for each selected directory. The runtime publishes one issue branch and one draft PR for the change. Subsequent revisions update the same PR. The developer returns the PR reference, proposed changelog, and actual check results for review.
3. **Review.** The analyst review step compares the actual diff and tests with the acceptance criteria. Approval requires suitable regression coverage and passing required checks for the reviewed commit. Missing, skipped, or failed required checks block approval. On rejection, the analyst records specific findings and returns them to the developer if revisions remain.
4. **Publish the outcome.** On approval, post the draft PR link, changelog, and check results on the issue. If review rejects the final allowed revision, apply `needs-human-review` and post unresolved findings, check results, and the draft PR link if one exists. An unclear initial request uses the same human review handoff without creating a PR.

The retry budget is **one initial implementation plus at most three revisions**. A revision is a developer pass requested by the analyst after reviewing the previous pass. Retrying interrupted work or a failed external operation is not a new revision. Persist the acceptance criteria, selected applications, revision count, PR reference, reviewed commit, check results, and review findings in the use-case state.

## Human handoff

The agent’s approval means the work is ready for human review. The human analyst and human developer review it together. The human developer validates the code, runs the full project tests in the relevant environments, and merges the PR. The human analyst closes the issue and tells the business team the deployment date. DevOps deploys and confirms availability to the business team.

## Verification scenarios

- **Approved on first review:** A clear issue targets one application, the change adds a calculation regression test, and the issue receives a PR link, changelog, and passing results.
- **Several applications:** A single change affects multiple application directories. One draft PR contains the changes, and checks run for each affected application.
- **Revision succeeds:** Review identifies a mismatch or a failed check, provides feedback, and the next pass updates the original PR. Approval uses check results from the revised commit.
- **Revision limit reached:** The initial pass and all three revisions are rejected. The issue is marked `needs-human-review`, the unresolved findings are posted, and no further developer pass starts.
- **Needs clarification:** The calculation or affected application is unclear. The issue is marked `needs-human-review` with a specific question and no branch or PR is created.
