from unittest.mock import patch

import pytest

import spotify.artists as artists
from tests.spotify.conftest import API, HEADERS, response


@patch("spotify.artists.get")
def test_search_artist_success(mock_get):
  mock_get.return_value = response({"artists": {"items": [{"id": "123", "name": "Disclosure"}]}})

  result = artists.search_artist("disclosure")

  mock_get.assert_called_once_with(f"{API}/search?q=disclosure&type=artist&limit=1", headers=HEADERS)
  assert result == {"id": "123", "name": "Disclosure"}


@patch("spotify.artists.get")
def test_search_artist_not_found(mock_get):
  mock_get.return_value = response({"artists": {"items": []}})
  with pytest.raises(ValueError):
    artists.search_artist("matvei")


@patch("spotify.artists.search_artist", return_value={"id": "abc123"})
def test_get_artist_id(_):
  assert artists.get_artist_id("Test Artist") == "abc123"


@patch("spotify.artists.get")
@patch("spotify.artists.get_artist_id", return_value="abc123")
def test_get_artist_songs(_, mock_get):
  mock_get.return_value = response({"tracks": [{"name": "Song 1"}, {"name": "Song 2"}]})

  result = artists.get_artist_songs("disclosure")

  mock_get.assert_called_once_with(f"{API}/artists/abc123/top-tracks?country=CA", headers=HEADERS)
  assert [t["name"] for t in result] == ["Song 1", "Song 2"]


@pytest.mark.live
def test_live_search_artist(monkeypatch):
  import importlib, os
  from dotenv import load_dotenv
  from spotify import auth

  load_dotenv()
  monkeypatch.setattr(artists, "spotify_api_url", os.getenv("SPOTIFY_API_URL"))
  monkeypatch.setattr(artists, "spotify_get_auth_header", auth.spotify_get_auth_header)
  assert artists.search_artist("disclosure")["name"] == "Disclosure"
  assert artists.get_artist_songs("disclosure")
