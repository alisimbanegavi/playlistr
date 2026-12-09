import base64
import functools
import os

from dotenv import load_dotenv
from requests import post

load_dotenv()


@functools.cache
def spotify_get_token():
  """Fetch a client-credentials token once, on first use (never at import time)."""
  client_id = os.getenv("SPOTIFY_CLIENT_ID")
  secret = os.getenv("SPOTIFY_SECRET_ID")
  accounts_url = os.getenv("SPOTIFY_ACCOUNTS_URL")

  auth_base64 = base64.b64encode(f"{client_id}:{secret}".encode("utf-8")).decode("utf-8")
  headers = {
    "Authorization": f"Basic {auth_base64}",
    "Content-Type": "application/x-www-form-urlencoded"
  }

  result = post(accounts_url, headers=headers, data={"grant_type": "client_credentials"})
  result.raise_for_status()
  return result.json()['access_token']


def spotify_get_auth_header():
  return {"Authorization": f"Bearer {spotify_get_token()}"}
