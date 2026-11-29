import pytest


@pytest.mark.xfail(strict=True, reason="Demonstrates a test failure")
def test_failure_demo(driver):
    """Demonstrate a failure without failing the test suite."""
    driver.get("data:text/html,<h1>Failure demo</h1>")
    raise AssertionError("Intentional failure")
