"""AI 연결 확인과 화면 색 (index.html 의 AiState, 런처의 POST /api/llm/check · GET /alm/ai).
- 런처: 짧은 말을 정말 보내 봄, 같은 설정이면 잠시 앞의 답을 씀, 설정이 바뀌면 바로 다시, 화면에서 온 요청만
- 화면(Playwright · Chromium 이 있을 때만): 켜자마자 확인 → 색 · 단추 · 안내, 실패한 뒤 다시 확인, 실제 요청의 성패를 따라감
python -m unittest discover -s tests
"""
from __future__ import annotations

import http.client
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_widgets as W  # noqa: E402

launcher = W.launcher
SET = {"provider": "anthropic", "base_url": "http://llm", "model": "m1", "api_key": "k", "key_source": "file"}


class CheckTest(unittest.TestCase):
    def test_asks_for_real_and_remembers_for_a_while(self):
        c, sent, answer = launcher.LlmCheck(), [], {"ok": True, "text": "연결됨"}
        now = [100.0]
        chat = lambda d, timeout: sent.append((d["max_tokens"], timeout)) or answer          # noqa: E731
        with mock.patch.object(launcher, "llm_chat", chat), mock.patch.object(launcher.time, "monotonic", lambda: now[0]):
            with mock.patch.object(launcher, "llm_settings", lambda: dict(SET)):
                self.assertEqual((c.run()["state"], sent), ("ok", [(16, c.TIMEOUT)]))
                c.run(); now[0] += 2; c.run(True)                       # 새로고침 · 연달아 누르기: 다시 보내지 않음
                self.assertEqual(len(sent), 1)
                now[0] += 2; c.run(True)
                self.assertEqual(len(sent), 2)
                now[0] += c.KEEP + 1
                answer = {"ok": False, "error": "LLM 서버 오류 401: invalid x-api-key"}
                self.assertEqual(c.run(), {"ok": False, "state": "fail", "model": "m1", "error": "LLM 서버 오류 401: invalid x-api-key", "ms": 0})
                now[0] += c.KEEP + 1
                answer = {"ok": False, "error": "빈 응답", "empty": True}
                self.assertTrue(c.run()["ok"])                          # 답은 왔는데 글이 없음 (생각하는 모델)
            with mock.patch.object(launcher, "llm_settings", lambda: {**SET, "api_key": "new"}):
                c.run()                                                 # 키를 바꾸면 바로 다시
                self.assertEqual(len(sent), 5)
            with mock.patch.object(launcher, "llm_settings", lambda: {**SET, "api_key": ""}):
                self.assertEqual(c.run()["state"], "setup")             # 설정이 없으면 보내지 않음
                self.assertEqual(len(sent), 5)


class LauncherTest(W.Servers):
    def req(self, method, path, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, body="{}" if method == "POST" else None, headers={"Host": f"localhost:{self.port}", "Content-Type": "application/json", **headers})
        r = c.getresponse(); data = r.read(); c.close()
        return r.status, json.loads(data)

    def test_only_the_desktop_page_may_ask(self):
        with mock.patch.object(launcher.LLM_CHECK, "run", return_value={"ok": True, "state": "ok"}):
            self.assertEqual(self.req("POST", "/api/llm/check", **{"X-Web-Desktop": "1"}), (200, {"ok": True, "state": "ok"}))
            self.assertEqual(self.req("POST", "/api/llm/check")[0], 403)
            self.assertEqual(self.req("POST", "/api/llm/check", **{"X-Web-Desktop": "1", "Origin": "https://evil.example"})[0], 403)

    def test_alm_ai_tells_only_the_mode(self):
        full = json.dumps({"mode": "local", "model": "x", "base_url": "http://secret", "has_key": True}).encode()
        with mock.patch.object(launcher, "alm_call", return_value=(200, full)):
            self.assertEqual(self.req("GET", "/alm/ai"), (200, {"mode": "local", "model": "x"}))
        with mock.patch.object(launcher, "alm_call", side_effect=OSError("off")):
            self.assertEqual(self.req("GET", "/alm/ai"), (200, {"mode": "", "model": ""}))


