"""Playlister CLI: download a YouTube Music playlist as a zip of tagged audio files.

  python main.py fetch <playlist url|id> [--auth FILE] [-o review.json]
  python main.py download review.json [--codec mp3] [--cookies cookies.txt] [-o out.zip]
  python main.py run <playlist url|id> [...]      # fetch + download, no review step

Between fetch and download you can edit review.json: set "selected": false to drop a track,
or replace a track's "chosen" with one of its "candidates" (or just {"video_id": "..."}).
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from pipeline import download_review, fetch_and_match
from youtube.auth import build_ytmusic
from youtube.models import Review, Track


def print_match(track: Track, index: int, total: int) -> None:
  if track.chosen:
    print(f"[{index}/{total}] {track.artist} - {track.title}  ->  {track.chosen.title} ({track.chosen.url}, score {track.chosen.score})")
  else:
    print(f"[{index}/{total}] {track.artist} - {track.title}  ->  NO MATCH")


def print_download(track: Track, index: int, total: int) -> None:
  status = f"FAILED: {track.error}" if track.error else "ok"
  print(f"[{index}/{total}] {track.artist} - {track.title}: {status}")


def do_fetch(args) -> Review:
  ytm = build_ytmusic(args.auth)
  data_api_key = os.getenv("YOUTUBE_API_KEY") if args.data_api else None
  return fetch_and_match(ytm, args.playlist, data_api_key=data_api_key, on_track=print_match)


def do_download(args, review: Review) -> Path:
  zip_path = download_review(
    review,
    zip_path=args.output if args.output else None,
    codec=args.codec,
    cookiefile=args.cookies,
    cookies_from_browser=args.browser,
    on_track=print_download,
  )
  print(f"\nSaved {zip_path}")
  return zip_path


def cmd_fetch(args) -> None:
  review = do_fetch(args)
  out = Path(args.output or "review.json")
  out.write_text(json.dumps(review.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
  unmatched = sum(1 for t in review.tracks if not t.chosen)
  print(f"\nWrote {out} ({len(review.tracks)} tracks, {unmatched} unmatched). Edit it, then run: python main.py download {out}")


def cmd_download(args) -> None:
  review = Review.from_dict(json.loads(Path(args.review).read_text(encoding="utf-8")))
  do_download(args, review)


def cmd_run(args) -> None:
  do_download(args, do_fetch(args))


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(description="Download a YouTube Music playlist as a zip of tagged audio files.")
  parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
  sub = parser.add_subparsers(dest="command", required=True)

  fetch_opts = argparse.ArgumentParser(add_help=False)
  fetch_opts.add_argument("playlist", help="playlist URL or id")
  fetch_opts.add_argument("--auth", help="browser.json or oauth.json (omit for public playlists)")
  fetch_opts.add_argument("--data-api", action="store_true", help="also search via the YouTube Data API (YOUTUBE_API_KEY)")

  download_opts = argparse.ArgumentParser(add_help=False)
  download_opts.add_argument("--codec", default="mp3", help="mp3 (default), m4a, opus, flac, wav")
  download_opts.add_argument("--cookies", help="cookies.txt for yt_dlp")
  download_opts.add_argument("--browser", default=os.getenv("BROWSER") or None, help="borrow cookies from this local browser")

  p = sub.add_parser("fetch", parents=[fetch_opts], help="fetch + match, write review.json")
  p.add_argument("-o", "--output", help="review file (default review.json)")
  p.set_defaults(func=cmd_fetch)

  p = sub.add_parser("download", parents=[download_opts], help="download a review.json into a zip")
  p.add_argument("review", help="review.json from the fetch step")
  p.add_argument("-o", "--output", help="zip path (default '<playlist title>.zip')")
  p.set_defaults(func=cmd_download)

  p = sub.add_parser("run", parents=[fetch_opts, download_opts], help="fetch + match + download in one go")
  p.add_argument("-o", "--output", help="zip path (default '<playlist title>.zip')")
  p.set_defaults(func=cmd_run)
  return parser


def main(argv: list[str] | None = None) -> None:
  load_dotenv()
  if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1252
  args = build_parser().parse_args(argv)
  logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
  args.func(args)


if __name__ == "__main__":
  sys.exit(main())
