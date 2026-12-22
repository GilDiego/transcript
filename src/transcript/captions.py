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


def original_audio_language(info: dict) -> str | None:
    """Language of the original audio track on auto-dubbed videos.

    yt-dlp marks it with the highest `language_preference` ("original (default)" in
    the format note), while its top-level `language` can name a dub (e.g. "ar").
    None when the video has a single audio language or none is marked.
    """
    audio = [f for f in info.get("formats") or []
             if f.get("language") and f.get("acodec") not in (None, "none")]
    if len({f["language"] for f in audio}) < 2:
        return None
    best = max(audio, key=lambda f: f.get("language_preference") or -1)
    others = [f.get("language_preference") or -1 for f in audio if f["language"] != best["language"]]
    return best["language"] if (best.get("language_preference") or -1) > max(others) else None


def _spoken_asr(asr_langs: list[str], video_language: str | None, manual_langs: list[str]) -> str | None:
    """Among several untranslated ASR tracks, the one for the original audio:
    matching the video's `language`, else the only manual track's, else the first."""
    if len(asr_langs) <= 1:
        return asr_langs[0] if asr_langs else None
    for hint in ([video_language] if video_language else []) + (manual_langs if len(manual_langs) == 1 else []):
        for lang in asr_langs:
            if _matches(lang, hint):
                return lang
    return asr_langs[0]


def has_original(tracks: list[Track], lang: str) -> bool:
    """True when some track is real (not a machine translation) captions in `lang`."""
    return any(not t.translated and _matches(t.lang, lang) for t in tracks)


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
        # The untranslated ASR track is the one whose URL has no tlang=; yt-dlp may
        # expose it as "<lang>", "<lang>-orig" or both. Auto-dubbed videos have one per
        # dubbed audio language, so several can appear, dubs first, and the spoken
        # one can exist only as "-orig" while "<lang>" is a translation of a dub.
        spoken: dict[str, str] = {}
        for lang, formats in auto.items():
            url = self._json3_url(formats)
            if url and "tlang=" not in url:
                spoken.setdefault(lang.removesuffix("-orig"), url)
        asr_lang = _spoken_asr(list(spoken), original_audio_language(info) or info.get("language"),
                               [t.lang for t in tracks])
        added: set[str] = set()
        for lang, formats in auto.items():
            base_lang = lang.removesuffix("-orig")
            if base_lang in spoken:
                if base_lang not in added:
                    added.add(base_lang)
                    tracks.append(Track(base_lang, generated=True, ref=_YdlRef(spoken[base_lang])))
                continue
            url = self._json3_url(formats)
            if url and not lang.endswith("-orig"):
                tracks.append(Track(lang, generated=True, translated=True, translated_from=asr_lang, ref=_YdlRef(url)))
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
        generated = {t.language_code: t for t in listing if t.is_generated}
        asr_lang = _spoken_asr(list(generated), original_audio_language(info) or info.get("language"),
                               [t.language_code for t in listing if not t.is_generated])
        asr = generated.get(asr_lang)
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
