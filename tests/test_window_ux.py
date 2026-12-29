"""창 · 작업 표시줄 · 좁은 화면 (index.html 9-3).
- 창 · 작업 표시줄 · 메뉴가 [화면] 밝기를 따름, 제목 표시줄의 앱 아이콘과 단계 칩
- 우클릭 메뉴 (제목 표시줄 · 고정한 앱 · 바탕), 바둑판 정렬, Alt+` 창 고르기, ? 단축키
- 고정한 앱: 창 수 배지, 여럿이면 창 목록
- 폭 760px 미만: 창은 하나씩 전체 화면, 아래 막대 (홈 · 열린 창 · AI 비서), 카드의 ✕ 로 닫기
브라우저(Playwright · Chromium)가 있을 때만 화면으로 확인하고, 없으면 코드 글자만 확인합니다.
python -m unittest discover -s tests
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
HTML = (HERE / "index.html").read_text(encoding="utf-8")
try:
    from playwright.sync_api import sync_playwright
except ImportError:                                                   # pragma: no cover
    sync_playwright = None


class CodeTest(unittest.TestCase):
    def test_theme_tokens_and_markup(self):
        for sel in (':root {\n    --wd-win: #ffffff', ':root:not([data-theme="light"]) {\n    --wd-win: #23262b', ':root[data-theme="dark"] {\n    --wd-win: #23262b'):
            self.assertIn(sel, HTML)
        for label in ("최소화", "최대화", "닫기"):
            self.assertIn(f'aria-label="{label}"', HTML)                 # title-bar buttons have names
        self.assertIn('<div id="ctx" role="menu"></div>', HTML)
        self.assertIn('<button class="nnav" id="nwins" type="button">', HTML)
        self.assertIn('matchMedia("(max-width: 759px)")', HTML)
        # titles stay text: the window title and the stage chip are set with textContent only
        self.assertIn('go.querySelector(".tl").textContent = w.title;', HTML)
        self.assertNotRegex(HTML, r"innerHTML[^;\n]*w\.title")


@unittest.skipUnless(sync_playwright, "playwright 가 없음")
class ScreenTest(unittest.TestCase):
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

    def page(self, scheme="light", w=1440, h=900):
        ctx = self.browser.new_context(viewport={"width": w, "height": h}, color_scheme=scheme)
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        pg.goto((HERE / "index.html").as_uri())
        pg.wait_for_timeout(300)
        pg.evaluate("document.getElementById('lock').hidden = true")
        pg.evaluate("""WM.open('memo'); WM.open('calc'); const p = WM.open('alm');
                       WM.setTitle(p, 'DADU · 시스템 요구사항', AIO_STAGES.color('SYS2')); WM.open('memo');""")
        pg.wait_for_timeout(400)
        return pg

    def items(self, pg):
        return pg.evaluate("[...document.querySelectorAll('#ctx .mi')].map(b => b.querySelector('.l').textContent + (b.disabled ? ' (x)' : ''))")

    def test_light_and_dark_chrome(self):
        bg = {}
        for scheme in ("light", "dark"):
            pg = self.page(scheme)
            bg[scheme] = pg.evaluate("[getComputedStyle(document.querySelector('.win.active .titlebar')).backgroundColor, getComputedStyle(document.getElementById('taskbar')).backgroundColor]")
            alm = pg.evaluate("[...WM.wins.values()].find(w => w.app === 'alm').el")
            self.assertTrue(alm)
            chip = pg.evaluate("[...WM.wins.values()].find(w => w.app === 'alm').el.querySelector('.chip')")
            self.assertTrue(chip)
            self.assertEqual(pg.evaluate("[...WM.wins.values()].find(w => w.app === 'alm').el.querySelector('.chip').textContent"), "SYS.2")
            self.assertEqual(pg.evaluate("document.querySelectorAll('.win .titlebar .ico').length"), 4)
            pg.evaluate("WM.setTitle([...WM.wins.values()].find(w => w.app === 'alm').pid, '', '')")
            self.assertTrue(pg.evaluate("[...WM.wins.values()].find(w => w.app === 'alm').el.querySelector('.chip').hidden"))
        self.assertEqual(bg["light"][0], "rgb(255, 255, 255)")
        self.assertEqual(bg["dark"][0], "rgb(38, 41, 46)")
        self.assertNotEqual(bg["light"][1], bg["dark"][1])

    def test_menus_tiling_switcher_and_keys(self):
        pg = self.page()
        box = pg.query_selector(".win.active .titlebar").bounding_box()
        pg.mouse.click(box["x"] + 150, box["y"] + 20, button="right")
        self.assertEqual(self.items(pg), ["최소화", "최대화", "왼쪽 절반에 붙이기", "오른쪽 절반에 붙이기", "화면 나누기…", "AI 비서에게 공유", "작업 표시줄에 고정", "메모장 창 모두 닫기 (2)", "닫기"])
        pg.keyboard.press("ArrowDown"); pg.keyboard.press("ArrowDown"); pg.keyboard.press("Enter")       # 왼쪽 절반에 붙이기
        pg.wait_for_timeout(300)
        self.assertTrue(pg.evaluate("document.querySelector('.win.active').classList.contains('snap-l')"))
        pg.keyboard.press("Escape")                                    # the half-screen picker
        pg.evaluate("Pins.add('memo')")
        pg.click(".pin[data-app=memo]")
        self.assertEqual(self.items(pg), ["메모장", "메모장", "새 창", "창 모두 닫기 (2)", "작업 표시줄에서 빼기"])
        self.assertEqual(pg.evaluate("document.querySelector('.pin[data-app=memo] .n').textContent"), "2")
        pg.keyboard.press("Escape")
        pg.evaluate("Arrange.tile()"); pg.wait_for_timeout(400)
        rects = pg.evaluate("[...WM.wins.values()].map(w => { const r = w.el.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })")
        for i, a in enumerate(rects):                                   # tiled: no two windows overlap
            for b in rects[i + 1:]:
                self.assertTrue(a[2] <= b[0] + 1 or b[2] <= a[0] + 1 or a[3] <= b[1] + 1 or b[3] <= a[1] + 1, (a, b))
        pg.mouse.click(5, 5)                                            # focus off the text fields (this lands on a tiled window)
        order = pg.evaluate("byRecent().map(w => w.pid)")
        pg.keyboard.down("Alt"); pg.keyboard.press("Backquote"); pg.keyboard.press("Backquote")
        self.assertTrue(pg.evaluate("Switcher.isOpen()"))
        pg.keyboard.up("Alt"); pg.wait_for_timeout(200)
        self.assertFalse(pg.evaluate("Switcher.isOpen()"))
        self.assertEqual(pg.evaluate("topWin().pid"), order[2])          # two steps back in recent order
        pg.keyboard.press("?")
        self.assertTrue(pg.evaluate("Keys.isOpen()"))
        pg.keyboard.press("Escape")
        self.assertFalse(pg.evaluate("Keys.isOpen()"))
        pg.keyboard.press("Control+Alt+d"); pg.wait_for_timeout(400)
        self.assertEqual(pg.evaluate("[...WM.wins.values()].filter(isShown).length"), 0)
        pg.mouse.click(1400, 20, button="right")                        # the desktop itself
        self.assertEqual(self.items(pg)[:4], ["화면 나누기…", "창 바둑판 정렬 (x)", "창 계단식 정렬 (x)", "모든 창 최소화 (x)"])   # nothing shown to arrange

    def test_the_start_menu_stays_on_the_screen(self):
        pg = self.page(h=760)
        pg.click("#start"); pg.wait_for_timeout(300)
        first, last = "#menu button:first-child", "#menu button:last-child"
        box = pg.evaluate("(() => { const m = document.getElementById('menu').getBoundingClientRect(); return [m.top, m.bottom, innerHeight]; })()")
        self.assertTrue(0 <= box[0] and box[1] <= box[2], box)
        shown = lambda sel: pg.evaluate("s => { const e = document.querySelector(s), r = e.getBoundingClientRect(); return e.contains(document.elementFromPoint(r.left + 20, r.top + r.height / 2)); }", sel)   # noqa: E731
        self.assertTrue(shown(first))
        pg.eval_on_selector(last, "e => e.scrollIntoView()")
        self.assertTrue(shown(last))

    def test_narrow_screen(self):
        pg = self.page(w=390, h=844)
        self.assertTrue(pg.evaluate("document.body.classList.contains('narrow')"))
        shown = "[...document.querySelectorAll('.win')].filter(x => getComputedStyle(x).display !== 'none')"
        self.assertEqual(pg.evaluate(shown + ".length"), 1)
        self.assertEqual(pg.evaluate("(() => { const r = document.querySelector('.win.active').getBoundingClientRect(); return [r.left, r.top, r.width]; })()"), [0, 0, 390])
        self.assertEqual(pg.evaluate("document.querySelector('#nwins .n').textContent"), "4")
        pg.click("#nwins")
        self.assertEqual(pg.evaluate("document.querySelectorAll('#switcher .card').length"), 4)
        pg.click("#switcher .card .x"); pg.wait_for_timeout(200)
        self.assertEqual(pg.evaluate("WM.wins.size"), 3)
        pg.click("#switcher .card .go")
        self.assertFalse(pg.evaluate("Switcher.isOpen()"))
        pg.click("#nhome"); pg.wait_for_timeout(400)
        self.assertEqual(pg.evaluate(shown + ".length"), 0)
        pg.set_viewport_size({"width": 1440, "height": 900}); pg.wait_for_timeout(200)
        self.assertFalse(pg.evaluate("document.body.classList.contains('narrow')"))
        self.assertTrue(pg.evaluate("getComputedStyle(document.getElementById('nwins')).display === 'none'"))


if __name__ == "__main__":
    unittest.main()
