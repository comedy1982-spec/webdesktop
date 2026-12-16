"""런처의 AllInOneCode 경로(/aic/, /aic/alm/*, /api/aic/*) 테스트. 가짜 ECU ALM 서버를 띄워 확인합니다.

python -m unittest discover -s tests
"""
from __future__ import annotations

import http.client
import json
import sys
import tempfile
import threading
import unittest
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import launcher  # noqa: E402


class FakeAlm(BaseHTTPRequestHandler):
    seen: list = []

    def log_message(self, *a):
        pass

    def _reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        FakeAlm.seen.append(("GET", self.path, self.headers))
        if "ecualm_sid=ok" not in self.headers.get("Cookie", ""):
            return self._reply(401, {"error": "login"})
        if self.path.startswith("/api/swpkg"):
            return self._reply(200, {"format": "ecualm-swpkg/1", "path": self.path})
        self._reply(404, {})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        FakeAlm.seen.append(("POST", self.path, self.headers, self.rfile.read(n)))
        if self.headers.get("X-ECUALM") != "1":
            return self._reply(403, {"error": "app header"})
        self._reply(200, {"ok": True, "text": "imported"})


def serve(handler):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class LauncherAicTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        aic = root / "allinonecode"
        (aic / "web").mkdir(parents=True)
        (aic / "src" / "core").mkdir(parents=True)
        (aic / "samples").mkdir(parents=True)
        (aic / "scripts").mkdir(parents=True)
        (aic / "web" / "index.html").write_text("<!doctype html><title>AIC</title>", encoding="utf-8")
        (aic / "web" / "app.js").write_text("export {}", encoding="utf-8")
        (aic / "src" / "core" / "swpkg.js").write_text("export {}", encoding="utf-8")
        (aic / "samples" / "s.json").write_text("{}", encoding="utf-8")
        (aic / "scripts" / "serve.mjs").write_text("hidden", encoding="utf-8")
        (aic / "secret.txt").write_text("nope", encoding="utf-8")
        cls.aic_dir = aic

        cls.alm_srv = serve(FakeAlm)
        alm = launcher.AlmManager.__new__(launcher.AlmManager)
        alm.port = cls.alm_srv.server_address[1]
        alm.port_open = lambda: True

        handler = type("H", (launcher.Handler,), {})
        handler.alm = alm
        handler.aod = launcher.AodSite(None)
        handler.aic = launcher.AicSite(aic)
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(handler, directory=str(launcher.HERE)))
        port = cls.srv.server_address[1]
        handler.allowed_origins = {f"http://localhost:{port}", f"http://127.0.0.1:{port}"}
        handler.allowed_hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
        cls.port = port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for s in (cls.srv, cls.alm_srv):
            s.shutdown()
        cls.tmp.cleanup()

    def setUp(self):
        FakeAlm.seen.clear()

    def req(self, method, path, headers=None, body=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": host or f"localhost:{self.port}"}
        h.update(headers or {})
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data, r

    # ---- /aic/
    def test_serves_only_public_folders(self):
        code, _, r = self.req("GET", "/aic")
        self.assertEqual((code, r.getheader("Location")), (301, "/aic/web/index.html"))
        code, data, r = self.req("GET", "/aic/web/index.html")
        self.assertEqual(code, 200)
        self.assertIn(b"AIC", data)
        for ok in ("/aic/web/app.js", "/aic/src/core/swpkg.js"):
            code, _, r = self.req("GET", ok)
            self.assertEqual(code, 200, ok)
            self.assertIn("javascript", r.getheader("Content-Type"), ok)
        self.assertEqual(self.req("GET", "/aic/samples/s.json")[0], 200)
        for bad in ("/aic/secret.txt", "/aic/scripts/serve.mjs", "/aic/web/../secret.txt",
                    "/aic/web/%2e%2e/secret.txt", "/aic/src/../../launcher.py", "/aic/web"):
            code, data, _ = self.req("GET", bad)
            self.assertEqual(code, 404, bad)
            self.assertNotIn(b"nope", data)
            self.assertNotIn(b"hidden", data)

    def test_ai_route_is_off(self):
        for p in ("/aic/ai/status", "/aic/ai/body"):
            code, data, _ = self.req("GET", p)
            self.assertEqual(code, 404, p)
            self.assertIn("AI", json.loads(data)["error"])
        code, _, _ = self.req("POST", "/aic/ai/body", {"Content-Type": "application/json"}, "{}")
        self.assertEqual(code, 404)

    def test_aic_status_and_config(self):
        _, data, _ = self.req("GET", "/api/aic/status")
        j = json.loads(data)
        self.assertTrue(j["found"])
        self.assertEqual(j["url"], "/aic/web/index.html")
        with mock.patch.object(launcher, "save_config") as save:
            _, data, _ = self.req("POST", "/api/aic/config", {"X-Web-Desktop": "1", "Content-Type": "application/json"},
                                  json.dumps({"aic_dir": str(self.aic_dir.parent)}))
            self.assertFalse(json.loads(data)["ok"])
            save.assert_not_called()
        code, _, _ = self.req("POST", "/api/aic/config", {"Content-Type": "application/json"}, "{}")
        self.assertEqual(code, 403)

    def test_find_aic_dir_prefers_cli(self):
        self.assertEqual(launcher.find_aic_dir(str(self.aic_dir)), self.aic_dir)
        self.assertFalse(launcher.is_aic_dir(self.aic_dir.parent))

    # ---- /aic/alm/*
    def test_swpkg_passes_components_style_and_project(self):
        code, _, _ = self.req("GET", "/aic/alm/swpkg?project=P1&style=c&components=SW-1,bad%20id,SW-2",
                              {"Cookie": "other=x; ecualm_sid=ok"})
        self.assertEqual(code, 200)
        _, path, headers = FakeAlm.seen[-1]
        self.assertEqual(path, "/api/swpkg?components=SW-1%2CSW-2&style=c")
        self.assertEqual(headers["X-Project"], "P1")
        self.assertEqual(headers["Cookie"], "ecualm_sid=ok")
        self.assertEqual(self.req("GET", "/aic/alm/swpkg?style=rust", {"Cookie": "ecualm_sid=ok"})[0], 400)
        self.assertEqual(self.req("GET", "/aic/alm/swpkg?project=../x", {"Cookie": "ecualm_sid=ok"})[0], 400)
        code, _, _ = self.req("GET", "/aic/alm/swpkg", {"Cookie": "ecualm_sid=ok", "Origin": "http://evil.example"})
        self.assertEqual(code, 403)

    def test_swpkg_import_needs_its_own_header(self):
        pkg = json.dumps({"format": "ecualm-codepkg/1"})
        ok = {"Cookie": "ecualm_sid=ok", "X-AIC-ALM": "1", "Content-Type": "application/json"}
        for missing in ("X-AIC-ALM", "Content-Type"):
            h = {k: v for k, v in ok.items() if k != missing}
            code, _, _ = self.req("POST", "/aic/alm/swpkg/import", h, pkg)
            self.assertIn(code, (403, 415), missing)
        # AllInOneDesign 의 헤더로는 SW 를, AllInOneCode 의 헤더로는 HW 를 보낼 수 없음
        aod = dict(ok); del aod["X-AIC-ALM"]; aod["X-AOD-ALM"] = "1"
        self.assertEqual(self.req("POST", "/aic/alm/swpkg/import", aod, pkg)[0], 403)
        self.assertEqual(self.req("POST", "/alm/hwpkg/import", ok, pkg)[0], 403)
        self.assertEqual(self.req("POST", "/aic/alm/other", ok, pkg)[0], 404)
        self.assertEqual(self.req("POST", "/aic/alm/swpkg/import", ok, "not json")[0], 400)
        bad_origin = dict(ok, Origin="http://evil.example")
        self.assertEqual(self.req("POST", "/aic/alm/swpkg/import", bad_origin, pkg)[0], 403)
        self.assertEqual(FakeAlm.seen, [])
        code, data, _ = self.req("POST", "/aic/alm/swpkg/import?project=P1", ok, pkg)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(data)["text"], "imported")
        _, path, headers, body = FakeAlm.seen[-1]
        self.assertEqual((path, headers["X-ECUALM"], headers["X-Project"]), ("/api/swpkg/import", "1", "P1"))
        self.assertEqual(body, pkg.encode())


if __name__ == "__main__":
    unittest.main()
