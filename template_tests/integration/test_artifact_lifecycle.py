from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile

import pytest
from template_tests.integration.helpers import load_json
from template_tests.integration.subprocess_helpers import (
    assert_dir_exists,
    assert_file_exists,
)


@pytest.mark.integration
def test_artifacts_and_metadata_persist_for_local_run(
    pytestconfig: pytest.Config,
    log_path: str,
) -> None:
    """Validate artifact creation in the current pytest session."""

    paths = pytestconfig._artifact_manager.paths  # type: ignore[attr-defined]
    pytest_html_dir = paths.pytest_html_dir
    metadata_file = paths.pytest_metadata_file

    assert_dir_exists(pytest_html_dir, "pytest_html artifact directory")
    assert_file_exists(metadata_file, metadata_file.name)

    metadata = load_json(metadata_file)
    assert isinstance(metadata, dict), (
        "Expected plus_metadata.json to parse as JSON object"
    )


@pytest.mark.integration
@pytest.mark.parametrize("parallel", [False, True])
@pytest.mark.parametrize("capture", ["failed", "all", "none"])
def test_non_browser_and_failure_artifacts_in_subprocess(
    parallel: bool, capture: str
) -> None:
    """Run without browser startup and collect failures from real pytest workers."""
    project_root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(dir=project_root, prefix="artifact_test_") as temp:
        workdir = Path(temp)
        (workdir / "test_sample.py").write_text(
            """
from pathlib import Path
import pytest

@pytest.fixture
def driver(request):
    assert request.node.name.startswith("test_browser_failure")
    class FakeDriver:
        closed = False

        def save_screenshot(self, path):
            '''Record a screenshot while the driver is still alive.'''
            assert not self.closed
            Path(path).write_bytes(b"fake screenshot")
            Path(request.node.name + ".captures").open("a").write("capture\\n")
            return True

        def get_screenshot_as_file(self, path):
            '''Expose the Selenium screenshot interface to pytest-html-plus.'''
            return self.save_screenshot(path)

    driver = FakeDriver()
    yield driver
    driver.closed = True

def test_without_browser():
    pass

@pytest.mark.parametrize("case", range(4))
def test_browser_failure(driver, case):
    assert False
""",
            encoding="utf-8",
        )
        command = [
            sys.executable,
            "-m",
            "pytest",
            "test_sample.py",
            "--artifacts-dir",
            str(workdir / "artifacts"),
            f"--capture-screenshots={capture}",
            "--all-browsers",
            "-q",
        ]
        if parallel:
            command.extend(["-n", "2", "--json-report=custom.json"])
        result = subprocess.run(  # noqa: S603
            command, cwd=workdir, capture_output=True, text=True, encoding="utf-8"
        )
        assert result.returncode == 1, result.stdout + result.stderr
        runs = [
            run
            for day in (workdir / "artifacts").iterdir()
            for run in day.glob("run_*")
        ]
        assert len(runs) == 1
        run = runs[0]
        report_name = "custom.json" if parallel else "final_report.json"
        report = json.loads(
            (run / "pytest_html" / report_name).read_text(encoding="utf-8")
        )
        assert len(report["results"]) == 5
        assert sum(test["status"] == "passed" for test in report["results"]) == 1
        screenshots = list((run / "pytest_html" / "screenshots").glob("*.png"))
        captures = list(workdir.glob("*.captures"))
        expected = 4 if capture != "none" else 0
        assert len(screenshots) == expected
        assert len(captures) == expected
        assert all(path.read_text(encoding="utf-8") == "capture\n" for path in captures)
        for test in report["results"]:
            screenshot = test["screenshot"]
            if test["status"] == "failed" and capture != "none":
                assert screenshot is not None
                assert not Path(screenshot).is_absolute()
                assert (
                    run / "pytest_html" / screenshot
                ).read_bytes() == b"fake screenshot"
            else:
                assert screenshot is None
        if parallel:
            workers = list((run / "workers").iterdir())
            assert {worker.name for worker in workers} == {"gw0", "gw1"}
            assert all(list(worker.glob("*_test_run_*.log")) for worker in workers)


