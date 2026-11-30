# Template Ownership Guide

[`sel-py-template`](https://github.com/m-farial/sel-py-template) supports an
installed package or copied framework source. Choose one mode per project
environment; both provide the same pytest plugin and framework API.

---

## Ownership Map

```
repo root/
 ┣ src/
 ┃ ┣ sel_py_template/          🔒 TEMPLATE OWNED — never modify
 ┃ ┃ ┣ config/
 ┃ ┃ ┣ pages/
 ┃ ┃ ┃ ┗ base_page.py         ← inherit from this, do not edit it
 ┃ ┃ ┣ ui/
 ┃ ┃ ┗ utils/
 ┃ ┗ pages/                    ✅ USER OWNED — add your page objects here
 ┃   ┗ __init__.py
 ┣ examples/                   📖 TEMPLATE OWNED — reference only, do not edit
 ┃ ┗ example_page.py
 ┣ tests/                      ✅ USER OWNED — add your tests here
 ┣ conftest.py                 ✅ USER OWNED — project hooks and fixtures
 ┣ project_settings.ini        ✅ USER OWNED — ignored local report/artifact settings
 ┣ pyproject.toml              ✅ USER OWNED in downstream projects
 ┗ TEMPLATE_OWNERS.md         📖 This file
```

---

## 🔒 Template-Owned Files (never modify)

| Path | Reason |
|---|---|
| `src/sel_py_template/` | Core framework and pytest plugin in copied-source mode |
| `examples/` | Reference examples — updated alongside template |

Installed projects get framework files from the dependency rather than keeping a
copy. Avoid modifying copied framework files so updates can be reviewed and
applied cleanly.

---

## ✅ User-Owned Files (safe to modify)

| Path | What to put here |
|---|---|
| `src/pages/` | Your Page Object Model classes |
| `tests/` | Your test files and fixtures |
| `conftest.py` | Project-specific pytest hooks and fixtures |
| `pyproject.toml` | Downstream project metadata, dependencies, and test configuration |
| `project_settings.ini` | Local `report_title` and `extra_artifacts` settings (copy the example file) |

---

## Choose One Integration Mode

- **Installed:** depend on a pinned Git tag or commit and let the installed
  pytest entry point load the plugin. Do not copy the framework or explicitly
  register the plugin. Select the `a11y` and `parallel` extras when needed.
- **Copied:** copy `src/sel_py_template/`, install its runtime dependencies
  separately, add `src` to pytest's Python path, and register
  `pytest_plugins = ("sel_py_template.pytest_plugin",)` in root `conftest.py`.
  Do not install the template distribution in that environment.

See the [README](./README.md#choose-an-integration-mode) for installation details.

## Migrating From Version 1

1. Keep project pages, tests, settings, and custom pytest hooks.
2. Replace the old template-owned root `conftest.py` with a project-owned file.
   The shared hooks and fixtures are now in `sel_py_template.pytest_plugin`.
3. Choose installed or copied mode above. In installed mode, remove the old
   vendored framework and add the Git dependency to the downstream project's
   own dependency manifest. In copied mode, update the copied framework and
   explicitly register its plugin.
4. Declare project-specific dependencies, tooling, pytest discovery, and
   markers in the downstream project's own configuration. Select the optional
   `a11y` and `parallel` dependencies where needed.
5. Run the downstream functional, browser, report, and accessibility tests before
   adopting the new version. Version 2.0.0 must be released or a suitable commit
   published before installing it from Git.

---

## Adding a New Page

1. Create a file in `src/pages/`, e.g. `src/pages/login_page.py`
2. Inherit from `BasePage`:

```python
from sel_py_template.pages.base_page import BasePage
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver


class LoginPage(BasePage):
    """Page object for the login screen."""

    USERNAME_INPUT: tuple[str, str] = (By.ID, "user-name")
    PASSWORD_INPUT: tuple[str, str] = (By.ID, "password")
    LOGIN_BUTTON: tuple[str, str] = (By.ID, "login-button")

    def __init__(self, driver: WebDriver, browser: str, timeout: int = 10) -> None:
        super().__init__(driver, browser=browser, timeout=timeout)

    def login(self, username: str, password: str) -> None:
        """Enter credentials and submit the login form."""
        self.find(self.USERNAME_INPUT).send_keys(username)
        self.find(self.PASSWORD_INPUT).send_keys(password)
        self.click(self.LOGIN_BUTTON)
```

3. See `examples/example_page.py` for a fully annotated reference.

---

## Updating the Template

In installed mode, update the pinned tag or commit and lock file. In copied
mode, review and integrate changes to the framework source. A Git merge is an
option only when histories share an appropriate ancestor; do not blindly merge
unrelated histories. Review overlapping edits and upstream restructuring.
