#!/usr/bin/env python3
"""웹 데스크톱과 연결된 도구를 한 묶음(zip)으로 만듭니다: 받아서 풀고 Start.bat 만 누르면 되는 배포본.

    python make_package.py                       # 옆 폴더의 Alm · pcb-viewer · allinonecode 를 찾아 dist/ 에 zip 생성
    python make_package.py --project DADU=D:/work/Alm/projects/DADU      # ECU ALM 프로젝트(데이터)를 함께 넣기
    python make_package.py --wheels ../Alm/ecualm-wheels-win64.zip       # 인터넷이 막힌 PC 용 라이브러리 묶음 포함

묶음 안의 폴더 배치는 런처가 찾는 그대로입니다 (README 의 '실행' 참조):

    ECU-ALM-Suite/
      Start.bat · start.sh · Start.command · README.txt · VERSIONS.txt
      webdesktop/     index.html · launcher.py · 시작 스크립트 · vendor/ (화면 라이브러리, 미리 받아 둠)
      Alm/            ECU ALM (실행에 필요한 파일) · projects/<이름>/ (넣었을 때)
      pcb-viewer/     AllInOneDesign 빌드 결과 dist/ 와 src/
      allinonecode/   AllInOneCode 의 web/ · src/ · samples/
      diaginfo/ DiagStudio (옆에 받아 두었으면)
      eol-studio/ EOL 스튜디오 (옆에 받아 두었으면)
      safety-analysis/ 안전 분석 (옆에 받아 두었으면)

저장소에 올라간 파일(git ls-files)만 담습니다. 가상환경 · 캐시 · 로그 · API 키(launcher.json, .alm/secrets.json)는 들어가지 않습니다.
표준 라이브러리만 사용합니다.
"""
from __future__ import annotations

import argparse
import fnmatch
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import suite_sync  # noqa: E402

TOP = "ECU-ALM-Suite"

# 저장소마다: (묶음 안 폴더, 옆에서 찾을 이름들, 넣지 않을 것)
REPOS = {      # 빼는 목록은 suite_sync.REPOS 와 같음 (git 으로 받을 때도 같은 것을 뺌)
    "alm": ("Alm", ("Alm", "alm", "ECU-ALM", "ecu-alm"), suite_sync.REPOS["Alm"][1]),
    "aod": ("pcb-viewer", ("pcb-viewer", "AllInOneDesign", "AllinOneDesign", "allinonedesign"), suite_sync.REPOS["pcb-viewer"][1]),
    "aic": ("allinonecode", ("allinonecode", "AllInOneCode", "AllinOneCode"), suite_sync.REPOS["allinonecode"][1]),
    "wd": ("webdesktop", (), suite_sync.REPOS["webdesktop"][1]),
    "diag": ("diaginfo", ("diaginfo",), suite_sync.REPOS["diaginfo"][1]),
    "eol": ("eol-studio", ("eol-studio", "eolstudio"), suite_sync.REPOS["eol-studio"][1]),
    "safety": ("safety-analysis", ("safety-analysis",), suite_sync.REPOS["safety-analysis"][1]),
    "voice": ("voice-history", ("voice-history",), suite_sync.REPOS["voice-history"][1]),
    "meet": ("meeting-app", ("meeting-app",), suite_sync.REPOS["meeting-app"][1]),
    "gitstudio": ("git-studio", ("git-studio", "gitstudio", "GitStudio"), suite_sync.REPOS["git-studio"][1]),
    "misra": ("misrac-rule-checker", ("misrac-rule-checker", "MisraCheck", "misracheck"), suite_sync.REPOS["misrac-rule-checker"][1]),
    "tas": ("test-automation-studio", ("test-automation-studio",), suite_sync.REPOS["test-automation-studio"][1]),
    "utit": ("sw_ut_it", ("sw_ut_it",), suite_sync.REPOS["sw_ut_it"][1]),
    "dfmea": ("swdfmea", ("swdfmea", "SwDFMEA"), suite_sync.REPOS["swdfmea"][1] + ("projects/*",)),     # 이 PC 의 DFMEA 프로젝트는 묶음에 넣지 않음
}
NEEDS = {"alm": ("ecualm/__main__.py", "requirements.txt"), "aod": ("dist/index.html", "src"), "aic": ("web/index.html", "src"),
         "diag": ("dist/index.html", "src/diagcal.js"), "eol": ("dist/index.html", "src/eolrules.js"), "safety": ("web/index.html", "dadusafety/asil.py"), "voice": ("index.html", "recognizer.js"), "meet": ("server/index.js", "public/meeting.html"),
         "dfmea": ("swdfmea/__main__.py", "swdfmea/web/index.html"), "gitstudio": ("gitstudio/__main__.py", "gitstudio/web/index.html"),
         "misra": ("misrac_checker/server.py", "misrac_checker/web/index.html"),
         "tas": ("TestAutoStudio/swts_web_server.py", "TestAutoStudio/requirements.txt"), "utit": ("app.py", "swts_integration.py", "requirements.txt")}
