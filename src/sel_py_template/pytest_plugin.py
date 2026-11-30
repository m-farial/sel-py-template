"""Shared pytest fixtures, browser options, and artifact management."""

from __future__ import annotations

from collections.abc import Generator
from configparser import ConfigParser
from datetime import datetime
import hashlib
import json
import logging
from pathlib import Path
import sys
from typing import TYPE_CHECKING, Any, Protocol, TextIO
from urllib.parse import urlparse
from urllib.request import url2pathname

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.edge.service import Service as EdgeService
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.remote.webdriver import WebDriver

if TYPE_CHECKING:
    from sel_py_template.utils.artifact_manager import ArtifactManager

logger: logging.Logger = logging.getLogger(__name__)

_PROJECT_SETTINGS_FILENAME = "project_settings.ini"
_PROJECT_SETTINGS_SECTION = "sel_py_template"
_SCREENSHOT_FILENAME_SUFFIX = "_failure.png"


class _InstalledDistribution(Protocol):
    """Distribution metadata needed to resolve the plugin's installed source."""

    def read_text(self, filename: str) -> str | None:
        """Read a distribution metadata file."""
        ...

    def locate_file(self, path: str) -> object:
        """Resolve a file relative to the installed distribution."""
        ...


def add_stream_handler(
    logger: logging.Logger,
    level: int = logging.INFO,
    stream: TextIO = sys.stdout,
    fmt: str | None = None,
) -> None:
    """
    Add a StreamHandler to logger if one doesn't already exist for that stream.

    Args:
        logger: Logger instance to add handler to.
        level: Logging level.
        stream: Stream to write to.
        fmt: Log message format string.
    """
    for handler in logger.handlers:
        if (
            isinstance(handler, logging.StreamHandler)
            and getattr(handler, "stream", None) is stream
        ):
            return

    stream_handler = logging.StreamHandler(stream)
    stream_handler.setLevel(level)
    fmt = fmt or "%(asctime)s [%(levelname)s] [%(name)s] %(message)s"
    stream_handler.setFormatter(logging.Formatter(fmt))
    logger.addHandler(stream_handler)


def _is_ci_environment() -> bool:
    """Detect whether tests are running in a CI environment."""
    import os

    return (
        os.getenv("GITHUB_ACTIONS") == "true"
        or os.getenv("GITLAB_CI") == "true"
        or os.getenv("CI") == "true"
    )


def _build_artifact_manager(config: pytest.Config, browser: str) -> ArtifactManager:
    """Create the artifact manager for the current pytest session.

    Args:
        config: Pytest configuration object.
        browser: Browser label used for naming run artifacts.

    Returns:
        Configured artifact manager with directories created.
    """
    from sel_py_template.utils.artifact_manager import ArtifactConfig, ArtifactManager

    artifact_config = ArtifactConfig(
        base_dir=Path(config.getoption("--artifacts-dir")),
        extra_artifacts=_resolve_extra_artifacts(config),
    )
    worker_input = getattr(config, "workerinput", None)
    artifact_manager = ArtifactManager(
        artifact_config,
        browser=browser,
        a11y_enabled=bool(getattr(config.option, "a11y", False)),
        now=datetime.fromisoformat(worker_input["artifact_time"])
        if worker_input
        else None,
        run_id=worker_input["artifact_run_id"] if worker_input else None,
        worker_id=worker_input["workerid"] if worker_input else None,
    )
    artifact_manager.create_directories()
    return artifact_manager


