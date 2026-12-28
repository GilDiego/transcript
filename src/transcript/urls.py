"""Classify the CLI input: YouTube video, YouTube playlist or local media file."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, urlparse

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YT_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}


@dataclass(frozen=True)
class Target:
    kind: str  # "video" | "playlist" | "file"
    value: str  # video id, playlist id or file path


def is_video_id(s: str) -> bool:
    return bool(_ID_RE.match(s))


def watch_url(video_id: str, seconds: int | None = None) -> str:
    url = f"https://www.youtube.com/watch?v={video_id}"
    return f"{url}&t={seconds}s" if seconds is not None else url


def playlist_url(playlist_id: str) -> str:
    return f"https://www.youtube.com/playlist?list={playlist_id}"


def parse_target(arg: str) -> Target:
    """Return what `arg` points to. Raises ValueError if it is none of the three.

    A watch URL that also carries `list=` is treated as the single video;
    pass the /playlist?list= URL to get the whole playlist.
    """
    arg = arg.strip()
    if not arg:
        raise ValueError("empty input")

    try:
        parsed = urlparse(arg if "://" in arg else f"https://{arg}")
        host = (parsed.hostname or "").lower()
    except ValueError:  # "[...]" in a file name reads as a broken IPv6 host
        host = ""

    if host == "youtu.be":
        vid = parsed.path.lstrip("/").split("/")[0]
        if is_video_id(vid):
            return Target("video", vid)
        raise ValueError(f"no video id in {arg!r}")

    if host in _YT_HOSTS:
        qs = parse_qs(parsed.query)
        parts = [p for p in parsed.path.split("/") if p]
        if parts[:1] == ["watch"] and is_video_id(qs.get("v", [""])[0]):
            return Target("video", qs["v"][0])
        if len(parts) >= 2 and parts[0] in {"shorts", "embed", "live", "v", "e"} and is_video_id(parts[1]):
            return Target("video", parts[1])
        if parts[:1] == ["playlist"] and qs.get("list"):
            return Target("playlist", qs["list"][0])
        raise ValueError(f"unsupported YouTube URL: {arg!r}")

    try:
        path = Path(arg).expanduser()
    except RuntimeError:  # "~name" of a user that does not exist
        path = Path(arg)
    if path.is_file():
        return Target("file", str(path.resolve()))

    if is_video_id(arg):
        return Target("video", arg)

    raise ValueError(f"not a YouTube URL, video id or existing file: {arg!r}")
