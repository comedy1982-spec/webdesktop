#!/usr/bin/env python3
"""ECU-ALM Suite 를 git 으로 받고 최신으로 맞춤 (가벼운 배포: 큰 설치 파일 대신 저장소에서 바뀐 것만).

  python suite_sync.py [묶음 폴더]        기본: 이 파일이 있는 webdesktop 의 윗 폴더

묶음 폴더 아래의 저장소(webdesktop, Alm, pcb-viewer, allinonecode, diaginfo DiagStudio, eol-studio EOL 스튜디오, safety-analysis 안전 분석, voice-history 음성 기록, meeting-app 회의)를 하나씩:
  - 없으면            받음 (최신 한 벌만, 실행에 쓰는 파일만: 테스트 · 예제 · 문서는 받지 않음)
  - Alm 저장소의 projects/seed.txt 에 적힌 프로젝트는 이 PC 에 없을 때 꺼내 놓음. 있는데 저장소의 것이 바뀌었으면 알리고 물은 뒤
    바꿈 (이 PC 의 것은 Alm/projects_old 로 옮겨 둠; ECUALM_PROJECT_UPDATE=1 이면 묻지 않고 바꿈, 0 이면 그대로)
  - 이렇게 받은 것이면  최신으로 (직접 고친 파일이 원격에서도 바뀌었으면 그 저장소는 그대로 두고 알림)
  - 설치 파일(Setup.exe · zip)로 푼 폴더면  git 으로 받는 폴더로 바꿈 (프로그램 파일만 새로, 프로젝트 · 계정 · 설정은 그대로)
  - 개발용으로 직접 clone 한 폴더면  main 이고 고친 것이 없을 때만 git pull, 아니면 건드리지 않음

git 이 설치되어 있고 GitHub 에 로그인되어 있어야 합니다 (비공개 저장소라 처음 받을 때 로그인 창이 뜸).
Python 과 라이브러리는 받지 않습니다: PC 의 Python 이나 설치 파일이 넣어 둔 python\\ 폴더를 씁니다.
  ECUALM_GIT_BASE  저장소 주소 앞부분 (기본 https://github.com/comedy1982-spec)
  ECUALM_GIT       git 실행 파일 (기본 PATH 의 git)
"""
from __future__ import annotations

import ast
import io
import json
import os
import shutil
import re
import subprocess
import sys
import time
import zipfile
from pathlib import Path

BASE = "https://github.com/comedy1982-spec"
BRANCH = "main"
# 폴더 이름 → (저장소 이름, 실행에 필요 없는 것). make_package.py 도 이 목록으로 묶음에서 뺍니다.
REPOS = {
    "webdesktop": ("webdesktop", ("tests/*", ".github/*", "make_package.py", "setup_exe/*", ".gitignore", ".gitattributes")),
    "Alm": ("Alm", ("tests/*", ".github/*", "webdesktop/*", "build_exe.py", ".gitignore", ".gitattributes", "projects/*")),
    "pcb-viewer": ("pcb-viewer", ("test/*", ".github/*", "examples/*", "docs/*", "package-lock.json", ".gitignore", ".gitattributes")),
    "allinonecode": ("allinonecode", ("test/*", ".github/*", ".gitignore", ".gitattributes")),
    "diaginfo": ("diaginfo", ("test/*", ".github/*", ".gitignore", ".gitattributes")),
    "eol-studio": ("eol-studio", ("test/*", ".github/*", ".gitignore", ".gitattributes")),
    "safety-analysis": ("safety-analysis", ("tests/*", ".github/*", ".gitignore", ".gitattributes")),
    "voice-history": ("voice-history", ("tests/*", ".github/*", ".gitignore", ".gitattributes")),
    "meeting-app": ("meeting-app", ("test/*", "Dockerfile", ".gitignore", ".gitattributes")),
    "swdfmea": ("swdfmea", ("tests/*", "docs/*", ".github/*", ".gitignore", ".gitattributes")),       # 프로젝트 데이터(projects/)는 저장소에 없어 그대로 남음
    "test-automation-studio": ("test-automation-studio", ()),      # TestAutoStudio/ 하나뿐. 그 안의 .gitignore 가 .venv · 설정 · 시험 결과를 가려 줘서 업데이트해도 남음
    "sw_ut_it": ("sw_ut_it", ("tests/*", ".gitattributes")),      # UT/IT Studio. 확정한 기대값(data/) · .venv 는 .gitignore 가 가려 줘서 업데이트해도 남음
    "git-studio": ("git-studio", ("tests/*", ".github/*", ".gitignore", ".gitattributes")),          # 설정 · 토큰은 사용자 폴더(~/.gitstudio)에 있어 그대로 남음
    "misrac-rule-checker": ("MisraCheck", ("tests/*", ".github/*", ".gitignore", ".gitattributes")),      # 프로젝트 목록 · 편차는 사용자 폴더(~/.misrac-rule-checker)에 있어 그대로 남음
}
PROGRAM = {"webdesktop": "launcher.py", "Alm": "ecualm", "pcb-viewer": "dist", "allinonecode": "web", "diaginfo": "dist", "eol-studio": "dist", "safety-analysis": "dadusafety",
           "voice-history": "recognizer.js", "meeting-app": "server", "swdfmea": "swdfmea", "git-studio": "gitstudio", "misrac-rule-checker": "misrac_checker", "test-automation-studio": "TestAutoStudio", "sw_ut_it": "app.py"}      # 이것이 있으면 '푼 폴더'
