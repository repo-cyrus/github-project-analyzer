"""RepoLens desktop launcher and loopback-only JSON service (Python 3.11+)."""

import argparse
import json
import os
import re
import socket
import sys
import threading
import time
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

from github_data import analyze, parse_repo, ReportError
from discovery import Discovery


ROOT = Path(__file__).resolve().parent
LOCAL = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "RepoLens"
ASSETS = {"index.html": "text/html; charset=utf-8", "style.css": "text/css; charset=utf-8",
          "dna.js": "text/javascript; charset=utf-8",
          "app.js": "text/javascript; charset=utf-8", "charts.js": "text/javascript; charset=utf-8",
          "ui.js": "text/javascript; charset=utf-8", "report.js": "text/javascript; charset=utf-8",
          "summit.png": "image/png", "logo.svg": "image/svg+xml"}
PORT = 18736


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf8")


def preserve_fields(report, old):
    """Only borrow missing metrics for the same project, retaining their dates."""
    if not old or report["empty"] or (report["created"] or "")[:10] != (old["created"] or "")[:10]:
        return
    same_branch = report["branch"] == old["branch"]
    fields = ["stars", "forks", "issues", "pulls", "contributors", "languages"]
    if same_branch:
        fields.extend(["commits", "recent", "activity"])
    for key in fields:
        if (report[key] is None or report[key] == []) and old[key] not in (None, []):
            report[key] = old[key]
            report.setdefault("previous", {})[key] = old.get("previous", {}).get(key, old["fetched"])


