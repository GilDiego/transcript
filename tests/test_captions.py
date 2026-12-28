from types import SimpleNamespace

from transcript.captions import (
    TranscriptApiCaptions,
    YtDlpCaptions,
    original_audio_language,
    original_language,
    parse_json3,
    select_tracks,
    source_label,
)
from transcript.models import Track

MAN_EN = Track("en", generated=False)
MAN_ENGB = Track("en-GB", generated=False)
MAN_DE = Track("de", generated=False)
AUTO_EN = Track("en", generated=True)
AUTO_ES_TR = Track("es", generated=True, translated=True, translated_from="en")
AUTO_FR_TR = Track("fr", generated=True, translated=True, translated_from="en")


def test_manual_preferred_over_auto_in_original_language():
    assert select_tracks([AUTO_EN, MAN_DE, MAN_EN], "en") == [MAN_EN]


def test_auto_when_no_manual_in_original_language():
    assert select_tracks([AUTO_EN, MAN_DE, AUTO_ES_TR], "en") == [AUTO_EN]


def test_regional_code_matches_base_language():
    assert select_tracks([AUTO_EN, MAN_ENGB], "en") == [MAN_ENGB]


def test_exact_code_beats_regional():
    assert select_tracks([MAN_ENGB, MAN_EN], "en") == [MAN_EN]


def test_lang_keeps_original_and_requested():
    tracks = [MAN_EN, AUTO_EN, MAN_DE, AUTO_ES_TR]
    assert select_tracks(tracks, "en", ["de", "es"]) == [MAN_EN, MAN_DE, AUTO_ES_TR]


def test_lang_equal_to_original_is_not_duplicated():
    assert select_tracks([MAN_EN, AUTO_EN], "en", ["en"]) == [MAN_EN]


def test_missing_requested_language_is_skipped():
    assert select_tracks([MAN_EN], "en", ["ja"]) == [MAN_EN]


def test_unknown_original_prefers_first_manual():
    assert select_tracks([AUTO_EN, MAN_DE], None) == [MAN_DE]


def test_unknown_original_with_many_manual_prefers_english():
    assert select_tracks([MAN_DE, Track("ar", False), MAN_EN], None) == [MAN_EN]


def test_unknown_original_falls_back_to_untranslated_auto():
    assert select_tracks([AUTO_FR_TR, AUTO_EN], None) == [AUTO_EN]


def test_translation_is_never_the_original():
    # video language says "fr" but only a machine translation exists in fr
    assert select_tracks([AUTO_EN, AUTO_FR_TR], "fr") == [AUTO_EN]


def test_no_tracks():
    assert select_tracks([], "en", ["es"]) == []


def test_original_language_order():
    assert original_language([MAN_DE], "es", "en") == "en"  # ASR beats uploader metadata
    assert original_language([MAN_DE], "es", None) == "es"
    assert original_language([MAN_DE], None, None) == "de"
    assert original_language([MAN_DE, MAN_EN], None, None) is None


def test_source_label():
    assert source_label(MAN_EN) == "captions-manual"
    assert source_label(AUTO_EN) == "captions-auto"
    assert source_label(AUTO_ES_TR) == "captions-auto"


def test_parse_json3_drops_empty_events_and_unescapes():
    data = {
        "events": [
            {"tStartMs": 0, "dDurationMs": 5000},  # window definition, no segs
            {"tStartMs": 1000, "dDurationMs": 2000, "segs": [{"utf8": "hello"}, {"utf8": " world"}]},
            {"tStartMs": 3000, "aAppend": 1, "segs": [{"utf8": "\n"}]},
            {"tStartMs": 3500, "dDurationMs": 1500, "segs": [{"utf8": "Tom &amp; Jerry\nsay hi"}]},
        ]
    }
    segs = parse_json3(data)
    assert [(s.start, s.duration, s.text) for s in segs] == [
        (1.0, 2.0, "hello world"),
        (3.5, 1.5, "Tom & Jerry say hi"),
    ]


def _fmt(url):
    return [{"ext": "vtt", "url": url + "&fmt=vtt"}, {"ext": "json3", "url": url + "&fmt=json3"}]


