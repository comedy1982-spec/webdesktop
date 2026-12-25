"""창 열기 · 닫기 · 최소화 · 최대화의 움직임 (index.html 의 Motion).
- 눈에 보일 만큼 움직이고, 끝나면 제자리 · 제 크기 (닫은 창은 남지 않음)
- 최소화 · 되돌리기는 작업 표시줄의 그 창 단추로 들어가고 나옴
- 움직이는 중에 다시 누르면 지금 자리에서 이어 감, 사라지는 창은 입력을 받지 않음, 창 안 화면(iframe)은 다시 읽지 않음
- '애니메이션 줄이기' 설정이면 자리는 그대로 두고 흐려지기만, 가려진 탭에서는 바로 바뀜
브라우저(Playwright · Chromium)가 있을 때만 확인합니다.
python -m unittest discover -s tests
"""
from __future__ import annotations

import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
try:
    from playwright.sync_api import sync_playwright
except ImportError:                                                   # pragma: no cover
    sync_playwright = None

# 움직임을 멈춰 두고 정해진 순간의 모습을 봄 (컴퓨터가 느려도 결과가 같게)
HELP = """
window.last = () => [...WM.wins.values()].pop();
window.box = el => { const r = el.getBoundingClientRect(); return { l: r.left, t: r.top, w: r.width, h: r.height, cx: r.left + r.width / 2, cy: r.top + r.height / 2, o: +getComputedStyle(el).opacity }; };
window.at = (el, ms) => { el._mo.a.pause(); clearTimeout(el._mo.t); el._mo.a.currentTime = ms; return box(el); };
window.finish = el => el._mo && el._mo.a.finish();
"""


