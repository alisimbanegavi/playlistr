"""Playlist -> matched review -> zip of tagged audio. Used by main.py now and the API later.

Two steps so a person (CLI review.json, or the future UI) can check/uncheck tracks and swap
matches in between:
  1. fetch_and_match(...)  -> Review
  2. download_review(...)  -> path to the zip
"""
from __future__ import annotations

import logging
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

from ytmusicapi import YTMusic

from youtube.download import download_track, fetch_artwork, tag_file
from youtube.models import Review, Track
from youtube.package import make_zip, zip_name
from youtube.playlists import fetch_playlist
from youtube.search import match_track

log = logging.getLogger(__name__)

TrackCallback = Callable[[Track, int, int], None]  # (track, index, total)


def fetch_and_match(
  ytm: YTMusic,
  playlist: str,
  data_api_key: str | None = None,
  on_track: TrackCallback | None = None,
) -> Review:
  playlist_id, title, tracks = fetch_playlist(ytm, playlist)
  for i, track in enumerate(tracks, start=1):
    match_track(ytm, track, data_api_key=data_api_key)
    if on_track:
      on_track(track, i, len(tracks))
  return Review(playlist_id=playlist_id, title=title, tracks=tracks)


def download_review(
  review: Review,
  zip_path: str | Path | None = None,
  work_dir: str | Path | None = None,
  codec: str = "mp3",
  cookiefile: str | None = None,
  cookies_from_browser: str | None = None,
  on_track: TrackCallback | None = None,
) -> Path:
  """Download every selected track with a chosen video, tag it, and zip the lot.

  Failed tracks are recorded in track.error and listed in errors.txt inside the zip.
  """
  zip_path = Path(zip_path) if zip_path else Path(zip_name(review.title))
  temp_dir = None if work_dir else tempfile.mkdtemp(prefix="playlister-")
  out_dir = Path(work_dir or temp_dir)
  out_dir.mkdir(parents=True, exist_ok=True)

  total = len(review.tracks)
  selected = review.selected_tracks
  files, errors = [], []
  try:
    for i, track in enumerate(selected, start=1):
      try:
        path = download_track(track, out_dir, total, codec, cookiefile, cookies_from_browser)
        track.error = None
        try:
          tag_file(path, track, total, fetch_artwork(track.thumbnail_url))
        except Exception as e:  # untagged audio is still worth keeping
          log.warning("Tagging failed for %s: %s", path.name, e)
        files.append(path)
      except Exception as e:
        log.error("Download failed for %s - %s: %s", track.artist, track.title, e)
        track.error = f"Download failed: {e}"
        errors.append(f"{track.position}. {track.artist} - {track.title}: {e}")
      if on_track:
        on_track(track, i, len(selected))

    skipped = [t for t in review.tracks if t.selected and not t.chosen]
    errors += [f"{t.position}. {t.artist} - {t.title}: no video chosen" for t in skipped]
    return make_zip(files, zip_path, errors)
  finally:
    if temp_dir:
      shutil.rmtree(temp_dir, ignore_errors=True)
