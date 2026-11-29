import pytest


class IntentionalDemoError(AssertionError):
    """Identify the deliberate failure in the demonstration test."""


@pytest.mark.xfail(
    strict=True, raises=IntentionalDemoError, reason="Demonstrates a test failure"
)
def test_failure_demo(driver):
    """Demonstrate a failure without failing the test suite."""
    driver.get("data:text/html,<h1>Failure demo</h1>")
    raise IntentionalDemoError("Intentional failure")