@unittest.skipUnless(W.sync_playwright, "playwright 가 없음")
class ScreenTest(W.Servers):
    @classmethod
    def setUpClass(cls):
        try:
            cls.pw = W.sync_playwright().start()
            cls.browser = cls.pw.chromium.launch()
        except Exception as e:                                        # pragma: no cover - no browser downloaded
            raise unittest.SkipTest(f"chromium 을 띄울 수 없음: {e}")
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.browser.close(); cls.pw.stop()

    def page(self, checks, configured=True, alm="local", scheme="light", w=1440):
        """checks: /api/llm/check 의 답들 (마지막 답은 되풀이)"""
        ctx = self.browser.new_context(viewport={"width": w, "height": 900}, color_scheme=scheme)
        self.addCleanup(ctx.close)
        ctx.add_cookies([{"name": "ecualm_sid", "value": "ok", "url": f"http://localhost:{self.port}"}])
        pg, errors, left = ctx.new_page(), [], list(checks)
        pg.on("pageerror", lambda e: errors.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        pg.route("**/api/llm/status", lambda r: r.fulfill(json={"provider": "anthropic", "base_url": "http://llm", "model": "m1", "key_source": "file", "has_key": configured, "configured": configured}))
        pg.route("**/api/llm/check", lambda r: r.fulfill(json=left.pop(0) if len(left) > 1 else left[0]))
        pg.route("**/alm/ai", lambda r: r.fulfill(json={"mode": alm, "model": ""}))
        pg.goto(f"http://localhost:{self.port}/")
        return pg

    def wait(self, pg, state):
        pg.wait_for_function("s => document.documentElement.dataset.ai === s", arg=state, timeout=8000)

    bg = staticmethod(lambda pg: pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--home-bg').trim()"))

    def test_color_and_words_follow_the_connection(self):
        good, bad = {"ok": True, "state": "ok", "ms": 800}, {"ok": False, "state": "fail", "error": "LLM 서버 오류 401: <b>invalid</b> x-api-key"}
        pg = self.page([bad, good])
        self.wait(pg, "off")
        self.assertEqual((self.bg(pg), pg.inner_text("#aist")), ("#fbf1e0", "AI 연결 안 됨"))
        self.assertIn("401: <b>invalid</b> x-api-key", pg.inner_text("#home .aioff"))                   # 받은 글은 글로만
        pg.click("#home .aioff button:has-text('다시 확인')")
        self.wait(pg, "ok")
        self.assertEqual((self.bg(pg), pg.inner_text("#aist"), pg.is_visible("#home .aioff")), ("#e9f5f1", "AI 연결됨", False))
        pg.wait_for_function("document.getElementById('aist').title.includes('규칙으로만')")               # ECU ALM 의 AI 는 따로
        self.assertIn("응답 0.8초", pg.get_attribute("#aist", "title"))
        pg.click("#aist")
        pg.wait_for_selector(".aiset .now.on")
        self.assertIn("규칙으로만", pg.inner_text(".aiset .almst"))
        # 밝기를 바꿔도 상태 색이 남음
        pg.evaluate("document.documentElement.dataset.theme = 'dark'")
        self.assertEqual(self.bg(pg), "#10201c")

    def test_dark_and_missing_setup(self):
        pg = self.page([{"ok": True}], configured=False, scheme="dark")
        self.wait(pg, "off")
        self.assertEqual(self.bg(pg), "#241a0d")
        self.assertIn("설정이 아직 없습니다", pg.inner_text("#home .aioff"))
        pg.evaluate("document.documentElement.dataset.theme = 'light'")
        self.assertEqual(self.bg(pg), "#fbf1e0")

    def test_follows_real_use(self):
        pg = self.page([{"ok": True, "ms": 10}, {"ok": False, "error": "한도 초과"}])
        self.wait(pg, "ok")
        reply = [{"ok": False, "error": "한도 초과"}]
        pg.route("**/api/llm/chat", lambda r: r.fulfill(json=reply[0]))
        pg.evaluate("LLM.ask('s', 'p').catch(() => {})")
        self.wait(pg, "off")
        reply[0] = {"ok": True, "text": "네"}
        pg.evaluate("LLM.ask('s', 'p')")
        self.wait(pg, "ok")


if __name__ == "__main__":
    unittest.main()
