"""Data model shared by the CLI review file and the future UI/API.

A ``Review`` is everything the user needs to decide what gets downloaded: the playlist,
its tracks, and for each track a ranked list of candidate videos plus the chosen one.
It round-trips through JSON via ``to_dict`` / ``from_dict``.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


def video_url(video_id: str) -> str:
  return f"https://www.youtube.com/watch?v={video_id}"


@dataclass
class Candidate:
  video_id: str
  title: str = ""
  artists: list[str] = field(default_factory=list)  # channel name for Data API results
  duration_seconds: int | None = None
  source: str = "ytm_video"  # own | ytm_song | ytm_video | data_api | custom
  video_type: str | None = None  # e.g. MUSIC_VIDEO_TYPE_ATV (official audio)
  description: str = ""
  priority: int | None = None  # 1 (best) .. 4, see matching.py
  score: float | None = None  # higher is better

  @property
  def url(self) -> str:
    return video_url(self.video_id)

  def to_dict(self) -> dict:
    return {**asdict(self), "url": self.url}

  @classmethod
  def from_dict(cls, data: dict) -> Candidate:
    data = {k: v for k, v in data.items() if k != "url"}
    return cls(**data)


@dataclass
class Track:
  position: int
  title: str
  artists: list[str] = field(default_factory=list)
  album: str | None = None
  year: str | None = None
  duration_seconds: int | None = None
  video_id: str | None = None  # the playlist's own videoId
  video_type: str | None = None
  thumbnail_url: str | None = None
  selected: bool = True
  chosen: Candidate | None = None
  candidates: list[Candidate] = field(default_factory=list)
  error: str | None = None

  @property
  def artist(self) -> str:
    return ", ".join(self.artists)

  def to_dict(self) -> dict:
    data = asdict(self)
    data["chosen"] = self.chosen.to_dict() if self.chosen else None
    data["candidates"] = [c.to_dict() for c in self.candidates]
    return data

  @classmethod
  def from_dict(cls, data: dict) -> Track:
    data = dict(data)
    chosen = data.pop("chosen", None)
    candidates = data.pop("candidates", [])
    return cls(
      **data,
      chosen=Candidate.from_dict(chosen) if chosen else None,
      candidates=[Candidate.from_dict(c) for c in candidates],
    )


@dataclass
class Review:
  playlist_id: str
  title: str
  tracks: list[Track] = field(default_factory=list)

  @property
  def selected_tracks(self) -> list[Track]:
    return [t for t in self.tracks if t.selected and t.chosen]

  def to_dict(self) -> dict:
    return {
      "playlist_id": self.playlist_id,
      "title": self.title,
      "tracks": [t.to_dict() for t in self.tracks],
    }

  @classmethod
  def from_dict(cls, data: dict) -> Review:
    return cls(
      playlist_id=data["playlist_id"],
      title=data["title"],
      tracks=[Track.from_dict(t) for t in data["tracks"]],
    )
