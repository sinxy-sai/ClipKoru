"""Local-only job queue, state and history. Signed links stay in memory."""

import json
import os
import secrets
import sqlite3
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from . import __version__
from .download import Cancelled, download, thumbnail
from .extract import resolve
from .links import parse_link, split_share
from .model import Post, Problem
from .network import describe, expand
from .paths import default_downloads

PARSER_THREADS = 5
ACTIVE = ("waiting", "running", "stopping")
THEMES = ("system", "light", "dark")


def key():
    return secrets.token_hex(12)


@dataclass
class Job:
    post: Post
    ref: str
    kinds: list[str]
    settings: dict
    id: str = field(default_factory=key)
    cancel: threading.Event = field(default_factory=threading.Event)
    status: str = "waiting"
    label: str = "等待下载"
    amount: float = 0
    speed: int = 0

    def summary(self):
        return dict(
            id=self.id,
            ref=self.ref,
            **self.post.summary(),
            selected=self.kinds,
            status=self.status,
            label=self.label,
            progress=self.amount,
            speed=self.speed,
        )


class Service:
    def __init__(self, root, web=True):
        self.web = web
        self.lock = threading.RLock()
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.root / "state.sqlite", check_same_thread=False, timeout=10)
        with self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS history (id TEXT PRIMARY KEY, data TEXT)")
            self.db.execute("CREATE TABLE IF NOT EXISTS config (id INTEGER PRIMARY KEY, data TEXT)")
        self.workers = ThreadPoolExecutor(max_workers=3, thread_name_prefix="download")
        self.parsers = ThreadPoolExecutor(max_workers=PARSER_THREADS, thread_name_prefix="resolve")
        self.posts = {}
        self.jobs = {}
        self.thumbs = {}
        self.inflight = {}
        self.closed = False

    def theme(self):
        with self.lock:
            row = self.db.execute("SELECT data FROM config WHERE id=2").fetchone()
            return row[0] if row and row[0] in THEMES else "system"

    def set_theme(self, theme):
        if theme not in THEMES:
            raise Problem("请选择可用的外观模式。")
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO config VALUES(2,?)", (theme,))
        return {"theme": theme}

    def settings(self):
        row = self.db.execute("SELECT data FROM config WHERE id=1").fetchone()
        return (
            json.loads(row[0])
            if row
            else dict(directory=str(default_downloads(self.root)), quality="best", audio="mp3")
        )

    def configure(self, data):
        directory = str(data.get("directory") or "").strip()
        path = Path(directory)
        if (
            not path.is_absolute()
            or directory.startswith(("\\\\", "//"))
            or "\0" in directory
            or len(directory) > 160
        ):
            raise Problem("请设置本机上的绝对路径，长度不超过 160 个字符。")
        if data.get("audio") not in ("mp3", "m4a") or data.get("quality") not in (
            "best",
            "720",
            "1080",
        ):
            raise Problem("请选择可用的格式和画质。")
        path.mkdir(parents=True, exist_ok=True)
        row = dict(directory=str(path.resolve()), audio=data["audio"], quality=data["quality"])
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO config VALUES(1,?)", (json.dumps(row),))
        return row

    def state(self):
        with self.lock:
            rows = self.db.execute("SELECT data FROM history ORDER BY rowid DESC LIMIT 200")
            history = [json.loads(row[0]) for row in rows]
            for record in history:
                record["preview"] = record["ref"] in self.posts
            return dict(
                settings=self.settings(),
                theme=self.theme(),
                jobs=[j.summary() for j in reversed(self.jobs.values())],
                history=history,
                version=__version__,
                web=self.web,
            )

    def _prune(self):
        busy = {job.ref for job in self.jobs.values()}
        now = time.monotonic()
        for ref, post in list(self.posts.items()):
            if ref not in busy and (len(self.posts) > 100 or now - post.created > 3600):
                self.posts.pop(ref, None)
                self.thumbs.pop(ref, None)

    def inspect(self, text):
        items = split_share(text)
        work = [self.parsers.submit(lambda url: expand(parse_link(url)), raw) for raw in items]
        unique, errors = {}, []
        for raw, task in zip(items, work):
            try:
                link = task.result()
                if link.identity not in unique or (link.site == "小红书" and "xsec_token=" in link.url):
                    unique[link.identity] = link
            except Exception as e:
                errors.append(dict(source=urlsplit(raw).hostname or "链接", message=describe(e)))
        duplicates = len(items) - len(errors) - len(unique)
        work = [(link, self.parsers.submit(resolve, link)) for link in unique.values()]
        results = []
        for link, future in work:
            try:
                post = future.result()
                ref = key()
                results.append(dict(ref=ref, **post.summary()))
                with self.lock:
                    self.posts[ref] = post
            except Exception as e:
                errors.append(dict(source=link.site + " · " + link.key, message=describe(e)))
        with self.lock:
            self._prune()
        return dict(results=results, errors=errors, duplicates=duplicates)

    def preview(self, ref):
        with self.lock:
            if ref in self.thumbs:
                return self.thumbs[ref]
            post = self.posts.get(ref)
            if not post:
                raise Problem("预览已过期。")
            pending = self.inflight.get(ref)
            if pending is None:
                self.inflight[ref] = task = Future()
        if pending is not None:
            return pending.result()
        try:
            data = thumbnail(post)
            with self.lock:
                if ref in self.posts:
                    self.thumbs[ref] = data
            task.set_result(data)
            return data
        except Exception as exc:
            task.set_exception(exc)
            raise
        finally:
            with self.lock:
                self.inflight.pop(ref, None)

    def enqueue(self, items):
        if not isinstance(items, list) or not 1 <= len(items) <= 20:
            raise Problem("请先选择要下载的作品。")
        with self.lock:
            config = self.settings()
            pending = []
            if self.closed or len(self.jobs) + len(items) > 100:
                raise Problem("队列已满，请完成或移除部分任务。")
            for item in items:
                ref = item["ref"]
                post = self.posts.get(ref)
                if not post:
                    raise Problem("解析已过期，请重新解析。")
                kinds = list(dict.fromkeys(item["kinds"]))
                if not kinds or not set(kinds).issubset(post.kinds):
                    raise Problem("请至少选择一项可下载的内容。")
                pending.append(Job(post, ref, kinds, config))
            for job in pending:
                self.jobs[job.id] = job
                self.workers.submit(self._run, job)
        return dict(count=len(pending))

    def _run(self, job):
        def progress(amount, label, speed):
            with self.lock:
                if not job.cancel.is_set():
                    job.amount, job.label, job.speed = round(amount * 100, 1), label, int(speed)

        try:
            with self.lock:
                if job.cancel.is_set():
                    raise Cancelled()
                job.status = "running"
            if time.monotonic() - job.post.created > 600:
                progress(0, "刷新播放地址", 0)
                fresh = resolve(job.post.link)
                with self.lock:
                    self.posts[job.ref] = job.post = fresh
            cfg = job.settings
            result = download(
                job.post,
                job.kinds,
                cfg["directory"],
                cfg["quality"],
                cfg["audio"],
                job.cancel,
                progress,
            )
            with self.lock, self.db:
                record = dict(
                    id=job.id,
                    ref=job.ref,
                    **job.post.summary(),
                    selected=job.kinds,
                    timestamp=int(time.time()),
                    **result,
                )
                self.db.execute("INSERT INTO history VALUES (?,?)", (job.id, json.dumps(record)))
                self.db.execute(
                    "DELETE FROM history WHERE rowid NOT IN (SELECT rowid FROM history ORDER BY rowid DESC LIMIT 200)"
                )
                self.jobs.pop(job.id, None)
        except Cancelled:
            with self.lock:
                job.status, job.label, job.speed = "cancelled", "已取消", 0
        except Exception as e:
            with self.lock:
                job.status, job.label, job.speed = "failed", describe(e), 0

    def control(self, action, ident):
        with self.lock:
            job = self.jobs.get(ident)
            if action == "forget":
                with self.db:
                    self.db.execute("DELETE FROM history WHERE id=?", (ident,))
            elif action == "clear":
                with self.db:
                    self.db.execute("DELETE FROM history")
            elif not job:
                raise Problem("任务已结束，请刷新列表。")
            elif action == "cancel" and job.status in ACTIVE:
                job.cancel.set()
                job.status, job.label, job.speed = "stopping", "正在取消", 0
            elif action == "remove" and job.status not in ACTIVE:
                del self.jobs[ident]
            elif action == "retry" and job.status not in ACTIVE:
                job.cancel = threading.Event()
                job.status, job.label, job.amount = "waiting", "等待重试", 0
                job.settings = self.settings()
                if time.monotonic() - job.post.created > 30:
                    job.post.created = 0
                self.workers.submit(self._run, job)
            else:
                raise Problem("此任务当前不支持该操作。")
        return {}

    def open_folder(self, ident):
        with self.lock:
            if ident:
                row = self.db.execute("SELECT data FROM history WHERE id=?", (ident,)).fetchone()
                if not row:
                    raise Problem("下载记录不存在。")
                folder = Path(json.loads(row[0])["folder"])
            else:
                folder = Path(self.settings()["directory"])
                folder.mkdir(exist_ok=True, parents=True)
        if not folder.is_dir():
            raise Problem("此文件夹已被移动或删除。")
        if os.name != "nt":
            raise Problem("请通过系统文件管理器打开该目录。")
        os.startfile(str(folder), "open")
        return {}

    def shutdown(self):
        with self.lock:
            self.closed = True
            for job in self.jobs.values():
                job.cancel.set()
        self.parsers.shutdown(wait=True, cancel_futures=True)
        self.workers.shutdown(wait=True, cancel_futures=True)
        with self.lock:
            self.db.close()