@pytest.hookimpl(optionalhook=True)
def pytest_configure_node(node: Any) -> None:
    """Share the controller's run identity with each xdist worker."""
    manager: ArtifactManager = node.config._artifact_manager
    node.workerinput["artifact_time"] = manager.now.isoformat()
    node.workerinput["artifact_run_id"] = manager.run_id


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, None, None]:
    """Make HTML-plugin screenshot names unique without changing test node IDs."""
    from sel_py_template.utils.artifact_manager import limit_artifact_name

    original_name = item.name
    if hasattr(item.config, "_json_reporter"):
        worker = getattr(item.config, "workerinput", {}).get("workerid", "main")
        identity = hashlib.sha256(f"{worker}:{item.nodeid}".encode()).hexdigest()[:16]
        item.name = limit_artifact_name(
            original_name,
            Path(item.config.getoption("--screenshots")),
            _SCREENSHOT_FILENAME_SUFFIX,
            prefix=f"{identity}_",
        )
    try:
        yield
    finally:
        item.name = original_name


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_sessionfinish(
    session: pytest.Session, exitstatus: int
) -> Generator[None, None, None]:
    """Make JSON screenshot paths point to the copies retained by the HTML report."""
    yield
    config = session.config
    if hasattr(config, "workerinput") or not hasattr(config, "_json_reporter"):
        return

    report_dir = Path(config.getoption("--html-output"))
    report_path = report_dir / (
        config.getoption("--json-report") or "final_report.json"
    )
    report = json.loads(report_path.read_text(encoding="utf-8"))
    for result in report["results"]:
        screenshot = result.get("screenshot")
        if not screenshot or Path(screenshot).suffix.lower() != ".png":
            result["screenshot"] = None
            continue
        retained = Path("screenshots") / Path(screenshot).name
        if not (report_dir / retained).is_file():
            logger.warning("Report screenshot not found: %s", report_dir / retained)
            result["screenshot"] = None
            continue
        result["screenshot"] = retained.as_posix()
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def _parse_extra_artifact(value: str) -> tuple[str, str]:
    """Parse a NAME=PATH extra artifact definition."""
    if "=" not in value:
        raise pytest.UsageError(
            f"Invalid --extra-artifact value: {value!r}. Expected NAME=PATH."
        )

    name, raw_path = value.split("=", 1)
    name = name.strip()
    raw_path = raw_path.strip()

    if not name:
        raise pytest.UsageError("Extra artifact name cannot be empty.")
    if not raw_path:
        raise pytest.UsageError("Extra artifact path cannot be empty.")

    return name, raw_path


def _parse_extra_artifacts_from_ini(config: pytest.Config) -> dict[str, str]:
    """Parse artifact definitions from the shared pytest configuration."""
    raw_values = config.getini("extra_artifacts")
    extra_artifacts: dict[str, str] = {}

    for raw_value in raw_values:
        name, path = _parse_extra_artifact(raw_value)
        extra_artifacts[name] = path

    return extra_artifacts


def _project_settings(config: pytest.Config) -> ConfigParser:
    """Load optional downstream settings without replacing pytest's config."""
    parser = ConfigParser()
    settings_path = Path(config.rootpath) / _PROJECT_SETTINGS_FILENAME
    if settings_path.is_file():
        parser.read(settings_path, encoding="utf-8")
    return parser


def _project_setting(config: pytest.Config, name: str) -> str | None:
    """Return a non-empty downstream setting, if configured."""
    value = _project_settings(config).get(_PROJECT_SETTINGS_SECTION, name, fallback="")
    return value.strip() or None


def _parse_extra_artifacts_from_project_settings(
    config: pytest.Config,
) -> dict[str, str]:
    """Parse downstream artifact definitions from project_settings.ini."""
    value = _project_setting(config, "extra_artifacts")
    if value is None:
        return {}
    return {
        name: path
        for name, path in (
            _parse_extra_artifact(line) for line in value.splitlines() if line.strip()
        )
    }


def _parse_extra_artifacts_from_cli(config: pytest.Config) -> dict[str, str]:
    """Parse repeatable --extra-artifact values from the command line."""
    raw_values = config.getoption("--extra-artifact") or []
    extra_artifacts: dict[str, str] = {}

    for raw_value in raw_values:
        name, path = _parse_extra_artifact(raw_value)
        extra_artifacts[name] = path

    return extra_artifacts


def _resolve_extra_artifacts(config: pytest.Config) -> dict[str, str]:
    """Merge shared, downstream, and CLI artifacts; later sources win."""
    ini_artifacts = _parse_extra_artifacts_from_ini(config)
    project_artifacts = _parse_extra_artifacts_from_project_settings(config)
    cli_artifacts = _parse_extra_artifacts_from_cli(config)
    return {**ini_artifacts, **project_artifacts, **cli_artifacts}


def _apply_project_settings(config: pytest.Config) -> None:
    """Apply downstream settings that are not overridden by CLI options."""
    if config.getoption("--report-title") is not None:
        return

    project_report_title = _project_setting(config, "report_title")
    if project_report_title is not None:
        config.option.report_title = project_report_title


def _installed_plugin_path(distribution: _InstalledDistribution) -> Path:
    """Resolve the plugin source belonging to an installed distribution."""
    direct_url = distribution.read_text("direct_url.json")
    if direct_url:
        metadata = json.loads(direct_url)
        if metadata.get("dir_info", {}).get("editable"):
            parsed_url = urlparse(metadata["url"])
            if parsed_url.scheme != "file":
                raise pytest.UsageError(
                    "The editable sel-py-template installation has an invalid source URL."
                )
            path = (
                f"//{parsed_url.netloc}{parsed_url.path}"
                if parsed_url.netloc
                else parsed_url.path
            )
            return (
                Path(url2pathname(path))
                / "src"
                / "sel_py_template"
                / "pytest_plugin.py"
            )

    return Path(str(distribution.locate_file("sel_py_template/pytest_plugin.py")))


