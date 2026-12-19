"""Outbound requests are limited to the official post and media hosts."""

from contextlib import contextmanager
from urllib.parse import urljoin, urlsplit

import requests

from .links import SHORT, SITES, matches, parse_link
from .model import Link, Problem

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36"
)
MOBILE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
)
CDNS = {
    "抖音": (
        "douyin.com",
        "iesdouyin.com",
        "snssdk.com",
        "douyinvod.com",
        "douyinpic.com",
        "byteimg.com",
        "bytecdn.cn",
        "bytedance.com",
        "pstatp.com",
        "douyinstatic.com",
        "ibytedtos.com",
        "zjcdn.com",
        "toutiao.com",
        "pkoplink.com",
        "douyinliving.com",
        "amemv.com",
        "douyincdn.com",
        "bytegoofy.com",
        "ixigua.com",
        "huoshan.com",
    ),
    "小红书": ("xhscdn.com", "xiaohongshu.com", "xhscdn.net", "redelight.cn"),
    "哔哩哔哩": (
        "hdslb.com",
        "bilibili.com",
        "bilivideo.cn",
        "bilivideo.com",
        "biliimg.com",
        "bilivideo.net",
        "akamaized.net",
        "biliapi.net",
        "biliapi.com",
        "edge.mountaintoys.cn",
    ),
    "X": ("twimg.com", "twitter.com", "x.com"),
}
REF = {
    "小红书": "https://www.xiaohongshu.com/",
    "抖音": "https://www.iesdouyin.com/",
    "X": "https://x.com/",
    "哔哩哔哩": "https://www.bilibili.com/",
}


def checked(url, domains):
    url = "https:" + url if url.startswith("//") else url
    if url.startswith("http://"):
        url = "https://" + url[7:]
    p = urlsplit(url)
    ports = (
        (None, 443, 4483, 8082)
        if matches(p.hostname or "", ("bilivideo.cn", "edge.mountaintoys.cn"))
        else (None, 443)
    )
    if (
        p.scheme != "https"
        or p.username is not None
        or p.port not in ports
        or "\\" in url
        or not matches(p.hostname or "", domains)
    ):
        raise Problem("平台返回了未支持的媒体域名。请尝试新的分享链接。")
    return url


def headers(site):
    return {
        "User-Agent": MOBILE if site == "抖音" else UA,
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Referer": REF[site],
    }


def expand(link: Link) -> Link:
    if link.mode != "short":
        return link
    domains = SITES[link.site] + tuple(k for k, v in SHORT.items() if v == link.site)
    url = link.url
    with requests.Session() as session:
        for _ in range(6):
            with session.get(
                checked(url, domains),
                headers=headers(link.site),
                stream=True,
                timeout=(7, 12),
                allow_redirects=False,
            ) as r:
                if not r.is_redirect:
                    break
                url = urljoin(url, r.headers["Location"])
                try:
                    final = parse_link(url)
                except Problem:
                    continue
                if final.site == link.site and final.mode != "short":
                    return final
    raise Problem("短链接未跳转到作品，请在浏览器打开后复制地址栏网址。")


@contextmanager
def response(site: str, url: str, *, page=False, byte_range=None):
    domains = SITES[site] if page else CDNS[site]
    request_headers = headers(site)
    if byte_range:
        request_headers["Range"] = "bytes=%d-%d" % byte_range
        request_headers["Accept-Encoding"] = "identity"
    with requests.Session() as session:
        for _ in range(7):
            with session.get(
                checked(url, domains),
                headers=request_headers,
                stream=True,
                allow_redirects=False,
                timeout=(8, 20),
            ) as r:
                if r.is_redirect:
                    url = urljoin(url, r.headers["Location"])
                    continue
                r.raise_for_status()
                yield r
                return
    raise Problem("媒体地址重定向过多，请重新解析。")


def read_small(r, limit: int) -> bytes:
    data = bytearray()
    for chunk in r.iter_content(65536):
        if len(data) + len(chunk) > limit:
            raise Problem("响应过大，无法读取。")
        data.extend(chunk)
    return bytes(data)


def page(link, url=None):
    with response(link.site, url or link.url, page=True) as r:
        return read_small(r, 10 << 20).decode("utf-8", "replace")


def describe(error) -> str:
    if isinstance(error, Problem):
        return str(error)
    if isinstance(error, requests.HTTPError):
        return f"平台返回 HTTP {error.response.status_code}，请确认作品公开可见，或重新复制分享链接。"
    if isinstance(error, requests.RequestException):
        return "网络连接失败或超时，请检查网络和系统代理后重试。"
    if isinstance(error, OSError):
        return "文件写入失败，请检查保存位置、权限和磁盘空间。"
    return "无法读取作品。请确认链接有效、公开可见，再试一次。"
