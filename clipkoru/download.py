"""Stream public media to disk. Only complete tasks become visible in history."""

from __future__ import annotations

import io
import re
import subprocess
import unicodedata
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic

import imageio_ffmpeg
import requests
from PIL import Image, ImageOps, UnidentifiedImageError

from .model import Post, Problem
from .network import read_small, response

OUTPUT_LOCK = Lock()
FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp", "GIF": "gif", "AVIF": "avif", "BMP": "bmp"}


class Cancelled(Exception):
    pass


def safe_name(text, length=64):
    clean = re.sub(
        r'[\x00-\x1f<>:"/\\|?*\u202a-\u202e\u2066-\u2069]+', " ", unicodedata.normalize("NFKC", text)
    )
    clean = " ".join(clean.split())[:length].strip(" .")
    if re.match(r"^(con|aux|nul|prn|com[0-9]|lpt[0-9])(\.|$)", clean, re.I):
        clean = "_" + clean
    return clean or "作品"


def thumbnail(post: Post) -> bytes:
    for url in (post.covers or [[]])[0][:4]:
        try:
            with response(post.link.site, url) as r:
                body = read_small(r, 16 << 20)
            with Image.open(io.BytesIO(body)) as img:
                if img.width * img.height > 48000000:
                    continue
                img.thumbnail((520, 360))
                out = io.BytesIO()
                ImageOps.exif_transpose(img).convert("RGB").save(out, "JPEG", quality=86)
                return out.getvalue()
        except (OSError, Problem, ValueError, Image.DecompressionBombError):
            continue
    raise Problem("没有可用预览。")


def ffmpeg(inputs, output, mode, check):
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-loglevel", "error", "-y"]
    for file in inputs:
        cmd += ["-protocol_whitelist", "file", "-f", "mov", "-i", str(file)]
    if mode == "video":
        cmd += ["-map", "0:v:0", "-map", "1:a:0", "-c", "copy", "-movflags", "+faststart"]
    else:
        cmd += ["-map", "0:a:0", "-vn"]
        if mode == "mp3":
            cmd += ["-c:a", "libmp3lame", "-q:a", "2"]
        else:
            cmd += ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]
    cmd += [str(output)]
    with subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as proc:
        try:
            while proc.poll() is None:
                check()
                try:
                    proc.wait(timeout=0.2)
                except subprocess.TimeoutExpired:
                    pass
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    if proc.returncode or not output.is_file() or output.stat().st_size < 32:
        raise Problem(
            "视频合并失败，请重试。" if mode == "video" else "未能提取音轨，请确认视频有声音。"
        )


def file_type(path, picture):
    if not picture:
        with path.open("rb") as f:
            if f.read(16)[4:8] != b"ftyp":
                raise Problem("播放地址未返回有效的 MP4 媒体，请重新解析。")
        return "mp4"
    try:
        with Image.open(path) as image:
            ext = FORMATS.get(image.format)
            image.verify()
        if ext:
            return ext
    except (UnidentifiedImageError, ValueError, SyntaxError, OSError, Image.DecompressionBombError):
        pass
    raise Problem("返回的图片无效，请重新解析。")


def stream_to_disk(site, url, target, picture, report, check):
    # Bilibili video servers can reject open or unbounded requests.
    ranged = site == "哔哩哔哩" and not picture
    received, size = 0, 0
    start = monotonic()
    with target.open("wb") as out:
        while True:
            check()
            span = (received, received + (8 << 20) - 1) if ranged else None
            with response(site, url, byte_range=span) as r:
                partial = r.status_code == 206
                if partial:
                    m = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", r.headers.get("Content-Range", ""))
                    if (
                        not m
                        or int(m[1]) != received
                        or int(m[2]) < received
                        or (size and size != int(m[3]))
                    ):
                        raise Problem("视频分段不连续，请重新解析。")
                    size, end = int(m[3]), int(m[2]) + 1
                elif r.status_code == 200 and not received:
                    size = end = int(r.headers.get("Content-Length") or 0)
                else:
                    raise Problem("平台没有返回完整的媒体文件。")
                if "text/" in r.headers.get("Content-Type", ""):
                    raise Problem("媒体链接已过期，请重新解析。")
                for chunk in r.iter_content(128 * 1024):
                    check()
                    out.write(chunk)
                    received += len(chunk)
                    if picture and received > 128 << 20:
                        raise Problem("单张图片超过 128 MB。")
                    report(received / size if size else 0, received / max(0.01, monotonic() - start))
                if not received or (end and received != end) or (size and received > size):
                    raise Problem("媒体传输中断，请重试。")
                if not partial or received == size:
                    return
                ranged = True


