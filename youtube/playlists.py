"""Fetch a YouTube Music playlist and turn its tracks into ``Track`` objects."""
from __future__ import annotations

import logging
from urllib.parse import parse_qs, urlparse

from ytmusicapi import YTMusic

from youtube.models import Track

log = logging.getLogger(__name__)


def parse_playlist_id(url_or_id: str) -> str:
  """Accepts a bare playlist id, a ``?list=`` URL (music.youtube.com or youtube.com) or a browse URL."""
  value = url_or_id.strip()
  if "://" not in value and "/" not in value:
    playlist_id = value
  else:
    parsed = urlparse(value if "://" in value else f"https://{value}")
    list_param = parse_qs(parsed.query).get("list")
    if list_param:
      playlist_id = list_param[0]
    elif "/browse/" in parsed.path:
      playlist_id = parsed.path.rsplit("/", 1)[-1]
    else:
      raise ValueError(f"Could not find a playlist id in {url_or_id!r}")

  # Browse ids are the playlist id prefixed with VL
  if playlist_id.startswith("VL"):
    playlist_id = playlist_id[2:]
  return playlist_id


def largest_thumbnail(thumbnails: list[dict] | None) -> str | None:
  if not thumbnails:
    return None
  return max(thumbnails, key=lambda t: t.get("width") or 0)["url"]


def track_from_ytmusic(raw: dict, position: int) -> Track | None:
  title = raw.get("title")
  if not title:
    return None

  album = raw.get("album") or {}
  return Track(
    position=position,
    title=title,
    artists=[a["name"] for a in raw.get("artists") or [] if a.get("name")],
    album=album.get("name"),
    year=raw.get("year"),
    duration_seconds=raw.get("duration_seconds"),
    video_id=raw.get("videoId") if raw.get("isAvailable", True) else None,
    video_type=raw.get("videoType"),
    thumbnail_url=largest_thumbnail(raw.get("thumbnails")),
  )


def tracks_from_playlist(playlist: dict) -> list[Track]:
  tracks = []
  for raw in playlist.get("tracks", []):
    track = track_from_ytmusic(raw, position=len(tracks) + 1)
    if track:
      tracks.append(track)
    else:
      log.warning("Skipping track without a title: %s", raw.get("videoId"))
  return tracks


def fetch_playlist(ytm: YTMusic, url_or_id: str) -> tuple[str, str, list[Track]]:
  """Returns (playlist_id, playlist_title, tracks). ``limit=None`` fetches every track, not just 100."""
  playlist_id = parse_playlist_id(url_or_id)
  playlist = ytm.get_playlist(playlist_id, limit=None)
  tracks = tracks_from_playlist(playlist)
  log.info("Fetched %d tracks from playlist %r", len(tracks), playlist.get("title"))
  return playlist_id, playlist.get("title") or playlist_id, tracks