class Reports:
    def __init__(self, directory):
        self.file = directory / "history.json"
        self.exports = (Path.home() / "Downloads" / "RepoLens") if directory == LOCAL else (directory / "reports").resolve()
        self.lock = threading.RLock()
        self.network = threading.BoundedSemaphore(3)
        self.discovery = Discovery(ROOT / "examples" / "dna_index.json")
        self.examples = []
        for key in ("next.js", "react", "core", "vscode"):
            path = ROOT / "examples" / (key + ".json")
            if path.is_file():
                self.examples.append(json.loads(path.read_text("utf8")))
        self.history = []
        self.warning = ""
        try:
            saved = json.loads(self.file.read_text("utf8"))
            if not isinstance(saved, list):
                raise ValueError
            self.history = [item for item in saved if isinstance(item, dict) and item.get("name") and item.get("fetched")][:30]
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            self.warning = "本机历史文件暂时无法读取。新分析仍可使用。"
        for report in self.examples + self.history:
            self.discovery.upgrade(report)

    def save(self, reports):
        with self.lock:
            try:
                self.file.parent.mkdir(exist_ok=True, parents=True)
                temp = self.file.with_suffix(".tmp")
                temp.write_bytes(encode(reports))
                temp.replace(self.file)
            except OSError:
                raise ReportError("无法写入本机历史文件，请检查磁盘空间或文件权限。") from None
            self.history = reports

    def fetch(self, raw, force):
        requested = parse_repo(raw)
        match = requested.lower()
        with self.lock:
            cached = next((r for r in self.history if match in (r["name"].lower(), r.get("alias"))), None)
        if cached and not force:
            age = datetime.now(timezone.utc) - datetime.fromisoformat(cached["fetched"])
            if 0 <= age.total_seconds() < 600:
                return dict(report=cached, cached=True)
        if not self.network.acquire(blocking=False):
            raise ReportError("已有多个分析正在进行，请稍后再试。")
        try:
            data = analyze(requested)
        finally:
            self.network.release()
        if data["name"].lower() != match:
            data["alias"] = match
        warning = ""
        with self.lock:
            old = next((r for r in self.history + self.examples if r["name"].lower() == data["name"].lower()), None)
            preserve_fields(data, old)
            reports = [data] + [r for r in self.history if r["name"].lower() != data["name"].lower()][:29]
            try:
                self.save(reports)
            except ReportError as exc:
                warning = str(exc)
        return dict(report=data, warning=warning)

    def delete(self, name, all_items):
        with self.lock:
            keep = [] if all_items else [r for r in self.history if r["name"] != parse_repo(name)]
            self.save(keep)
            return dict(history=self.history)

    def export(self, payload):
        kind, body = payload.get("kind"), payload.get("data")
        if kind not in ("html", "md") or not isinstance(body, str):
            raise ValueError
        if kind == "html":
            if not body.startswith('<!doctype html><html lang="zh-CN"><meta charset="utf-8">'):
                raise ValueError
            # The offline report is static, even when opened from a file URL.
            policy = """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'">"""
            body = body.replace('<meta charset="utf-8">', '<meta charset="utf-8">' + policy, 1)
        elif not body.startswith("# "):
            raise ValueError
        title = re.sub(r"[^a-zA-Z0-9_.\-\u4e00-\u9fff]", "-", str(payload.get("title", "")))[:75]
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        path = self.exports / f"GitHub 项目分析与对比-{title}-{stamp}.{kind}"
        try:
            self.exports.mkdir(exist_ok=True, parents=True)
            with path.open("x", encoding="utf8", newline="\n") as f:
                f.write(body)
        except OSError:
            raise ReportError("保存报告失败，请检查下载目录的权限和剩余空间。") from None
        return dict(path=str(path), folder=str(self.exports))

    def open_exports(self):
        try:
            if self.exports.is_dir() and hasattr(os, "startfile"):
                os.startfile(str(self.exports))
                return dict(ok=True)
        except OSError:
            pass
        raise ReportError(f"无法自动打开，请在文件管理器中进入 {self.exports}")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def respond(self, status, body, mime="application/json; charset=utf-8"):
        content = body if isinstance(body, bytes) else encode(body)
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(content)

    def allowed(self):
        host = self.headers.get("Host", "")
        if host not in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"):
            return False
        if self.headers.get("Origin", "http://" + host) != "http://" + host:
            return False
        return self.headers.get("Sec-Fetch-Site", "none") in ("none", "same-origin")

    def do_GET(self):
        if not self.allowed():
            return self.respond(403, {"error": "仅允许本机访问。"})
        self.server.seen = time.monotonic()
        path = self.path.partition("?")[0]
        if path == "/api/ping":
            return self.respond(200, {"app": "RepoLens", "version": 2})
        if path == "/api/state":
            store = self.server.store
            with store.lock:
                return self.respond(200, dict(examples=store.examples, history=store.history,
                                              catalog=store.discovery.index, warning=store.warning))
        name = "index.html" if path == "/" else path.removeprefix("/")
        if name not in ASSETS or not (ROOT / "static" / name).is_file():
            return self.respond(404, {"error": "资源不存在。"})
        self.respond(200, (ROOT / "static" / name).read_bytes(), ASSETS[name])

    def do_POST(self):
        if not self.allowed() or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self.respond(403, {"error": "请从应用内操作。"})
        self.server.seen = time.monotonic()
        store = self.server.store
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= (2_000_000 if self.path == "/api/export" else 8192):
                raise ValueError
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError
            if self.path == "/api/analyze":
                result = store.fetch(payload.get("repo"), payload.get("force") is True)
            elif self.path == "/api/similar":
                result = store.discovery.search(payload.get("feature"), payload.get("force") is True)
            elif self.path == "/api/delete":
                result = store.delete(payload.get("repo"), payload.get("all") is True)
            elif self.path == "/api/export":
                result = store.export(payload)
            elif self.path == "/api/open-exports":
                result = store.open_exports()
            else:
                return self.respond(404, {"error": "未知操作。"})
        except ReportError as exc:
            return self.respond(422, {"error": str(exc)})
        except (ValueError, TypeError):
            return self.respond(400, {"error": "数据格式有误，请检查仓库地址。"})
        except Exception:
            return self.respond(502, {"error": "暂时无法读取仓库数据，请稍后重试。"})
        return self.respond(200, result)


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, port, folder):
        super().__init__(("127.0.0.1", port), Handler)
        self.store = Reports(folder)
        self.timeout = 1
        self.seen = time.monotonic()

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(15)
        return connection, address

    def handle_error(self, request, address):
        if not isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionError, socket.timeout)):
            super().handle_error(request, address)


def main():
    parser = argparse.ArgumentParser(description="GitHub 项目分析与对比")
    parser.add_argument("--no-open", action="store_true", help="只启动本地服务")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--data-dir", type=Path, default=LOCAL)
    args = parser.parse_args()
    try:
        app = LocalServer(args.port, args.data_dir)
    except OSError:
        if args.no_open:
            raise
        url = f"http://127.0.0.1:{args.port}/"
        try:
            with urlopen(url + "api/ping", timeout=1) as r:
                if json.loads(r.read(128)).get("app") == "RepoLens":
                    webbrowser.open(url)
                    return
        except (OSError, ValueError, AttributeError):
            pass
        app = LocalServer(0, args.data_dir)
    url = f"http://127.0.0.1:{app.server_port}/"
    if sys.stdout:
        print("GitHub 项目分析与对比  " + url, flush=True)
    with app:
        if not args.no_open:
            webbrowser.open(url)
        try:
            while args.no_open or time.monotonic() - app.seen < 240:
                app.handle_request()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
