from unittest.mock import patch

import pytest

import spotify.songs as songs
from tests.spotify.conftest import API, HEADERS, response

STARBOY = {
  "id": "7MXVkk9YMctZqd1Srtv4MB",
  "name": "Starboy",
  "artists": [{"name": "The Weeknd"}, {"name": "Daft Punk"}],
  "album": {"name": "Starboy"},
  "duration_ms": 230453,
}


@patch("spotify.songs.get")
def test_get_song_id(mock_get):
  # old experiment: songs.get_song_id("overdose")
  mock_get.return_value = response({"tracks": {"items": [{"id": "od1", "name": "Overdose"}]}})
  assert songs.get_song_id("overdose") == "od1"
  mock_get.assert_called_once_with(f"{API}/search?q=overdose&type=track&limit=1", headers=HEADERS)


@patch("spotify.songs.get")
def test_get_song_by_name_not_found(mock_get):
  mock_get.return_value = response({"tracks": {"items": []}})
  with pytest.raises(ValueError):
    songs.get_song_by_name("no such song")


@patch("spotify.songs.get")
def test_get_song_by_id(mock_get):
  # old experiment: songs.get_song_by_id("2Dzzhb1oV5ckgOjWZLraIB")
  mock_get.return_value = response({"id": "2Dzzhb1oV5ckgOjWZLraIB", "name": "Some Song"})
  assert songs.get_song_by_id("2Dzzhb1oV5ckgOjWZLraIB")["name"] == "Some Song"
  mock_get.assert_called_once_with(f"{API}/tracks/2Dzzhb1oV5ckgOjWZLraIB", headers=HEADERS)


@patch("spotify.songs.get")
def test_get_song_from_artist(mock_get):
  # old experiment: songs.get_song_from_artist("euphoria", "toosii")
  mock_get.return_value = response({"tracks": {"items": [{"name": "Euphoria", "artists": [{"name": "Toosii"}]}]}})
  track = songs.get_song_from_artist("euphoria", "toosii")
  assert track["name"] == "Euphoria"
  mock_get.assert_called_once_with(f"{API}/search?q=track:euphoria artist:toosii&type=track&limit=1", headers=HEADERS)


@patch("spotify.songs.get")
def test_get_song_metadata_by_name_and_artist(mock_get):
  # old experiment: songs.get_song_metadata_by_name_and_artist("starboy", "the weeknd")
  mock_get.side_effect = [response({"tracks": {"items": [STARBOY]}}), response(STARBOY)]
  assert songs.get_song_metadata_by_name_and_artist("starboy", "the weeknd") == {
    "id": STARBOY["id"], "name": "Starboy", "artist": "The Weeknd", "album": "Starboy", "length": 230.453,
  }


def test_extractors():
  assert songs.extract_song_artist(STARBOY) == "The Weeknd"
  assert songs.extract_song_artist({"artists": []}) is None
  assert songs.extract_song_album(STARBOY) == "Starboy"
  assert songs.extract_song_album({}) is None


def test_create_query_from_song():
  assert songs.create_query_from_song(STARBOY) == "Starboy The Weeknd"
  assert songs.create_query_from_song({"name": "x", "artists": []}) is None


@pytest.mark.live
def test_live_song_lookup(monkeypatch):
  import os
  from dotenv import load_dotenv
  from spotify import auth

  load_dotenv()
  monkeypatch.setattr(songs, "spotify_api_url", os.getenv("SPOTIFY_API_URL"))
  monkeypatch.setattr(songs, "spotify_get_auth_header", auth.spotify_get_auth_header)
  meta = songs.get_song_metadata_by_name_and_artist("starboy", "the weeknd")
  assert meta["name"] == "Starboy" and meta["artist"] == "The Weeknd"
