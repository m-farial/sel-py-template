from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile

import pytest


@pytest.mark.integration
@pytest.mark.parametrize(
    ("failure", "exit_code", "summary"),
    [
        ("intentional", 0, "1 xfailed"),
        ("setup", 1, "1 error"),
        ("navigation", 1, "1 failed"),
    ],
)
def test_demo_only_expects_its_intentional_failure(
    failure: str, exit_code: int, summary: str
) -> None:
    """Keep browser setup and navigation errors visible in the demo."""
    project_root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(dir=project_root, prefix="demo_test_") as temp:
        workdir = Path(temp)
        demo = (project_root / "tests" / "test_failure_demo.py").read_text(
            encoding="utf-8"
        )
        (workdir / "test_demo_example.py").write_text(demo, encoding="utf-8")
        (workdir / "conftest.py").write_text(
            """
import os
import pytest

@pytest.fixture
def driver():
    if os.environ["DEMO_FAILURE"] == "setup":
        raise RuntimeError("browser setup failed")
    class FakeDriver:
        def get(self, url):
            '''Simulate a navigation failure when requested.'''
            if os.environ["DEMO_FAILURE"] == "navigation":
                raise RuntimeError("browser navigation failed")
    return FakeDriver()
""",
            encoding="utf-8",
        )
        env = os.environ.copy()
        env["DEMO_FAILURE"] = failure
        command = [
            sys.executable,
            "-m",
            "pytest",
            "--artifacts-dir",
            str(workdir / "artifacts"),
        ]
        completed = subprocess.run(  # noqa: S603
            command,
            cwd=workdir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )
        assert completed.returncode == exit_code, completed.stdout + completed.stderr
        assert summary in completed.stdout
