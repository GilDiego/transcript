import pytest

from transcript.urls import parse_target, watch_url

VID = "dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "arg",
    [
        f"https://www.youtube.com/watch?v={VID}",
        f"https://youtube.com/watch?v={VID}&t=42s",
        f"https://m.youtube.com/watch?v={VID}",
        f"https://music.youtube.com/watch?v={VID}&feature=share",
        f"https://youtu.be/{VID}",
        f"https://youtu.be/{VID}?si=abc",
        f"https://www.youtube.com/shorts/{VID}",
        f"https://www.youtube.com/embed/{VID}",
        f"https://www.youtube.com/live/{VID}?feature=share",
        f"https://www.youtube-nocookie.com/embed/{VID}",
        f"www.youtube.com/watch?v={VID}",
        f"youtu.be/{VID}",
        VID,
        f"https://www.youtube.com/watch?v={VID}&list=PLabc123",  # watch+list = the video
    ],
)
def test_video_urls(arg):
    t = parse_target(arg)
    assert (t.kind, t.value) == ("video", VID)


def test_playlist_url():
    t = parse_target("https://www.youtube.com/playlist?list=PLrAXtmErZgOeiKm4sgNOknGvNjby9efdf")
    assert (t.kind, t.value) == ("playlist", "PLrAXtmErZgOeiKm4sgNOknGvNjby9efdf")


@pytest.mark.parametrize("name", ["talk.mp3", "Talk [dQw4w9WgXcQ].mp4", "[2026] talk.mp3"])
def test_local_file(tmp_path, monkeypatch, name):
    monkeypatch.chdir(tmp_path)
    f = tmp_path / name
    f.write_bytes(b"\0")
    for arg in (name, str(f)):
        t = parse_target(arg)
        assert t.kind == "file" and t.value == str(f.resolve())


@pytest.mark.parametrize(
    "arg",
    [
        "",
        "https://example.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/@somechannel",
        "https://youtu.be/short",
        "not a file.mp3",
        "~no-such-user-here/a.mp3",
    ],
)
def test_rejects(arg):
    with pytest.raises(ValueError):
        parse_target(arg)


def test_watch_url_with_seconds():
    assert watch_url(VID, 75) == f"https://www.youtube.com/watch?v={VID}&t=75s"
