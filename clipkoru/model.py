from __future__ import annotations

from dataclasses import dataclass, field
from time import monotonic


class Problem(Exception):
    """A short, safe error message that can be shown in the UI."""


@dataclass(frozen=True)
class Link:
    site: str
    key: str
    url: str
    mode: str = "video"

    @property
    def identity(self):
        return (self.site, self.key, self.mode == "opus")


@dataclass
class Stream:
    urls: list[str]
    height: int = 0
    width: int = 0
    size: int = 0
    codec: str = ""
    bitrate: float = 0

    @property
    def quality(self):
        return min(self.width, self.height) if self.width and self.height else self.height


@dataclass
class Clip:
    variants: list[Stream]
    cover: list[str]
    duration: float = 0
    audio: list[str] = field(default_factory=list)
    silent: bool = False

    def choose(self, limit="best") -> Stream:
        options = self.variants
        if limit != "best":
            available = [v for v in options if 0 < v.quality <= int(limit)]
            if available:
                options = available
            else:
                return min(options, key=lambda v: v.quality or 9999)
        return max(
            options, key=lambda v: (v.quality, v.codec.startswith(("avc", "h264")), v.bitrate, v.size)
        )


@dataclass
class Post:
    link: Link
    title: str
    author: str = ""
    clips: list[Clip] = field(default_factory=list)
    images: list[list[str]] = field(default_factory=list)
    created: float = field(default_factory=monotonic)

    @property
    def covers(self):
        return [v.cover for v in self.clips if v.cover] or self.images[:1]

    @property
    def kinds(self):
        kinds = []
        if self.clips:
            kinds.append("video")
        if self.images:
            kinds.append("image")
        if self.covers:
            kinds.append("cover")
        if any(not v.silent for v in self.clips):
            kinds.append("audio")
        return kinds

    def summary(self):
        best = self.clips[0].choose() if self.clips else None
        return dict(
            site=self.link.site,
            key=self.link.key,
            title=self.title,
            author=self.author,
            kinds=self.kinds,
            images=len(self.images),
            videos=len(self.clips),
            duration=round(sum(c.duration for c in self.clips)),
            width=best.width if best else 0,
            height=best.height if best else 0,
            preview=bool(self.covers),
        )
