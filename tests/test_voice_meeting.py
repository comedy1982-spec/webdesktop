"""음성 기록(/voice/)과 회의(meeting-app 서버 켜기) — launcher.py.

python -m unittest discover -s tests
"""
from __future__ import annotations

import json
import shutil
import socket
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import launcher  # noqa: E402

NODE = shutil.which("node")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class VoiceSiteTest(unittest.TestCase):
    def test_only_the_screen_files(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td) / "voice-history"
            for name in ("index.html", "recognizer.js", "store.js", "app.js", "manifest.json", "icon.svg", "package.json", "tests/t.mjs", ".github/x.yml"):
                (d / name).parent.mkdir(parents=True, exist_ok=True); (d / name).write_text("x")
            (Path(td) / "secret.txt").write_text("no")
            self.assertTrue(launcher.is_voice_dir(d))
            site = launcher.VoiceSite(d)
            self.assertEqual(site.status(), {"found": True, "voice_dir": str(d.resolve()), "url": "/voice/"})
            self.assertEqual(site.file("/voice/").name, "index.html")
            for ok in ("/voice/app.js", "/voice/manifest.json", "/voice/icon.svg"):
                self.assertIsNotNone(site.file(ok), ok)
            for bad in ("/voice/package.json", "/voice/tests/t.mjs", "/voice/.github/x.yml", "/voice/../secret.txt", "/voice/%2e%2e/secret.txt", "/voice/nope.js"):
                self.assertIsNone(site.file(bad), bad)
            with mock.patch.object(launcher, "HERE", Path(td) / "webdesktop"), mock.patch.object(launcher, "load_config", return_value={}):
                self.assertEqual(launcher.find_voice_dir(None), d.resolve())                     # found next to webdesktop


class MeetManagerTest(unittest.TestCase):
    def meet_dir(self, td: Path, server: str) -> Path:
        d = td / "meeting-app"
        (d / "server").mkdir(parents=True); (d / "public").mkdir()
        (d / "public" / "meeting.html").write_text("<html>"); (d / "package.json").write_text("{}")
        (d / "node_modules" / "ws").mkdir(parents=True)                                          # libraries already there: no npm
        (d / "server" / "index.js").write_text(server)
        return d

    def test_missing_folder_and_old_node_say_what_to_do(self):
        m = launcher.MeetManager(None, free_port(), 8000)
        self.assertFalse(m.status()["found"])
        r = m.start()
        self.assertFalse(r["ok"]); self.assertIn("meeting-app", r["error"])
        with tempfile.TemporaryDirectory() as td:
            m = launcher.MeetManager(self.meet_dir(Path(td), ""), free_port(), 8000)
            with mock.patch.object(launcher, "node_version", return_value=18), mock.patch.object(m, "node", return_value="node"):
                r = m.start()
            self.assertFalse(r["ok"]); self.assertIn("Node.js 20", r["error"])

    @unittest.skipUnless(NODE and launcher.node_version(NODE or "") >= 20, "node 20 이상이 없음")
    def test_starts_the_server_local_only_and_frameable_from_the_desktop(self):
        server = """import http from 'node:http';
const env = { port: process.env.PORT, host: process.env.HOST, fa: process.env.FRAME_ANCESTORS };
http.createServer((q, s) => { s.end(JSON.stringify(env)); }).listen(Number(process.env.PORT), process.env.HOST);
"""
        with tempfile.TemporaryDirectory() as td:
            d = self.meet_dir(Path(td), server)
            (d / "package.json").write_text('{"type":"module"}')
            port = free_port()
            m = launcher.MeetManager(d, port, 8123)
            with mock.patch.object(launcher, "MEET_LOG", Path(td) / "meeting.log"):
                self.assertTrue(m.start()["ok"])
                for _ in range(60):
                    if m.status()["state"] in ("running", "error"):
                        break
                    time.sleep(0.25)
                st = m.status()
                self.assertEqual(st["state"], "running", st)
                self.assertEqual(st["url"], f"http://localhost:{port}/")
                import urllib.request
                env = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5).read())
                self.assertEqual(env, {"port": str(port), "host": "127.0.0.1", "fa": "'self' http://localhost:8123 http://127.0.0.1:8123"})
                self.assertTrue(m.stop()["ok"])
                self.assertFalse(m.status()["started_here"])


class AlmRestartTest(unittest.TestCase):
    """ECU ALM 의 '서버를 다시 시작하세요' 띠의 [다시 시작] → /api/alm/restart."""

    def test_restarts_only_what_this_launcher_started(self):
        m = launcher.AlmManager(Path("/nowhere"), free_port())
        calls = []
        with mock.patch.object(m, "start", side_effect=lambda: calls.append("start") or {"ok": True}), \
             mock.patch.object(m, "stop", side_effect=lambda: calls.append("stop") or {"ok": True}):
            with mock.patch.object(m, "port_open", return_value=True):
                r = m.restart()                                       # someone else's ECU ALM on the port: left alone
            self.assertFalse(r["ok"]); self.assertIn("직접 켠", r["error"]); self.assertEqual(calls, [])
            with mock.patch.object(m, "port_open", return_value=False):
                self.assertTrue(m.restart()["ok"])                    # nothing running: just start
            self.assertEqual(calls, ["start"])
            m.proc = mock.Mock(); m.proc.poll.return_value = None     # started here: stop, then start
            calls.clear()
            with mock.patch.object(m, "port_open", return_value=False):
                self.assertTrue(m.restart()["ok"])
            self.assertEqual(calls, ["stop", "start"])

    def test_route_needs_sign_in_and_the_desktop_reloads_the_alm_windows(self):
        src = (Path(__file__).resolve().parent.parent / "launcher.py").read_text(encoding="utf-8")
        self.assertIn('if path in ("/api/alm/stop", "/api/alm/restart", ', src)
        html = (Path(__file__).resolve().parent.parent / "index.html").read_text(encoding="utf-8")
        self.assertIn('if (d.type === "alm.restart") return AlmRestart.run(st);', html)
        self.assertIn('x.frame.src = x.frame.src', html)


class RoutesAndAppsTest(unittest.TestCase):
    def test_desktop_has_both_apps_and_the_launcher_routes(self):
        html = (Path(__file__).resolve().parent.parent / "index.html").read_text(encoding="utf-8")
        self.assertIn('voice: { name: "음성 기록"', html)
        self.assertIn('meet: { name: "회의"', html)
        self.assertIn('allow="microphone; clipboard-write"', html)
        self.assertIn('allow="camera; microphone; display-capture; autoplay; fullscreen; clipboard-write"', html)
        src = (Path(__file__).resolve().parent.parent / "launcher.py").read_text(encoding="utf-8")
        for route in ('"/api/voice/status"', '"/api/meet/status"', '"/api/meet/start"', 'path.startswith("/voice/")'):
            self.assertIn(route, src)
        self.assertIn('if not self._trusted():', src)                               # starting the meeting server is a POST behind _trusted


if __name__ == "__main__":
    unittest.main()
