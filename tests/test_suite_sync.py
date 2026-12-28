"""git 으로 받기 · 최신으로 맞추기 (suite_sync.py, get_suite.bat). 임시 저장소 네 개로 인터넷 없이 돌립니다.

python -m unittest discover -s tests
"""
from __future__ import annotations

import os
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
    "diaginfo": {"dist/index.html": "<html>", "src/diagcal.js": "", "test/t.js": "", ".github/workflows/p.yml": ""},
    "eol-studio": {"dist/index.html": "<html>", "src/eolrules.js": "", "test/t.js": "", ".github/workflows/p.yml": ""},
    "safety-analysis": {"web/index.html": "<html>", "dadusafety/asil.py": "", "tests/t.py": "", ".github/workflows/t.yml": ""},
    "voice-history": {"index.html": "<html>", "recognizer.js": "", "store.js": "", "tests/t.mjs": "", ".github/workflows/p.yml": ""},
    "meeting-app": {"server/index.js": "v1\n", "public/meeting.html": "<html>", "package.json": "{}", "package-lock.json": "{}", "test/t.js": "", "Dockerfile": ""},
    "swdfmea": {"swdfmea/__main__.py": "v1\n", "swdfmea/web/index.html": "<html>", "README.md": "", "tests/test_core.py": "", "docs/concept.html": "", ".gitignore": "/projects/\n"},
    "test-automation-studio": {"TestAutoStudio/swts_web_server.py": "", "TestAutoStudio/requirements.txt": "flask\n", "TestAutoStudio/.gitignore": ".venv/\n"},
    "sw_ut_it": {"app.py": "", "swts_integration.py": "", "requirements.txt": "flask\n", ".gitignore": ".venv\ndata/\n", "tests/test_studio.py": ""},
    "git-studio": {"gitstudio/__main__.py": "v1\n", "gitstudio/web/index.html": "<html>", "README.md": "", "tests/test_gitstudio.py": ""},
    "misrac-rule-checker": {"misrac_checker/server.py": "v1\n", "misrac_checker/web/index.html": "<html>", "README.md": "", "tests/test_server.py": ""},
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
            d = self.origin / (suite_sync.REPOS[name][0] + ".git")        # the folder and the repository may differ (misrac-rule-checker / MisraCheck)
            d.mkdir(parents=True)
            subprocess.run(["git", "init", "-q", "-b", "main", str(d)], check=True, capture_output=True)
            commit(d, files, "first")
        self.base = self.origin.as_uri()

    def sync(self, ask=lambda name: None) -> bool:
        self.lines = []
        return suite_sync.sync(self.root, base=self.base, log=self.lines.append, ask=ask)

    def line(self, folder: str) -> str:
        return next(x for x in self.lines if x.split()[0] == folder)