def _check_installed_plugin_source(config: pytest.Config) -> None:
    """Reject an installed entry point resolving to an unrelated copied source."""
    for plugin, distribution in config.pluginmanager.list_plugin_distinfo():
        if plugin is sys.modules[__name__]:
            expected = _installed_plugin_path(distribution).resolve()
            if expected != Path(__file__).resolve():
                raise pytest.UsageError(
                    "The installed sel-py-template plugin resolved to a different "
                    f"source ({__file__}) instead of {expected}. Choose either the "
                    "installed package or copied source; do not combine them."
                )


def pytest_plugin_registered(
    plugin: object, plugin_name: str, manager: pytest.PytestPluginManager
) -> None:
    """Reject explicit copied-mode registration alongside the installed plugin."""
    if not plugin_name.endswith("conftest.py"):
        return
    requested = getattr(plugin, "pytest_plugins", ())
    if requested is None:
        return
    if isinstance(requested, str):
        requested = (requested,)
    if __name__ not in requested:
        return
    if any(
        loaded is sys.modules[__name__] for loaded, _ in manager.list_plugin_distinfo()
    ):
        raise pytest.UsageError(
            "sel-py-template is loaded from its installed entry point and explicitly "
            "in conftest.py. Remove pytest_plugins for installed mode, or uninstall "
            "the template package for copied-source mode."
        )


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    """Configure pytest at session start."""
    # Entry points load before pytest-cov starts; defer framework imports until here.
    from sel_py_template.utils.logger_util import LoggerFactory
    from sel_py_template.utils.report_plugin import ReportPlugin

    _check_installed_plugin_source(config)
    _apply_project_settings(config)

    browser: str = config.getoption("--browser") or "generic"
    if config.getoption("--all-browsers"):
        browser = "multi-browser"

    artifact_manager = _build_artifact_manager(config, browser)
    config._artifact_manager = artifact_manager  # type: ignore[attr-defined]

    # Resolved final a11y session directory for this run
    config.a11y_session_dir = str(artifact_manager.paths.a11y_dir)  # type: ignore[attr-defined]

    LoggerFactory.set_browser(browser)
    LoggerFactory.set_log_dir(artifact_manager.paths.run_root)
    LoggerFactory.set_report_dir(artifact_manager.paths.pytest_html_dir)
    LoggerFactory.set_a11y_dir(artifact_manager.paths.a11y_dir)
    LoggerFactory.set_failure_screenshots_dir(
        artifact_manager.paths.failure_screenshots_dir
    )

    plugin = ReportPlugin(
        artifact_manager=artifact_manager,
        browser=browser,
        config=config,
    )
    config.pluginmanager.register(plugin, name=f"test_plugin_{browser}")

    config.addinivalue_line(
        "markers",
        "ci_critical: tests that must pass in CI (failures block deployment)",
    )
    config.addinivalue_line(
        "markers",
        "slow: tests that take >5 seconds (run separately in CI)",
    )
    config.addinivalue_line(
        "markers",
        "flaky: tests that may fail intermittently (require investigation)",
    )
    config.addinivalue_line("markers", "integration: integration tests")
    config.addinivalue_line("markers", "a11y: accessibility tests")
    config.addinivalue_line("markers", "regression: regression tests")
    config.addinivalue_line("markers", "e2e: end-to-end tests")

    add_stream_handler(logging.getLogger(), level=logging.INFO, stream=sys.stdout)

    if not hasattr(config, "option"):
        logger.warning(
            "config.option not available - pytest-html-plus / pytest-a11y configuration skipped. "
            "This may indicate a plugin is not installed or not loaded."
        )
    else:
        config.option.html_output = str(artifact_manager.paths.pytest_html_dir)
        config.option.screenshots = str(artifact_manager.paths.failure_screenshots_dir)

    session_logger: logging.Logger | None = getattr(config, "_logger", None)
    if session_logger:
        session_logger.propagate = False
    else:
        logger.debug("config._logger not available")

    logger.info("Pytest configured. Run root: %s", artifact_manager.paths.run_root)
    logger.info("A11y session dir: %s", artifact_manager.paths.a11y_dir)


