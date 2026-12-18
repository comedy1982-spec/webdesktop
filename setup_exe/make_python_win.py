#!/usr/bin/env python3
"""Windows x64 용 Python 폴더 만들기 (라이브러리 포함): 묶음에 넣으면 PC 에 Python 을 설치하지 않아도 됩니다.

  python make_python_win.py --requirements ../../Alm/requirements.txt --out build/python

어느 OS 에서나 됩니다. Python 은 conda-forge 의 win-64 패키지(공식 빌드, sha256 확인)에서, 라이브러리는 PyPI 의 Windows 휠에서 받습니다.
받은 것의 이름 · 버전 · 라이선스 · sha256 은 <out>/PYTHON_SOURCES.txt 에 남깁니다.  필요: pip install zstandard
"""
from __future__ import annotations

import argparse
import bz2
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

CHANNEL = "https://conda.anaconda.org/conda-forge/win-64/"
# python 이 불러 쓰는 것만: C 런타임, 압축, 암호(ssl), sqlite, ffi(ctypes), expat. tk 는 넣지 않음.
NEEDS = ("libpython", "vc14_runtime", "bzip2", "libexpat", "libffi", "liblzma", "libsqlite", "libzlib", "openssl")
ROOT_FILES = "python.exe pythonw.exe python3.dll python{xy}.dll vcruntime140.dll vcruntime140_1.dll msvcp140.dll zlib.dll LICENSE_PYTHON.txt"
PYD_DLLS = "ffi-8 libbz2 libcrypto-3-x64 libssl-3-x64 libexpat liblzma sqlite3 zlib"      # .pyd 옆에 두면 PATH 없이 찾음
SKIP = shutil.ignore_patterns("__pycache__", "*.pdb", "_tkinter*", "tcl*", "tk*", "test", "idlelib", "tkinter", "turtledemo", "lib2to3", "site-packages")


def ver(v: str) -> list:
    return [int(x) if x.isdigit() else 0 for x in re.split(r"[._]", v)]


def spec_ok(version: str, spec: str) -> bool:
    """conda 의 '>=1.0.8,<2.0a0' 같은 조건."""
    for part in spec.split(","):
        m = re.match(r"(>=|<=|==|<|>)?\s*([0-9][0-9A-Za-z.]*)", part.strip())
        if not m:
            continue
        op, want = m.group(1) or "==", ver(re.sub(r"a0$", "", m.group(2)))
        have = ver(version)
        if (op == ">=" and have < want) or (op == "<" and have >= want) or (op == "<=" and have > want) or (op == ">" and have <= want) \
                or (op == "==" and have[:len(want)] != want):
            return False
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="Windows x64 용 Python 폴더 (라이브러리 포함)")
    ap.add_argument("--out", required=True, help="만들 폴더 (없어야 함)")
    ap.add_argument("--requirements", action="append", default=[], help="넣을 라이브러리 목록 (requirements.txt, 여러 번 가능)")
    ap.add_argument("--version", default="3.12", help="Python 버전 (기본 3.12)")
    a = ap.parse_args()
    try:
        import zstandard
    except ImportError:
        raise SystemExit("pip install zstandard 가 필요합니다 (.conda 패키지를 푸는 데 씀)")
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"이미 있습니다 (지우거나 다른 이름으로): {out}")
    xy = a.version.replace(".", "")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        print("conda-forge 목록 받는 중…")
        repo = json.loads(bz2.decompress(urllib.request.urlopen(CHANNEL + "repodata.json.bz2", timeout=120).read()))["packages.conda"]

        def best(name: str, spec: str = "", build: str = "") -> tuple:
            c = [(f, r) for f, r in repo.items() if r["name"] == name and (not spec or spec_ok(r["version"], spec)) and (not build or r["build"] == build)]
            if not c:
                raise SystemExit(f"conda-forge 에 맞는 패키지가 없습니다: {name} {spec} {build}")
            return max(c, key=lambda x: (ver(x[1]["version"]), x[1]["build_number"]))

        py = max(((f, r) for f, r in repo.items() if r["name"] == "python" and r["version"].startswith(a.version + ".") and "cpython" in r["build"]),
                 key=lambda x: (ver(x[1]["version"]), x[1]["build_number"]))
        deps = {d.split()[0]: d.split()[1:] for d in py[1]["depends"]}
        want = [py] + [best(n, deps[n][0] if deps.get(n) else "", deps[n][1] if len(deps.get(n, [])) > 1 else "") for n in NEEDS if n in deps]
        prefix, sources = tmp / "prefix", []
        for f, r in want:
            body = urllib.request.urlopen(CHANNEL + f, timeout=300).read()
            if hashlib.sha256(body).hexdigest() != r["sha256"]:
                raise SystemExit(f"받은 파일의 sha256 이 목록과 다릅니다: {f}")
            print(f"  {f}  {len(body) / 1e6:.1f} MB")
            sources.append(f"{r['name']} {r['version']} ({r.get('license', '?')})  conda-forge win-64  {f}  sha256 {r['sha256']}")
            with zipfile.ZipFile(io.BytesIO(body)) as z:
                for n in z.namelist():
                    if n.startswith("pkg-") and n.endswith(".tar.zst"):
                        raw = zstandard.ZstdDecompressor().decompressobj().decompress(z.read(n))
                        with tarfile.open(fileobj=io.BytesIO(raw)) as t:
                            t.extractall(prefix, filter="data")
        out.mkdir(parents=True)
        for n in ROOT_FILES.format(xy=xy).split():
            shutil.copy2(prefix / n, out / n)
        shutil.copytree(prefix / "DLLs", out / "DLLs", ignore=SKIP)
        for n in PYD_DLLS.split():
            shutil.copy2(prefix / "Library" / "bin" / (n + ".dll"), out / "DLLs" / (n + ".dll"))
        shutil.copytree(prefix / "Lib", out / "Lib", ignore=SKIP)
        site = out / "Lib" / "site-packages"
        site.mkdir()
    for req in a.requirements:
        print(f"라이브러리 (Windows 휠): {req}")
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--no-warn-conflicts", "--platform", "win_amd64",
                            "--python-version", a.version, "--implementation", "cp", "--abi", "cp" + xy, "--abi", "abi3", "--abi", "none",
                            "--only-binary=:all:", "--target", str(site), "-r", req])
        if r.returncode != 0:
            raise SystemExit("라이브러리를 받지 못했습니다")
    libs = sorted(f"{d.name[:-10].replace('-', ' ', 1)}  PyPI win_amd64" for d in site.glob("*.dist-info"))
    (out / "PYTHON_SOURCES.txt").write_text("\n".join(sources + libs) + "\n", encoding="utf-8")
    n = sum(1 for f in out.rglob("*") if f.is_file())
    print(f"{out}  ({n} files, {sum(f.stat().st_size for f in out.rglob('*') if f.is_file()) / 1e6:.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
