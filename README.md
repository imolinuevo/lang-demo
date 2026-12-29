# LangGraph workflow POC

This project uses LangGraph and LangChain to take a water billing calculation change from a real GitHub issue to a draft pull request for human review. It operates on [`imolinuevo/lang-demo`](https://github.com/imolinuevo/lang-demo). Additional use cases can register their own workflows.

## Example business: Water service provider

The provider bills each client once per month. The [billing app](apps/billing/billing.py) calculates the charge for each period:

**Total = fixed service charge + water used × rate per cubic meter + wastewater fee + other fees.**

Water use is measured in cubic meters (`m³`). Rates and fees are in USD. A `0.00` fee means it does not apply. The service charge still applies when usage is zero. The app rounds the final total to the nearest cent, with half-cents rounded up.

The [sample CSV](apps/billing/sample_water_bills.csv) contains 200 fictional billing records: 50 clients across four monthly periods from January through April 2026. Each row contains a client ID, inclusive period start and end dates, measured water usage, the fixed charge, the per-unit rate, and both fees. Calculate a charge for every client and period with:

```bash
python apps/billing/billing.py apps/billing/sample_water_bills.csv
```

The output is a CSV with the client ID, period dates, and `total_usd`. For example, client `C001` in January used 10.5 m³ and owes `15.00 + 10.5 × 2.40 + 8.00 + 0.00 = 48.20 USD`.

## Local setup and tests

Use Python 3.11 or newer on Linux x86-64 or ARM64. Running the application's isolated checks requires Landlock ABI 3 or newer (Linux 6.2 or later with Landlock enabled) and `libseccomp.so.2` (`libseccomp2` on Debian and Ubuntu).

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest
```

The automated suite uses fake GitHub and model services. It requires no credentials. Run standalone billing checks with `python -m unittest discover -s apps/billing -v`.

## Connect to this GitHub repository

1. Make sure `apps/billing/` is on the repository's default branch. Live runs read that branch from GitHub.
2. Register a GitHub App with **Webhook → Active** unchecked and install it on `imolinuevo/lang-demo` only. Grant **Contents**, **Issues**, and **Pull requests** read/write repository permissions. Generate a private key and store it outside this checkout.
3. In the repository, create `ready-for-development`, `use-case:calculation-change`, and `needs-human-review` if they do not already exist.
4. Add the credentials and model settings to the ignored `.env` file in the repository root. The CLI loads this file automatically; shell environment variables take precedence. The repository includes a `.env.example` template.

| Variable | Value |
| --- | --- |
| `GITHUB_APP_ID` | The numeric App ID from the GitHub App settings. |
| `GITHUB_INSTALLATION_ID` | The numeric ID in the App installation settings URL. |
| `GITHUB_APP_PRIVATE_KEY_FILE` | Path to the App's private key file. |
| `GROQ_API_KEY` | API key from [Groq Console](https://console.groq.com/keys). Keep it out of the repository. |
| `LANG_DEMO_MODEL` | A Groq model that supports structured outputs, such as `openai/gpt-oss-120b`. |

The local `.env` is ignored by Git. Do not commit it or paste its secrets into source files or logs. If you prefer not to keep secrets in a file, export them in the shell instead.

Checkpoints are stored in `~/.lang-demo/runs.sqlite3` by default. To choose another local directory, set `LANG_DEMO_STATE_DIR`. Use the same directory to resume a run. Live runs send the issue, relevant application files, and review evidence to the configured model.

## Run the demo

1. A human analyst prepares a real issue and applies `use-case:calculation-change` and `ready-for-development`.
2. A local operator runs `python -m lang_demo run --issue 42`, substituting the real issue number. The CLI is the trigger; the POC needs no public endpoint or webhook.
3. The workflow plans the change, updates the affected applications and tests, and opens one draft PR. The analyst agent reviews the diff and check results.
4. On approval, the issue receives the draft PR link, changelog, and check results. If the initial implementation and three revisions are all rejected, the issue is marked `needs-human-review` with the unresolved findings. Revisions update the original draft PR in both cases.

For a demo issue, ask the billing app to waive the wastewater fee for periods with zero water use. A client with a `15.00` service charge, `8.00` wastewater fee, and no other fees would owe `15.00` at zero usage and still owe `48.20` at `10.5 m³` billed at `2.40` per cubic meter. Keep the issue open for the human review, validation, and merge steps.

## Documentation

- [Interactive architecture presentation](docs/architecture-slides.html)
- [Repository instructions](AGENTS.md)
- [Architecture and test strategy](docs/architecture.md)
- [Calculation change use case](docs/use-cases/calculation-change.md)
- [Original workflow requirements](docs/requirements-workflow.txt)

To view the slides locally, run this from the repository root:

```bash
python -m http.server 8000 --bind 0.0.0.0 --directory docs
```

Open <http://127.0.0.1:8000/architecture-slides.html>. Select a graph node to explore its source files and embedded code excerpts.
