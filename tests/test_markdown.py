import pytest

from transcript.markdown import format_clock, render, safe_filename, to_paragraphs
from transcript.models import Segment, TranscriptDoc, VideoMeta


def segs(*items):
    return [Segment(s, d, t) for s, d, t in items]


def doc(segments, video_id="abcdefghijk", **meta):
    m = VideoMeta(
        title=meta.pop("title", "A title"),
        video_id=video_id,
        url=f"https://www.youtube.com/watch?v={video_id}" if video_id else None,
        **meta,
    )
    return TranscriptDoc(m, segments, "en", "captions-manual", {"video_id": video_id} if video_id else {})


def test_format_clock():
    assert format_clock(0) == "00:00"
    assert format_clock(75.9) == "01:15"
    assert format_clock(3600) == "1:00:00"
    assert format_clock(3725) == "1:02:05"


def test_paragraph_breaks_on_long_silence():
    p = to_paragraphs(segs((0, 2, "a" * 150 + "."), (10, 2, "Next topic.")))
    assert [x.start for x in p] == [0, 10]


def test_short_silence_does_not_break_tiny_paragraph():
    p = to_paragraphs(segs((0, 1, "Hi."), (5, 1, "There.")))
    assert len(p) == 1 and p[0].text == "Hi. There."


def test_paragraph_breaks_at_sentence_end_after_target():
    words = [(i, 1, "word " * 20 + ".") for i in range(10)]  # ~100 chars each, contiguous
    p = to_paragraphs(segs(*words), target_chars=250)
    assert len(p) == 4 and all(x.text.endswith(".") for x in p)


def test_unpunctuated_text_is_hard_capped():
    words = [(i, 1, "no punctuation here") for i in range(200)]
    p = to_paragraphs(segs(*words), max_chars=300)
    assert len(p) > 1 and all(len(x.text) <= 320 for x in p)


def test_render_front_matter_and_body():
    md = render(
        doc(segs((0, 1, "Hello."), (1, 1, "World.")), channel='Chan "Q"', upload_date="2020-01-02", duration=125)
    )
    lines = md.splitlines()
    assert lines[0] == "---"
    assert 'title: "A title"' in lines
    assert 'channel: "Chan \\"Q\\""' in lines
    assert 'duration: "02:05"' in lines
    assert 'language: "en"' in lines
    assert 'source: "captions-manual"' in lines
    assert "# A title" in lines
    assert lines[-1] == "Hello. World."


def test_render_timestamps_link_to_second():
    md = render(doc(segs((0, 1, "a" * 200 + "."), (65.7, 1, "Later."))), timestamps=True)
    assert "[00:00](https://www.youtube.com/watch?v=abcdefghijk&t=0s) " in md
    assert "[01:05](https://www.youtube.com/watch?v=abcdefghijk&t=65s) Later." in md


def test_render_timestamps_without_video_are_plain():
    md = render(doc(segs((3, 1, "Local.")), video_id=None), timestamps=True)
    assert md.rstrip().endswith("[00:03] Local.")
    assert "url: null" in md


def test_render_escapes_markdown_line_starts():
    md = render(doc(segs((0, 1, "# not a heading"))))
    assert md.rstrip().endswith("\\# not a heading")


def test_safe_filename():
    assert safe_filename('What? A/B: "test"', "abcdefghijk") == "What_ A_B_ _test_ [abcdefghijk].md"
    assert safe_filename("Talk", "abcdefghijk", ".es") == "Talk [abcdefghijk].es.md"
    assert safe_filename("...", None) == "transcript.md"


@pytest.mark.parametrize(
    ("text", "written"),
    [
        ("2015. That was the first.", "2015\\. That was the first."),
        ("- and so on", "\\- and so on"),
        ("# one", "\\# one"),
        ("2015 was - fine.", "2015 was - fine."),
        ("3- 4 people", "3- 4 people"),
    ],
)
def test_a_paragraph_never_turns_into_a_list_or_heading(text, written):
    assert render(doc(segs((0, 1, text)))).splitlines()[-1] == written
