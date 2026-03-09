from pathlib import Path
import sys


# Ensure tests can import packages from the src/ layout.
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "integration: tests that hit live external APIs (require network access)",
    )
