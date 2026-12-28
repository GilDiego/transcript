"""Render a TranscriptDoc as Markdown: YAML front matter + paragraphs."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .models import Segment, TranscriptDoc
from .urls import watch_url

_SENTENCE_END = (".", "?", "!", "…", "。", "？", "！", '."', '?"', '!"')


@dataclass(frozen=True)
class Paragraph:
    start: float
    text: str


def to_paragraphs(
    segments: list[Segment],
    target_chars: int = 500,
    max_chars: int = 900,
    gap_seconds: float = 2.0,
    min_chars: int = 120,
) -> list[Paragraph]:
    """Group short cues into paragraphs.

    A paragraph ends at a sentence end once it has `target_chars`, at a silence
    longer than `gap_seconds` once it has `min_chars`, or hard at `max_chars`
    (auto captions often have no punctuation at all).
    """
    paras: list[Paragraph] = []
    buf: list[str] = []
    start = 0.0
    prev_end = None
    length = 0

    def flush() -> None:
        nonlocal buf, length
        if buf:
            paras.append(Paragraph(start, " ".join(" ".join(buf).split())))
        buf, length = [], 0

    for seg in segments:
        text = seg.text.strip()
        if not text:
            continue
        if buf:
            ends_sentence = buf[-1].endswith(_SENTENCE_END)
            gap = prev_end is not None and seg.start - prev_end > gap_seconds
            if (length >= target_chars and ends_sentence) or (gap and length >= min_chars) or length >= max_chars:
                flush()
        if not buf:
            start = seg.start
        buf.append(text)
        length += len(text) + 1
        prev_end = seg.start + seg.duration
    flush()
    return paras


def format_clock(seconds: float) -> str:
    """mm:ss, or h:mm:ss from one hour on."""
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


def _yaml_value(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return json.dumps(str(v), ensure_ascii=False)  # a JSON string is a valid YAML scalar


def front_matter(doc: TranscriptDoc) -> str:
    m = doc.meta
    fields = {
        "title": m.title,
        "channel": m.channel,
        "url": m.url,
        "upload_date": m.upload_date,
        "duration": format_clock(m.duration) if m.duration is not None else None,
        "language": doc.language,
        "source": doc.source,
        **doc.extra,
    }
    lines = ["---"] + [f"{k}: {_yaml_value(v)}" for k, v in fields.items()] + ["---"]
    return "\n".join(lines)


def _escape(match: re.Match[str]) -> str:
    start = match[1]
    return f"{start}\\" if start.isdigit() else f"\\{start}"


def _escape_md(text: str) -> str:
    # Keep the text raw; only stop a line from turning into a heading/list/quote.
    # The backslash goes before the punctuation: before a digit it would be shown.
    return re.sub(r"^([#>*+-](?=\s)|\d+(?=\.\s))", _escape, text)


def render(doc: TranscriptDoc, timestamps: bool = False) -> str:
    out = [front_matter(doc), "", f"# {doc.meta.title}", ""]
    for p in to_paragraphs(doc.segments):
        text = _escape_md(p.text)
        if timestamps:
            clock = format_clock(p.start)
            stamp = f"[{clock}]"
            if doc.meta.video_id:
                stamp += f"({watch_url(doc.meta.video_id, int(p.start))})"
            text = f"{stamp} {text}"
        out += [text, ""]
    return "\n".join(out).rstrip() + "\n"


_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(title: str, video_id: str | None = None, suffix: str = "", max_len: int = 120) -> str:
    """Windows-safe file name: '<title> [<id>]<suffix>.md'."""
    name = " ".join(_BAD_CHARS.sub("_", title).split()).strip(" .") or "transcript"
    name = name[:max_len].rstrip(" .")
    if video_id:
        name += f" [{video_id}]"
    return f"{name}{suffix}.md"