def fetch(site, choices, target, picture, report, check):
    last = None
    for url in choices[:6]:
        check()
        try:
            stream_to_disk(site, url, target, picture, report, check)
            return file_type(target, picture)
        except (requests.RequestException, Problem) as exc:
            last = exc
    raise last or Problem("找不到可用的媒体源。")


def download(post, kinds, directory, quality, audio_format, cancel, progress):
    """Reuse a single transfer when video and extracted audio are both selected."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    selected = set(kinds)
    if not selected or not selected.issubset(post.kinds):
        raise Problem("这条作品没有所选的资源，请重新解析。")
    if quality not in ("best", "1080", "720") or audio_format not in ("mp3", "m4a"):
        raise Problem("不支持此下载格式。")

    def check():
        if cancel.is_set():
            raise Cancelled()

    clips = []
    for i, clip in enumerate(post.clips, 1):
        video, audio = "video" in selected, "audio" in selected and not clip.silent
        if video or audio:
            clips.append((i, clip, video, audio))
    pictures = []
    for kind, label, groups in (("image", "图片", post.images), ("cover", "封面", post.covers)):
        if kind in selected:
            for i, group in enumerate(groups, 1):
                pictures.append((label + (f"_{i:02}" if len(groups) > 1 else ""), group))
    total = len(pictures) + sum(
        int(v or not c.audio) + int(bool(c.audio)) + int(v and bool(c.audio)) + int(a)
        for _, c, v, a in clips
    )
    done = 0

    def transfer(label, choices, path, picture=False):
        nonlocal done
        progress(done / total, label, 0)
        ext = fetch(
            post.link.site,
            choices,
            path,
            picture,
            lambda part, speed: progress((done + part) / total, label, speed),
            check,
        )
        done += 1
        return ext

    def convert(label, inputs, path, mode):
        nonlocal done
        check()
        progress(done / total, label, 0)
        ffmpeg(inputs, path, mode, check)
        done += 1

    with TemporaryDirectory(dir=directory, prefix=".clipkoru-") as tmp:
        temp = Path(tmp)
        ready = temp / "ready"
        ready.mkdir()
        for index, clip, video, audio in clips:
            suffix = f"_{index:02}" if len(post.clips) > 1 else ""
            video_source, audio_source = temp / "stream.mp4", temp / "sound.m4a"
            if video or not clip.audio:
                best = clip.choose(quality)
                options = list(best.urls)
                if post.link.site == "抖音":
                    options += [
                        u
                        for v in clip.variants
                        if v.quality <= best.quality
                        for u in v.urls
                        if u not in options
                    ]
                transfer("下载视频" if video else "获取音轨", options, video_source)
            if clip.audio:
                transfer("下载音轨", clip.audio, audio_source)
            else:
                audio_source = video_source
            if audio:
                convert(
                    "提取音频", [audio_source], ready / f"音频{suffix}.{audio_format}", audio_format
                )
            if video:
                target = ready / f"视频{suffix}.mp4"
                if clip.audio:
                    convert("合并音视频", [video_source, audio_source], target, "video")
                else:
                    video_source.rename(target)
        for name, choices in pictures:
            source = temp / "image.part"
            ext = transfer(f"下载{name}", choices, source, True)
            source.rename(ready / f"{name}.{ext}")
        check()
        title = safe_name(post.title, 54)
        stem = f"{title} [{safe_name(post.link.key, 32)}]"
        size = sum(f.stat().st_size for f in ready.iterdir())
        names = sorted(p.name for p in ready.iterdir())
        if not names:
            raise Problem("任务没有产生可保存的媒体。")
        with OUTPUT_LOCK:
            folder = directory / stem
            i = 1
            while folder.exists():
                i += 1
                folder = directory / f"{stem} ({i})"
            ready.rename(folder)
        progress(1, "已完成", 0)
        return dict(folder=str(folder), files=names, size=size)
