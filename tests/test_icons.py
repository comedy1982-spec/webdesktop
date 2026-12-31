"""앱 아이콘. 사용자의 3D 마이크로 테크 시안에서 떼어 낸 그림을 모든 앱과 툴이 같이 씀.
- icons/<앱>.png (192px): 웹 데스크톱의 바로가기 · 모든 앱 · 시작 메뉴 · 작업 표시줄 · 창 제목 · 총괄 · 툴을 켜는 화면
- icons/96/<앱>.png: 툴 자신의 탭 아이콘과 제목 옆 그림의 원본. 각 저장소에 사본이 있음
python -m unittest discover -s tests
"""
from __future__ import annotations

import base64
import re
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import launcher  # noqa: E402

HTML = (HERE / "index.html").read_text(encoding="utf-8")
APPS = ("assistant", "aspice", "aiset", "reports", "calc", "memo", "sheet", "browser", "terminal",
        "alm", "aod", "diag", "eol", "tas", "utit", "safety", "voice", "meet", "dfmea", "gitstudio", "misra", "aic")


def png(path: Path) -> tuple:
    head = path.read_bytes()[:26]
    assert head[:8] == b"\x89PNG\r\n\x1a\n", path
    return struct.unpack(">IIBB", head[16:26])


class DesktopTest(unittest.TestCase):
    def test_every_app_has_its_picture(self):
        reg = HTML[HTML.index("const APPS = {"):HTML.index("const appLogo")]
        named = dict(re.findall(r'\n  (\w+): +\{ name: "[^"]+",[^\n]* icon: "(icons/[^"]+)"', reg))
        shown = [i for i, rest in re.findall(r"\n  (\w+): +\{ name: ([^\n]+)", reg) if "hidden: true" not in rest]
        self.assertEqual(sorted(shown), sorted(APPS))                                    # an app added later needs a picture too
        self.assertEqual(named, {i: f"icons/{i}.png" for i in APPS})
        for i in APPS:
            f = HERE / "icons" / f"{i}.png"
            self.assertEqual(png(f), (192, 192, 8, 6), i)                                # square, with transparency (RGBA)
            self.assertLess(f.stat().st_size, 80_000, i)

    def test_start_screens_use_the_same_picture(self):
        self.assertNotRegex(HTML, r'class="logo" style="background:(#1F5FBF|\$\{app\.color\})"')
        self.assertGreaterEqual(HTML.count("appLogo("), 13)

    def test_no_picture_is_left_over(self):
        self.assertEqual({p.stem for p in (HERE / "icons").glob("*.*")}, set(APPS))


class CopiesTest(unittest.TestCase):
    """각 저장소의 사본. 폴더가 옆에 없으면(이 저장소만 받은 PC) 건너뜀. 파일 하나로 묶는 화면은 안에 든 그림도 봄."""

    COPIES = {"alm": ("ecualm/web/aio-icon.png", []), "aod": ("src/app/aio-icon.png", ["dist/index.html"]), "aic": ("web/aio-icon.png", []),
              "diag": ("web/aio-icon.png", ["dist/index.html"]), "eol": ("web/aio-icon.png", ["dist/index.html"]),
              "safety": ("web/aio-icon.png", ["web/index.html", "web/template.html", "web/vehicle.html"]), "voice": ("aio-icon.png", []),
              "meet": ("public/aio-icon.png", []), "dfmea": ("swdfmea/web/aio-icon.png", []), "gitstudio": ("gitstudio/web/aio-icon.png", []),
              "misra": ("misrac_checker/web/aio-icon.png", []), "utit": ("static/aio-icon.png", []), "tas": ("swts_aio_icon.png", [])}

    def test_every_tool_has_the_same_picture(self):
        self.assertEqual({p.stem for p in (HERE / "icons" / "96").glob("*.png")}, set(self.COPIES))
        seen = 0
        for key, (rel, pages) in self.COPIES.items():
            src = HERE / "icons" / "96" / f"{key}.png"
            self.assertEqual(png(src), (96, 96, 8, 6), key)
            root = getattr(launcher, f"find_{key}_dir")(None)
            if not root:
                continue
            with self.subTest(tool=key):
                seen += 1
                self.assertEqual((Path(root) / rel).read_bytes(), src.read_bytes(), f"{key}: icons/96/{key}.png 를 {rel} 로 다시 복사하세요")
                for page in pages:
                    self.assertIn(base64.b64encode(src.read_bytes()).decode(), (Path(root) / page).read_text(encoding="utf-8"), f"{key}: {page} 를 다시 빌드하세요")
        if not seen:
            self.skipTest("다른 저장소 폴더를 찾지 못함")


if __name__ == "__main__":
    unittest.main()
