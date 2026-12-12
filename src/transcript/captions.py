"""Caption tracks from YouTube without any model.

Two providers share one interface (list_tracks / fetch):
  * YtDlpCaptions      - reads the caption list from yt-dlp's video info (default)
  * TranscriptApiCaptions - youtube-transcript-api (fallback)
Track choice is a pure function, `select_tracks`, so it is unit-tested.
See docs/decision.md for why yt-dlp is the default.
"""

from __future__ import annotations

import html
import json
from dataclasses import dataclass
from typing import Protocol

from .models import Segment, Track


class CaptionProvider(Protocol):
    name: str

    def list_tracks(self, video_id: str, info: dict) -> tuple[list[Track], str | None]:
        """Return (tracks, original language guessed from the ASR track or None)."""

    def fetch(self, track: Track) -> list[Segment]: ...


# --------------------------------------------------------------------------- selection


def _base(lang: str) -> str:
    return lang.lower().replace("_", "-").split("-")[0]


def _matches(track_lang: str, wanted: str) -> int:
    """2 = exact code match, 1 = same base language (en-US ~ en), 0 = no match."""
    a, b = track_lang.lower().replace("_", "-"), wanted.lower().replace("_", "-")
    if a == b:
        return 2
    return 1 if _base(a) == _base(b) else 0


def _best_for(tracks: list[Track], lang: str) -> Track | None:
    """Best track in `lang`: manual > auto (original ASR) > auto-translated; exact code first."""

    def rank(t: Track) -> tuple[int, int]:
        kind = 0 if not t.generated and not t.translated else (1 if not t.translated else 2)
        return (kind, -_matches(t.lang, lang))

    candidates = [t for t in tracks if _matches(t.lang, lang)]
    return min(candidates, key=rank) if candidates else None


def original_language(tracks: list[Track], video_language: str | None, asr_language: str | None) -> str | None:
    """Video's spoken language: the ASR track's, else yt-dlp's `language`, else the only manual track's.

    YouTube's speech recognition reflects what is actually spoken; the `language`
    field is set by the uploader and is sometimes wrong (e.g. en-US on a Spanish video).
    """
    if asr_language:
        return asr_language
    if video_language:
        return video_language
    manual = {t.lang for t in tracks if not t.generated and not t.translated}
    return next(iter(manual)) if len(manual) == 1 else None


def select_tracks(
    tracks: list[Track], original_lang: str | None, requested: list[str] | None = None
) -> list[Track]:
    """Pick the tracks to write.

    Always the original-language track first (manual preferred over auto). If the
    original language is unknown, a manual track (English first), else the
    untranslated auto track. Then, for each language in `requested`, its best track, so
    `--lang es` keeps both the original and the Spanish transcript. No duplicates.
    """
    chosen: list[Track] = []

    first = _best_for(tracks, original_lang) if original_lang else None
    if first is not None and first.translated:
        first = None  # never call a machine translation "the original"
    if first is None:
        # Original language unknown (no ASR track, no metadata): typically a talk with
        # many human translations, so English first, then the first listed track.
        manual = sorted((t for t in tracks if not t.generated and not t.translated),
                        key=lambda t: _base(t.lang) != "en")
        auto = [t for t in tracks if t.generated and not t.translated]
        first = (manual or auto or [None])[0]
    if first is not None:
        chosen.append(first)

    for lang in requested or []:
        t = _best_for(tracks, lang)
        if t is not None and t not in chosen:
            chosen.append(t)
    return chosen


def source_label(track: Track) -> str:
    return "captions-auto" if track.generated or track.translated else "captions-manual"


# --------------------------------------------------------------------------- parsing


def clean_text(text: str) -> str:
    return " ".join(html.unescape(text).replace("​", "").split())


def parse_json3(data: dict) -> list[Segment]:
    """YouTube's json3 caption format -> segments (empty / newline-only events dropped)."""
    out: list[Segment] = []
    for ev in data.get("events", []):
        segs = ev.get("segs")
        if not segs:
            continue
        text = clean_text("".join(s.get("utf8", "") for s in segs))
        if text:
            out.append(Segment(ev.get("tStartMs", 0) / 1000, ev.get("dDurationMs", 0) / 1000, text))
    return out


# --------------------------------------------------------------------------- yt-dlp


@dataclass
class _YdlRef:
    url: str


class YtDlpCaptions:
    """Captions listed in yt-dlp's info dict, fetched as json3 through the same session."""

    name = "yt-dlp"

    def __init__(self, ydl) -> None:
        self.ydl = ydl

    @staticmethod
    def _json3_url(formats: list[dict]) -> str | None:
        for f in formats:
            if f.get("ext") == "json3" and f.get("url"):
                return f["url"]
        return None

    def list_tracks(self, video_id: str, info: dict) -> tuple[list[Track], str | None]:
        tracks: list[Track] = []
        for lang, formats in (info.get("subtitles") or {}).items():
            if lang == "live_chat":
                continue
            url = self._json3_url(formats)
            if url:
                tracks.append(Track(lang, generated=False, ref=_YdlRef(url)))

        auto = info.get("automatic_captions") or {}
        asr_lang = None
        # The untranslated ASR track is the one whose URL has no tlang=; yt-dlp may also
        # expose it as "<lang>-orig".
        for lang, formats in auto.items():
            url = self._json3_url(formats)
            if url and "tlang=" not in url:
                asr_lang = lang.removesuffix("-orig")
                break
        for lang, formats in auto.items():
            url = self._json3_url(formats)
            if not url or lang.endswith("-orig"):
                continue
            translated = "tlang=" in url
            tracks.append(
                Track(lang, generated=True, translated=translated,
                      translated_from=asr_lang if translated else None, ref=_YdlRef(url))
            )
        return tracks, asr_lang

    def fetch(self, track: Track) -> list[Segment]:
        with self.ydl.urlopen(track.ref.url) as resp:
            return parse_json3(json.loads(resp.read().decode("utf-8")))


# --------------------------------------------------------------------------- youtube-transcript-api


class TranscriptApiCaptions:
    name = "youtube-transcript-api"

    def __init__(self) -> None:
        from youtube_transcript_api import YouTubeTranscriptApi

        self.api = YouTubeTranscriptApi()

    def list_tracks(self, video_id: str, info: dict) -> tuple[list[Track], str | None]:
        from youtube_transcript_api import TranscriptsDisabled

        try:
            listing = list(self.api.list(video_id))
        except TranscriptsDisabled:
            return [], None
        tracks = [Track(t.language_code, generated=t.is_generated, ref=(t, None)) for t in listing]
        asr = next((t for t in listing if t.is_generated), None)
        asr_lang = asr.language_code if asr else None
        # Machine translations of the ASR track, like yt-dlp's translated auto captions.
        if asr is not None and asr.is_translatable:
            have = {t.lang for t in tracks}
            for tl in asr.translation_languages:
                code = tl.language_code if hasattr(tl, "language_code") else tl["language_code"]
                if code not in have:
                    tracks.append(Track(code, generated=True, translated=True,
                                        translated_from=asr_lang, ref=(asr, code)))
        return tracks, asr_lang

    def fetch(self, track: Track) -> list[Segment]:
        transcript, target = track.ref
        if target:
            transcript = transcript.translate(target)
        fetched = transcript.fetch()
        return [
            Segment(s.start, s.duration, clean_text(s.text))
            for s in fetched.snippets
            if clean_text(s.text)
        ]
