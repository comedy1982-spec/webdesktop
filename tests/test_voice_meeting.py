"""음성 기록(/voice/)과 회의(meeting-app 서버 켜기) — launcher.py.

python -m unittest discover -s tests
"""
from __future__ import annotations

import json
import os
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


class NpmOnCompanyNetworkTest(unittest.TestCase):
    """npm 이 회사망에서: Windows 가 믿는 인증서와 Windows 프록시 설정을 Node 에 알리고, 실패하면 npm 오류 코드로 할 일을 말함."""

    def test_proxy_setting_forms(self):
        self.assertEqual(launcher.proxy_from_setting("proxy.example.com:8080"), "http://proxy.example.com:8080")
        self.assertEqual(launcher.proxy_from_setting("http=p1.example.com:80;https=p2.example.com:8443"), "http://p2.example.com:8443")
        self.assertEqual(launcher.proxy_from_setting("http=p1.example.com:80"), "http://p1.example.com:80")
        for bad in ("", "ftp=x:1", "a b:80", "proxy:80\nX"):
            self.assertEqual(launcher.proxy_from_setting(bad), "", bad)

    def test_env_keeps_what_the_user_set_and_fills_the_rest(self):
        with mock.patch.object(launcher, "windows_ca_file", return_value=Path("C:/suite/webdesktop/windows-ca.pem")), \
             mock.patch.object(launcher, "windows_proxy", return_value="http://proxy.example.com:8080"):
            env = launcher.node_env({"PATH": "x"})
            self.assertEqual(env["NODE_EXTRA_CA_CERTS"], str(Path("C:/suite/webdesktop/windows-ca.pem")))
            self.assertEqual(env["HTTPS_PROXY"], "http://proxy.example.com:8080")
            env = launcher.node_env({"NODE_EXTRA_CA_CERTS": "mine.pem", "https_proxy": "http://mine:1"})
            self.assertEqual(env["NODE_EXTRA_CA_CERTS"], "mine.pem"); self.assertNotIn("HTTPS_PROXY", env)

    def test_windows_store_to_pem(self):
        import ssl
        der = b"\x30\x03\x02\x01\x01"                                     # any bytes: only wrapped as PEM
        with tempfile.TemporaryDirectory() as td, mock.patch.object(launcher, "IS_WIN", True), \
                mock.patch.object(launcher, "CA_FILE", Path(td) / "windows-ca.pem"), \
                mock.patch.object(ssl, "enum_certificates", create=True, side_effect=lambda store: [(der, "x509_asn", True), (b"x", "pkcs_7_asn", True)]):
            f = launcher.windows_ca_file()
            self.assertEqual(f.read_text().count("BEGIN CERTIFICATE"), 1)          # ROOT and CA hold the same one: written once

    def test_npm_error_codes_say_what_to_do(self):
        self.assertIn("cafile", launcher.npm_error("npm error code SELF_SIGNED_CERT_IN_CHAIN\nnpm error errno SELF_SIGNED_CERT_IN_CHAIN"))
        self.assertIn("https-proxy", launcher.npm_error("npm ERR! code ETIMEDOUT"))
        self.assertIn("E403", launcher.npm_error("npm error code E403\nnpm error 403 Forbidden"))
        self.assertIn("닫고", launcher.npm_error("npm error code EBUSY"))
        self.assertEqual(launcher.npm_error("all fine"), "")

    def test_install_reports_the_code(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td); (d / "package-lock.json").write_text("{}")
            logf = d / "meeting.log"
            def fake_run(cmd, cwd, stdout, stderr, env, creationflags):
                stdout.write("npm error code UNABLE_TO_GET_ISSUER_CERT_LOCALLY\n"); stdout.flush()
                return mock.Mock(returncode=1)
            with open(logf, "w+", encoding="utf-8") as log, mock.patch.object(launcher, "find_npm", return_value="npm"), \
                    mock.patch.object(launcher.subprocess, "run", side_effect=fake_run), mock.patch.object(launcher, "node_env", return_value={}):
                err = launcher.install_meet_libs(d, "node", log)
            self.assertIn("UNABLE_TO_GET_ISSUER_CERT_LOCALLY", err)
            self.assertIn("cafile", err)


