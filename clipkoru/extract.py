"""Post metadata adapters. Never evaluate the scripts embedded in a share page."""

import json
import re
from urllib.parse import parse_qs, urlsplit

from yt_dlp import YoutubeDL
from yt_dlp.extractor.bilibili import BiliBiliIE
from yt_dlp.extractor.twitter import TwitterIE
from yt_dlp.utils import ExtractorError

from .model import Clip, Post, Problem, Stream
from .network import page


def urls(*sources):
    out = []
    for source in sources:
        for value in source if isinstance(source, (list, tuple)) else [source]:
            if (
                isinstance(value, str)
                and value.startswith(("https://", "http://", "//"))
                and value not in out
            ):
                out.append(value)
    return out


def state(raw, name):
    match = re.search(r"(?:window\.)?" + re.escape(name) + r"\s*=\s*", raw)
    if not match:
        return {}
    data = raw[match.end() :].split("</script>", 1)[0].strip()
    # Xiaohongshu also emits JS-only values outside the note object.
    data = re.sub(
        r'"(?:[^"\\]|\\.)*"|new Set\(\[\]\)|\bundefined\b',
        lambda m: m[0] if m[0].startswith('"') else "null",
        data,
    )
    try:
        return json.JSONDecoder().raw_decode(data)[0]
    except ValueError:
        return {}


def dy_image(obj):
    return urls(
        (obj.get("display_image") or {}).get("url_list"),
        obj.get("url_list"),
        (obj.get("origin_image") or {}).get("url_list"),
    )


def douyin(link):
    for mode in ["note", "video"] if link.mode == "note" else ["video", "note"]:
        data = state(page(link, f"https://www.iesdouyin.com/share/{mode}/{link.key}/"), "_ROUTER_DATA")
        items = [
            item
            for loader in (data.get("loaderData") or {}).values()
            if loader
            for name in ("videoInfoRes", "noteInfoRes")
            for item in ((loader.get(name) or {}).get("item_list") or [])
            if str(item.get("aweme_id")) == link.key
        ]
        if items:
            break
    if not items:
        raise Problem("抖音没有返回公开作品，请在手机端重新复制分享链接。")
    item = items[0]
    images = [dy_image(o) for o in (item.get("images") or item.get("image_infos") or [])]
    post = Post(
        link,
        item.get("desc") or "抖音作品",
        (item.get("author") or {}).get("nickname", ""),
        images=[u for u in images if u],
    )
    video = item.get("video") or {}
    if post.images:
        return post
    play = video.get("play_addr") or {}
    variants = []
    for f in video.get("bit_rate") or []:
        a = f.get("play_addr") or {}
        choices = [u for u in urls(a.get("url_list")) if "/playwm/" not in u]
        if choices:
            variants.append(
                Stream(choices, a.get("height", 0), a.get("width", 0), bitrate=f.get("bit_rate") or 0)
            )
    direct = [u for u in urls(play.get("url_list")) if "/playwm/" not in u]
    if direct:
        variants.append(Stream(direct, video.get("height") or 0, video.get("width") or 0))
    # Use the public playback endpoint, never the watermarked share download.
    vid = play.get("uri") or next(
        (
            parse_qs(urlsplit(u).query)["video_id"][0]
            for u in urls(play.get("url_list"))
            if "video_id=" in u
        ),
        "",
    )
    if re.fullmatch(r"[\w-]{8,100}", vid, re.ASCII):
        width, height = video.get("width") or 0, video.get("height") or 0
        origin = min(width, height) or 1080
        for q in dict.fromkeys([min(origin, 1080), min(origin, 720)]):
            paths = [f"https://aweme.snssdk.com/aweme/v1/play/?video_id={vid}&ratio={q}p&line=0"]
            variants.append(Stream(paths, round(height * q / origin), round(width * q / origin)))
    if variants:
        cover = dy_image(video.get("origin_cover") or {}) or dy_image(video.get("cover") or {})
        post.clips.append(Clip(variants, cover, (video.get("duration") or 0) / 1000))
    return post


