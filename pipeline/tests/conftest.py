"""Test environment of the public release.

The unit tests run on synthetic data and read costs through the PUBLIC pair of this repository: the public cost file
``data/costs_ibkr_public.json`` and ``pipeline/comune/costs_public_reader.py``, with the round price ranges of
``tests/data/price_ranges_test.json`` (a test fixture, not market data). A variable already set in the environment is
kept, so the same suite can run against the private pair of the study. ``RFES_DATA_ROOT`` and ``RFES_OUTPUT_ROOT`` are
never set here: the tests that need real data skip when they are absent.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]

os.environ.setdefault("RFES_COSTS_FILE", str(RADICE / "data" / "costs_ibkr_public.json"))
os.environ.setdefault("RFES_COSTS_READER", str(RADICE / "pipeline" / "comune" / "costs_public_reader.py"))
os.environ.setdefault("RFES_PRICE_RANGE_FILE", str(RADICE / "pipeline" / "tests" / "data" / "price_ranges_test.json"))


def _ha_commit() -> bool:
    """True if the repository has at least one commit (the stage manifests record the commit of the code)."""
    import subprocess
    r = subprocess.run(["git", "--no-optional-locks", "-C", str(RADICE), "rev-parse", "--verify", "HEAD"],
                       capture_output=True, text=True)
    return r.returncode == 0


@pytest.fixture(scope="session")
def commit_git() -> None:
    """Skip a test that writes a real stage manifest when the repository has no commit yet (fresh copy, no history)."""
    if not _ha_commit():
        pytest.skip("needs a git commit: the stage manifest records the commit of the code (run inside a clone)")
