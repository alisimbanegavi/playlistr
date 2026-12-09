from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from youtube import download
from youtube.models import Candidate, Track


def make_track(**overrides):
  data = dict(position=3, title="Fool on the Hill", artists=["Coastal"], album="Fool on the Hill",
              duration_seconds=185, chosen=Candidate(video_id="BXge68gCLVA", title="Coastal - fool on the hill"))
  data.update(overrides)
  return Track(**data)


def test_track_filename_is_numbered_and_sanitised():
  track = make_track(title='What/Is "This"?', artists=["A", "B"])
  name = download.track_filename(track, total=12)
  assert name.startswith("03 - A, B - What")
  assert not any(ch in name for ch in '/\\:*?"<>|')


@pytest.mark.parametrize("codec", ["mp3", "m4a"])
def test_build_ydl_opts_codec(codec):
  opts = download.build_ydl_opts("out/%(ext)s", codec=codec)
  assert opts["postprocessors"][0]["preferredcodec"] == codec
  assert opts["format"] == "bestaudio/best"
  assert opts["noplaylist"] is True


def test_build_ydl_opts_cookiefile_beats_browser():
  opts = download.build_ydl_opts("t", cookiefile="cookies.txt", cookies_from_browser="chrome")
  assert opts["cookiefile"] == "cookies.txt"
  assert "cookiesfrombrowser" not in opts
  assert download.build_ydl_opts("t", cookies_from_browser="firefox")["cookiesfrombrowser"] == ("firefox",)


@patch("youtube.download.YoutubeDL")
def test_download_track_uses_final_postprocessed_path(mock_ydl_cls, tmp_path):
  # from the old experiment: download BXge68gCLVA as 'coastal_fool_on_the_hill'
  final = tmp_path / "03 - Coastal - Fool on the Hill.mp3"
  final.write_bytes(b"audio")
  ydl = MagicMock()
  ydl.extract_info.return_value = {"requested_downloads": [{"filepath": str(final)}]}
  mock_ydl_cls.return_value.__enter__.return_value = ydl

  path = download.download_track(make_track(), tmp_path, total=10)

  assert path == final
  ydl.extract_info.assert_called_once_with("https://www.youtube.com/watch?v=BXge68gCLVA", download=True)
  opts = mock_ydl_cls.call_args.args[0]
  assert opts["outtmpl"] == str(tmp_path / "03 - Coastal - Fool on the Hill.%(ext)s")


def test_download_track_escapes_percent_in_template(tmp_path):
  with patch("youtube.download.YoutubeDL") as mock_ydl_cls:
    mock_ydl_cls.return_value.__enter__.return_value.extract_info.side_effect = RuntimeError("stop")
    with pytest.raises(RuntimeError):
      download.download_track(make_track(title="100% Pure"), tmp_path, total=10)
    assert "100%% Pure" in mock_ydl_cls.call_args.args[0]["outtmpl"]


def test_download_track_requires_a_chosen_video(tmp_path):
  with pytest.raises(ValueError):
    download.download_track(make_track(chosen=None), tmp_path, total=1)


@patch("youtube.download.music_tag.load_file")
def test_tag_file_sets_metadata(mock_load):
  tags = {}
  mock_load.return_value = MagicMock(__setitem__=lambda self, k, v: tags.__setitem__(k, v))
  track = make_track(artists=["Lorde", "Flume"], year="2013")

  download.tag_file("x.mp3", track, total=10, artwork=b"img")

  assert tags["tracktitle"] == "Fool on the Hill"
  assert tags["artist"] == "Lorde, Flume"
  assert tags["albumartist"] == "Lorde"
  assert tags["album"] == "Fool on the Hill"
  assert tags["year"] == "2013"
  assert tags["tracknumber"] == 3 and tags["totaltracks"] == 10
  assert tags["artwork"] == b"img"
  assert tags["comment"] == "https://www.youtube.com/watch?v=BXge68gCLVA"
  mock_load.return_value.save.assert_called_once()


@pytest.mark.live
@pytest.mark.parametrize("codec", ["mp3", "m4a"])
def test_live_download_and_tag(tmp_path, codec):
  import music_tag

  track = make_track()
  path = download.download_track(track, tmp_path, total=10, codec=codec)
  download.tag_file(path, track, total=10)

  assert path.suffix == f".{codec}" and path.stat().st_size > 0
  tags = music_tag.load_file(str(path))
  assert str(tags["tracktitle"]) == "Fool on the Hill"
  assert str(tags["artist"]) == "Coastal"
