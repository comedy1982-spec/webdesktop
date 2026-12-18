#!/usr/bin/env python3
"""배포 묶음(zip)을 실행 파일 하나로: ECU-ALM-Suite-Setup-<날짜>.exe = 풀어 주는 작은 프로그램(stub.c) + zip.

  python make_python_win.py --requirements ../../Alm/requirements.txt --out build/python      (Windows 용 Python + 라이브러리)
  python ../make_package.py --python build/python --project DADU=... --out build              (묶음 zip)
  python make_setup_exe.py build/ECU-ALM-Suite-<날짜>.zip                                     (실행 파일)

어느 OS 에서나 만들 수 있습니다. 필요한 것은 pip 로 받습니다:
  - ziglang (pip): Windows 실행 파일을 만드는 C 컴파일러
  - zlib 1.2.11 소스(inflate, minizip unzip): pyminizip 의 소스 배포본에 들어 있는 것을 씁니다 (--zlib 폴더로 직접 줘도 됨)
서명되지 않은 실행 파일이라 Windows 가 처음 실행할 때 경고합니다("추가 정보 → 실행"). 사내 배포는 코드 서명을 권합니다.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ZLIB = ("inflate.c", "inffast.c", "inftrees.c", "crc32.c", "adler32.c", "zutil.c")
MINIZIP = ("unzip.c", "ioapi.c", "iowin32.c")


def zlib_source(tmp: Path) -> Path:
    """zlib 소스 폴더: pyminizip 소스 배포본(PyPI)에서 꺼냄."""
    subprocess.run([sys.executable, "-m", "pip", "download", "pyminizip==0.2.6", "--no-binary", ":all:", "--no-deps", "-q", "-d", str(tmp / "sd")], check=True)
    with tarfile.open(next((tmp / "sd").glob("pyminizip-*.tar.gz"))) as t:
        t.extractall(tmp / "src", filter="data")
    return next((tmp / "src").glob("pyminizip-*/zlib-*"))


def build_stub(zlib: Path, out: Path) -> None:
    for f in ZLIB:
        if not (zlib / f).is_file():
            raise SystemExit(f"zlib 소스가 아닙니다 ({f} 없음): {zlib}")
    mz = zlib / "contrib" / "minizip"
    cmd = [sys.executable, "-m", "ziglang", "cc", "-target", "x86_64-windows-gnu", "-O2", "-s", "-municode", "-w",
           "-DNOUNCRYPT", "-DWINAPI_FAMILY_ONE_PARTITION(a,b)=0", f"-I{zlib}", f"-I{mz}", "-o", str(out), str(HERE / "stub.c"),
           *[str(mz / f) for f in MINIZIP], *[str(zlib / f) for f in ZLIB], "-lole32", "-lshell32", "-luuid", "-luser32"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not out.is_file():
        raise SystemExit("실행 파일을 만들지 못했습니다 (pip install ziglang 이 되어 있나요?):\n" + r.stderr[-2000:])


def main() -> int:
    ap = argparse.ArgumentParser(description="배포 묶음 zip → 실행 파일 하나 (Windows x64)")
    ap.add_argument("zip", help="make_package.py 가 만든 ECU-ALM-Suite-<날짜>.zip")
    ap.add_argument("--out", help="만들 .exe (기본: zip 옆의 ECU-ALM-Suite-Setup-<날짜>.exe)")
    ap.add_argument("--zlib", help="zlib 1.2.x 소스 폴더 (없으면 PyPI 의 pyminizip 소스 배포본에서 꺼냄)")
    a = ap.parse_args()
    src = Path(a.zip)
    with zipfile.ZipFile(src) as z:
        names = z.namelist()
        if not names or any(not n.startswith("ECU-ALM-Suite/") for n in names) or "ECU-ALM-Suite/Start.bat" not in names:
            raise SystemExit(f"make_package.py 가 만든 묶음이 아닙니다: {src}")
        if z.testzip():
            raise SystemExit(f"묶음이 손상되었습니다: {src}")
    out = Path(a.out) if a.out else src.with_name(src.stem.replace("ECU-ALM-Suite", "ECU-ALM-Suite-Setup") + ".exe")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        stub = tmp / "stub.exe"
        build_stub(Path(a.zlib) if a.zlib else zlib_source(tmp), stub)
        with open(out, "wb") as f:                      # 프로그램 뒤에 zip 을 그대로 붙임: unzip 이 앞에 붙은 길이를 알아서 건너뜀
            f.write(stub.read_bytes())
            with open(src, "rb") as zf:
                shutil.copyfileobj(zf, f)
        print(f"stub {stub.stat().st_size / 1e3:.0f} kB + zip {src.stat().st_size / 1e6:.0f} MB")
    with zipfile.ZipFile(out) as z:                       # 붙인 뒤에도 zip 으로 읽히는지 (7-Zip 등으로도 열 수 있음)
        assert len(z.namelist()) == len(names)
    print(f"{out}  ({out.stat().st_size / 1e6:.0f} MB, {len(names)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