class NpmTrustedFallbackTest(unittest.TestCase):
    """회사 인증서를 npm 이 그래도 믿지 못하면 인증서 검사 없이 한 번 더 — 받은 파일을 package-lock.json 의 sha512 로 확인할 수 있을 때만."""

    def run_install(self, lock: dict, outputs: list, strict: str = "") -> tuple:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td); (d / "package-lock.json").write_text(json.dumps(lock))
            calls = []
            def fake_run(cmd, cwd, stdout, stderr, env, creationflags):
                calls.append(cmd)
                out, ok = outputs[len(calls) - 1]
                stdout.write(out); stdout.flush()
                if ok:
                    (d / "node_modules" / "ws").mkdir(parents=True, exist_ok=True)
                return mock.Mock(returncode=0 if ok else 1)
            with open(d / "meeting.log", "w+", encoding="utf-8") as log, mock.patch.object(launcher, "find_npm", return_value="npm"), \
                    mock.patch.object(launcher.subprocess, "run", side_effect=fake_run), mock.patch.object(launcher, "node_env", return_value={}), \
                    mock.patch.dict(os.environ, {"ECUALM_NPM_STRICT": strict}):
                return launcher.install_meet_libs(d, "node", log), calls

    PINNED = {"packages": {"": {}, "node_modules/ws": {"integrity": "sha512-abc"}, "node_modules/x": {"integrity": "sha512-def"}}}
    CERT = ("npm error code SELF_SIGNED_CERT_IN_CHAIN\n", False)

    def test_retries_without_the_certificate_check_when_every_file_is_pinned(self):
        err, calls = self.run_install(self.PINNED, [self.CERT, ("added 9 packages\n", True)])
        self.assertEqual(err, "")
        self.assertEqual(calls[1], calls[0] + ["--strict-ssl=false"])

    def test_no_retry_when_not_pinned_or_not_a_certificate_error_or_strict(self):
        loose = {"packages": {"": {}, "node_modules/ws": {"integrity": "sha1-abc"}}}
        for lock, outputs, strict in ((loose, [self.CERT], ""), (self.PINNED, [("npm error code ETIMEDOUT\n", False)], ""), (self.PINNED, [self.CERT], "1")):
            err, calls = self.run_install(lock, outputs, strict)
            self.assertEqual(len(calls), 1, (lock, outputs, strict))
            self.assertTrue(err)


