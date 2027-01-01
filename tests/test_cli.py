from pathlib import Path

from transcript import cli
from transcript.models import Segment, Track, TranscriptDoc, VideoMeta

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


def test_whisper_never_overwrites_the_captions_of_the_same_video(tmp_path, capsys):
    meta = VideoMeta("Talk", video_id="dQw4w9WgXcQ")
    opts = cli.Options(out_dir=tmp_path)

    def write(source):
        return cli.write_docs([TranscriptDoc(meta, [Segment(0, 1, source)], "en", source)], opts)[0]

    captions = write("captions-manual")
    whisper = write("whisper")
    assert captions.name == "Talk [dQw4w9WgXcQ].md"
    assert whisper.name == "Talk [dQw4w9WgXcQ].whisper.md"
    assert "captions-manual" in captions.read_text(encoding="utf-8")
    assert write("whisper") == whisper  # running it again replaces its own file


def test_same_named_local_media_keep_their_own_transcripts(tmp_path, monkeypatch, capsys):
    opts = cli.Options(out_dir=tmp_path / "out", whisper="auto")

    def fake_doc(path, meta, opts):
        return TranscriptDoc(meta, [Segment(0, 1, Path(path).read_text(encoding="utf-8"))], "en", "whisper")

    monkeypatch.setattr(cli, "_whisper_doc", fake_doc)
    paths = []
    for name in ("one/talk.mp4", "two/talk.mp4", "two/talk.mp3"):
        media = tmp_path / name
        media.parent.mkdir(exist_ok=True)
        media.write_text(name, encoding="utf-8")
        (output,) = cli.process_file(str(media), opts)
        assert output not in paths
        assert output.name.endswith(".whisper.md")
        paths.append(output)

    monkeypatch.chdir(tmp_path)
    media = Path("two/talk.mp4")
    media.write_text("updated", encoding="utf-8")
    assert cli.process_file(str(media), opts) == [paths[1]]
    assert capsys.readouterr().out.splitlines() == [str(p.resolve()) for p in [*paths, paths[1]]]
    for output, expected in zip(paths, ("one/talk.mp4", "updated", "two/talk.mp3"), strict=True):
        content = output.read_text(encoding="utf-8")
        assert expected in content
        assert str(tmp_path) not in content


def test_long_local_names_leave_room_for_the_identifier(tmp_path, monkeypatch):
    def fake_doc(path, meta, opts):
        return TranscriptDoc(meta, [Segment(0, 1, "sample")], "en", "whisper")

    monkeypatch.setattr(cli, "_whisper_doc", fake_doc)
    monkeypatch.chdir(tmp_path)
    media = Path("語" * 80 + ".mp4")
    media.touch()
    (output,) = cli.process_file(str(media), cli.Options(out_dir=Path("out"), whisper="auto"))
    assert len(output.name.encode("utf-8")) <= 255
    assert output.name.startswith("語")
    assert output.name.endswith(".whisper.md")


def test_distinct_resolved_paths_keep_their_case(tmp_path, monkeypatch):
    opts = cli.Options(out_dir=tmp_path, whisper="auto")

    def fake_doc(path, meta, opts):
        return TranscriptDoc(meta, [Segment(0, 1, "sample")], "en", "whisper")

    monkeypatch.setattr(cli, "_whisper_doc", fake_doc)
    # Model two different resolved folders even on case-insensitive test systems.
    monkeypatch.setattr(Path, "resolve", lambda self: self.absolute())
    assert cli.process_file("One/talk.mp4", opts) != cli.process_file("one/talk.mp4", opts)
