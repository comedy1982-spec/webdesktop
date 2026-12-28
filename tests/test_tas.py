"""Test Automation Studio(test-automation-studio)를 /tas/ 로 제공하고 ECU ALM 의 시험 길을 넘겨줌 — launcher.py, index.html.

python -m unittest discover -s tests
"""
from __future__ import annotations

import http.client
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import launcher  # noqa: E402


class TasSiteTest(unittest.TestCase):
    def test_only_the_built_page(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td) / "test-automation-studio"
            for name in ("dist/index.html", "src/tasmodel.js", "package.json", "samples/bench/bench.json"):
                (d / name).parent.mkdir(parents=True, exist_ok=True); (d / name).write_text("x")
            site = launcher.TasSite(d)
            self.assertEqual(site.status(), {"found": True, "tas_dir": str(d), "url": "/tas/"})
            self.assertEqual(site.file("/tas/"), d / "dist" / "index.html")
            for bad in ("/tas/package.json", "/tas/src/tasmodel.js", "/tas/samples/bench/bench.json", "/tas/../package.json", "/tas/%2e%2e/package.json"):
                self.assertIsNone(site.file(bad), bad)
            with mock.patch.object(launcher, "HERE", Path(td) / "webdesktop"), mock.patch.object(launcher, "load_config", return_value={}):
                self.assertEqual(launcher.find_tas_dir(None), d.resolve())                        # found next to webdesktop
            self.assertFalse(launcher.TasSite(None).status()["found"])
            self.assertFalse(launcher.TasSite(None).set_dir(td)["ok"])

    def test_the_desktop_has_the_window(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for part in ('tas: { name: "Test Automation"', "function mountTas(", "/api/tas/status", 'class="tasframe"', 'Bridge.attach(opts.pid, "tas"',
                     'd.type === "tas.ready"', 'd.type === "tas.pushed"', "tas: []"):
            self.assertIn(part, html)


class FakeAlm(BaseHTTPRequestHandler):
    """ECU ALM 대신: 받은 요청을 적어 두고 정해 둔 답을 줌."""
    seen: list = []

    def log_message(self, *a):
        pass

    def _go(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"null")
        FakeAlm.seen.append((self.command, self.path, self.headers.get("X-Project"), self.headers.get("Cookie"), self.headers.get("X-ECUALM"), body))
        code, out = 200, {"ok": True}
        if self.path == "/api/state":
            out = {"project": "DADU", "project_id": "DADU", "items": [], "links": []}
        elif self.path == "/api/tests/session":
            out = {"id": "TS-001", "status": "planned"}
        elif self.path == "/api/tests/session/TS-001":
            out = {"id": "TS-001", "status": "in_progress"}
        elif self.path == "/api/tests/record" and body.get("status") == "FAIL" and not body.get("actual"):
            code, out = 400, {"error": "FAIL 은 실제 결과(관찰 내용)를 함께 적어야 합니다"}
        raw = json.dumps(out).encode("utf-8")
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)

    do_GET = do_POST = _go