class AlmRestartTest(unittest.TestCase):
    """ECU ALM 의 '서버를 다시 시작하세요' 띠의 [다시 시작] → /api/alm/restart."""

    def test_restarts_what_this_launcher_started_and_an_alm_left_from_before(self):
        m = launcher.AlmManager(Path("/nowhere"), free_port())
        calls = []
        with mock.patch.object(m, "start", side_effect=lambda: calls.append("start") or {"ok": True}), \
             mock.patch.object(m, "stop", side_effect=lambda: calls.append("stop") or {"ok": True}), \
             mock.patch.object(m, "ask_to_stop", side_effect=lambda: calls.append("ask") or True):
            with mock.patch.object(m, "port_open", return_value=True), mock.patch.object(m, "running_alm", return_value=None):
                r = m.restart()                                       # something on the port that is not an ECU ALM: left alone
            self.assertFalse(r["ok"]); self.assertIn("직접 켠", r["error"]); self.assertEqual(calls, [])
            with mock.patch.object(m, "port_open", return_value=True), \
                 mock.patch.object(m, "running_alm", return_value={"app": "ecu-alm", "stale": True, "home": "another-folder"}):
                r = m.restart()                                       # an ECU ALM started from another folder: left alone
            self.assertFalse(r["ok"]); self.assertIn("다른 폴더", r["error"]); self.assertEqual(calls, [])
            for info in ({"app": "ecu-alm", "stale": True, "pid": 1}, {"app": "ecu-alm", "stale": False, "home": m.home()}):
                calls.clear()                                         # left running when the launcher window was closed: asked to stop, started again
                with mock.patch.object(m, "port_open", return_value=True), mock.patch.object(m, "running_alm", return_value=info):
                    self.assertTrue(m.restart()["ok"])
                self.assertEqual(calls, ["ask", "start"])
            calls.clear()
            with mock.patch.object(m, "port_open", return_value=False):
                self.assertTrue(m.restart()["ok"])                    # nothing running: just start
            self.assertEqual(calls, ["start"])
            m.proc = mock.Mock(); m.proc.poll.return_value = None     # started here: stop, then start
            calls.clear()
            with mock.patch.object(m, "port_open", return_value=False):
                self.assertTrue(m.restart()["ok"])
            self.assertEqual(calls, ["stop", "start"])

    def test_an_alm_that_does_not_stop_is_left_alone(self):
        m = launcher.AlmManager(Path("/nowhere"), free_port())
        with mock.patch.object(m, "start", return_value={"ok": True}) as start, mock.patch.object(m, "ask_to_stop", return_value=False), \
             mock.patch.object(m, "port_open", return_value=True), mock.patch.object(m, "running_alm", return_value={"app": "ecu-alm", "stale": True}):
            r = m.restart()
        self.assertFalse(r["ok"]); self.assertIn("종료 요청에도 답하지", r["error"]); start.assert_not_called()

    def test_a_stale_alm_is_replaced_when_the_launcher_starts(self):
        """Closing only the launcher's window leaves ECU ALM running; after an update that one still runs the old code."""
        m = launcher.AlmManager(Path("/nowhere"), free_port())
        for info, want in (({"app": "ecu-alm", "stale": True}, True), ({"app": "ecu-alm", "stale": True, "home": m.home()}, True),
                           ({"app": "ecu-alm", "stale": False}, False), ({"app": "ecu-alm", "stale": True, "home": "another-folder"}, False), (None, False)):
            with mock.patch.object(m, "start", return_value={"ok": True}) as start, mock.patch.object(m, "ask_to_stop", return_value=True) as ask, \
                 mock.patch.object(m, "port_open", return_value=True), mock.patch.object(m, "running_alm", return_value=info):
                self.assertEqual(m.replace_stale(), want, info)
                self.assertEqual(ask.called, want); self.assertEqual(start.called, want)
        with mock.patch.object(m, "port_open", return_value=False), mock.patch.object(m, "running_alm") as look:
            self.assertFalse(m.replace_stale()); look.assert_not_called()       # nothing on the port
        m.proc = mock.Mock(); m.proc.poll.return_value = None
        with mock.patch.object(m, "port_open", return_value=True), mock.patch.object(m, "running_alm") as look:
            self.assertFalse(m.replace_stale()); look.assert_not_called()       # the one this launcher started: the banner's button restarts it
        self.assertIn("threading.Thread(target=alm.replace_stale, daemon=True).start()", (Path(__file__).resolve().parent.parent / "launcher.py").read_text(encoding="utf-8"))

    def test_it_talks_to_a_server_the_way_ecu_alm_answers(self):
        import json as _json
        import threading as _th
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        seen = []

        class Alm(BaseHTTPRequestHandler):
            def log_message(self, *a): pass

            def _send(self, code, obj):
                b = _json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

            def do_GET(self):
                self._send(200, {"app": "ecu-alm", "code": "old", "on_disk": "new", "stale": True, "pid": 1}) if self.path == "/api/version" else self._send(404, {})

            def do_POST(self):
                seen.append((self.path, self.headers.get("X-ECUALM"), self.client_address[0]))
                if self.path != "/api/shutdown" or self.headers.get("X-ECUALM") != "1":
                    return self._send(403, {"error": "no"})
                self._send(200, {"stopping": True})
                _th.Thread(target=self.server.shutdown, daemon=True).start()

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), Alm)
        t = _th.Thread(target=lambda: (httpd.serve_forever(), httpd.server_close()), daemon=True); t.start()
        m = launcher.AlmManager(Path("/nowhere"), httpd.server_address[1])
        self.assertEqual(m.running_alm()["stale"], True); self.assertTrue(m.ours(m.running_alm()))
        with mock.patch.object(m, "start", return_value={"ok": True}) as start:
            self.assertTrue(m.replace_stale())
        t.join(5)
        self.assertEqual(seen, [("/api/shutdown", "1", "127.0.0.1")]); self.assertFalse(m.port_open()); start.assert_called_once()
        self.assertIsNone(m.running_alm())                                   # nothing answers any more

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