def xiaohongshu(link):
    data = state(page(link), "__INITIAL_STATE__")
    note = data.get("note", {}).get("noteDetailMap", {}).get(link.key, {}).get("note") or {}
    if not note:
        raise Problem("未读取到小红书笔记，请重新分享并保留完整的 xsec_token 参数。")
    post = Post(
        link,
        note.get("title") or (note.get("desc") or "")[:90] or "小红书笔记",
        (note.get("user") or {}).get("nickname", ""),
    )
    photos = []
    for img in note.get("imageList") or []:
        candidates = urls(
            img.get("urlDefault"),
            img.get("url"),
            img.get("urlPre"),
            [i.get("url") for i in img.get("infoList") or []],
        )
        if candidates:
            photos.append(candidates)
    video = note.get("video") or {}
    streams = (video.get("media") or {}).get("stream") or {}
    if not any(streams.values()) and video.get("mediaV2"):
        streams = json.loads(video["mediaV2"]).get("stream") or {}
    variants = []
    duration = (video.get("capa") or {}).get("duration") or 0
    for codec, variants_group in streams.items():
        for v in variants_group or []:
            options = urls(
                v.get("masterUrl"), v.get("master_url"), v.get("backupUrls"), v.get("backup_urls")
            )
            if not options or v.get("drmType") or v.get("drm_type"):
                continue
            variants.append(
                Stream(
                    options,
                    v.get("height") or 0,
                    v.get("width") or 0,
                    v.get("size") or 0,
                    codec,
                    v.get("avgBitrate") or 0,
                )
            )
            if v.get("duration"):
                duration = v["duration"] / 1000
    if variants:
        post.clips.append(Clip(variants, photos[0] if photos else [], duration))
    elif note.get("type") == "video":
        raise Problem("此笔记没有可用的公开视频源。请尝试新的分享链接。")
    else:
        post.images = photos
    return post


class QuietLog:
    def debug(self, *_):
        pass

    def warning(self, *_):
        pass

    def error(self, *_):
        pass


def ydl():
    return YoutubeDL(
        {
            "quiet": True,
            "no_warnings": True,
            "logger": QuietLog(),
            "cachedir": False,
            "skip_download": True,
            "socket_timeout": 15,
            "retries": 1,
            "extractor_retries": 1,
            "noplaylist": True,
            "playlist_items": "1",
            "ignore_no_formats_error": True,
        }
    )


class MirrorBiliIE(BiliBiliIE):
    """Preserve the backup servers in the DASH manifest for unreliable CDNs."""

    def extract_formats(self, play_info):
        formats = super().extract_formats(play_info)
        dash = play_info.get("dash") or {}
        mirrors = {
            v.get("baseUrl") or v.get("base_url"): v.get("backupUrl") or v.get("backup_url")
            for key in ("video", "audio")
            for v in dash.get(key) or []
        }
        for fmt in formats:
            fmt["mirrors"] = mirrors.get(fmt.get("url"))
        return formats


def bili_sources(fmt):
    options = urls(fmt["url"], fmt.get("mirrors"))
    return sorted(options, key=lambda u: urlsplit(u).port not in (None, 443))


