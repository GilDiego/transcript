from pathlib import Path

from transcript import cli
from transcript.models import Segment, Track, VideoMeta

# Spanish video with YouTube auto-dubs: the original audio is the preferred one.
INFO = {
    "formats": [
        {"acodec": "opus", "language": "bn", "language_preference": -1},
        {"acodec": "opus", "language": "es-US", "language_preference": 10},
    ]
}


class FakeProvider:
    def __init__(self, langs, asr):
        self.tracks = [Track(lang, generated=True) for lang in langs]
        self.asr = asr

    def list_tracks(self, video_id, info):
        return self.tracks, self.asr

    def fetch(self, track):
        return [Segment(0, 1, track.lang)]


def _langs(monkeypatch, provider):
    monkeypatch.setattr(cli, "_provider", lambda name, ydl: provider)
    opts = cli.Options(out_dir=Path("unused"))
    return [d.language for d in cli.caption_docs(INFO, VideoMeta("t", video_id="x"), opts, None)]


def test_dubbed_video_gets_the_original_language_even_if_the_provider_guesses_a_dub(monkeypatch):
    assert _langs(monkeypatch, FakeProvider(["bn", "en", "es"], asr="bn")) == ["es"]


def test_dubbed_video_without_original_captions_never_returns_a_dub(monkeypatch):
    assert _langs(monkeypatch, FakeProvider(["bn", "en"], asr="bn")) == []


def test_a_playlist_that_cannot_be_read_does_not_stop_the_other_inputs(monkeypatch, capsys):
    def unreadable(playlist_id, limit):
        raise OSError("private playlist")

    done = []
    monkeypatch.setattr(cli, "playlist_video_ids", unreadable)
    monkeypatch.setattr(cli, "process_video", lambda video_id, opts: done.append(video_id))
    # main() switches the real streams to UTF-8; capsys's replacements allow it too.
    assert cli.main(["https://www.youtube.com/playlist?list=PLx", "dQw4w9WgXcQ"]) == 1
    assert done == ["dQw4w9WgXcQ"]
    assert "error on PLx: OSError: private playlist" in capsys.readouterr().err