OPTIONAL = ("diag", "eol", "safety", "voice", "meet", "dfmea", "gitstudio", "misra", "tas", "utit")     # DiagStudio · 안전 분석 · 음성 기록 · 회의 · SW DFMEA: 옆에 받아 두었으면 넣고, 없으면 빼고 만듦
# 프로젝트 폴더에서 넣지 않을 것: 키 · 백업 · 로그 · 임시
PROJECT_SKIP = ("secrets.json", "*.bak", "*.bak-*", "*.log", "*.tmp", "*-wal", "*-shm", "backups/*", "sessions/*", "__pycache__/*")
CRLF = (".bat", ".cmd")
EXEC = (".sh", ".command")

START_BAT = """@echo off
rem ECU-ALM Suite: Web Desktop + ECU ALM + AllInOneDesign + AllInOneCode
cd /d "%~dp0webdesktop"
call start_web_desktop.bat %*
"""
START_SH = """#!/bin/sh
# ECU-ALM Suite: Web Desktop + ECU ALM + AllInOneDesign + AllInOneCode
cd "$(dirname "$0")/webdesktop" && exec ./start_web_desktop.sh "$@"
"""
README = """ECU-ALM Suite  ({date})
=====================================================================
웹 데스크톱 하나에서 ECU ALM · AllInOneDesign · AllInOneCode 를 창으로 띄워 쓰는 묶음입니다.

1. 실행
   - 이 폴더를 통째로 원하는 곳에 풉니다. 경로가 짧은 곳을 권합니다 (예: C:\\Work\\ECU-ALM-Suite).
   - Windows : Start.bat 을 더블클릭       macOS : Start.command       Linux : ./start.sh
   - 크롬에 http://localhost:8000 이 열립니다. 검은 실행 창을 닫으면 모두 종료됩니다.

2. 필요한 것
   - Python 3.9 이상. 없으면 Start.bat 이 설치할지 묻습니다 (winget, 관리자 권한 불필요).
   - 처음 ECU ALM 아이콘을 누르면 Alm 폴더에 가상환경(.venv)을 만들고 라이브러리를 설치합니다 (몇 분, 인터넷 필요).
{wheels}
3. 써 보기
   - ECU ALM 아이콘 → 서버가 자동으로 켜지고 창 안에 열립니다. 처음에는 관리자 계정을 만듭니다.
{projects}   - ECU ALM 의 HWE.2 블록도 [AllInOne에서 설계] → AllInOneDesign 창이 그 프로젝트를 불러옵니다.
     AllInOneDesign [ECU-ALM에 보내기] → 설계 결과가 ECU ALM 에 반영됩니다.
   - ECU ALM 의 SWE.2 · SWE.3 [AllInOneCode에서 구현] → AllInOneCode 창이 SW 코드 패키지를 불러옵니다.
   - 자세한 설명: webdesktop\\README.md, Alm\\README.md

4. 데이터가 있는 곳
   - ECU ALM 프로젝트 : Alm\\projects\\<이름>\\  (alm.json 과 .alm\\alm.db)   - 이 폴더를 복사해 두면 백업입니다.
   - 계정 · 첫 프로젝트 : Alm\\.alm\\          - AI 연결 설정(키 포함) : webdesktop\\launcher.json
   - 새 묶음으로 올릴 때는 새 폴더에 풀고 위 폴더들을 옮기면 됩니다.

5. 주의
{notice}   - 서버는 이 PC(127.0.0.1)에서만 접속됩니다.

구성 버전은 VERSIONS.txt 에 있습니다.
"""