START_BAT = "@echo off\r\nrem ECU-ALM Suite: Web Desktop + ECU ALM + AllInOneDesign + AllInOneCode\r\ncd /d \"%~dp0webdesktop\"\r\ncall start_web_desktop.bat %*\r\n"
UPDATE_BAT = "@echo off\r\nrem ECU-ALM Suite: get the latest programs with git, then start\r\ncall \"%~dp0webdesktop\\get_suite.bat\"\r\n"


def sparse_patterns(skip: tuple) -> str:
    """빼는 목록 → git sparse-checkout 무늬 (모두 받되 이것들은 작업 폴더에 두지 않음)."""
    out = ["/*"]
    for p in skip:
        out.append("!/" + (p[:-1] if p.endswith("/*") else p))
    return "\n".join(out) + "\n"


class Git:
    def __init__(self, exe: str = "") -> None:
        self.exe = exe or os.environ.get("ECUALM_GIT") or "git"

    def run(self, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
        return subprocess.run([self.exe, *args], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")

    def out(self, *args: str, cwd: Path) -> str:
        r = self.run(*args, cwd=cwd)
        return r.stdout.strip() if r.returncode == 0 else ""


class Failed(Exception):
    pass


def must(r: subprocess.CompletedProcess, what: str) -> None:
    if r.returncode != 0:
        lines = [x for x in (r.stderr or r.stdout).strip().splitlines() if x.strip()]
        raise Failed(f"{what}: {' / '.join(lines[-3:]) if lines else r.returncode}")


def set_sparse(git: Git, d: Path, skip: tuple) -> bool:
    """빼는 목록을 git 에 알림. 목록이 바뀌었으면 True (그때만 작업 폴더에 다시 적용)."""
    must(git.run("config", "core.sparseCheckout", "true", cwd=d), "설정")
    # 빼는 폴더에 이 PC 의 파일(projects 의 프로젝트 등)이 있어도 git 이 그것을 자기 것으로 여기지 않게 (git 2.37+)
    git.run("config", "sparse.expectFilesOutsideOfPatterns", "true", cwd=d)
    info = Path(git.out("rev-parse", "--git-dir", cwd=d) or ".git")
    info = (info if info.is_absolute() else d / info) / "info"
    info.mkdir(parents=True, exist_ok=True)
    f, want = info / "sparse-checkout", sparse_patterns(skip).encode("utf-8")
    old = f.read_bytes() if f.is_file() else b""
    f.write_bytes(want)      # bytes: LF as written, on any Python (the text call takes no line-end option before 3.10)
    # 예전 판이 남긴 상태도 바로잡음: 빼는 폴더의 항목은 git 이 작업 폴더를 보지 않게 (skip-worktree)
    dirs = [p[:-2] for p in skip if p.endswith("/*")]
    if dirs and git.run("rev-parse", "-q", "--verify", "HEAD", cwd=d).returncode == 0:
        r = subprocess.run([git.exe, "ls-files", "-z", "--", *dirs], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if r.returncode == 0 and r.stdout:
            subprocess.run([git.exe, "update-index", "-z", "--skip-worktree", "--stdin"], cwd=d, input=r.stdout, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return old != want


def keeps_outside(git: Git) -> bool:
    """git 이 2.37 이상인가 (sparse.expectFilesOutsideOfPatterns 를 앎). 아니면 빼는 폴더를 잠깐 옆으로 치우는 옛 방식."""
    m = re.search(r"(\d+)\.(\d+)", git.out("--version", cwd=Path.cwd()))
    return bool(m) and (int(m.group(1)), int(m.group(2))) >= (2, 37)


ASIDE = "ecualm-aside.txt"      # .git 안: 잠깐 옆으로 치워 둔 폴더 목록 (중간에 꺼져도 다음 실행 때 되돌림)
KEEP = ".ecualm-keep"


KEPT = "ecualm-kept.txt"        # .git 안: 원격에서 지워지는 파일의 이 PC 사본 목록 (복사본, 원본은 그 자리에 그대로)


class keep_deleted:
    """빼는 폴더 안의 파일을 원격이 지우는 경우에만, 이 PC 에 있는 그 파일을 복사해 두었다가 사라졌으면 되돌림.
    옮기지 않고 복사하므로 ECU ALM 이 켜져 있어(파일을 쓰는 중이어도) 막히지 않음."""

    def __init__(self, git: Git, d: Path, skip: tuple) -> None:
        dirs = [p[:-2] for p in skip if p.endswith("/*")]
        out = git.out("diff", "--no-renames", "--name-only", "--diff-filter=D", "HEAD", "FETCH_HEAD", "--", *dirs, cwd=d) if dirs else ""
        self.d, self.paths = d, [p for p in out.splitlines() if p and (d / p).is_file()]

    def __enter__(self) -> None:
        put_back(self.d)
        if not self.paths:
            return
        (self.d / ".git" / KEPT).write_text("\n".join(self.paths) + "\n", encoding="utf-8")
        for rel in self.paths:
            shutil.copy2(self.d / rel, self.d / (rel + KEEP))

    def __exit__(self, *exc) -> None:
        put_back(self.d)


def put_back(d: Path) -> None:
    kept = d / ".git" / KEPT
    if kept.is_file():
        for rel in kept.read_text(encoding="utf-8").splitlines():
            tmp, orig = d / (rel + KEEP), d / rel
            if tmp.is_file():
                if orig.exists():
                    tmp.unlink()              # 그대로 남아 있으면 사본만 지움
                else:
                    orig.parent.mkdir(parents=True, exist_ok=True)
                    tmp.rename(orig)
        kept.unlink()
    rec = d / ".git" / ASIDE
    if not rec.is_file():
        return
    for rel in rec.read_text(encoding="utf-8").splitlines():
        tmp, orig = d / (rel + KEEP), d / rel
        if tmp.exists():
            if orig.exists():
                try:
                    orig.rmdir()              # 비어 있을 때만 지워짐
                except OSError:
                    raise Failed(f"되돌릴 자리에 다른 폴더가 있습니다. 직접 확인해 주세요: {orig} ← {tmp.name}")
            tmp.rename(orig)
    rec.unlink()


class set_aside:
    """git 이 작업 폴더를 바꾸는 동안, '빼는 폴더' 가운데 이 PC 에 실제로 있는 것(사용자의 projects 등)을 잠깐 옆으로 치움.
    그 폴더가 없으면 git 은 그 안에 아무것도 쓰지도 지우지도 않는다. 있으면, 저장소의 것과 내용이 같은 파일을 지우거나 새 판으로 바꿀 수 있다."""

    def __init__(self, d: Path, skip: tuple) -> None:
        self.d = d
        self.names = [p[:-2] for p in skip if p.endswith("/*") and (d / p[:-2]).is_dir()]

    def __enter__(self) -> None:
        put_back(self.d)
        if not self.names:
            return
        (self.d / ".git" / ASIDE).write_text("\n".join(self.names) + "\n", encoding="utf-8")
        for rel in self.names:
            try:
                (self.d / rel).rename(self.d / (rel + KEEP))
            except OSError:
                put_back(self.d)
                raise Failed(f"'{rel}' 폴더가 사용 중입니다. Web Desktop(ECU ALM)과 그 폴더를 연 창을 닫고 다시 실행해 주세요")

    def __exit__(self, *exc) -> None:
        put_back(self.d)


def sync_one(git: Git, root: Path, folder: str, base: str) -> str:
    """한 저장소. 한 줄 결과를 돌려주고, 못 하면 Failed."""
    name, skip = REPOS[folder]
    d, url = root / folder, f"{base.rstrip('/')}/{name}.git"
    if not (d / ".git").exists() or git.run("rev-parse", "-q", "--verify", "HEAD", cwd=d).returncode != 0:      # 없거나, 받다가 만 것
        if d.exists() and not (d / PROGRAM[folder]).exists() and any(x.name != ".git" for x in d.iterdir()):
            raise Failed(f"폴더가 있는데 {name} 이 아닙니다 (비우거나 옮겨 주세요): {d}")
        fresh = not (d / PROGRAM[folder]).exists()
        d.mkdir(parents=True, exist_ok=True)
        must(git.run("init", "-q", cwd=d), "git init")
        must(git.run("symbolic-ref", "HEAD", f"refs/heads/{BRANCH}", cwd=d), "git")
        if git.run("remote", "add", "origin", url, cwd=d).returncode != 0:
            must(git.run("remote", "set-url", "origin", url, cwd=d), "git remote")
        git.run("config", "remote.origin.promisor", "true", cwd=d)                    # 필요한 파일 내용만 받음 (서버가 지원할 때)
        git.run("config", "remote.origin.partialclonefilter", "blob:none", cwd=d)
        set_sparse(git, d, skip)
        must(git.run("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", BRANCH, cwd=d), "받기 실패 (네트워크 · GitHub 로그인 · 저장소 권한 확인)")
        if keeps_outside(git):
            must(git.run("checkout", "-q", "-f", "-B", BRANCH, "FETCH_HEAD", cwd=d), "풀기 실패")
        else:
            with set_aside(d, skip):
                must(git.run("checkout", "-q", "-f", "-B", BRANCH, "FETCH_HEAD", cwd=d), "풀기 실패")
        return ("받음 " if fresh else "git 으로 받는 폴더로 바꿈 (프로그램 파일만 새로) ") + git.out("log", "-1", "--format=%h %cs %s", cwd=d)[:70]
    if git.out("rev-parse", "--is-shallow-repository", cwd=d) != "true":
        branch = git.out("rev-parse", "--abbrev-ref", "HEAD", cwd=d)
        if branch != BRANCH or git.out("status", "--porcelain", "--untracked-files=no", cwd=d):
            return f"개발용 폴더라 건드리지 않음 (브랜치 {branch or '?'}{', 고친 파일 있음' if branch == BRANCH else ''})"
        old = git.out("rev-parse", "--short", "HEAD", cwd=d)
        must(git.run("pull", "-q", "--ff-only", "origin", BRANCH, cwd=d), "git pull 실패")
        new = git.out("rev-parse", "--short", "HEAD", cwd=d)
        return "최신 " + new if old == new else f"{old} → " + git.out("log", "-1", "--format=%h %cs %s", cwd=d)[:70]
    if git.out("remote", "get-url", "origin", cwd=d) != url and base != BASE:
        must(git.run("remote", "set-url", "origin", url, cwd=d), "git remote")
    put_back(d)
    patterns_changed = set_sparse(git, d, skip)
    old = git.out("rev-parse", "--short", "HEAD", cwd=d)
    must(git.run("fetch", "-q", "--depth", "1", "origin", BRANCH, cwd=d), "받기 실패 (네트워크 · GitHub 로그인 · 저장소 권한 확인)")
    if git.out("rev-parse", "HEAD", cwd=d) == git.out("rev-parse", "FETCH_HEAD", cwd=d):
        return "최신 " + old                                                             # 바뀐 것이 없으면 아무것도 건드리지 않음 (실행 중이어도 됨)
    legacy = not keeps_outside(git)
    with (set_aside(d, skip) if legacy else keep_deleted(git, d, skip)):
        if patterns_changed or legacy:
            git.run("read-tree", "-mu", "HEAD", cwd=d)                                  # 빼는 목록이 바뀌었으면 작업 폴더에 반영
        if git.run("reset", "-q", "--keep", "FETCH_HEAD", cwd=d).returncode != 0:
            changed = git.out("diff", "--name-only", "HEAD", cwd=d).splitlines()
            raise Failed("직접 고친 파일이 원격에서도 바뀌어 그대로 둠: " + ", ".join(changed[:5]) + (" …" if len(changed) > 5 else ""))
    new = git.out("rev-parse", "--short", "HEAD", cwd=d)
    return "최신 " + new if old == new else f"{old} → " + git.out("log", "-1", "--format=%h %cs %s", cwd=d)[:70]


SEED = "projects/seed.txt"      # Alm 저장소: 처음 받는 사람에게 함께 줄 프로젝트 이름 (한 줄에 하나)


SEED_MARK = "ecualm-seed.json"   # .git 안: 프로젝트마다 이 PC 가 받은 판(have)과 받지 않겠다고 한 판(declined). 판 = 저장소의 그 폴더 tree 해시
OLD_PROJECTS = "projects_old"    # 새 판으로 바꿀 때 이 PC 의 것을 옮겨 두는 곳 (지우지 않음)


def ask_on_console(name: str):
    """새 판으로 바꿀지: ECUALM_PROJECT_UPDATE=1/0 이면 그대로, 아니면 창에서 물음. 물을 수 없으면 None (알리기만 함)."""
    forced = os.environ.get("ECUALM_PROJECT_UPDATE", "")
    if forced in ("0", "1"):
        return forced == "1"
    try:
        if not sys.stdin or not sys.stdin.isatty():
            return None
        print(f"\n  저장소의 프로젝트 {name} 이(가) 이 PC 의 것과 다릅니다 (저장소 쪽이 바뀜).")
        print(f"  바꾸면 이 PC 의 {name} 은(는) Alm\\{OLD_PROJECTS}\\ 로 옮겨 두고(지우지 않음) 저장소의 것을 받습니다.")
        print("  ECU ALM 에서 이 프로젝트를 직접 고쳤다면 바꾸지 마세요: 고친 내용은 새 것에 들어 있지 않습니다.")
        return input(f"  {name} 을(를) 저장소의 것으로 바꿀까요? [y/N] ").strip().lower() in ("y", "yes", "ㅛ")
    except (EOFError, OSError):
        return None


def _same_as_repo(git: Git, alm: Path, name: str) -> bool:
    """이 PC 의 프로젝트 폴더에 저장소의 파일이 모두 같은 내용으로 있는가."""
    rows = [r.split(None, 3) for r in git.out("ls-tree", "-r", "HEAD", f"projects/{name}", cwd=alm).splitlines()]
    files = [(r[2], r[3]) for r in rows if len(r) == 4 and r[1] == "blob"]
    if not files or any(not (alm / rel).is_file() for _, rel in files):
        return False
    r = git.run("hash-object", "--no-filters", "--", *[rel for _, rel in files], cwd=alm)
    return r.returncode == 0 and r.stdout.split() == [h for h, _ in files]


def _extract_project(git: Git, alm: Path, name: str) -> None:
    r = subprocess.run([git.exe, "archive", "--format=zip", "HEAD", f"projects/{name}"], cwd=alm, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        raise Failed(r.stderr.decode("utf-8", "replace").strip().splitlines()[-1] if r.stderr.strip() else "git archive")
    with zipfile.ZipFile(io.BytesIO(r.stdout)) as z:
        files = [n for n in z.namelist() if not n.endswith("/")]
        bad = [n for n in files if not n.startswith(f"projects/{name}/") or ".." in n.split("/")]
        if bad or not files:
            raise Failed(f"받아들일 수 없는 경로: {bad[0]}" if bad else "저장소에 그 프로젝트가 없습니다")
        z.extractall(alm, members=files)


def seed_projects(git: Git, alm: Path, log, ask=ask_on_console) -> None:
    """Alm 저장소가 나눠 주는 프로젝트(projects/seed.txt 에 적힌 것).
    이 PC 에 없으면 꺼내 놓음. 있으면 그대로 두되, 저장소의 것이 이 PC 가 받은 뒤로 바뀌었으면 알리고 바꿀지 물음:
    바꾸면 이 PC 의 것은 지우지 않고 projects_old 로 옮김. 묻지 못하면(창이 없음) 알리기만 함. 같은 판은 한 번만 물음."""
    if git.out("rev-parse", "--is-shallow-repository", cwd=alm) != "true":
        return                                                # 개발용 clone: 저장소의 projects 가 그대로 있음
    mark_file = alm / ".git" / SEED_MARK
    try:
        marks = json.loads(mark_file.read_text(encoding="utf-8"))
        marks = marks if isinstance(marks, dict) else {}
    except (OSError, ValueError):
        marks = {}
    before = json.dumps(marks, sort_keys=True)
    pad = f"  {'':13s} "
    for name in git.out("show", "HEAD:" + SEED, cwd=alm).splitlines():
        name = name.strip()
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,60}", name):
            continue
        here, tree = alm / "projects" / name, git.out("rev-parse", "-q", "--verify", f"HEAD:projects/{name}", cwd=alm)
        rec = marks.get(name) if isinstance(marks.get(name), dict) else {}
        try:
            if not here.exists():
                _extract_project(git, alm, name)
                marks[name] = {"have": tree}
                log(f"{pad}프로젝트 받음: {name}")
                continue
            if not tree or rec.get("have") == tree:
                continue
            if not rec.get("have") and _same_as_repo(git, alm, name):
                marks[name] = {"have": tree}
                continue
            how = "받으려면 Update 창에서 y, 또는 set ECUALM_PROJECT_UPDATE=1 뒤에 Update.bat"
            forced = os.environ.get("ECUALM_PROJECT_UPDATE", "") == "1"
            if rec.get("declined") == tree and not forced:
                log(f"{pad}저장소의 프로젝트 {name} 이(가) 바뀌어 있음 (이 PC 의 것을 그대로 씀. 받으려면 set ECUALM_PROJECT_UPDATE=1 뒤에 Update.bat)")
                continue
            yes = ask(name)
            if yes is None:
                log(f"{pad}저장소의 프로젝트 {name} 이(가) 바뀌어 있음 (이 PC 의 것을 그대로 씀. {how})")
                continue
            if not yes:
                marks[name] = {**rec, "declined": tree}
                log(f"{pad}프로젝트 {name}: 이 PC 의 것을 그대로 씀")
                continue
            old = alm / OLD_PROJECTS
            old.mkdir(exist_ok=True)
            kept = old / f"{name}_{time.strftime('%Y%m%d-%H%M%S')}"
            try:
                here.rename(kept)
            except OSError:
                raise Failed("폴더가 사용 중입니다. Web Desktop(ECU ALM)을 닫고 Update.bat 을 다시 실행해 주세요")
            try:
                _extract_project(git, alm, name)
            except (Failed, zipfile.BadZipFile, OSError):
                if here.exists():
                    shutil.rmtree(here, ignore_errors=True)
                kept.rename(here)                             # 받지 못했으면 이 PC 의 것을 제자리에
                raise
            marks[name] = {"have": tree}
            log(f"{pad}프로젝트 새로 받음: {name} (이 PC 에 있던 것은 Alm\\{OLD_PROJECTS}\\{kept.name} 에 그대로 있음)")
        except (Failed, zipfile.BadZipFile, OSError) as e:
            log(f"{pad}[!] 프로젝트 {name} 을(를) 받지 못함: {e}")
    if json.dumps(marks, sort_keys=True) != before:
        try:
            mark_file.write_text(json.dumps(marks, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass


_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,60}")


def added_since_start(root: Path) -> dict:
    """방금 받은 webdesktop 의 목록에는 있고 지금 돌고 있는 이 프로그램의 목록에는 없는 툴: {폴더: (저장소, 빼는 것, 프로그램 표시)}.
    새 파일을 실행하지 않고 REPOS · PROGRAM 두 표만 글자 그대로 읽음. 읽을 수 없거나 모양이 다르면 빈 것."""
    try:
        tree = ast.parse((root / "webdesktop" / "suite_sync.py").read_text(encoding="utf-8"))
        found = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and getattr(node.targets[0], "id", "") in ("REPOS", "PROGRAM"):
                found[node.targets[0].id] = ast.literal_eval(node.value)
        repos, program = found["REPOS"], found["PROGRAM"]
    except (OSError, SyntaxError, ValueError, KeyError):
        return {}
    out = {}
    for folder, entry in repos.items() if isinstance(repos, dict) and isinstance(program, dict) else ():
        if folder in REPOS:
            continue
        ok = (isinstance(folder, str) and _NAME.fullmatch(folder) and isinstance(entry, tuple) and len(entry) == 2 and isinstance(entry[0], str)
              and _NAME.fullmatch(entry[0]) and isinstance(entry[1], tuple) and all(isinstance(x, str) and ".." not in x and not x.startswith(("/", "\\")) for x in entry[1])
              and isinstance(program.get(folder), str) and _NAME.fullmatch(program[folder]))
        if ok:
            out[folder] = (entry[0], entry[1], program[folder])
    return out


def sync(root: Path, base: str = "", git: Git | None = None, log=print, ask=ask_on_console) -> bool:
    git = git or Git()
    base = base or os.environ.get("ECUALM_GIT_BASE") or BASE
    try:
        if git.run("--version").returncode != 0:
            raise OSError
    except OSError:
        log("git 을 찾을 수 없습니다. https://git-scm.com/download/win 에서 설치한 뒤 다시 실행해 주세요.")
        return False
    root.mkdir(parents=True, exist_ok=True)
    ok = True
    todo = list(REPOS)
    while todo:
        folder = todo.pop(0)
        try:
            log(f"  {folder:13s} {sync_one(git, root, folder, base)}")
            if folder == "Alm":
                seed_projects(git, root / folder, log, ask)
            if folder == "webdesktop":                   # 방금 받은 목록에 새 툴이 있으면 이번 실행에서 함께 받음 (두 번 돌리지 않아도 되게)
                for new, (name, skip, prog) in added_since_start(root).items():
                    REPOS[new], PROGRAM[new] = (name, skip), prog
                    todo.append(new)
        except Failed as e:
            ok = False
            log(f"  {folder:13s} [!] {e}")
        except Exception as e:                      # 한 저장소에서 뜻밖의 오류가 나도 나머지는 계속
            ok = False
            log(f"  {folder:13s} [!] 오류: {type(e).__name__}: {e}")
    for name, body in (("Start.bat", START_BAT), ("Update.bat", UPDATE_BAT)):
        if not (root / name).exists() or name == "Update.bat":
            (root / name).write_bytes(body.encode("ascii"))
    return ok


# ---------------------------------------------------------------- 필요한 프로그램 · 라이브러리 (받은 뒤)
NODE_WINGET = ["winget", "install", "-e", "--id", "OpenJS.NodeJS.LTS", "--source", "winget",
               "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"]


def node_ok(node: str) -> bool:
    import launcher
    return bool(node) and launcher.node_version(node) >= 20


def prepare(root: Path, auto: bool, log=print, run=subprocess.run) -> bool:
    """받은 프로그램이 돌아가게: ECU ALM 의 Python 라이브러리(.venv), 회의 앱의 Node.js 20+ 와 라이브러리(npm ci).
    auto 이면 없는 Node.js 를 winget 으로 설치 (get_suite.bat 이 ECUALM_AUTO_INSTALL=1 로 켬). 못 한 것은 [!] 로 알리고 False."""
    sys.path.insert(0, str(root / "webdesktop"))
    try:
        import launcher
    except Exception as e:  # noqa: BLE001 - webdesktop 을 받지 못했으면 할 수 없음
        log(f"  {'준비':13s} [!] 런처를 불러오지 못함: {e}")
        return False
    ok = True
    alm = root / "Alm"
    if launcher.is_alm_dir(alm):
        if launcher.bundled_python(alm):
            log(f"  {'ECU ALM 준비':13s} 묶음에 든 Python 을 씀 (설치 없음)")
        else:
            py = alm / ".venv" / ("Scripts/python.exe" if launcher.IS_WIN else "bin/python")
            if py.is_file() and launcher.alm_libs_ok(alm, py):
                log(f"  {'ECU ALM 준비':13s} 라이브러리 그대로")
            else:
                log(f"  {'ECU ALM 준비':13s} 라이브러리 설치 중… (처음 한 번, 몇 분)")
                msgs = []
                with open(launcher.LOG, "w", encoding="utf-8", errors="replace") as f:
                    done = launcher.prepare_alm(alm, py, f, lambda st, m: msgs.append((st, m)))
                if done:
                    log(f"  {'':13s} 라이브러리 설치함")
                else:
                    ok = False
                    log(f"  {'':13s} [!] {msgs[-1][1] if msgs else '설치하지 못함'} (로그: webdesktop\\alm.log)")
    meet = root / "meeting-app"
    if launcher.is_meet_dir(meet):
        node = launcher.find_node()
        if not node_ok(node) and auto and launcher.IS_WIN and shutil.which("winget"):
            log(f"  {'회의 준비':13s} Node.js LTS 설치 중… (winget, 관리자 확인 창이 뜰 수 있음)")
            r = run(NODE_WINGET)
            node = launcher.find_node()
            if not node_ok(node):
                log(f"  {'':13s} [!] Node.js 를 설치하지 못함 (winget 코드 {getattr(r, 'returncode', '?')})")
        if not node_ok(node):
            ok = False
            log(f"  {'회의 준비':13s} [!] Node.js 20 이상이 없어 회의는 쓸 수 없습니다. 설치: "
                + (" ".join(NODE_WINGET[:7]) if launcher.IS_WIN else "https://nodejs.org"))
        elif launcher.meet_libs_ok(meet):
            log(f"  {'회의 준비':13s} Node.js · 라이브러리 그대로")
        else:
            log(f"  {'회의 준비':13s} 라이브러리 받는 중… (npm)")
            with open(launcher.MEET_LOG, "w", encoding="utf-8", errors="replace") as f:
                err = launcher.install_meet_libs(meet, node, f)
            if err:
                ok = False
                log(f"  {'':13s} [!] {err}")
            else:
                log(f"  {'':13s} 라이브러리 받음")
    return ok


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    print(f"ECU-ALM Suite: {root}")
    ok = sync(root)
    if "--no-prepare" not in sys.argv:
        print("필요한 프로그램 · 라이브러리:")
        ok = prepare(root, os.environ.get("ECUALM_AUTO_INSTALL") == "1") and ok
    print("끝났습니다." if ok else "끝났지만 [!] 표시된 것은 하지 못했습니다 (나머지는 최신 · 준비됨).")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
