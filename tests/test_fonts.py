"""모든 툴이 함께 쓰는 글꼴: fonts/ 의 파일, 런처의 /fonts/, shared/aio-fonts.css 와 각 저장소의 사본.

python -m unittest discover -s tests
"""
from __future__ import annotations

import http.client
import re
import sys
import threading
import unittest
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import launcher  # noqa: E402

SHARED = HERE / "shared" / "aio-fonts.css"
FACE = re.compile(r'@font-face \{ font-family: "([^"]+)"; font-weight: (\d+); font-display: swap; (?:ascent-override: 100%; descent-override: 33%; line-gap-override: 0%; )?'
                  r'src: url\("/fonts/([\w-]+\.woff2)"\) format\("woff2"\), url\("(https://cdn\.jsdelivr\.net/npm/@ibm/[^"]+/([\w-]+\.woff2))"\) format\("woff2"\); \}')


def text(path: Path) -> str:
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")       # git 이 Windows 에서 줄 끝을 바꿔 둘 수 있음


class FontFilesTest(unittest.TestCase):
    def test_every_face_has_its_file_and_the_licence_is_with_them(self):
        faces = FACE.findall(text(SHARED))
        self.assertEqual({(f, w) for f, w, *_ in faces}, {(f, w) for f in ("IBM Plex Sans KR", "IBM Plex Mono") for w in ("400", "500", "600", "700")})
        self.assertEqual(len(faces), text(SHARED).count("@font-face"))
        for family, weight, name, url, far in faces:
            self.assertEqual(name, far, f"{family} {weight}: 인터넷의 파일과 이름이 다름")
            self.assertEqual((HERE / "fonts" / name).read_bytes()[:4], b"wOF2", name)
        self.assertEqual({p.name for p in (HERE / "fonts").glob("*.woff2")}, {n for _, _, n, _, _ in faces})
        self.assertIn("SIL OPEN FONT LICENSE", text(HERE / "fonts" / "LICENSE.txt").upper())

    def test_korean_in_a_fixed_width_list_never_falls_to_the_browser(self):
        lists = dict(re.findall(r"--aio-(\w+): ([^;]+);", text(SHARED)))
        self.assertTrue(lists["sans"].startswith('"IBM Plex Sans KR"') and lists["sans"].endswith("sans-serif"))
        self.assertTrue(lists["mono"].startswith('"IBM Plex Mono"') and lists["mono"].endswith("monospace"))
        for korean in ('"IBM Plex Sans KR"', '"Malgun Gothic"'):          # 없으면 Windows 에서 고정폭 글 안의 한글이 굴림체로 나옴
            self.assertIn(korean, lists["mono"])

    def test_lines_without_a_height_of_their_own_stay_as_tall_as_with_segoe_ui(self):
        for line in text(SHARED).splitlines():          # 이 글꼴의 보통 줄 높이는 1.5배라, 그대로 두면 높이를 정한 위젯에서 글이 넘침
            if line.startswith('@font-face { font-family: "IBM Plex Sans KR"'):
                up, down = map(int, re.search(r"ascent-override: (\d+)%; descent-override: (\d+)%; line-gap-override: 0%;", line).groups())
                self.assertEqual((up + down, up - down), (133, 67))          # 빼면 1085 - 415: 글자가 줄 안에서 놓이는 자리는 그대로

    def test_controls_and_code_never_get_the_font_of_the_browser(self):
        rules = text(SHARED)
        self.assertIn(":where(button, input, select, textarea) { font-family: var(--aio-sans); }", rules)
        self.assertIn(":where(pre, code, kbd, samp) { font-family: var(--aio-mono); }", rules)

    def test_the_desktop_page_uses_them(self):
        page = text(HERE / "index.html")
        self.assertIn('<link rel="stylesheet" href="shared/aio-fonts.css">', page)
        self.assertNotIn("fonts.googleapis", page)
        css = re.sub(r"/\*.*?\*/", "", page[page.index("<style>"):page.index("</style>")], flags=re.S)
        own = [sel.strip() for sel, v in re.findall(r"([^{}]+)\{[^{}]*?font-family\s*:\s*([^;}]+)", css) if not re.match(r"(inherit|var\(--aio-(sans|mono)\))", v.strip())]
        self.assertEqual(own, ["#home .mark text"], "로고 말고는 var(--aio-sans) · var(--aio-mono) 만 적습니다")


class FontRouteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(launcher.Handler, directory=str(launcher.HERE)))
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close()

    def get(self, path: str):
        con = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=10)
        try:
            con.request("GET", path); r = con.getresponse()
            return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read()
        finally:
            con.close()

    def test_a_font_for_every_origin_once(self):
        code, head, body = self.get("/fonts/IBMPlexSansKR-Regular.woff2")
        self.assertEqual((code, head["content-type"], body), (200, "font/woff2", (HERE / "fonts" / "IBMPlexSansKR-Regular.woff2").read_bytes()))
        self.assertEqual(head["access-control-allow-origin"], "*")        # SW DFMEA · 회의처럼 자기 서버로 여는 툴
        self.assertEqual(head["cross-origin-resource-policy"], "cross-origin")
        self.assertIn("immutable", head["cache-control"])

    def test_nothing_else_from_there(self):
        for path in ("/fonts/", "/fonts/none.woff2", "/fonts/LICENSE.txt", "/fonts/../launcher.py", "/fonts/%2e%2e/launcher.py", "/fonts/..%2flauncher.py", "/fonts//etc/passwd"):
            self.assertEqual(self.get(path)[0], 404, path)

    def test_the_stylesheet_is_one_for_the_browser(self):
        code, head, body = self.get("/shared/aio-fonts.css")
        self.assertEqual((code, head["content-type"], head["cache-control"], body), (200, "text/css; charset=utf-8", "no-store", SHARED.read_bytes()))


class CopiesTest(unittest.TestCase):
    """각 저장소의 사본. 폴더가 옆에 없으면(이 저장소만 받은 PC) 건너뜀."""

    def check(self, copies: dict, want: str) -> None:
        found = {k: Path(d) / rel for k, (d, rel) in copies.items() if d and (Path(d) / rel).exists()}
        if not found:
            self.skipTest("다른 저장소 폴더를 찾지 못함")
        for name, p in found.items():
            self.assertIn(want, text(p), f"{name} 의 {p} 가 shared/aio-fonts.css 와 다름: 원본을 다시 복사하세요")

    def test_tools_the_launcher_serves(self):
        self.check({"AllInOneDesign": (launcher.find_aod_dir(None), "src/styles/aio-fonts.css"),
                    "AllInOneDesign 빌드": (launcher.find_aod_dir(None), "dist/index.html"),
                    "AllInOneCode": (launcher.find_aic_dir(None), "web/aio-fonts.css"),
                    "DiagStudio": (launcher.find_diag_dir(None), "web/aio-fonts.css"),
                    "EOL 스튜디오": (launcher.find_eol_dir(None), "web/aio-fonts.css"),
                    "안전 분석": (launcher.find_safety_dir(None), "web/index.html"),
                    "안전 분석 원본": (launcher.find_safety_dir(None), "web/template.html"),
                    "안전 분석 차량": (launcher.find_safety_dir(None), "web/vehicle.html"),
                    "음성 기록": (launcher.find_voice_dir(None), "aio-fonts.css")}, self.faces())

    def test_tools_with_files_of_their_own(self):
        alm, meet = launcher.find_alm_dir(None), launcher.find_meet_dir(None)
        self.check({"ECU ALM": (alm, "ecualm/web/css/aio-fonts.css")}, text(SHARED))
        self.check({"회의": (meet, "public/aio-fonts.css")}, re.sub(r', url\("https://cdn[^"]+"\) format\("woff2"\)', "", self.faces()))      # 이 서버의 화면은 바깥을 부르지 않음 (CSP)
        for d in [Path(x) for x in (alm and Path(alm) / "ecualm/web/fonts", meet and Path(meet) / "public/fonts") if x and Path(x).is_dir()]:
            for f in (HERE / "fonts").glob("*"):
                self.assertEqual((d / f.name).read_bytes() if f.suffix == ".woff2" else text(d / f.name), f.read_bytes() if f.suffix == ".woff2" else text(f), d / f.name)

    def test_tools_with_a_server_of_their_own(self):
        self.check({"SW DFMEA": (launcher.find_dfmea_dir(None), "swdfmea/web/aio-fonts.css"),
                    "GitStudio": (launcher.find_gitstudio_dir(None), "gitstudio/web/aio-fonts.css"),
                    "MISRA C 검사": (launcher.find_misra_dir(None), "misrac_checker/web/aio-fonts.css"),
                    "UT/IT Studio": (launcher.find_utit_dir(None), "static/aio-fonts.css"),
                    "TestAutoStudio": (launcher.find_tas_dir(None), "swts_web_fonts.py")}, self.faces().replace('url("/fonts/', 'url("http://127.0.0.1:8000/fonts/'))

    @staticmethod
    def faces() -> str:
        """머리말 주석을 뺀 선언 (한 파일로 묶는 빌드는 주석을 뺄 수 있음)."""
        s = text(SHARED)
        return s[s.index("@font-face"):].strip()


if __name__ == "__main__":
    unittest.main()