class TasAlmRoutesTest(unittest.TestCase):
    """화면이 부르는 /alm/tests/* 가 ECU ALM 의 시험 API 로만, 그 화면의 요청일 때만 넘어감."""

    @classmethod
    def setUpClass(cls):
        cls.alm = ThreadingHTTPServer(("127.0.0.1", 0), FakeAlm)
        threading.Thread(target=cls.alm.serve_forever, daemon=True).start()
        cls.td = tempfile.TemporaryDirectory()

        class H(launcher.Handler):
            def log_message(self, *a):
                pass
        H.alm = mock.Mock(port=cls.alm.server_address[1])
        H.tas = launcher.TasSite(None)
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial_handler(H, cls.td.name))
        cls.port = cls.srv.server_address[1]
        H.allowed_hosts = {f"127.0.0.1:{cls.port}", f"localhost:{cls.port}"}
        H.allowed_origins = {f"http://127.0.0.1:{cls.port}", f"http://localhost:{cls.port}"}
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close(); cls.alm.shutdown(); cls.alm.server_close(); cls.td.cleanup()

    def call(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Cookie": "ecualm_sid=abc; other=1", **(headers or {})}
        raw = None
        if body is not None:
            raw = json.dumps(body).encode("utf-8"); h.setdefault("Content-Type", "application/json")
        c.request(method, path, body=raw, headers=h)
        r = c.getresponse(); out = r.read(); c.close()
        return r.status, json.loads(out or b"null")

    def setUp(self):
        FakeAlm.seen.clear()

    def test_reads_the_state_and_a_session_of_the_chosen_project(self):
        code, j = self.call("GET", "/alm/tests/state?project=DADU")
        self.assertEqual((code, j["project_id"]), (200, "DADU"))
        method, path, project, cookie, app, _ = FakeAlm.seen[-1]
        self.assertEqual((method, path, project, app), ("GET", "/api/state", "DADU", "1"))
        self.assertIn("ecualm_sid=abc", cookie); self.assertNotIn("other=1", cookie)                 # only the ECU ALM sign-in goes along
        code, j = self.call("GET", "/alm/tests/session?id=TS-001&project=DADU")
        self.assertEqual((code, j["status"], FakeAlm.seen[-1][1]), (200, "in_progress", "/api/tests/session/TS-001"))
        for bad in ("/alm/tests/session?id=../../state", "/alm/tests/session", "/alm/tests/state?project=a/b"):
            self.assertEqual(self.call("GET", bad)[0], 400, bad)
        self.assertEqual(self.call("GET", "/alm/tests/state", headers={"Origin": "http://evil.example"})[0], 403)

    def test_writes_only_from_the_studio_page(self):
        tas = {"X-TAS-ALM": "1"}
        code, j = self.call("POST", "/alm/tests/session?project=DADU", {"name": "회귀", "stage": "SWE6", "tcs": ["SWE6-TC-1"]}, tas)
        self.assertEqual((code, j["id"]), (200, "TS-001"))
        self.assertEqual(FakeAlm.seen[-1][:3] + (FakeAlm.seen[-1][5]["stage"],), ("POST", "/api/tests/session", "DADU", "SWE6"))
        self.assertEqual(self.call("POST", "/alm/tests/record?project=DADU", {"session": "TS-001", "tc": "SWE6-TC-1", "status": "PASS"}, tas)[0], 200)
        self.assertEqual(self.call("POST", "/alm/tests/session/update?project=DADU", {"id": "TS-001", "action": "complete"}, tas)[0], 200)
        self.assertEqual([s[1] for s in FakeAlm.seen], ["/api/tests/session", "/api/tests/record", "/api/tests/session/update"])
        code, j = self.call("POST", "/alm/tests/record", {"session": "TS-001", "tc": "SWE6-TC-1", "status": "FAIL"}, tas)
        self.assertEqual(code, 400); self.assertIn("실제 결과", j["error"])                           # ECU ALM's own rule comes back as it is
        n = len(FakeAlm.seen)
        for headers in ({}, {"X-AOD-ALM": "1"}, {"X-Web-Desktop": "1"}, {**tas, "Origin": "http://evil.example"}):
            self.assertEqual(self.call("POST", "/alm/tests/record", {"session": "TS-001", "tc": "x", "status": "PASS"}, headers)[0], 403, headers)
        self.assertEqual(self.call("POST", "/alm/tests/record", {"a": 1}, {**tas, "Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.call("POST", "/alm/tests/evidence", {"a": 1}, tas)[0], 404)             # nothing else of the test API is passed on
        self.assertEqual(self.call("POST", "/aic/alm/tests/record", {"a": 1}, tas)[0], 404)           # and not under another tool's address
        self.assertEqual(self.call("GET", "/aic/alm/tests/state")[0], 404)
        self.assertEqual(len(FakeAlm.seen), n)


def partial_handler(cls, directory):
    from functools import partial
    return partial(cls, directory=directory)


if __name__ == "__main__":
    unittest.main()