def bilibili(link):
    if link.mode == "opus":
        raw = page(link, f"https://api.bilibili.com/x/polymer/web-dynamic/v1/detail?id={link.key}")
        item = (json.loads(raw).get("data") or {}).get("item") or {}
        mods = item.get("modules") or {}
        dyn = mods.get("module_dynamic") or {}
        major = dyn.get("major") or {}
        opus = major.get("opus") or {}
        pics = opus.get("pics") or (major.get("draw") or {}).get("items") or []
        title = opus.get("title") or (dyn.get("desc") or opus.get("summary") or {}).get("text")
        return Post(
            link,
            (title or "哔哩哔哩动态")[:100],
            (mods.get("module_author") or {}).get("name", ""),
            images=[urls(pic.get("src"), pic.get("url")) for pic in pics],
        )
    with ydl() as client:
        client.add_info_extractor(MirrorBiliIE())
        info = client.extract_info(link.url, ie_key=MirrorBiliIE.ie_key(), download=False)
    if not info:
        raise Problem("B 站暂时没有返回可下载的视频。")
    formats = [
        f
        for f in info.get("formats") or []
        if f.get("protocol") in ("http", "https") and not f.get("has_drm")
    ]
    audio = sorted(
        [f for f in formats if f.get("vcodec") == "none"],
        key=lambda a: ((a.get("acodec") or "").startswith("mp4a"), a.get("tbr") or 0),
        reverse=True,
    )
    video = [f for f in formats if f.get("vcodec") != "none" and f.get("ext") == "mp4"]
    separate = any(v.get("acodec") == "none" for v in video) and bool(audio)
    variants = [
        Stream(
            bili_sources(f),
            f.get("height") or 0,
            f.get("width") or 0,
            f.get("filesize") or 0,
            f.get("vcodec") or "",
            f.get("tbr") or 0,
        )
        for f in video
        if (f.get("acodec") == "none") == separate
    ]
    if not variants:
        raise Problem("未匹配到 B 站可直接播放的公开 MP4 流。")
    clip = Clip(
        variants,
        urls(info.get("thumbnail")),
        info.get("duration") or 0,
        [url for f in audio for url in bili_sources(f)] if separate else [],
    )
    return Post(link, info.get("title") or link.key, info.get("uploader") or "", [clip])


def twitter(link):
    # yt-dlp's regular Twitter video extractor drops photos from mixed posts.
    # Read the same status once, retaining all photo and MP4 variants.
    with ydl() as client:
        ie = TwitterIE(client)
        ie.initialize()
        try:
            status = ie._extract_status(link.key)
        except ExtractorError as error:
            if getattr(error.cause, "status", None) not in (403, 429, 502, 503):
                raise
            try:
                status = ie._call_syndication_api(link.key)
            except ExtractorError:
                raise Problem("X 暂时拒绝了公开访问，请检查网络或稍后重新解析。") from None
    return tweet_post(link, status)


def tweet_post(link, status):
    text = status.get("full_text") or status.get("text") or ""
    title = re.sub(r"https?://t\.co/\S+", "", text).strip()[:100] or "X 帖子"
    post = Post(link, title, (status.get("user") or {}).get("name") or "")
    media = list(
        (status.get("extended_entities") or {}).get("media") or status.get("mediaDetails") or []
    )
    bindings = (status.get("card") or {}).get("binding_values") or {}
    if isinstance(bindings, dict):
        raw = (bindings.get("unified_card") or {}).get("string_value")
        if raw:
            try:
                embedded = json.loads(raw).get("media_entities") or {}
                media.extend(embedded.values())
            except (ValueError, AttributeError):
                pass
    if not media:
        media = ((status.get("quoted_status") or {}).get("extended_entities") or {}).get("media") or []
    seen = set()
    for entry in media:
        src = entry.get("media_url_https") or entry.get("media_url")
        if src and src in seen:
            continue
        seen.add(src)
        images = urls(src + ("&" if "?" in src else "?") + "name=orig", src) if src else []
        if entry.get("type") == "photo" and images:
            post.images.append(images)
            continue
        data = entry.get("video_info") or {}
        variants = []
        for v in data.get("variants") or []:
            if v.get("content_type") != "video/mp4" or not v.get("url"):
                continue
            dim = re.search(r"/(\d+)x(\d+)/", v["url"])
            w, h = (int(dim[1]), int(dim[2])) if dim else (0, 0)
            variants.append(Stream([v["url"]], h, w, bitrate=v.get("bitrate") or 0))
        if variants:
            post.clips.append(
                Clip(
                    variants,
                    images,
                    (data.get("duration_millis") or 0) / 1000,
                    silent=entry.get("type") == "animated_gif",
                )
            )
    return post


def resolve(link):
    post = {"抖音": douyin, "小红书": xiaohongshu, "哔哩哔哩": bilibili, "X": twitter}[link.site](link)
    post.title = " ".join(post.title.split())[:150] or link.key
    post.images = [p for p in post.images if p]
    if not post.kinds:
        raise Problem("这条作品没有可直接下载的公开图片或视频。")
    return post
