"""UT/IT Studio(sw_ut_it 저장소)의 서버를 켜고 끄기 — launcher.py 의 UtitManager, index.html.

python -m unittest discover -s tests
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))
import launcher  # noqa: E402
import make_package  # noqa: E402
import suite_sync  # noqa: E402
from test_tas import free_port, page, wait  # noqa: E402

FAKE = '''import argparse, json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
p = argparse.ArgumentParser(); p.add_argument("--host", default="0.0.0.0"); p.add_argument("--port", type=int); p.add_argument("--with-parent", action="store_true"); a = p.parse_args()
class H(BaseHTTPRequestHandler):
    def log_message(self, *x): pass
    def do_GET(self):
        b = json.dumps({"ok": True, "app": "ut-it-studio", "host": a.host}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
ThreadingHTTPServer((a.host, a.port), H).serve_forever()
'''


def make_repo(td: Path) -> Path:
    d = td / "sw_ut_it"; d.mkdir(parents=True)
    for name, text in (("app.py", FAKE), ("swts_integration.py", ""), ("requirements.txt", "flask\n")):
        (d / name).write_text(text, encoding="utf-8")
    return d.resolve()


class UtitManagerTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(); self.addCleanup(self.td.cleanup)
        self.t = Path(self.td.name)
        for name, value in (("UTIT_LOG", self.t / "utit.log"), ("TAS_LOG", self.t / "tas.log"), ("TAS_LIBS", "import json")):
            p = mock.patch.object(launcher, name, value); p.start(); self.addCleanup(p.stop)

    def test_found_next_to_the_web_desktop_and_set_from_the_window(self):
        d = make_repo(self.t)
        with mock.patch.object(launcher, "HERE", self.t / "webdesktop"), mock.patch.object(launcher, "load_config", return_value={}):
            self.assertEqual(launcher.find_utit_dir(None), d)
        m = launcher.UtitManager(None, free_port())
        self.assertFalse(m.status()["found"])
        r = m.start(); self.assertFalse(r["ok"]); self.assertIn("sw_ut_it", r["error"]); self.assertNotIn("TestAutoStudio", r["error"])
        bad = m.set_dir(str(self.t)); self.assertFalse(bad["ok"]); self.assertIn("UT/IT Studio", bad["error"])
        with mock.patch.object(launcher, "load_config", return_value={"tas_dir": "X"}), mock.patch.object(launcher, "save_config") as save:
            r = m.set_dir(str(d))
        self.assertTrue(r["ok"] and r["found"]); self.assertEqual(r["utit_dir"], str(d))
        self.assertEqual(save.call_args[0][0], {"tas_dir": "X", "utit_dir": str(d)})                    # the other tool's folder is kept

    def test_starts_on_this_pc_only_and_stops(self):
        port = free_port(); m = launcher.UtitManager(make_repo(self.t), port)
        self.addCleanup(lambda: m.proc and m.proc.poll() is None and m.proc.kill())
        self.assertTrue(m.start()["ok"]); s = wait(m, "running")
        self.assertEqual((s["state"], s["started_here"], s["url"]), ("running", True, f"http://localhost:{port}/"), s)
        self.assertIn('"host": "127.0.0.1"', page(port))
        self.assertTrue((self.t / "utit.log").is_file()); self.assertFalse((self.t / "tas.log").exists())     # its own log
        self.assertTrue(m.stop()["ok"]); self.assertFalse(m.port_open())

    def test_is_told_where_ecu_alm_is(self):
        """시험을 받고 결과를 보낼 주소. 실행 인자는 그대로라 예전 UT/IT Studio 도 켜짐."""
        d = make_repo(self.t); f = d / "app.py"
        f.write_text(f.read_text(encoding="utf-8").replace("ThreadingHTTPServer((", "import os; open('url.txt', 'w').write(os.environ.get('ECUALM_URL', ''))\nThreadingHTTPServer(("), encoding="utf-8")
        m = launcher.UtitManager(d, free_port(), 9123); self.addCleanup(lambda: m.proc and m.proc.poll() is None and m.proc.kill())
        self.assertNotIn("9123", " ".join(m.command()))
        m.start(); self.assertEqual(wait(m, "running")["state"], "running"); m.stop()
        self.assertEqual((d / "url.txt").read_text(), "http://127.0.0.1:9123")
        self.assertEqual(launcher.TasManager(None, 1).more_env(), {})                                  # a tool that was given no address passes none
        self.assertEqual(launcher.TasManager(None, 1, 9123).more_env(), {"ECUALM_URL": "http://127.0.0.1:9123"})

    def test_another_program_on_the_port_is_left_alone(self):
        port = free_port()

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                b = b"[1]"; self.send_response(200); self.send_header("Content-Length", "3"); self.end_headers(); self.wfile.write(b)
        srv = ThreadingHTTPServer(("127.0.0.1", port), H)
        Thread(target=srv.serve_forever, daemon=True).start(); self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        m = launcher.UtitManager(make_repo(self.t), port)
        m._worker(); s = m.status()
        self.assertEqual(s["state"], "error"); self.assertIn("--utit-port", s["message"]); self.assertIsNone(m.proc)

    def test_window_routes_and_packaging(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for part in ('utit: { name: "UT/IT Studio"', "function mountUtit(", "/api/utit/status", "/api/utit/start", "/api/utit/config", 'class="utitframe"', 'utit: ["UT/IT Studio"'):
            self.assertIn(part, html)
        for part in ('Bridge.attach(opts.pid, "utit"', 'st.kind === "utit" || st.kind === "tas"', 'd.type === st.kind + ".ready"', 'if (d.type === st.kind + ".pushed") return this.send("alm", { type: "alm.refresh" }, { open: false });', "misra: [], utit: []"):
            self.assertIn(part, html)
        src = (ROOT / "launcher.py").read_text(encoding="utf-8")
        for part in ('"/api/utit/status"', '"/api/utit/start"', '"/api/utit/stop"', '"/api/utit/config"', '"--utit-dir"', 'default=5050'):
            self.assertIn(part, src)
        self.assertEqual(suite_sync.REPOS["sw_ut_it"][0], "sw_ut_it"); self.assertNotIn(".gitignore", suite_sync.REPOS["sw_ut_it"][1])      # it hides data/ and .venv
        self.assertEqual(suite_sync.PROGRAM["sw_ut_it"], "app.py"); self.assertIn("utit", make_package.OPTIONAL)
        self.assertIn("utitstudio.log", (ROOT / ".gitignore").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
