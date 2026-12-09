from youtube.matching import (
  all_words_in_string,
  check_priority,
  clean_name,
  create_song_query,
  filter_by_duration,
  filter_by_title,
  maybe_filter_remixes,
  rank_candidates,
)
from youtube.models import Candidate, Track


def make_track(title, artists, duration=200, video_id=None, video_type=None):
  return Track(position=1, title=title, artists=artists, duration_seconds=duration, video_id=video_id, video_type=video_type)


def cand(video_id, title, artists=(), duration=200, source="ytm_video", video_type=None, description=""):
  return Candidate(video_id=video_id, title=title, artists=list(artists), duration_seconds=duration,
                   source=source, video_type=video_type, description=description)


# --- text helpers (cases from dreamfloor_videos.txt and the old experiments) --------------
def test_create_song_query_keeps_accents_apostrophes_and_plus():
  assert create_song_query("Bahía", "Jarami") == "Bahía Jarami"
  assert create_song_query("Don't Stop (Remix)", "A+B") == "Don't Stop Remix A+B"


def test_clean_name_strips_punctuation():
  assert clean_name("Homies (feat. Henry Wu)") == "Homies feat Henry Wu"
  assert clean_name("Fred again..") == "Fred again"


def test_all_words_in_string_accepts_string_or_list_and_ignores_case():
  assert all_words_in_string("fool on the hill", "Coastal - Fool On The Hill (coastal conversion)")
  assert all_words_in_string(["FOOL", "hill"], "coastal - fool on the hill")
  assert not all_words_in_string("fool on the mountain", "coastal - fool on the hill")


def test_punctuation_is_ignored_on_both_sides():
  # regression from BOUNCY MIX: artist "it's murph" never matched itself, so the official audio lost
  assert all_words_in_string("its murph", "it's murph, Liv Grace Blue")
  assert all_words_in_string("it's murph", "its murph")
  track = make_track("World On Fire", ["it's murph", "Liv Grace Blue"])
  assert check_priority(track, cand("own", "World On Fire", ["it's murph", "Liv Grace Blue"])) == 2


def test_feat_title_matches_video_title_with_different_layout():
  # dreamfloor: "Homies (feat. Henry Wu)" matched "Fred again.. feat. Henry Wu - Homies"
  videos = [cand("a", "Fred again.. feat. Henry Wu - Homies")]
  assert filter_by_title("Homies (feat. Henry Wu)", videos) == videos


# --- filters -------------------------------------------------------------------------
def test_remixes_excluded_unless_song_is_a_remix():
  # from the old experiment search_video("tennis court flume remix", "lorde")
  videos = [cand("a", "Lorde - Tennis Court"), cand("b", "Tennis Court (Flume Remix)")]
  assert [v.video_id for v in maybe_filter_remixes("Tennis Court", videos)] == ["a"]
  assert [v.video_id for v in maybe_filter_remixes("Tennis Court (Flume Remix)", videos)] == ["a", "b"]


def test_own_video_survives_every_filter():
  track = make_track("Song", ["Artist"], duration=100)
  own = cand("own", "Totally different remix", duration=999, source="own")
  assert maybe_filter_remixes(track.title, [own]) == [own]
  assert filter_by_title(track.title, [own]) == [own]
  assert filter_by_duration(track, [own]) == [own]


def test_filter_by_duration_does_not_skip_items():
  # regression: old limit_by_length removed items while iterating, so a too-long video
  # right after another too-long video was skipped and kept
  track = make_track("Song", ["Artist"], duration=200)
  videos = [cand("long1", "Song", duration=900), cand("long2", "Song", duration=901), cand("ok", "Song", duration=210)]
  assert [v.video_id for v in filter_by_duration(track, videos)] == ["ok"]


def test_filter_by_duration_rejects_too_short_and_keeps_unknown():
  track = make_track("Song", ["Artist"], duration=200)
  videos = [cand("short", "Song", duration=30), cand("unknown", "Song", duration=None)]
  assert [v.video_id for v in filter_by_duration(track, videos)] == ["unknown"]


# --- priority & ranking --------------------------------------------------------------
def test_priorities():
  track = make_track("Fool on the Hill", ["Coastal"])
  assert check_priority(track, cand("a", "Coastal - fool on the hill (coastal conversion)")) == 1
  assert check_priority(track, cand("b", "Fool on the Hill", artists=["Coastal"])) == 2
  assert check_priority(track, cand("c", "Fool on the Hill", artists=["Uploader"], description="by Coastal fool on the hill")) == 3
  assert check_priority(track, cand("d", "Fool on the Hill", artists=["Uploader"])) == 4


def test_rank_prefers_official_audio_with_matching_length():
  track = make_track("Lost", ["Guest Who", "Kate Wild"], duration=178, video_id="own", video_type="MUSIC_VIDEO_TYPE_OMV")
  candidates = [
    cand("own", "Lost", ["Guest Who", "Kate Wild"], 178, source="own", video_type="MUSIC_VIDEO_TYPE_OMV"),
    cand("atv", "Lost", ["Guest Who", "Kate Wild"], 178, source="ytm_song", video_type="MUSIC_VIDEO_TYPE_ATV"),
    cand("ugc", "Lost (sped up)", ["random"], 150),
  ]
  ranked = rank_candidates(track, candidates)
  assert [c.video_id for c in ranked] == ["atv", "own", "ugc"]
  assert all(c.priority and c.score is not None for c in ranked)


def test_rank_own_official_audio_wins_and_duplicates_collapse():
  track = make_track("Lost", ["Guest Who"], duration=178, video_id="x", video_type="MUSIC_VIDEO_TYPE_ATV")
  candidates = [
    cand("x", "Lost", ["Guest Who"], 178, source="own", video_type="MUSIC_VIDEO_TYPE_ATV"),
    cand("x", "Lost", ["Guest Who"], 178, source="ytm_song", video_type="MUSIC_VIDEO_TYPE_ATV"),
    cand("y", "Guest Who - Lost (Official Video)", ["Guest Who"], 200),
  ]
  ranked = rank_candidates(track, candidates)
  assert [c.video_id for c in ranked] == ["x", "y"]
  assert ranked[0].source == "own"


def test_rank_respects_limit_and_drops_non_matches():
  track = make_track("Starboy", ["The Weeknd"], duration=230)
  candidates = [cand(str(i), f"The Weeknd - Starboy {i}", duration=230) for i in range(8)]
  candidates.append(cand("other", "Blinding Lights", duration=230))
  ranked = rank_candidates(track, candidates, limit=5)
  assert len(ranked) == 5
  assert "other" not in [c.video_id for c in ranked]
