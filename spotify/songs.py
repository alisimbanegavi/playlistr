import json
import os

from dotenv import load_dotenv
from requests import get

from spotify.auth import spotify_get_auth_header
from youtube.matching import create_song_query

load_dotenv()

spotify_api_url = os.getenv("SPOTIFY_API_URL")


def get_song_by_name(song_name):
  query_url = f"{spotify_api_url}/search?q={song_name}&type=track&limit=1"
  result = get(query_url, headers=spotify_get_auth_header())
  json_result = json.loads(result.content)['tracks']['items']

  if len(json_result) == 0:
    raise ValueError(f"There ain't no song by the name {song_name} here bruv")

  return json_result[0]

def get_song_by_id(song_id):
  url = f"{spotify_api_url}/tracks/{song_id}"

  result = get(url, headers=spotify_get_auth_header())
  json_result = json.loads(result.content)

  if json_result:
    return json_result

  print(f"There ain't no song with the id {song_id} here bruv")
  return None

def get_song_id(song_name):
  return get_song_by_name(song_name)['id']

def get_song_from_artist(song_name, song_artist):
  query_url = f"{spotify_api_url}/search?q=track:{song_name} artist:{song_artist}&type=track&limit=1"
  result = get(query_url, headers=spotify_get_auth_header())
  json_result = json.loads(result.content)['tracks']['items']

  if len(json_result) == 0:
    raise ValueError(f"There ain't no song with the name {song_name} by artist {song_artist} here bruv")

  return json_result[0]

def get_song_name(song_id):
  song = get_song_by_id(song_id)
  return song['name'] if song else None

def get_song_artist(song_id):
  song = get_song_by_id(song_id)
  return extract_song_artist(song) if song else None

def extract_song_artist(song):
  if song.get('artists'):
    return song['artists'][0]['name']
  return None

def get_song_album(song_id):
  song = get_song_by_id(song_id)
  return extract_song_album(song) if song else None

def extract_song_album(song):
  if 'album' in song:
    return song['album']['name']
  return None

def get_song_metadata(song_id):
  song = get_song_by_id(song_id)

  if not song:
    return {}

  return {
    "id": song['id'],
    "name": song['name'],
    "artist": extract_song_artist(song),
    "album": extract_song_album(song),
    "length": song['duration_ms'] / 1000
  }

def get_song_metadata_by_name(song_name):
  return get_song_metadata(get_song_by_name(song_name)['id'])

def get_song_metadata_by_name_and_artist(song_name, song_artist):
  return get_song_metadata(get_song_from_artist(song_name, song_artist)['id'])

def create_query_from_song(song):
  name = song['name']
  artist = extract_song_artist(song)

  if name and artist:
    return create_song_query(name, artist)
  return None
