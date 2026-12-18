"""Offline checks for link normalization, analysis, storage and the loopback API."""

import json
import sys
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import app
import github_data as gh
from insights import enrich


class ReadPublicRepo(unittest.TestCase):
    def test_links(self):
        for value in (" owner/foo.bar ", "https://github.com/owner/foo.bar.git",
                      "github.com/owner/foo.bar/", "git@github.com:owner/foo.bar.git",
                      "https://github.com/owner/foo.bar/tree/main?x=y#fragment"):
            self.assertEqual(gh.parse_repo(value), "owner/foo.bar")

    def test_only_github(self):
        for value in ("", None, 100, "../foo", "owner/..", "a/b/c", "x/%2e%2e",
                      "https://github.com.other.site/u/r", "https://user@github.com/x/r",
                      "evil.com/a/b", "file:///etc/test", "https://github.com/owner"):
            with self.assertRaises(gh.ReportError):
                gh.parse_repo(value)

    def test_html_payload(self):
        repo = {"ownerLogin":"user", "name":"proj", "defaultBranch":"trunk", "isArchived":True}
        doc = {"payload":{"codeViewLayoutRoute":{"repo":repo},
                          "codeViewRepoRoute":{"tree":{"items":[{"path":"src","contentType":"directory"}]},
                             "overview":{"commitCount":"4,301", "overviewFiles":[{"path":"README.md",
                              "preferredFileType":"readme","richText":"<h2>How to <i>install</i></h2>"}]}},
                          "sidebarAbout":{"stargazerCount":0,"forksCount":20,
                              "website":"javascript:bad", "repo":{"license":{"spdxId":"MIT"}}}}}
        region = {"props":{"contextRegion":{"localNavigation":[{"id":"issues","count":2},{"id":"pull-requests","count":4}]}}}
        html = "".join('<script type="application/json">'+json.dumps(data)+'</script>' for data in [doc,region])
        r = gh.parse_page(html)
        enrich(r, {})
        self.assertEqual([r[k] for k in ('stars','forks','issues','pulls','commits')], [0,20,2,4,4301])
        self.assertEqual(r['headings'],["How to install"])
        self.assertEqual(r["guide"]["source"],"src")
        self.assertEqual(r["homepage"],"")
        self.assertTrue(r["archived"])

    def test_activity_is_utc_and_excludes_future(self):
        with patch.object(gh,"optional",return_value=[{"week":1703980800,"days":[0,2,3,4,5,6,7]},
                                                       {"week":4102444800,"days":[200]}]):
            days=gh.activity("owner/proj")
        self.assertEqual(days[0], ("2023-12-31",0))
        self.assertEqual(days[-1], ("2024-01-06",7))
        self.assertEqual(len(days),7)

    def test_api_fallback_splits_pulls(self):
        data=gh.base_report("owner/test")
        data["combined"]=25
        with patch.object(gh,"repository",return_value=data), patch.object(gh,"optional",return_value=None), \
             patch.object(gh,"activity",return_value=[]), patch.object(gh,"api_count",return_value=9):
            result=gh.analyze("owner/test")
        self.assertEqual((result["issues"],result["pulls"]),(16,9))
        self.assertEqual(result["languages"],[])

    def test_cached_values_keep_provenance_and_real_zeros(self):
        old = gh.base_report("owner/proj") | dict(fetched="2025-01-01T00:00:00Z", branch="main",
                       issues=123, commits=800, contributors=31, previous={"contributors":"2024-01-01T00:00:00Z"})
        new = gh.base_report("owner/proj") | dict(branch="main", issues=0)
        app.preserve_fields(new, old)
        self.assertEqual(new["issues"],0)
        self.assertEqual(new["commits"],800)
        self.assertEqual(new["previous"],{"commits":old["fetched"], "contributors":old["previous"]["contributors"]})

    def test_empty_repo_and_changed_branch(self):
        old=gh.base_report("owner/x") | dict(branch="master", fetched="2026-01-01", commits=80, stars=5)
        new=gh.base_report("owner/x") | dict(branch="main")
        app.preserve_fields(new,old)
        self.assertIsNone(new["commits"])
        self.assertEqual(new["stars"],5)
        with patch.object(gh,"repository",return_value=gh.base_report("a/b") | dict(empty=True)):
            self.assertIn("还没有",gh.analyze("a/b")["overview"])


class Service(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.db = app.Reports(self.directory)

    def test_history_persistence_and_cache(self):
        def result(name):
            return gh.base_report(name) | {"fetched":datetime.now(timezone.utc).isoformat()}
        with patch.object(app,"analyze",side_effect=result) as mocked:
            self.db.fetch("demo/repo",False)
            self.assertTrue(self.db.fetch("Demo/Repo",False)["cached"])
            self.db.fetch("demo/repo",True)
            self.assertEqual(mocked.call_count,2)
            for i in range(32):
                self.db.fetch("demo/r"+str(i),False)
        records=app.Reports(self.directory)
        self.assertEqual(len(records.history),30)
        self.assertEqual(records.history[0]["name"],"demo/r31")
        records.delete('demo/r31',False)
        self.assertEqual(len(app.Reports(self.directory).history),29)
        records.delete(None,True)
        self.assertEqual(app.Reports(self.directory).history,[])

    def test_built_in_reports(self):
        self.assertEqual(len(self.db.examples),4)
        for report in self.db.examples:
            self.assertTrue(report["activity"] and report["recent"])
            self.assertLess(abs(sum(x["percent"] for x in report["languages"])-100),1)
            self.assertTrue(report["files"])
            self.assertTrue(gh.parse_repo(report["name"]))

    def test_static_report_path_and_formats(self):
        doc = '# 我的报告\n\n公开仓库'
        path=Path(self.db.export(dict(title='../org/repo',kind='md',data=doc))['path'])
        self.assertEqual(path.parent,self.db.exports)
        self.assertEqual(path.read_text('utf8'),doc)
        page='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><p>项目</p></html>'
        html=Path(self.db.export(dict(title='报告',kind='html',data=page))['path'])
        self.assertIn('Content-Security-Policy',html.read_text('utf8'))
        with self.assertRaises(ValueError):
            self.db.export(dict(title='bad',kind='exe',data=doc))

    def test_loopback_http(self):
        server=app.LocalServer(0,self.directory)
        t=threading.Thread(target=server.serve_forever,daemon=True)
        t.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base=f'http://127.0.0.1:{server.server_port}/'
        with urlopen(base+"api/state") as res:
            self.assertEqual(len(json.load(res)["examples"]),4)
        for name in app.ASSETS:
            with urlopen(base+name) as res:
                self.assertEqual(res.status,200)
        for route,headers,code in [("api/state",{"Host":"example.org"},403),
                                   ("api/state",{"Origin":"https://example.org"},403),
                                   ("../app.py",{},404),("api/analyze",{"Content-Type":"application/json"},422)]:
            req=Request(base+route,headers=headers,data=b'{}' if route=="api/analyze" else None)
            with self.assertRaises(HTTPError) as err:
                urlopen(req)
            self.assertEqual(err.exception.code,code)
            err.exception.close()


if __name__ == "__main__":
    unittest.main()
