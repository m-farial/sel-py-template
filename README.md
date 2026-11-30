# sel-py-template
![Python](https://img.shields.io/badge/python-3.10+-blue)
[![A11y Powered](https://img.shields.io/badge/accessibility-integrated-brightgreen)](https://github.com/m-farial/pytest-a11y)
![Integration Tests](https://github.com/m-farial/sel-py-template/actions/workflows/tests.yaml/badge.svg)
![Unit Test Coverage](https://img.shields.io/badge/coverage-100%25-brightgreen)
[![Live Demo](https://img.shields.io/badge/demo-live-brightgreen)](https://m-farial.github.io/pytest-a11y/)
![Architecture](https://img.shields.io/badge/architecture-layered-blueviolet)

Modern **Selenium + pytest automation framework** designed as a reusable template
for building production-grade UI test suites.

Built with:
Python 3.10+ • Selenium WebDriver • pytest • Page Object Model • CI/CD ready

---

## 🚀 What This Project Demonstrates

This project showcases how to design a **scalable UI automation framework**
used in real-world QA / SDET environments.

Key engineering concepts:

* pytest-based test architecture
* Page Object Model design using a rich `Element` descriptor system
* multi-browser execution
* parallel test execution (`pytest-xdist`)
* structured artifact management
* CI/CD-ready automation pipelines
* integration with accessibility testing via **pytest-a11y**

---

## ⚡ Quick Start

```bash
git clone https://github.com/m-farial/sel-py-template
cd sel-py-template
poetry install --all-extras
poetry run pytest
```

Run interactively (visible browser window):

```bash
poetry run pytest --interactive
```

## Choose an integration mode

Use **one** mode in a project and virtual environment:

1. **Installed package:** add the template as a Git dependency in the
   downstream project's own `pyproject.toml`, using a published tag or a commit:

   ```toml
   [tool.poetry.dependencies]
   sel-py-template = { git = "https://github.com/m-farial/sel-py-template.git", rev = "<tag-or-commit>", extras = ["a11y", "parallel"] }
   ```

   Run `poetry install` in that project. The installed pytest entry point loads
   the plugin automatically; do not register it in the downstream `conftest.py`.
   Omit either extra if it is not needed. Version 2.0.0 must be released or a
   commit containing these changes must be available before it can be installed
   from Git.

2. **Copied source:** copy `src/sel_py_template/` into the downstream project
   and install its runtime dependencies separately. Ensure `src` is on Python's
   import path, for example in the downstream project's `pyproject.toml`:

   ```toml
   [tool.pytest.ini_options]
   pythonpath = ["src"]
   ```

   Add this to the downstream root `conftest.py`:

   ```python
   pytest_plugins = ("sel_py_template.pytest_plugin",)
   ```

   Do not install the `sel-py-template` distribution in that environment. Install
   pytest, Selenium, webdriver-manager, pytest-html-plus, and dulwich using the
   runtime constraints in this repository's `pyproject.toml`. Install
   pytest-a11y and pytest-xdist separately if needed.

Both modes provide the same shared fixtures and options. Application page
objects, tests, and their configuration remain downstream-owned.

---

## 🧩 Project Structure

```text
sel-py-template/
│
├── src/
│   ├── pages/                  ✅ USER OWNED — add your Page Object Models here
│   │   └── __init__.py
│   └── sel_py_template/        🔒 TEMPLATE OWNED — core framework, do not modify
│       ├── pages/
│       │   └── base_page.py    ← inherit from this when building your pages
│       ├── ui/
│       │   └── elements.py     ← Element descriptor and BoundElement API
│       ├── utils/              ← logging, artifact management, reporting
│       └── config/             ← environment configuration
│
├── examples/                   📖 TEMPLATE OWNED — reference examples, do not modify
│   └── example_page.py         ← fully annotated page object to copy from
│
├── template_tests/             🔒 TEMPLATE OWNED — tests for the framework itself
│   ├── integration/
│   └── unit/
│
├── tests/                      ✅ USER OWNED — add your project tests here
│
├── conftest.py                 ✅ USER OWNED — project-specific pytest hooks
├── project_settings.ini        ✅ USER OWNED — ignored local report/artifact settings
├── pyproject.toml              🔒 TEMPLATE OWNED — build and tooling config
└── TEMPLATE_OWNERS.md          📖 Full ownership reference and update guide
```

> See `TEMPLATE_OWNERS.md` for a complete breakdown of which files are safe to modify
> and which are owned by the template. In an installed downstream project,
> `pyproject.toml` is project-owned.

---

## 🧱 Adding Your Own Pages

Your page objects live in `src/pages/`. Each page inherits from `BasePage` and
declares its UI elements using the `Element` descriptor — a class-level declaration
that automatically wraps Selenium locators with a rich interaction API.

```python
# src/pages/login_page.py
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver

from sel_py_template.pages.base_page import BasePage
from sel_py_template.ui.elements import Element, ElementType


class LoginPage(BasePage):
    username_input: Element = Element(
        "user-name", ElementType.TEXT_INPUT, by=By.ID, name="Username"
    )
    password_input: Element = Element(
        "password", ElementType.TEXT_INPUT, by=By.ID, name="Password"
    )
    login_button: Element = Element(
        "login-button", ElementType.BUTTON, by=By.ID, name="Login Button"
    )
    error_message: Element = Element(
        ".error-message", ElementType.TOAST, by=By.CSS_SELECTOR, name="Error"
    )

    def __init__(self, driver: WebDriver, browser: str, timeout: int = 10) -> None:
        super().__init__(driver, browser=browser, timeout=timeout)

    def login(self, username: str, password: str) -> None:
        self.username_input.type(username)
        self.password_input.type(password)
        self.login_button.click_retry()

    def should_show_error(self, expected_text: str) -> None:
        self.error_message.should_be_visible()
        self.error_message.should_contain_text(expected_text)
```

See `examples/example_page.py` for a fully annotated reference covering all
`Element` types, `BoundElement` methods, and the action/assertion pattern.

---

## 🧪 Example Test

```python
def test_login_valid_credentials(driver, browser_name):
    page = LoginPage(driver, browser=browser_name)
    page.login("standard_user", "secret_sauce")
    # assert your post-login state here


def test_login_invalid_credentials(driver, browser_name):
    page = LoginPage(driver, browser=browser_name)
    page.login("bad_user", "wrong_password")
    page.should_show_error("Epic sadface")
```

---

## 🌐 Multi-Browser Testing

```bash
# Run on a specific browser
poetry run pytest --browser chrome

# Run on all browsers sequentially
poetry run pytest --all-browsers

# Run all browsers in parallel
poetry run pytest --all-browsers -n 3
```

Supported browsers: `chrome`, `firefox`, `edge`.

---

## ⚙️ Configuration

The installed plugin registers the shared fixtures, options, and markers.
Each downstream project owns its pytest configuration and test discovery.
To configure reports, copy the example local settings:

```ini
# project_settings.ini (gitignored)
[sel_py_template]
report_title = My Project Test Report

# Optional: register additional artifact directories
# extra_artifacts =
#     downloads=downloads
```

```bash
cp project_settings.ini.example project_settings.ini
```

`poetry run pytest` runs both the framework's `template_tests/` and your project's
`tests/`. Run either directory explicitly when you only want one suite.

Browser options, artifact paths, and CI behaviour are supplied by the
`sel_py_template.pytest_plugin` module and can be overridden via CLI flags:

| Flag | Default | Description |
|---|---|---|
| `--browser` | `chrome` | Browser to use (`chrome`, `firefox`, `edge`) |
| `--all-browsers` | off | Run on all three browsers |
| `--interactive` | off | Show the browser window (disables headless) |
| `--artifacts-dir` | `artifacts` | Base directory for all test output |
| `--report-title` | from `project_settings.ini` | Override the HTML report title |
| `--extra-artifact NAME=PATH` | — | Register additional artifact directories |

---

## 📊 Test Artifacts

Every test run generates a self-contained output folder:

```text
artifacts/
└── YYYY-MM-DD/
    └── run_HHMMSS_<unique-id>/
        ├── chrome_test_run_HH-MM-SS.log
        ├── pytest_html/
        │   ├── report.html
        │   ├── final_report.json
        │   ├── plus_metadata.json
        │   └── screenshots/          ← failure screenshots captured automatically
        └── a11y/                     ← created only when --a11y is passed
            ├── a11y_report.html
            ├── a11y_report.json
            └── violation_screenshots/
```

Benefits: easy debugging, CI artifact upload, historical test tracking.
Parallel workers write logs and other worker artifacts under `workers/gwN/` within
the run; the combined HTML report remains in the run's `pytest_html/` directory.
Absolute extra-artifact paths remain shared if configured.
Screenshot paths in `final_report.json` are relative to its containing
`pytest_html` directory; results without a screenshot use `null`.
`pytest-html-plus` currently stores xdist worker JSON in a shared
`.pytest_worker_jsons` directory. Run parallel pytest sessions from separate
working directories, using a fresh directory for each run, to avoid mixed or
stale reports.
The framework's session log summary does not aggregate xdist worker outcomes;
use pytest's result and the report from a fresh run for parallel results.

---

## ♿ Accessibility Testing (pytest-a11y)

The optional `a11y` extra installs [pytest-a11y](https://github.com/m-farial/pytest-a11y)
for axe-core accessibility scans. Tests must explicitly call `axe.run()`; the
flag alone does not scan pages:

```bash
poetry run pytest --a11y
```

Configured scans generate accessibility reports in `artifacts/.../a11y/`. The
template's integration tests skip their a11y-marked tests without `--a11y`;
downstream projects can define their own opt-in policy.

---

## ⚡ CI/CD Integration

```yaml
name: UI Tests

on: [push, pull_request]

jobs:
  tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: "3.10"
      - run: pip install poetry
      - run: poetry install --all-extras
      - run: poetry run pytest --all-browsers -n auto
```

---

## 🔄 Updating the Template

In installed mode, update the pinned Git tag or commit and refresh the downstream
lock file. In copied-source mode, review changes to `src/sel_py_template/` and
copy them into your project. Projects with shared Git ancestry may instead
integrate upstream changes:

**One-time setup:**
```bash
git remote add upstream https://github.com/m-farial/sel-py-template
```

**Getting updates:**
```bash
git fetch upstream
git merge upstream/main
```

Do not blindly merge unrelated Git histories. Even with shared ancestry, review
upstream changes and resolve overlapping edits or restructuring.

See `TEMPLATE_OWNERS.md` for the full ownership map and conflict resolution guide.

---

## 🧠 System Architecture

```text
tests/
   ↓
Page Objects  (src/pages/ — user-owned)
   ↓
BasePage + Element descriptors  (sel_py_template — template-owned)
   ↓
Selenium WebDriver
   ↓
pytest execution engine
   ↓
Artifact Manager
   ↓
Reports + Logs + Screenshots
```

Optional:
```text
pytest-a11y plugin
   ↓
axe-core accessibility scans
   ↓
HTML + JSON accessibility reports
```

---

## 🛠 Development

```bash
poetry install --all-extras
poetry run pytest
poetry run poe check
poetry run poe coverage
```

`poe check` formats files and applies lint fixes before type-checking. For a
non-modifying lint check, use `poetry run poe lint-check`.
The 100% unit coverage gate measures the existing framework modules; the pytest
plugin is exercised separately by integration and package-mode tests.

---

## 🔗 Related Projects

**pytest-a11y** — accessibility testing plugin for pytest + Selenium.
Together these form a complete UI + accessibility testing ecosystem.

<https://github.com/m-farial/pytest-a11y>

---

## 📜 License

MIT