@unittest.skipUnless(sync_playwright, "playwright 가 없음")
class MotionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.pw = sync_playwright().start()
            cls.browser = cls.pw.chromium.launch()
        except Exception as e:                                        # pragma: no cover - no browser downloaded
            raise unittest.SkipTest(f"chromium 을 띄울 수 없음: {e}")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close(); cls.pw.stop()

    def page(self, w=1440, h=900, reduce=False):
        ctx = self.browser.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce" if reduce else "no-preference")
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        pg.goto((HERE / "index.html").as_uri())
        pg.wait_for_timeout(300)
        pg.evaluate("document.getElementById('lock').hidden = true")
        pg.evaluate("() => {" + HELP + "}")
        return pg

    def opened(self, pg, app="memo"):
        pg.evaluate("a => { WM.open(a); finish(last().el); }", app)
        pg.wait_for_function("!last().el._mo")
        return pg.evaluate("box(last().el)")

    def test_open_grows_and_close_shrinks(self):
        pg = self.page()
        a, b, c = pg.evaluate("(() => { WM.open('memo'); const el = last().el; return [at(el, 0), at(el, 70), at(el, Motion.OPEN - 1)]; })()")
        self.assertEqual(a["o"], 0)
        self.assertGreater(c["w"] - a["w"], 40)                        # far enough to see
        self.assertTrue(a["w"] < b["w"] < c["w"] and a["o"] < b["o"] < .8, (a, b, c))
        pg.evaluate("finish(last().el)"); pg.wait_for_function("!last().el._mo")
        rest = pg.evaluate("box(last().el)")
        self.assertEqual(rest["o"], 1)
        self.assertEqual(rest["w"], pg.evaluate("last().el.offsetWidth"))
        self.assertEqual(pg.evaluate("last().el.style.transform"), "")
        a, b, n, tasks = pg.evaluate("""(() => { const w = last(); window.gone = w.el; WM.close(w.pid);
            return [at(gone, 0), at(gone, 120), WM.wins.size, document.querySelectorAll('.task').length]; })()""")
        self.assertEqual((n, tasks), (0, 0))                           # the state changes at once, only the picture follows
        self.assertEqual((a["w"], a["o"]), (rest["w"], 1))
        self.assertTrue(b["w"] < a["w"] and 0 < b["o"] < 1, b)
        pg.evaluate("finish(gone)"); pg.wait_for_function("!gone.isConnected")

    def test_minimize_goes_to_its_taskbar_button(self):
        for vertical in (False, True):
            with self.subTest(vertical=vertical):
                pg = self.page()
                self.opened(pg, "calc"); rest = self.opened(pg)
                if vertical:
                    pg.evaluate("View.set({ vertical: true })")
                    rest = pg.evaluate("box(last().el)")
                btn = pg.evaluate("box(last().task)")
                end = pg.evaluate("(() => { WM.minimize(last().pid); return at(last().el, Motion.BAR - .01); })()")
                self.assertLess(abs(end["cx"] - btn["cx"]), 3)
                self.assertLess(abs(end["cy"] - btn["cy"]), 3)
                self.assertLess(end["w"], rest["w"] / 2)
                pg.evaluate("finish(last().el)"); pg.wait_for_function("last().el.classList.contains('hidden')")
                self.assertFalse(pg.evaluate("last().el.inert"))
                start = pg.evaluate("(() => { WM.focus(last().pid); return at(last().el, 0); })()")
                self.assertLess(abs(start["cx"] - btn["cx"]), 3)
                pg.evaluate("finish(last().el)"); pg.wait_for_function("!last().el._mo")
                self.assertEqual(pg.evaluate("box(last().el)"), rest)

    def test_pressed_again_while_moving_goes_on_from_there(self):
        pg = self.page()
        rest = self.opened(pg)
        mid, back = pg.evaluate("(() => { const w = last(); WM.minimize(w.pid); const m = at(w.el, 150); WM.focus(w.pid); return [m, at(w.el, 0)]; })()")
        for k in ("l", "t", "w", "o"):
            self.assertAlmostEqual(mid[k], back[k], delta=1, msg=k)
        self.assertFalse(pg.evaluate("last().el.inert || last().el._min"))
        mid, back = pg.evaluate("(() => { const w = last(); finish(w.el); Motion.stop(w.el); Snap.toggle(w.pid, 'max'); const m = at(w.el, 80); Snap.toggle(w.pid, 'max'); return [m, at(w.el, 0)]; })()")
        for k in ("l", "t", "w", "h"):
            self.assertAlmostEqual(mid[k], back[k], delta=1, msg=k)
        pg.evaluate("finish(last().el)"); pg.wait_for_function("!last().el._mo")
        self.assertEqual(pg.evaluate("box(last().el)"), rest)
        # opened and closed at once, many times: nothing is left behind
        pg.evaluate("for (let i = 0; i < 8; i++) { const p = WM.open('memo'); if (i % 2) WM.minimize(p); WM.close(p); WM.close(p); }")
        pg.wait_for_function("document.querySelectorAll('.win').length === 1")
        self.assertEqual(pg.evaluate("[WM.wins.size, document.querySelectorAll('.task').length]"), [1, 1])

    def test_leaving_window_takes_no_input(self):
        pg = self.page()
        self.opened(pg)
        pg.click(".win.active textarea")
        self.assertFalse(pg.evaluate("""(() => { window.gone = last().el; window.ta = gone.querySelector('textarea'); window.was = ta.value;
            WM.close(last().pid); at(gone, 60); return gone.contains(document.activeElement); })()"""))
        pg.keyboard.type("abc")
        self.assertTrue(pg.evaluate("gone.isConnected && gone.inert && ta.value === was && !gone.contains(document.activeElement)"))
        c = pg.evaluate("box(gone)")
        self.assertFalse(pg.evaluate("([x, y]) => gone.contains(document.elementFromPoint(x, y))", [c["cx"], c["cy"]]))

    def test_frame_inside_is_not_loaded_again(self):
        pg = self.page()
        pg.evaluate("WM.openFrame({ key: 'k', title: '항목', url: 'data:text/html,<input id=i>' })")
        pg.wait_for_function("!last().el._mo")
        fr = pg.wait_for_selector(".win iframe").content_frame()
        fr.fill("#i", "쓰던 글")
        fr.evaluate("window.same = 1")
        for act in ("WM.minimize(last().pid)", "WM.focus(last().pid)", "Snap.toggle(last().pid, 'max')", "Snap.toggle(last().pid, 'max')"):
            pg.evaluate(act); pg.wait_for_function("!last().el._mo")
        self.assertEqual(fr.evaluate("[window.same, document.getElementById('i').value]"), [1, "쓰던 글"])

    def test_reduced_motion_only_fades(self):
        pg = self.page(reduce=True)
        a, b = pg.evaluate("(() => { WM.open('memo'); const el = last().el; return [at(el, 0), at(el, 60)]; })()")
        self.assertEqual([a[k] for k in "ltwh"], [b[k] for k in "ltwh"])
        self.assertTrue(a["o"] == 0 and 0 < b["o"] < 1)
        pg.evaluate("finish(last().el)"); pg.wait_for_function("!last().el._mo")
        self.assertFalse(pg.evaluate("Snap.toggle(last().pid, 'max'), !!last().el._mo"))
        pg.wait_for_function("last().el.offsetWidth === 1440")
        c = pg.evaluate("(() => { const el = window.gone = last().el; WM.close(last().pid); return at(el, 60); })()")
        self.assertEqual(c["w"], 1440)
        pg.evaluate("finish(gone)"); pg.wait_for_function("!gone.isConnected")

    def test_hidden_tab_changes_at_once(self):
        pg = self.page()
        self.opened(pg)
        pg.evaluate("Object.defineProperty(document, 'hidden', { get: () => true, configurable: true })")
        self.assertEqual(pg.evaluate("WM.minimize(last().pid), [last().el.classList.contains('hidden'), !!last().el._mo, !!last().el._min]"), [True, False, False])
        self.assertEqual(pg.evaluate("WM.close(last().pid), document.querySelectorAll('.win').length"), 0)

    def test_phone_layout(self):
        pg = self.page(390, 844)
        self.opened(pg, "calc"); self.opened(pg)
        shown = "[...document.querySelectorAll('.win')].filter(x => getComputedStyle(x).display !== 'none').length"
        o, n = pg.evaluate("(() => { document.getElementById('nhome').click(); return [at(last().el, 200).o, " + shown + "]; })()")
        self.assertTrue(0 < o < 1)                                      # the one on the screen fades out; the ones behind it stay hidden
        self.assertEqual(n, 1)
        pg.evaluate("finish(last().el)"); pg.wait_for_function(shown + " === 0")


if __name__ == "__main__":
    unittest.main()
