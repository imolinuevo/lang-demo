# Calculation change

- **Use-case ID:** `calculation-change`
- **Trigger:** An operator runs the local CLI for an open issue in `imolinuevo/lang-demo` with the labels `use-case:calculation-change` and `ready-for-development`.

This use case implements [the calculation workflow requirements](../requirements-workflow.txt) using a local development signal. The business team creates the issue and assigns a human analyst. The analyst corrects the description, clarifies the expected calculation, and applies the readiness label.

The [water-service billing example](../../README.md#example-business-water-service-provider) gives the workflow a starting calculation to change. The workflow edits and tests Python files under `apps/billing/`. The sample CSV is for local demos; workflow checks use Python fixtures.

Graph version 2 fixes the scope to water billing and removes application selection from the saved plan. Existing version 1 runs report a graph-version mismatch and require human review. The trigger labels are unchanged.

## Graph

```mermaid
flowchart TD
    Start([Local CLI starts the use case]) --> Plan[Analyst plans the change]
    Plan -->|Requirements unclear or outside billing scope| Human[Mark as needing human review]
    Plan -->|Plan ready| Develop[Developer edits, tests, and updates draft PR]
    Develop --> Review[Analyst reviews the diff and check results]
    Review -->|Approved| Publish[Post PR link, changelog, and check results]
    Review -->|Changes requested and revisions remain| Develop
    Review -->|Changes requested and limit reached| Human
```

1. **Plan.** The analyst agent extracts acceptance criteria for the water billing change. The plan states the expected calculation and examples or edge cases relevant to the issue. If the request is ambiguous or outside the billing scope, the workflow explains why and requests human review.
2. **Develop.** The developer agent changes the billing app in an isolated working copy, adds or updates regression tests, and runs `unittest` for `apps/billing/`. The runtime publishes one issue branch and one draft PR for the change. Subsequent revisions update the same PR. The developer returns the PR reference, proposed changelog, and actual check results for review.
3. **Review.** The analyst review step compares the actual diff and tests with the acceptance criteria. Approval requires suitable regression coverage and passing required checks for the reviewed commit. Missing, skipped, or failed required checks block approval. On rejection, the analyst records specific findings and returns them to the developer if revisions remain.
4. **Publish the outcome.** On approval, post the draft PR link, changelog, and check results on the issue. If review rejects the final allowed revision, apply `needs-human-review` and post unresolved findings, check results, and the draft PR link if one exists. An unclear initial request uses the same human review handoff without creating a PR.

The retry budget is **one initial implementation plus at most three revisions**. A revision is a developer pass requested by the analyst after reviewing the previous pass. Retrying interrupted work or a failed external operation is not a new revision. Persist the acceptance criteria, revision count, PR reference, reviewed commit, check results, and review findings in the use-case state.

## Human handoff

The agent’s approval means the work is ready for human review. The human analyst and human developer review it together. The human developer validates the code, runs the full project tests in the relevant environments, and merges the PR. The human analyst closes the issue and tells the business team the deployment date. DevOps deploys and confirms availability to the business team.

## Verification scenarios

- **Approved on first review:** A clear water billing issue adds a calculation regression test and receives a PR link, changelog, and passing results.
- **Revision succeeds:** Review identifies a mismatch or a failed check, provides feedback, and the next pass updates the original PR. Approval uses check results from the revised commit.
- **Revision limit reached:** The initial pass and all three revisions are rejected. The issue is marked `needs-human-review`, the unresolved findings are posted, and no further developer pass starts.
- **Needs clarification:** The calculation is unclear or the request is outside the billing scope. The issue is marked `needs-human-review` with the reason and no branch or PR is created.
