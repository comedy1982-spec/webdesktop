"""GitStudio(git-studio 저장소)의 서버를 켜고 끄기 — launcher.py 의 GitStudioManager.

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
FAKE = '''import json, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
port = int(sys.argv[sys.argv.index("--port") + 1])
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _s(self, d):
        b = json.dumps(d).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self._s({"app": "gitstudio", "argv": sys.argv[1:], "mark": MARK})
    def do_POST(self):
        ok = self.headers.get("X-GitStudio") == "1"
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
    d = td / "git-studio"
    (d / "gitstudio" / "web").mkdir(parents=True)
    (d / "gitstudio" / "__main__.py").write_text(FAKE % mark, encoding="utf-8")
    (d / "gitstudio" / "web" / "index.html").write_text("<html>", encoding="utf-8")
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


class GitStudioManagerTest(unittest.TestCase):
    def test_found_next_to_the_desktop_and_refused_when_it_is_not_the_tool(self):
        with tempfile.TemporaryDirectory() as td:
            d = make_dir(Path(td))
            self.assertTrue(launcher.is_gitstudio_dir(d))
            self.assertFalse(launcher.is_gitstudio_dir(Path(td)))
            with mock.patch.object(launcher, "HERE", Path(td) / "webdesktop"), mock.patch.object(launcher, "load_config", return_value={}), \
                    mock.patch.dict("os.environ", {}, clear=False) as env:
                env.pop("GITSTUDIO_DIR", None)
                self.assertEqual(launcher.find_gitstudio_dir(None), d.resolve())
            m = launcher.GitStudioManager(None, free_port(), 8765)
            self.assertFalse(m.status()["found"])
            r = m.start()
            self.assertFalse(r["ok"]); self.assertIn("git-studio", r["error"])
            self.assertFalse(m.set_dir(td)["ok"])

    def test_starts_without_opening_a_browser_and_with_the_alm_address_and_stops(self):
        with tempfile.TemporaryDirectory() as td:
            d, port = make_dir(Path(td)), free_port()
            m = launcher.GitStudioManager(d, port, 8123)
            with mock.patch.object(launcher, "GITSTUDIO_LOG", Path(td) / "gitstudio.log"):
                try:
                    self.assertTrue(m.start()["ok"])
                    s = wait(m, "running")
                    self.assertEqual((s["state"], s["started_here"], s["url"]), ("running", True, f"http://localhost:{port}/"), s)
                    argv = version(port)["argv"]
                    self.assertEqual(argv[:1], ["serve"])
                    self.assertIn("--no-browser", argv)                                # the window shows it; no second browser tab
                    self.assertEqual(argv[argv.index("--alm") + 1], "http://localhost:8123")
                    self.assertTrue(m.start()["ok"])                                  # asked again while running: nothing new is started
                    self.assertEqual(version(port)["mark"], "new")
                finally:
                    self.assertTrue(m.stop()["ok"])
                self.assertEqual(wait(m, "stopped")["state"], "stopped")
                self.assertFalse(m.stop()["ok"])

    def test_without_git_it_says_so(self):
        with tempfile.TemporaryDirectory() as td:
            m = launcher.GitStudioManager(make_dir(Path(td)), free_port(), 8765)
            with mock.patch.object(launcher, "GITSTUDIO_LOG", Path(td) / "gitstudio.log"), mock.patch.object(launcher.shutil, "which", return_value=None):
                self.assertTrue(m.start()["ok"])
                s = wait(m, "error")
                self.assertEqual(s["state"], "error"); self.assertIn("Git", s["message"])

    def test_a_server_left_from_before_is_replaced_by_the_code_on_disk(self):
        """The launcher window was closed and GitStudio lived on; after an update it would still be the old code."""
        with tempfile.TemporaryDirectory() as td:
            old, port = make_dir(Path(td) / "old", "old"), free_port()
            left = subprocess.Popen([sys.executable, "-m", "gitstudio", "serve", "--port", str(port)], cwd=old)
            try:
                for _ in range(60):
                    try:
                        if version(port)["mark"] == "old":
                            break
                    except OSError:
                        time.sleep(0.1)
                d = make_dir(Path(td) / "new", "new")
                m = launcher.GitStudioManager(d, port, 8765)
                with mock.patch.object(launcher, "GITSTUDIO_LOG", Path(td) / "gitstudio.log"):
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
            m = launcher.GitStudioManager(make_dir(Path(td)), other.getsockname()[1], 8765)
            with mock.patch.object(launcher, "GITSTUDIO_LOG", Path(td) / "gitstudio.log"):
                self.assertTrue(m.start()["ok"])
                s = wait(m, "error")
                self.assertEqual(s["state"], "error"); self.assertIn("다른 프로그램", s["message"])


class DesktopPageTest(unittest.TestCase):
    def test_the_app_is_listed_and_its_window_asks_the_launcher(self):
        page = (Path(launcher.__file__).parent / "index.html").read_text(encoding="utf-8")
        self.assertIn('gitstudio: { name: "GitStudio"', page)
        self.assertIn("function mountGitStudio(", page)
        for path in ("/api/gitstudio/status", "/api/gitstudio/start", "/api/gitstudio/config"):
            self.assertIn(path, page)

    def test_the_suite_gets_it_and_the_package_takes_it_when_it_is_there(self):
        self.assertEqual(suite_sync.REPOS["git-studio"][0], "git-studio")
        self.assertEqual(suite_sync.PROGRAM["git-studio"], "gitstudio")
        self.assertIn("gitstudio", make_package.OPTIONAL)
        self.assertEqual(make_package.NEEDS["gitstudio"], ("gitstudio/__main__.py", "gitstudio/web/index.html"))


if __name__ == "__main__":
    unittest.main()
