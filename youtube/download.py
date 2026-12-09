"""Download a track's chosen video as audio with yt_dlp and tag it with music_tag.

Needs ffmpeg on PATH (audio extraction) and a JS runtime such as Deno (YouTube challenges).
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

import music_tag
import requests
from yt_dlp import YoutubeDL
from yt_dlp.utils import sanitize_filename

from youtube.matching import primary_artist
from youtube.models import Track

log = logging.getLogger(__name__)

ProgressHook = Callable[[dict], None]


def track_filename(track: Track, total: int) -> str:
  width = max(2, len(str(total)))
  name = f"{track.position:0{width}d} - {track.artist} - {track.title}"
  return sanitize_filename(name, restricted=False)


def build_ydl_opts(
  out_template: str,
  codec: str = "mp3",
  cookiefile: str | None = None,
  cookies_from_browser: str | None = None,
  progress_hooks: list[ProgressHook] | None = None,
) -> dict:
  opts = {
    "format": "bestaudio/best",
    "outtmpl": out_template,
    "postprocessors": [{
      "key": "FFmpegExtractAudio",
      "preferredcodec": codec,  # mp3 | m4a | opus | flac | wav ...
      "preferredquality": "192",
    }],
    "noplaylist": True,
    "quiet": True,
    "noprogress": True,
    "progress_hooks": progress_hooks or [],
  }
  # cookiefile works anywhere (e.g. uploaded by a UI user); browser cookies only make sense locally
  if cookiefile:
    opts["cookiefile"] = cookiefile
  elif cookies_from_browser:
    opts["cookiesfrombrowser"] = (cookies_from_browser,)
  return opts


def download_track(
  track: Track,
  out_dir: str | Path,
  total: int,
  codec: str = "mp3",
  cookiefile: str | None = None,
  cookies_from_browser: str | None = None,
  on_progress: ProgressHook | None = None,
) -> Path:
  """Download track.chosen to out_dir and return the final audio file path. Raises on failure."""
  if not track.chosen:
    raise ValueError(f"No video chosen for {track.title}")

  out_dir = Path(out_dir)
  out_dir.mkdir(parents=True, exist_ok=True)
  base = track_filename(track, total).replace("%", "%%")  # % is special in yt_dlp templates

  opts = build_ydl_opts(
    str(out_dir / f"{base}.%(ext)s"), codec, cookiefile, cookies_from_browser,
    [on_progress] if on_progress else None,
  )
  with YoutubeDL(opts) as ydl:
    info = ydl.extract_info(track.chosen.url, download=True)

  downloads = info.get("requested_downloads") or []
  path = Path(downloads[0]["filepath"]) if downloads and downloads[0].get("filepath") else out_dir / f"{track_filename(track, total)}.{codec}"
  if not path.exists():
    raise FileNotFoundError(f"yt_dlp finished but {path} is missing")
  return path


def fetch_artwork(url: str | None) -> bytes | None:
  if not url:
    return None
  try:
    response = requests.get(url, timeout=15)
    response.raise_for_status()
    return response.content
  except requests.RequestException as e:
    log.warning("Could not fetch artwork %s: %s", url, e)
    return None


def tag_file(path: str | Path, track: Track, total: int, artwork: bytes | None = None) -> None:
  tags = music_tag.load_file(str(path))
  tags["tracktitle"] = track.title
  tags["artist"] = track.artist
  tags["albumartist"] = primary_artist(track)
  if track.album:
    tags["album"] = track.album
  if track.year:
    tags["year"] = track.year
  tags["tracknumber"] = track.position
  tags["totaltracks"] = total
  if track.chosen:
    tags["comment"] = track.chosen.url
  if artwork:
    tags["artwork"] = artwork
  tags.save()
