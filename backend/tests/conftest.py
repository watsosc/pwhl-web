from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pwhl_tracker.feed.parse import unwrap_jsonp

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def load() -> Callable[[str], Any]:
    """Load a recorded feed response (bare JSON or JSONP-wrapped) from tests/fixtures."""

    def _load(name: str) -> Any:
        return unwrap_jsonp((FIXTURES / name).read_text())

    return _load


@pytest.fixture
def raw() -> Callable[[str], str]:
    def _raw(name: str) -> str:
        return (FIXTURES / name).read_text()

    return _raw