def find(kind: str, given: str | None) -> Path | None:
    names = REPOS[kind][1]
    cands = [Path(given)] if given else [HERE.parent / n for n in names]
    for c in cands:
        if c.is_dir() and all((c / n).exists() for n in NEEDS[kind]):
            return c.resolve()
    if kind in OPTIONAL and not given:
        return None
    what = {"alm": "ECU ALM (Alm)", "aod": "AllInOneDesign (pcb-viewer, dist/index.html 이 있어야 함 — npm run build)", "aic": "AllInOneCode (allinonecode)",
            "diag": "DiagStudio (diaginfo)", "eol": "EOL 스튜디오 (eol-studio)", "safety": "안전 분석 (safety-analysis)", "voice": "음성 기록 (voice-history)", "meet": "회의 (meeting-app)", "dfmea": "SW DFMEA 워크벤치 (swdfmea)", "tas": "TestAutoStudio (test-automation-studio)", "utit": "UT/IT Studio (sw_ut_it)", "gitstudio": "GitStudio (git-studio)", "misra": "MISRA C 검사 (misrac-rule-checker)"}[kind]
    raise SystemExit(f"{what} 폴더를 찾지 못했습니다: {', '.join(str(c) for c in cands)}")


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()


def tracked(repo: Path, skip: tuple) -> list[str]:
    out = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], capture_output=True, check=True).stdout.decode("utf-8")
    files = [f for f in out.split("\0") if f and (repo / f).is_file()]
    return [f for f in files if not any(fnmatch.fnmatch(f, p) for p in skip)]


def version(repo: Path, skip: tuple = ()) -> str:
    changed = [ln.split(None, 1)[1].strip().strip('"') for ln in git(repo, "status", "--porcelain", "--untracked-files=no").splitlines() if " " in ln.strip()]
    dirty = " (커밋하지 않은 수정 포함)" if any(not any(fnmatch.fnmatch(f, p) for p in skip) for f in changed) else ""
    return f"{git(repo, 'log', '-1', '--format=%h %cd %s', '--date=short')}{dirty}"


class Pack:
    def __init__(self, path: Path):
        self.z = zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=6)
        self.n = 0

    def data(self, name: str, body: bytes) -> None:
        low = name.lower()
        if low.endswith(CRLF):                         # Windows 배치 파일은 CRLF 여야 함
            body = body.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        elif low.endswith(EXEC):
            body = body.replace(b"\r\n", b"\n")
        info = zipfile.ZipInfo(f"{TOP}/{name}", time.localtime()[:6])
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = (0o755 if low.endswith(EXEC) else 0o644) << 16
        self.z.writestr(info, body)
        self.n += 1

    def file(self, name: str, src: Path) -> None:
        self.data(name, src.read_bytes())


