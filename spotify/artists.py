import json
import os

from dotenv import load_dotenv
from requests import get

from spotify.auth import spotify_get_auth_header

load_dotenv()

spotify_api_url = os.getenv("SPOTIFY_API_URL")


# GET ARTIST --------------------------------------------
def search_artist(artist_name):
  query_url = f"{spotify_api_url}/search?q={artist_name}&type=artist&limit=1"
  result = get(query_url, headers=spotify_get_auth_header())
  json_result = json.loads(result.content)['artists']['items']

  if len(json_result) > 0:
    return json_result[0]

  raise ValueError(f"No results found for artist {artist_name}")

def get_artist_id(artist_name):
  return search_artist(artist_name)['id']

# GET SONGS --------------------------------------------
def get_artist_songs(artist_name):
  id = get_artist_id(artist_name)

  url = f"{spotify_api_url}/artists/{id}/top-tracks?country=CA"

  result = get(url, headers=spotify_get_auth_header())
  return json.loads(result.content)['tracks']
