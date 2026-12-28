"""배포 묶음(make_package.py): 폴더 배치, 줄바꿈 · 실행 권한, 빠져야 할 것(테스트 · 키 · 로그인 세션).
옆 폴더 대신 임시 git 저장소 세 개를 만들어 인터넷 없이 돌립니다.

python -m unittest discover -s tests
"""
from __future__ import annotations

import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def repo(path: Path, files: dict[str, str]) -> Path:
    for name, body in files.items():
        f = path / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(body.encode("utf-8"))
    run = lambda *a: subprocess.run(["git", "-C", str(path), *a], check=True, capture_output=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True, capture_output=True)
    run("add", "-A")
    run("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "first")
    return path


class PackageTest(unittest.TestCase):
    def test_layout_line_endings_and_what_stays_out(self):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            alm = repo(t / "Alm", {"ecualm/__main__.py": "print(1)\n", "requirements.txt": "x\n", "run_windows.bat": "@echo off\necho hi\n",
                                   "run_linux.sh": "#!/bin/sh\r\necho hi\r\n", "tests/test_x.py": "", "projects/Old/alm.json": "{}"})
            (alm / ".venv").mkdir(); (alm / ".venv" / "big.bin").write_bytes(b"x" * 10)          # not tracked: stays out
            (alm / "tests" / "test_x.py").write_text("# edited\n", encoding="utf-8")                # a change in a file that is left out
            aod = repo(t / "pcb-viewer", {"dist/index.html": "<html>", "src/app/viewer.js": "", "test/a.test.mjs": ""})
            aic = repo(t / "allinonecode", {"web/index.html": "<html>", "src/a.js": "", "samples/s.json": "{}", "test/t.mjs": ""})
            diag = repo(t / "diaginfo", {"dist/index.html": "<html>", "src/diagcal.js": "", "bin/d.js": "", "test/t.js": ""})
            tas = repo(t / "test-automation-studio", {"TestAutoStudio/swts_web_server.py": "", "TestAutoStudio/requirements.txt": "flask\n", "TestAutoStudio/.gitignore": ".venv/\n"})
            (tas / "TestAutoStudio" / ".venv").mkdir(); (tas / "TestAutoStudio" / ".venv" / "big.bin").write_bytes(b"x" * 10)      # this PC's libraries stay out
            utit = repo(t / "sw_ut_it", {"app.py": "", "swts_integration.py": "", "requirements.txt": "flask\n", ".gitignore": "data/\n", "tests/test_studio.py": ""})
            (utit / "data").mkdir(); (utit / "data" / "mine.json").write_text("{}", encoding="utf-8")                                  # this PC's expected values stay out
            proj = t / "proj"; (proj / ".alm" / "uploads").mkdir(parents=True)
            (proj / "alm.json").write_text('{"project": "Demo"}', encoding="utf-8")
            (proj / ".alm" / "uploads" / "SR.docx").write_bytes(b"doc")
            (proj / ".alm" / "secrets.json").write_text('{"api_key": "sk-secret"}', encoding="utf-8")
            (proj / ".alm" / "alm.db.bak-before").write_bytes(b"old")
            con = sqlite3.connect(proj / ".alm" / "alm.db")
            con.executescript("CREATE TABLE items(id TEXT); INSERT INTO items VALUES('CRS-1');"
                              "CREATE TABLE sessions(sid TEXT); INSERT INTO sessions VALUES('live');"
                              "CREATE TABLE api_tokens(tok TEXT); INSERT INTO api_tokens VALUES('tok');")
            con.commit(); con.close()
            out = t / "out"
            r = subprocess.run([sys.executable, str(ROOT / "make_package.py"), "--alm-dir", str(alm), "--aod-dir", str(aod), "--aic-dir", str(aic), "--diag-dir", str(diag), "--tas-dir", str(tas), "--utit-dir", str(utit),
                                "--out", str(out), "--no-vendor", "--project", f"Demo={proj}", "--notice", "사내에서만 쓰세요."],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            zips = list(out.glob("ECU-ALM-Suite-*.zip"))
            self.assertEqual(len(zips), 1)
            with zipfile.ZipFile(zips[0]) as z:
                names = {n[len("ECU-ALM-Suite/"):] for n in z.namelist()}
                for must in ("Start.bat", "start.sh", "Start.command", "README.txt", "VERSIONS.txt", "webdesktop/index.html", "webdesktop/launcher.py",
                             "webdesktop/start_web_desktop.bat", "Alm/ecualm/__main__.py", "Alm/requirements.txt", "pcb-viewer/dist/index.html",
                             "pcb-viewer/src/app/viewer.js", "allinonecode/web/index.html", "allinonecode/samples/s.json", "diaginfo/dist/index.html", "diaginfo/src/diagcal.js", "test-automation-studio/TestAutoStudio/swts_web_server.py", "test-automation-studio/TestAutoStudio/requirements.txt", "sw_ut_it/app.py",
                             "Alm/projects/Demo/alm.json", "Alm/projects/Demo/.alm/alm.db", "Alm/projects/Demo/.alm/uploads/SR.docx"):
                    self.assertIn(must, names)
                for never in ("Alm/tests/test_x.py", "Alm/.venv/big.bin", "Alm/projects/Old/alm.json", "pcb-viewer/test/a.test.mjs", "allinonecode/test/t.mjs", "diaginfo/test/t.js", "test-automation-studio/TestAutoStudio/.venv/big.bin", "sw_ut_it/data/mine.json", "sw_ut_it/tests/test_studio.py",
                              "webdesktop/make_package.py", "webdesktop/tests/test_make_package.py", "webdesktop/launcher.json",
                              "Alm/projects/Demo/.alm/secrets.json", "Alm/projects/Demo/.alm/alm.db.bak-before"):
                    self.assertNotIn(never, names)
                read = lambda n: z.read("ECU-ALM-Suite/" + n)
                self.assertEqual(read("Alm/run_windows.bat"), b"@echo off\r\necho hi\r\n")                 # batch files: CRLF
                self.assertIn(b"\r\ncd /d", read("Start.bat"))
                self.assertEqual(read("Alm/run_linux.sh"), b"#!/bin/sh\necho hi\n")                        # shell scripts: LF, runnable
                self.assertEqual(z.getinfo("ECU-ALM-Suite/start.sh").external_attr >> 16 & 0o111, 0o111)
                self.assertEqual(z.getinfo("ECU-ALM-Suite/Alm/run_linux.sh").external_attr >> 16 & 0o111, 0o111)
                text = read("README.txt").decode("utf-8-sig")
                self.assertIn("프로젝트 'Demo'", text); self.assertIn("사내에서만 쓰세요.", text)
                ver = read("VERSIONS.txt").decode("utf-8")
                line = next(ln for ln in ver.splitlines() if ln.startswith("Alm "))                       # this repo's own line depends on the working tree
                self.assertNotIn("수정 포함", line)                                                        # only packaged files count
                db = t / "check.db"; db.write_bytes(read("Alm/projects/Demo/.alm/alm.db"))
            con = sqlite3.connect(db)                                                                     # data kept, live logins dropped
            self.assertEqual(con.execute("SELECT COUNT(*) FROM items").fetchone()[0], 1)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 0)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM api_tokens").fetchone()[0], 0)
            con.close()

    def test_python_folder_goes_in_with_its_mark(self):
        """--python: the folder becomes python/ with the mark the launcher looks for; the setup tools stay out."""
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            repo(t / "Alm", {"ecualm/__main__.py": "", "requirements.txt": "x\n"})
            repo(t / "pcb-viewer", {"dist/index.html": "<html>", "src/a.js": ""})
            repo(t / "allinonecode", {"web/index.html": "<html>", "src/a.js": ""})
            py = t / "py"; (py / "Lib" / "site-packages" / "docx").mkdir(parents=True); (py / "Lib" / "__pycache__").mkdir()
            (py / "python.exe").write_bytes(b"MZ\r\n\x00binary"); (py / "Lib" / "site-packages" / "docx" / "__init__.py").write_text("x = 1\n")
            (py / "Lib" / "__pycache__" / "a.pyc").write_bytes(b"x"); (py / "PYTHON_SOURCES.txt").write_text("python 3.12.16 (Python-2.0)\n", encoding="utf-8")
            cmd = [sys.executable, str(ROOT / "make_package.py"), "--out", str(t / "out"), "--no-vendor",
                   "--alm-dir", str(t / "Alm"), "--aod-dir", str(t / "pcb-viewer"), "--aic-dir", str(t / "allinonecode")]
            r = subprocess.run(cmd + ["--python", str(py)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            with zipfile.ZipFile(next((t / "out").glob("*.zip"))) as z:
                names = set(z.namelist())
                self.assertEqual(z.read("ECU-ALM-Suite/python/python.exe"), b"MZ\r\n\x00binary")          # a binary goes in untouched
                self.assertIn("ECU-ALM-Suite/python/ecualm-bundled.txt", names)
                self.assertIn("ECU-ALM-Suite/python/Lib/site-packages/docx/__init__.py", names)
                self.assertFalse([n for n in names if "__pycache__" in n or "/setup_exe/" in n])
                self.assertIn("python        Windows x64", z.read("ECU-ALM-Suite/VERSIONS.txt").decode("utf-8"))
                self.assertIn("설치도 인터넷도 필요 없습니다", z.read("ECU-ALM-Suite/README.txt").decode("utf-8"))
            r = subprocess.run(cmd + ["--python", str(t / "Alm")], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("python.exe", r.stderr)

    def test_says_what_is_missing(self):
        with tempfile.TemporaryDirectory() as td:
            r = subprocess.run([sys.executable, str(ROOT / "make_package.py"), "--alm-dir", td, "--out", td], capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("ECU ALM", r.stderr + r.stdout)


if __name__ == "__main__":
    unittest.main()
