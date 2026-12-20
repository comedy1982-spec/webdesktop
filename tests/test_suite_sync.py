"""git 으로 받기 · 최신으로 맞추기 (suite_sync.py, get_suite.bat). 임시 저장소 네 개로 인터넷 없이 돌립니다.

python -m unittest discover -s tests
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import suite_sync  # noqa: E402

FILES = {
    "webdesktop": {"launcher.py": "v1\n", "index.html": "<html>", "tests/t.py": "", "make_package.py": ""},
    "Alm": {"ecualm/__main__.py": "v1\n", "requirements.txt": "x\n", "tests/test_x.py": "", "projects/ECU_Test/alm.json": "{}", "projects/ECU_Test/same.txt": "same\n", "samples/a.txt": "a\n"},
    "pcb-viewer": {"dist/index.html": "<html>v1", "src/a.js": "", "examples/e/big.bin": "x" * 100, "docs/D.md": ""},
    "allinonecode": {"web/index.html": "<html>", "src/a.js": "", "test/t.mjs": ""},
    "voice-history": {"index.html": "<html>", "recognizer.js": "", "store.js": "", "tests/t.mjs": "", ".github/workflows/p.yml": ""},
    "meeting-app": {"server/index.js": "v1\n", "public/meeting.html": "<html>", "package.json": "{}", "package-lock.json": "{}", "test/t.js": "", "Dockerfile": ""},
}


def g(path: Path, *a: str) -> str:
    return subprocess.run(["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@example.com", *a], check=True, capture_output=True, text=True).stdout


def commit(path: Path, files: dict, msg: str) -> None:
    for name, body in files.items():
        f = path / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(body.encode("utf-8"))
    g(path, "add", "-A")
    g(path, "commit", "-q", "-m", msg)


class Suite:
    def __init__(self, t: Path) -> None:
        self.origin, self.root, self.lines = t / "origin", t / "suite", []
        for name, files in FILES.items():
            d = self.origin / (name + ".git")
            d.mkdir(parents=True)
            subprocess.run(["git", "init", "-q", "-b", "main", str(d)], check=True, capture_output=True)
            commit(d, files, "first")
        self.base = self.origin.as_uri()

    def sync(self) -> bool:
        self.lines = []
        return suite_sync.sync(self.root, base=self.base, log=self.lines.append)

    def line(self, folder: str) -> str:
        return next(x for x in self.lines if x.split()[0] == folder)


class SyncTest(unittest.TestCase):
    def test_get_then_update_and_what_is_left_out(self):
        with tempfile.TemporaryDirectory() as td:
            s = Suite(Path(td))
            self.assertTrue(s.sync(), s.lines)
            r = s.root
            self.assertEqual((r / "Alm/ecualm/__main__.py").read_text(), "v1\n")
            for gone in ("Alm/tests", "Alm/projects", "pcb-viewer/examples", "pcb-viewer/docs", "allinonecode/test", "webdesktop/tests", "webdesktop/make_package.py"):
                self.assertFalse((r / gone).exists(), gone)                              # not needed to run: not in the folder
            self.assertTrue((r / "Alm/samples/a.txt").exists())
            self.assertIn("받음", s.line("Alm"))
            self.assertEqual((r / "Start.bat").read_bytes().count(b"\r\n"), 4)
            self.assertIn(b"webdesktop\\get_suite.bat", (r / "Update.bat").read_bytes())
            self.assertTrue(s.sync()); self.assertIn("최신", s.line("Alm"))                # nothing new
            # the user's own data and one edited program file
            (r / "Alm/projects/DADU").mkdir(parents=True); (r / "Alm/projects/DADU/alm.db").write_text("mine")
            (r / "Alm/requirements.txt").write_text("x\nmine\n")
            commit(s.origin / "Alm.git", {"ecualm/__main__.py": "v2\n", "projects/ECU_Test/alm.json": "{2}", "ecualm/new.py": "n\n"}, "second")
            commit(s.origin / "pcb-viewer.git", {"dist/index.html": "<html>v2"}, "second")
            self.assertTrue(s.sync(), s.lines)
            self.assertIn("→", s.line("Alm")); self.assertIn("→", s.line("pcb-viewer")); self.assertIn("최신", s.line("allinonecode"))
            self.assertEqual((r / "Alm/ecualm/__main__.py").read_text(), "v2\n")
            self.assertTrue((r / "Alm/ecualm/new.py").exists())
            self.assertEqual((r / "Alm/requirements.txt").read_text(), "x\nmine\n")      # an edit the update does not touch stays
            self.assertEqual((r / "Alm/projects/DADU/alm.db").read_text(), "mine")
            self.assertFalse((r / "Alm/projects/ECU_Test").exists())
            self.assertEqual((r / "pcb-viewer/dist/index.html").read_text(), "<html>v2")
            # the same file changed here and there: that repository is left as it is, and said so; the others still update
            commit(s.origin / "Alm.git", {"requirements.txt": "y\n", "ecualm/__main__.py": "v3\n"}, "third")
            commit(s.origin / "allinonecode.git", {"web/index.html": "<html>2"}, "second")
            self.assertFalse(s.sync())
            self.assertIn("[!]", s.line("Alm")); self.assertIn("requirements.txt", s.line("Alm"))
            self.assertEqual((r / "Alm/ecualm/__main__.py").read_text(), "v2\n")
            self.assertEqual((r / "Alm/requirements.txt").read_text(), "x\nmine\n")
            self.assertEqual((r / "allinonecode/web/index.html").read_text(), "<html>2")

    def test_unpacked_copy_becomes_a_git_folder_and_keeps_the_users_data(self):
        with tempfile.TemporaryDirectory() as td:
            s = Suite(Path(td))
            a = s.root / "Alm"
            for name, body in {"ecualm/__main__.py": "old\n", "ecualm/gone_upstream.py": "", "projects/DADU/.alm/alm.db": "mine", "projects/ECU_Test/alm.json": "{mine}",
                               "projects/ECU_Test/same.txt": "same\n",      # the very content the repository has: git must still leave it alone
                               ".alm/registry.json": "{users}", ".venv/pyvenv.cfg": "x", "alm.json": "{cfg}"}.items():
                (a / name).parent.mkdir(parents=True, exist_ok=True); (a / name).write_text(body)
            (s.root / "python").mkdir(); (s.root / "python/python.exe").write_text("exe")
            (s.root / "junk").mkdir(parents=True, exist_ok=True)
            self.assertTrue(s.sync(), s.lines)
            self.assertIn("바꿈", s.line("Alm")); self.assertIn("받음", s.line("pcb-viewer"))
            self.assertEqual((a / "ecualm/__main__.py").read_text(), "v1\n")              # the program: new
            for name, body in {"projects/DADU/.alm/alm.db": "mine", "projects/ECU_Test/alm.json": "{mine}", "projects/ECU_Test/same.txt": "same\n", ".alm/registry.json": "{users}",
                               ".venv/pyvenv.cfg": "x", "alm.json": "{cfg}", "ecualm/gone_upstream.py": ""}.items():
                self.assertEqual((a / name).read_text(), body, name)                        # everything else: as it was
            self.assertEqual((s.root / "python/python.exe").read_text(), "exe")
            commit(s.origin / "Alm.git", {"ecualm/__main__.py": "v2\n", "projects/ECU_Test/alm.json": "{2}", "projects/ECU_Test/same.txt": "changed\n"}, "second")
            self.assertTrue(s.sync(), s.lines)
            self.assertEqual((a / "ecualm/__main__.py").read_text(), "v2\n")
            self.assertEqual((a / "projects/ECU_Test/alm.json").read_text(), "{mine}")
            self.assertEqual((a / "projects/ECU_Test/same.txt").read_text(), "same\n")
            g(s.origin / "Alm.git", "rm", "-q", "-r", "projects/ECU_Test"); g(s.origin / "Alm.git", "commit", "-q", "-m", "the sample project is gone upstream")
            self.assertTrue(s.sync(), s.lines)
            self.assertEqual((a / "projects/ECU_Test/same.txt").read_text(), "same\n")   # removed there, still here
            self.assertEqual(sorted(x.name for x in a.iterdir() if "keep" in x.name), [])
            # the PC went off while the folder was set aside: the next run puts it back before anything else
            (a / "projects").rename(a / "projects.ecualm-keep"); (a / ".git/ecualm-aside.txt").write_text("projects\n")
            commit(s.origin / "Alm.git", {"ecualm/__main__.py": "v3\n"}, "third")
            self.assertTrue(s.sync(), s.lines)
            self.assertEqual((a / "projects/DADU/.alm/alm.db").read_text(), "mine")
            self.assertEqual((a / "ecualm/__main__.py").read_text(), "v3\n")
            self.assertFalse((a / "projects.ecualm-keep").exists())
            # a folder that is something else is not taken over
            (s.root / "pcb-viewer2").mkdir()
            other = Suite(Path(td) / "b"); (other.root / "Alm").mkdir(parents=True); (other.root / "Alm/thesis.docx").write_text("x")
            self.assertFalse(other.sync()); self.assertIn("[!]", other.line("Alm"))
            self.assertEqual([x.name for x in (other.root / "Alm").iterdir()], ["thesis.docx"])

    def test_a_developers_clone_is_only_pulled_when_clean_and_a_broken_start_is_resumed(self):
        with tempfile.TemporaryDirectory() as td:
            s = Suite(Path(td))
            s.root.mkdir()
            subprocess.run(["git", "clone", "-q", str(s.origin / "Alm.git"), str(s.root / "Alm")], check=True, capture_output=True)
            commit(s.origin / "Alm.git", {"ecualm/__main__.py": "v2\n"}, "second")
            self.assertTrue(s.sync(), s.lines)
            self.assertIn("→", s.line("Alm")); self.assertTrue((s.root / "Alm/tests/test_x.py").exists())     # a full clone stays full
            (s.root / "Alm/ecualm/__main__.py").write_text("work in progress\n")
            commit(s.origin / "Alm.git", {"ecualm/__main__.py": "v3\n"}, "third")
            self.assertTrue(s.sync()); self.assertIn("건드리지 않음", s.line("Alm"))
            self.assertEqual((s.root / "Alm/ecualm/__main__.py").read_text(), "work in progress\n")
            g(s.root / "Alm", "checkout", "-q", "--", "."); g(s.root / "Alm", "checkout", "-q", "-b", "feature")
            self.assertTrue(s.sync()); self.assertIn("feature", s.line("Alm"))
            # the first download failed half way (no network): the next run carries on
            t2 = Suite(Path(td) / "c")
            self.assertFalse(suite_sync.sync(t2.root, base=(Path(td) / "nowhere").as_uri(), log=lambda x: None))
            self.assertTrue(t2.sync(), t2.lines); self.assertIn("받음", t2.line("Alm"))
            self.assertEqual((t2.root / "Alm/ecualm/__main__.py").read_text(), "v1\n")

    def test_projects_the_repository_hands_out(self):
        """projects/seed.txt: a project named there is put in place once, when this PC has none of that name; never again after."""
        with tempfile.TemporaryDirectory() as td:
            s = Suite(Path(td))
            commit(s.origin / "Alm.git", {"projects/seed.txt": "DADU\n../evil\nNoSuch\n", "projects/DADU/alm.json": "{v1}", "projects/DADU/.alm/alm.db": "db1"}, "a project to hand out")
            self.assertTrue(s.sync(), s.lines)
            p = s.root / "Alm/projects"
            self.assertEqual((p / "DADU/.alm/alm.db").read_text(), "db1")
            self.assertEqual(sorted(x.name for x in p.iterdir()), ["DADU"])              # not ECU_Test (not listed), not seed.txt
            self.assertTrue(any("프로젝트 받음: DADU" in x for x in s.lines))
            self.assertTrue(any("NoSuch" in x and "[!]" in x for x in s.lines))          # listed but not there: said, and the rest goes on
            (p / "DADU/.alm/alm.db").write_text("my work")
            commit(s.origin / "Alm.git", {"projects/DADU/.alm/alm.db": "db2", "projects/DADU/alm.json": "{v2}", "ecualm/__main__.py": "v2\n", "projects/seed.txt": "DADU\n"}, "the project changed upstream")
            self.assertTrue(s.sync(), s.lines)
            self.assertEqual((s.root / "Alm/ecualm/__main__.py").read_text(), "v2\n")
            self.assertEqual((p / "DADU/.alm/alm.db").read_text(), "my work")            # this PC's project from now on
            self.assertEqual((p / "DADU/alm.json").read_text(), "{v1}")
            self.assertFalse(any("프로젝트 받음" in x for x in s.lines))
            # a folder unpacked from the setup file already has its DADU: kept as it is
            t = Suite(Path(td) / "b")
            commit(t.origin / "Alm.git", {"projects/seed.txt": "DADU\n", "projects/DADU/alm.json": "{v1}"}, "a project to hand out")
            (t.root / "Alm/ecualm").mkdir(parents=True); (t.root / "Alm/projects/DADU").mkdir(parents=True)
            (t.root / "Alm/projects/DADU/alm.json").write_text("{mine}")
            self.assertTrue(t.sync(), t.lines)
            self.assertEqual((t.root / "Alm/projects/DADU/alm.json").read_text(), "{mine}")

    def test_no_git(self):
        with tempfile.TemporaryDirectory() as td:
            out = []
            self.assertFalse(suite_sync.sync(Path(td) / "s", git=suite_sync.Git(str(Path(td) / "no-such-git")), log=out.append))
            self.assertIn("git-scm.com", out[0])

    def test_scripts(self):
        bat = (ROOT / "get_suite.bat").read_bytes()
        self.assertEqual(bat.count(b"\n"), bat.count(b"\r\n")); bat.decode("ascii")       # CRLF, ASCII: any Windows code page
        text = bat.decode("ascii")
        stored = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--eol", "get_suite.bat"], capture_output=True, text=True).stdout
        if stored:                                                                        # downloaded alone from the raw address: CRLF in the repository too
            self.assertIn("i/crlf", stored)
        self.assertLess(text.index('copy /y "%~f0" "%TEMP%\\ecualm_get_suite.bat"'), text.index(':sync'))   # inside the repo: run a copy
        self.assertIn('call "%WD%\\start_web_desktop.bat" --sync', text)
        self.assertLess(text.index('"%GIT%" -C "%WD%" pull -q --ff-only origin main'), text.index('call "%WD%\\start_web_desktop.bat" --sync'))   # a broken updater can still be replaced
        start = (ROOT / "start_web_desktop.bat").read_bytes().decode("utf-8")
        self.assertIn('if /i "%~1"=="--sync" "%PY%" "%~dp0suite_sync.py" "%~dp0.." & exit /b', start)       # one line: the file may be replaced under it
        self.assertEqual(suite_sync.sparse_patterns(("tests/*", "build_exe.py")), "/*\n!/tests/\n!/build_exe.py\n")
        for f in ("suite_sync.py", "launcher.py"):                                          # these run on the PC's own Python, 3.9 and up
            self.assertNotIn("newline=", "".join(x for x in (ROOT / f).read_text(encoding="utf-8").splitlines() if "write_text" in x), f)
        import make_package
        self.assertEqual(make_package.REPOS["alm"][2], suite_sync.REPOS["Alm"][1])


if __name__ == "__main__":
    unittest.main()
