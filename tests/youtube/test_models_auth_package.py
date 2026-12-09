import json
import zipfile
from unittest.mock import patch

import pytest

from youtube import auth
from youtube.models import Candidate, Review, Track
from youtube.package import make_zip, zip_name


# --- models / review file ------------------------------------------------------------
def test_review_round_trips_through_json():
  chosen = Candidate(video_id="v1", title="Lost", artists=["Guest Who"], duration_seconds=178, source="own", priority=1, score=55.0)
  review = Review("PL1", "My Playlist", [
    Track(1, "Lost", ["Guest Who"], album="Lost", chosen=chosen, candidates=[chosen]),
    Track(2, "Other", ["X"], selected=False),
  ])
  data = json.loads(json.dumps(review.to_dict()))
  assert data["tracks"][0]["chosen"]["url"] == "https://www.youtube.com/watch?v=v1"
  assert Review.from_dict(data) == review


def test_hand_edited_chosen_needs_only_a_video_id():
  track = Track.from_dict({"position": 1, "title": "Song", "chosen": {"video_id": "abc"}})
  assert track.chosen.url == "https://www.youtube.com/watch?v=abc"


def test_selected_tracks_need_a_chosen_video():
  c = Candidate(video_id="v")
  review = Review("PL", "t", [Track(1, "a", chosen=c), Track(2, "b", chosen=c, selected=False), Track(3, "c")])
  assert [t.title for t in review.selected_tracks] == ["a"]


# --- auth ----------------------------------------------------------------------------
OAUTH = {"access_token": "a", "refresh_token": "r", "scope": "s", "token_type": "Bearer", "expires_at": 1, "expires_in": 1}
BROWSER = {"cookie": "SAPISID=x", "x-goog-authuser": "0"}


def test_load_auth_accepts_none_dict_json_string_and_file(tmp_path):
  path = tmp_path / "browser.json"
  path.write_text(json.dumps(BROWSER))
  assert auth.load_auth(None) is None
  assert auth.load_auth(BROWSER) == BROWSER
  assert auth.load_auth(json.dumps(BROWSER)) == BROWSER
  assert auth.load_auth(str(path)) == BROWSER


def test_is_oauth():
  assert auth.is_oauth(OAUTH)
  assert not auth.is_oauth(BROWSER)


@patch("youtube.auth.YTMusic")
def test_build_ytmusic_dispatch(mock_ytm, monkeypatch):
  monkeypatch.delenv("OAUTH_CLIENT_ID", raising=False)
  monkeypatch.delenv("OAUTH_CLIENT_SECRET", raising=False)

  auth.build_ytmusic()
  mock_ytm.assert_called_with()

  auth.build_ytmusic(BROWSER)
  mock_ytm.assert_called_with(BROWSER)

  with pytest.raises(ValueError):
    auth.build_ytmusic(OAUTH)

  auth.build_ytmusic(OAUTH, oauth_client_id="id", oauth_client_secret="secret")
  assert mock_ytm.call_args.args == (OAUTH,)
  creds = mock_ytm.call_args.kwargs["oauth_credentials"]
  assert creds.client_id == "id"


def test_headers_from_raw():
  raw = "cookie: SAPISID=abc; other=1\nx-goog-authuser: 0\nuser-agent: test"
  headers = auth.headers_from_raw(raw)
  assert headers["cookie"].startswith("SAPISID=abc")


# --- package -------------------------------------------------------------------------
def test_make_zip_stores_files_flat_and_writes_errors(tmp_path):
  a = tmp_path / "work" / "01 - A - x.mp3"
  a.parent.mkdir()
  a.write_bytes(b"123")
  zip_path = make_zip([a], tmp_path / "out" / zip_name('Bouncy: "Mix"'), errors=["2. B - y: failed"])

  with zipfile.ZipFile(zip_path) as zf:
    assert sorted(zf.namelist()) == ["01 - A - x.mp3", "errors.txt"]
    assert zf.getinfo("01 - A - x.mp3").compress_type == zipfile.ZIP_STORED
    assert "failed" in zf.read("errors.txt").decode()
  assert not any(ch in zip_path.name for ch in ':"')
