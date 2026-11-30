"""Create missing application-owned directories in a sel-py-template checkout."""

import argparse
from pathlib import Path

SCAFFOLD_DIRECTORIES = (
    Path("src/pages"),
    Path("src/utils"),
    Path("tests"),
    Path("tests/fixtures"),
)

SCAFFOLD_FILES = {
    Path("src/pages/__init__.py"): '"""Application page objects."""\n',
    Path("src/utils/__init__.py"): '"""Application utility modules."""\n',
    Path("tests/__init__.py"): '"""Project-specific pytest tests."""\n',
    Path(
        "tests/fixtures/__init__.py"
    ): '"""Reusable project-specific test fixtures."""\n',
}


def resolve_project_root(script_path: Path) -> Path:
    """Resolve and validate the repository containing this script."""
    project_root = script_path.resolve().parent.parent
    missing_paths = []
    if not (project_root / "pyproject.toml").is_file():
        missing_paths.append(Path("pyproject.toml"))
    if not (project_root / "src" / "sel_py_template").is_dir():
        missing_paths.append(Path("src/sel_py_template"))

    if missing_paths:
        missing = ", ".join(str(path) for path in missing_paths)
        raise ValueError(
            f"{project_root} is not a sel-py-template checkout; missing: {missing}"
        )
    return project_root


def create_directory(path: Path) -> bool:
    """Create a directory if absent and report whether it was created."""
    if path.exists():
        if not path.is_dir():
            raise NotADirectoryError(f"Expected a directory at {path}")
        return False

    path.mkdir(parents=True)
    return True


def create_file(path: Path, content: str) -> bool:
    """Create a package marker if absent without replacing existing content."""
    if path.exists():
        if not path.is_file():
            raise IsADirectoryError(f"Expected a file at {path}")
        return False

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True


def setup_project_structure(project_root: Path) -> None:
    """Create the application-owned directories and package markers."""
    print(f"Preparing project structure under {project_root}")

    for relative_path in SCAFFOLD_DIRECTORIES:
        path = project_root / relative_path
        status = "Created" if create_directory(path) else "Already exists"
        print(f"{status}: {relative_path}")

    for relative_path, content in SCAFFOLD_FILES.items():
        path = project_root / relative_path
        status = "Created" if create_file(path, content) else "Preserved"
        print(f"{status}: {relative_path}")

    print("\nAdd page objects under src/pages/, utilities under src/utils/,")
    print("fixtures under tests/fixtures/, and project tests under tests/.")
    print("Template-owned framework files were left unchanged.")


def main() -> None:
    """Run the scaffold from the repository containing this script."""
    parser = argparse.ArgumentParser(
        description="Create missing app-owned folders in a sel-py-template checkout."
    )
    try:
        project_root = resolve_project_root(Path(__file__))
    except ValueError as error:
        parser.error(str(error))
    setup_project_structure(project_root)


if __name__ == "__main__":
    main()
