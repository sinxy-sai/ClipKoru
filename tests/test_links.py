import pytest

from clipkoru.links import parse_link, split_share
from clipkoru.model import Problem
from clipkoru.network import CDNS, checked


def test_pasted_share_prose():
    raw = r"""【图文示例】 😆 https\://www\.xiaohongshu.com/discovery/item/0123456789abcdef01234567?source=webshare&xsec_token=example=&xsec_source=pc_share\
    视频示例 https\://v.douyin.com/sampleLink/ 复制此链接，打开应用
    https\://www\.douyin.com/jingxuan?modal_id=7000000000000000001\
    【视频】https\://www\.bilibili.com/video/BV1234567890/?share_source=copy_web&vd_source=example\
    https\://x.com/example/status/1000000000000000001?a=1&s=20\ """
    links = [parse_link(url) for url in split_share(raw)]
    assert [x.site for x in links] == ["小红书", "抖音", "抖音", "哔哩哔哩", "X"]
    assert "xsec_token=example=" in links[0].url
    assert links[1].mode == "short"
    assert links[2].key == "7000000000000000001"
    assert links[3].key == "BV1234567890"
    assert links[4].key == "1000000000000000001"


@pytest.mark.parametrize(
    "url",
    [
        "https://x.com.example.org/t/status/123456789",
        "https://x.com:1234/t/status/123456789",
        "http://127.0.0.1/video/BV1234567890",
        "https://user@x.com/t/status/123456789",
        "https://www.bilibili.com/video/",
        "file:///Windows",
    ],
)
def test_allowlist(url):
    with pytest.raises(Problem):
        parse_link(url)


def test_parts_and_links():
    assert parse_link("https://m.bilibili.com/video/BV1234567890?p=2").key.endswith("-P2")
    assert parse_link("https://b23.tv/sample").mode == "short"
    assert parse_link("https://twitter.com/i/web/status/200000000001/photo/1").site == "X"
    assert parse_link("https://www.douyin.com/note/712345678901").mode == "note"
    assert parse_link("https://xhslink.com/a/abcdef").mode == "short"
    assert parse_link("https://t.bilibili.com/123456789").mode == "opus"
    assert len(split_share("https://x.com/a/status/1234567。https://x.com/a/status/1234567")) == 1
    with pytest.raises(Problem):
        split_share("here is no link")
    with pytest.raises(Problem):
        split_share(" ".join("https://x.com/x/status/123456" + str(i) for i in range(21)))


def test_media_checks():
    assert checked("http://i1.hdslb.com/file", CDNS["哔哩哔哩"]) == "https://i1.hdslb.com/file"
    for url in (
        "https://twimg.com.bad.site/1",
        "https://user@video.twimg.com/a",
        "http://localhost:8080",
        "file:///video.twimg.com/foo",
    ):
        with pytest.raises(Problem):
            checked(url, CDNS["X"])
