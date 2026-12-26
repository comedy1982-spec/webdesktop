"""화면 나누기 (index.html 9-3 의 Layout, 9-2 의 Snap.cell).
- 칸 수(자주 쓰는 배치 · 표)를 고르면 열린 창이 최근에 쓴 차례로 칸에 채워지고, [나누기]로 겹치지 않게 바탕을 꽉 채움
- 앱을 고른 칸은 새로 열고, 칸에 없는 창은 최소화, 같은 창은 한 칸에만 (고르면 두 칸을 바꿈)
- 최대화했다가 되돌리면 그 칸으로, 끌어 떼면 원래 크기로, 최소화해 둔 창도 크기를 잃지 않음
- 브라우저 크기 · 세로 작업 표시줄이 바뀌어도 칸에 맞고, 좁은 화면(폭 760px 미만)에는 없음
브라우저(Playwright · Chromium)가 있을 때만 화면으로 확인하고, 없으면 코드 글자만 확인합니다.
python -m unittest discover -s tests
"""
from __future__ import annotations

import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
HTML = (HERE / "index.html").read_text(encoding="utf-8")
try:
    from playwright.sync_api import sync_playwright
except ImportError:                                                   # pragma: no cover
    sync_playwright = None

HELP = """
window.box = w => { const r = w.el.getBoundingClientRect(), d = desktopEl.getBoundingClientRect();
  return [(r.left - d.left) / d.width, (r.top - d.top) / d.height, r.width / d.width, r.height / d.height].map(x => Math.round(x * 1000) / 1000); };
window.byPid = p => WM.wins.get(p);
window.still = () => [...document.querySelectorAll('.win')].every(x => !x._mo);
"""


