"""Pure ranking logic: given a track and candidate videos, decide which video to download.

Rules (carried over from the original Spotify -> YouTube matcher):
  * The song name must appear fully in the candidate title (punctuation ignored).
  * Remixes are excluded unless the song itself is a remix.
  * Candidates that differ too much in length from the track are excluded.
  * Priority, assessed in order (lower is better):
      1. song name + artist in the title
      2. artist in the channel / artist list
      3. song name + artist in the description (YouTube Data API results only)
      4. anything else that passed the filters
  * Score = priority points + duration closeness + bonuses for official audio (ATV)
    and for the playlist's own video. Candidates are returned best first.

The playlist's own video is never filtered out; it is the reference everything else is compared to.
"""
from __future__ import annotations

import regex

from youtube.models import Candidate, Track

OFFICIAL_AUDIO = "MUSIC_VIDEO_TYPE_ATV"
DEFAULT_DURATION_TOLERANCE = 60  # seconds


# --- text helpers --------------------------------------------------------------------
def create_song_query(song_name: str, song_artist: str) -> str:
  """Search query: keeps letters (incl. accents), digits, spaces, apostrophes and '+'."""
  return regex.sub(r"[^\p{L}\p{N} '\+]+", "", f"{song_name} {song_artist}")


def clean_name(name: str) -> str:
  """Strip everything except letters, digits and spaces."""
  return regex.sub(r"[^\p{L}\p{N} ]+", "", name)


def split_string(string: str) -> list[str]:
  return string.lower().split()


def all_words_in_string(words: str | list[str], target_string: str) -> bool:
  """True if every word (space-separated string or list) is a substring of target_string.

  Both sides are lower-cased and stripped of punctuation the same way, so "it's" matches "its"
  and "Fred again.." matches "Fred again".
  """
  if isinstance(words, str):
    words = split_string(words)
  target = clean_name(target_string).lower()
  cleaned = (clean_name(word).lower() for word in words)
  return all(word in target for word in cleaned if word)


def primary_artist(track: Track) -> str:
  return track.artists[0] if track.artists else ""


# --- filters -------------------------------------------------------------------------
def is_remix(text: str) -> bool:
  return "remix" in text.lower()


def maybe_filter_remixes(song_name: str, candidates: list[Candidate]) -> list[Candidate]:
  if is_remix(song_name):
    return candidates
  return [c for c in candidates if c.source == "own" or not is_remix(c.title)]


def filter_by_title(song_name: str, candidates: list[Candidate]) -> list[Candidate]:
  cleaned = clean_name(song_name)
  return [c for c in candidates if c.source == "own" or all_words_in_string(cleaned, c.title)]


def duration_diff(track: Track, candidate: Candidate) -> int | None:
  if track.duration_seconds is None or candidate.duration_seconds is None:
    return None
  return abs(track.duration_seconds - candidate.duration_seconds)


def filter_by_duration(track: Track, candidates: list[Candidate], tolerance: int = DEFAULT_DURATION_TOLERANCE) -> list[Candidate]:
  """Builds a new list (the old limit_by_length removed items while iterating and skipped some)."""
  result = []
  for candidate in candidates:
    diff = duration_diff(track, candidate)
    if candidate.source == "own" or diff is None or diff <= tolerance:
      result.append(candidate)
  return result


# --- priority & score ----------------------------------------------------------------
def match_full_title(query: str, candidate: Candidate) -> bool:
  return all_words_in_string(query, candidate.title)


def match_artist_channel(artist: str, candidate: Candidate) -> bool:
  if not artist:
    return False
  return all_words_in_string(clean_name(artist), " ".join(candidate.artists))


def match_description(query: str, candidate: Candidate) -> bool:
  return bool(candidate.description) and all_words_in_string(query, candidate.description)


def check_priority(track: Track, candidate: Candidate) -> int:
  artist = primary_artist(track)
  query = create_song_query(track.title, artist)

  if match_full_title(query, candidate):
    return 1
  if match_artist_channel(artist, candidate):
    return 2
  if match_description(query, candidate):
    return 3
  return 4


def score_candidate(track: Track, candidate: Candidate, tolerance: int = DEFAULT_DURATION_TOLERANCE) -> float:
  score = (5 - candidate.priority) * 10  # priority 1 -> 40 ... priority 4 -> 10

  diff = duration_diff(track, candidate)
  if diff is not None:
    score += 10 * max(0.0, 1 - diff / tolerance)

  if candidate.video_type == OFFICIAL_AUDIO:
    score += 10
  if candidate.source == "own":
    score += 5
  return round(score, 2)


def dedupe(candidates: list[Candidate]) -> list[Candidate]:
  """Keep the first occurrence of each video id (pass the playlist's own video first)."""
  seen, result = set(), []
  for candidate in candidates:
    if candidate.video_id not in seen:
      seen.add(candidate.video_id)
      result.append(candidate)
  return result


def rank_candidates(
  track: Track,
  candidates: list[Candidate],
  limit: int = 5,
  tolerance: int = DEFAULT_DURATION_TOLERANCE,
) -> list[Candidate]:
  filtered = dedupe(candidates)
  filtered = maybe_filter_remixes(track.title, filtered)
  filtered = filter_by_title(track.title, filtered)
  filtered = filter_by_duration(track, filtered, tolerance)

  for candidate in filtered:
    candidate.priority = check_priority(track, candidate)
    candidate.score = score_candidate(track, candidate, tolerance)

  # sorted() is stable, so equal scores keep the search engine's order
  return sorted(filtered, key=lambda c: c.score, reverse=True)[:limit]
