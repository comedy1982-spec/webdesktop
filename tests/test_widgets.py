"""위젯 (index.html 9-4, 런처의 GET /alm/widgets).
- 런처: ECU ALM 의 알림 · 일정 · 단계 수를 화면이 쓸 만큼만 추려 줌, 로그인한 쿠키만 넘김, 한 부분이 실패해도 나머지는 줌
- 화면(Playwright · Chromium 이 있을 때만): 넣기 · 옮기기 · 빼기와 자리 기억, 메모장과 같은 메모, 로그인 전 · 로그아웃하면 숨김,
  좁은 화면에서는 바로가기 아래에 줄지어
python -m unittest discover -s tests
"""
from __future__ import annotations

import http.client
import json
import sys
import threading
import unittest
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import launcher  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:                                                   # pragma: no cover
    sync_playwright = None

HTML = (HERE / "index.html").read_text(encoding="utf-8")
EVIL = "<img src=x onerror=window.pwned=1>"
USER = {"username": "pm", "name": "박PM", "role": "admin", "role_label": "관리자", "must_change": False}
NOTIFY = {"count": 3, "urgent": 1, "personal": True, "since": 0, "items": [
    {"kind": "due", "sev": "error", "title": "일정 4.1 — 3일 지연", "detail": "SWE.1 분석", "ref": {"type": "plan", "id": "T018"}, "at": None},
    {"kind": "changed", "sev": "info", "title": EVIL, "detail": "x" * 500, "ref": {"type": "item", "id": "SWE1-DIAG-0003"}, "at": 1.0},
    {"kind": "todo", "sev": "bogus", "title": "검토", "detail": "", "ref": {"type": "item", "id": "../../evil"}, "at": None}]}
PLAN = {"today": "2026-12-25", "metrics": {"progress": 41.6, "late": 2}, "load": {"secret": 1}, "tasks": [
    {"id": "T1", "wbs": "1", "name": "묶음", "summary": True, "finish": "2027-01-01", "progress": 0, "status": "in_progress"},
    {"id": "T2", "wbs": "1.2", "name": "뒤", "summary": False, "start": "2026-12-01", "finish": "2027-01-04", "progress": 35.4, "status": "in_progress", "flags": ["late_start"], "milestone": 0, "owner": "pm"},
    {"id": "T3", "wbs": "1.1", "name": "늦음", "summary": False, "start": "2026-12-01", "finish": "2026-12-22", "progress": 60, "status": "in_progress", "flags": ["late", "slip"], "milestone": 0, "owner": ""},
    {"id": "T4", "wbs": "1.3", "name": "끝남", "summary": False, "finish": "2026-12-20", "progress": 100, "status": "done"},
    {"id": "T5", "wbs": "1.4", "name": "날짜 없음", "summary": False, "finish": "", "progress": 0, "status": "not_started"}]}
STATE = {"items_at": "boot|P1|12.5", "items": [{"id": "SYS2-1", "text": "비밀 본문"}],
         "stages": [{"id": "SYS1", "aspice": "SYS.1", "name": "고객 요구사항"}, {"id": "SYS2", "aspice": "SYS.2", "name": "시스템 요구사항"}],
         "stage_counts": {"SYS1": {"total": 0, "status": {}}, "SYS2": {"total": 18, "status": {"approved": 14, "draft": 4}, "suspect": 2}}}


class FakeAlm(BaseHTTPRequestHandler):
    seen: list = []
    broken: set = set()
    signed_in = True

    def log_message(self, *a):
        pass

    def _reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        FakeAlm.seen.append((self.path, dict(self.headers)))
        path = self.path.split("?")[0]
        ok = FakeAlm.signed_in and "ecualm_sid=ok" in self.headers.get("Cookie", "")
        if path == "/api/auth/state":
            return self._reply(200, {"enabled": True, "setup": False, "can_setup": True, "user": USER if ok else None})
        if not ok:
            return self._reply(401, {"error": "로그인이 필요합니다", "login": True})
        if path in FakeAlm.broken:
            return self._reply(500, {"error": "계산하지 못했습니다"})
        data = {"/api/projects": {"current": "P1", "projects": [{"id": "P1", "name": "BLDC 예제"}]},
                "/api/notify": NOTIFY, "/api/plan": PLAN, "/api/state": STATE}.get(path)
        return self._reply(200 if data else 404, data or {})


