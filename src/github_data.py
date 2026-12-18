"""Small, read-only client for public GitHub repository reports."""

import base64
import gzip
import json
import re
import ssl
import time
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timezone
from html import unescape
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, quote
from urllib.request import HTTPSHandler, HTTPRedirectHandler, Request, build_opener

from insights import enrich
from dna import clean_markdown, fingerprint, readme_rows


class ReportError(Exception):
    """A message that is safe to show directly to the reader."""


def parse_repo(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 2048:
        raise ReportError("请粘贴公开仓库的链接，例如 https://github.com/facebook/react")
    raw = value.strip()
    if raw.lower().startswith("git@github.com:"):
        raw = raw[15:]
    if re.match(r"^(www\.)?github\.com/", raw, re.I):
        raw = "https://" + raw
    if "://" in raw:
        try:
            url = urlsplit(raw)
            if url.scheme not in ("https", "http") or url.netloc.lower() not in ("github.com", "www.github.com"):
                raise ValueError
        except ValueError:
            raise ReportError("仅支持 github.com 上的公开仓库，请检查链接。") from None
        raw = "/".join(url.path.lstrip("/").split("/")[:2])
    raw = raw.rstrip("/")
    if raw.lower().endswith(".git"):
        raw = raw[:-4]
    if not re.fullmatch(r"[0-9A-Za-z](?:[0-9A-Za-z-]{0,37}[0-9A-Za-z])?/[a-zA-Z0-9_.-]{1,100}", raw) or raw.split("/")[-1] in (".", ".."):
        raise ReportError("请输入完整的仓库地址或「作者/项目名」，例如 facebook/react。")
    return raw


class GitHubRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if target.scheme != "https" or target.netloc != urlsplit(req.full_url).netloc:
            raise URLError("Unexpected repository redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


SSL_CONTEXT = ssl.create_default_context()
WEB = "https://github.com/"
API = "https://api.github.com/repos/"
RAW = "https://raw.githubusercontent.com/"
NETWORK_ERRORS = (OSError, HTTPException, EOFError, RecursionError, ValueError, KeyError, TypeError, IndexError, AttributeError)


def request(url, *, html=False, timeout=6, pages=False):
    headers = {"User-Agent": "RepoLens/2.0 (public repository analysis)", "Accept-Language": "en", "Accept-Encoding": "gzip"}
    if not html:
        headers["Accept"] = "application/json"
        if url.startswith(WEB):
            headers["X-Requested-With"] = "XMLHttpRequest"
    client = build_opener(HTTPSHandler(context=SSL_CONTEXT), GitHubRedirect())
    limit = 6_000_000 if html else 1_500_000
    start = time.monotonic()
    with client.open(Request(url, headers=headers), timeout=timeout) as res:
        if res.status == 202:
            return None
        stream = gzip.GzipFile(fileobj=res) if res.headers.get("Content-Encoding") == "gzip" else res
        content = bytearray()
        while len(content) <= limit:
            if time.monotonic() - start > timeout + 1:
                raise TimeoutError("Slow response")
            chunk = stream.read1(65536)
            if not chunk:
                break
            content.extend(chunk)
        if len(content) > limit:
            raise ValueError("Response too large")
        body = content.decode("utf-8-sig", errors="replace")
        data = body if html else json.loads(body)
        if pages:
            last = re.search(r'[?&]page=(\d+)[^>]*>;\s*rel="last"', res.headers.get("Link", ""))
            return int(last[1]) if last else (len(data) if not res.headers.get("Link") else None)
        return data


def optional(url, timeout=6):
    try:
        return request(url, timeout=timeout)
    except HTTPError:
        return None
    except (HTTPException, OSError, EOFError):
        if timeout > 4:
            return optional(url, 4)
        return None
    except NETWORK_ERRORS:
        return None


def number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        n = int(str(value).replace(",", ""))
        return n if n >= 0 else None
    except ValueError:
        return None


def _public_url(url):
    try:
        parts = urlsplit(url or "")
        if parts.scheme in ("https", "http") and parts.hostname and not parts.username:
            return parts.geturl()[:1024]
    except ValueError:
        pass
    return ""


def base_report(name):
    return dict(name=name, description="", homepage="", topics=[], branch="",
                license="", created=None, archived=False, fork=False, empty=False,
                stars=None, forks=None, issues=None, pulls=None, watchers=None,
                contributors=None, commits=None, releases=None, release=None,
                files=[], docs=[], languages=[], recent=[], activity=[], headings=[])


def parse_page(page):
    payload, counts = {}, {}
    for block in re.findall(r'<script\b[^>]*type="application/json"[^>]*>(.*?)</script>', page, re.S):
        if '"contextRegion"' not in block and '"codeView' not in block and '"sidebarAbout"' not in block:
            continue
        try:
            data = json.loads(block)
        except ValueError:
            continue
        if not isinstance(data, dict):
            continue
        region = data.get("props", {}).get("contextRegion", {})
        for item in region.get("localNavigation", []):
            counts[item.get("id")] = number(item.get("count"))
        if "codeViewRepoRoute" in data.get("payload", {}) or "sidebarAbout" in data.get("payload", {}):
            payload = data["payload"]
    meta = payload["codeViewLayoutRoute"]["repo"]
    sidebar = payload.get("sidebarAbout") or {}
    route = payload.get("codeViewRepoRoute") or {}
    overview = route.get("overview") or {}
    license_info = (sidebar.get("repo") or {}).get("license") or {}
    report = base_report(parse_repo(meta["ownerLogin"] + "/" + meta["name"]))
    if not sidebar and not meta.get("isEmpty"):
        raise ValueError("Missing repository overview")
    report.update(revision=(route.get("refInfo") or {}).get("currentOid", ""),
                  description=(sidebar.get("description") or "")[:600],
                  homepage=_public_url(sidebar.get("website")),
                  topics=[(topic.get("name") if isinstance(topic, dict) else str(topic)) for topic in sidebar.get("topics", [])[:20]],
                  branch=meta.get("defaultBranch") or "",
                  license=license_info.get("spdxId") or license_info.get("name") or "",
                  created=meta.get("createdAt"), archived=bool(meta.get("isArchived")),
                  fork=bool(meta.get("isFork")), empty=bool(meta.get("isEmpty")),
                  stars=number(sidebar.get("stargazerCount")), forks=number(sidebar.get("forksCount")),
                  watchers=number(sidebar.get("watcherCount")), issues=counts.get("issues"),
                  pulls=counts.get("pull-requests"), commits=number(overview.get("commitCount")),
                  releases=number(((sidebar.get("sections") or {}).get("releases") or {}).get("releaseCount")))
    for f in (route.get("tree") or {}).get("items", [])[:500]:
        if f.get("path"):
            report["files"].append({"path": f["path"][:300], "dir": f.get("contentType") == "directory"})
    for f in overview.get("overviewFiles", []):
        if not f.get("path"):
            continue
        report["docs"].append(f["path"][:300])
        if f.get("preferredFileType") == "readme":
            report["_prose"] = readme_rows(f.get("richText") or "")
            report["readme_path"] = f["path"][:300]
            matches = re.findall(r"<h[23]\b[^>]*>(.*?)</h[23]>", f.get("richText") or "", re.S | re.I)
            report["headings"] = [unescape(re.sub("<[^>]*>", "", h)).strip()[:80] for h in matches[:12]]
    return report


def from_api(name):
    meta = request(API + name)
    report = base_report(parse_repo(meta["full_name"]))
    report.update(description=(meta.get("description") or "")[:600],
                  homepage=_public_url(meta.get("homepage")), topics=meta.get("topics", [])[:20],
                  branch=meta.get("default_branch", ""), created=meta.get("created_at"),
                  archived=bool(meta.get("archived")), fork=bool(meta.get("fork")),
                  license=(meta.get("license") or {}).get("spdx_id", ""),
                  stars=number(meta.get("stargazers_count")), forks=number(meta.get("forks_count")),
                  watchers=number(meta.get("subscribers_count")))
    # REST's open_issues_count includes pull requests. Subtract only a known PR count.
    report["combined"] = number(meta.get("open_issues_count"))
    report["has_issues"] = meta.get("has_issues", True)
    return report


def repository(name, *, retry=True):
    try:
        return parse_page(request(WEB + name, html=True))
    except HTTPError as exc:
        if exc.code == 404:
            raise ReportError("没找到这个公开仓库。请检查拼写，或确认仓库是否已设为私有。") from None
        if exc.code in (403, 429):
            raise ReportError("GitHub 暂时限制了访问，请稍后重试。已保存的报告仍可查看。") from None
    except (HTTPException, OSError, EOFError):
        if retry:
            return repository(name, retry=False)
    except NETWORK_ERRORS:
        pass
    try:
        return from_api(name)
    except HTTPError as exc:
        if exc.code == 404:
            raise ReportError("仓库不存在或未公开，请检查链接。") from None
        if exc.code in (403, 429):
            raise ReportError("GitHub 暂时无法提供这个项目的数据，请稍后重试。") from None
    except NETWORK_ERRORS:
        pass
    raise ReportError("连接 GitHub 失败。请检查网络后重试，也可以打开历史报告。")


def recent_commits(name):
    data = optional(WEB + name + "/commits")
    rows = []
    if data:
        for group in data["payload"]["commitsRoute"]["commitGroups"]:
            for commit in group["commits"]:
                who = (commit.get("authors") or [{}])[0]
                rows.append(dict(sha=commit["oid"], at=commit["committedDate"],
                                 message=commit["shortMessage"][:200],
                                 author=who.get("login") or who.get("displayName") or "—"))
                if len(rows) == 6:
                    return rows
        return rows
    for commit in optional(API + name + "/commits?per_page=6", 4) or []:
        info = commit["commit"]
        rows.append(dict(sha=commit["sha"], at=info["committer"]["date"],
                         message=info["message"].splitlines()[0][:200],
                         author=(commit.get("author") or {}).get("login") or info["author"]["name"]))
    return rows


def activity(name):
    url = WEB + name + "/graphs/commit-activity-data"
    raw = optional(url)
    if not raw:
        time.sleep(0.7)
        raw = optional(url, 4) or optional(API + name + "/stats/commit_activity", 4)
    if not isinstance(raw, list):
        return []
    today = datetime.now(timezone.utc).date()
    points = {}
    for row in raw:
        for i, count in enumerate(row["days"][:7]):
            day = datetime.fromtimestamp(int(row["week"]) + i * 86400, timezone.utc).date()
            if day <= today and number(count) is not None:
                points[day.isoformat()] = number(count)
    return sorted(points.items())[-366:]


def languages(name):
    data = optional(WEB + name + "/_sidebar/languages")
    if data is not None and "languages" in data:
        return [{"name": x["name"], "percent": float(x["percentage"])}
                for x in data["languages"] if 0 <= float(x["percentage"]) <= 100]
    amounts = optional(API + name + "/languages", 4) or {}
    total = sum(amounts.values())
    return [{"name": lang, "percent": round(size * 100 / total, 2)}
            for lang, size in amounts.items() if total]


def latest(name):
    data = optional(WEB + name + "/_sidebar/releases")
    if data is not None:
        item = data.get("latestRelease") or {}
        if item.get("path"):
            tag = item["path"].partition("/releases/tag/")[2]
            return dict(tag=(tag or item.get("name", ""))[:100], at=item.get("publishedAt"))
        return None
    item = optional(API + name + "/releases/latest", 4)
    return dict(tag=item["tag_name"][:100], at=item["published_at"]) if item else None


def contributors(name):
    data = optional(WEB + name + "/_sidebar/contributors") or {}
    return number(data.get("contributorCount"))


def root_files(name):
    files = optional(API + name + "/contents") or []
    return [{"path": f["path"][:300], "dir": f["type"] == "dir"} for f in files[:500]]


def api_count(name, resource):
    return request(API + name + "/" + resource + "?per_page=1", pages=True, timeout=5)


def readme_api(name):
    item = optional(API + name + "/readme", 4) or {}
    if item.get("encoding") != "base64" or not item.get("content"):
        return []
    text = base64.b64decode(item["content"]).decode("utf8", errors="replace")
    return clean_markdown(text)


def module_folder(report):
    folders = {x["path"] for x in report["files"] if x["dir"]}
    slug = report["name"].split("/")[1].lower()
    for path in ("packages", "crates", "extensions", "src/" + slug, slug, "src", "lib"):
        if path in folders:
            return path
    return None


def module_paths(report, folder):
    ref = quote(report.get("revision") or report["branch"], safe="")
    subpath = quote(folder, safe="/")
    result = optional(f'{WEB}{report["name"]}/tree/{ref}/{subpath}', 4) or {}
    items = result.get("payload", {}).get("codeViewTreeRoute", {}).get("tree", {}).get("items", [])
    return [f["path"] for f in items[:180] if f.get("path", "").startswith(folder + "/")]


def add_dna(report):
    rows = report.pop("_prose", [])
    modules = report.pop("_modules", [])
    report["dna"] = fingerprint(report, rows, modules)
    report["dna_sources"] = [tag for tag, present in (
        ("简介", report.get("description")), ("主题", report.get("topics")),
        ("README", rows or report.get("headings")), ("目录", report.get("files") or modules)) if present]


POOL = ThreadPoolExecutor(max_workers=12, thread_name_prefix="public-data")


def analyze(value):
    report = repository(parse_repo(value))
    name = report["name"]
    tasks = {}
    if not report["empty"]:
        tasks = dict(recent=recent_commits, activity=activity, languages=languages,
                     contributors=contributors, release=latest)
        if not report["files"]:
            tasks["files"] = root_files
        if "combined" in report:
            tasks["pulls"] = lambda repo: api_count(repo, "pulls")
            tasks["commits"] = lambda repo: api_count(repo, "commits")
        if not report.get("_prose"):
            tasks["_prose"] = readme_api
        folder = module_folder(report)
        if folder and (report.get("revision") or report.get("branch")):
            tasks["_modules"] = lambda repo: module_paths(report, folder)
        if any(f["path"] == "package.json" for f in report["files"]):
            tasks["package"] = lambda repo: optional(RAW + repo + "/HEAD/package.json")
    jobs = {POOL.submit(func, name): key for key, func in tasks.items()}
    done, pending = wait(jobs, timeout=13)
    for job in pending:
        job.cancel()
    for job in done:
        try:
            report[jobs[job]] = job.result()
        except NETWORK_ERRORS:
            pass  # Optional panels explicitly distinguish missing data from zero.
    combined = report.pop("combined", None)
    enabled = report.pop("has_issues", True)
    if enabled and combined is not None and report["pulls"] is not None:
        if combined >= report["pulls"]:
            report["issues"] = combined - report["pulls"]
    report["fetched"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    package = report.pop("package", None)
    add_dna(report)
    enrich(report, package if isinstance(package, dict) else {})
    return report
