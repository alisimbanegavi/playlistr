import zipfile
from unittest.mock import Mock, patch

import pytest

import pipeline
from youtube.models import Candidate, Review, Track


def test_fetch_and_match_builds_review(ytmusic_playlist):
  ytm = Mock()
  ytm.get_playlist.return_value = ytmusic_playlist
  ytm.search.return_value = []
  seen = []

  review = pipeline.fetch_and_match(ytm, "PLQwVIlKxHM6qv-o99iX9R85og7IzF9YS_", on_track=lambda t, i, n: seen.append((i, n)))

  assert review.title == "New EDM This Week 03/13/2020"
  assert seen == [(1, 3), (2, 3), (3, 3)]
  # tracks with their own video are matched to it; the unavailable one has nothing
  assert [t.chosen.video_id if t.chosen else None for t in review.tracks] == ["bjGppZKiuFE", "HLCsfOykA94", None]


@patch("pipeline.fetch_artwork", return_value=None)
@patch("pipeline.tag_file")
@patch("pipeline.download_track")
def test_download_review_zips_selected_and_reports_failures(mock_download, mock_tag, _art, tmp_path):
  def fake_download(track, out_dir, total, *args):
    if track.title == "Broken":
      raise RuntimeError("blocked")
    path = out_dir / f"{track.position:02d} - {track.title}.mp3"
    path.write_bytes(b"x")
    return path
  mock_download.side_effect = fake_download
  mock_tag.side_effect = [None, OSError("bad tag")]  # tagging failure keeps the file

  c = Candidate(video_id="v")
  review = Review("PL", "Bouncy", [
    Track(1, "Keep", ["A"], chosen=c),
    Track(2, "Skip", ["A"], chosen=c, selected=False),
    Track(3, "Broken", ["A"], chosen=c),
    Track(4, "Tagless", ["A"], chosen=c),
    Track(5, "Unmatched", ["A"]),
  ])

  zip_path = pipeline.download_review(review, zip_path=tmp_path / "out.zip", work_dir=tmp_path / "work")

  with zipfile.ZipFile(zip_path) as zf:
    assert sorted(zf.namelist()) == ["01 - Keep.mp3", "04 - Tagless.mp3", "errors.txt"]
    errors = zf.read("errors.txt").decode()
  assert "Broken" in errors and "blocked" in errors and "Unmatched" in errors
  assert review.tracks[2].error.startswith("Download failed")


@patch("pipeline.download_track", side_effect=RuntimeError("nope"))
def test_download_review_cleans_up_temp_dir(_dl, tmp_path, monkeypatch):
  made = []
  real_mkdtemp = pipeline.tempfile.mkdtemp
  monkeypatch.setattr(pipeline.tempfile, "mkdtemp", lambda **kw: made.append(real_mkdtemp(dir=tmp_path, **kw)) or made[-1])

  review = Review("PL", "t", [Track(1, "a", chosen=Candidate(video_id="v"))])
  pipeline.download_review(review, zip_path=tmp_path / "o.zip")

  assert made and not any(p for p in made if __import__("os").path.exists(p))


@pytest.mark.live
def test_live_end_to_end_single_track(tmp_path):
  # from the old experiment: 'new bottega' by azealia banks -> match -> download
  from youtube.auth import build_ytmusic
  from youtube.search import match_track

  track = match_track(build_ytmusic(), Track(1, "New Bottega", ["Azealia Banks"]))
  assert track.chosen, track.error
  review = Review("live", "Live Test", [track])

  zip_path = pipeline.download_review(review, zip_path=tmp_path / "live.zip")

  with zipfile.ZipFile(zip_path) as zf:
    names = zf.namelist()
  assert any(n.endswith(".mp3") for n in names), names
