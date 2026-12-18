"""Small public-repository index and on-demand GitHub search for functional peers."""

import json
import re
import threading
import time
from html import unescape
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode

from dna import RULES
from github_data import (WEB, NETWORK_ERRORS, ReportError, add_dna, parse_repo,
                         parse_page, request)

SEARCH = "https://api.github.com/search/repositories?"
DETAILS = ThreadPoolExecutor(max_workers=4, thread_name_prefix="dna")
QUERIES = {
    "ui-framework": "topic:frontend topic:ui",
    "code-editor": "topic:text-editor",
    "web-framework": "topic:web-framework",
    "http2": "topic:http2",
    "http-server": "topic:http-server",
    "repository-analysis": "github repository analyzer",
    "plugin-system": "topic:plugins",
    "streaming-download": '"streaming downloads"',
    "connection-pooling": '"connection pooling"',
    "file-upload": "topic:file-upload",
    "interceptors": '"request interceptors" in:readme',
    "request-cancellation": '"request cancellation" in:readme',
    "timeout": '"request timeout"',
    "decompression": '"automatic decompression"',
}


def query_for(key):
    if isinstance(key, str) and key in RULES:
        return QUERIES.get(key, "topic:" + key)
    if isinstance(key, str) and key.startswith("doc:"):
        terms = re.findall(r"[\w-]+", key[4:48])
        if terms:
            return '"' + " ".join(terms) + '" in:readme'
    raise ReportError("请选择报告中已经识别的功能。")


def profile(report):
    fields = ("name", "revision", "readme_path", "fetched", "dna", "dna_sources", "archived", "fork")
    return {k:report[k] for k in fields if k in report}


def inspect_candidate(name):
    data = parse_page(request(WEB + name, html=True, timeout=4))
    add_dna(data)
    return profile(data)


def search_page(query):
    data = request(WEB+"search?"+urlencode({"q":query,"type":"repositories"}),timeout=5)
    route = data["payload"]["blackbirdSearchRoute"]
    rows = []
    for match in route["results"][:10]:
        if not match.get("public") or match.get("archived") or match.get("mirror"):
            continue
        repo = match["repo"]["repository"]
        plain = unescape(re.sub("<[^>]*>", "", match.get("hl_trunc_description") or ""))
        rows.append(dict(full_name=repo["owner_login"]+"/"+repo["name"],
                         description=plain, topics=match.get("topics") or []))
    return dict(items=rows)


def online(key):
    query = query_for(key) + " archived:false fork:false"
    try:
        data = request(SEARCH + urlencode({"q":query,"per_page":18}), timeout=6)
    except NETWORK_ERRORS as exc:
        try:
            data = search_page(query)
        except NETWORK_ERRORS:
            if isinstance(exc, HTTPError) and exc.code in (403,429):
                raise ReportError("GitHub 暂时限制了搜索次数，稍后可以重新搜索。") from None
            raise ReportError("暂时连不上 GitHub 搜索。") from None
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ReportError("GitHub 暂未返回有效的搜索结果。")
    profiles = {}
    for raw in data["items"][:18]:
        if not isinstance(raw, dict) or raw.get("archived") or raw.get("fork") or raw.get("private"):
            continue
        try:
            name = parse_repo(raw.get("full_name"))
        except ReportError:
            continue
        row = {"name": name, "description": (raw.get("description") or "")[:600],
               "topics": (raw.get("topics") or [])[:20]}
        add_dna(row)
        profiles[name.lower()] = profile(row)
    # The search response normally only has descriptions and topics.
    # Read a few public README pages for additional, independent evidence.
    jobs = {DETAILS.submit(inspect_candidate, row["name"]): k for k, row in list(profiles.items())[:4]}
    done, pending = wait(jobs, timeout=6)
    for job in pending:
        job.cancel()
    for job in done:
        try:
            detail = job.result()
            if detail.get("dna") or detail.get("fork") or detail.get("archived"):
                profiles[jobs[job]] = detail
        except (ReportError, *NETWORK_ERRORS):
            pass
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return dict(query=query, checked=len(profiles), fetched=stamp,
                candidates=[dict(item, fetched=stamp) for item in profiles.values()
                            if item.get("dna") and not item.get("archived") and not item.get("fork")])


class Discovery:
    def __init__(self, path):
        self.index = json.loads(path.read_text("utf8"))
        self.cache = {}
        self.lock = threading.Lock()
        self.slots = threading.BoundedSemaphore(2)

    def upgrade(self, report):
        """Enrich a legacy report in memory, only reusing evidence at the same commit."""
        if "dna" in report:
            return
        sha = report.get("revision") or (report.get("recent") or [{}])[0].get("sha")
        entry = next((r for r in self.index if r["name"].lower() == report["name"].lower()
                      and sha and sha == r.get("revision")), None)
        if entry:
            for k in ("dna","dna_sources","readme_path","revision"):
                if k in entry:
                    report[k] = entry[k]
        else:
            add_dna(report)
            report["dna_legacy"] = True

    def search(self, key, force=False):
        query_for(key)
        with self.lock:
            cached = self.cache.get(key)
            if not force and cached and time.monotonic() - cached[0] < 600:
                return dict(cached[1], cached=True)
        if not self.slots.acquire(blocking=False):
            raise ReportError("其他功能还在搜索，请稍后重试。")
        try:
            result = online(key)
        finally:
            self.slots.release()
        with self.lock:
            if len(self.cache) >= 32:
                self.cache.pop(next(iter(self.cache)))
            self.cache[key] = (time.monotonic(), result)
        return result
