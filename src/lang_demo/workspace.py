import difflib
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory, TemporaryFile

from .errors import WorkflowError


@dataclass(frozen=True)
class Application:
    directory: str
    description: str


def is_application_file(path: str, apps: list[Application]) -> bool:
    parts = PurePosixPath(path).parts
    return (bool(parts) and PurePosixPath(path).as_posix() == path and ".." not in parts
            and all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", part) for part in parts)
            and any(path.startswith(app.directory + "/") for app in apps)
            and path.endswith(".py"))


class Workspace:
    def __init__(self, github):
        self.github = github

    def source(self, tree, apps):
        entries = self.github.tree(tree)
        files = {}
        modes = {}
        for path, entry in entries.items():
            if not is_application_file(path, apps):
                continue
            if entry["type"] != "blob" or entry["mode"] not in {"100644", "100755"}:
                raise WorkflowError(f"Application file {path} is not a regular file.")
            if entry.get("size", 0) > 32_768 or len(files) >= 40:
                raise WorkflowError("Application source exceeds the POC working-copy limit.")
            files[path] = self.github.blob_text(entry["sha"])
            modes[path] = entry["mode"]
        if any(not any(path.startswith(app.directory + "/") for path in files) for app in apps):
            raise WorkflowError("A selected application is missing from GitHub. Publish the POC files first.")
        return files, modes

    def checks(self, files, apps):
        with TemporaryDirectory(prefix="lang-demo-check-") as directory:
            root = Path(directory)
            for path, content in files.items():
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            return [self._check(root, app) for app in apps]

    def _check(self, root, app):
        command = f"python -m unittest discover -s {app.directory} -v"
        runner = Path(__file__).with_name("check_runner.py").resolve()
        with TemporaryFile() as output:
            try:
                process = subprocess.run(
                    [sys.executable, "-I", "-B", "-S", str(runner), str(root), app.directory],
                    cwd=root, env={"LANG": "C.UTF-8"}, stdin=subprocess.DEVNULL,
                    stdout=output, stderr=subprocess.STDOUT, timeout=30, check=False,
                )
                returncode = process.returncode
            except subprocess.TimeoutExpired:
                returncode = 124
            output.seek(0)
            result = output.read(131_072).decode("utf-8", errors="replace")
        if returncode == 125:
            raise WorkflowError(result.strip())
        if returncode == 124 and not result:
            result = "The check exceeded its 30-second time limit."
        ran_tests = re.search(r"^Ran [1-9]\d* tests? in ", result, re.MULTILINE)
        passed = returncode == 0 and bool(ran_tests) and bool(re.search(r"^OK$", result, re.MULTILINE))
        return {
            "command": command, "passed": passed, "exit_code": returncode,
            "output": result[-6000:],
        }


def diff_files(original, updated):
    return "".join(
        "".join(difflib.unified_diff(
            original.get(path, "").splitlines(keepends=True), updated[path].splitlines(keepends=True),
            fromfile=f"a/{path}" if path in original else "/dev/null", tofile=f"b/{path}",
        ))
        for path in sorted(updated) if original.get(path) != updated[path]
    )
