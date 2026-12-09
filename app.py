"""HTTP API for the Playlister web page (fetch + match + review only, no downloading).

Stateless on purpose: every request stands alone, and matching happens one track per request,
so it fits serverless time limits (Vercel) and the page can show real progress.

Run locally:  uvicorn app:app --reload --port 8000
Deploys on Vercel as-is (zero-config FastAPI picks up ``app`` from app.py).

Only the lightweight youtube.* modules are imported here, never pipeline/download, so a request
never loads yt-dlp.
"""
from __future__ import annotations

import logging
import os
import re
from urllib.parse import parse_qs, urlparse

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from youtube.auth import build_ytmusic
from youtube.models import Candidate, Track
from youtube.playlists import fetch_playlist, largest_thumbnail, parse_playlist_id
from youtube.search import _parse_iso_duration, match_track

log = logging.getLogger(__name__)

MAX_TRACKS = int(os.getenv("PLAYLISTR_MAX_TRACKS", "300"))
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be", "www.youtu.be"}
TOPIC_SUFFIX = " - Topic"

app = FastAPI(title="Playlistr API")
app.add_middleware(
  CORSMiddleware,
  # The site normally reaches this API through its own proxy (same origin); CORS is the fallback.
  allow_origins=[o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",") if o.strip()],
  allow_methods=["GET", "POST"],
  allow_headers=["Content-Type"],
)


def ytmusic():
  """Unauthenticated client: public playlists and search only. User tokens never reach this API."""
  return build_ytmusic(None)


def check_size(tracks: list) -> None:
  if len(tracks) > MAX_TRACKS:
    raise HTTPException(400, f"Playlist has {len(tracks)} tracks; the limit is {MAX_TRACKS}.")


# --- request bodies -------------------------------------------------------------------
class PlaylistRequest(BaseModel):
  playlist: str = Field(min_length=1, max_length=500)


class DataApiRequest(BaseModel):
  """What the browser fetched from the YouTube Data API with the visitor's own token."""
  title: str = ""
  items: list[dict] = Field(default_factory=list, max_length=1000)  # playlistItems resources
  videos: list[dict] = Field(default_factory=list, max_length=1000)  # videos resources (snippet, contentDetails)


class MatchRequest(BaseModel):
  track: dict


class VideoRequest(BaseModel):
  url: str = Field(min_length=1, max_length=500)


# --- endpoints ------------------------------------------------------------------------
@app.get("/health")
def health() -> dict:
  return {"ok": True}


@app.post("/playlist")
def playlist(body: PlaylistRequest) -> dict:
  try:
    parse_playlist_id(body.playlist)
  except ValueError:
    raise HTTPException(400, "Not a YouTube Music playlist URL.")

  try:
    playlist_id, title, tracks = fetch_playlist(ytmusic(), body.playlist)
  except Exception:  # ytmusicapi raises assorted errors for private/missing playlists
    log.info("Playlist not accessible: %r", body.playlist, exc_info=True)
    raise HTTPException(404, "Unable to access this playlist.")

  check_size(tracks)
  return {"playlist_id": playlist_id, "title": title, "tracks": [t.to_dict() for t in tracks]}


def artist_from_channel(channel: str) -> str:
  return channel[: -len(TOPIC_SUFFIX)] if channel.endswith(TOPIC_SUFFIX) else channel


def tracks_from_data_api(items: list[dict], videos: list[dict]) -> list[Track]:
  """Turn Data API playlistItems (+ their videos) into Tracks. Deleted/private videos are skipped."""
  by_id = {v.get("id"): v for v in videos if v.get("id")}
  tracks = []
  for item in items:
    snippet = item.get("snippet") or {}
    video_id = (item.get("contentDetails") or {}).get("videoId") or (snippet.get("resourceId") or {}).get("videoId")
    video = by_id.get(video_id)
    channel = snippet.get("videoOwnerChannelTitle")
    if not video or not channel:  # deleted or private videos have neither
      continue

    duration = (video.get("contentDetails") or {}).get("duration")
    thumbnails = (video.get("snippet") or snippet).get("thumbnails") or {}
    tracks.append(Track(
      position=len(tracks) + 1,
      title=(video.get("snippet") or {}).get("title") or snippet.get("title", ""),
      artists=[artist_from_channel(channel)],
      duration_seconds=_parse_iso_duration(duration) if duration else None,
      video_id=video_id,
      # "Artist - Topic" channels hold YouTube Music's auto-generated official audio
      video_type="MUSIC_VIDEO_TYPE_ATV" if channel.endswith(TOPIC_SUFFIX) else None,
      thumbnail_url=largest_thumbnail(list(thumbnails.values())),
    ))
  return tracks


@app.post("/tracks/from-youtube")
def tracks_from_youtube(body: DataApiRequest) -> dict:
  tracks = tracks_from_data_api(body.items, body.videos)
  check_size(tracks)
  return {"title": body.title, "tracks": [t.to_dict() for t in tracks]}


@app.post("/match")
def match(body: MatchRequest) -> dict:
  try:
    track = Track.from_dict(body.track)
  except (TypeError, ValueError, KeyError):
    raise HTTPException(400, "Invalid track.")
  return match_track(ytmusic(), track).to_dict()


def parse_video_id(url: str) -> str | None:
  value = url.strip()
  if VIDEO_ID.match(value):
    return value
  parsed = urlparse(value if "://" in value else f"https://{value}")
  host = (parsed.hostname or "").lower()
  if host not in YOUTUBE_HOSTS:
    return None
  if host.endswith("youtu.be"):
    candidate = parsed.path.lstrip("/").split("/")[0]
  elif parsed.path.startswith(("/shorts/", "/embed/", "/live/")):
    candidate = parsed.path.split("/")[2] if len(parsed.path.split("/")) > 2 else ""
  else:
    candidate = (parse_qs(parsed.query).get("v") or [""])[0]
  return candidate if VIDEO_ID.match(candidate) else None


@app.post("/video")
def video(body: VideoRequest) -> dict:
  video_id = parse_video_id(body.url)
  if not video_id:
    raise HTTPException(404, "YouTube URL not found.")

  try:
    song = ytmusic().get_song(video_id)
  except Exception:
    log.info("get_song failed for %s", video_id, exc_info=True)
    raise HTTPException(404, "YouTube URL not found.")

  details = song.get("videoDetails") or {}
  status = (song.get("playabilityStatus") or {}).get("status")
  if not details.get("title") or status == "ERROR":
    raise HTTPException(404, "YouTube URL not found.")

  length = details.get("lengthSeconds")
  return Candidate(
    video_id=video_id,
    title=details["title"],
    artists=[details["author"]] if details.get("author") else [],
    duration_seconds=int(length) if length else None,
    source="custom",
    video_type=details.get("musicVideoType"),
  ).to_dict()
