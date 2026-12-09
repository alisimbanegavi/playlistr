# Playlister

Download a YouTube Music playlist as a zip of audio files tagged with title, artist, album, track number and artwork.

## Setup

1. Install the system tools:
   - **ffmpeg**, for audio extraction: `winget install ffmpeg`
   - **Deno**, the JS runtime yt-dlp needs for YouTube: `winget install DenoLand.Deno`
2. Install the Python packages: `pip install -r requirements-dev.txt`
3. Copy `.env.example` to `.env` and fill in only what you use.

## Usage

Fetching and downloading are separate steps, so you can review the matches in between:

```
python main.py fetch "https://music.youtube.com/playlist?list=PL..." -o review.json
# edit review.json: set "selected": false to drop a track, or copy one of its "candidates" into "chosen"
python main.py download review.json -o my_playlist.zip
```

`python main.py run <playlist>` does both steps at once. Options:

- `--codec m4a` picks the audio format.
- `--cookies cookies.txt` passes YouTube cookies to yt-dlp, if YouTube asks it to sign in.
- `--data-api` also searches with the YouTube Data API. It needs `YOUTUBE_API_KEY` in `.env`.

### Private playlists (`--auth`)

- **Browser headers:** sign in at music.youtube.com and open dev tools → Network. Copy the request headers of a `browse` request, then run `python -c "from youtube.auth import headers_from_raw; import json,sys; print(json.dumps(headers_from_raw(sys.stdin.read())))" > browser.json` and paste the headers in.
- **OAuth:** set `OAUTH_CLIENT_ID` and `OAUTH_CLIENT_SECRET` in `.env`. Use a Google Cloud client of type "TV and Limited Input devices". Then run `ytmusicapi oauth`, which writes `oauth.json`.

## Tests

```
pytest          # unit tests: no network, no .env
pytest --live   # also hits YouTube Music / Spotify and downloads audio (needs ffmpeg, Deno, .env)
```

## Layout

- `youtube/`: auth, playlist fetch, candidate search, matching rules, download and tagging, zip
- `pipeline.py`: `fetch_and_match` → `Review` → `download_review` → zip. Both the CLI and the future API use it.
- `spotify/`: the earlier Spotify source. Kept, but nothing in `youtube/` depends on it.