class CodeTest(unittest.TestCase):
    def test_markup(self):
        self.assertIn('<div id="layoutpick" role="dialog" aria-label="화면 나누기"></div>', HTML)
        self.assertIn('<button id="layout" type="button" aria-label="화면 나누기"', HTML)
        self.assertIn('KEY: "webdesktop.layout", R: 2, C: 4, PRE: [[1, 1], [1, 2], [1, 4], [2, 2]]', HTML)
        # window titles come from the tools: they are only ever set as text
        self.assertIn("list.forEach(o => g.append(new Option(o.n, o.v)));", HTML)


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

    def page(self, apps=("memo", "calc", "sheet"), w=1440, h=900, saved=None):
        ctx = self.browser.new_context(viewport={"width": w, "height": h})
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        if saved is not None:
            pg.add_init_script("localStorage.setItem('webdesktop.layout', %r)" % saved)
        pg.goto((HERE / "index.html").as_uri())
        pg.wait_for_timeout(200)
        pg.evaluate("document.getElementById('lock').hidden = true")
        pg.evaluate("() => {" + HELP + "}")
        pg.evaluate("a => a.forEach(x => WM.open(x))", list(apps))
        self.still(pg)
        return pg

    def still(self, pg):
        pg.wait_for_function("still()")

    def picks(self, pg):
        return pg.evaluate("[...document.querySelectorAll('#layoutpick .cells select')].map(s => s.selectedOptions[0].textContent)")

    def split(self, pg, r, c):
        pg.evaluate("([r, c]) => { Layout.open(); Layout.size(r, c); }", [r, c])
        pg.click("#layoutpick .main")
        self.still(pg)

    def test_two_by_two_fills_itself_and_opens_the_rest(self):
        pg = self.page(("memo", "calc"))
        pg.click("#layout")
        self.assertEqual(pg.evaluate("document.querySelector('#layoutpick .size').textContent"), "2 × 2 · 4칸")
        self.assertEqual(pg.evaluate("document.activeElement.title"), "2행 2열")
        self.assertEqual(self.picks(pg), ["계산기", "메모장", "ECU ALM", "AllInOneDesign"])      # last used first, then the pinned apps
        self.assertEqual(pg.evaluate("document.querySelector('#layoutpick .rest').textContent"), "새로 여는 앱: ECU ALM, AllInOneDesign")
        pg.select_option("#layoutpick .cell:nth-child(3) select", "a:sheet")
        pg.select_option("#layoutpick .cell:nth-child(4) select", "")
        pg.click("#layoutpick .main"); self.still(pg)
        self.assertFalse(pg.evaluate("Layout.isOpen()"))
        self.assertEqual(pg.evaluate("[...WM.wins.values()].map(w => [w.app, ...box(w)])"),
                         [["memo", .5, 0, .5, .5], ["calc", 0, 0, .5, .5], ["sheet", 0, .5, .5, .5]])
        self.assertEqual(pg.evaluate("topWin().app"), "calc")
        # next time: the same size, and each app back in its cell even when used in another order
        pg.evaluate("Arrange.cascade()"); self.still(pg)
        pg.keyboard.press("Alt+Backslash")
        self.assertEqual(self.picks(pg)[:3], ["계산기", "메모장", "엑셀"])
        pg.keyboard.press("Escape")
        self.assertFalse(pg.evaluate("Layout.isOpen()"))

    def test_every_size_tiles_the_desktop(self):
        pg = self.page(["memo"] * 8, w=1100, h=700)
        for r in (1, 2):
            for c in (1, 2, 3, 4):
                with self.subTest(size=(r, c)):
                    self.split(pg, r, c)
                    got = pg.evaluate("[...WM.wins.values()].filter(isShown).map(box)")
                    want = [[round(x / c, 3), y / r, round(1 / c, 3), 1 / r] for y in range(r) for x in range(c)]
                    self.assertEqual(len(got), r * c)                    # the ones without a cell are minimized
                    for a, b in zip(sorted(got, key=lambda g: (g[1], g[0])), want):
                        for p, q in zip(a, b):
                            self.assertAlmostEqual(p, q, delta=.002)

    def test_table_preview_keys_and_cancel(self):
        pg = self.page()
        pg.click("#layout")
        pg.hover("#layoutpick .tbl button[data-r='2'][data-c='3']")
        self.assertEqual(pg.evaluate("[document.querySelector('#layoutpick .size').textContent, document.querySelectorAll('#layoutpick .tbl .pv').length, Layout.c]"), ["2 × 3 · 6칸 (미리 보기)", 6, 2])
        pg.hover("#layoutpick h2")
        self.assertEqual(pg.evaluate("document.querySelectorAll('#layoutpick .tbl .on').length"), 4)
        pg.focus("#layoutpick .tbl button")
        pg.keyboard.press("ArrowRight"); pg.keyboard.press("ArrowRight"); pg.keyboard.press("Enter")
        self.assertEqual(pg.evaluate("[Layout.r, Layout.c]"), [1, 3])
        self.assertEqual(self.picks(pg), ["엑셀", "계산기", "메모장"])
        # one window in one cell: picking it elsewhere swaps the two cells
        pg.select_option("#layoutpick .cell:nth-child(1) select", label="메모장")
        self.assertEqual(self.picks(pg), ["메모장", "계산기", "엑셀"])
        pg.select_option("#layoutpick .cell:nth-child(2) select", "")
        self.assertEqual(pg.evaluate("document.querySelector('#layoutpick .rest').textContent"), "칸에 없는 창 1개는 최소화합니다")
        before = pg.evaluate("[...WM.wins.values()].map(box)")
        pg.click("#layoutpick .no")
        self.assertEqual(pg.evaluate("[...WM.wins.values()].map(box)"), before)
        self.assertEqual(pg.evaluate("[document.activeElement.id, localStorage.getItem('webdesktop.layout')]"), ["layout", None])
        pg.click("#layout"); pg.mouse.click(5, 5)                       # a press outside closes it too
        self.assertFalse(pg.evaluate("Layout.isOpen()"))
        # nothing chosen: nothing to do
        pg.evaluate("Layout.open(); Layout.vals = Layout.vals.map(() => ''); Layout.paint()")
        self.assertTrue(pg.evaluate("document.querySelector('#layoutpick .main').disabled"))

    def test_maximize_returns_to_the_cell_and_dragging_frees_it(self):
        pg = self.page()
        rest = pg.evaluate("(() => { const e = topWin().el; return [e.offsetWidth, e.offsetHeight]; })()")
        self.split(pg, 2, 2)
        pid = pg.evaluate("topWin().pid")
        for w, want in ((None, [0, 0, 1, 1]), (None, [0, 0, .5, .5])):
            pg.dblclick(".win.active .titlebar .t"); self.still(pg)
            self.assertEqual(pg.evaluate("p => box(byPid(p))", pid), want)
        pg.evaluate("p => WM.minimize(p)", pid); self.still(pg)
        pg.evaluate("p => WM.focus(p)", pid); self.still(pg)
        self.assertEqual(pg.evaluate("p => box(byPid(p))", pid), [0, 0, .5, .5])
        b = pg.query_selector(".win.active .titlebar .t").bounding_box()
        pg.mouse.move(b["x"] + 60, b["y"] + 8); pg.mouse.down(); pg.mouse.move(500, 300, steps=5); pg.mouse.up()
        self.assertEqual(pg.evaluate("p => { const e = byPid(p).el; return [e.offsetWidth, e.offsetHeight, Snap.sideOf(e)]; }", pid), [*rest, ""])
        # two side by side are the same as the half-screen snap, and Alt+[ lets go of it
        self.split(pg, 1, 2)
        self.assertEqual(pg.evaluate("Snap.sideOf(topWin().el)"), "l")
        pg.keyboard.press("Alt+BracketLeft"); self.still(pg)
        self.assertEqual(pg.evaluate("Snap.sideOf(topWin().el)"), "")

    def test_minimized_window_keeps_its_own_size(self):
        pg = self.page(("memo", "calc"))
        size = "[...WM.wins.values()].map(w => [w.el.offsetWidth, w.el.offsetHeight])"
        rest = pg.evaluate(size)
        pg.evaluate("Arrange.minimizeAll()"); pg.wait_for_function("[...WM.wins.values()].every(w => w.el.classList.contains('hidden'))")
        self.split(pg, 1, 2)
        self.assertEqual(pg.evaluate("[...WM.wins.values()].filter(isShown).length"), 2)
        pg.evaluate("[...WM.wins.keys()].forEach(p => Snap.set(p, ''))"); self.still(pg)
        self.assertEqual(pg.evaluate(size), rest)

    def test_menus_and_screen_changes(self):
        pg = self.page()
        self.split(pg, 2, 2)
        pg.evaluate("View.set({ vertical: true })")
        pg.set_viewport_size({"width": 1000, "height": 640})
        self.assertEqual(pg.evaluate("box(topWin())"), [0, 0, .5, .5])
        pg.click(".win.active .titlebar .t", button="right")
        labels = pg.evaluate("[...document.querySelectorAll('#ctx .mi .l')].map(x => x.textContent)")
        self.assertIn("칸에서 떼기", labels)
        pg.click("#ctx .mi:has-text('화면 나누기')")
        r = pg.evaluate("(() => { const r = Layout.el.getBoundingClientRect(); return [r.left >= 230, r.right <= innerWidth, r.top >= 0, r.bottom <= innerHeight]; })()")
        self.assertEqual(r, [True] * 4)
        pg.set_viewport_size({"width": 500, "height": 800}); pg.wait_for_timeout(200)
        self.assertFalse(pg.evaluate("Layout.isOpen()"))
        self.assertEqual(pg.evaluate("box(topWin())"), [0, 0, 1, 1])     # one window at a time there
        pg.keyboard.press("Alt+Backslash")
        self.assertFalse(pg.evaluate("Layout.isOpen()"))
        pg.set_viewport_size({"width": 1440, "height": 900}); pg.wait_for_timeout(200)
        self.assertEqual(pg.evaluate("box(topWin())"), [0, 0, .5, .5])

    def test_broken_saved_value_and_lock(self):
        pg = self.page(("memo",), saved='{"r": 9, "c": "x", "k": {"2x2": ["constructor", 5, "gone", "calc"]}}')
        pg.evaluate("Layout.open()")
        self.assertEqual(self.picks(pg), ["메모장", "ECU ALM", "AllInOneDesign", "계산기"])
        pg.evaluate("Layout.close(); document.getElementById('lock').hidden = false")
        pg.keyboard.press("Alt+Backslash")
        self.assertFalse(pg.evaluate("Layout.isOpen()"))

    def test_tool_title_is_text_and_frame_is_not_loaded_again(self):
        pg = self.page(())
        pg.evaluate("WM.openFrame({ key: 'k', title: '<img src=x onerror=alert(1)>', url: 'data:text/html,<input id=i>' })"); self.still(pg)
        fr = pg.wait_for_selector(".win iframe").content_frame()
        fr.fill("#i", "쓰던 글")
        pg.evaluate("Layout.open(); Layout.size(1, 4)")
        self.assertEqual(self.picks(pg)[0], "창 · <img src=x onerror=alert(1)>")
        pg.evaluate("Layout.vals = [Layout.vals[0], 'a:memo', '', '']; Layout.go()"); self.still(pg)
        self.assertEqual(fr.evaluate("document.getElementById('i').value"), "쓰던 글")
        self.assertEqual(pg.evaluate("JSON.parse(localStorage.getItem('webdesktop.layout')).k['1x4']"), ["", "memo", "", ""])


if __name__ == "__main__":
    unittest.main()
