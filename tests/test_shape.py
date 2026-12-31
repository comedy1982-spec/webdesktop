"""모든 툴이 함께 쓰는 모서리: shared/aio-shape.css 와 각 저장소의 사본, 첫 화면의 창.

python -m unittest discover -s tests
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import launcher  # noqa: E402

SHARED = HERE / "shared" / "aio-shape.css"


def text(path: Path) -> str:
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")       # git 이 Windows 에서 줄 끝을 바꿔 둘 수 있음


def sizes() -> str:
    """머리말 주석을 뺀 선언 (한 파일로 묶는 빌드는 주석을 뺄 수 있음)."""
    s = text(SHARED)
    return s[s.index(":root {"):].strip()


class ShapeTest(unittest.TestCase):
    def test_every_size_is_larger_than_the_one_before(self):
        px = dict(re.findall(r"--aio-r-(\w+): (\d+)px;", text(SHARED)))
        self.assertEqual(list(px), ["xs", "sm", "md", "lg", "xl", "2xl", "full"])
        self.assertEqual(sorted(map(int, px.values())), [int(v) for v in px.values()])

    def desktop(self) -> str:
        page = text(HERE / "index.html")
        self.assertIn('<link rel="stylesheet" href="shared/aio-shape.css">', page)
        return re.sub(r"/\*.*?\*/", "", page[page.index("<style>"):page.index("</style>")], flags=re.S)

    def test_the_desktop_writes_names_not_numbers(self):
        css = self.desktop()
        for value in re.findall(r"border(?:-(?:top|bottom)-(?:left|right))?-radius\s*:\s*([^;}]+)", css):
            for px in re.findall(r"(?<![\w.-])([\d.]+)px", value):
                self.assertTrue(float(px) <= 3 or "calc(" in value, f"border-radius: {value} 대신 var(--aio-r-…) 를 적으세요")
        self.assertFalse(set(re.findall(r"var\((--aio-(?:r-\w+|seam))\)", css)) - set(re.findall(r"(--aio-[\w-]+):", sizes())), "없는 이름")

    def test_a_window_that_fills_the_screen_or_its_part_is_square(self):
        css = self.desktop()
        self.assertRegex(css, r"\.win \{[^}]*border-radius: var\(--aio-r-xl\)")
        for rule in (r"\.win\.max", r"\.win\.snap-l, \.win\.snap-r", r"\.win\.snap-g"):
            self.assertRegex(css, rule + r" \{[^}]*border-radius: 0;")


class CopiesTest(unittest.TestCase):
    """각 저장소의 사본. 폴더가 옆에 없으면(이 저장소만 받은 PC) 건너뜀."""

    COPIES = {"ECU ALM": ("alm", ["ecualm/web/css/aio-shape.css"]), "AllInOneDesign": ("aod", ["src/styles/aio-shape.css", "dist/index.html", "dist/diagtool.html"]),
              "AllInOneCode": ("aic", ["web/aio-shape.css"]), "DiagStudio": ("diag", ["web/aio-shape.css", "dist/index.html"]), "EOL 스튜디오": ("eol", ["web/aio-shape.css", "dist/index.html"]),
              "안전 분석": ("safety", ["web/index.html", "web/template.html", "web/vehicle.html"]), "음성 기록": ("voice", ["aio-shape.css"]), "회의": ("meet", ["public/aio-shape.css"]),
              "SW DFMEA": ("dfmea", ["swdfmea/web/aio-shape.css"]), "GitStudio": ("gitstudio", ["gitstudio/web/aio-shape.css"]), "MISRA C 검사": ("misra", ["misrac_checker/web/aio-shape.css"]),
              "UT/IT Studio": ("utit", ["static/aio-shape.css"]), "TestAutoStudio": ("tas", ["swts_web_fonts.py"])}

    def test_every_tool_has_the_same_sizes(self):
        seen = 0
        for name, (key, files) in self.COPIES.items():
            root = getattr(launcher, f"find_{key}_dir")(None)
            for rel in files if root else []:
                with self.subTest(tool=name, file=rel):
                    seen += 1
                    self.assertIn(sizes(), text(Path(root) / rel), f"{name} 의 {rel} 가 shared/aio-shape.css 와 다름: 원본을 다시 복사하세요")
        if not seen:
            self.skipTest("다른 저장소 폴더를 찾지 못함")

    def test_docked_panels_of_ecu_alm_overlap_by_the_line_they_share(self):
        """이 툴만 패널의 폭을 스크립트가 계산하므로, 겹치는 폭을 스크립트도 알아야 함."""
        root = launcher.find_alm_dir(None)
        if not root:
            self.skipTest("ECU ALM 폴더를 찾지 못함")
        seam = re.search(r"--aio-seam: (\d+)px;", text(SHARED)).group(1)
        self.assertRegex(text(Path(root) / "ecualm/web/dock/shell.js"), rf"const GAP=-{seam};")


if __name__ == "__main__":
    unittest.main()
