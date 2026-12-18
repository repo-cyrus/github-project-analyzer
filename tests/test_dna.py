"""Regression checks for public evidence, local upgrades and peer discovery."""

import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
import app
import discovery
import github_data as gh
from dna import fingerprint, readme_rows, clean_markdown

INDEX = SRC / "examples" / "dna_index.json"


def ids(items):
    return [x["id"] for x in items]


class Evidence(unittest.TestCase):
    def test_cross_language_and_independent_evidence(self):
        report = dict(description="HTTP client", topics=["python", "http-client"],
                      _prose=readme_rows("<h2>功能</h2><ul><li>上传<strong>文件</strong></li>"
                                         "<li>支持文件上传</li><li>HTTP 客户端</li></ul>"),
                      _modules=["src/cookies.py", "src/unknown.py"])
        gh.add_dna(report)
        self.assertEqual(ids(report["dna"]), ["http-client", "file-upload", "cookies"])
        self.assertEqual([p["source"] for p in report["dna"][0]["proof"]], ["简介", "主题", "README"])
        self.assertEqual(len(report["dna"][1]["proof"]), 1)
        self.assertEqual(report["dna"][2]["proof"][0], dict(source="目录", text="src/cookies.py"))
        self.assertNotIn("_prose", report)
        self.assertNotIn("_modules", report)
        self.assertIn("file-upload", ids(fingerprint(dict(description="File uploads"))))

    def test_plans_and_examples_do_not_become_features(self):
        rows = readme_rows("""
          <h2>Features</h2><ul><li>文件同步</li><li>不支持视频编辑</li>
          <li><input type="checkbox" disabled>语音识别</li></ul>
          <pre>curl: file uploads</pre><script>backup tool</script><del>HTTP client</del>
          <h2>🚧 Roadmap</h2><h3>Images</h3><p>Image generation</p>
          <h2>Current</h2><p>字幕翻译。暂未支持自动化测试。</p>
          <h2>Sponsors</h2><p>AI chat</p>
        """)
        self.assertCountEqual(ids(fingerprint({}, rows)), ["file-sync", "translation", "subtitles"])
        raw = clean_markdown("## 📌 未来计划\n### 生成图片\n### 视频下载\n## 功能\n"
                             "- [ ] 自动翻译\n- 文件同步\n~~~\nHTTP client\n~~~\n")
        self.assertEqual(ids(fingerprint({}, raw)), ["file-sync"])

    def test_markdown_fallback_is_bounded_and_preserves_original_words(self):
        rows = clean_markdown("## 功能\n- 导出乐谱：支持打印\n- 导出乐谱\n- 暂不支持语音识别")
        evidence = fingerprint({}, rows)
        self.assertEqual(ids(evidence), ["doc:导出乐谱"])
        self.assertEqual(evidence[0]["label"], "导出乐谱")
        self.assertLessEqual(len(readme_rows("<p>test</p>" * 500)), 220)
        self.assertLessEqual(len(fingerprint(dict(topics=list(discovery.RULES)))), 12)

    def test_project_name_stars_and_languages_cannot_imply_a_feature(self):
        self.assertEqual(fingerprint(dict(name="a/http-client", topics=["python"], stars=9999)), [])
        self.assertEqual(fingerprint(dict(description="HTTP client", empty=True)), [])
        self.assertEqual(fingerprint(dict(description="A helper for Visual Studio Code")), [])
        self.assertEqual(ids(fingerprint(dict(description="HTTP client"),
                              [("Chromium only sends this over HTTP/2 or HTTP/3.", False)])), ["http-client"])

    def test_refresh_keeps_feature_sources_scoped_to_one_commit(self):
        catalog = discovery.Discovery(INDEX)
        sample = next(x for x in catalog.index if x["name"] == "psf/requests")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "history.json"
            path.write_text(json.dumps([dict(name=sample["name"], fetched=sample["fetched"],
                                             recent=[dict(sha=sample["revision"])])]), "utf8")
            original = path.read_bytes()
            reports = app.Reports(Path(tmp))
            self.assertEqual(reports.history[0]["dna"], sample["dna"])
            self.assertEqual(original, path.read_bytes())
            self.assertTrue(all(r.get("dna") and not r.get("dna_legacy") for r in reports.examples))
        other = dict(name=sample["name"], revision="different", description="文件同步")
        catalog.upgrade(other)
        self.assertEqual(ids(other["dna"]), ["file-sync"])
        self.assertTrue(other["dna_legacy"])

    def test_index_has_unique_ids_and_evidence(self):
        catalog = discovery.Discovery(INDEX).index
        self.assertEqual(len(catalog), len({x["name"].lower() for x in catalog}))
        for repo in catalog:
            self.assertTrue(repo["revision"])
            self.assertEqual(len(ids(repo["dna"])), len(set(ids(repo["dna"]))))
            for f in repo["dna"]:
                self.assertTrue(f["proof"])
                self.assertTrue(all(p["text"] for p in f["proof"]))
                self.assertTrue(discovery.query_for(f["id"]))


class Search(unittest.TestCase):
    def test_invalid_search_never_reaches_github(self):
        with patch("discovery.request") as req:
            for key in [None, [], "user:abc", "", "doc:!!!"]:
                with self.assertRaises(gh.ReportError):
                    discovery.online(key)
            req.assert_not_called()
        self.assertEqual(discovery.query_for('doc:导出乐谱" user:abc'), '"导出乐谱 user abc" in:readme')

    def test_search_filters_inactive_repos_and_keeps_public_preview_on_timeout(self):
        item = dict(full_name="org/tool", topics=["ocr"], description="文字识别")
        payload = {"items":[item, dict(item, full_name="org/fork", fork=True),
                            dict(item, full_name="org/old", archived=True),
                            dict(item, full_name="org/private", private=True),
                            dict(item, full_name="not-a-repo")]}
        with patch("discovery.request", return_value=payload) as request, \
                patch("discovery.inspect_candidate", side_effect=TimeoutError) as inspect:
            result = discovery.online("ocr")
            inspect.assert_called_once_with("org/tool")
            q = parse_qs(urlsplit(request.call_args.args[0]).query)["q"][0]
            self.assertEqual(q, "topic:ocr archived:false fork:false")
        self.assertEqual([r["name"] for r in result["candidates"]], ["org/tool"])
        self.assertEqual(ids(result["candidates"][0]["dna"]), ["ocr"])

    def test_cached_search_and_explicit_retry(self):
        service = discovery.Discovery(INDEX)
        with patch("discovery.online", return_value={"candidates":[]}) as search:
            self.assertNotIn("cached", service.search("http-client"))
            self.assertTrue(service.search("http-client")["cached"])
            self.assertNotIn("cached", service.search("http-client", force=True))
            self.assertEqual(search.call_count, 2)
        with patch("discovery.request", side_effect=TimeoutError):
            with self.assertRaisesRegex(gh.ReportError, "暂时连不上"):
                service.search("ocr")
            self.assertNotIn("ocr", service.cache)
            self.assertTrue(service.search("http-client")["cached"])


if __name__ == "__main__":
    unittest.main()
