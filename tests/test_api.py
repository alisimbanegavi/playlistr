from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

import app as api
from youtube.models import Candidate, Track


@pytest.fixture
def ytm(monkeypatch):
  fake = Mock()
  monkeypatch.setattr(api, "ytmusic", lambda: fake)
  return fake


@pytest.fixture
def client():
  return TestClient(api.app)


def test_health(client):
  assert client.get("/health").json() == {"ok": True}


# --- /playlist ------------------------------------------------------------------------
def test_playlist_returns_tracks(client, ytm, ytmusic_playlist):
  ytm.get_playlist.return_value = ytmusic_playlist
  response = client.post("/playlist", json={"playlist": "https://music.youtube.com/playlist?list=PLabc"})
  assert response.status_code == 200
  body = response.json()
  assert body["playlist_id"] == "PLabc"
  assert body["tracks"][0]["title"] == "Lost"
  assert body["tracks"][0]["artists"] == ["Guest Who", "Kate Wild"]


def test_playlist_rejects_url_without_a_playlist(client, ytm):
  response = client.post("/playlist", json={"playlist": "https://www.youtube.com/watch?v=abc123"})
  assert response.status_code == 400
  ytm.get_playlist.assert_not_called()


def test_playlist_not_accessible_is_404(client, ytm):
  ytm.get_playlist.side_effect = KeyError("contents")
  assert client.post("/playlist", json={"playlist": "PLprivate"}).status_code == 404


def test_playlist_over_the_limit_is_400(client, ytm, monkeypatch):
  monkeypatch.setattr(api, "MAX_TRACKS", 1)
  ytm.get_playlist.return_value = {"title": "Big", "tracks": [{"title": "a"}, {"title": "b"}]}
  response = client.post("/playlist", json={"playlist": "PLbig"})
  assert response.status_code == 400
  assert "limit" in response.json()["detail"]


# --- /tracks/from-youtube ---------------------------------------------------------------
def playlist_item(video_id, channel=None, title="ignored"):
  snippet = {"title": title, "resourceId": {"videoId": video_id}}
  if channel:
    snippet["videoOwnerChannelTitle"] = channel
  return {"snippet": snippet, "contentDetails": {"videoId": video_id}}


def video_resource(video_id, title, duration="PT3M5S"):
  return {
    "id": video_id,
    "snippet": {"title": title, "thumbnails": {
      "default": {"url": "small.jpg", "width": 120}, "high": {"url": "big.jpg", "width": 480},
    }},
    "contentDetails": {"duration": duration},
  }


def test_tracks_from_youtube_maps_data_api_items(client):
  body = {
    "title": "Private mix",
    "items": [
      playlist_item("aaaaaaaaaaa", "Kate Wild - Topic"),
      playlist_item("bbbbbbbbbbb", title="Deleted video"),  # deleted: no channel, no video
      playlist_item("ccccccccccc", "SomeArtistVEVO"),
    ],
    "videos": [video_resource("aaaaaaaaaaa", "Lost"), video_resource("ccccccccccc", "Song (Official Video)", "PT4M")],
  }
  response = client.post("/tracks/from-youtube", json=body)
  assert response.status_code == 200
  tracks = response.json()["tracks"]
  assert [t["title"] for t in tracks] == ["Lost", "Song (Official Video)"]
  assert [t["position"] for t in tracks] == [1, 2]
  assert tracks[0]["artists"] == ["Kate Wild"]
  assert tracks[0]["video_type"] == "MUSIC_VIDEO_TYPE_ATV"
  assert tracks[0]["duration_seconds"] == 185
  assert tracks[0]["thumbnail_url"] == "big.jpg"
  assert tracks[1]["artists"] == ["SomeArtistVEVO"]
  assert tracks[1]["video_type"] is None


def test_tracks_from_youtube_over_the_limit_is_400(client, monkeypatch):
  monkeypatch.setattr(api, "MAX_TRACKS", 1)
  body = {
    "items": [playlist_item("aaaaaaaaaaa", "A - Topic"), playlist_item("ccccccccccc", "C - Topic")],
    "videos": [video_resource("aaaaaaaaaaa", "A"), video_resource("ccccccccccc", "C")],
  }
  assert client.post("/tracks/from-youtube", json=body).status_code == 400


# --- /match ---------------------------------------------------------------------------
def test_match_returns_track_with_chosen(client, ytm, monkeypatch):
  def fake_match(_ytm, track):
    track.candidates = [Candidate(video_id="xxxxxxxxxxx", title="Lost")]
    track.chosen = track.candidates[0]
    return track

  monkeypatch.setattr(api, "match_track", fake_match)
  track = Track(position=1, title="Lost", artists=["Kate Wild"]).to_dict()
  response = client.post("/match", json={"track": track})
  assert response.status_code == 200
  body = response.json()
  assert body["chosen"]["video_id"] == "xxxxxxxxxxx"
  assert body["chosen"]["url"] == "https://www.youtube.com/watch?v=xxxxxxxxxxx"
  assert len(body["candidates"]) == 1


def test_match_rejects_invalid_track(client, ytm):
  assert client.post("/match", json={"track": {"nonsense": True}}).status_code == 400


# --- /video ---------------------------------------------------------------------------
@pytest.mark.parametrize("url", [
  "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10",
  "youtube.com/watch?v=dQw4w9WgXcQ",
  "https://music.youtube.com/watch?v=dQw4w9WgXcQ&list=PLx",
  "https://youtu.be/dQw4w9WgXcQ?si=abc",
  "https://www.youtube.com/shorts/dQw4w9WgXcQ",
  "dQw4w9WgXcQ",
])
def test_parse_video_id(url):
  assert api.parse_video_id(url) == "dQw4w9WgXcQ"


@pytest.mark.parametrize("url", [
  "https://example.com/watch?v=dQw4w9WgXcQ",
  "https://www.youtube.com/watch?v=short",
  "https://www.youtube.com/playlist?list=PLabc",
  "not a url",
])
def test_parse_video_id_rejects(url):
  assert api.parse_video_id(url) is None


def test_video_returns_candidate(client, ytm):
  ytm.get_song.return_value = {
    "playabilityStatus": {"status": "OK"},
    "videoDetails": {"title": "Never Gonna", "author": "Rick", "lengthSeconds": "213",
                     "musicVideoType": "MUSIC_VIDEO_TYPE_OMV"},
  }
  response = client.post("/video", json={"url": "https://youtu.be/dQw4w9WgXcQ"})
  assert response.status_code == 200
  body = response.json()
  assert body["video_id"] == "dQw4w9WgXcQ"
  assert body["duration_seconds"] == 213
  assert body["source"] == "custom"
  assert body["artists"] == ["Rick"]


def test_video_invalid_url_is_404(client, ytm):
  assert client.post("/video", json={"url": "https://example.com/x"}).status_code == 404
  ytm.get_song.assert_not_called()


def test_video_missing_video_is_404(client, ytm):
  ytm.get_song.return_value = {"playabilityStatus": {"status": "ERROR"}}
  assert client.post("/video", json={"url": "https://youtu.be/aaaaaaaaaaa"}).status_code == 404
