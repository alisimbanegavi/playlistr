"""Gather candidate videos for a track and rank them (see matching.py for the rules)."""
from __future__ import annotations

import logging

import requests
from ytmusicapi import YTMusic

from youtube.matching import create_song_query, primary_artist, rank_candidates
from youtube.models import Candidate, Track

log = logging.getLogger(__name__)

YOUTUBE_API_URL = "https://www.googleapis.com/youtube/v3"


def own_candidate(track: Track) -> Candidate | None:
  if not track.video_id:
    return None
  return Candidate(
    video_id=track.video_id,
    title=track.title,
    artists=list(track.artists),
    duration_seconds=track.duration_seconds,
    source="own",
    video_type=track.video_type,
  )


def candidate_from_ytmusic(result: dict, source: str) -> Candidate | None:
  if not result.get("videoId") or not result.get("title"):
    return None
  return Candidate(
    video_id=result["videoId"],
    title=result["title"],
    artists=[a["name"] for a in result.get("artists") or [] if a.get("name")],
    duration_seconds=result.get("duration_seconds"),
    source=source,
    video_type=result.get("videoType"),
  )


def ytmusic_candidates(ytm: YTMusic, query: str, per_filter: int = 5) -> list[Candidate]:
  candidates = []
  for search_filter, source in (("songs", "ytm_song"), ("videos", "ytm_video")):
    # ytmusicapi treats limit as a minimum, so slice ourselves
    for result in ytm.search(query, filter=search_filter, limit=per_filter)[:per_filter]:
      candidate = candidate_from_ytmusic(result, source)
      if candidate:
        candidates.append(candidate)
  return candidates


# --- optional YouTube Data API source (the original search) -----------------------------
def _parse_iso_duration(duration: str) -> int:
  import isodate  # only needed for this source

  return int(isodate.parse_duration(duration).total_seconds())


def data_api_candidates(query: str, api_key: str, api_url: str = YOUTUBE_API_URL, max_results: int = 15) -> list[Candidate]:
  """Costs ~100 quota units per call. Durations are fetched in one batched videos call."""
  response = requests.get(f"{api_url}/search", params={
    "key": api_key, "part": "snippet", "q": query, "type": "video", "order": "relevance", "maxResults": max_results,
  })
  if response.status_code != 200:
    log.warning("YouTube Data API search failed (%s) for %r", response.status_code, query)
    return []

  items = [i for i in response.json().get("items", []) if i.get("id", {}).get("videoId")]
  if not items:
    return []

  ids = [i["id"]["videoId"] for i in items]
  details = requests.get(f"{api_url}/videos", params={"key": api_key, "part": "contentDetails", "id": ",".join(ids)}).json()
  durations = {v["id"]: _parse_iso_duration(v["contentDetails"]["duration"]) for v in details.get("items", [])}

  return [
    Candidate(
      video_id=i["id"]["videoId"],
      title=i["snippet"]["title"],
      artists=[i["snippet"].get("channelTitle", "")],
      description=i["snippet"].get("description", ""),
      duration_seconds=durations.get(i["id"]["videoId"]),
      source="data_api",
    )
    for i in items
  ]


# --- entry point ---------------------------------------------------------------------
def find_candidates(
  ytm: YTMusic,
  track: Track,
  limit: int = 5,
  data_api_key: str | None = None,
  data_api_url: str = YOUTUBE_API_URL,
) -> list[Candidate]:
  """Ranked candidates for a track: its own video plus YT Music (and optionally Data API) search results."""
  query = create_song_query(track.title, primary_artist(track))

  candidates = []
  if own := own_candidate(track):
    candidates.append(own)
  candidates += ytmusic_candidates(ytm, query)
  if data_api_key:
    candidates += data_api_candidates(query, data_api_key, data_api_url)

  ranked = rank_candidates(track, candidates, limit=limit)
  if not ranked:
    log.warning("No match for %s - %s (query %r)", track.artist, track.title, query)
  return ranked


def match_track(ytm: YTMusic, track: Track, **kwargs) -> Track:
  """Fill track.candidates and track.chosen in place."""
  try:
    track.candidates = find_candidates(ytm, track, **kwargs)
    track.chosen = track.candidates[0] if track.candidates else None
    track.error = None if track.chosen else "No matching video found"
  except Exception as e:  # one bad track should not sink the playlist
    log.exception("Matching failed for %s", track.title)
    track.error = f"Matching failed: {e}"
  return track
