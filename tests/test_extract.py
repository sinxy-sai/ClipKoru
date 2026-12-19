import json

from clipkoru import extract
from clipkoru.links import parse_link
from clipkoru.model import Clip, Stream

DY = "7000000000000000001"
XHS = "0123456789abcdef01234567"


def test_x_mixed_media():
    link = parse_link("https://x.com/example/status/234567890")
    status = {
        "text": "图文 https://t.co/1",
        "extended_entities": {
            "media": [
                {"type": "photo", "media_url_https": "https://pbs.twimg.com/1.jpg"},
                {
                    "type": "video",
                    "media_url_https": "https://pbs.twimg.com/2.jpg",
                    "video_info": {
                        "duration_millis": 3150,
                        "variants": [
                            {
                                "content_type": "video/mp4",
                                "url": "https://video.twimg.com/720x1280/v.mp4",
                            },
                            {
                                "content_type": "application/x-mpegURL",
                                "url": "https://video.twimg.com/v.m3u8",
                            },
                        ],
                    },
                },
            ]
        },
    }
    post = extract.tweet_post(link, status)
    assert post.kinds == ["video", "image", "cover", "audio"]
    assert len(post.clips) == len(post.images) == 1
    assert post.images[0][0].endswith("?name=orig")
    assert post.clips[0].choose().quality == 720


def test_xhs_photo_album(monkeypatch):
    photos = [{"urlDefault": f"https://sns.xhscdn.com/{k}.jpg"} for k in range(3)]
    note = {"type": "normal", "title": "undefined", "imageList": photos}
    obj = {"note": {"noteDetailMap": {XHS: {"note": note}}}}
    html = (
        "window.__INITIAL_STATE__="
        + json.dumps(obj)[:-1]
        + ',"state":undefined,"ids":new Set([])}</script>'
    )
    monkeypatch.setattr(extract, "page", lambda *_: html)
    post = extract.resolve(parse_link("https://www.xiaohongshu.com/explore/" + XHS))
    assert len(post.images) == 3 and post.covers == post.images[:1]
    assert post.title == "undefined"
    assert post.kinds == ["image", "cover"]


def test_douyin_play_and_album(monkeypatch):
    item = {
        "aweme_id": DY,
        "video": {
            "play_addr": {
                "uri": "v0123456789",
                "url_list": ["https://aweme.snssdk.com/aweme/v1/playwm/?video_id=v0123456789"],
            },
            "width": 1920,
            "height": 1080,
        },
    }

    def page(*_):
        return "window._ROUTER_DATA = " + json.dumps(
            {"loaderData": {"layout": None, "post": {"videoInfoRes": {"item_list": [item]}}}}
        )

    monkeypatch.setattr(extract, "page", page)
    link = parse_link("https://www.douyin.com/video/" + DY)
    clip = extract.resolve(link).clips[0]
    assert "/play/" in clip.choose().urls[0]
    assert "720p" in clip.choose("720").urls[0]
    item["images"] = [
        {"url_list": ["https://p1.douyinpic.com/a.webp"]},
        {"url_list": ["https://p1.douyinpic.com/b.webp"]},
    ]
    album = extract.resolve(link)
    assert len(album.images) == 2 and not album.clips


def test_bili_album(monkeypatch):
    item = {
        "modules": {
            "module_dynamic": {"major": {"draw": {"items": [{"src": "https://i0.hdslb.com/a.jpg"}]}}}
        }
    }
    monkeypatch.setattr(extract, "page", lambda *_: json.dumps({"data": {"item": item}}))
    post = extract.resolve(parse_link("https://www.bilibili.com/opus/1234567890"))
    assert post.kinds == ["image", "cover"]


def test_quality_order():
    stream = Clip(
        [
            Stream(["1"], 1920, 1080, codec="hev1"),
            Stream(["2"], 1920, 1080, codec="avc1"),
            Stream(["3"], 1280, 720),
            Stream(["4"], 3840, 2160),
        ],
        [],
    )
    assert stream.choose().urls == ["4"]
    assert stream.choose("1080").urls == ["2"]
    assert stream.choose("720").urls == ["3"]
