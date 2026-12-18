#!/usr/bin/env python3
"""ECU-ALM Suite 를 git 으로 받고 최신으로 맞춤 (가벼운 배포: 큰 설치 파일 대신 저장소에서 바뀐 것만).

  python suite_sync.py [묶음 폴더]        기본: 이 파일이 있는 webdesktop 의 윗 폴더

묶음 폴더 아래의 네 저장소(webdesktop, Alm, pcb-viewer, allinonecode)를 하나씩:
  - 없으면            받음 (최신 한 벌만, 실행에 쓰는 파일만: 테스트 · 예제 · 문서 · 샘플 프로젝트는 받지 않음)
  - 이렇게 받은 것이면  최신으로 (직접 고친 파일이 원격에서도 바뀌었으면 그 저장소는 그대로 두고 알림)
  - 설치 파일(Setup.exe · zip)로 푼 폴더면  git 으로 받는 폴더로 바꿈 (프로그램 파일만 새로, 프로젝트 · 계정 · 설정은 그대로)
  - 개발용으로 직접 clone 한 폴더면  main 이고 고친 것이 없을 때만 git pull, 아니면 건드리지 않음

git 이 설치되어 있고 GitHub 에 로그인되어 있어야 합니다 (비공개 저장소라 처음 받을 때 로그인 창이 뜸).
Python 과 라이브러리는 받지 않습니다: PC 의 Python 이나 설치 파일이 넣어 둔 python\\ 폴더를 씁니다.
  ECUALM_GIT_BASE  저장소 주소 앞부분 (기본 https://github.com/comedy1982-spec)
  ECUALM_GIT       git 실행 파일 (기본 PATH 의 git)
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

BASE = "https://github.com/comedy1982-spec"
BRANCH = "main"
# 폴더 이름 → (저장소 이름, 실행에 필요 없는 것). make_package.py 도 이 목록으로 묶음에서 뺍니다.
REPOS = {
    "webdesktop": ("webdesktop", ("tests/*", ".github/*", "make_package.py", "setup_exe/*", ".gitignore", ".gitattributes")),
    "Alm": ("Alm", ("tests/*", ".github/*", "webdesktop/*", "build_exe.py", ".gitignore", ".gitattributes", "projects/*")),
    "pcb-viewer": ("pcb-viewer", ("test/*", ".github/*", "examples/*", "docs/*", "package-lock.json", ".gitignore", ".gitattributes")),
    "allinonecode": ("allinonecode", ("test/*", ".github/*", ".gitignore", ".gitattributes")),
}
PROGRAM = {"webdesktop": "launcher.py", "Alm": "ecualm", "pcb-viewer": "dist", "allinonecode": "web"}      # 이것이 있으면 '푼 폴더'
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


def set_sparse(git: Git, d: Path, skip: tuple) -> None:
    must(git.run("config", "core.sparseCheckout", "true", cwd=d), "설정")
    info = Path(git.out("rev-parse", "--git-dir", cwd=d) or ".git")
    info = (info if info.is_absolute() else d / info) / "info"
    info.mkdir(parents=True, exist_ok=True)
    (info / "sparse-checkout").write_bytes(sparse_patterns(skip).encode("utf-8"))      # bytes: LF as written, on any Python (the text call takes no line-end option before 3.10)


ASIDE = "ecualm-aside.txt"      # .git 안: 잠깐 옆으로 치워 둔 사용자 파일 목록 (중간에 꺼져도 다음 실행 때 되돌림)


def put_back(d: Path) -> None:
    rec = d / ".git" / ASIDE
    if not rec.is_file():
        return
    for rel in rec.read_text(encoding="utf-8").splitlines():
        tmp, orig = d / (rel + ".ecualm-keep"), d / rel
        if tmp.exists():
            if orig.exists():
                orig.unlink()                 # git 이 그사이 풀어 놓은 원격 판: 사용자의 것이 우선
            tmp.rename(orig)
    rec.unlink()


def update_keeping_skipped(git: Git, d: Path, skip: tuple) -> bool:
    """reset --keep 이 막혔을 때: 막은 파일이 모두 '빼는 폴더' 안의 사용자 파일(예: 푼 폴더에 있던 projects/…)이면
    그 파일들을 잠깐 옆으로 치우고 맞춘 뒤 되돌려 놓음. 프로그램 파일을 고친 것이 섞여 있으면 False (아무것도 안 함)."""
    dirs = tuple(p[:-1] for p in skip if p.endswith("/*"))
    changed = [x.split(None, 1)[-1].strip('"') for x in git.out("status", "--porcelain", "--untracked-files=no", cwd=d).splitlines()]
    upstream = set(git.out("diff", "--name-only", "HEAD", "FETCH_HEAD", cwd=d).splitlines())
    block = [f for f in changed if f in upstream]
    if not block or any(not f.startswith(dirs) for f in block):
        return False
    (d / ".git" / ASIDE).write_text("\n".join(block) + "\n", encoding="utf-8")
    try:
        for rel in block:
            try:
                (d / rel).rename(d / (rel + ".ecualm-keep"))
            except OSError:
                raise Failed(f"파일이 사용 중입니다. ECU ALM(Web Desktop)을 닫고 다시 실행해 주세요: {rel}")
        git.run("read-tree", "-mu", "HEAD", cwd=d)
        must(git.run("reset", "-q", "--keep", "FETCH_HEAD", cwd=d), "맞추기 실패")
    finally:
        put_back(d)
    return True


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
    set_sparse(git, d, skip)
    old = git.out("rev-parse", "--short", "HEAD", cwd=d)
    must(git.run("fetch", "-q", "--depth", "1", "origin", BRANCH, cwd=d), "받기 실패 (네트워크 · GitHub 로그인 · 저장소 권한 확인)")
    r = git.run("reset", "-q", "--keep", "FETCH_HEAD", cwd=d)
    if r.returncode != 0 and not update_keeping_skipped(git, d, skip):
        changed = git.out("status", "--porcelain", "--untracked-files=no", cwd=d).splitlines()
        raise Failed("직접 고친 파일이 원격에서도 바뀌어 그대로 둠: " + ", ".join(x.split(None, 1)[-1] for x in changed[:5]) + (" …" if len(changed) > 5 else ""))
    git.run("read-tree", "-mu", "HEAD", cwd=d)                                          # 빼는 목록이 바뀌었으면 반영
    new = git.out("rev-parse", "--short", "HEAD", cwd=d)
    return "최신 " + new if old == new else f"{old} → " + git.out("log", "-1", "--format=%h %cs %s", cwd=d)[:70]


def sync(root: Path, base: str = "", git: Git | None = None, log=print) -> bool:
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
    for folder in REPOS:
        try:
            log(f"  {folder:13s} {sync_one(git, root, folder, base)}")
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


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    print(f"ECU-ALM Suite: {root}")
    ok = sync(root)
    print("끝났습니다." if ok else "끝났지만 [!] 표시된 저장소는 그대로입니다 (나머지는 최신).")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
