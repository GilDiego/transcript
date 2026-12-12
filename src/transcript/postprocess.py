"""Seam for optional passes over a transcript before it is written.

Nothing here calls a model. A later version can add, for example, a Haiku pass
(punctuation, summary, topics) as a Postprocessor and register it in POSTPROCESSORS;
the CLI already runs whatever `--post NAME` selects, between fetching and rendering.
"""

from __future__ import annotations

from typing import Callable

from .models import TranscriptDoc

Postprocessor = Callable[[TranscriptDoc], TranscriptDoc]

POSTPROCESSORS: dict[str, Postprocessor] = {}


def apply(doc: TranscriptDoc, names: list[str]) -> TranscriptDoc:
    for name in names:
        try:
            fn = POSTPROCESSORS[name]
        except KeyError:
            raise SystemExit(f"unknown post-processor {name!r}; available: {sorted(POSTPROCESSORS) or 'none'}")
        doc = fn(doc)
    return doc
