"""Bundle downloaded audio files into a single zip."""
from __future__ import annotations

import zipfile
from pathlib import Path

from yt_dlp.utils import sanitize_filename


def zip_name(playlist_title: str) -> str:
  return f"{sanitize_filename(playlist_title) or 'playlist'}.zip"


def make_zip(files: list[Path], zip_path: str | Path, errors: list[str] | None = None) -> Path:
  """Audio is already compressed, so files are stored rather than deflated."""
  zip_path = Path(zip_path)
  zip_path.parent.mkdir(parents=True, exist_ok=True)
  with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_STORED) as zf:
    for file in files:
      zf.write(file, arcname=Path(file).name)
    if errors:
      zf.writestr("errors.txt", "\n".join(errors) + "\n")
  return zip_path
