# Template Ownership Guide

This project uses [`sel-py-template`](https://github.com/m-farial/sel-py-template) as its upstream template.

To pull in template updates without merge conflicts, it is critical to understand
which files are **template-owned** (never modify) and which are **user-owned** (yours to change).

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
 ┣ conftest.py                 🔒 TEMPLATE OWNED — never modify
 ┣ project_settings.ini        ✅ USER OWNED — ignored local report/artifact settings
 ┣ pyproject.toml              🔒 TEMPLATE OWNED — never modify
 ┗ TEMPLATE_OWNERS.md         📖 This file
```

---

## 🔒 Template-Owned Files (never modify)

| Path | Reason |
|---|---|
| `src/sel_py_template/` | Core framework — updated by template releases |
| `conftest.py` | Browser fixtures, artifact management, CI config |
| `pyproject.toml` | Build and tooling config |
| `examples/` | Reference examples — updated alongside template |

Modifying any of these files will cause **merge conflicts** when you pull upstream updates.

---

## ✅ User-Owned Files (safe to modify)

| Path | What to put here |
|---|---|
| `src/pages/` | Your Page Object Model classes |
| `tests/` | Your test files and fixtures |
| `project_settings.ini` | Local `report_title` and `extra_artifacts` settings (copy the example file) |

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

## Pulling Template Updates

```bash
# One-time setup (if you haven't done this yet)
git remote add upstream https://github.com/m-farial/sel-py-template.git

# Pull latest template changes
git fetch upstream
git merge upstream/main
```

Keeping project-specific files separate greatly reduces merge conflicts. Git can still
require resolution when upstream changes overlap with local work or restructure files.

If you see a merge conflict in a template-owned file, review both versions before
choosing a resolution. To accept the upstream version when it exists:

```bash
git checkout --theirs path/to/conflicted-file
git add path/to/conflicted-file
```

If upstream deleted the conflicted file, accept the deletion instead:

```bash
git rm path/to/conflicted-file
```
