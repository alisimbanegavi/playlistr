"""Build a YTMusic client from whatever auth the user has.

Accepted ``auth`` values:
  * ``None``                    -> unauthenticated (public playlists only)
  * path to a JSON file         -> browser headers (``browser.json``) or OAuth token (``oauth.json``)
  * JSON string / dict          -> same, already loaded (e.g. from a UI session)

OAuth tokens need the Google Cloud "TV and Limited Input" client that issued them, taken from
the arguments or the OAUTH_CLIENT_ID / OAUTH_CLIENT_SECRET env vars.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from ytmusicapi import OAuthCredentials, YTMusic, setup

OAUTH_TOKEN_KEYS = {"access_token", "refresh_token"}


def load_auth(auth: str | dict | None) -> dict | None:
  if auth is None or isinstance(auth, dict):
    return auth
  if auth.lstrip().startswith("{"):
    return json.loads(auth)
  return json.loads(Path(auth).read_text(encoding="utf-8"))


def is_oauth(auth: dict) -> bool:
  return OAUTH_TOKEN_KEYS.issubset(auth)


def build_ytmusic(
  auth: str | dict | None = None,
  oauth_client_id: str | None = None,
  oauth_client_secret: str | None = None,
) -> YTMusic:
  auth_dict = load_auth(auth)
  if auth_dict is None:
    return YTMusic()

  if is_oauth(auth_dict):
    client_id = oauth_client_id or os.getenv("OAUTH_CLIENT_ID")
    client_secret = oauth_client_secret or os.getenv("OAUTH_CLIENT_SECRET")
    if not (client_id and client_secret):
      raise ValueError("OAuth token given but no OAuth client id/secret (set OAUTH_CLIENT_ID/OAUTH_CLIENT_SECRET).")
    return YTMusic(auth_dict, oauth_credentials=OAuthCredentials(client_id=client_id, client_secret=client_secret))

  return YTMusic(auth_dict)


def headers_from_raw(raw_headers: str) -> dict:
  """Turn request headers copied from music.youtube.com dev tools into browser-auth JSON."""
  return json.loads(setup(headers_raw=raw_headers))