@pytest.mark.integration
@pytest.mark.parametrize("parallel", [False, True])
def test_same_named_failures_have_distinct_report_screenshots(parallel: bool) -> None:
    """Keep distinct screenshots and recover from a failed screenshot capture."""
    project_root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(dir=project_root, prefix="artifact_test_") as temp:
        workdir = Path(temp)
        (workdir / "conftest.py").write_text(
            """
from pathlib import Path
import pytest

@pytest.fixture
def driver(request):
    class FakeDriver:
        def save_screenshot(self, path):
            '''Save a test-specific screenshot, or simulate a failed capture.'''
            if "test_missing" in request.node.nodeid:
                return False
            Path(path).write_text(request.node.nodeid, encoding="utf-8")
            return True

        def get_screenshot_as_file(self, path):
            '''Expose the Selenium screenshot interface.'''
            return self.save_screenshot(path)

    return FakeDriver()
""",
            encoding="utf-8",
        )
        for filename in ("test_a.py", "test_b.py", "test_missing.py"):
            (workdir / filename).write_text(
                "def test_same(driver):\n    raise AssertionError('expected')\n",
                encoding="utf-8",
            )
        command = [
            sys.executable,
            "-m",
            "pytest",
            "--artifacts-dir",
            str(workdir / "artifacts"),
            "-q",
        ]
        if parallel:
            command.extend(["-n", "2"])
        completed = subprocess.run(  # noqa: S603
            command, cwd=workdir, capture_output=True, text=True, encoding="utf-8"
        )
        assert completed.returncode == 1, completed.stdout + completed.stderr
        assert "Report screenshot not found:" in completed.stdout + completed.stderr
        report_path = next((workdir / "artifacts").rglob("final_report.json"))
        results = json.loads(report_path.read_text(encoding="utf-8"))["results"]
        html = (report_path.parent / "report.html").read_text(encoding="utf-8")
        paths = []
        for result in results:
            if Path(result["nodeid"].split("::", 1)[0]).name == "test_missing.py":
                assert result["screenshot"] is None
                continue
            screenshot = result["screenshot"]
            assert screenshot is not None
            paths.append(screenshot)
            assert (report_path.parent / screenshot).read_text(
                encoding="utf-8"
            ) == result["nodeid"]
            card = html.split(f'data-name="{result["test"]}"', 1)[1]
            card = card.split('<div class="test test-card"', 1)[0]
            assert Path(screenshot).name in card
        assert len(paths) == len(set(paths)) == 2


@pytest.mark.integration
def test_failure_screenshot_without_html_plugin() -> None:
    """Capture a failure when the HTML plugin is disabled."""
    project_root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(dir=project_root, prefix="artifact_test_") as temp:
        workdir = Path(temp)
        (workdir / "test_failure.py").write_text(
            """
from pathlib import Path
import pytest

@pytest.fixture
def driver():
    class FakeDriver:
        def save_screenshot(self, path):
            '''Save a screenshot for the fallback reporter.'''
            Path(path).write_bytes(b"fallback screenshot")
            return True
    return FakeDriver()

def test_failure(driver):
    raise AssertionError("expected")
""",
            encoding="utf-8",
        )
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:pytest_html_plus",
            "--artifacts-dir",
            str(workdir / "artifacts"),
            "-q",
        ]
        completed = subprocess.run(  # noqa: S603
            command, cwd=workdir, capture_output=True, text=True, encoding="utf-8"
        )
        assert completed.returncode == 1, completed.stdout + completed.stderr
        screenshots = list((workdir / "artifacts").rglob("*.png"))
        assert len(screenshots) == 1
        assert screenshots[0].read_bytes() == b"fallback screenshot"
