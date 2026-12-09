import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def pytest_addoption(parser):
  parser.addoption("--live", action="store_true", help="run tests that hit real APIs and download audio")


def pytest_collection_modifyitems(config, items):
  if config.getoption("--live"):
    return
  skip_live = pytest.mark.skip(reason="live test: pass --live to run")
  for item in items:
    if "live" in item.keywords:
      item.add_marker(skip_live)


@pytest.fixture
def ytmusic_playlist():
  return json.loads((FIXTURES / "ytmusic_playlist.json").read_text(encoding="utf-8"))
