"""Verify installed and copied-source pytest plugin loading."""

from importlib.metadata import PackageNotFoundError, distribution
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

PLUGIN = "sel_py_template.pytest_plugin"
SOURCE = Path(__file__).resolve().parents[2] / "src" / "sel_py_template"


def _write_sample(project: Path) -> None:
    """Create a downstream test using shared fixtures and a registered marker."""
    project.joinpath("test_sample.py").write_text(
        "import pytest\n"
        "@pytest.mark.a11y\n"
        "def test_shared_fixtures(browser_name, log_path, get_logger):\n"
        "    assert browser_name == 'edge'\n"
        "    assert log_path\n"
        "    assert get_logger.name\n",
        encoding="utf-8",
    )


def _run_pytest(
    project: Path, *, copied_source: Path | None = None
) -> subprocess.CompletedProcess[str]:
    """Run pytest in a downstream project with the requested plugin mode."""
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.pop("PYTEST_DISABLE_PLUGIN_AUTOLOAD", None)
    for name in tuple(env):
        if name.startswith("PYTEST_XDIST_"):
            del env[name]
    if copied_source is not None:
        env["PYTHONPATH"] = str(copied_source)
    command = [sys.executable, "-m", "pytest"]
    command.extend(["--strict-markers", "--browser", "edge", "-q"])
    return subprocess.run(  # noqa: S603
        command, cwd=project, env=env, capture_output=True, text=True, encoding="utf-8"
    )


def test_installed_plugin_loads_automatically(tmp_path: Path) -> None:
    """Use installed plugin fixtures without downstream registration."""
    _write_sample(tmp_path)
    result = _run_pytest(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout


def _package_is_installed() -> bool:
    """Determine whether the installed distribution exposes an entry point."""
    try:
        distribution("sel-py-template")
    except PackageNotFoundError:
        return False
    return True


@pytest.mark.skipif(
    _package_is_installed(), reason="copied-mode test requires no installed package"
)
def test_copied_plugin_loads_explicitly(tmp_path: Path) -> None:
    """Use copied source and explicit registration without an installed entry point."""
    source = tmp_path / "source"
    shutil.copytree(SOURCE, source / "sel_py_template")
    tmp_path.joinpath("conftest.py").write_text(
        f'pytest_plugins = ("{PLUGIN}",)\n', encoding="utf-8"
    )
    _write_sample(tmp_path)
    result = _run_pytest(tmp_path, copied_source=source)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout


def test_duplicate_registration_fails_with_guidance(tmp_path: Path) -> None:
    """Reject explicit registration when the installed entry point is active."""
    tmp_path.joinpath("conftest.py").write_text(
        f'pytest_plugins = ("{PLUGIN}",)\n', encoding="utf-8"
    )
    _write_sample(tmp_path)
    result = _run_pytest(tmp_path)
    assert result.returncode != 0
    assert "loaded from its installed entry point and explicitly" in (
        result.stdout + result.stderr
    )


def test_installed_entry_point_rejects_shadowing_copy(tmp_path: Path) -> None:
    """Reject an installed entry point that resolves to copied framework code."""
    source = tmp_path / "source"
    shutil.copytree(SOURCE, source / "sel_py_template")
    _write_sample(tmp_path)
    result = _run_pytest(tmp_path, copied_source=source)
    assert result.returncode != 0
    assert "resolved to a different source" in result.stderr