def clean_db(src: Path, dst: Path) -> None:
    """프로젝트 DB 사본: 열려 있던 로그인 세션과 API 토큰은 빼고 한 파일로 정리."""
    con = sqlite3.connect(src)
    try:
        out = sqlite3.connect(dst)
        con.backup(out)
        have = {r[0] for r in out.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for t in ("sessions", "api_tokens"):
            if t in have:
                out.execute(f"DELETE FROM {t}")
        out.commit()
        out.execute("VACUUM")
        out.close()
    finally:
        con.close()


def add_project(pack: Pack, name: str, src: Path, tmp: Path) -> int:
    if not (src / "alm.json").is_file() or not (src / ".alm" / "alm.db").is_file():
        raise SystemExit(f"프로젝트 폴더가 아닙니다 (alm.json 과 .alm/alm.db 가 있어야 함): {src}")
    n = 0
    for f in sorted(p for p in src.rglob("*") if p.is_file()):
        rel = f.relative_to(src).as_posix()
        if any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(f.name, p) or fnmatch.fnmatch(rel, f".alm/{p}") for p in PROJECT_SKIP):
            continue
        if rel == ".alm/alm.db":
            db = tmp / f"{name}.db"
            clean_db(f, db)
            f = db
        pack.file(f"Alm/projects/{name}/{rel}", f)
        n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser(description="웹 데스크톱 + ECU ALM + AllInOneDesign + AllInOneCode 배포 묶음(zip) 만들기")
    ap.add_argument("--alm-dir"); ap.add_argument("--aod-dir"); ap.add_argument("--aic-dir")
    ap.add_argument("--diag-dir", help="DiagStudio(diaginfo) 폴더 (없으면 옆 폴더, 그것도 없으면 빼고 만듦)")
    ap.add_argument("--eol-dir", help="EOL 스튜디오(eol-studio) 폴더 (없으면 옆 폴더, 그것도 없으면 빼고 만듦)")
    ap.add_argument("--safety-dir", help="안전 분석(safety-analysis) 폴더 (없으면 옆 폴더, 그것도 없으면 빼고 만듦)")
    ap.add_argument("--voice-dir", help="음성 기록(voice-history) 폴더 (없으면 옆 폴더, 그것도 없으면 빼고 만듦)")
    ap.add_argument("--meet-dir", help="회의(meeting-app) 폴더 (없으면 옆 폴더, 그것도 없으면 빼고 만듦)")
    ap.add_argument("--dfmea-dir", help="SW DFMEA 워크벤치(swdfmea) 폴더 (없으면 옆 폴더, 그것도 없으면 빼고 만듦)")
    ap.add_argument("--tas-dir", help="TestAutoStudio 가 든 test-automation-studio 저장소 폴더 (없으면 옆 폴더, 그것도 없으면 빼고 만듦)")
    ap.add_argument("--utit-dir", help="UT/IT Studio(sw_ut_it) 폴더 (없으면 옆 폴더, 그것도 없으면 빼고 만듦)")
    ap.add_argument("--gitstudio-dir", help="GitStudio(git-studio) 폴더 (없으면 옆 폴더, 그것도 없으면 빼고 만듦)")
    ap.add_argument("--misra-dir", help="MISRA C Rule Checker(misrac-rule-checker) 폴더 (없으면 옆 폴더, 그것도 없으면 빼고 만듦)")
    ap.add_argument("--out", default=str(HERE / "dist"), help="zip 을 둘 폴더 (기본: dist/)")
    ap.add_argument("--project", action="append", default=[], metavar="이름=폴더", help="ECU ALM 프로젝트 폴더를 Alm/projects/<이름>/ 으로 넣기 (여러 번 가능)")
    ap.add_argument("--wheels", help="오프라인 라이브러리 묶음(ecualm-wheels-win64.zip)을 Alm/ 에 넣기")
    ap.add_argument("--python", help="Windows 용 Python 폴더(라이브러리 포함, setup_exe/make_python_win.py 가 만듦)를 python/ 으로 넣기: 설치 없이 실행")
    ap.add_argument("--no-vendor", action="store_true", help="화면 라이브러리(vendor/)를 미리 받지 않음")
    ap.add_argument("--notice", action="append", default=[], help="README 의 '주의'에 넣을 문장 (여러 번 가능)")
    a = ap.parse_args()

    dirs = {"wd": HERE, "alm": find("alm", a.alm_dir), "aod": find("aod", a.aod_dir), "aic": find("aic", a.aic_dir),
            "diag": find("diag", a.diag_dir), "eol": find("eol", a.eol_dir), "safety": find("safety", a.safety_dir), "voice": find("voice", a.voice_dir), "meet": find("meet", a.meet_dir),
            "dfmea": find("dfmea", a.dfmea_dir), "gitstudio": find("gitstudio", a.gitstudio_dir), "misra": find("misra", a.misra_dir), "tas": find("tas", a.tas_dir), "utit": find("utit", a.utit_dir)}
    projects = []
    for spec in a.project:
        name, _, path = spec.partition("=")
        if not name or not path or not name.replace("_", "").replace("-", "").isalnum():
            raise SystemExit(f"--project 는 이름=폴더 형식입니다 (이름은 영문 · 숫자 · _ · -): {spec}")
        projects.append((name, Path(path).expanduser().resolve()))
    out_dir = Path(a.out); out_dir.mkdir(parents=True, exist_ok=True)
    date = time.strftime("%Y%m%d")
    target = out_dir / f"{TOP}-{date}.zip"

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        pack = Pack(target)
        versions = [f"ECU-ALM Suite  {time.strftime('%Y-%m-%d %H:%M')}", ""]
        for kind, (folder, _, skip) in REPOS.items():
            if dirs[kind] is None:
                versions.append(f"{folder:13s} 넣지 않음 (옆 폴더에 없음)")
                print(f"{folder:13s}  없음 — 빼고 만듦")
                continue
            files = tracked(dirs[kind], skip)
            for f in files:
                pack.file(f"{folder}/{f}", dirs[kind] / f)
            versions.append(f"{folder:13s} {version(dirs[kind], skip)}  ({len(files)} files)")
            print(f"{folder:13s} {len(files):5d} files  {dirs[kind]}")
        if not a.no_vendor:                                   # 화면 라이브러리: 런처와 같은 목록 · 같은 체크섬
            sys.path.insert(0, str(HERE))
            import launcher
            vend = tmp / "vendor"
            r = launcher.ensure_vendor(vend, log=lambda m: print("  " + m))
            for f in sorted(vend.glob("*")):
                if f.is_file() and not f.name.endswith(".part"):
                    pack.file(f"webdesktop/vendor/{f.name}", f)
            versions.append(f"vendor        {', '.join(sorted(f.name for f in vend.glob('*.js'))) or '없음'}"
                            + ("" if r["ok"] else "  (일부 받지 못함 — 처음 실행할 때 다시 받습니다)"))
        for name, src in projects:
            n = add_project(pack, name, src, tmp)
            versions.append(f"project       {name}  ({n} files)")
            print(f"project       {n:5d} files  {name}  {src}")
        wheels = ""
        if a.wheels:
            w = Path(a.wheels)
            if not w.is_file():
                raise SystemExit(f"--wheels 파일이 없습니다: {w}")
            with zipfile.ZipFile(w) as zw:                   # 이미 압축된 파일이라 그대로 담음
                info = zipfile.ZipInfo(f"{TOP}/Alm/ecualm-wheels-win64.zip", time.localtime()[:6])
                info.external_attr = 0o644 << 16
                pack.z.writestr(info, w.read_bytes(), compress_type=zipfile.ZIP_STORED)
                versions.append(f"wheels        ecualm-wheels-win64.zip  ({len(zw.namelist())} files)")
            wheels = "   - 라이브러리 묶음(Alm\\ecualm-wheels-win64.zip)이 들어 있어 Windows 에서는 인터넷 없이 설치됩니다.\n"
        else:
            wheels = ("   - 회사망에서 설치가 막히면: 인터넷이 되는 PC 에서 만든 ecualm-wheels-win64.zip 을 Alm 폴더에 두고 다시 실행하세요\n"
                      "     (Alm 폴더에서 python build_wheels_bundle.py).\n")
        if a.python:
            pdir = Path(a.python)
            if not (pdir / "python.exe").is_file():
                raise SystemExit(f"--python 폴더에 python.exe 가 없습니다: {pdir}")
            n = 0
            for f in sorted(pdir.rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts:
                    pack.file("python/" + f.relative_to(pdir).as_posix(), f); n += 1
            pack.data("python/ecualm-bundled.txt", b"Python and the libraries ECU ALM needs, for this package. The launcher runs ECU ALM with it directly (no .venv, no install).\r\n")
            src = pdir / "PYTHON_SOURCES.txt"
            versions.append(f"python        Windows x64, {n} files" + (f"  ({src.read_text(encoding='utf-8').splitlines()[0]})" if src.is_file() else ""))
            print(f"python        {n:5d} files  {pdir}")
            wheels = "   - Windows: Python 과 라이브러리가 python 폴더에 들어 있어 설치도 인터넷도 필요 없습니다 (macOS · Linux 는 위 설명대로).\n"
        ptxt = "".join(f"   - 프로젝트 '{n}' 이 들어 있습니다: ECU ALM 왼쪽 위 프로젝트 목록에서 고릅니다.\n" for n, _ in projects)
        notice = "".join(f"   - {n}\n" for n in a.notice)
        pack.data("Start.bat", START_BAT.encode("utf-8"))
        pack.data("start.sh", START_SH.encode("utf-8"))
        pack.data("Start.command", START_SH.encode("utf-8"))
        pack.data("README.txt", ("\ufeff" + README.format(date=time.strftime("%Y-%m-%d"), wheels=wheels, projects=ptxt, notice=notice)).replace("\n", "\r\n").encode("utf-8"))
        pack.data("VERSIONS.txt", "\r\n".join(versions + [""]).encode("utf-8"))
        pack.z.close()
    print(f"{target}  ({target.stat().st_size / 1e6:.0f} MB, {pack.n} files)")
    shutil.rmtree(HERE / "__pycache__", ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
