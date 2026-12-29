"""MISRA C 검사(misrac-rule-checker 저장소)의 서버를 켜고 끄기 — launcher.py 의 MisraManager.

python -m unittest discover -s tests
"""
from __future__ import annotations

import json
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import launcher  # noqa: E402
import make_package  # noqa: E402
import suite_sync  # noqa: E402

# a stand-in for the real package: answers /api/version as the server does and goes away when asked to
FAKE = '''import json, os, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
port = int(sys.argv[sys.argv.index("--port") + 1])
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _s(self, d):
        b = json.dumps(d).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self._s({"app": "misrac-rule-checker", "argv": sys.argv[1:], "mark": MARK, "alm": os.environ.get("ECUALM_URL", "")})
    def do_POST(self):
        ok = self.headers.get("X-MisraC") == "1"
        self._s({"ok": ok})
        if ok: threading.Thread(target=srv.shutdown, daemon=True).start()
MARK = %r
srv = ThreadingHTTPServer(("127.0.0.1", port), H); srv.serve_forever()
'''


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def make_dir(td: Path, mark: str = "new") -> Path:
    d = td / "misrac-rule-checker"
    (d / "misrac_checker" / "web").mkdir(parents=True)
    (d / "misrac_checker" / "__main__.py").write_text(FAKE % mark, encoding="utf-8")
    (d / "misrac_checker" / "server.py").write_text("", encoding="utf-8")
    (d / "misrac_checker" / "web" / "index.html").write_text("<html>", encoding="utf-8")
    return d


def version(port: int) -> dict:
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/api/version", timeout=3) as r:
        return json.loads(r.read())


def wait(m, want: str, secs: float = 15) -> dict:
    end = time.time() + secs
    while time.time() < end:
        s = m.status()
        if s["state"] == want or (s["state"] == "error" and want != "error"):
            return s
        time.sleep(0.1)
    return m.status()


class MisraManagerTest(unittest.TestCase):
    def test_found_next_to_the_desktop_and_refused_when_it_is_not_the_tool(self):
        with tempfile.TemporaryDirectory() as td:
            d = make_dir(Path(td))
            self.assertTrue(launcher.is_misra_dir(d))
            self.assertFalse(launcher.is_misra_dir(Path(td)))
            with mock.patch.object(launcher, "HERE", Path(td) / "webdesktop"), mock.patch.object(launcher, "load_config", return_value={}), \
                    mock.patch.dict("os.environ", {}, clear=False) as env:
                env.pop("MISRA_DIR", None)
                self.assertEqual(launcher.find_misra_dir(None), d.resolve())
            m = launcher.MisraManager(None, free_port())
            self.assertFalse(m.status()["found"])
            r = m.start()
            self.assertFalse(r["ok"]); self.assertIn("misrac-rule-checker", r["error"])
            self.assertFalse(m.set_dir(td)["ok"])

    def test_starts_without_opening_a_browser_and_stops(self):
        with tempfile.TemporaryDirectory() as td:
            d, port = make_dir(Path(td)), free_port()
            m = launcher.MisraManager(d, port, 8799)
            with mock.patch.object(launcher, "MISRA_LOG", Path(td) / "misrac.log"):
                try:
                    self.assertTrue(m.start()["ok"])
                    s = wait(m, "running")
                    self.assertEqual((s["state"], s["started_here"], s["url"]), ("running", True, f"http://localhost:{port}/"), s)
                    argv = version(port)["argv"]
                    self.assertEqual(argv[:1], ["serve"])
                    self.assertEqual(version(port)["alm"], "http://127.0.0.1:8799")            # where the results go
                    self.assertIn("--no-browser", argv)                                # the window shows it; no second browser tab
                    self.assertTrue(m.start()["ok"])                                  # asked again while running: nothing new is started
                    self.assertEqual(version(port)["mark"], "new")
                finally:
                    self.assertTrue(m.stop()["ok"])
                self.assertEqual(wait(m, "stopped")["state"], "stopped")
                self.assertFalse(m.stop()["ok"])

    def test_a_server_left_from_before_is_replaced_by_the_code_on_disk(self):
        """The launcher window was closed and the checker lived on; after an update it would still be the old code."""
        with tempfile.TemporaryDirectory() as td:
            old, port = make_dir(Path(td) / "old", "old"), free_port()
            left = subprocess.Popen([sys.executable, "-m", "misrac_checker", "serve", "--port", str(port)], cwd=old)
            try:
                for _ in range(60):
                    try:
                        if version(port)["mark"] == "old":
                            break
                    except OSError:
                        time.sleep(0.1)
                d = make_dir(Path(td) / "new", "new")
                m = launcher.MisraManager(d, port)
                with mock.patch.object(launcher, "MISRA_LOG", Path(td) / "misrac.log"):
                    self.assertEqual((m.status()["state"], m.status()["started_here"]), ("running", False))
                    self.assertTrue(m.start()["ok"])
                    s = wait(m, "running")
                    self.assertEqual((s["state"], s["started_here"]), ("running", True), s)
                    self.assertEqual(version(port)["mark"], "new")
                    self.assertIsNotNone(left.wait(5))
                    m.stop()
            finally:
                if left.poll() is None:
                    left.kill()

    def test_another_program_on_the_port_is_left_alone(self):
        with tempfile.TemporaryDirectory() as td, socket.socket() as other:
            other.bind(("127.0.0.1", 0)); other.listen(1)
            m = launcher.MisraManager(make_dir(Path(td)), other.getsockname()[1])
            with mock.patch.object(launcher, "MISRA_LOG", Path(td) / "misrac.log"):
                self.assertTrue(m.start()["ok"])
                s = wait(m, "error")
                self.assertEqual(s["state"], "error"); self.assertIn("다른 프로그램", s["message"])


class DesktopPageTest(unittest.TestCase):
    def test_the_app_is_listed_and_its_window_asks_the_launcher(self):
        page = (Path(launcher.__file__).parent / "index.html").read_text(encoding="utf-8")
        self.assertIn('misra: { name: "MISRA C 검사"', page)
        self.assertIn("function mountMisra(", page)
        for path in ("/api/misra/status", "/api/misra/start", "/api/misra/config"):
            self.assertIn(path, page)
        self.assertIn('Bridge.attach(opts.pid, "misra"', page)                          # the window follows the desktop's brightness
        self.assertIn("misra: []", page)
        self.assertIn('d.type === "misra.pushed") return this.send("alm", { type: "alm.refresh" }', page)      # an open ECU ALM window reads the results at once

    def test_the_suite_gets_it_and_the_package_takes_it_when_it_is_there(self):
        self.assertEqual(suite_sync.REPOS["misrac-rule-checker"][0], "MisraCheck")
        self.assertEqual(suite_sync.PROGRAM["misrac-rule-checker"], "misrac_checker")
        self.assertIn("misra", make_package.OPTIONAL)
        self.assertEqual(make_package.NEEDS["misra"], ("misrac_checker/server.py", "misrac_checker/web/index.html"))


if __name__ == "__main__":
    unittest.main()
