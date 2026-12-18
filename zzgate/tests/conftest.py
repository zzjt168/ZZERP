"""pytest configuration for zzgate tests."""
import os
import pytest

# Configuration constants
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pytest_addoption(parser):
    """Add custom command line options."""
    parser.addoption(
        "--run-slow",
        action="store_true",
        default=False,
        help="Run slow running tests",
    )


def pytest_configure(config):
    """Configure pytest markers."""
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "slow: Slow running tests")


def pytest_collection_modifyitems(config, items):
    """Skip slow tests if --run-slow is not passed."""
    if not config.getoption("--run-slow"):
        skip_slow = [item for item in items if "slow" in item.keywords]
        for item in skip_slow:
            item.add_marker(pytest.mark.skip(reason="slow test, use --run-slow to run"))
