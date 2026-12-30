"""안전 분석(safety-analysis)을 /safety/ 로 제공하고 ECU ALM 에 안전 목표 · 고장 분석만 넘기는 길 — launcher.py, index.html.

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

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import launcher  # noqa: E402


class Alm(BaseHTTPRequestHandler):
    seen: list = []

    def log_message(self, *a):
        pass

    def _do(self):
        n = int(self.headers.get("Content-Length") or 0)
        Alm.seen.append((self.command, self.path, self.headers.get("X-Project"), json.loads(self.rfile.read(n) or b"null")))
        rec = {"title": "t", "status": "open", "owner": "someone"}
        b = json.dumps({"records": [{"id": "SG-001", "kind": "SG", **rec}, {"id": "PR-001", "kind": "PR", **rec}]}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    do_GET = do_POST = _do


class SafetyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        cls.d = Path(cls.td.name).resolve() / "safety-analysis"
        for name in ("web/index.html", "web/vehicle.html", "web/template.html", "dadusafety/asil.py", "data/params.json"):
            (cls.d / name).parent.mkdir(parents=True, exist_ok=True); (cls.d / name).write_text(name)
        cls.up = ThreadingHTTPServer(("127.0.0.1", 0), Alm)
        alm = launcher.AlmManager.__new__(launcher.AlmManager); alm.port = cls.up.server_address[1]; alm.port_open = lambda: True
        h = type("H", (launcher.Handler,), {}); h.alm, h.safety, h.aic = alm, launcher.SafetySite(cls.d), launcher.AicSite(None)
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(h, directory=str(ROOT)))
        cls.port = cls.srv.server_address[1]
        h.allowed_origins, h.allowed_hosts = {f"http://localhost:{cls.port}"}, {f"localhost:{cls.port}"}
        for s in (cls.up, cls.srv):
            threading.Thread(target=s.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for s in (cls.srv, cls.up):
            s.shutdown(); s.server_close()
        cls.td.cleanup()

    def setUp(self):
        Alm.seen.clear()

    def req(self, method, path, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": f"localhost:{self.port}", "Cookie": "ecualm_sid=ok", "X-Safety-ALM": "1", "Content-Type": "application/json"}
        h.update({k.replace("_", "-"): v for k, v in headers.items()})
        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
        r = c.getresponse(); out = r.read(); c.close()
        return r.status, out

    def test_only_the_two_pages(self):
        self.assertEqual(self.req("GET", "/safety/"), (200, b"web/index.html"))
        self.assertEqual(self.req("GET", "/safety/vehicle.html"), (200, b"web/vehicle.html"))
        for bad in ("/safety/template.html", "/safety/data/params.json", "/safety/../data/params.json", "/safety/%2e%2e/data/params.json"):
            self.assertEqual(self.req("GET", bad)[0], 404, bad)

    def test_folder(self):
        with mock.patch.object(launcher, "HERE", self.d.parent / "webdesktop"), mock.patch.object(launcher, "load_config", return_value={}):
            self.assertEqual(launcher.find_safety_dir(None), self.d)                       # found next to webdesktop
        self.assertFalse(launcher.SafetySite(None).status()["found"])
        self.assertFalse(launcher.SafetySite(None).set_dir(self.td.name)["ok"])

    def test_reads_only_safety_records(self):
        code, out = self.req("GET", "/alm/safety?project=DADU")
        self.assertEqual((code, json.loads(out)), (200, {"records": [{"id": "SG-001", "kind": "SG", "title": "t", "status": "open"}]}))
        self.assertEqual(Alm.seen[0][1:3], ("/api/sup", "DADU"))

    def test_saves_only_safety_records(self):
        rec = {"kind": "SG", "title": "a", "fields": {}, "items": []}
        P = "/alm/safety/save?project=DADU"
        self.assertEqual(self.req("POST", P, {**rec, "status": "approved"})[0], 200)
        self.assertEqual(self.req("POST", P, {**rec, "id": "SG-001"})[0], 200)
        self.assertEqual(Alm.seen, [("POST", "/api/sup/create", "DADU", rec), ("POST", "/api/sup/update", "DADU", {"id": "SG-001", "title": "a", "fields": {}, "items": []})])
        Alm.seen.clear()
        for bad in ({**rec, "kind": "PR"}, {**rec, "id": "PR-001"}, {**rec, "id": "SA-001"}, {**rec, "id": 3}, {**rec, "fields": "x"}, [1], "x"):
            self.assertEqual(self.req("POST", P, bad)[0], 400, bad)
        self.assertEqual(self.req("POST", "/alm/safety/save", rec)[0], 400)                # the project has to be named
        self.assertEqual(self.req("POST", P, rec, X_Safety_ALM="")[0], 403)
        self.assertEqual(self.req("POST", P, rec, Origin="http://evil.example")[0], 403)
        self.assertEqual(self.req("POST", "/aic" + P, rec)[0], 404)
        self.assertEqual(self.req("GET", "/aic/alm/safety")[0], 404)
        self.assertEqual(Alm.seen, [])

    def test_sends_all_records_at_once(self):
        rec = {"kind": "SG", "title": "[X SG-01] a", "fields": {}, "items": []}
        P = "/alm/safety/import?project=DADU"
        self.assertEqual(self.req("POST", P, {"records": [{**rec, "status": "approved", "tag": "[X SG-01]"}]})[0], 200)
        self.assertEqual(self.req("POST", P, {"records": [rec], "apply": True, "expect": "m1"}, X_Safety_ALM="", X_Web_Desktop="1")[0], 200)
        self.assertEqual(Alm.seen, [("POST", "/api/safety/import", "DADU", {"records": [rec]}), ("POST", "/api/safety/import", "DADU", {"records": [rec], "apply": True, "expect": "m1"})])
        Alm.seen.clear()
        for bad in ({"records": []}, {"records": [{**rec, "kind": "PR"}]}, {"records": [rec, 3]}, {"records": [rec], "apply": True}, [rec], "x"):
            self.assertEqual(self.req("POST", P, bad)[0], 400, bad)
        self.assertEqual(self.req("POST", "/alm/safety/import", {"records": [rec]})[0], 400)       # the project has to be named
        self.assertEqual(self.req("POST", P, {"records": [rec]}, X_Safety_ALM="")[0], 403)
        self.assertEqual(self.req("POST", P, {"records": [rec]}, Origin="http://evil.example")[0], 403)
        self.assertEqual(self.req("POST", "/aic" + P, {"records": [rec]})[0], 404)
        self.assertEqual(Alm.seen, [])

    def test_what_ecu_alm_hands_down(self):
        """The inputs ECU ALM hands down are read through the launcher, and that a tool took one is passed on: the tool, the
        signature and the ids it refers to, nothing else."""
        self.assertEqual(self.req("GET", "/alm/handdown/safety?project=DADU&ids=SYSR-00237,SWE1-SAFE-0051")[0], 200)
        self.assertEqual(self.req("GET", "/alm/handdown/diag?project=DADU")[0], 200)
        self.assertEqual([x[:3] for x in Alm.seen], [("GET", "/api/handdown/safety?ids=SYSR-00237%2CSWE1-SAFE-0051", "DADU"), ("GET", "/api/handdown/diag", "DADU")])
        Alm.seen.clear()
        for bad in ("/alm/handdown/safety?project=DADU&ids=a%20b", "/alm/handdown/safety?project=DADU&ids=" + ",".join(["A"] * 401), "/alm/handdown/diag?project=a/b"):
            self.assertEqual(self.req("GET", bad)[0], 400, bad)
        self.assertEqual(self.req("GET", "/alm/handdown/word?project=DADU")[0], 404)
        self.assertEqual(self.req("GET", "/alm/handdown/diag?project=DADU", Origin="http://evil.example")[0], 403)
        self.assertEqual(Alm.seen, [])
        P, sig = "/alm/handdown/taken?project=DADU", "0123456789abcdef"
        self.assertEqual(self.req("POST", P, {"tool": "safety", "sig": sig, "ids": ["SYSR-00237"], "by": "someone", "stamps": {"x": 1}})[0], 200)
        self.assertEqual(self.req("POST", P, {"tool": "diag", "sig": sig, "ids": ["SYSR-00237"]}, X_Safety_ALM="", X_Diag_ALM="1")[0], 200)
        self.assertEqual(Alm.seen, [("POST", "/api/handdown/taken", "DADU", {"tool": "safety", "sig": sig, "ids": ["SYSR-00237"]}), ("POST", "/api/handdown/taken", "DADU", {"tool": "diag", "sig": sig})])
        Alm.seen.clear()
        for bad in ({"tool": "word", "sig": sig}, {"tool": "diag", "sig": "nope"}, {"tool": "diag"}, {"tool": "safety", "sig": sig, "ids": "x"}, {"tool": "safety", "sig": sig, "ids": ["a b"]}, [1], "x"):
            self.assertEqual(self.req("POST", P, bad)[0], 400, bad)
        self.assertEqual(self.req("POST", "/alm/handdown/taken", {"tool": "diag", "sig": sig})[0], 400)        # the project has to be named
        self.assertEqual(self.req("POST", P, {"tool": "diag", "sig": sig}, X_Safety_ALM="")[0], 403)
        self.assertEqual(self.req("POST", P, {"tool": "diag", "sig": sig}, Origin="http://evil.example")[0], 403)
        self.assertEqual(Alm.seen, [])

    def test_the_desktop_has_the_window(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for part in ('safety: { name: "안전 분석"', "function mountSafety(", "/api/safety/status", '"safety.open-alm"', "openAlmIn(project, itemId)", '"safety.open-design"'):
            self.assertIn(part, html)


if __name__ == "__main__":
    unittest.main()
