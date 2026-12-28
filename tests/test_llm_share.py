"""ECU ALM 과 함께 쓰는 AI 연결, 그리고 AI 비서가 ECU ALM 에서 찾는 길 (launcher.py).
- /api/llm/shared/*: ECU ALM 이 토큰으로 부르면 런처가 진짜 키를 넣어 LLM 서버로 넘김. 키는 런처 밖으로 나가지 않음
  브라우저가 부른 것(Origin · Sec-Fetch-Site), 토큰이 틀린 것, 함께 쓰기를 끈 것은 받지 않음
- /alm/find: ECU ALM 의 검색(제목 · 본문 · 속성)으로. 예전 ECU ALM 이면 404 (화면이 제목 찾기로 돌아감)
- /alm/status: 프로젝트마다 항목 수 (빈 프로젝트를 가리려고)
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_assistant import launcher, serve  # noqa: E402


class Up(BaseHTTPRequestHandler):
    """LLM 서버와 ECU ALM 을 겸하는 가짜 서버."""
    seen: list = []
    old_alm = False

    def log_message(self, *a):
        pass

    def _do(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"null")
        Up.seen.append((self.command, self.path, {k.lower(): v for k, v in self.headers.items()}, body))
        code, out = 200, {}
        if self.path == "/v1/messages":
            out = {"content": [{"type": "text", "text": "claude"}], "stop_reason": "end_turn"} if self.headers.get("x-api-key") == "sk-real" else {"error": {"message": "bad key"}}
            code = 200 if "content" in out else 401
        elif self.path == "/v1/chat/completions":
            out = {"choices": [{"message": {"content": "inhouse"}, "finish_reason": "stop"}]}
        elif self.path == "/api/projects":
            out = {"current": "default", "projects": [{"id": "default", "name": "ECU_PROJ", "items": 0, "requirements": 0}, {"id": "DADU", "name": "DADU", "items": 2415, "requirements": 900}]}
        elif self.path.startswith("/api/find"):
            code, out = (404, {}) if Up.old_alm else (200, {"q": "x", "items": [{"id": "SWE1-SAFE-0049", "type": "SWE1", "title": "과전류", "status": "draft", "cover": 1, "where": "…"}], "found": 1, "more": False, "total": 2415})
        elif self.path == "/api/ai/status":
            out = {"mode": "llm", "provider": "none", "model": "", "shared": {"by": "desktop", "provider": "anthropic", "model": "claude-x"}}
        elif self.path.startswith("/api/auth/state"):
            out = {"user": {"username": "a"}, "enabled": True}
        b = json.dumps(out).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    do_GET = do_POST = _do


class SharedConnectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.up = serve(Up)
        cls.upport = cls.up.server_address[1]
        alm = launcher.AlmManager.__new__(launcher.AlmManager); alm.port = cls.upport; alm.port_open = lambda: True
        h = type("H", (launcher.Handler,), {}); h.alm, h.aod, h.aic = alm, launcher.AodSite(None), launcher.AicSite(None)
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(h, directory=str(launcher.HERE)))
        cls.port = cls.srv.server_address[1]
        h.allowed_origins, h.allowed_hosts = {f"http://localhost:{cls.port}", f"http://127.0.0.1:{cls.port}"}, {f"localhost:{cls.port}", f"127.0.0.1:{cls.port}"}
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for s in (cls.srv, cls.up):
            s.shutdown(); s.server_close()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.keep = (launcher.CONFIG, launcher._share_token)
        launcher.CONFIG = Path(self.tmp.name) / "launcher.json"; launcher._share_token = ""
        self.addCleanup(lambda: (setattr(launcher, "CONFIG", self.keep[0]), setattr(launcher, "_share_token", self.keep[1])))
        self.cfg(provider="anthropic", base_url=f"http://127.0.0.1:{self.upport}", model="claude-x", api_key="sk-real")
        Up.seen.clear(); Up.old_alm = False

    def cfg(self, **llm):
        c = launcher.load_config(); c["llm"] = llm; launcher.save_config(c)

    def req(self, method, path, headers=None, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": f"127.0.0.1:{self.port}", **({"Content-Type": "application/json"} if body is not None else {}), **(headers or {})}
        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
        r = c.getresponse(); data = r.read(); c.close()
        return r.status, json.loads(data or b"{}")

    def test_ecu_alm_borrows_the_connection_and_never_gets_the_key(self):
        env = launcher.share_env(self.port)
        tok = env["ECUALM_DESKTOP_LLM_TOKEN"]
        self.assertEqual(env["ECUALM_DESKTOP_LLM"], f"http://127.0.0.1:{self.port}/api/llm/shared")
        self.assertRegex(tok, r"^[0-9a-f]{48}$"); self.assertNotIn("sk-real", json.dumps(env))
        self.assertEqual(json.loads(launcher.CONFIG.read_text(encoding="utf-8"))["share_token"], tok)      # 런처를 다시 켜도 같은 토큰
        launcher._share_token = ""; self.assertEqual(launcher.share_token(), tok)
        A = {"Authorization": "Bearer " + tok}
        self.assertEqual(self.req("GET", "/api/llm/shared/info", A), (200, {"configured": True, "provider": "anthropic", "model": "claude-x"}))
        # ECU ALM 이 만든 Claude 요청: 키 자리에 토큰. 런처가 진짜 키로 바꾸고 모델은 연결에 정해 둔 것으로
        code, out = self.req("POST", "/api/llm/shared/v1/messages", {"x-api-key": tok, "anthropic-version": "2023-06-01"}, {"model": "other", "max_tokens": 5, "system": "s", "messages": [{"role": "user", "content": "hi"}], "stream": True})
        self.assertEqual((code, out["content"][0]["text"]), (200, "claude"))
        m, path, hdr, body = Up.seen[-1]
        self.assertEqual((path, hdr["x-api-key"], hdr["anthropic-version"], body["model"], body["system"], "stream" in body), ("/v1/messages", "sk-real", "2023-06-01", "claude-x", "s", False))
        self.assertNotIn(tok, json.dumps([hdr, body]))                                               # 토큰은 LLM 서버로 가지 않음
        self.assertEqual(self.req("POST", "/api/llm/shared/v1/chat/completions", A, {"messages": []})[0], 404)    # 연결의 공급자와 다른 길
        self.assertEqual(self.req("POST", "/api/llm/shared/v1/models", A, {})[0], 404)
        self.assertEqual(self.req("POST", "/api/llm/shared/v1/messages", {**A, "Content-Type": "text/plain"}, None)[0], 400)
        # 사내 서버(OpenAI 호환)
        self.cfg(provider="openai", base_url=f"http://127.0.0.1:{self.upport}/v1", model="qwen", api_key="")
        self.assertEqual(self.req("GET", "/api/llm/shared/info", A)[1], {"configured": True, "provider": "openai_compatible", "model": "qwen"})
        code, out = self.req("POST", "/api/llm/shared/v1/chat/completions", A, {"model": "x", "messages": [{"role": "user", "content": "hi"}]})
        self.assertEqual((code, out["choices"][0]["message"]["content"]), (200, "inhouse"))
        m, path, hdr, body = Up.seen[-1]
        self.assertEqual((path, body["model"], "authorization" in hdr), ("/v1/chat/completions", "qwen", False))

    def test_only_ecu_alm_on_this_computer_with_the_token(self):
        tok = launcher.share_token(); A = {"Authorization": "Bearer " + tok}
        for h in ({}, {"Authorization": "Bearer nope"}, {"x-api-key": ""}, {**A, "Origin": f"http://localhost:{self.port}"}, {**A, "Sec-Fetch-Site": "same-origin"}, {**A, "Host": "evil.example"},
                  {"Cookie": "ecualm_sid=ok", "X-Web-Desktop": "1"}):                                # 로그인한 웹 데스크톱 화면도 이 길은 못 씀
            self.assertEqual(self.req("GET", "/api/llm/shared/info", h)[0], 403, h)
            self.assertEqual(self.req("POST", "/api/llm/shared/v1/messages", h, {"messages": []})[0], 403, h)
        self.assertEqual(Up.seen, [])

    def test_sharing_can_be_switched_off(self):
        tok = launcher.share_token(); A = {"Authorization": "Bearer " + tok}
        self.assertTrue(launcher.llm_status()["share_alm"])                                          # 따로 끄지 않았으면 함께 씀
        r = launcher.llm_set_config({"provider": "anthropic", "base_url": f"http://127.0.0.1:{self.upport}", "model": "claude-x", "share_alm": False})
        self.assertEqual((r["ok"], r["share_alm"], r["has_key"]), (True, False, True))                # 키는 그대로
        self.assertEqual(launcher.share_token(), tok)                                                # 설정을 저장해도 토큰은 남음
        self.assertFalse(self.req("GET", "/api/llm/shared/info", A)[1]["configured"])
        self.assertEqual(self.req("POST", "/api/llm/shared/v1/messages", {"x-api-key": tok}, {"messages": []})[0], 401)
        self.assertEqual(Up.seen, [])
        self.assertFalse(launcher.llm_set_config({"provider": "anthropic", "base_url": f"http://127.0.0.1:{self.upport}", "model": "claude-x"})["share_alm"])   # 말하지 않으면 그대로
        self.assertTrue(launcher.llm_set_config({"provider": "anthropic", "base_url": f"http://127.0.0.1:{self.upport}", "model": "claude-x", "share_alm": True})["share_alm"])
        self.cfg(provider="anthropic", base_url=f"http://127.0.0.1:{self.upport}", model="claude-x", api_key="")
        self.assertFalse(self.req("GET", "/api/llm/shared/info", A)[1]["configured"])                 # 연결 자체가 안 됨

    def desk(self, path):
        return self.req("GET", path, {"Host": f"localhost:{self.port}", "Cookie": "ecualm_sid=ok", "X-Web-Desktop": "1"})

    def test_find_goes_to_ecu_alms_own_search(self):
        code, out = self.desk("/alm/find?q=%EA%B3%BC%EC%A0%84%EB%A5%98%20%20%EB%B3%B4%ED%98%B8&project=DADU")
        self.assertEqual((code, out["items"][0]["id"], out["total"]), (200, "SWE1-SAFE-0049", 2415))
        m, path, hdr, _ = Up.seen[-1]
        self.assertEqual((m, path, hdr.get("x-project"), hdr.get("cookie")), ("GET", "/api/find?q=%EA%B3%BC%EC%A0%84%EB%A5%98+%EB%B3%B4%ED%98%B8&limit=30", "DADU", "ecualm_sid=ok"))
        Up.seen.clear()
        self.assertEqual(self.desk("/alm/find?q=%20&project=DADU"), (200, {"items": [], "found": 0, "more": False}))
        self.assertEqual(self.desk("/alm/find?q=x&project=../x")[0], 400)
        self.assertEqual(self.desk("/aic/alm/find?q=x")[0], 404)                                     # AllInOneCode 화면의 길로는 닿지 못함
        self.assertEqual(Up.seen, [])
        Up.old_alm = True
        self.assertEqual(self.desk("/alm/find?q=x&project=DADU"), (404, {"error": launcher.ALM_OLD}))   # 예전 ECU ALM: 화면이 제목 찾기로 돌아감

    def test_the_desktop_knows_ecu_alm_is_using_its_connection(self):
        self.assertEqual(self.desk("/alm/ai"), (200, {"mode": "llm", "model": "claude-x", "shared": True}))
        self.assertIn('this.almShared ? "ECU ALM 의 AI: 이 연결을 함께 씀"', (launcher.HERE / "index.html").read_text(encoding="utf-8"))

    def test_status_tells_how_many_items_each_project_has(self):
        code, out = self.desk("/alm/status")
        self.assertEqual((code, out["current"]), (200, "default"))
        self.assertEqual(out["projects"], [{"id": "default", "name": "ECU_PROJ", "items": 0}, {"id": "DADU", "name": "DADU", "items": 2415}])


if __name__ == "__main__":
    unittest.main()
