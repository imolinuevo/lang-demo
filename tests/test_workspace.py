from lang_demo.workspace import Application, Workspace


def test_application_checks_cannot_connect_or_read_outside_workspace(tmp_path, monkeypatch):
    secret = tmp_path / "secret"
    secret.write_text("outside working copy")
    monkeypatch.setenv("OPENAI_API_KEY", "not-for-tests")
    files = {"apps/demo/test_boundaries.py": f"""
import os
import socket
import unittest
from pathlib import Path

class Boundaries(unittest.TestCase):
    def test_boundaries(self):
        self.assertNotIn('OPENAI_API_KEY', os.environ)
        with self.assertRaises(PermissionError):
            Path({str(secret)!r}).read_text()
        with self.assertRaises(PermissionError):
            Path('apps/demo/created.py').write_text('should be blocked')
        with self.assertRaises(PermissionError):
            socket.socket()
"""}
    [check] = Workspace(None).checks(files, [Application("apps/demo", "Test boundary")])
    assert check["passed"], check["output"]
