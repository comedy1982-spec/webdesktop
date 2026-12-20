"""웹 데스크톱 로그인(/api/auth/*) 테스트. 가짜 ECU ALM 을 띄워, 런처가 ECU ALM 계정으로 로그인 · 로그아웃을 넘기고
로그인 쿠키를 브라우저에 그대로 주는지, 로그인해야 쓰는 경로를 막는지 확인합니다.

python -m unittest discover -s tests
"""
from __future__ import annotations

import http.client
import json
import secrets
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
    """ECU ALM 의 로그인 부분만: 계정 pm / Passw0rd!, 세션은 메모리에."""
    seen: list = []
    sessions: dict = {}
    enabled = True

    def log_message(self, *a):
        pass

    def _sid(self) -> str:
        for part in self.headers.get("Cookie", "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == "ecualm_sid":
                return v
        return ""

    def _reply(self, code, obj, cookies=()):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        for c in cookies:
            self.send_header("Set-Cookie", c)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        FakeAlm.seen.append(("GET", self.path, dict(self.headers)))
        user = FakeAlm.sessions.get(self._sid())
        if self.path.startswith("/api/auth/state"):
            return self._reply(200, {"enabled": FakeAlm.enabled, "setup": False, "can_setup": True,
                                     "user": user if FakeAlm.enabled else {"username": "web", "role": "admin"}})
        if self.path == "/api/projects":
            if not user and FakeAlm.enabled:
                return self._reply(401, {"error": "로그인이 필요합니다", "login": True})
            return self._reply(200, {"current": "P1", "projects": [{"id": "P1", "name": "Proj"}]})
        self._reply(404, {})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        FakeAlm.seen.append(("POST", self.path, dict(self.headers), body))
        if self.path == "/api/auth/login":
            if body.get("username") == "pm" and body.get("password") == "Passw0rd!":
                tok = secrets.token_urlsafe(16)
                FakeAlm.sessions[tok] = {"username": "pm", "name": "박PM", "role": "admin", "role_label": "관리자",
                                         "must_change": False, "secret": "x"}
                return self._reply(200, {"user": FakeAlm.sessions[tok]},
                                   [f"ecualm_sid={tok}; HttpOnly; SameSite=Strict; Path=/; Max-Age=43200", "other=1; Path=/"])
            return self._reply(401, {"error": "아이디 또는 비밀번호가 올바르지 않습니다"})
        user = FakeAlm.sessions.get(self._sid())
        if not user:
            return self._reply(401, {"error": "로그인이 필요합니다", "login": True})
        if self.headers.get("X-ECUALM") != "1":
            return self._reply(403, {"error": "잘못된 요청 출처"})
        if self.path == "/api/auth/logout":
            FakeAlm.sessions.pop(self._sid(), None)
            return self._reply(200, {"ok": True}, ["ecualm_sid=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"])
        if self.path == "/api/auth/password":
            return self._reply(200 if body.get("old") == "Passw0rd!" else 400,
                               {"ok": True} if body.get("old") == "Passw0rd!" else {"error": "현재 비밀번호가 맞지 않습니다"})
        self._reply(404, {})


def serve(handler):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class LauncherAuthTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.alm_srv = serve(FakeAlm)
        alm = launcher.AlmManager.__new__(launcher.AlmManager)
        alm.port = cls.alm_srv.server_address[1]
        cls.alm_on = True
        alm.port_open = lambda: cls.alm_on
        alm.status = lambda: {"state": "starting", "message": "켜는 중…", "alm_dir": "/x"}
        handler = type("H", (launcher.Handler,), {})
        handler.alm = alm
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(handler, directory=str(launcher.HERE)))
        port = cls.srv.server_address[1]
        handler.allowed_origins = {f"http://localhost:{port}"}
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
        FakeAlm.sessions.clear()
        FakeAlm.enabled = True
        type(self).alm_on = True

    def req(self, method, path, body=None, cookie="", desktop=True, origin=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": f"localhost:{self.port}"}
        if cookie:
            h["Cookie"] = cookie
        if desktop:
            h["X-Web-Desktop"] = "1"
        if origin:
            h["Origin"] = origin
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        raw = r.read()
        cookies = r.headers.get_all("Set-Cookie") or []
        c.close()
        return r.status, (json.loads(raw) if raw else {}), cookies

    def login(self):
        code, j, cookies = self.req("POST", "/api/auth/login", {"username": "pm", "password": "Passw0rd!"})
        self.assertEqual(code, 200, j)
        return cookies[0].split(";")[0]

    def test_state_when_alm_is_off(self):
        type(self).alm_on = False
        code, j, _ = self.req("GET", "/api/auth/state")
        self.assertEqual(code, 200)
        self.assertFalse(j["available"])
        self.assertEqual(j["alm"], "starting")
        self.assertIsNone(j["user"])
        code, j, _ = self.req("POST", "/api/auth/login", {"username": "pm", "password": "Passw0rd!"})
        self.assertEqual(code, 503)

    def test_login_hands_over_the_alm_cookie_only(self):
        code, j, _ = self.req("GET", "/api/auth/state")
        self.assertTrue(j["available"])
        self.assertIsNone(j["user"])
        # wrong password: ALM's message, no cookie
        code, j, cookies = self.req("POST", "/api/auth/login", {"username": "pm", "password": "nope"})
        self.assertEqual(code, 401)
        self.assertIn("비밀번호", j["error"])
        self.assertEqual(cookies, [])
        code, j, cookies = self.req("POST", "/api/auth/login", {"username": "pm", "password": "Passw0rd!", "role": "admin", "x": 1})
        self.assertEqual(code, 200)
        self.assertEqual(j["user"], {"username": "pm", "name": "박PM", "role": "admin", "role_label": "관리자", "must_change": False})
        self.assertEqual(len(cookies), 1)                          # ALM 의 다른 쿠키는 넘기지 않음
        self.assertTrue(cookies[0].startswith("ecualm_sid=") and "HttpOnly" in cookies[0] and "SameSite=Strict" in cookies[0])
        sent = [s for s in FakeAlm.seen if s[0] == "POST"][-1][3]
        self.assertEqual(sent, {"username": "pm", "password": "Passw0rd!"})   # 아는 칸만 ECU ALM 으로
        sid = cookies[0].split(";")[0]
        code, j, _ = self.req("GET", "/api/auth/state", cookie=sid + "; other=1")
        self.assertEqual(j["user"]["username"], "pm")
        gets = [s for s in FakeAlm.seen if s[0] == "GET"]
        self.assertTrue(gets[-1][1].endswith("peek=1"))             # 확인은 활동으로 치지 않음
        self.assertNotIn("other=1", gets[-1][2].get("Cookie", ""))

    def test_sign_in_needs_the_desktop_page(self):
        body = {"username": "pm", "password": "Passw0rd!"}
        self.assertEqual(self.req("POST", "/api/auth/login", body, desktop=False)[0], 403)
        self.assertEqual(self.req("POST", "/api/auth/login", body, origin="https://evil.example")[0], 403)
        self.assertFalse(FakeAlm.sessions)

    def test_logout_ends_the_session_everywhere(self):
        sid = self.login()
        code, j, cookies = self.req("POST", "/api/auth/logout", {}, cookie=sid)
        self.assertEqual(code, 200)
        self.assertTrue(any("Max-Age=0" in c for c in cookies))
        self.assertFalse(FakeAlm.sessions)                         # ECU ALM 창 · AllInOne 도 같은 세션이라 함께 로그아웃
        self.assertIsNone(self.req("GET", "/api/auth/state", cookie=sid)[1]["user"])
        # already gone: still clears this browser's cookie
        code, j, cookies = self.req("POST", "/api/auth/logout", {}, cookie=sid)
        self.assertEqual(code, 200)
        self.assertTrue(any("Max-Age=0" in c for c in cookies))

    def test_password_change_goes_with_the_session(self):
        sid = self.login()
        code, j, _ = self.req("POST", "/api/auth/password", {"old": "wrong", "new": "N3wPassw0rd"}, cookie=sid)
        self.assertEqual(code, 400)
        code, j, _ = self.req("POST", "/api/auth/password", {"old": "Passw0rd!", "new": "N3wPassw0rd"}, cookie=sid)
        self.assertEqual((code, j), (200, {"ok": True}))
        post = [s for s in FakeAlm.seen if s[1] == "/api/auth/password"][-1]
        self.assertEqual({k.lower(): v for k, v in post[2].items()}.get("x-ecualm"), "1")

    def test_ai_and_settings_need_sign_in(self):
        with mock.patch.object(launcher, "llm_chat", return_value={"ok": True, "text": "hi"}), \
             mock.patch.object(launcher, "llm_set_config", return_value={"ok": True}), \
             mock.patch.object(launcher, "ai_messages", return_value=(200, b"{}")):
            for path in ("/api/llm/chat", "/api/llm/config"):
                code, j, _ = self.req("POST", path, {"messages": []})
                self.assertEqual(code, 401, path)
                self.assertTrue(j["login"])
            self.assertEqual(self.req("POST", "/v1/messages", {"messages": []})[0], 401)
            sid = self.login()
            self.assertEqual(self.req("POST", "/api/llm/chat", {"messages": []}, cookie=sid)[1]["text"], "hi")
            self.assertEqual(self.req("POST", "/v1/messages", {"messages": []}, cookie=sid)[0], 200)
            # ECU ALM 이 꺼져 있으면(로그인할 수 없음) 예전처럼 씀
            type(self).alm_on = False
            self.assertEqual(self.req("POST", "/api/llm/chat", {"messages": []})[0], 200)
            # ECU ALM 이 로그인을 껐으면 로그인 없이
            type(self).alm_on = True
            FakeAlm.enabled = False
            self.assertEqual(self.req("POST", "/api/llm/chat", {"messages": []})[0], 200)

    def test_allinone_sees_the_signed_in_user(self):
        code, j, _ = self.req("GET", "/alm/status", desktop=False)
        self.assertTrue(j["login"])
        self.assertIn("웹 데스크톱에 로그인", j["error"])
        sid = self.login()
        code, j, _ = self.req("GET", "/alm/status", cookie=sid, desktop=False)
        self.assertEqual(j["user"]["name"], "박PM")
        self.assertNotIn("secret", j["user"])
        self.assertEqual(j["current"], "P1")


if __name__ == "__main__":
    unittest.main()