class Servers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alm_srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeAlm)
        alm = launcher.AlmManager.__new__(launcher.AlmManager)
        alm.port = cls.alm_srv.server_address[1]
        cls.on = True
        alm.port_open = lambda: cls.on
        alm.status = lambda: {"state": "running", "message": "", "alm_dir": "/x", "url": f"http://localhost:{alm.port}"}
        handler = type("H", (launcher.Handler,), {"alm": alm, "log_message": lambda *a: None})
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(handler, directory=str(HERE)))
        cls.port = cls.srv.server_address[1]
        handler.allowed_origins = {f"http://localhost:{cls.port}"}
        handler.allowed_hosts = {f"localhost:{cls.port}", f"127.0.0.1:{cls.port}"}
        for s in (cls.srv, cls.alm_srv):
            threading.Thread(target=s.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for s in (cls.srv, cls.alm_srv):
            s.shutdown(); s.server_close()

    def setUp(self):
        FakeAlm.seen.clear(); FakeAlm.broken = set(); FakeAlm.signed_in = True
        type(self).on = True
        launcher._WIDGET_SINCE["token"] = ""


class LauncherTest(Servers):
    def get(self, path, cookie="ecualm_sid=ok; other=1", **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", path, headers={"Host": f"localhost:{self.port}", "Cookie": cookie, **headers})
        r = c.getresponse()
        data = json.loads(r.read())
        c.close()
        return r.status, data

    def test_only_what_the_widgets_draw(self):
        code, j = self.get("/alm/widgets?parts=notify,plan,stages,secret")
        self.assertEqual(code, 200)
        self.assertEqual(set(j), {"url", "project", "errors", "notify", "plan", "stages"})
        self.assertEqual(j["project"], {"id": "P1", "name": "BLDC 예제"})
        self.assertEqual([(x["kind"], x["sev"], x["type"], x["id"]) for x in j["notify"]["items"]],
                         [("due", "error", "plan", "T018"), ("changed", "info", "item", "SWE1-DIAG-0003"), ("todo", "info", "item", "")])
        self.assertEqual(len(j["notify"]["items"][1]["detail"]), 120)
        # 묶음 · 끝난 것 · 날짜 없는 것은 빼고 끝나는 날 차례
        self.assertEqual([(t["name"], t["finish"], t["progress"]) for t in j["plan"]["tasks"]], [("늦음", "2026-12-22", 60), ("뒤", "2027-01-04", 35)])
        self.assertEqual((j["plan"]["progress"], j["plan"]["late"], j["plan"]["late_start"], j["plan"]["total"], j["plan"]["today"]), (42, 1, 1, 4, "2026-12-25"))
        self.assertEqual(j["stages"], [{"id": "SYS2", "aspice": "SYS.2", "name": "시스템 요구사항", "total": 18, "approved": 14, "suspect": 2}])
        self.assertNotIn("비밀 본문", json.dumps(j, ensure_ascii=False))
        self.assertEqual({h["Cookie"] for _, h in FakeAlm.seen}, {"ecualm_sid=ok"})     # 다른 쿠키는 넘기지 않음
        # 다음에는 그 뒤에 바뀐 항목만 달라고 함
        self.get("/alm/widgets?parts=stages")
        self.assertEqual(FakeAlm.seen[-1][0], "/api/state?since=boot%7CP1%7C12.5")

    def test_reads_only_asked_parts_and_survives_one_failing(self):
        FakeAlm.broken = {"/api/plan"}
        code, j = self.get("/alm/widgets?parts=notify,plan")
        self.assertEqual((code, j["errors"], "plan" in j, j["notify"]["count"]), (200, {"plan": "계산하지 못했습니다"}, False, 3))
        self.assertEqual([p for p, _ in FakeAlm.seen], ["/api/projects", "/api/notify", "/api/plan"])

    def test_sign_in_off_and_other_sites(self):
        code, j = self.get("/alm/widgets?parts=notify", cookie="")
        self.assertEqual((code, j["login"]), (401, True))
        code, _ = self.get("/alm/widgets?parts=notify", Origin="https://evil.example")
        self.assertEqual(code, 403)
        type(self).on = False
        code, j = self.get("/alm/widgets?parts=notify")
        self.assertEqual((code, j["off"]), (503, True))


class CodeTest(unittest.TestCase):
    def test_text_from_alm_is_never_markup(self):
        a = HTML.index("// ECU ALM 에서 읽은 것 (위젯들이 함께 씀)"); part = HTML[a:HTML.index("10. 바탕화면 · 시작 메뉴 · 시계", a)]
        self.assertEqual([ln.strip() for ln in part.splitlines() if "innerHTML" in ln],
                         ["b.dataset.type = type; b.innerHTML = T.icon;"])          # 아이콘(코드 안의 그림)만


@unittest.skipUnless(sync_playwright, "playwright 가 없음")
class ScreenTest(Servers):
    @classmethod
    def setUpClass(cls):
        try:
            cls.pw = sync_playwright().start()
            cls.browser = cls.pw.chromium.launch()
        except Exception as e:                                        # pragma: no cover - no browser downloaded
            raise unittest.SkipTest(f"chromium 을 띄울 수 없음: {e}")
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.browser.close(); cls.pw.stop()

    def page(self, w=1440, h=900, cookie=True):
        ctx = self.browser.new_context(viewport={"width": w, "height": h})
        self.addCleanup(ctx.close)
        if cookie:
            ctx.add_cookies([{"name": "ecualm_sid", "value": "ok", "url": f"http://localhost:{self.port}"}])
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        self.open(pg, cookie)
        return pg

    def open(self, pg, signed_in=True):
        pg.goto(f"http://localhost:{self.port}/")
        pg.wait_for_function("Auth.mode === '%s'" % ("in" if signed_in else "out"))
        if signed_in:
            pg.wait_for_function("AlmData.data || !AlmData.parts().length")
        pg.wait_for_timeout(250)

    def types(self, pg):
        return pg.evaluate("[...document.querySelectorAll('.widget')].map(x => x.dataset.type)")

    def rect(self, pg, t):
        return pg.evaluate("t => { const r = document.querySelector(`.widget[data-type=${t}]`).getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); }", t)

    def add(self, pg, *types):
        pg.click(".wgtbtn")
        for t in types:
            pg.click(f".wpick .wp[data-type={t}]")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)

    def test_add_move_remove_and_keep(self):
        pg = self.page()
        self.assertEqual(self.types(pg), ["calendar", "notify"])                    # 처음
        self.add(pg, "clock", "memo", "plan", "stages")
        self.assertEqual(self.types(pg), ["calendar", "notify", "clock", "memo", "plan", "stages"])
        rects = [self.rect(pg, t) for t in self.types(pg)]
        for i, a in enumerate(rects):                                                 # 빈자리에 넣어 겹치지 않음
            for b in rects[i + 1:]:
                self.assertTrue(a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (a, b))
        ask = pg.evaluate("(() => { const r = document.getElementById('ask').getBoundingClientRect(); return [r.left, r.right]; })()")
        self.assertTrue(all(r[2] <= ask[0] or r[0] >= ask[1] for r in rects), (rects, ask))
        # 끌어 옮기기: 왼쪽 아래로 → 왼쪽 끝에서 잰 자리로 기억, 다시 열어도 그대로
        r = self.rect(pg, "clock")
        pg.mouse.move(r[0] + 60, r[1] + 16); pg.mouse.down(); pg.mouse.move(400, 500, steps=6); pg.mouse.move(420, 700, steps=6); pg.mouse.up()
        pg.wait_for_timeout(150)
        moved = self.rect(pg, "clock")
        self.assertTrue(abs(moved[0] - 360) <= 4 and abs(moved[1] - 684) <= 4, moved)
        self.assertEqual(pg.evaluate("Widgets.list.find(w => w.type === 'clock').side"), "l")
        # 화살표 키로 한 칸, Delete 로 빼기
        pg.focus(".widget[data-type=clock] .wt"); pg.keyboard.press("ArrowRight"); pg.keyboard.press("ArrowUp")
        now = self.rect(pg, "clock")
        self.assertEqual((now[0] - moved[0], now[1] - moved[1]), (8, -8))
        pg.focus(".widget[data-type=plan] .wt"); pg.keyboard.press("Delete")
        pg.hover(".widget[data-type=calendar]"); pg.click(".widget[data-type=calendar] [aria-label='위젯 빼기']")
        pg.wait_for_timeout(300)
        self.open(pg)
        self.assertEqual(self.types(pg), ["notify", "clock", "memo", "stages"])
        self.assertEqual(self.rect(pg, "clock"), now)
        # 다 빼면 다음에도 비어 있음
        pg.evaluate("Widgets.list.map(w => w.id).forEach(id => Widgets.remove(id))")
        self.open(pg)
        self.assertEqual(self.types(pg), [])

    def test_stays_on_screen_when_the_window_shrinks(self):
        pg = self.page(1900, 1000)
        self.add(pg, "memo")
        pg.evaluate("(() => { const w = Widgets.list.find(x => x.type === 'memo'); Widgets.put(w, 700, 780); })()")
        want = self.rect(pg, "memo")
        pg.set_viewport_size({"width": 1200, "height": 640}); pg.wait_for_timeout(200)
        for t in self.types(pg):
            r = self.rect(pg, t)
            self.assertTrue(r[0] >= 0 and r[1] >= 0 and r[2] <= 1200 and r[3] <= 592, (t, r))
        pg.set_viewport_size({"width": 1900, "height": 1000}); pg.wait_for_timeout(200)
        self.assertEqual(self.rect(pg, "memo"), want)                                 # 커지면 제자리로

    def test_memo_is_the_same_note_as_the_app(self):
        pg = self.page()
        self.add(pg, "memo")
        pg.fill(".widget[data-type=memo] textarea", "금요일 배포"); pg.wait_for_timeout(600)
        self.assertEqual(pg.evaluate("JSON.parse(localStorage['webdesktop.notes'])[0].body"), "금요일 배포")
        pg.hover(".widget[data-type=memo]"); pg.click(".widget[data-type=memo] [aria-label='메모장에서 열기']"); pg.wait_for_timeout(300)
        self.assertEqual(pg.input_value(".memo textarea"), "금요일 배포")
        pg.fill(".memo textarea", "월요일 배포"); pg.wait_for_timeout(600)
        self.assertEqual(pg.input_value(".widget[data-type=memo] textarea"), "월요일 배포")
        # 위젯을 빼도 메모는 남고, 메모를 지우면 위젯이 알림
        pg.evaluate("Notes.remove(Notes.list[0].id)")
        self.assertIn("지운 메모", pg.inner_text(".widget[data-type=memo] .wb"))
        pg.evaluate("Notes.add('남는 메모', 'x'); Widgets.remove(Widgets.list.find(w => w.type === 'memo').id)")
        self.assertEqual(pg.evaluate("Notes.list.length"), 1)

    def test_shows_alm_text_as_text_and_opens_it(self):
        pg = self.page()
        self.add(pg, "plan", "stages")
        pg.wait_for_function("AlmData.data && AlmData.data.stages")
        self.assertIn(EVIL, pg.inner_text(".widget[data-type=notify] .wb"))
        self.assertIsNone(pg.evaluate("window.pwned || null"))
        self.assertIn("3일 지남", pg.inner_text(".widget[data-type=plan] .wb"))
        self.assertIn("14/18", pg.inner_text(".widget[data-type=stages] .wb"))
        self.assertIn("재검토 2건", pg.inner_text(".widget[data-type=stages] .wb"))
        self.assertIn("BLDC 예제", pg.inner_text(".widget[data-type=stages] .wf"))
        sent = pg.evaluate("""() => { const out = []; Bridge.send = (k, m) => out.push([k, m]); WM.openFrame = o => out.push(o.url.replace(/:\\d+/, ''), o.key);
          document.querySelectorAll('.widget[data-type=notify] .r')[1].click(); document.querySelector('.widget[data-type=stages] .r').click(); return out; }""")
        self.assertEqual(sent, [["alm", {"type": "alm.open", "id": "SWE1-DIAG-0003"}], "http://localhost/#stage=SYS2", "alm:stage_SYS2"])

    def test_hidden_until_signed_in_and_cleared_after(self):
        pg = self.page(cookie=False)
        self.assertFalse(pg.is_visible("#widgets"))
        self.assertFalse(any("/api/notify" in p for p, _ in FakeAlm.seen))              # 로그인 전에는 묻지도 않음
        pg.context.add_cookies([{"name": "ecualm_sid", "value": "ok", "url": f"http://localhost:{self.port}"}])
        pg.evaluate("Auth.refresh()"); pg.wait_for_function("AlmData.data")
        self.assertTrue(pg.is_visible(".widget[data-type=notify]"))
        FakeAlm.signed_in = False                                                       # 세션이 끝남: 다음에 읽을 때 잠금 화면으로
        pg.evaluate("AlmData.load()"); pg.wait_for_function("Auth.mode === 'out'")
        self.assertFalse(pg.is_visible("#widgets"))
        self.assertIsNone(pg.evaluate("AlmData.data"))
        self.assertNotIn("일정 4.1", pg.evaluate("document.getElementById('widgets').textContent"))

    def test_reads_again_only_while_someone_is_there(self):
        pg = self.page()
        reads = lambda: sum(p == "/api/notify" for p, _ in FakeAlm.seen)              # noqa: E731
        n = reads()
        pg.evaluate("AlmData.at = Date.now() - 1e6; AlmData.acted = Date.now() - 1e6; AlmData.tick()"); pg.wait_for_timeout(200)
        self.assertEqual(reads(), n)                                                     # 자리를 비움: 로그인을 늘리지 않게 읽지 않음
        pg.evaluate("AlmData.acted = Date.now(); AlmData.tick()"); pg.wait_for_timeout(200)
        self.assertEqual(reads(), n + 1)

    def test_small_window_puts_them_under_the_shortcuts(self):
        for w in (900, 390):
            pg = self.page(w, 844)
            self.add(pg, "clock")
            self.assertTrue(pg.evaluate("document.getElementById('widgets').classList.contains('flow')"))
            tiles = pg.evaluate("document.getElementById('tiles').getBoundingClientRect().bottom")
            for t in self.types(pg):
                r = self.rect(pg, t)
                self.assertTrue(r[1] >= tiles and r[0] >= 0 and r[2] <= w, (w, t, r))
            pg.focus(".widget[data-type=clock] .wt"); pg.keyboard.press("ArrowUp")       # 차례 바꾸기
            self.assertEqual(self.types(pg), ["calendar", "clock", "notify"])
            self.open(pg)
            self.assertEqual(self.types(pg), ["calendar", "clock", "notify"])

    def test_menus(self):
        pg = self.page()
        items = lambda: pg.evaluate("[...document.querySelectorAll('#ctx .mi')].map(b => b.querySelector('.l').textContent + ':' + (b.querySelector('.k')?.textContent || ''))")   # noqa: E731
        pg.mouse.click(300, 800, button="right"); pg.click("#ctx .mi:has-text('위젯 넣기')")
        self.assertEqual(items()[:2], ["시계:넣기", "달력:빼기"])
        pg.click("#ctx .mi:has-text('시계')")
        self.assertIn("clock", self.types(pg))
        r = self.rect(pg, "clock"); pg.mouse.click(r[0] + 40, r[1] + 60, button="right")
        self.assertEqual(items(), ["위젯 빼기:"])
        pg.click("#ctx .mi"); pg.wait_for_timeout(250)
        self.assertNotIn("clock", self.types(pg))
        # [모든 앱] 에는 앱 이름이 보임 (위쪽 단추의 크기가 판 안의 단추에 번지지 않음)
        pg.click(".appsbtn"); pg.wait_for_timeout(200)
        self.assertGreater(pg.evaluate("document.querySelector('.apps .tile').offsetHeight"), 80)

    def test_korean_public_holidays(self):
        """달력 · 시계가 한국 공휴일을 앎: 월력요항과 같은 날, 대체공휴일, 2026년부터 공휴일인 노동절 · 제헌절."""
        ctx = self.browser.new_context(viewport={"width": 1440, "height": 900}, timezone_id="Asia/Seoul", locale="ko-KR")
        self.addCleanup(ctx.close)
        ctx.add_cookies([{"name": "ecualm_sid", "value": "ok", "url": f"http://localhost:{self.port}"}])
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        pg.clock.set_fixed_time("2027-02-09T10:00:00+09:00")                              # 설 연휴 뒤 대체공휴일(화)
        self.open(pg)
        days = lambda y: pg.evaluate("y => [...KRHolidays.of(y)].sort().map(([k, n]) => k.slice(5) + ' ' + n.join('+'))", y)   # noqa: E731
        # 2027년 월력요항(우주항공청, 2026. 6. 29.): 설날은 2월 7일(중국 음력으로는 6일), 토 · 일과 겹친 여섯 날에 대체공휴일
        self.assertEqual(days(2027), [
            "01-01 신정", "02-06 설날 연휴", "02-07 설날", "02-08 설날 연휴", "02-09 대체공휴일(설날)", "03-01 3·1절",
            "05-01 노동절", "05-03 대체공휴일(노동절)", "05-05 어린이날", "05-13 부처님오신날", "06-06 현충일",
            "07-17 제헌절", "07-19 대체공휴일(제헌절)", "08-15 광복절", "08-16 대체공휴일(광복절)",
            "09-14 추석 연휴", "09-15 추석", "09-16 추석 연휴", "10-03 개천절", "10-04 대체공휴일(개천절)",
            "10-09 한글날", "10-11 대체공휴일(한글날)", "12-25 성탄절", "12-27 대체공휴일(성탄절)"])
        y26 = days(2026)
        for d in ("03-02 대체공휴일(3·1절)", "05-01 노동절", "05-25 대체공휴일(부처님오신날)", "06-03 지방선거일", "07-17 제헌절",
                  "08-17 대체공휴일(광복절)", "09-26 추석 연휴", "10-05 대체공휴일(개천절)"):
            self.assertIn(d, y26)
        self.assertFalse([d for d in y26 if d.startswith(("06-08", "09-28"))])              # 현충일(토)과 추석 연휴의 토요일은 대체하지 않음
        y25 = days(2025)
        self.assertIn("05-05 어린이날+부처님오신날", y25); self.assertIn("05-06 대체공휴일", y25)   # 평일에 겹치면 하루만
        self.assertIn("10-08 대체공휴일(추석)", y25); self.assertNotIn("05-07", " ".join(y25))
        self.assertFalse([d for d in y25 if "노동절" in d or "제헌절" in d])                # 2025년까지는 공휴일이 아님
        # 표에 없는 해는 브라우저의 한국 음력으로: 표가 있는 해와 같은 답
        self.assertEqual(pg.evaluate("[2026, 2027, 2028].map(y => { const t = KR_LUNAR[y]; delete KR_LUNAR[y]; const r = KRHolidays.lunar(y).map(d => d.slice(5)).join(); KR_LUNAR[y] = t; return r === t.join(); })"),
                         [True, True, True])
        # 달력: 공휴일은 빨간 날, 이름은 풍선말과 아래 줄에. 일정이 없는 날은 다음 공휴일
        cal = ".widget[data-type=calendar] "
        self.assertEqual(pg.inner_text(cal + ".cn b"), "2027년 2월")
        cls = lambda d: pg.get_attribute(cal + f".cg [data-d='{d}']", "class") or ""     # noqa: E731
        for d in ("2027-02-06", "2027-02-08", "2027-02-09", "2027-03-01"):
            self.assertIn("hol", cls(d).split(), d)
        self.assertNotIn("hol", cls("2027-02-10").split())
        self.assertEqual(pg.evaluate("getComputedStyle(document.querySelector(\".widget .cg [data-d='2027-02-08']\")).color"),
                         pg.evaluate("getComputedStyle(document.querySelector('.widget .cg .sun')).color"))
        self.assertIn("대체공휴일(설날)", pg.get_attribute(cal + ".cg [data-d='2027-02-09']", "aria-label"))
        self.assertIn("대체공휴일(설날)", pg.inner_text(cal + ".cd"))                     # 오늘(고른 날)의 이름
        pg.click(cal + ".cg [data-d='2027-02-10']")
        self.assertIn("다음 공휴일 3월 1일 3·1절 (19일 뒤)", pg.inner_text(cal + ".cd"))
        pg.click(cal + "[aria-label='다음 달']"); pg.click(cal + "[aria-label='다음 달']"); pg.click(cal + "[aria-label='다음 달']")
        self.assertIn("hol", cls("2027-05-03").split())
        # 시계 위젯과 작업 표시줄 시계
        self.add(pg, "clock")
        self.assertIn("대체공휴일(설날)", pg.inner_text(".widget[data-type=clock] .day"))
        self.assertEqual(pg.evaluate("document.querySelector('.widget[data-type=clock] .day').scrollHeight <= document.querySelector('.widget[data-type=clock] .day').clientHeight + 1"), True)
        self.assertEqual(pg.get_attribute("#clock", "title"), "대체공휴일(설날)")


if __name__ == "__main__":
    unittest.main()
