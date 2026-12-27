import argparse
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

from .errors import WorkflowError
from .github import GitHub
from .runtime import run_issue
from .use_cases.calculation import IDENTIFIER, use_case


def required_env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise WorkflowError(f"Set {name} in the environment or .env before running the live workflow.")
    return value


def github_credentials():
    app_id = required_env("GITHUB_APP_ID")
    installation_id = required_env("GITHUB_INSTALLATION_ID")
    if not (app_id.isascii() and app_id.isdecimal() and installation_id.isascii() and installation_id.isdecimal()):
        raise WorkflowError("GitHub App and installation IDs must be numeric.")
    key_path = Path(required_env("GITHUB_APP_PRIVATE_KEY_FILE")).expanduser()
    try:
        return app_id, installation_id, key_path.read_bytes()
    except OSError as error:
        raise WorkflowError("Could not read GITHUB_APP_PRIVATE_KEY_FILE.") from error


def model_factory():
    model = None

    def get_model():
        nonlocal model
        if model is None:
            name = required_env("LANG_DEMO_MODEL")
            api_key = required_env("GROQ_API_KEY")
            try:
                model = init_chat_model(
                    name, model_provider="openai", base_url="https://api.groq.com/openai/v1",
                    api_key=api_key, timeout=90, max_retries=1,
                )
            except Exception as error:
                raise WorkflowError(f"Could not configure the Groq model ({type(error).__name__}).") from error
        return model

    return get_model


def main():
    load_dotenv(Path.cwd() / ".env")
    parser = argparse.ArgumentParser(description="Run a local workflow against a GitHub issue.")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="start or resume a ready issue")
    run.add_argument("--issue", type=int, required=True, help="GitHub issue number in imolinuevo/lang-demo")
    args = parser.parse_args()
    if args.issue < 1:
        parser.error("--issue must be a positive integer")

    state_dir = Path(os.environ.get("LANG_DEMO_STATE_DIR") or Path.home() / ".lang-demo").expanduser()
    try:
        credentials = github_credentials()
        with httpx.Client(base_url="https://api.github.com", timeout=30, headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }) as client:
            github = GitHub(client, *credentials)
            registry = {IDENTIFIER: use_case(github, model_factory())}
            result = run_issue(args.issue, github, registry, state_dir / "runs.sqlite3")
    except (WorkflowError, OSError) as error:
        parser.exit(1, f"lang-demo: {error}\n")

    print(f"#{args.issue}: {result['outcome']}")
    if pr := result.get("pr"):
        print(f"Draft PR: {pr['url']}")


if __name__ == "__main__":
    main()
