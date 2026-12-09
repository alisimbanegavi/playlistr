from unittest.mock import Mock

import pytest

from youtube.playlists import fetch_playlist, parse_playlist_id, track_from_ytmusic, tracks_from_playlist

BOUNCY = "PLPjLIFCgt5zE"  # the playlist from the original youtube/playlists.py experiment


@pytest.mark.parametrize("value, expected", [
  (BOUNCY, BOUNCY),
  ("  PLQwVIlKxHM6qv-o99iX9R85og7IzF9YS_ ", "PLQwVIlKxHM6qv-o99iX9R85og7IzF9YS_"),
  (f"https://music.youtube.com/playlist?list={BOUNCY}", BOUNCY),
  (f"https://www.youtube.com/watch?v=abc123&list={BOUNCY}&index=2", BOUNCY),
  (f"music.youtube.com/playlist?list={BOUNCY}&si=xyz", BOUNCY),
  (f"https://music.youtube.com/browse/VL{BOUNCY}", BOUNCY),
  (f"VL{BOUNCY}", BOUNCY),
])
def test_parse_playlist_id(value, expected):
  assert parse_playlist_id(value) == expected


def test_parse_playlist_id_rejects_urls_without_a_playlist():
  with pytest.raises(ValueError):
    parse_playlist_id("https://www.youtube.com/watch?v=abc123")


def test_track_from_ytmusic_joins_artists_and_takes_largest_thumbnail(ytmusic_playlist):
  track = track_from_ytmusic(ytmusic_playlist["tracks"][0], position=1)
  assert track.title == "Lost"
  assert track.artists == ["Guest Who", "Kate Wild"]
  assert track.artist == "Guest Who, Kate Wild"
  assert track.album == "Lost"
  assert track.duration_seconds == 178
  assert track.video_id == "bjGppZKiuFE"
  assert track.video_type == "MUSIC_VIDEO_TYPE_ATV"
  assert track.thumbnail_url == "https://example.com/large.jpg"
  assert track.selected is True


def test_track_from_ytmusic_handles_missing_album_and_thumbnails(ytmusic_playlist):
  track = track_from_ytmusic(ytmusic_playlist["tracks"][1], position=2)
  assert track.album is None
  assert track.thumbnail_url is None


def test_unavailable_track_is_kept_but_has_no_own_video(ytmusic_playlist):
  track = track_from_ytmusic(ytmusic_playlist["tracks"][2], position=3)
  assert track.title == "Gone Song"
  assert track.video_id is None  # will be matched by search instead


def test_tracks_from_playlist_skips_untitled_and_numbers_consecutively(ytmusic_playlist):
  tracks = tracks_from_playlist(ytmusic_playlist)
  assert [t.position for t in tracks] == [1, 2, 3]
  assert [t.title for t in tracks] == ["Lost", "Mambo (GATTÜSO Remix)", "Gone Song"]


def test_fetch_playlist_requests_all_tracks(ytmusic_playlist):
  ytm = Mock()
  ytm.get_playlist.return_value = ytmusic_playlist
  playlist_id, title, tracks = fetch_playlist(ytm, f"https://music.youtube.com/playlist?list={BOUNCY}")
  ytm.get_playlist.assert_called_once_with(BOUNCY, limit=None)
  assert title == "New EDM This Week 03/13/2020"
  assert len(tracks) == 3


@pytest.mark.live
def test_live_fetch_public_playlist():
  from youtube.auth import build_ytmusic

  playlist_id, title, tracks = fetch_playlist(build_ytmusic(), BOUNCY)
  assert playlist_id == BOUNCY
  assert title
  assert tracks and all(t.title for t in tracks)
