# LangGraph workflow POC

This project uses LangGraph and LangChain to take a calculation change from a real GitHub issue to a draft pull request for human review. It operates on [`imolinuevo/lang-demo`](https://github.com/imolinuevo/lang-demo); separate application directories stand in for separate projects. Additional use cases can register their own workflows.

## Local setup and tests

Use Python 3.11 or newer on Linux x86-64 or ARM64. Running the application's isolated checks requires Landlock ABI 3 or newer (Linux 6.2 or later with Landlock enabled) and `libseccomp.so.2` (`libseccomp2` on Debian and Ubuntu).

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest
```

The automated suite uses fake GitHub and model services. It requires no credentials. Billing and shipping have standalone checks at `apps/billing` and `apps/shipping`.

## Connect to this GitHub repository

1. Make sure the `apps/` directories from this project are on the repository's default branch. Live runs read that branch from GitHub.
2. Register a GitHub App with **Webhook → Active** unchecked and install it on `imolinuevo/lang-demo` only. Grant **Contents**, **Issues**, and **Pull requests** read/write repository permissions. Generate a private key and store it outside this checkout.
3. In the repository, create `ready-for-development`, `use-case:calculation-change`, and `needs-human-review` if they do not already exist.
4. Set these environment variables in the shell that will run the CLI:

| Variable | Value |
| --- | --- |
| `GITHUB_APP_ID` | The numeric App ID from the GitHub App settings. |
| `GITHUB_INSTALLATION_ID` | The numeric ID in the App installation settings URL. |
| `GITHUB_APP_PRIVATE_KEY_FILE` | Path to the App's private key file. |
| `OPENAI_API_KEY` | API key for the model provider. |
| `LANG_DEMO_MODEL` | An OpenAI model that supports structured outputs, such as `gpt-4.1-mini`. |

Checkpoints are stored in `~/.lang-demo/runs.sqlite3` by default. To choose another local directory, set `LANG_DEMO_STATE_DIR`. Use the same directory to resume a run. Live runs send the issue, relevant application files, and review evidence to the configured model.

## Run the demo

1. A human analyst prepares a real issue and applies `use-case:calculation-change` and `ready-for-development`.
2. A local operator runs `python -m lang_demo run --issue 42`, substituting the real issue number. The CLI is the trigger; the POC needs no public endpoint or webhook.
3. The workflow plans the change, updates the affected applications and tests, and opens one draft PR. The analyst agent reviews the diff and check results.
4. On approval, the issue receives the draft PR link, changelog, and check results. If the initial implementation and three revisions are all rejected, the issue is marked `needs-human-review` with the unresolved findings. Revisions update the original draft PR in both cases.

For a demo issue, ask for the shipping rate to change from `1.25` to `1.50` per started kilogram while the `4.00` base fee stays the same. Include examples such as `1.00 kg → 5.50` and `1.01 kg → 7.00`. Keep the issue open for the human review, validation, and merge steps.

## Documentation

- [Repository instructions](AGENTS.md)
- [Architecture and test strategy](docs/architecture.md)
- [Calculation change use case](docs/use-cases/calculation-change.md)
- [Original workflow requirements](docs/requirements-workflow.txt)
