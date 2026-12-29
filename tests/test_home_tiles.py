"""첫 화면의 바로가기 (index.html 'Home').
- 그림 아이콘: SW DFMEA · DiagStudio · 안전 분석 · 회의 · 음성 기록 · 브라우저도 ECU ALM 처럼 그림(icons/<앱>.png, 원본은 icons/src/<앱>.svg)
- 바로가기는 16개까지: 여덟 개까지 한 줄, 더 많으면 두 줄로 고르게. 16개면 [바로가기 추가]가 없어짐
브라우저(Playwright · Chromium)가 있을 때만 화면으로 확인하고, 없으면 코드와 파일만 확인합니다.
python -m unittest discover -s tests
"""
from __future__ import annotations

import re
import struct
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
HTML = (HERE / "index.html").read_text(encoding="utf-8")
DRAWN = ("dfmea", "diag", "safety", "meet", "voice", "browser")
SIXTEEN = ["alm", "aod", "aic", "dfmea", "diag", "safety", "assistant", "aspice", "meet", "voice", "browser", "tas", "gitstudio", "terminal", "memo", "calc"]
try:
    from playwright.sync_api import sync_playwright
except ImportError:                                                   # pragma: no cover
    sync_playwright = None


class CodeTest(unittest.TestCase):
    def test_the_six_apps_have_a_picture(self):
        for app in DRAWN:
            self.assertRegex(HTML, rf'\n  {app}: +\{{ name: "[^"]+",[^\n]* icon: "icons/{app}\.png",')
            png = (HERE / "icons" / f"{app}.png").read_bytes()
            self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
            w, h, depth, colour = struct.unpack(">IIBB", png[16:26])
            self.assertEqual((w, h, depth, colour), (256, 256, 8, 6), app)          # square, with transparency (RGBA)
            self.assertLess(len(png), 80_000, app)
            src = (HERE / "icons" / "src" / f"{app}.svg").read_text(encoding="utf-8")
            self.assertIn('viewBox="0 0 128 128"', src)
            self.assertNotRegex(src, r"<script|href=|<image|<foreignObject")          # a drawing only: nothing fetched, nothing run

    def test_every_picture_named_in_the_registry_exists(self):
        named = set(re.findall(r'icon: "(icons/[^"]+)"', HTML))
        self.assertGreaterEqual(len(named), 12)
        for rel in named:
            self.assertTrue((HERE / rel).is_file(), rel)

    def test_sixteen_shortcuts(self):
        self.assertIn("  MAX: 16,", HTML)
        self.assertIn("최대 16개", (HERE / "README.md").read_text(encoding="utf-8"))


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

    def page(self, w=1440, h=900):
        ctx = self.browser.new_context(viewport={"width": w, "height": h})
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        pg.goto((HERE / "index.html").as_uri())
        pg.wait_for_selector("#tiles .tile")
        pg.evaluate("document.getElementById('lock').hidden = true")
        return pg

    SHAPE = """() => { const ts = [...document.querySelectorAll('#tiles .tile')], rows = new Map();
      ts.forEach(t => { const y = Math.round(t.getBoundingClientRect().top); rows.set(y, (rows.get(y) || 0) + 1); });
      const box = document.querySelector('#tiles').getBoundingClientRect();
      return { n: ts.length, rows: [...rows.values()], add: !!document.querySelector('#tiles .tile.add'),
               cut: ts.map(t => t.querySelector('.n')).filter(n => n.scrollWidth > n.clientWidth).map(n => n.textContent),
               out: ts.filter(t => t.getBoundingClientRect().left < box.left - 1 || t.getBoundingClientRect().right > box.right + 1).length,
               side: document.documentElement.scrollWidth > document.documentElement.clientWidth }; }"""

    def test_default_shortcuts_show_the_pictures_in_two_even_rows(self):
        pg = self.page()
        pg.wait_for_function("[...document.querySelectorAll('#tiles img.pic')].every(i => i.complete)")
        pics = pg.evaluate("[...document.querySelectorAll('#tiles .tile')].map(t => [t.querySelector('.n').textContent, (t.querySelector('img.pic') || {}).naturalWidth || 0])")
        self.assertEqual([n for n, w in pics if not w], ["바로가기 추가"])                 # every default shortcut is a picture that loaded
        s = pg.evaluate(self.SHAPE)
        self.assertEqual((s["n"], s["rows"], s["add"], s["cut"]), (12, [6, 6], True, []))

    def test_up_to_sixteen_in_two_rows_of_eight(self):
        pg = self.page()
        pg.evaluate("ids => Home.setPins(ids)", SIXTEEN + ["sheet", "aiset"])                    # more than sixteen asked for
        s = pg.evaluate(self.SHAPE)
        self.assertEqual((s["n"], s["rows"], s["add"], s["out"]), (16, [8, 8], False, 0))        # sixteen kept, no room to add
        self.assertEqual(s["cut"], [])                                                           # names are not cut short
        self.assertEqual(pg.evaluate("JSON.parse(localStorage.getItem('webdesktop.home.pins'))"), SIXTEEN)
        pg.reload(); pg.wait_for_selector("#tiles .tile")
        self.assertEqual(pg.evaluate(self.SHAPE)["n"], 16)                                       # remembered
        # one taken out: fifteen and the add tile again; nine make 5 + 4, eight stay on one line
        pg.hover("#tiles .tile:nth-child(16)"); pg.click("#tiles .tile:nth-child(16) .x")
        s = pg.evaluate(self.SHAPE)
        self.assertEqual((s["n"], s["rows"], s["add"]), (16, [8, 8], True))
        pg.evaluate("ids => Home.setPins(ids)", SIXTEEN[:8])
        self.assertEqual(pg.evaluate(self.SHAPE)["rows"], [5, 4])
        pg.evaluate("ids => Home.setPins(ids)", SIXTEEN[:7])
        self.assertEqual(pg.evaluate(self.SHAPE)["rows"], [8])

    def test_a_narrow_window_wraps_instead_of_overflowing(self):
        pg = self.page(w=520, h=900)
        pg.evaluate("ids => Home.setPins(ids)", SIXTEEN)
        s = pg.evaluate(self.SHAPE)
        self.assertEqual((s["n"], s["out"], s["side"]), (16, 0, False))
        self.assertGreater(len(s["rows"]), 2)


if __name__ == "__main__":
    unittest.main()
