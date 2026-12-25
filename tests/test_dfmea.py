"""SW DFMEA 워크벤치(swdfmea 저장소)의 서버를 켜고 끄기 — launcher.py 의 DfmeaManager.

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

# a stand-in for the real package: answers /api/version as the workbench does and goes away when asked to
FAKE = '''import json, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
port = int(sys.argv[sys.argv.index("--port") + 1])
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _s(self, d):
        b = json.dumps(d).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self._s({"app": "swdfmea", "argv": sys.argv[1:], "mark": MARK})
    def do_POST(self):
        ok = self.headers.get("X-SWDFMEA") == "1"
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
    d = td / "swdfmea"
    (d / "swdfmea" / "web").mkdir(parents=True)
    (d / "swdfmea" / "__main__.py").write_text(FAKE % mark, encoding="utf-8")
    (d / "swdfmea" / "web" / "index.html").write_text("<html>", encoding="utf-8")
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


class DfmeaManagerTest(unittest.TestCase):
    def test_found_next_to_the_desktop_and_refused_when_it_is_not_the_tool(self):
        with tempfile.TemporaryDirectory() as td:
            d = make_dir(Path(td))
            self.assertTrue(launcher.is_dfmea_dir(d))
            self.assertFalse(launcher.is_dfmea_dir(Path(td)))
            with mock.patch.object(launcher, "HERE", Path(td) / "webdesktop"), mock.patch.object(launcher, "load_config", return_value={}):
                self.assertEqual(launcher.find_dfmea_dir(None), d.resolve())
            m = launcher.DfmeaManager(None, free_port(), 8765)
            self.assertFalse(m.status()["found"])
            r = m.start()
            self.assertFalse(r["ok"]); self.assertIn("swdfmea", r["error"])
            self.assertFalse(m.set_dir(td)["ok"])

    def test_starts_with_the_projects_folder_and_the_alm_address_and_stops(self):
        with tempfile.TemporaryDirectory() as td:
            d, port = make_dir(Path(td)), free_port()
            m = launcher.DfmeaManager(d, port, 8123)
            with mock.patch.object(launcher, "DFMEA_LOG", Path(td) / "swdfmea.log"):
                try:
                    self.assertTrue(m.start()["ok"])
                    s = wait(m, "running")
                    self.assertEqual((s["state"], s["started_here"], s["url"]), ("running", True, f"http://localhost:{port}/"), s)
                    argv = version(port)["argv"]
                    self.assertEqual(argv[:1], ["serve"])
                    self.assertEqual(argv[argv.index("--root") + 1], str(d / "projects"))
                    self.assertEqual(argv[argv.index("--alm") + 1], "http://localhost:8123")
                    self.assertTrue((d / "projects").is_dir())
                    self.assertTrue(m.start()["ok"])                                  # asked again while running: nothing new is started
                    self.assertEqual(version(port)["mark"], "new")
                finally:
                    self.assertTrue(m.stop()["ok"])
                self.assertEqual(wait(m, "stopped")["state"], "stopped")
                self.assertFalse(m.stop()["ok"])

    def test_a_server_left_from_before_is_replaced_by_the_code_on_disk(self):
        """The launcher window was closed and the workbench lived on; after an update it would still be the old code."""
        with tempfile.TemporaryDirectory() as td:
            old, port = make_dir(Path(td) / "old", "old"), free_port()
            left = subprocess.Popen([sys.executable, "-m", "swdfmea", "serve", "--port", str(port)], cwd=old)
            try:
                for _ in range(60):
                    try:
                        if version(port)["mark"] == "old":
                            break
                    except OSError:
                        time.sleep(0.1)
                d = make_dir(Path(td) / "new", "new")
                m = launcher.DfmeaManager(d, port, 8765)
                with mock.patch.object(launcher, "DFMEA_LOG", Path(td) / "swdfmea.log"):
                    s = m.status()
                    self.assertEqual((s["state"], s["started_here"]), ("running", False))      # something answers, but it is not ours
                    self.assertTrue(m.start()["ok"])
                    self.assertEqual(m.status()["state"], "starting")                          # not shown as running while the old one is being closed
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
            port = other.getsockname()[1]
            m = launcher.DfmeaManager(make_dir(Path(td)), port, 8765)
            with mock.patch.object(launcher, "DFMEA_LOG", Path(td) / "swdfmea.log"):
                self.assertTrue(m.start()["ok"])
                s = wait(m, "error")
                self.assertEqual(s["state"], "error", s)
                self.assertIn(str(port), s["message"])
                self.assertIsNone(m.proc)                                              # nothing was started on top of it
                self.assertEqual(m.status()["state"], "error")                         # an open port does not turn the error into 'running'


class WiringTest(unittest.TestCase):
    def test_window_routes_and_packaging(self):
        root = Path(__file__).resolve().parent.parent
        html = (root / "index.html").read_text(encoding="utf-8")
        self.assertIn('dfmea: { name: "SW DFMEA"', html)
        self.assertIn("mount: mountDfmea", html)
        self.assertIn('"dfmea"', html[html.index("const Home = {"):html.index("const Home = {") + 400])       # on the home screen of a new user
        src = (root / "launcher.py").read_text(encoding="utf-8")
        for route in ('"/api/dfmea/status"', '"/api/dfmea/start"', '"/api/dfmea/stop"', '"/api/dfmea/config"'):
            self.assertIn(route, src)
        post = src[src.index("def do_POST"):]
        self.assertLess(post.index("if not self._trusted():"), post.index('"/api/dfmea/start"'))               # starting a program is behind _trusted
        self.assertEqual(suite_sync.PROGRAM["swdfmea"], "swdfmea")
        self.assertIn("dfmea", make_package.OPTIONAL)                                                          # a package is still made without it
        self.assertEqual(make_package.REPOS["dfmea"][0], "swdfmea")
        self.assertIn("projects/*", make_package.REPOS["dfmea"][2])                                            # this PC's DFMEA data never goes into a package
        self.assertEqual(make_package.NEEDS["dfmea"], ("swdfmea/__main__.py", "swdfmea/web/index.html"))


if __name__ == "__main__":
    unittest.main()
