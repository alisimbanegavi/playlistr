import json
import os

from dotenv import load_dotenv
from requests import get

from spotify.auth import spotify_get_auth_header
from spotify.songs import get_song_metadata

load_dotenv()

spotify_api_url = os.getenv("SPOTIFY_API_URL")
username = os.getenv("SPOTIFY_USERNAME")


# GET MY PLAYLISTS --------------------------------------------
def get_playlists():
  url = f"{spotify_api_url}/users/{username}/playlists"
  result = get(url, headers=spotify_get_auth_header())
  return json.loads(result.content)['items']

# GET PLAYLIST SONGS --------------------------------------------
def get_playlist_songs(playlist_id):
  url = f"{spotify_api_url}/playlists/{playlist_id}/items"
  result = get(url, headers=spotify_get_auth_header())

  if result.status_code == 200:
    return json.loads(result.content)['items']

  print(f"There ain't no songs in the playlist with the id {playlist_id} here bruv")
  return None

def list_playlist_songs(playlist_id):
  playlist_songs = get_playlist_songs(playlist_id)

  if not playlist_songs:
    print(f"This playlist {playlist_id} has no songs")
    return []

  return [get_song_metadata(item["track"]['id']) for item in playlist_songs]
