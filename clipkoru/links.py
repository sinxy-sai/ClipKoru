"""Normalize pasted prose. Only known post paths can reach a site extractor."""

import html
import re
from urllib.parse import parse_qs, urlsplit, urlunsplit

from .model import Link, Problem

MAX_LINKS = 20
URL = re.compile(
    r"""https?://[a-zA-Z0-9.-]+(?::\d+)?(?:[/?#][a-zA-Z0-9_~!$&'()*+,;=:@%./?#-]*)?""", re.I
)
SHORT = {
    "v.douyin.com": "抖音",
    "xhslink.com": "小红书",
    "www.xhslink.com": "小红书",
    "b23.tv": "哔哩哔哩",
    "bili2233.cn": "哔哩哔哩",
    "t.co": "X",
}
SITES = {
    "抖音": ("douyin.com", "iesdouyin.com"),
    "小红书": ("xiaohongshu.com",),
    "哔哩哔哩": ("bilibili.com",),
    "X": ("twitter.com", "x.com"),
}


def matches(host: str, domains) -> bool:
    return any(host == d or host.endswith("." + d) for d in domains)


def split_share(text: str) -> list[str]:
    if not isinstance(text, str) or len(text) > 32000:
        raise Problem("一次最多粘贴 32,000 个字符。")
    clean = re.sub(r"\\([:./?=&_%#-])", r"\1", html.unescape(text))
    clean = re.sub(r"[\u200b\ufeff]", "", clean)
    urls = list(dict.fromkeys(m[0].rstrip(".,!?;')") for m in URL.finditer(clean)))
    if not urls:
        raise Problem("没有找到网址，请粘贴包含 https:// 的作品链接或分享文案。")
    if len(urls) > MAX_LINKS:
        raise Problem(f"每次最多解析 {MAX_LINKS} 条链接，请分批添加。")
    return urls


def parse_link(raw: str) -> Link:
    try:
        p = urlsplit(raw)
        if p.scheme not in ("https", "http") or p.username is not None or p.port is not None:
            raise Problem("请使用平台原始分享链接。")
    except ValueError:
        raise Problem("链接格式错误。") from None
    host = p.hostname or ""
    path, query = p.path, parse_qs(p.query)
    url = urlunsplit(("https", host, path, p.query, ""))
    if host in SHORT and re.fullmatch(r"/[\w/-]{2,150}", path, re.ASCII):
        return Link(SHORT[host], path, url, "short")
    if host in ("douyin.com", "www.douyin.com", "m.douyin.com", "www.iesdouyin.com", "iesdouyin.com"):
        m = re.match(r"/(?:share/)?(video|note|slides)/(\d{10,22})(?:/|$)", path)
        key = m[2] if m else query.get("modal_id", [""])[0]
        if re.fullmatch(r"\d{10,22}", key):
            mode = "note" if m and m[1] in ("note", "slides") else "video"
            return Link("抖音", key, f"https://www.douyin.com/{mode}/{key}", mode)
    elif host in ("xiaohongshu.com", "www.xiaohongshu.com", "m.xiaohongshu.com"):
        if m := re.match(
            r"/(?:discovery/item|explore|user/profile/[\da-f]+|search_result)/([\da-fA-F]{24})(?:/|$)",
            path,
        ):
            return Link("小红书", m[1], urlunsplit(("https", "www.xiaohongshu.com", path, p.query, "")))
    elif host in ("bilibili.com", "www.bilibili.com", "m.bilibili.com", "t.bilibili.com"):
        if m := re.match(r"/video/(BV[\da-zA-Z]{10}|av\d+)(?:/|$)", path, re.I):
            part = query.get("p", ["1"])[0]
            part = int(part) if re.fullmatch(r"[1-9]\d{0,3}", part) else 1
            key = m[1] + (f"-P{part}" if part > 1 else "")
            return Link("哔哩哔哩", key, f"https://www.bilibili.com/video/{m[1]}/?p={part}")
        if m := re.match(r"/(?:opus/|dynamic/)?(\d{8,22})(?:/|$)", path):
            return Link("哔哩哔哩", m[1], f"https://www.bilibili.com/opus/{m[1]}", "opus")
    elif host in (
        "x.com",
        "www.x.com",
        "mobile.x.com",
        "twitter.com",
        "www.twitter.com",
        "mobile.twitter.com",
    ):
        if m := re.match(r"/(?:[a-zA-Z0-9_]+|i/web)/status(?:es)?/(\d{6,22})(?:/|$)", path):
            return Link("X", m[1], f"https://x.com/i/status/{m[1]}")
    raise Problem("不支持此网址，请使用抖音、小红书、哔哩哔哩或 X 的单条作品链接。")
