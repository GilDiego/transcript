"""Plain data types shared by every stage of the pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Segment:
    """One timed piece of text (a caption cue or a Whisper segment)."""

    start: float
    duration: float
    text: str


@dataclass(frozen=True)
class Track:
    """A caption track offered by a provider."""

    lang: str
    generated: bool  # True = YouTube auto-generated (ASR)
    translated: bool = False  # True = YouTube machine translation of another track
    translated_from: str | None = None
    ref: Any = field(default=None, compare=False, repr=False)  # provider-specific handle


@dataclass
class VideoMeta:
    title: str
    channel: str | None = None
    url: str | None = None
    video_id: str | None = None
    upload_date: str | None = None  # YYYY-MM-DD
    duration: float | None = None  # seconds
    language: str | None = None  # video's original language, if known


@dataclass
class TranscriptDoc:
    """Everything needed to render one Markdown file.

    This is the seam for later passes (punctuation, summary, topics): a
    post-processor takes a TranscriptDoc and returns a new one; see postprocess.py.
    """

    meta: VideoMeta
    segments: list[Segment]
    language: str | None
    source: str  # captions-manual | captions-auto | whisper
    extra: dict[str, Any] = field(default_factory=dict)  # extra front matter keys