class SyncTest(unittest.TestCase):
    def test_a_tool_added_to_the_list_is_got_in_the_same_run(self):
        """The list of repositories lives in webdesktop itself. When an update brings a longer list, the tool that was
        added is got right away — read from the new file as two plain tables, without running it."""
        new_list = ('REPOS = {\n    "webdesktop": ("webdesktop", ("tests/*",)),\n    "extra-tool": ("extra-tool", ("test/*",)),\n'
                    '    "../evil": ("evil", ()),\n    "bad-skip": ("bad-skip", ("../../x",)),\n}\n'
                    'PROGRAM = {"webdesktop": "launcher.py", "extra-tool": "run.py", "../evil": "x", "bad-skip": "x"}\nimport os; os.system("echo never")\n')
        with tempfile.TemporaryDirectory() as td:
            s = Suite(Path(td))
            d = s.origin / "extra-tool.git"
            d.mkdir(); subprocess.run(["git", "init", "-q", "-b", "main", str(d)], check=True, capture_output=True)
            commit(d, {"run.py": "x\n", "test/t.py": ""}, "first")
            before = (dict(suite_sync.REPOS), dict(suite_sync.PROGRAM))
            try:
                self.assertTrue(s.sync(), s.lines)                                       # the list on this PC does not know the tool yet
                self.assertFalse((s.root / "extra-tool").exists())
                commit(s.origin / "webdesktop.git", {"suite_sync.py": new_list}, "a tool is added")
                self.assertTrue(s.sync(), s.lines)
                self.assertTrue((s.root / "extra-tool" / "run.py").is_file(), s.lines)
                self.assertFalse((s.root / "extra-tool" / "test").exists())
                self.assertEqual(s.lines[-1].split()[0], "extra-tool")                    # after the ones this program already knew
                self.assertEqual([x for x in suite_sync.REPOS if x not in before[0]], ["extra-tool"])       # the odd entries are not taken
                self.assertFalse((s.root.parent / "evil").exists())
            finally:
                for k in [k for k in suite_sync.REPOS if k not in before[0]]:
                    del suite_sync.REPOS[k]; suite_sync.PROGRAM.pop(k, None)
            self.assertEqual(suite_sync.added_since_start(Path(td) / "nowhere"), {})

    def test_dfmea_projects_on_this_pc_survive_an_update(self):
        """The SW DFMEA workbench keeps its projects in swdfmea/projects/, which the repository does not hold: an update leaves them alone."""
        with tempfile.TemporaryDirectory() as td:
            s = Suite(Path(td))
            self.assertTrue(s.sync(), s.lines)
            d = s.root / "swdfmea"
            self.assertTrue((d / "swdfmea" / "__main__.py").is_file())
            self.assertFalse((d / "tests").exists()); self.assertFalse((d / "docs").exists())          # not needed to run
            mine = d / "projects" / "DADU" / "swdfmea.json"
            mine.parent.mkdir(parents=True); mine.write_text('{"dfmea": {"D-1": {}}}', encoding="utf-8")
            commit(s.origin / "swdfmea.git", {"swdfmea/__main__.py": "v2\n", "swdfmea/new.py": ""}, "second")
            self.assertTrue(s.sync(), s.lines)
            self.assertEqual((d / "swdfmea" / "__main__.py").read_text(), "v2\n")
            self.assertEqual(mine.read_text(encoding="utf-8"), '{"dfmea": {"D-1": {}}}')
            self.assertEqual(suite_sync.REPOS["swdfmea"][0], "swdfmea")
            self.assertNotIn("projects/*", suite_sync.REPOS["swdfmea"][1])                                # nothing of the user's is in the repository to set aside

    def test_get_then_update_and_what_is_left_out(self):
        with tempfile.TemporaryDirectory() as td:
            s = Suite(Path(td))
            self.assertTrue(s.sync(), s.lines)
            r = s.root
            self.assertEqual((r / "Alm/ecualm/__main__.py").read_text(), "v1\n")
            for gone in ("Alm/tests", "Alm/projects", "pcb-viewer/examples", "pcb-viewer/docs", "allinonecode/test", "diaginfo/test", "diaginfo/.github", "eol-studio/test", "eol-studio/.github", "safety-analysis/tests", "webdesktop/tests", "webdesktop/make_package.py"):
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

    def test_update_while_the_suite_runs_moves_nothing(self):
        """git 2.37+: the projects folder is never moved (ECU ALM may hold its database open); a project file the
        repository deletes but this PC has is kept; a file changed there is left as this PC has it."""
        from unittest import mock
        with tempfile.TemporaryDirectory() as td:
            s = Suite(Path(td))
            a = s.root / "Alm"
            for name, body in {"ecualm/__main__.py": "old\n", "projects/ECU_Test/alm.json": "{}", "projects/ECU_Test/same.txt": "same\n", "projects/DADU/alm.db": "mine"}.items():
                (a / name).parent.mkdir(parents=True, exist_ok=True); (a / name).write_text(body)
            def no_move(*_a, **_k):
                raise AssertionError("moved a folder")
            with mock.patch.object(suite_sync, "set_aside", no_move):
                self.assertTrue(s.sync(), s.lines)
                g(a, "update-index", "--no-skip-worktree", "projects/ECU_Test/alm.json", "projects/ECU_Test/same.txt")   # as an older version could leave it
                commit(s.origin / "Alm.git", {"ecualm/__main__.py": "v2\n", "projects/ECU_Test/alm.json": "{2}"}, "second")
                g(s.origin / "Alm.git", "rm", "-q", "projects/ECU_Test/same.txt"); g(s.origin / "Alm.git", "commit", "-q", "-m", "a project file removed there")
                self.assertTrue(s.sync(), s.lines)
            self.assertEqual((a / "ecualm/__main__.py").read_text(), "v2\n")
            self.assertEqual((a / "projects/ECU_Test/same.txt").read_text(), "same\n")
            self.assertEqual((a / "projects/ECU_Test/alm.json").read_text(), "{}")
            self.assertEqual((a / "projects/DADU/alm.db").read_text(), "mine")
            self.assertEqual(sorted(str(p.relative_to(a)) for p in a.rglob("*keep*")), [])

    def test_old_git_still_sets_the_folder_aside(self):
        from unittest import mock
        with mock.patch.object(suite_sync, "keeps_outside", return_value=False):
            self.test_unpacked_copy_becomes_a_git_folder_and_keeps_the_users_data()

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

    def test_a_handed_out_project_that_changed_upstream_is_offered_and_the_old_one_kept(self):
        """The repository's copy changed after this PC took it: said every time, asked once per version, replaced only on yes, nothing deleted."""
        with tempfile.TemporaryDirectory() as td:
            s = Suite(Path(td))
            commit(s.origin / "Alm.git", {"projects/seed.txt": "DADU\n", "projects/DADU/alm.json": "{v1}", "projects/DADU/.alm/alm.db": "db1"}, "a project to hand out")
            asked = []
            answer = lambda v: (lambda name: (asked.append(name), v)[1])      # noqa: E731
            self.assertTrue(s.sync(answer(True)), s.lines)
            p = s.root / "Alm/projects"
            self.assertTrue(s.sync(answer(True)), s.lines)
            self.assertEqual(asked, [])                                        # the same version: nothing to ask
            (p / "DADU/.alm/alm.db").write_text("my work")
            commit(s.origin / "Alm.git", {"projects/DADU/.alm/alm.db": "db2", "projects/DADU/alm.json": "{v2}", "projects/seed.txt": "DADU\n"}, "the project changed upstream")
            self.assertTrue(s.sync(), s.lines)                                 # nobody to ask (no window): told, nothing changed, asked again next time
            self.assertTrue(any("DADU" in x and "바뀌어 있음" in x for x in s.lines))
            self.assertEqual((p / "DADU/.alm/alm.db").read_text(), "my work")
            self.assertTrue(s.sync(answer(False)), s.lines)
            self.assertEqual((asked, (p / "DADU/.alm/alm.db").read_text()), (["DADU"], "my work"))
            self.assertTrue(s.sync(answer(True)), s.lines)                     # said no to this version: not asked again, still told
            self.assertEqual(asked, ["DADU"])
            self.assertTrue(any("바뀌어 있음" in x for x in s.lines))
            commit(s.origin / "Alm.git", {"projects/DADU/.alm/alm.db": "db3", "projects/DADU/gone_later.txt": "x", "projects/seed.txt": "DADU\n"}, "changed again")
            self.assertTrue(s.sync(answer(True)), s.lines)
            self.assertEqual(asked, ["DADU", "DADU"])
            self.assertEqual(((p / "DADU/.alm/alm.db").read_text(), (p / "DADU/alm.json").read_text()), ("db3", "{v2}"))
            old = list((s.root / "Alm" / suite_sync.OLD_PROJECTS).iterdir())
            self.assertEqual([(o.name.startswith("DADU_"), (o / ".alm/alm.db").read_text()) for o in old], [(True, "my work")])
            self.assertTrue(any("프로젝트 새로 받음: DADU" in x and old[0].name in x for x in s.lines))
            self.assertEqual(sorted(x.name for x in p.iterdir()), ["DADU"])   # the kept copy is not among the projects ECU ALM lists
            self.assertTrue(s.sync(answer(True)), s.lines)
            self.assertEqual(len(asked), 2)
            commit(s.origin / "Alm.git", {"ecualm/__main__.py": "v3\n"}, "only the program changed")
            self.assertTrue(s.sync(answer(True)), s.lines)
            self.assertEqual((len(asked), (s.root / "Alm/ecualm/__main__.py").read_text()), (2, "v3\n"))
            # a PC that took its project before this was recorded: the same files -> nothing asked; different -> asked
            (s.root / "Alm/.git" / suite_sync.SEED_MARK).unlink()
            self.assertTrue(s.sync(answer(True)), s.lines)
            self.assertEqual(len(asked), 2)
            (s.root / "Alm/.git" / suite_sync.SEED_MARK).unlink()
            (p / "DADU/alm.json").write_text("{older}")
            self.assertTrue(s.sync(answer(True)), s.lines)
            self.assertEqual((len(asked), (p / "DADU/alm.json").read_text()), (3, "{v2}"))
            # the environment decides without a window; a folder that cannot be moved stays, and is said
            (p / "DADU/alm.json").write_text("{mine}")
            commit(s.origin / "Alm.git", {"projects/DADU/alm.json": "{v4}", "projects/seed.txt": "DADU\n"}, "v4")
            os.environ["ECUALM_PROJECT_UPDATE"] = "0"
            try:
                self.assertTrue(suite_sync.sync(s.root, base=s.base, log=s.lines.append), s.lines)
                self.assertEqual((p / "DADU/alm.json").read_text(), "{mine}")
                os.environ["ECUALM_PROJECT_UPDATE"] = "1"
                real = Path.rename
                def busy(self_, target):                                        # noqa: E306
                    if self_.name == "DADU" and self_.parent.name == "projects":
                        raise PermissionError("in use")
                    return real(self_, target)
                Path.rename = busy
                try:
                    s.lines = []
                    suite_sync.sync(s.root, base=s.base, log=s.lines.append)
                finally:
                    Path.rename = real
                self.assertTrue(any("[!]" in x and "닫고" in x for x in s.lines), s.lines)
                self.assertEqual((p / "DADU/alm.json").read_text(), "{mine}")
                self.assertTrue(suite_sync.sync(s.root, base=s.base, log=s.lines.append), s.lines)
                self.assertEqual((p / "DADU/alm.json").read_text(), "{v4}")
            finally:
                del os.environ["ECUALM_PROJECT_UPDATE"]

    def test_prepare_installs_what_the_programs_need(self):
        """After getting: ECU ALM's libraries, Node.js (winget, only when auto) and the meeting app's npm packages."""
        from unittest import mock
        sys.path.insert(0, str(ROOT))
        import launcher
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "Alm" / "ecualm").mkdir(parents=True); (root / "Alm" / "ecualm" / "__init__.py").write_text(""); (root / "Alm" / "pyproject.toml").write_text("")
            for f in ("server/index.js", "public/meeting.html", "package.json"):
                (root / "meeting-app" / f).parent.mkdir(parents=True, exist_ok=True); (root / "meeting-app" / f).write_text("")
            calls, nodes = [], [""]
            fake_node = lambda: nodes[-1]                                     # noqa: E731
            def fake_run(cmd, **kw):
                calls.append(cmd); nodes.append("C:/Program Files/nodejs/node.exe")
                return subprocess.CompletedProcess(cmd, 0)
            patches = [mock.patch.object(launcher, "LOG", root / "alm.log"), mock.patch.object(launcher, "MEET_LOG", root / "meeting.log"),
                       mock.patch.object(launcher, "bundled_python", return_value=False), mock.patch.object(launcher, "alm_libs_ok", return_value=False),
                       mock.patch.object(launcher, "prepare_alm", return_value=True), mock.patch.object(launcher, "find_node", side_effect=fake_node),
                       mock.patch.object(launcher, "node_version", side_effect=lambda n: 22 if n else 0),
                       mock.patch.object(launcher, "install_meet_libs", return_value=""), mock.patch.object(launcher, "IS_WIN", True),
                       mock.patch.object(suite_sync.shutil, "which", return_value="winget")]
            for p in patches:
                p.start(); self.addCleanup(p.stop)
            out = []
            self.assertFalse(suite_sync.prepare(root, auto=False, log=out.append, run=fake_run))       # asked not to install: says how, installs nothing
            self.assertEqual(calls, [])
            self.assertTrue(any("Node.js 20" in x and "OpenJS.NodeJS.LTS" in x for x in out), out)
            self.assertEqual(launcher.prepare_alm.call_count, 1)
            out = []
            self.assertTrue(suite_sync.prepare(root, auto=True, log=out.append, run=fake_run), out)
            self.assertEqual(calls, [suite_sync.NODE_WINGET])
            self.assertIn("--source", calls[0]); self.assertEqual(calls[0][calls[0].index("--source") + 1], "winget")
            launcher.install_meet_libs.assert_called_once()
            self.assertTrue(any("라이브러리 받음" in x for x in out), out)
            launcher.prepare_alm.return_value = False
            self.assertFalse(suite_sync.prepare(root, auto=True, log=out.append, run=fake_run))       # a failed install is reported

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
        self.assertIn('if not defined ECUALM_AUTO_INSTALL set "ECUALM_AUTO_INSTALL=1"', text)        # installs what is missing on the way
        self.assertIn("winget install -e --id Git.Git --source winget --scope user", text)
        self.assertLess(text.index(":git_ready"), text.index('"%GIT%" clone'))
        self.assertIn('set "ECUALM_GIT=%GIT%"', text)                                                   # git installed just now: not on PATH yet
        start = (ROOT / "start_web_desktop.bat").read_bytes().decode("utf-8")
        self.assertLess(start.index('if "%ECUALM_AUTO_INSTALL%"=="1" goto py_install'), start.index("choice /c YN"))
        self.assertIn('if /i "%~1"=="--sync" "%PY%" "%~dp0suite_sync.py" "%~dp0.." & exit /b', start)       # one line: the file may be replaced under it
        self.assertEqual(suite_sync.sparse_patterns(("tests/*", "build_exe.py")), "/*\n!/tests/\n!/build_exe.py\n")
        for f in ("suite_sync.py", "launcher.py"):                                          # these run on the PC's own Python, 3.9 and up
            self.assertNotIn("newline=", "".join(x for x in (ROOT / f).read_text(encoding="utf-8").splitlines() if "write_text" in x), f)
        import make_package
        self.assertEqual(make_package.REPOS["alm"][2], suite_sync.REPOS["Alm"][1])


if __name__ == "__main__":
    unittest.main()
