from unittest.mock import Mock, patch

import pytest

from youtube import search
from youtube.models import Track


def ytm_result(video_id, title, artists, duration, video_type="MUSIC_VIDEO_TYPE_OMV"):
  return {"videoId": video_id, "title": title, "artists": [{"name": a} for a in artists],
          "duration_seconds": duration, "videoType": video_type}


def fake_ytm(songs, videos):
  ytm = Mock()
  ytm.search.side_effect = lambda query, filter, limit: songs if filter == "songs" else videos
  return ytm


def test_find_candidates_tennis_court_flume_remix():
  # from the old experiment: search_video("tennis court flume remix", "lorde")
  track = Track(position=1, title="Tennis Court (Flume Remix)", artists=["Lorde", "Flume"], duration_seconds=364)
  ytm = fake_ytm(
    songs=[ytm_result("song1", "Tennis Court (Flume Remix)", ["Lorde", "Flume"], 364, "MUSIC_VIDEO_TYPE_ATV")],
    videos=[ytm_result("vid1", "Tennis Court (Flume Remix)", ["Flume", "Lorde"], 364),
            ytm_result("vid2", "Lorde - Tennis Court (Live)", ["Lorde"], 200)],
  )
  ranked = search.find_candidates(ytm, track)

  ytm.search.assert_any_call("Tennis Court Flume Remix Lorde", filter="songs", limit=5)
  assert ranked[0].video_id == "song1"
  assert [c.video_id for c in ranked] == ["song1", "vid1"]  # the non-remix live video is filtered out


def test_find_candidates_slices_results_ytmusic_over_returns():
  track = Track(position=1, title="Song", artists=["A"], duration_seconds=100)
  many = [ytm_result(f"s{i}", "Song", ["A"], 100) for i in range(20)]
  candidates = search.ytmusic_candidates(fake_ytm(many, []), "Song A", per_filter=5)
  assert len(candidates) == 5


def test_match_track_sets_chosen_or_error():
  track = Track(position=1, title="Nothing", artists=["Nobody"], duration_seconds=100)
  search.match_track(fake_ytm([], []), track)
  assert track.chosen is None and track.error == "No matching video found"

  track = Track(position=1, title="Song", artists=["A"], duration_seconds=100, video_id="own1")
  search.match_track(fake_ytm([], []), track)
  assert track.chosen.video_id == "own1" and track.error is None


def test_match_track_records_exceptions():
  ytm = Mock()
  ytm.search.side_effect = RuntimeError("boom")
  track = search.match_track(ytm, Track(position=1, title="Song", artists=["A"]))
  assert "boom" in track.error


@patch("youtube.search.requests.get")
def test_data_api_batches_duration_lookup(mock_get):
  search_resp = Mock(status_code=200)
  search_resp.json.return_value = {"items": [
    {"id": {"videoId": "a"}, "snippet": {"title": "Coastal - fool on the hill", "channelTitle": "Coastal", "description": "d"}},
    {"id": {"videoId": "b"}, "snippet": {"title": "Fool on the Hill", "channelTitle": "X", "description": ""}},
  ]}
  videos_resp = Mock(status_code=200)
  videos_resp.json.return_value = {"items": [
    {"id": "a", "contentDetails": {"duration": "PT3M5S"}},
    {"id": "b", "contentDetails": {"duration": "PT1H"}},
  ]}
  mock_get.side_effect = [search_resp, videos_resp]

  candidates = search.data_api_candidates("fool on the hill Coastal", "KEY", "https://api.test")

  assert mock_get.call_count == 2  # one search + ONE batched videos call
  assert mock_get.call_args.kwargs["params"]["id"] == "a,b"
  assert [(c.video_id, c.duration_seconds, c.source) for c in candidates] == [("a", 185, "data_api"), ("b", 3600, "data_api")]
  assert candidates[0].artists == ["Coastal"]


@pytest.mark.live
@pytest.mark.parametrize("title, artists, duration, must_contain", [
  ("Tennis Court (Flume Remix)", ["Lorde", "Flume"], 364, ["tennis court", "flume"]),
  ("Fool on the Hill", ["Coastal"], None, ["fool on the hill"]),
  ("Homies (feat. Henry Wu)", ["Fred again.."], None, ["homies"]),
])
def test_live_best_match(title, artists, duration, must_contain):
  from youtube.auth import build_ytmusic

  track = Track(position=1, title=title, artists=artists, duration_seconds=duration)
  ranked = search.find_candidates(build_ytmusic(), track)
  assert ranked, "expected at least one candidate"
  assert all(word in ranked[0].title.lower() for word in must_contain)
