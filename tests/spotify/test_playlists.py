from unittest.mock import patch

import spotify.playlists as playlists
from tests.spotify.conftest import API, HEADERS, response

DNB_ID = "501OeJ9DAdHyERuhocf9AR"


@patch("spotify.playlists.get")
def test_get_playlists(mock_get, monkeypatch):
  monkeypatch.setattr(playlists, "username", "me")
  mock_get.return_value = response({"items": [{"name": "dnb", "id": DNB_ID}]})
  assert playlists.get_playlists() == [{"name": "dnb", "id": DNB_ID}]
  mock_get.assert_called_once_with(f"{API}/users/me/playlists", headers=HEADERS)


@patch("spotify.playlists.get")
def test_get_playlist_songs_error_returns_none(mock_get):
  mock_get.return_value = response({"error": "nope"}, status=404)
  assert playlists.get_playlist_songs(DNB_ID) is None


@patch("spotify.playlists.get_song_metadata", side_effect=lambda id: {"id": id})
@patch("spotify.playlists.get")
def test_list_playlist_songs(mock_get, _):
  mock_get.return_value = response({"items": [{"track": {"id": "a"}}, {"track": {"id": "b"}}]})
  assert playlists.list_playlist_songs(DNB_ID) == [{"id": "a"}, {"id": "b"}]
  mock_get.assert_called_once_with(f"{API}/playlists/{DNB_ID}/items", headers=HEADERS)


@patch("spotify.playlists.get")
def test_list_playlist_songs_handles_failed_fetch(mock_get):
  mock_get.return_value = response({}, status=500)
  assert playlists.list_playlist_songs(DNB_ID) == []