def pytest_addoption(parser: pytest.Parser) -> None:
    """Add custom command-line options for test execution."""
    parser.addoption(
        "--browser",
        action="store",
        default="chrome",
        choices=["chrome", "firefox", "edge"],
        help="Browser to use for testing (default: chrome)",
    )
    parser.addoption(
        "--all-browsers",
        action="store_true",
        default=False,
        help="Run tests on all browsers (chrome, firefox, edge)",
    )
    parser.addoption(
        "--headless",
        action="store_true",
        default=True,
        help="Run browsers in headless mode (default: True)",
    )
    parser.addoption(
        "--interactive",
        action="store_true",
        default=False,
        help="Run browsers in interactive mode (visible browser window)",
    )
    parser.addini(
        "report_title",
        "Title shown in the HTML test report.",
        default="Test Report",
    )
    parser.addoption(
        "--report-title",
        action="store",
        default=None,
        help="Custom report title (overrides project_settings.ini)",
    )
    parser.addoption(
        "--artifacts-dir",
        action="store",
        default="artifacts",
        help="Base directory for all test artifacts.",
    )
    parser.addoption(
        "--extra-artifact",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help=(
            "Register an additional artifact directory. "
            "May be passed multiple times. Example: --extra-artifact downloads=downloads"
        ),
    )
    parser.addini(
        "extra_artifacts",
        type="linelist",
        help="Template-defined artifact directories in NAME=PATH format.",
        default=[],
    )


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    """Parametrize tests based on browser-related command-line options."""
    if "browser_name" in metafunc.fixturenames:
        if metafunc.config.getoption("--all-browsers"):
            browsers: list[str] = ["chrome", "firefox", "edge"]
            metafunc.parametrize("browser_name", browsers, scope="function")
        else:
            browser: str = metafunc.config.getoption("--browser")
            metafunc.parametrize("browser_name", [browser], scope="function")


@pytest.fixture(scope="function")
def driver(
    browser_name: str,
    request: pytest.FixtureRequest,
    logger: logging.Logger,
) -> Generator[WebDriver, None, None]:
    """Launch the requested browser and yield the WebDriver instance."""
    is_ci: bool = _is_ci_environment()
    headless: bool = not request.config.getoption("--interactive")

    mode: str = "headless" if headless else "interactive"
    env_info: str = " (CI environment)" if is_ci else " (local)"
    logger.info(
        "Starting %s browser session in %s mode%s", browser_name, mode, env_info
    )

    driver_instance: WebDriver

    if browser_name == "chrome":
        chrome_options: ChromeOptions = ChromeOptions()
        chrome_options.add_argument("--start-maximized")

        if headless:
            chrome_options.add_argument("--headless")
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--window-size=1400,900")

        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.set_capability("goog:loggingPrefs", {"browser": "ALL"})

        if is_ci:
            chrome_options.add_argument("--blink-settings=imagesEnabled=false")
            logger.debug("CI mode: Disabled images for faster execution")

        driver_instance = webdriver.Chrome(
            service=ChromeService(),
            options=chrome_options,
        )

    elif browser_name == "firefox":
        firefox_options: FirefoxOptions = FirefoxOptions()
        if headless:
            firefox_options.add_argument("--headless")
        firefox_options.add_argument("--width=1400")
        firefox_options.add_argument("--height=900")

        if is_ci:
            firefox_options.set_preference("permissions.default.image", 2)
            logger.debug("CI mode: Disabled images for faster execution")

        driver_instance = webdriver.Firefox(
            service=FirefoxService(),
            options=firefox_options,
        )

    elif browser_name == "edge":
        edge_options: EdgeOptions = EdgeOptions()
        if headless:
            edge_options.add_argument("--headless=new")
            edge_options.add_argument("--disable-gpu")
            edge_options.add_argument("--window-size=1400,900")
        edge_options.add_argument("--start-maximized")

        if is_ci:
            edge_options.add_argument("--blink-settings=imagesEnabled=false")
            logger.debug("CI mode: Disabled images for faster execution")

        driver_instance = webdriver.Edge(service=EdgeService(), options=edge_options)

    else:
        raise ValueError(f"Unsupported browser: {browser_name}")

    driver_instance.implicitly_wait(10)
    driver_instance.set_page_load_timeout(30)
    driver_instance.set_script_timeout(30)

    try:
        yield driver_instance
    finally:
        logger.info("Closing %s browser session", browser_name.title())
        try:
            driver_instance.quit()
        except Exception as error:
            logger.warning("Error closing browser: %s", error)


@pytest.fixture(scope="function")
def get_logger(request: pytest.FixtureRequest) -> logging.Logger:
    """Provide a browser-scoped logger for tests."""
    session_logger: logging.Logger = request.config._logger  # type: ignore[attr-defined]
    return session_logger.getChild("tests")


@pytest.fixture(scope="session")
def log_path(pytestconfig: pytest.Config) -> str:
    """Return the run root path for the current pytest session."""
    artifact_manager: ArtifactManager = pytestconfig._artifact_manager  # type: ignore[attr-defined]
    return str(artifact_manager.paths.run_root)
