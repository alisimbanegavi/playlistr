import json
from unittest.mock import Mock

import pytest

API = "https://api.spotify.com/v1"
HEADERS = {"Authorization": "Bearer test"}


@pytest.fixture(autouse=True)
def fake_spotify_auth(monkeypatch):
  """No real token requests in unit tests; every module sees the same fake URL and header."""
  import spotify.artists, spotify.playlists, spotify.songs

  for module in (spotify.artists, spotify.playlists, spotify.songs):
    monkeypatch.setattr(module, "spotify_api_url", API)
    monkeypatch.setattr(module, "spotify_get_auth_header", lambda: HEADERS)


def response(data, status=200):
  resp = Mock(status_code=status)
  resp.content = json.dumps(data).encode()
  return resp
