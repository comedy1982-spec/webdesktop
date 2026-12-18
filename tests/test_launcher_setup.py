"""런처가 처음 실행 때 준비하는 것들(브라우저 라이브러리 vendor/, ECU ALM 의 .venv · 라이브러리) 테스트.
인터넷 없이 돌도록 가짜 npm 꾸러미와 가짜 ALM 폴더를 씁니다.

python -m unittest discover -s tests
"""
from __future__ import annotations

import io
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import launcher  # noqa: E402


def fake_tgz(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for name, body in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(body)
            t.addfile(info, io.BytesIO(body))
    return buf.getvalue()


class VendorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        # 진짜 체크섬 대신 가짜 내용의 체크섬으로 목록을 바꿔 끼움
        self.bodies = {f[0]: f"/* {f[0]} */".encode() for f in launcher.VENDOR_FILES}
        self.files = [(n, pkg, ver, member, launcher._sha256(self.bodies[n])) for n, pkg, ver, member, _ in launcher.VENDOR_FILES]
        p = mock.patch.object(launcher, "VENDOR_FILES", self.files)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def fetch(self, calls):
        def f(pkg, ver, log):
            calls.append((pkg, ver))
            return fake_tgz({m: self.bodies[n] for n, p, v, m, _ in self.files if (p, v) == (pkg, ver)})
        return f

    def test_file_list(self):
        # AllInOneDesign 과 엑셀 앱이 쓰는 다섯 파일
        names = [f[0] for f in launcher.VENDOR_FILES]
        self.assertEqual(names, ["three.min.js", "jszip.min.js", "xlsx.full.min.js", "pdf.min.js", "pdf.worker.min.js"])

    def test_fetches_missing_once_per_package(self):
        calls = []
        out = launcher.ensure_vendor(self.dir, log=lambda *_: None, fetch=self.fetch(calls))
        self.assertTrue(out["ok"], out)
        self.assertEqual(sorted(out["fetched"]), sorted(self.bodies))
        self.assertEqual(len(calls), 4)                      # pdf.js 꾸러미는 한 번만
        self.assertEqual(launcher.vendor_missing(self.dir), [])
        calls.clear()
        out = launcher.ensure_vendor(self.dir, log=lambda *_: None, fetch=self.fetch(calls))
        self.assertEqual((out["fetched"], calls), ([], []))  # 다 있으면 받지 않음

    def test_bad_checksum_is_not_kept(self):
        def bad(pkg, ver, log):
            return fake_tgz({m: b"tampered" for n, p, v, m, _ in self.files if (p, v) == (pkg, ver)})
        out = launcher.ensure_vendor(self.dir, log=lambda *_: None, fetch=bad)
        self.assertFalse(out["ok"])
        self.assertEqual(len(out["failed"]), 5)
        self.assertEqual(list(self.dir.glob("*.js")), [])

    def test_offline_does_not_raise(self):
        def down(pkg, ver, log):
            raise OSError("network down")
        out = launcher.ensure_vendor(self.dir, log=lambda *_: None, fetch=down)
        self.assertFalse(out["ok"])
        self.assertIn("network down", out["failed"][0]["error"])

    def test_vendor_file_only_serves_listed_names(self):
        launcher.ensure_vendor(self.dir, log=lambda *_: None, fetch=self.fetch([]))
        (self.dir / "secret.txt").write_text("x")
        with mock.patch.object(launcher, "VENDOR_DIR", self.dir):
            self.assertEqual(launcher.vendor_file("three.min.js"), self.dir / "three.min.js")
            self.assertIsNone(launcher.vendor_file("secret.txt"))
            self.assertIsNone(launcher.vendor_file("../launcher.py"))

    def test_aod_falls_back_to_launcher_vendor(self):
        launcher.ensure_vendor(self.dir, log=lambda *_: None, fetch=self.fetch([]))
        with tempfile.TemporaryDirectory() as aod, mock.patch.object(launcher, "VENDOR_DIR", self.dir):
            (Path(aod) / "dist").mkdir()
            (Path(aod) / "dist" / "index.html").write_text("<html>")
            site = launcher.AodSite(Path(aod))
            self.assertEqual(site.file("/aod/vendor/jszip.min.js"), self.dir / "jszip.min.js")
            (Path(aod) / "dist" / "vendor").mkdir()
            (Path(aod) / "dist" / "vendor" / "jszip.min.js").write_text("own copy")
            self.assertEqual(site.file("/aod/vendor/jszip.min.js"), (Path(aod) / "dist" / "vendor" / "jszip.min.js").resolve())
            self.assertIsNone(site.file("/aod/vendor/../../launcher.py"))


class PrepareAlmTest(unittest.TestCase):
    """가짜 ALM 폴더(requirements.txt + deps.py)로 .venv 만들기 · 설치 · 건너뛰기를 확인."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.alm = Path(self.tmp.name)
        (self.alm / "ecualm").mkdir()
        (self.alm / "requirements.txt").write_text("fakepkg>=1\n")
        # 가짜 deps.py: --check 는 표시 파일이 있으면 성공, --install 은 표시 파일을 만듦
        (self.alm / "ecualm" / "deps.py").write_text(
            "import sys, pathlib\n"
            "mark = pathlib.Path(sys.prefix) / 'fake-installed'\n"
            "if '--check' in sys.argv: sys.exit(0 if mark.exists() else 1)\n"
            "if '--install' in sys.argv: mark.write_text('ok'); print('installed'); sys.exit(0)\n")
        self.py = self.alm / ".venv" / ("Scripts/python.exe" if launcher.IS_WIN else "bin/python")
        self.log = open(self.alm / "alm.log", "w+", encoding="utf-8")
        self.addCleanup(self.log.close)
        self.states = []

    def prepare(self):
        return launcher.prepare_alm(self.alm, self.py, self.log, lambda s, m="": self.states.append(s))

    def test_first_run_creates_venv_and_installs_then_skips(self):
        self.assertTrue(self.prepare())
        self.assertTrue(self.py.exists())
        self.assertEqual(self.states, ["installing", "installing"])
        self.assertEqual((self.alm / ".venv" / "requirements.installed").read_text(), "fakepkg>=1\n")
        self.states.clear()
        self.assertTrue(self.prepare())                     # 두 번째는 설치하지 않음
        self.assertEqual(self.states, [])
        self.log.seek(0)
        self.assertIn("라이브러리 이미 설치됨", self.log.read())

    def test_changed_requirements_reinstall(self):
        self.assertTrue(self.prepare())
        (self.alm / "requirements.txt").write_text("fakepkg>=2\n")
        self.states.clear()
        self.assertTrue(self.prepare())
        self.assertEqual(self.states, ["installing"])
        self.assertEqual((self.alm / ".venv" / "requirements.installed").read_text(), "fakepkg>=2\n")

    def test_failed_install_reports_error(self):
        (self.alm / "ecualm" / "deps.py").write_text("import sys\nsys.exit(1)\n")
        with mock.patch.object(launcher, "system_proxy", return_value=""):
            self.assertFalse(self.prepare())
        self.assertEqual(self.states[-1], "error")


class DesktopWindowTest(unittest.TestCase):
    """index.html: which addresses an ECU ALM window may ask the desktop to open as a window (checked on the page's own pattern)."""

    def test_only_the_apps_own_screens(self):
        import re
        html = (Path(__file__).resolve().parent.parent / "index.html").read_text(encoding="utf-8")
        pat = re.compile(re.search(r"const BRIDGE_PATH = /(.+)/;", html).group(1).replace("\\/", "/"))
        for ok in ("/#item=SYSR-00014", "/?p=DADU#item=CRS-GEN-0130", "/#chat", "/#wb=SWE1,SWE2", "/guide", "/guide?stage=SYS2"):
            self.assertTrue(pat.match(ok), ok)
        for bad in ("//evil.example/x", "https://evil.example/", "/api/export/xlsx", "/#item=<img src=x>", "/guide/../api/state", "/\\evil", "#item=X", "/#" + "a" * 400):
            self.assertFalse(pat.match(bad), bad)
        self.assertIn('d.type === "alm.window" && typeof d.path === "string" && BRIDGE_PATH.test(d.path)', html)
        self.assertIn("url: st.origin + d.path", html)                            # always under the address of the window that asked
        self.assertIn("if (a.hidden) return;", html)                              # the frame is not an app with an icon


class StartScriptTest(unittest.TestCase):
    """start_web_desktop.bat cannot run here; what a company network broke is kept as checks on its text."""

    def test_windows_script_installs_from_the_winget_source_and_reports_a_failure(self):
        raw = (Path(__file__).resolve().parent.parent / "start_web_desktop.bat").read_bytes()
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))                       # CRLF throughout
        text = raw.decode("ascii")
        install = [ln for ln in text.splitlines() if ln.startswith("winget install")]
        self.assertEqual(len(install), 1)
        self.assertIn("--source winget", install[0])                             # not the Store source (0x8a15005e behind HTTPS inspection)
        self.assertIn("--scope user", install[0])
        after = text[text.index(install[0]):]
        self.assertLess(after.index('set "WG=%ERRORLEVEL%"'), after.index("call :find_python"))
        self.assertIn('if not "%WG%"=="0" goto winget_failed', after)            # a failed install is not reported as "installed"
        self.assertIn("Nothing was installed", after)
        find = text[text.index("\n:find_python"):text.index("\n:try_python")]         # where Python is looked for, in order
        order = ["ECUALM_PYTHON", "py -3 -c", "python -c", "python3 -c", "Programs\\Python\\Python3*", "anaconda3", "WindowsApps\\python3.*.exe"]
        at = [find.index(k) for k in order]
        self.assertEqual(at, sorted(at))
        self.assertEqual(text.count("("), text.count(")"))                         # a block left open stops the whole script


if __name__ == "__main__":
    unittest.main()
