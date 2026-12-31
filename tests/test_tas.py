"""TestAutoStudio(test-automation-studio 저장소의 TestAutoStudio 폴더)의 웹 대시보드를 켜고 끄기 — launcher.py 의 TasManager, index.html.

python -m unittest discover -s tests
"""
from __future__ import annotations

import socket
import sys
import tempfile
import time
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import launcher  # noqa: E402
import make_package  # noqa: E402
import suite_sync  # noqa: E402

# a stand-in for swts_web_server.py: takes --host/--port like the real one, tries to open a browser tab as it does, and serves the dashboard's title
FAKE = '''import argparse, os, sys, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import helper_next_to_the_server
p = argparse.ArgumentParser(); p.add_argument("--host", default="0.0.0.0"); p.add_argument("--port", type=int, default=5000); a = p.parse_args()
print("OPENED", webbrowser.open("http://example.invalid/"), "ARGV0", sys.argv[0], "FILE", os.path.basename(__file__), flush=True)
class H(BaseHTTPRequestHandler):
    def log_message(self, *x): pass
    def do_GET(self):
        b = ("<!DOCTYPE html><html><head><script>/*" + "x" * int(os.environ.get("FAKE_HEAD", "0")) + "*/</script><title>SwTS Test Dashboard</title></head><body>host=" + a.host + "</body></html>").encode()
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
ThreadingHTTPServer((a.host, a.port), H).serve_forever()
'''


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def make_repo(td: Path) -> Path:
    """The repository as it is received: test-automation-studio/TestAutoStudio/…"""
    app = td / "test-automation-studio" / "TestAutoStudio"
    app.mkdir(parents=True)
    (app / "swts_web_server.py").write_text(FAKE, encoding="utf-8")
    (app / "helper_next_to_the_server.py").write_text("", encoding="utf-8")
    (app / "requirements.txt").write_text("flask\n", encoding="utf-8")
    return app


def page(port: int) -> str:
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/", timeout=3) as r:
        return r.read().decode()


def wait(m, want: str, secs: float = 20) -> dict:
    end = time.time() + secs
    while time.time() < end:
        s = m.status()
        if s["state"] == want or (s["state"] == "error" and want != "error"):
            return s
        time.sleep(0.1)
    return m.status()


class TasManagerTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(); self.addCleanup(self.td.cleanup)
        self.t = Path(self.td.name)
        log = mock.patch.object(launcher, "TAS_LOG", self.t / "tas.log"); log.start(); self.addCleanup(log.stop)
        libs = mock.patch.object(launcher, "TAS_LIBS", "import json"); libs.start(); self.addCleanup(libs.stop)      # the stand-in needs no libraries

    def test_found_in_the_repository_folder_or_on_its_own(self):
        app = make_repo(self.t)
        with mock.patch.object(launcher, "HERE", self.t / "webdesktop"), mock.patch.object(launcher, "load_config", return_value={}):
            self.assertEqual(launcher.find_tas_dir(None), app.resolve())                              # next to webdesktop, inside the repository
            self.assertEqual(launcher.find_tas_dir(str(app)), app.resolve())                          # the app folder itself
        self.assertIsNone(launcher.tas_app_dir(self.t))
        m = launcher.TasManager(None, free_port())
        self.assertFalse(m.status()["found"]); self.assertFalse(m.start()["ok"]); self.assertFalse(m.set_dir(str(self.t))["ok"])
        with mock.patch.object(launcher, "load_config", return_value={}), mock.patch.object(launcher, "save_config") as save:
            r = m.set_dir(str(app.parent))                                                             # the repository folder is taken as its TestAutoStudio folder
        self.assertTrue(r["ok"] and r["found"]); self.assertEqual(r["tas_dir"], str(app.resolve())); self.assertEqual(save.call_args[0][0]["tas_dir"], str(app.resolve()))

    def test_starts_on_this_pc_only_without_a_browser_tab_and_stops(self):
        app, port = make_repo(self.t), free_port()
        m = launcher.TasManager(app.resolve(), port)
        self.addCleanup(lambda: m.proc and m.proc.poll() is None and m.proc.kill())
        self.assertTrue(m.start()["ok"])
        s = wait(m, "running")
        self.assertEqual((s["state"], s["started_here"], s["url"]), ("running", True, f"http://localhost:{port}/"), s)
        self.assertIn("host=127.0.0.1", page(port))                                                   # not reachable from other PCs
        log = (self.t / "tas.log").read_text(encoding="utf-8")
        self.assertIn("OPENED False ARGV0 swts_web_server.py FILE swts_web_server.py", log)          # no browser tab; the script runs as itself from its own folder
        self.assertIn("런처의 Python", log)                                                            # libraries already there: nothing is installed
        self.assertFalse((app / ".venv").exists()); self.assertFalse((app / "__pycache__").exists())
        self.assertTrue(m.stop()["ok"])
        self.assertEqual(wait(m, "stopped")["state"], "stopped"); self.assertFalse(m.port_open())
        self.assertFalse(m.stop()["ok"])

    def test_a_long_head_before_the_title_is_still_the_dashboard(self):
        """The theme script the server puts before <title> (4.5 KB) pushed the title past the 4 KB that were read: a running server was not recognised and was stopped."""
        for size in (4500, 16384 - 60, 200_000):                                                        # 16384 - 60: the title lies across two reads
            app, port = make_repo(self.t / str(size)), free_port()
            m = launcher.TasManager(app.resolve(), port)
            with mock.patch.dict(launcher.os.environ, {"FAKE_HEAD": str(size)}):
                m.start(); s = wait(m, "running", 10)
            self.addCleanup(lambda m=m: m.proc and m.proc.poll() is None and m.proc.kill())
            self.assertEqual((s["state"], s["started_here"]), ("running", True), size)
            self.assertTrue(m.stop()["ok"])

    def test_page_mark_is_found_wherever_the_reads_cut_it(self):
        class R:                                                                                       # gives the page in small, uneven parts
            def __init__(self, b, n):
                self.b, self.n = b, n

            def read(self, _):
                b, self.b = self.b[:self.n], self.b[self.n:]; return b
        mark = launcher.TAS_MARK
        for n in range(1, 60):
            self.assertTrue(launcher.page_has(R(b"a" * 100 + mark + b"b", n), mark), n)
        self.assertFalse(launcher.page_has(R(b"a" * 5000, 7), mark)); self.assertFalse(launcher.page_has(R(b"", 7), mark))
        self.assertFalse(launcher.page_has(R(b"a" * 5000 + mark, 100), mark, limit=1000))                # another program's endless page

    def test_a_dashboard_the_user_started_is_shown_as_it_is(self):
        port = free_port()

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                b = b"<html><head><title>SwTS Test Dashboard</title></head></html>" if self.server.tas else b"<html>other</html>"
                self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        srv = ThreadingHTTPServer(("127.0.0.1", port), H); srv.tas = True
        Thread(target=srv.serve_forever, daemon=True).start(); self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        m = launcher.TasManager(make_repo(self.t).resolve(), port)
        m.start(); s = wait(m, "running")
        self.assertEqual((s["state"], s["started_here"]), ("running", False)); self.assertIsNone(m.proc)
        self.assertFalse(m.stop()["ok"])                                                              # not ours to stop
        srv.tas = False; m.state = "stopped"                                                           # another program on that port is left alone and named
        m._worker(); s = m.status()
        self.assertEqual(s["state"], "error"); self.assertIn("--tas-port", s["message"]); self.assertIsNone(m.proc)

    def test_libraries_are_installed_into_its_own_venv_only_when_missing(self):
        app = make_repo(self.t).resolve()
        m = launcher.TasManager(app, free_port())
        made = []

        def fake_install(d, py, log):
            made.append((d, py)); return False
        with mock.patch.object(launcher, "TAS_LIBS", "import surely_not_a_module_tas_x"), mock.patch.object(launcher, "tas_install", fake_install):
            m.start(); s = wait(m, "error", 120)
        self.assertEqual(s["state"], "error"); self.assertIn("설치하지 못했습니다", s["message"])
        self.assertEqual(made, [(app, m.venv_python())]); self.assertTrue(m.venv_python().exists())  # a .venv in the tool's folder (its .gitignore hides it), requirements.txt into it
        self.assertIsNone(m.proc)

    def test_pip_reads_requirements_as_utf8_on_any_pc(self):
        """pip 25.0 전에는 requirements.txt 를 PC 의 기본 인코딩으로 읽음: 한글 Windows(cp949)에서 UTF-8 주석 하나에 설치가 멈췄음."""
        app = make_repo(self.t).resolve()
        (app / "requirements.txt").write_text("# TestAutoStudio v1.0.0 — Python 의존성\nflask\n", encoding="utf-8")
        py, real, seen = app / ".venv" / "bin" / "python", launcher.subprocess.run, []

        def fake_run(cmd, **kw):                                                                       # the child reads the file as old pip does: with the PC's encoding
            code = "import locale,sys; sys.stdout.write(open(sys.argv[1], 'rb').read().decode(locale.getpreferredencoding(False)))"
            r = real([sys.executable, "-c", code, cmd[-1]], env=kw["env"], capture_output=True); seen.append((cmd, r))
            return mock.Mock(returncode=1)
        with open(self.t / "tas.log", "w", encoding="utf-8") as log, mock.patch.object(launcher.subprocess, "run", fake_run), \
                mock.patch.dict(launcher.os.environ, {"LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}):
            self.assertFalse(launcher.tas_install(app, py, log))
        cmd, r = seen[0]
        self.assertEqual((cmd[0], r.returncode), (str(py), 0), r.stderr.decode(errors="replace")); self.assertIn("의존성", r.stdout.decode("utf-8"))
        told = (self.t / "tas.log").read_text(encoding="utf-8").splitlines()[-1]                        # what to do by hand: into the Python the launcher will use, not any "pip"
        self.assertEqual(told, f'"{py}" -X utf8 -m pip install -r "{app / "requirements.txt"}"')

    def test_window_routes_and_packaging(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for part in ('tas: { name: "TestAutoStudio"', "function mountTas(", "/api/tas/status", "/api/tas/start", "/api/tas/config", 'class="tasframe"', 'Bridge.attach(opts.pid, "tas"', "tas: [] }"):
            self.assertIn(part, html)
        src = (ROOT / "launcher.py").read_text(encoding="utf-8")
        for part in ('"/api/tas/status"', '"/api/tas/start"', '"/api/tas/stop"', '"/api/tas/config"', '"--tas-dir"', '"--tas-port"', '"--host", "127.0.0.1"'):
            self.assertIn(part, src)
        self.assertEqual(suite_sync.REPOS["test-automation-studio"], ("test-automation-studio", ()))                    # the whole repository: it is the tool's folder alone
        self.assertEqual(suite_sync.PROGRAM["test-automation-studio"], "TestAutoStudio")
        self.assertEqual(make_package.REPOS["tas"][0], "test-automation-studio"); self.assertIn("tas", make_package.OPTIONAL)
        self.assertIn("testautostudio.log", (ROOT / ".gitignore").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
