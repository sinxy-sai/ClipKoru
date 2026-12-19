import io
import json
import threading
from contextlib import contextmanager
from pathlib import Path

import pytest
import requests
from PIL import Image

from clipkoru import download as media
from clipkoru import service
from clipkoru.model import Link, Post, Problem
from clipkoru.server import LocalServer

LINK = Link("抖音", "7000000000000000001", "https://www.douyin.com/video/7000000000000000001")


class FakeResponse:
    def __init__(self, data, status=200, span=""):
        self.data = data
        self.status_code = status
        self.headers = {"Content-Length": str(len(data)), "Content-Range": span}

    def iter_content(self, _):
        yield self.data


def album():
    return Post(LINK, "小记 / 小猫: 夜景?", images=[["a"], ["b"]])


def mock_album(monkeypatch):
    @contextmanager
    def fake(site, url, **kwargs):
        fp = io.BytesIO()
        Image.new("RGB", (24, 24), "teal").save(fp, "PNG" if url == "a" else "WEBP")
        yield FakeResponse(fp.getvalue())

    monkeypatch.setattr(media, "response", fake)


def test_album_save_and_repeat(monkeypatch, tmp_path):
    mock_album(monkeypatch)

    def save():
        return media.download(
            album(), ["image", "cover"], tmp_path, "best", "mp3", threading.Event(), lambda *_: None
        )

    a, b = save(), save()
    assert a["folder"] != b["folder"]
    assert set(a["files"]) == {"图片_01.png", "图片_02.webp", "封面.png"}
    for name in a["files"]:
        with Image.open(Path(a["folder"]) / name) as im:
            im.verify()
    assert not list(tmp_path.glob(".clipkoru-*"))
    assert media.safe_name("CON") == "_CON"


def test_cancel_cleanup(monkeypatch, tmp_path):
    mock_album(monkeypatch)
    event = threading.Event()
    with pytest.raises(media.Cancelled):
        media.download(album(), ["image"], tmp_path, "best", "mp3", event, lambda *_: event.set())
    assert not list(tmp_path.iterdir())


def test_partial_files_and_range_guards(monkeypatch, tmp_path):
    spans = []

    @contextmanager
    def fake(site, url, byte_range):
        spans.append(byte_range)
        if byte_range[0] == 0:
            yield FakeResponse(b"abc", 206, "bytes 0-2/6")
        else:
            yield FakeResponse(b"def", 206, "bytes 3-5/6" if url == "ok" else "bytes 1-3/6")

    monkeypatch.setattr(media, "response", fake)
    f = tmp_path / "test.mp4"
    media.stream_to_disk("哔哩哔哩", "ok", f, False, lambda *_: None, lambda: None)
    assert f.read_bytes() == b"abcdef" and spans[1][0] == 3
    with pytest.raises(Problem):
        media.stream_to_disk("哔哩哔哩", "bad", f, False, lambda *_: None, lambda: None)


def test_inspection_deduplication_and_partial_error(monkeypatch, tmp_path):
    app = service.Service(tmp_path)
    monkeypatch.setattr(service, "expand", lambda x: LINK)
    monkeypatch.setattr(service, "resolve", lambda x: album())
    try:
        result = app.inspect(
            "https://v.douyin.com/abcd/ https://www.douyin.com/jingxuan?modal_id=7000000000000000001 https://bad.invalid/"
        )
        assert len(result["results"]) == result["duplicates"] == len(result["errors"]) == 1
        assert "https://" not in json.dumps(result["results"])
    finally:
        app.shutdown()


def test_record_is_saved_without_urls(monkeypatch, tmp_path):
    mock_album(monkeypatch)
    app = service.Service(tmp_path)
    app.configure({"directory": str(tmp_path / "downloads"), "audio": "mp3", "quality": "best"})
    app.posts["my-id"] = album()
    app.enqueue([{"ref": "my-id", "kinds": ["image"]}])
    app.workers.shutdown(wait=True)
    app.shutdown()
    app = service.Service(tmp_path)
    try:
        state = app.state()
        assert not state["jobs"] and len(state["history"]) == 1
        row = state["history"][0]
        assert len(row["files"]) == 2
        assert "https:" not in json.dumps(row)
        app.control("clear", None)
        assert not app.state()["history"]
        assert Path(row["folder"]).is_dir()
    finally:
        app.shutdown()


def test_http_only_accepts_local_session(tmp_path):
    app = service.Service(tmp_path)
    server = LocalServer(0, app)
    runner = threading.Thread(target=server.serve_forever, daemon=True)
    runner.start()
    try:
        with requests.Session() as client:
            client.trust_env = False
            url = server.url + "/api/state"
            assert client.get(server.url, timeout=3).status_code == 200
            assert client.post(url, json={}, timeout=3).status_code == 403
            headers = {"X-ClipKoru": server.token}
            assert client.post(url, json={}, headers=headers, timeout=3).status_code == 200
            for key in ("Origin", "Host"):
                r = client.post(url, json={}, headers={**headers, key: "unrelated.invalid"}, timeout=3)
                assert r.status_code == 403
    finally:
        server.shutdown()
        server.server_close()
        app.shutdown()
