"""런처의 AllInOne 경로(/aod/, /alm/*, /v1/*) 테스트. 가짜 ECU ALM·가짜 Claude API 서버를 띄워 확인합니다.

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
        if self.path == "/api/projects":
            return self._reply(200, {"current": "P1", "projects": [{"id": "P1", "name": "Proj"}]})
        if self.path == "/api/state":
            return self._reply(200, {"items": [
                {"id": "SWE1-COM-0001", "title": "CAN 메시지 수신", "status": "draft"},
                {"id": "SYS2-COM-0003", "title": "CAN 통신 요구사항", "status": "approved"},
                {"id": "SWE1-COM-0002", "title": "지운 항목 CAN", "status": "deleted"},
                {"id": "bad id <b>", "title": "CAN", "status": "draft"},
                {"id": "HWE2-PWR-0001", "title": "전원 회로", "status": "draft"}]})
        if self.path.startswith("/api/hwpkg"):
            return self._reply(200, {"format": "ecualm-hwpkg/1", "path": self.path})
        self._reply(404, {})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        FakeAlm.seen.append(("POST", self.path, self.headers, self.rfile.read(n)))
        if self.headers.get("X-ECUALM") != "1":
            return self._reply(403, {"error": "app header"})
        self._reply(200, {"ok": True, "rev": 3})


class FakeClaude(BaseHTTPRequestHandler):
    seen: list = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        FakeClaude.seen.append((self.path, self.headers, self.rfile.read(n)))
        body = b'{"type":"message","content":[]}'
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def serve(handler):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class LauncherAodTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        aod = root / "pcb-viewer"
        (aod / "dist").mkdir(parents=True)
        (aod / "src" / "core").mkdir(parents=True)
        (aod / "dist" / "index.html").write_text("<!doctype html><title>AOD</title>", encoding="utf-8")
        (aod / "src" / "core" / "almlink.js").write_text("", encoding="utf-8")
        (aod / "secret.txt").write_text("nope", encoding="utf-8")
        cls.aod_dir = aod

        cls.alm_srv = serve(FakeAlm)
        cls.claude_srv = serve(FakeClaude)
        alm = launcher.AlmManager.__new__(launcher.AlmManager)
        alm.port = cls.alm_srv.server_address[1]
        alm.port_open = lambda: True

        handler = type("H", (launcher.Handler,), {})
        handler.alm = alm
        handler.aod = launcher.AodSite(aod)
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(handler, directory=str(launcher.HERE)))
        port = cls.srv.server_address[1]
        handler.allowed_origins = {f"http://localhost:{port}", f"http://127.0.0.1:{port}"}
        handler.allowed_hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
        cls.port = port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for s in (cls.srv, cls.alm_srv, cls.claude_srv):
            s.shutdown()
        cls.tmp.cleanup()

    def setUp(self):
        FakeAlm.seen.clear()
        FakeClaude.seen.clear()

    def req(self, method, path, headers=None, body=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": host or f"localhost:{self.port}"}
        h.update(headers or {})
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data, r

    # ---- /aod/
    def test_serves_aod_index_and_blocks_traversal(self):
        code, data, _ = self.req("GET", "/aod/")
        self.assertEqual(code, 200)
        self.assertIn(b"AOD", data)
        code, _, r = self.req("GET", "/aod")
        self.assertEqual((code, r.getheader("Location")), (301, "/aod/"))
        for bad in ("/aod/../secret.txt", "/aod/%2e%2e/secret.txt", "/aod/../../launcher.py"):
            code, data, _ = self.req("GET", bad)
            self.assertEqual(code, 404, bad)
            self.assertNotIn(b"nope", data)

    def test_aod_status_and_config(self):
        code, data, _ = self.req("GET", "/api/aod/status")
        self.assertTrue(json.loads(data)["found"])
        with mock.patch.object(launcher, "save_config") as save:
            code, data, _ = self.req("POST", "/api/aod/config", {"X-Web-Desktop": "1", "Content-Type": "application/json"},
                                     json.dumps({"aod_dir": str(self.aod_dir.parent)}))
            self.assertFalse(json.loads(data)["ok"])
            save.assert_not_called()
        code, _, _ = self.req("POST", "/api/aod/config", {"Content-Type": "application/json"}, "{}")
        self.assertEqual(code, 403)

    # ---- /alm/*
    def test_alm_status_forwards_only_alm_cookies(self):
        code, data, _ = self.req("GET", "/alm/status", {"Cookie": "other=x; ecualm_sid=ok; ecualm_proj=P1"})
        j = json.loads(data)
        self.assertEqual(code, 200)
        self.assertTrue(j["reachable"])
        self.assertEqual(j["current"], "P1")
        self.assertFalse(j["token"])
        sent = FakeAlm.seen[-1][2]
        self.assertEqual(sent["Cookie"], "ecualm_sid=ok; ecualm_proj=P1")

    def test_alm_status_not_logged_in(self):
        _, data, _ = self.req("GET", "/alm/status")
        self.assertIn("로그인", json.loads(data)["error"])

    def test_alm_search_finds_items_by_id_and_title(self):
        code, data, _ = self.req("GET", "/alm/search?q=can&project=P1", {"Cookie": "ecualm_sid=ok"})
        self.assertEqual(code, 200)
        items = json.loads(data)["items"]
        # 지운 항목 · ID 형식이 아닌 항목은 빼고, ID · 제목 · 단계만
        self.assertEqual([(i["id"], i["stage"]) for i in items], [("SWE1-COM-0001", "SWE1"), ("SYS2-COM-0003", "SYS2")])
        self.assertEqual(set(items[0]), {"id", "title", "stage"})
        self.assertEqual(FakeAlm.seen[-1][2]["X-Project"], "P1")
        # 여러 낱말은 모두 맞아야 하고, ID 로 시작하는 것이 앞
        _, data, _ = self.req("GET", "/alm/search?q=com%20%EC%9A%94%EA%B5%AC", {"Cookie": "ecualm_sid=ok"})
        self.assertEqual([i["id"] for i in json.loads(data)["items"]], ["SYS2-COM-0003"])
        _, data, _ = self.req("GET", "/alm/search?q=hwe2", {"Cookie": "ecualm_sid=ok"})
        self.assertEqual(json.loads(data)["items"][0]["stage"], "HWE2")
        # 빈 검색은 ECU ALM 에 묻지 않음, 로그인 안 했으면 ECU ALM 의 401, 다른 사이트에서 온 요청은 거절
        FakeAlm.seen.clear()
        _, data, _ = self.req("GET", "/alm/search?q=%20", {"Cookie": "ecualm_sid=ok"})
        self.assertEqual((json.loads(data)["items"], FakeAlm.seen), ([], []))
        code, _, _ = self.req("GET", "/alm/search?q=can")
        self.assertEqual(code, 401)
        code, _, _ = self.req("GET", "/alm/search?q=can", {"Cookie": "ecualm_sid=ok", "Origin": "https://evil.example"})
        self.assertEqual(code, 403)

    def test_alm_hwpkg_passes_blocks_and_project(self):
        code, data, _ = self.req("GET", "/alm/hwpkg?project=P1&blocks=HW-1,bad%20id,HW-2", {"Cookie": "ecualm_sid=ok"})
        self.assertEqual(code, 200)
        method, path, headers = FakeAlm.seen[-1]
        self.assertEqual(path, "/api/hwpkg?blocks=HW-1%2CHW-2")
        self.assertEqual(headers["X-Project"], "P1")
        code, _, _ = self.req("GET", "/alm/hwpkg?project=../x", {"Cookie": "ecualm_sid=ok"})
        self.assertEqual(code, 400)

    def test_alm_design_project_forwards_with_project(self):
        code, data, _ = self.req("GET", "/alm/design/project?project=P1", {"Cookie": "ecualm_sid=ok"})
        self.assertEqual(code, 200)
        method, path, headers = FakeAlm.seen[-1]
        self.assertEqual((method, path, headers["X-Project"]), ("GET", "/api/hwpkg/project", "P1"))
        code, _, _ = self.req("GET", "/alm/design/project?project=../x", {"Cookie": "ecualm_sid=ok"})
        self.assertEqual(code, 400)
        code, _, _ = self.req("GET", "/alm/design/project?project=P1")
        self.assertEqual(code, 401)

    def test_alm_rejects_other_hosts_and_origins(self):
        code, _, _ = self.req("GET", "/alm/status", {"Cookie": "ecualm_sid=ok"}, host="evil.example:80")
        self.assertEqual(code, 403)
        code, _, _ = self.req("GET", "/alm/status", {"Cookie": "ecualm_sid=ok", "Origin": "http://evil.example"})
        self.assertEqual(code, 403)
        self.assertEqual(FakeAlm.seen, [])

    def test_alm_import_guards_and_app_header(self):
        pkg = json.dumps({"format": "ecualm-hwpkg/1"})
        ok = {"Cookie": "ecualm_sid=ok", "X-AOD-ALM": "1", "Content-Type": "application/json"}
        for missing in ("X-AOD-ALM", "Content-Type"):
            h = {k: v for k, v in ok.items() if k != missing}
            code, _, _ = self.req("POST", "/alm/hwpkg/import", h, pkg)
            self.assertIn(code, (403, 415), missing)
        code, _, _ = self.req("POST", "/alm/hwpkg/import", ok, "not json")
        self.assertEqual(code, 400)
        self.assertEqual(FakeAlm.seen, [])
        code, data, _ = self.req("POST", "/alm/hwpkg/import?project=P1", ok, pkg)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(data)["rev"], 3)
        _, path, headers, body = FakeAlm.seen[-1]
        self.assertEqual((path, headers["X-ECUALM"], headers["X-Project"]), ("/api/hwpkg/import", "1", "P1"))
        self.assertEqual(body, pkg.encode())
        # the check before a send (part numbers changed in ECU-ALM) goes the same way, with the same guards
        code, _, _ = self.req("POST", "/alm/hwpkg/check?project=P1", ok, pkg)
        self.assertEqual(FakeAlm.seen[-1][1], "/api/hwpkg/check")
        n = len(FakeAlm.seen)
        code, _, _ = self.req("POST", "/alm/hwpkg/check", {k: v for k, v in ok.items() if k != "X-AOD-ALM"}, pkg)
        self.assertEqual((code, len(FakeAlm.seen)), (403, n))

    # ---- /v1/*
    def test_ai_uses_launcher_key_only_for_claude(self):
        base = f"http://127.0.0.1:{self.claude_srv.server_address[1]}"
        msg = json.dumps({"model": "m", "messages": []})
        claude = {"provider": "anthropic", "api_key": "sk-test", "base_url": base, "model": "m"}
        with mock.patch.object(launcher, "llm_settings", return_value=claude):
            _, data, _ = self.req("GET", "/v1/backend")
            self.assertEqual(json.loads(data)["key"], True)
            self.assertNotIn(b"sk-test", data)
            code, _, _ = self.req("POST", "/v1/messages", {"Content-Type": "application/json"}, msg)
            self.assertEqual(code, 200)
            self.assertEqual(FakeClaude.seen[-1][1]["x-api-key"], "sk-test")
            code, _, _ = self.req("POST", "/v1/messages", {"Content-Type": "text/plain"}, msg)
            self.assertEqual(code, 403)
            code, _, _ = self.req("POST", "/v1/messages", {"Content-Type": "application/json", "Origin": "http://evil.example"}, msg)
            self.assertEqual(code, 403)
        self.assertEqual(len(FakeClaude.seen), 1)
        other = dict(claude, provider="openai")
        with mock.patch.object(launcher, "llm_settings", return_value=other):
            _, data, _ = self.req("GET", "/v1/backend")
            self.assertFalse(json.loads(data)["key"])
            code, data, _ = self.req("POST", "/v1/messages", {"Content-Type": "application/json"}, msg)
            self.assertEqual(code, 401)
            self.assertEqual(json.loads(data)["error"]["type"], "not_configured")


if __name__ == "__main__":
    unittest.main()