def test_ytdlp_tracks_from_info():
    base = "https://www.youtube.com/api/timedtext?v=x"
    info = {
        "subtitles": {"en": _fmt(base + "&lang=en"), "live_chat": [{"ext": "json", "url": "x"}]},
        "automatic_captions": {
            "es": _fmt(base + "&lang=en&tlang=es"),
            "en-orig": _fmt(base + "&lang=en&kind=asr"),
            "en": _fmt(base + "&lang=en&kind=asr"),
        },
    }
    tracks, asr = YtDlpCaptions(ydl=None).list_tracks("x", info)
    assert asr == "en"
    assert [(t.lang, t.generated, t.translated, t.translated_from) for t in tracks] == [
        ("en", False, False, None),
        ("es", True, True, "en"),
        ("en", True, False, None),
    ]
    assert tracks[0].ref.url.endswith("fmt=json3")


def test_ytdlp_auto_dubbed_video_keeps_the_spoken_language():
    # Videos with YouTube auto-dubbing list one untranslated ASR track per dubbed
    # audio language, and the dubs can come first (rULRmRt6UT0 gave Arabic).
    base = "https://www.youtube.com/api/timedtext?v=x"
    info = {
        "language": "ar",  # yt-dlp named a dub here; the original audio is marked below
        "formats": [
            {"acodec": "opus", "language": "ar", "language_preference": -1},
            {"acodec": "opus", "language": "en-US", "language_preference": 10},
            {"acodec": "none", "language": None},
        ],
        "subtitles": {"en": _fmt(base + "&lang=en")},
        "automatic_captions": {
            "ar-orig": _fmt(base + "&lang=ar&kind=asr&xtags=dub"),
            "ar": _fmt(base + "&lang=ar&kind=asr&xtags=dub"),
            "en-orig": _fmt(base + "&lang=en&kind=asr"),
            "en": _fmt(base + "&lang=en&kind=asr"),
            "es": _fmt(base + "&lang=en&kind=asr&tlang=es"),
        },
    }
    tracks, asr = YtDlpCaptions(ydl=None).list_tracks("x", info)
    assert asr == "en"
    assert original_audio_language(info) == "en-US"
    assert select_tracks(tracks, original_language(tracks, original_audio_language(info), asr))[0].lang == "en"


def test_ytdlp_dubbed_video_with_spoken_track_only_as_orig():
    # 4dgCIiKzS8Q: the English speech recognition exists only as "en-orig"; the
    # plain "en" key is a translation of a dub, so the first dub (Bengali) won.
    base = "https://www.youtube.com/api/timedtext?v=x"
    info = {
        "language": "bn",
        "formats": [
            {"acodec": "opus", "language": "bn", "language_preference": -1},
            {"acodec": "opus", "language": "en-US", "language_preference": 10},
        ],
        "automatic_captions": {
            "bn-orig": _fmt(base + "&lang=bn&kind=asr"),
            "bn": _fmt(base + "&lang=bn&kind=asr"),
            "en-orig": _fmt(base + "&lang=en&kind=asr"),
            "en": _fmt(base + "&lang=bn&kind=asr&tlang=en"),
        },
    }
    tracks, asr = YtDlpCaptions(ydl=None).list_tracks("x", info)
    chosen = select_tracks(tracks, original_language(tracks, original_audio_language(info), asr))[0]
    assert (asr, chosen.lang, chosen.translated) == ("en", "en", False)
    assert [t.lang for t in tracks] == ["bn", "en"]


def test_transcript_api_dubbed_video_keeps_the_spoken_language():
    listed = [SimpleNamespace(language_code=code, is_generated=True, is_translatable=False) for code in ("bn", "en")]
    provider = TranscriptApiCaptions.__new__(TranscriptApiCaptions)  # skip the real client
    provider.api = SimpleNamespace(list=lambda video_id: listed)
    info = {
        "formats": [
            {"acodec": "opus", "language": "bn", "language_preference": -1},
            {"acodec": "opus", "language": "en-US", "language_preference": 10},
        ]
    }
    assert provider.list_tracks("x", info)[1] == "en"


def test_original_audio_language_none_for_single_audio():
    assert (
        original_audio_language({"formats": [{"acodec": "opus", "language": "es", "language_preference": 10}]}) is None
    )
    assert original_audio_language({}) is None


def test_ytdlp_auto_dubbed_without_metadata_follows_the_manual_track():
    base = "https://www.youtube.com/api/timedtext?v=x"
    info = {
        "subtitles": {"en": _fmt(base + "&lang=en")},
        "automatic_captions": {
            "ar-orig": _fmt(base + "&lang=ar&kind=asr"),
            "en-orig": _fmt(base + "&lang=en&kind=asr"),
        },
    }
    assert YtDlpCaptions(ydl=None).list_tracks("x", info)[1] == "en"
