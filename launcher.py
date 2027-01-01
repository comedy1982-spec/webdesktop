#!/usr/bin/env python3
"""Web Desktop launcher.

웹 데스크톱(index.html)을 http://localhost:8000 으로 띄우고,
브라우저가 직접 할 수 없는 일(ECU ALM 서버 켜기/끄기)을 대신 해 줍니다.

  python launcher.py                 # 기본: 127.0.0.1:8000
  python launcher.py --port 8000 --alm-dir C:\\work\\Alm

ECU ALM 폴더는 다음 순서로 찾습니다.
  1) --alm-dir 옵션   2) 환경 변수 ECUALM_DIR   3) launcher.json 의 alm_dir
  4) 이 폴더 옆의 Alm / alm / ECU-ALM 폴더
웹 데스크톱의 ECU ALM 창에서 폴더 경로를 입력해 저장할 수도 있습니다(launcher.json).

AllInOneDesign(pcb-viewer 저장소)도 같은 방식으로 찾아 /aod/ 에서 제공합니다.
  1) --aod-dir 옵션   2) 환경 변수 AOD_DIR   3) launcher.json 의 aod_dir
  4) 이 폴더 옆의 pcb-viewer / AllInOneDesign / AllinOneDesign 폴더
AllInOne 페이지가 쓰는 /alm/* (ECU-ALM 패키지 주고받기)과 /v1/messages (AI) 도 런처가 대신 처리합니다.
바탕화면 위젯이 보여 줄 ECU ALM 의 알림 · 일정 · 단계 수는 GET /alm/widgets 로 추려서 줍니다.

AllInOneCode(allinonecode 저장소)도 같은 방식으로 찾아 /aic/ 에서 제공합니다 (web/·src/·samples/ 만).
  1) --aic-dir 옵션   2) 환경 변수 AIC_DIR   3) launcher.json 의 aic_dir
  4) 이 폴더 옆의 allinonecode / AllInOneCode 폴더
AI 비서는 SW DFMEA 를 /dfmea/api/* 로 (정해 둔 경로만), DiagStudio 결과를 /alm/diag/import 로 넘깁니다.
AllInOneCode 화면의 ECU-ALM 연결은 /aic/alm/* 로 들어와 /alm/* 와 같이 처리합니다 (SW 코드 패키지 swpkg).

DiagStudio(diaginfo 저장소, 전 이름 진단 임계 툴)는 /diag/ 에서 제공합니다 (빌드된 화면 dist/index.html 한 파일).
  1) --diag-dir 옵션   2) 환경 변수 DIAG_DIR   3) launcher.json 의 diag_dir   4) 이 폴더 옆의 diaginfo 폴더
EOL 스튜디오(eol-studio 저장소)는 /eol/ 에서 제공합니다 (빌드된 화면 dist/index.html 한 파일). 화면은 /alm/hwpkg · /alm/hwpkg/design 으로 ECU ALM 의 요구사항과 받아 둔 설계 결과를 읽습니다.
  1) --eol-dir 옵션   2) 환경 변수 EOL_DIR   3) launcher.json 의 eol_dir   4) 이 폴더 옆의 eol-studio / eolstudio 폴더
안전 분석(safety-analysis 저장소)은 /safety/ 에서 제공합니다 (web/ 의 화면 두 파일: 안전 목표 워크시트, 차량 3D).
  1) --safety-dir 옵션   2) 환경 변수 SAFETY_DIR   3) launcher.json 의 safety_dir   4) 이 폴더 옆의 safety-analysis 폴더
  ECU ALM 에는 안전 목표(SG) · 고장 분석(SA) 기록만 /alm/safety 로 읽고 /alm/safety/import 로 한 번에 넣습니다 (예전 ECU ALM 에는 /alm/safety/save 로 하나씩).
ECU ALM 이 분석 도구에 내려보내는 입력은 GET /alm/handdown/safety (요구사항 · 아키텍처) · /alm/handdown/diag (FTTI · 진단 사양) 로 읽고,
  받았다는 것은 POST /alm/handdown/taken 으로 알립니다 (ECU ALM 이 그 뒤에 바뀐 것을 알려 주려고 적어 둠. 항목은 바뀌지 않음).
음성 기록(voice-history 저장소)은 /voice/ 에서 제공합니다 (화면 파일만, Node 필요 없음).
  1) --voice-dir 옵션   2) 환경 변수 VOICE_DIR   3) launcher.json 의 voice_dir   4) 이 폴더 옆의 voice-history 폴더
회의(meeting-app 저장소)는 Node.js 서버라서, 회의 창을 처음 열 때 런처가 http://localhost:8780 에 켭니다.
  1) --meet-dir 옵션   2) 환경 변수 MEET_DIR   3) launcher.json 의 meet_dir   4) 이 폴더 옆의 meeting-app 폴더
  Node.js 20 이상이 있어야 하고, 처음 한 번 npm 으로 라이브러리(ws 등)를 받습니다. 데이터는 그 폴더의 data/ 에 남습니다.
  이 PC 에서만 들어오게(127.0.0.1) 켭니다. 다른 PC 와 회의하려면 HTTPS 가 필요합니다 (meeting-app 의 README).

SW DFMEA 워크벤치(swdfmea 저장소)는 표준 라이브러리만 쓰는 Python 서버라서, 그 창을 처음 열 때 런처가
http://localhost:8790 에 켭니다 (받을 라이브러리 없음). 폴더: --dfmea-dir, 환경 변수 DFMEA_DIR, launcher.json 의
dfmea_dir, 이 폴더 옆의 swdfmea 폴더 순. 프로젝트 데이터는 그 폴더의 projects/ 에 둡니다.

GitStudio(git-studio 저장소)도 표준 라이브러리와 git 명령만 쓰는 Python 서버라서, 그 창을 처음 열 때 런처가
http://localhost:8770 에 켭니다. 폴더: --gitstudio-dir, 환경 변수 GITSTUDIO_DIR, launcher.json 의 gitstudio_dir,
이 폴더 옆의 git-studio 폴더 순. ECU ALM 주소를 넘겨 주고, 로그인은 브라우저의 ECU ALM 로그인을 그대로 씁니다.

MISRA C Rule Checker(misrac-rule-checker 저장소)도 받을 것이 없는 Python 서버라서, MISRA C 검사 창을 처음 열 때 런처가
http://localhost:8795 에 켭니다. 폴더: --misra-dir, 환경 변수 MISRA_DIR, launcher.json 의 misra_dir,
이 폴더 옆의 misrac-rule-checker · MisraCheck 폴더 순. GitHub 저장소 이름은 MisraCheck.

TestAutoStudio(test-automation-studio 저장소의 TestAutoStudio 폴더)는 Flask 로 된 웹 대시보드(swts_web_server.py)라서,
그 창을 처음 열 때 런처가 http://localhost:5000 에 켭니다 (이 PC 에서만 들어오게 127.0.0.1). 폴더: --tas-dir, 환경 변수 TAS_DIR,
launcher.json 의 tas_dir, 이 폴더 옆의 test-automation-studio\\TestAutoStudio · TestAutoStudio 순.
  Python 은 그 폴더의 .venv → 런처의 Python (라이브러리가 이미 있으면) 순으로 쓰고, 둘 다 없으면 .venv 를 만들어
  requirements.txt 를 설치합니다. 그 포트에 이미 TestAutoStudio 가 켜져 있으면 (run_web.bat) 그것을 그대로 보여 줍니다.

UT/IT Studio(sw_ut_it 저장소, SWE.4 유닛 · SWE.5 통합 시험)도 Flask 서버라서 같은 방식으로, 그 창을 처음 열 때 런처가
http://localhost:5050 에 켭니다. 폴더: --utit-dir, 환경 변수 UTIT_DIR, launcher.json 의 utit_dir, 이 폴더 옆의 sw_ut_it 폴더 순.

표준 라이브러리만 사용합니다.
"""
from __future__ import annotations

import argparse
import atexit
import ctypes
import ctypes.util
import hmac
import json
import os
import platform
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import urllib.error
import urllib.request
from urllib.parse import parse_qs, quote, unquote, urlencode, urlparse

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "launcher.json"
LOG = HERE / "alm.log"
IS_WIN = os.name == "nt"
NO_WINDOW = 0x08000000 if IS_WIN else 0  # CREATE_NO_WINDOW: ALM 콘솔 창을 따로 띄우지 않음


# ---------------------------------------------------------------- 설정

def load_config() -> dict:
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_config(cfg: dict) -> None:
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def is_alm_dir(p: Path) -> bool:
    return (p / "ecualm" / "__init__.py").is_file() and (p / "pyproject.toml").is_file()


def find_alm_dir(cli_value: str | None) -> Path | None:
    candidates = [cli_value, os.environ.get("ECUALM_DIR"), load_config().get("alm_dir")]
    candidates += [str(HERE.parent / n) for n in ("Alm", "alm", "ECU-ALM", "ecu-alm")]
    for c in candidates:
        if c and is_alm_dir(Path(c).expanduser()):
            return Path(c).expanduser().resolve()
    return None


def is_aod_dir(p: Path) -> bool:
    return (p / "dist" / "index.html").is_file() and (p / "src" / "core" / "almlink.js").is_file()


def find_aod_dir(cli_value: str | None) -> Path | None:
    candidates = [cli_value, os.environ.get("AOD_DIR"), load_config().get("aod_dir")]
    candidates += [str(HERE.parent / n) for n in ("pcb-viewer", "AllInOneDesign", "AllinOneDesign", "allinonedesign")]
    for c in candidates:
        if c and is_aod_dir(Path(c).expanduser()):
            return Path(c).expanduser().resolve()
    return None


def is_aic_dir(p: Path) -> bool:
    return (p / "web" / "index.html").is_file() and (p / "src" / "core" / "swpkg.js").is_file()


def find_aic_dir(cli_value: str | None) -> Path | None:
    candidates = [cli_value, os.environ.get("AIC_DIR"), load_config().get("aic_dir")]
    candidates += [str(HERE.parent / n) for n in ("allinonecode", "AllInOneCode", "AllinOneCode")]
    for c in candidates:
        if c and is_aic_dir(Path(c).expanduser()):
            return Path(c).expanduser().resolve()
    return None


def is_eol_dir(p: Path) -> bool:
    return (p / "dist" / "index.html").is_file() and (p / "src" / "eolrules.js").is_file()


def find_eol_dir(cli_value: str | None) -> Path | None:
    candidates = [cli_value, os.environ.get("EOL_DIR"), load_config().get("eol_dir")] + [str(HERE.parent / n) for n in ("eol-studio", "eolstudio")]
    for c in candidates:
        if c and is_eol_dir(Path(c).expanduser()):
            return Path(c).expanduser().resolve()
    return None


def is_diag_dir(p: Path) -> bool:
    return (p / "dist" / "index.html").is_file() and (p / "src" / "diagcal.js").is_file()


def find_diag_dir(cli_value: str | None) -> Path | None:
    candidates = [cli_value, os.environ.get("DIAG_DIR"), load_config().get("diag_dir"), str(HERE.parent / "diaginfo")]
    for c in candidates:
        if c and is_diag_dir(Path(c).expanduser()):
            return Path(c).expanduser().resolve()
    return None


def is_safety_dir(p: Path) -> bool:
    return (p / "web" / "index.html").is_file() and (p / "dadusafety" / "asil.py").is_file()


def find_safety_dir(cli_value: str | None) -> Path | None:
    candidates = [cli_value, os.environ.get("SAFETY_DIR"), load_config().get("safety_dir"), str(HERE.parent / "safety-analysis")]
    for c in candidates:
        if c and is_safety_dir(Path(c).expanduser()):
            return Path(c).expanduser().resolve()
    return None


def is_voice_dir(p: Path) -> bool:
    return (p / "index.html").is_file() and (p / "recognizer.js").is_file() and (p / "store.js").is_file()


def find_voice_dir(cli_value: str | None) -> Path | None:
    candidates = [cli_value, os.environ.get("VOICE_DIR"), load_config().get("voice_dir")]
    candidates += [str(HERE.parent / n) for n in ("voice-history", "VoiceHistory")]
    for c in candidates:
        if c and is_voice_dir(Path(c).expanduser()):
            return Path(c).expanduser().resolve()
    return None


def is_meet_dir(p: Path) -> bool:
    return (p / "server" / "index.js").is_file() and (p / "public" / "meeting.html").is_file() and (p / "package.json").is_file()


def is_dfmea_dir(p: Path) -> bool:
    return (p / "swdfmea" / "__main__.py").is_file() and (p / "swdfmea" / "web" / "index.html").is_file()


def find_dfmea_dir(cli_value: str | None) -> Path | None:
    candidates = [cli_value, os.environ.get("DFMEA_DIR"), load_config().get("dfmea_dir")]
    candidates += [str(HERE.parent / n) for n in ("swdfmea", "SwDFMEA")]
    for c in candidates:
        if c and is_dfmea_dir(Path(c).expanduser()):
            return Path(c).expanduser().resolve()
    return None


def is_gitstudio_dir(p: Path) -> bool:
    return (p / "gitstudio" / "__main__.py").is_file() and (p / "gitstudio" / "web" / "index.html").is_file()


def find_gitstudio_dir(cli_value: str | None) -> Path | None:
    candidates = [cli_value, os.environ.get("GITSTUDIO_DIR"), load_config().get("gitstudio_dir")]
    candidates += [str(HERE.parent / n) for n in ("git-studio", "gitstudio", "GitStudio")]
    for c in candidates:
        if c and is_gitstudio_dir(Path(c).expanduser()):
            return Path(c).expanduser().resolve()
    return None


def is_misra_dir(p: Path) -> bool:
    return (p / "misrac_checker" / "server.py").is_file() and (p / "misrac_checker" / "web" / "index.html").is_file()


def find_misra_dir(cli_value: str | None) -> Path | None:
    candidates = [cli_value, os.environ.get("MISRA_DIR"), load_config().get("misra_dir")]
    candidates += [str(HERE.parent / n) for n in ("misrac-rule-checker", "MisraCheck", "misracheck")]
    for c in candidates:
        if c and is_misra_dir(Path(c).expanduser()):
            return Path(c).expanduser().resolve()
    return None


def tas_app_dir(p: Path) -> Path | None:
    """TestAutoStudio 앱 폴더: 그 폴더 자체이거나, 저장소(test-automation-studio) 폴더 안의 TestAutoStudio."""
    for c in (p, p / "TestAutoStudio"):
        if (c / "swts_web_server.py").is_file() and (c / "requirements.txt").is_file():
            return c
    return None


def find_tas_dir(cli_value: str | None) -> Path | None:
    candidates = [cli_value, os.environ.get("TAS_DIR"), load_config().get("tas_dir")]
    candidates += [str(HERE.parent / n) for n in ("test-automation-studio", "TestAutoStudio")]
    for c in candidates:
        app = tas_app_dir(Path(c).expanduser()) if c else None
        if app:
            return app.resolve()
    return None


def utit_app_dir(p: Path) -> Path | None:
    """UT/IT Studio(sw_ut_it 저장소) 폴더."""
    return p if all((p / n).is_file() for n in ("app.py", "swts_integration.py", "requirements.txt")) else None


def find_utit_dir(cli_value: str | None) -> Path | None:
    for c in (cli_value, os.environ.get("UTIT_DIR"), load_config().get("utit_dir"), str(HERE.parent / "sw_ut_it")):
        app = utit_app_dir(Path(c).expanduser()) if c else None
        if app:
            return app.resolve()
    return None


def find_meet_dir(cli_value: str | None) -> Path | None:
    candidates = [cli_value, os.environ.get("MEET_DIR"), load_config().get("meet_dir")]
    candidates += [str(HERE.parent / n) for n in ("meeting-app", "MeetingApp")]
    for c in candidates:
        if c and is_meet_dir(Path(c).expanduser()):
            return Path(c).expanduser().resolve()
    return None


FONT_DIR = HERE / "fonts"


def font_file(name: str) -> Path | None:
    """fonts/ 안의 글꼴 파일: 웹 데스크톱과 모든 툴이 함께 쓰는 한 벌 (shared/aio-fonts.css 가 이름을 적음)."""
    p = FONT_DIR / name
    return p if p.parent == FONT_DIR and p.suffix == ".woff2" and p.is_file() else None


def vendor_file(name: str) -> Path | None:
    """vendor/ 안의 라이브러리 파일 (목록에 있는 이름만)."""
    if name not in {f[0] for f in VENDOR_FILES}:
        return None
    p = VENDOR_DIR / name
    return p if p.is_file() else None


class AodSite:
    """AllInOneDesign 의 빌드 결과(dist/index.html)를 /aod/ 로 제공. 빌드된 HTML 한 파일이라 Node 가 필요 없습니다."""

    def __init__(self, aod_dir: Path | None):
        self.aod_dir = aod_dir

    def status(self) -> dict:
        ok = bool(self.aod_dir and is_aod_dir(self.aod_dir))
        return {"found": ok, "aod_dir": str(self.aod_dir) if self.aod_dir else "", "url": "/aod/" if ok else ""}

    def set_dir(self, path: str) -> dict:
        p = Path(path.strip().strip('"')).expanduser()
        if not is_aod_dir(p):
            return {"ok": False, "error": "AllInOneDesign 폴더가 아닙니다 (dist/index.html 과 src 폴더가 있는 pcb-viewer 저장소 폴더를 지정하세요)."}
        self.aod_dir = p.resolve()
        cfg = load_config(); cfg["aod_dir"] = str(self.aod_dir); save_config(cfg)
        return {"ok": True, **self.status()}

    def file(self, url_path: str) -> Path | None:
        """/aod/... → dist 안의 파일. dist 밖으로 나가는 경로는 None."""
        if not self.aod_dir:
            return None
        rel = url_path[len("/aod/"):] or "index.html"
        root = (self.aod_dir / "dist").resolve()
        f = (root / rel).resolve()
        if root not in f.parents and f != root or not f.is_file():
            if rel.startswith("vendor/"):          # AllInOne 에 받아 둔 사본이 없으면 런처의 vendor/
                return vendor_file(rel[len("vendor/"):])
            return None
        return f


class AicSite:
    """AllInOneCode 의 화면(web/)과 그 화면이 쓰는 src/·samples/ 를 /aic/ 로 제공. 빌드가 없어 Node 가 필요 없습니다."""

    PUBLIC = ("web", "src", "samples")    # 이 폴더들만 내보냄 (test/·scripts/·.git 은 내보내지 않음)
    INDEX = "/aic/web/index.html"

    def __init__(self, aic_dir: Path | None):
        self.aic_dir = aic_dir

    def status(self) -> dict:
        ok = bool(self.aic_dir and is_aic_dir(self.aic_dir))
        return {"found": ok, "aic_dir": str(self.aic_dir) if self.aic_dir else "", "url": self.INDEX if ok else ""}

    def set_dir(self, path: str) -> dict:
        p = Path(path.strip().strip('"')).expanduser()
        if not is_aic_dir(p):
            return {"ok": False, "error": "AllInOneCode 폴더가 아닙니다 (web 과 src 폴더가 있는 allinonecode 저장소 폴더를 지정하세요)."}
        self.aic_dir = p.resolve()
        cfg = load_config(); cfg["aic_dir"] = str(self.aic_dir); save_config(cfg)
        return {"ok": True, **self.status()}

    def file(self, url_path: str) -> Path | None:
        """/aic/web/... · /aic/src/... · /aic/samples/... → 그 폴더 안의 파일. 다른 곳으로 나가는 경로는 None."""
        if not self.aic_dir:
            return None
        rel = url_path[len("/aic/"):]
        top = rel.split("/", 1)[0]
        if top not in self.PUBLIC:
            return None
        root = (self.aic_dir / top).resolve()
        f = (self.aic_dir / rel).resolve()
        if root not in f.parents or not f.is_file():
            return None
        return f


class DiagSite:
    """DiagStudio(diaginfo)의 화면을 /diag/ 로 제공. 화면은 dist/index.html 한 파일이고 다른 파일은 내보내지 않음."""

    def __init__(self, diag_dir: Path | None):
        self.diag_dir = diag_dir

    def status(self) -> dict:
        ok = bool(self.diag_dir and is_diag_dir(self.diag_dir))
        return {"found": ok, "diag_dir": str(self.diag_dir) if self.diag_dir else "", "url": "/diag/" if ok else ""}

    def set_dir(self, path: str) -> dict:
        p = Path(path.strip().strip('"')).expanduser()
        if not is_diag_dir(p):
            return {"ok": False, "error": "DiagStudio 폴더가 아닙니다 (dist/index.html 과 src/diagcal.js 가 있는 diaginfo 저장소 폴더를 지정하세요)."}
        self.diag_dir = p.resolve()
        cfg = load_config(); cfg["diag_dir"] = str(self.diag_dir); save_config(cfg)
        return {"ok": True, **self.status()}

    def file(self, url_path: str) -> Path | None:
        if url_path not in ("/diag/", "/diag/index.html") or not self.diag_dir or not is_diag_dir(self.diag_dir):
            return None
        return self.diag_dir / "dist" / "index.html"


class EolSite:
    """EOL 스튜디오(eol-studio)의 화면을 /eol/ 로 제공. 화면은 dist/index.html 한 파일이고 다른 파일은 내보내지 않음."""

    def __init__(self, eol_dir: Path | None):
        self.eol_dir = eol_dir

    def status(self) -> dict:
        ok = bool(self.eol_dir and is_eol_dir(self.eol_dir))
        return {"found": ok, "eol_dir": str(self.eol_dir) if self.eol_dir else "", "url": "/eol/" if ok else ""}

    def set_dir(self, path: str) -> dict:
        p = Path(path.strip().strip('"')).expanduser()
        if not is_eol_dir(p):
            return {"ok": False, "error": "EOL 스튜디오 폴더가 아닙니다 (dist/index.html 과 src/eolrules.js 가 있는 eol-studio 저장소 폴더를 지정하세요)."}
        self.eol_dir = p.resolve()
        cfg = load_config(); cfg["eol_dir"] = str(self.eol_dir); save_config(cfg)
        return {"ok": True, **self.status()}

    def file(self, url_path: str) -> Path | None:
        if url_path not in ("/eol/", "/eol/index.html") or not self.eol_dir or not is_eol_dir(self.eol_dir):
            return None
        return self.eol_dir / "dist" / "index.html"


class SafetySite:
    """안전 분석(safety-analysis)의 화면을 /safety/ 로 제공. web/ 의 정해 둔 화면만 주고 데이터 · 코드 파일은 내보내지 않음."""

    PAGES = {"/safety/": "index.html", "/safety/index.html": "index.html", "/safety/vehicle.html": "vehicle.html"}

    def __init__(self, safety_dir: Path | None):
        self.safety_dir = safety_dir

    def status(self) -> dict:
        ok = bool(self.safety_dir and is_safety_dir(self.safety_dir))
        return {"found": ok, "safety_dir": str(self.safety_dir) if self.safety_dir else "", "url": "/safety/" if ok else ""}

    def set_dir(self, path: str) -> dict:
        p = Path(path.strip().strip('"')).expanduser()
        if not is_safety_dir(p):
            return {"ok": False, "error": "안전 분석 폴더가 아닙니다 (web/index.html 과 dadusafety 폴더가 있는 safety-analysis 저장소 폴더를 지정하세요)."}
        self.safety_dir = p.resolve()
        cfg = load_config(); cfg["safety_dir"] = str(self.safety_dir); save_config(cfg)
        return {"ok": True, **self.status()}

    def file(self, url_path: str) -> Path | None:
        name = self.PAGES.get(url_path)
        if not name or not self.safety_dir or not is_safety_dir(self.safety_dir):
            return None
        f = self.safety_dir / "web" / name
        return f if f.is_file() else None


class VoiceSite:
    """음성 기록(voice-history)의 화면 파일을 /voice/ 로 제공. 정적 파일만이라 Node 가 필요 없습니다.
    저장소 맨 위의 화면 파일(.html .js .json .svg .png)만 내보내고, tests/ · .github/ · package.json 은 내보내지 않음."""

    TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
             ".json": "application/json; charset=utf-8", ".webmanifest": "application/manifest+json", ".svg": "image/svg+xml", ".png": "image/png",
             ".css": "text/css; charset=utf-8"}

    def __init__(self, voice_dir: Path | None):
        self.voice_dir = voice_dir

    def status(self) -> dict:
        ok = bool(self.voice_dir and is_voice_dir(self.voice_dir))
        return {"found": ok, "voice_dir": str(self.voice_dir) if self.voice_dir else "", "url": "/voice/" if ok else ""}

    def set_dir(self, path: str) -> dict:
        p = Path(path.strip().strip('"')).expanduser()
        if not is_voice_dir(p):
            return {"ok": False, "error": "음성 기록 폴더가 아닙니다 (index.html 과 recognizer.js 가 있는 voice-history 저장소 폴더를 지정하세요)."}
        self.voice_dir = p.resolve()
        cfg = load_config(); cfg["voice_dir"] = str(self.voice_dir); save_config(cfg)
        return {"ok": True, **self.status()}

    def file(self, url_path: str) -> Path | None:
        if not self.voice_dir:
            return None
        rel = url_path[len("/voice/"):] or "index.html"
        if "/" in rel or rel.startswith(".") or rel == "package.json":
            return None                                    # 맨 위의 화면 파일만
        f = (self.voice_dir / rel).resolve()
        if f.parent != self.voice_dir.resolve() or f.suffix not in self.TYPES or not f.is_file():
            return None
        return f


MEET_LOG = HERE / "meeting.log"
DFMEA_LOG = HERE / "swdfmea.log"
TAS_LOG = HERE / "testautostudio.log"
UTIT_LOG = HERE / "utitstudio.log"
GITSTUDIO_LOG = HERE / "gitstudio.log"
MISRA_LOG = HERE / "misrac.log"
NODE_HINT_WIN = "winget install -e --id OpenJS.NodeJS.LTS --source winget"


def node_version(node: str) -> int:
    """node 의 큰 버전 (없거나 못 읽으면 0)."""
    try:
        out = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=10, creationflags=NO_WINDOW).stdout
        m = re.match(r"v(\d+)", out.strip())
        return int(m.group(1)) if m else 0
    except (OSError, subprocess.SubprocessError):
        return 0


def find_node() -> str:
    """Node.js 실행 파일: ECUALM_NODE → PATH → 흔한 설치 폴더 (방금 설치해서 이 창의 PATH 에 아직 없을 때)."""
    cands = [os.environ.get("ECUALM_NODE", ""), shutil.which("node") or ""]
    if IS_WIN:
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", ""),
                     str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs")):
            if base:
                cands.append(str(Path(base) / "nodejs" / "node.exe"))
    for c in cands:
        if c and (Path(c).is_file() or shutil.which(c)):
            return c
    return ""


def find_npm(node: str) -> str:
    """node 옆의 npm (Windows 는 npm.cmd), 없으면 PATH 의 npm."""
    if node:
        for n in (("npm.cmd", "npm") if IS_WIN else ("npm",)):
            f = Path(node).resolve().parent / n
            if f.is_file():
                return str(f)
    return shutil.which("npm.cmd" if IS_WIN else "npm") or shutil.which("npm") or ""


def meet_libs_ok(d: Path) -> bool:
    return (d / "node_modules" / "ws").is_dir()


CA_FILE = HERE / "windows-ca.pem"


def windows_ca_file() -> Path | None:
    """Windows 의 신뢰할 수 있는 루트 · 중간 인증서를 PEM 한 파일로 (회사망의 HTTPS 검사 인증서 포함).
    Node(npm)는 Windows 인증서 저장소를 보지 않으므로, 이 파일을 NODE_EXTRA_CA_CERTS 로 알려 줌. 브라우저 · git 이 믿는 것과 같음."""
    if not IS_WIN or not hasattr(ssl, "enum_certificates"):
        return None
    pems, seen = [], set()
    for store in ("ROOT", "CA"):
        try:
            certs = ssl.enum_certificates(store)
        except OSError:
            continue
        for der, enc, _trust in certs:
            if enc == "x509_asn" and der not in seen:
                seen.add(der)
                pems.append(ssl.DER_cert_to_PEM_cert(der))
    if not pems:
        return None
    try:
        CA_FILE.write_text("".join(pems), encoding="ascii")
    except OSError:
        return None
    return CA_FILE


def windows_proxy(url: str = "https://registry.npmjs.org/") -> str:
    """Windows 인터넷 설정의 프록시 (npm 은 이 설정을 스스로 보지 않음). 적힌 서버가 없으면 자동 구성(PAC)이 고르는 것."""
    if not IS_WIN:
        return ""
    server = ""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as k:
            if winreg.QueryValueEx(k, "ProxyEnable")[0] == 1:
                server = str(winreg.QueryValueEx(k, "ProxyServer")[0]).strip()
    except OSError:
        pass
    return proxy_from_setting(server) or pac_proxy(url)


def proxy_from_setting(server: str) -> str:
    """'host:port' 또는 'http=h:p;https=h:p' → 'http://h:p' (https 쪽 우선)."""
    if "=" in server:
        parts = dict(p.split("=", 1) for p in server.split(";") if "=" in p)
        server = parts.get("https") or parts.get("http") or ""
    server = server.strip()
    if not server or not re.fullmatch(r"(https?://)?[A-Za-z0-9.\-\[\]:]+(:\d+)?/?", server):
        return ""
    return server if "://" in server else "http://" + server


def node_env(base: dict | None = None) -> dict:
    """npm 과 회의 서버를 위한 환경: 회사망 인증서(NODE_EXTRA_CA_CERTS)와 프록시(HTTPS_PROXY). 사용자가 직접 정한 값은 그대로."""
    env = dict(os.environ if base is None else base)
    if not env.get("NODE_EXTRA_CA_CERTS"):
        ca = windows_ca_file()
        if ca:
            env["NODE_EXTRA_CA_CERTS"] = str(ca)
    if not any(env.get(k) for k in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy")):
        px = windows_proxy()
        if px:
            env["HTTPS_PROXY"] = env["HTTP_PROXY"] = px
    return env


NPM_HINTS = (
    (("SELF_SIGNED_CERT_IN_CHAIN", "UNABLE_TO_GET_ISSUER_CERT", "CERT_", "UNABLE_TO_VERIFY_LEAF_SIGNATURE"),
     "회사망의 HTTPS 검사 인증서를 npm 이 믿지 못했습니다. 회사 루트 인증서(.pem)를 받아 'npm config set cafile 경로' 로 지정하거나 IT 에 npm 레지스트리 허용을 요청하세요."),
    (("ETIMEDOUT", "ECONNREFUSED", "ECONNRESET", "ENOTFOUND", "EAI_AGAIN", "ENETUNREACH"),
     "npm 레지스트리(registry.npmjs.org)에 연결하지 못했습니다. 프록시가 필요하면 'npm config set proxy http://주소:포트' 와 'npm config set https-proxy http://주소:포트' 를 설정하세요."),
    (("E401", "E403", "E407"), "npm 레지스트리가 접근을 거부했습니다 (회사 프록시 인증 또는 차단). IT 에 registry.npmjs.org 허용이나 사내 npm 저장소 주소를 문의하세요."),
    (("EPERM", "EBUSY", "EACCES"), "파일이 사용 중이라 쓰지 못했습니다. 회의 창과 웹 데스크톱을 닫고 다시 실행하세요."),
)


def npm_error(log_text: str) -> str:
    """npm 로그에서 오류 코드를 찾아 한 줄 설명 (모르면 빈 값)."""
    m = re.findall(r"npm (?:error|ERR!) code (\S+)", log_text) or re.findall(r"\b(E[A-Z0-9_]{3,}|[A-Z_]*CERT[A-Z_]*)\b", log_text)
    code = m[-1] if m else ""
    for keys, hint in NPM_HINTS:
        if code and any(code.startswith(k) or k in code for k in keys):
            return f"[{code}] {hint}"
    return f"[{code}]" if code else ""


CERT_CODES = NPM_HINTS[0][0]


def lock_pins_every_package(d: Path) -> bool:
    """package-lock.json 이 받을 패키지마다 내용 해시(integrity)를 적어 두었는가. 그러면 npm ci 가 받은 파일을 그 해시로 확인함."""
    try:
        pk = json.loads((d / "package-lock.json").read_text(encoding="utf-8")).get("packages", {})
    except (OSError, ValueError, AttributeError):
        return False
    deps = [v for k, v in pk.items() if k and isinstance(v, dict) and not v.get("link")]
    return bool(deps) and all(str(v.get("integrity", "")).startswith("sha512-") for v in deps)


def _npm_log_since(log, start: int) -> str:
    try:
        log.flush()
        with open(log.name, encoding="utf-8", errors="replace") as f:
            f.seek(start)
            return f.read()
    except (OSError, AttributeError, ValueError):
        return ""


def install_meet_libs(d: Path, node: str, log) -> str:
    """회의 앱 라이브러리 받기 (npm ci, 개발용 제외). 되면 "", 안 되면 이유 (npm 오류 코드와 할 일)."""
    npm = find_npm(node)
    if not npm:
        return "npm 을 찾을 수 없습니다. Node.js 를 다시 설치하세요."
    cmd = [npm, "ci" if (d / "package-lock.json").is_file() else "install", "--omit=dev", "--no-audit", "--no-fund"]
    env = node_env()
    log.write(f"[launcher] {' '.join(cmd[1:])}  ({d})\n"
              f"[launcher] 인증서: {env.get('NODE_EXTRA_CA_CERTS', '-')}  프록시: {env.get('HTTPS_PROXY') or env.get('https_proxy') or '-'}\n")
    log.flush()
    start = log.tell() if hasattr(log, "tell") else 0
    r = subprocess.run(cmd, cwd=d, stdout=log, stderr=subprocess.STDOUT, env=env, creationflags=NO_WINDOW)
    if r.returncode != 0 or not meet_libs_ok(d):
        text = _npm_log_since(log, start)
        why = npm_error(text)
        # 회사망의 HTTPS 검사 인증서를 그래도 믿지 못하면 (pip 의 trusted-host 처럼) 인증서 검사 없이 한 번 더.
        # npm ci 는 받은 파일마다 package-lock.json 의 sha512 와 맞춰 보므로 내용은 그대로 확인됨. ECUALM_NPM_STRICT=1 이면 하지 않음.
        if (cmd[1] == "ci" and any(k in why for k in CERT_CODES) and lock_pins_every_package(d)
                and os.environ.get("ECUALM_NPM_STRICT") != "1"):
            log.write("[launcher] 인증서 검사 없이 다시 받음 (--strict-ssl=false). 받은 파일은 package-lock.json 의 sha512 로 확인합니다.\n")
            log.flush()
            start = log.tell() if hasattr(log, "tell") else 0
            r = subprocess.run(cmd + ["--strict-ssl=false"], cwd=d, stdout=log, stderr=subprocess.STDOUT, env=env, creationflags=NO_WINDOW)
            if r.returncode == 0 and meet_libs_ok(d):
                return ""
            why = npm_error(_npm_log_since(log, start)) or why
        return "회의 앱 라이브러리를 받지 못했습니다 (npm). " + (why or "회사망이면 npm 프록시 · 인증서 설정을 확인하세요.") + f" 로그: {Path(getattr(log, 'name', 'meeting.log')).name}"
    return ""


class MeetManager:
    """회의 앱(meeting-app)의 Node 서버를 켜고 끔. 회의 창을 처음 열 때 켜고, 런처를 끄면 같이 끔.
    처음 한 번은 npm ci (package-lock.json 그대로, 개발용 제외)로 라이브러리를 받음."""

    def __init__(self, meet_dir: Path | None, port: int, desktop_port: int):
        self.meet_dir = meet_dir
        self.port = port
        self.desktop_port = desktop_port
        self.proc: subprocess.Popen | None = None
        self.state = "stopped"      # stopped | installing | starting | running | error
        self.message = ""
        self.lock = threading.Lock()

    def port_open(self) -> bool:
        with socket.socket() as s:
            s.settimeout(0.3)
            return s.connect_ex(("127.0.0.1", self.port)) == 0

    def node(self) -> str:
        return find_node()

    def status(self) -> dict:
        with self.lock:
            if self.port_open():
                self.state, self.message = "running", ""
            elif self.state == "running":
                self.state = "stopped"
            if self.proc and self.proc.poll() is not None and self.state == "starting":
                self.state, self.message = "error", "회의 서버가 시작 직후 종료되었습니다. 아래 로그를 확인하세요."
            found = bool(self.meet_dir and is_meet_dir(self.meet_dir))
            return {"state": self.state, "message": self.message, "found": found, "url": f"http://localhost:{self.port}/",
                    "meet_dir": str(self.meet_dir) if self.meet_dir else "", "node": bool(self.node()),
                    "node_hint": NODE_HINT_WIN if IS_WIN else "https://nodejs.org 에서 Node.js 20 이상 설치",
                    "started_here": bool(self.proc and self.proc.poll() is None), "log": tail(MEET_LOG, 20)}

    def set_dir(self, path: str) -> dict:
        p = Path(path.strip().strip('"')).expanduser()
        if not is_meet_dir(p):
            return {"ok": False, "error": "회의 앱 폴더가 아닙니다 (server 와 public 폴더가 있는 meeting-app 저장소 폴더를 지정하세요)."}
        with self.lock:
            self.meet_dir = p.resolve()
            self.state, self.message = "stopped", ""
        cfg = load_config(); cfg["meet_dir"] = str(self.meet_dir); save_config(cfg)
        return {"ok": True, **self.status()}

    def _set(self, state: str, message: str) -> None:
        with self.lock:
            self.state, self.message = state, message

    def start(self) -> dict:
        with self.lock:
            if self.state in ("installing", "starting"):
                return {"ok": True}
            if self.port_open():
                self.state = "running"
                return {"ok": True}
            if not (self.meet_dir and is_meet_dir(self.meet_dir)):
                self.state, self.message = "error", "회의 앱(meeting-app) 폴더를 찾을 수 없습니다. 받기(Update.bat)로 받거나 폴더 경로를 지정하세요."
                return {"ok": False, "error": self.message}
            node = self.node()
            if not node or node_version(node) < 20:
                self.state = "error"
                self.message = ("Node.js 20 이상이 필요합니다. " + (f"명령 프롬프트에서: {NODE_HINT_WIN}" if IS_WIN else "https://nodejs.org 에서 설치")
                                + " 설치한 뒤 웹 데스크톱을 다시 켜세요.")
                return {"ok": False, "error": self.message}
            self.state, self.message = "starting", "준비 중…"
        threading.Thread(target=self._worker, args=(node,), daemon=True).start()
        return {"ok": True}

    def _worker(self, node: str) -> None:
        try:
            d = self.meet_dir
            with open(MEET_LOG, "w", encoding="utf-8", errors="replace") as log:
                log.write(f"[launcher] 회의 앱 폴더: {d}\n"); log.flush()
                if not meet_libs_ok(d):
                    self._set("installing", "처음 한 번 회의 앱 라이브러리를 받는 중… (1분쯤)")
                    err = install_meet_libs(d, node, log)
                    if err:
                        return self._set("error", err)
            self._set("starting", "회의 서버를 켜는 중…")
            log = open(MEET_LOG, "a", encoding="utf-8", errors="replace")
            env = {**node_env(), "PORT": str(self.port), "HOST": "127.0.0.1",
                   "FRAME_ANCESTORS": f"'self' http://localhost:{self.desktop_port} http://127.0.0.1:{self.desktop_port}"}
            self.proc = subprocess.Popen([node, "server/index.js"], cwd=d, stdout=log, stderr=subprocess.STDOUT, env=env, creationflags=NO_WINDOW)
            for _ in range(60):
                if self.port_open():
                    return self._set("running", "")
                if self.proc.poll() is not None:
                    break
                time.sleep(0.5)
            self._set("error", "회의 서버가 켜지지 않았습니다. 아래 로그를 확인하세요.")
        except Exception as e:  # noqa: BLE001
            self._set("error", f"실행 실패: {e}")

    def stop(self) -> dict:
        with self.lock:
            p = self.proc
            if not (p and p.poll() is None):
                return {"ok": False, "error": "이 런처가 켠 회의 서버가 아닙니다."}
            p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
        self._set("stopped", "")
        return {"ok": True}


class DfmeaManager:
    """SW DFMEA 워크벤치(swdfmea)의 서버를 켜고 끔. SW DFMEA 창을 처음 열 때 켜고, 런처를 끄면 같이 끔.
    런처를 돌리는 Python 으로 켬 (표준 라이브러리만 써서 받을 것이 없음). 포트에 지난번 런처가 남긴 서버가 있으면
    — 업데이트 전 코드일 수 있으므로 — 끄고 새로 켬."""

    def __init__(self, dfmea_dir: Path | None, port: int, alm_port: int):
        self.dfmea_dir = dfmea_dir
        self.port = port
        self.alm_port = alm_port
        self.proc: subprocess.Popen | None = None
        self.state = "stopped"      # stopped | starting | running | error
        self.message = ""
        self.lock = threading.Lock()

    def port_open(self) -> bool:
        with socket.socket() as s:
            s.settimeout(0.3)
            return s.connect_ex(("127.0.0.1", self.port)) == 0

    def running_app(self) -> dict | None:
        """포트에서 답하는 것이 SW DFMEA 워크벤치이면 그 /api/version, 아니면 None."""
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/version")
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=1.5) as r:
                d = json.loads(r.read().decode("utf-8"))
            return d if isinstance(d, dict) and d.get("app") == "swdfmea" else None
        except (OSError, ValueError):
            return None

    def ours(self) -> bool:
        return bool(self.proc and self.proc.poll() is None)

    def status(self) -> dict:
        with self.lock:
            if self.port_open():
                if self.state not in ("error", "starting"):          # 켜는 중에는 일꾼이 끝낼 때까지 그대로 (남은 서버를 끄는 중일 수 있음)
                    self.state, self.message = "running", ""
            elif self.state == "running":
                self.state = "stopped"
            found = bool(self.dfmea_dir and is_dfmea_dir(self.dfmea_dir))
            return {"state": self.state, "message": self.message, "found": found, "url": f"http://localhost:{self.port}/",
                    "dfmea_dir": str(self.dfmea_dir) if self.dfmea_dir else "", "started_here": self.ours(), "log": tail(DFMEA_LOG, 20)}

    def set_dir(self, path: str) -> dict:
        p = Path(path.strip().strip('"')).expanduser()
        if not is_dfmea_dir(p):
            return {"ok": False, "error": "SW DFMEA 폴더가 아닙니다 (swdfmea/__main__.py 가 있는 swdfmea 저장소 폴더를 지정하세요)."}
        with self.lock:
            self.dfmea_dir = p.resolve()
            self.state, self.message = "stopped", ""
        cfg = load_config(); cfg["dfmea_dir"] = str(self.dfmea_dir); save_config(cfg)
        return {"ok": True, **self.status()}

    def _set(self, state: str, message: str) -> None:
        with self.lock:
            self.state, self.message = state, message

    def start(self) -> dict:
        with self.lock:
            if self.state == "starting":
                return {"ok": True}
            if self.ours() and self.port_open():
                self.state, self.message = "running", ""
                return {"ok": True}
            if not (self.dfmea_dir and is_dfmea_dir(self.dfmea_dir)):
                self.state, self.message = "error", "SW DFMEA(swdfmea) 폴더를 찾을 수 없습니다. 받기(Update.bat)로 받거나 폴더 경로를 지정하세요."
                return {"ok": False, "error": self.message}
            self.state, self.message = "starting", "SW DFMEA 서버를 켜는 중…"
        threading.Thread(target=self._worker, daemon=True).start()
        return {"ok": True}

    def _free_port(self) -> str:
        """포트를 다른 것이 쓰고 있으면: 지난번에 남은 SW DFMEA 서버는 끄고 '' , 다른 프로그램이면 그 사정을 돌려줌."""
        if not self.port_open():
            return ""
        if not self.running_app():
            return f"포트 {self.port} 를 다른 프로그램이 쓰고 있습니다. 그 프로그램을 끄거나 --dfmea-port 로 다른 포트를 지정하세요."
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/shutdown", data=b"{}", headers={"X-SWDFMEA": "1", "Content-Type": "application/json"})
            urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=3).read()
        except (OSError, ValueError):
            pass
        for _ in range(20):
            if not self.port_open():
                return ""
            time.sleep(0.25)
        return f"포트 {self.port} 에 남아 있는 SW DFMEA 서버를 끄지 못했습니다. 작업 관리자에서 끄고 다시 켜세요."

    def _worker(self) -> None:
        try:
            d = self.dfmea_dir
            err = self._free_port()
            if err:
                return self._set("error", err)
            (d / "projects").mkdir(exist_ok=True)
            log = open(DFMEA_LOG, "w", encoding="utf-8", errors="replace")
            log.write(f"[launcher] SW DFMEA 폴더: {d}\n"); log.flush()
            env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
            self.proc = subprocess.Popen([sys.executable, "-m", "swdfmea", "serve", "--root", str(d / "projects"), "--port", str(self.port),
                                          "--alm", f"http://localhost:{self.alm_port}"], cwd=d, stdout=log, stderr=subprocess.STDOUT, env=env, creationflags=NO_WINDOW)
            log.close()                                               # 서버가 제 손잡이를 따로 가짐
            for _ in range(40):
                if self.port_open() and self.running_app():
                    return self._set("running", "")
                if self.proc.poll() is not None:
                    break
                time.sleep(0.25)
            self._set("error", "SW DFMEA 서버가 켜지지 않았습니다. 아래 로그를 확인하세요.")
        except Exception as e:  # noqa: BLE001
            self._set("error", f"실행 실패: {e}")

    def stop(self) -> dict:
        with self.lock:
            p = self.proc
            if not (p and p.poll() is None):
                return {"ok": False, "error": "이 런처가 켠 SW DFMEA 서버가 아닙니다."}
            p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
        self._set("stopped", "")
        return {"ok": True}


class GitStudioManager:
    """GitStudio(git-studio 저장소: SourceTree 처럼 쓰는 Git 화면, ECU ALM 의 CR · 요구사항으로 브랜치 · pull request)의 서버를 켜고 끔.
    GitStudio 창을 처음 열 때 켜고, 런처를 끄면 같이 끔. 런처를 돌리는 Python 으로 켬 (표준 라이브러리와 git 명령만 씀).
    ECU ALM 주소를 넘겨 주고, 로그인은 같은 브라우저의 ECU ALM 로그인(ecualm_sid)을 GitStudio 가 그대로 씀.
    포트에 지난번 런처가 남긴 서버가 있으면 — 업데이트 전 코드일 수 있으므로 — 끄고 새로 켬."""
    def __init__(self, gitstudio_dir: Path | None, port: int, alm_port: int):
        self.gitstudio_dir = gitstudio_dir
        self.port = port
        self.alm_port = alm_port
        self.proc: subprocess.Popen | None = None
        self.state = "stopped"      # stopped | starting | running | error
        self.message = ""
        self.lock = threading.Lock()

    def port_open(self) -> bool:
        with socket.socket() as s:
            s.settimeout(0.3)
            return s.connect_ex(("127.0.0.1", self.port)) == 0

    def running_app(self) -> dict | None:
        """포트에서 답하는 것이 GitStudio 이면 그 /api/version, 아니면 None."""
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/version")
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=1.5) as r:
                d = json.loads(r.read().decode("utf-8"))
            return d if isinstance(d, dict) and d.get("app") == "gitstudio" else None
        except (OSError, ValueError):
            return None

    def token(self, fresh: bool = False) -> str:
        """GitStudio 가 제 화면에 심어 주는 요청 토큰 (서버가 다시 켜지면 바뀜). AI 비서의 요청을 런처가 대신 보낼 때 씀."""
        if fresh or not getattr(self, "_token", ""):
            self._token = ""
            try:
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{self.port}/", timeout=5) as r:
                    m = re.search(r'<meta name="gs-token" content="([A-Za-z0-9_-]{8,200})"', r.read(8192).decode("utf-8", "replace"))
                self._token = m.group(1) if m else ""
            except (OSError, ValueError):
                pass
        return self._token

    def ours(self) -> bool:
        return bool(self.proc and self.proc.poll() is None)

    def status(self) -> dict:
        with self.lock:
            if self.port_open():
                if self.state not in ("error", "starting"):          # 켜는 중에는 일꾼이 끝낼 때까지 그대로 (남은 서버를 끄는 중일 수 있음)
                    self.state, self.message = "running", ""
            elif self.state == "running":
                self.state = "stopped"
            found = bool(self.gitstudio_dir and is_gitstudio_dir(self.gitstudio_dir))
            return {"state": self.state, "message": self.message, "found": found, "url": f"http://localhost:{self.port}/",
                    "gitstudio_dir": str(self.gitstudio_dir) if self.gitstudio_dir else "", "started_here": self.ours(), "log": tail(GITSTUDIO_LOG, 20)}

    def set_dir(self, path: str) -> dict:
        p = Path(path.strip().strip('"')).expanduser()
        if not is_gitstudio_dir(p):
            return {"ok": False, "error": "GitStudio 폴더가 아닙니다 (gitstudio/__main__.py 가 있는 git-studio 저장소 폴더를 지정하세요)."}
        with self.lock:
            self.gitstudio_dir = p.resolve()
            self.state, self.message = "stopped", ""
        cfg = load_config(); cfg["gitstudio_dir"] = str(self.gitstudio_dir); save_config(cfg)
        return {"ok": True, **self.status()}

    def _set(self, state: str, message: str) -> None:
        with self.lock:
            self.state, self.message = state, message

    def start(self) -> dict:
        with self.lock:
            if self.state == "starting":
                return {"ok": True}
            if self.ours() and self.port_open():
                self.state, self.message = "running", ""
                return {"ok": True}
            if not (self.gitstudio_dir and is_gitstudio_dir(self.gitstudio_dir)):
                self.state, self.message = "error", "GitStudio(git-studio) 폴더를 찾을 수 없습니다. 받기(Update.bat)로 받거나 폴더 경로를 지정하세요."
                return {"ok": False, "error": self.message}
            self.state, self.message = "starting", "GitStudio 서버를 켜는 중…"
        threading.Thread(target=self._worker, daemon=True).start()
        return {"ok": True}

    def _free_port(self) -> str:
        """포트를 다른 것이 쓰고 있으면: 지난번에 남은 GitStudio 서버는 끄고 '' , 다른 프로그램이면 그 사정을 돌려줌."""
        if not self.port_open():
            return ""
        if not self.running_app():
            return f"포트 {self.port} 를 다른 프로그램이 쓰고 있습니다. 그 프로그램을 끄거나 --gitstudio-port 로 다른 포트를 지정하세요."
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/shutdown", data=b"{}", headers={"X-GitStudio": "1", "Content-Type": "application/json"})
            urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=3).read()
        except (OSError, ValueError):
            pass
        for _ in range(20):
            if not self.port_open():
                return ""
            time.sleep(0.25)
        return f"포트 {self.port} 에 남아 있는 GitStudio 서버를 끄지 못했습니다. 작업 관리자에서 끄고 다시 켜세요."

    def _worker(self) -> None:
        try:
            d = self.gitstudio_dir
            err = self._free_port()
            if err:
                return self._set("error", err)
            if not shutil.which("git"):
                return self._set("error", "Git 이 설치되어 있지 않습니다. Git 을 설치한 뒤 다시 켜세요 (Windows: winget install -e --id Git.Git --source winget).")
            log = open(GITSTUDIO_LOG, "w", encoding="utf-8", errors="replace")
            log.write(f"[launcher] GitStudio 폴더: {d}\n"); log.flush()
            env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
            self.proc = subprocess.Popen([sys.executable, "-m", "gitstudio", "serve", "--port", str(self.port), "--no-browser",
                                          "--alm", f"http://localhost:{self.alm_port}"], cwd=d, stdout=log, stderr=subprocess.STDOUT, env=env, creationflags=NO_WINDOW)
            log.close()                                               # 서버가 제 손잡이를 따로 가짐
            for _ in range(40):
                if self.port_open() and self.running_app():
                    return self._set("running", "")
                if self.proc.poll() is not None:
                    break
                time.sleep(0.25)
            self._set("error", "GitStudio 서버가 켜지지 않았습니다. 아래 로그를 확인하세요.")
        except Exception as e:  # noqa: BLE001
            self._set("error", f"실행 실패: {e}")

    def stop(self) -> dict:
        with self.lock:
            p = self.proc
            if not (p and p.poll() is None):
                return {"ok": False, "error": "이 런처가 켠 GitStudio 서버가 아닙니다."}
            p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
        self._set("stopped", "")
        return {"ok": True}


class MisraManager:
    """MISRA C Rule Checker(misrac-rule-checker 저장소: C 소스 폴더에서 MISRA C:2012 규칙 위반을 찾는 화면)의 서버를 켜고 끔.
    MISRA C 검사 창을 처음 열 때 켜고, 런처를 끄면 같이 끔. 런처를 돌리는 Python 으로 켬 (받을 라이브러리도, 컴파일러도 없음).
    포트에 지난번 런처가 남긴 서버가 있으면 — 업데이트 전 코드일 수 있으므로 — 끄고 새로 켬."""
    def __init__(self, misra_dir: Path | None, port: int, alm_port: int = 8765):
        self.misra_dir = misra_dir
        self.port = port
        self.alm_port = alm_port    # 검사 결과를 보낼 ECU ALM. 로그인은 창에 실려 가는 ECU ALM 쿠키로 그 서버가 함
        self.proc: subprocess.Popen | None = None
        self.state = "stopped"      # stopped | starting | running | error
        self.message = ""
        self.lock = threading.Lock()

    def port_open(self) -> bool:
        with socket.socket() as s:
            s.settimeout(0.3)
            return s.connect_ex(("127.0.0.1", self.port)) == 0

    def running_app(self) -> dict | None:
        """포트에서 답하는 것이 MISRA C 검사이면 그 /api/version, 아니면 None."""
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/version")
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=1.5) as r:
                d = json.loads(r.read().decode("utf-8"))
            return d if isinstance(d, dict) and d.get("app") == "misrac-rule-checker" else None
        except (OSError, ValueError):
            return None

    def ours(self) -> bool:
        return bool(self.proc and self.proc.poll() is None)

    def status(self) -> dict:
        with self.lock:
            if self.port_open():
                if self.state not in ("error", "starting"):          # 켜는 중에는 일꾼이 끝낼 때까지 그대로 (남은 서버를 끄는 중일 수 있음)
                    self.state, self.message = "running", ""
            elif self.state == "running":
                self.state = "stopped"
            found = bool(self.misra_dir and is_misra_dir(self.misra_dir))
            return {"state": self.state, "message": self.message, "found": found, "url": f"http://localhost:{self.port}/",
                    "misra_dir": str(self.misra_dir) if self.misra_dir else "", "started_here": self.ours(), "log": tail(MISRA_LOG, 20)}

    def set_dir(self, path: str) -> dict:
        p = Path(path.strip().strip('"')).expanduser()
        if not is_misra_dir(p):
            return {"ok": False, "error": "MISRA C 검사 폴더가 아닙니다 (misrac_checker/server.py 가 있는 misrac-rule-checker 저장소 폴더를 지정하세요)."}
        with self.lock:
            self.misra_dir = p.resolve()
            self.state, self.message = "stopped", ""
        cfg = load_config(); cfg["misra_dir"] = str(self.misra_dir); save_config(cfg)
        return {"ok": True, **self.status()}

    def _set(self, state: str, message: str) -> None:
        with self.lock:
            self.state, self.message = state, message

    def start(self) -> dict:
        with self.lock:
            if self.state == "starting":
                return {"ok": True}
            if self.ours() and self.port_open():
                self.state, self.message = "running", ""
                return {"ok": True}
            if not (self.misra_dir and is_misra_dir(self.misra_dir)):
                self.state, self.message = "error", "MISRA C 검사(misrac-rule-checker) 폴더를 찾을 수 없습니다. 받기(Update.bat)로 받거나 폴더 경로를 지정하세요."
                return {"ok": False, "error": self.message}
            self.state, self.message = "starting", "MISRA C 검사 서버를 켜는 중…"
        threading.Thread(target=self._worker, daemon=True).start()
        return {"ok": True}

    def _free_port(self) -> str:
        """포트를 다른 것이 쓰고 있으면: 지난번에 남은 MISRA C 검사 서버는 끄고 '' , 다른 프로그램이면 그 사정을 돌려줌."""
        if not self.port_open():
            return ""
        if not self.running_app():
            return f"포트 {self.port} 를 다른 프로그램이 쓰고 있습니다. 그 프로그램을 끄거나 --misra-port 로 다른 포트를 지정하세요."
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/shutdown", data=b"{}", headers={"X-MisraC": "1", "Content-Type": "application/json"})
            urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=3).read()
        except (OSError, ValueError):
            pass
        for _ in range(20):
            if not self.port_open():
                return ""
            time.sleep(0.25)
        return f"포트 {self.port} 에 남아 있는 MISRA C 검사 서버를 끄지 못했습니다. 작업 관리자에서 끄고 다시 켜세요."

    def _worker(self) -> None:
        try:
            d = self.misra_dir
            err = self._free_port()
            if err:
                return self._set("error", err)
            log = open(MISRA_LOG, "w", encoding="utf-8", errors="replace")
            log.write(f"[launcher] MISRA C 검사 폴더: {d}\n"); log.flush()
            env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", "ECUALM_URL": f"http://127.0.0.1:{self.alm_port}"}
            self.proc = subprocess.Popen([sys.executable, "-m", "misrac_checker", "serve", "--port", str(self.port), "--no-browser"], cwd=d, stdout=log, stderr=subprocess.STDOUT, env=env, creationflags=NO_WINDOW)
            log.close()                                               # 서버가 제 손잡이를 따로 가짐
            for _ in range(40):
                if self.port_open() and self.running_app():
                    return self._set("running", "")
                if self.proc.poll() is not None:
                    break
                time.sleep(0.25)
            self._set("error", "MISRA C 검사 서버가 켜지지 않았습니다. 아래 로그를 확인하세요.")
        except Exception as e:  # noqa: BLE001
            self._set("error", f"실행 실패: {e}")

    def stop(self) -> dict:
        with self.lock:
            p = self.proc
            if not (p and p.poll() is None):
                return {"ok": False, "error": "이 런처가 켠 MISRA C 검사 서버가 아닙니다."}
            p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
        self._set("stopped", "")
        return {"ok": True}


# ---------------------------------------------------------------- TestAutoStudio (웹 대시보드)
# 그 Python 에 requirements.txt 의 라이브러리가 다 있는가 (TestAutoStudio 폴더에서 실행). 이 OS 에 해당하지 않는 줄(; sys_platform == "win32")은 건너뜀
TAS_LIBS = r"""
import os, platform, re, sys
from importlib import metadata
env = {"sys_platform": sys.platform, "os_name": os.name, "platform_system": platform.system(), "python_version": "%d.%d" % sys.version_info[:2]}
for line in open("requirements.txt", encoding="utf-8"):
    req, _, marker = line.split("#")[0].strip().partition(";")
    name = re.match(r"[A-Za-z0-9._-]+", req.strip())
    if not name:
        continue
    try:
        if marker.strip() and not eval(marker, {"__builtins__": {}}, env):
            continue
    except Exception:
        pass
    metadata.version(name.group(0))
"""
TAS_MARK = b"<title>SwTS Test Dashboard</title>"             # 그 포트에서 답하는 것이 TestAutoStudio 인지
# 서버가 켜질 때 브라우저 새 탭을 여는 것만 막고 (창 안에 보여 주므로) 나머지는 그대로 실행
TAS_BOOT = ("import runpy, sys, webbrowser; webbrowser.open = lambda *a, **k: False; "
            "sys.argv[0] = 'swts_web_server.py'; runpy.run_path('swts_web_server.py', run_name='__main__')")


def page_has(r, mark: bytes, limit: int = 2 * 1024 * 1024) -> bool:
    """화면(HTML)에 이 표지가 있는가. 나올 때까지만 읽음. 앞의 몇 KB 만 보면 안 됨: 툴이 <title> 앞에 스크립트(공통 테마 4.5KB)를
    넣은 뒤로 표지가 밀려, 켜진 서버를 90초 동안 못 알아보고 껐음."""
    got = b""
    while len(got) < limit:
        part = r.read(16384)
        if not part:
            return False
        got += part
        if mark in got[-len(part) - len(mark):]:
            return True
    return False


def tas_libs_ok(py: Path | str, cwd: Path) -> bool:
    try:
        return subprocess.run([str(py), "-c", TAS_LIBS], cwd=cwd, capture_output=True, timeout=120, creationflags=NO_WINDOW).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def tas_install(app: Path, py: Path, log) -> bool:
    """requirements.txt 설치. 회사망이면 ECU ALM 과 같은 순서로 한 번씩 더: pypi 만 인증서 확인 없이(ECUALM_PIP_STRICT=1 이면 안 함) → 이 PC 의 프록시."""
    cmd = [str(py), "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "-r", str(app / "requirements.txt")]
    # PYTHONUTF8: pip 25.0 전에는 requirements.txt 를 PC 의 기본 인코딩(한글 Windows 는 cp949)으로 읽어, UTF-8 한글이 있으면 설치 전에 멈춤
    env, tried = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}, set()
    while True:
        log.write(f"[launcher] 라이브러리 설치: {' '.join(cmd[2:])}\n"); log.flush()
        if subprocess.run(cmd, cwd=app, stdout=log, stderr=subprocess.STDOUT, env=env, creationflags=NO_WINDOW).returncode == 0:
            return True
        log.flush()
        out = tail(Path(log.name), 40) if hasattr(log, "name") else ""
        if re.search(r"CERTIFICATE_VERIFY_FAILED|SSLError|SSL:", out) and "trusted" not in tried and os.environ.get("ECUALM_PIP_STRICT") != "1":
            tried.add("trusted")
            env["PIP_TRUSTED_HOST"] = "pypi.org files.pythonhosted.org"
            log.write("[launcher] pypi.org 의 인증서를 확인하지 못했습니다 (회사망의 HTTPS 검사). pypi.org · files.pythonhosted.org 만 인증서 확인 없이 다시 시도합니다 (끄려면 ECUALM_PIP_STRICT=1).\n"); log.flush()
            continue
        if re.search(r"ProxyError|Max retries|ConnectTimeout|NewConnectionError|getaddrinfo|Temporary failure|timed out|Network is unreachable|No matching distribution|Could not fetch", out) \
                and "proxy" not in tried and not env.get("HTTPS_PROXY") and system_proxy():
            tried.add("proxy")
            env["HTTPS_PROXY"] = env["HTTP_PROXY"] = system_proxy()
            log.write(f"[launcher] pypi.org 에 바로 닿지 않아 이 PC 의 프록시 설정으로 다시 시도합니다: {env['HTTPS_PROXY']}\n"); log.flush()
            continue
        log.write(f"[launcher] 설치하지 못했습니다. 명령 프롬프트에서 아래 한 줄로 직접 설치한 뒤 다시 켜세요 (다른 Python 에 설치하면 쓰지 못합니다).\n"
                  f'"{py}" -X utf8 -m pip install -r "{app / "requirements.txt"}"\n')
        return False


class TasManager:
    """TestAutoStudio 의 웹 대시보드(swts_web_server.py)를 켜고 끔. 그 창을 처음 열 때 켜고, 런처를 끄면 같이 끔.
    장비(T32 · 전원 · 릴레이)를 다루는 서버라 이 PC 에서만 들어오게 127.0.0.1 로 켬.
    그 포트에 TestAutoStudio 가 이미 켜져 있으면 (사용자가 run_web.bat 으로 켠 것) 건드리지 않고 그대로 보여 줌.
    같은 모양의 다른 Flask 도구는 아래 이름들과 folder_of · log_path · command · running_app 만 바꿔 씀 (UtitManager)."""
    NAME, KEY, OPT, REPO = "TestAutoStudio", "tas_dir", "--tas-port", "test-automation-studio"
    NEEDS = "swts_web_server.py 와 requirements.txt 가 있는 TestAutoStudio 폴더나 그 저장소 폴더"

    STDIN = None                    # PIPE 면 런처가 어떻게 끝나든 서버가 알아채고 같이 끝남

    folder_of = staticmethod(tas_app_dir)

    def log_path(self) -> Path:
        return TAS_LOG

    def more_env(self) -> dict:
        """시험을 받고 결과를 보낼 ECU ALM 의 주소. 로그인은 창에 실려 가는 ECU ALM 쿠키로 그 서버가 함.
        실행 인자가 아니라 환경 변수로 줌: 이것을 모르는 예전 버전도 그대로 켜짐."""
        return {"ECUALM_URL": f"http://127.0.0.1:{self.alm_port}"} if self.alm_port else {}

    def command(self) -> list:
        return ["-u", "-c", TAS_BOOT, "--host", "127.0.0.1", "--port", str(self.port)]

    def __init__(self, tas_dir: Path | None, port: int, alm_port: int = 0):
        self.tas_dir = tas_dir
        self.port = port
        self.alm_port = alm_port    # 0: ECU ALM 과 주고받지 않는 도구
        self.proc: subprocess.Popen | None = None
        self.state = "stopped"      # stopped | installing | starting | running | error
        self.message = ""
        self.lock = threading.Lock()

    def port_open(self) -> bool:
        with socket.socket() as s:
            s.settimeout(0.3)
            return s.connect_ex(("127.0.0.1", self.port)) == 0

    def running_app(self) -> bool:
        """포트에서 답하는 것이 TestAutoStudio 의 대시보드인가."""
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{self.port}/", timeout=5) as r:
                return page_has(r, TAS_MARK)
        except (OSError, ValueError):
            return False

    def ours(self) -> bool:
        return bool(self.proc and self.proc.poll() is None)

    def found(self) -> bool:
        return bool(self.tas_dir and self.folder_of(self.tas_dir) == self.tas_dir)

    def status(self) -> dict:
        with self.lock:
            if self.port_open():
                if self.state not in ("error", "starting", "installing"):
                    self.state, self.message = "running", ""
            elif self.state == "running":
                self.state = "stopped"
            return {"state": self.state, "message": self.message, "found": self.found(), "url": f"http://localhost:{self.port}/",
                    self.KEY: str(self.tas_dir) if self.tas_dir else "", "started_here": self.ours(), "log": tail(self.log_path(), 20)}

    def set_dir(self, path: str) -> dict:
        app = self.folder_of(Path(path.strip().strip('"')).expanduser())
        if not app:
            return {"ok": False, "error": f"{self.NAME} 폴더가 아닙니다 ({self.NEEDS}를 지정하세요)."}
        with self.lock:
            self.tas_dir = app.resolve()
            self.state, self.message = "stopped", ""
        cfg = load_config(); cfg[self.KEY] = str(self.tas_dir); save_config(cfg)
        return {"ok": True, **self.status()}

    def _set(self, state: str, message: str) -> None:
        with self.lock:
            self.state, self.message = state, message

    def start(self) -> dict:
        with self.lock:
            if self.state in ("starting", "installing"):
                return {"ok": True}
            if self.ours() and self.port_open():
                self.state, self.message = "running", ""
                return {"ok": True}
            if not self.found():
                self.state, self.message = "error", f"{self.NAME} 폴더를 찾을 수 없습니다. 받기(Update.bat)로 {self.REPO} 를 받거나 폴더 경로를 지정하세요."
                return {"ok": False, "error": self.message}
            self.state, self.message = "starting", f"{self.NAME} 서버를 켜는 중…"
        threading.Thread(target=self._worker, daemon=True).start()
        return {"ok": True}

    def venv_python(self) -> Path:
        return self.tas_dir / ".venv" / ("Scripts/python.exe" if IS_WIN else "bin/python")

    def _python(self, log) -> Path | None:
        """대시보드를 돌릴 Python: 그 폴더의 .venv → 런처의 Python → 없으면 .venv 를 만들어 설치. 못 하면 None (상태는 error)."""
        d, vpy = self.tas_dir, self.venv_python()
        if vpy.exists() and tas_libs_ok(vpy, d):
            log.write(f"[launcher] {self.NAME} 폴더의 .venv 사용: {vpy}\n"); log.flush()
            return vpy
        if tas_libs_ok(sys.executable, d):
            log.write(f"[launcher] 런처의 Python 에 라이브러리가 있어 그대로 사용: {sys.executable}\n"); log.flush()
            return Path(sys.executable)
        self._set("installing", f"처음 실행이라 {self.NAME} 의 라이브러리를 설치합니다 (몇 분 걸릴 수 있어요)…")
        if vpy.exists() and subprocess.run([str(vpy), "-c", "import sys"], capture_output=True, creationflags=NO_WINDOW).returncode != 0:
            shutil.rmtree(vpy.parent.parent, ignore_errors=True)          # Python 이 옮겨졌거나 업데이트돼 동작하지 않는 .venv
        if not vpy.exists():
            log.write(f"[launcher] 가상환경 생성: {sys.executable} -m venv {vpy.parent.parent}\n"); log.flush()
            r = subprocess.run([sys.executable, "-m", "venv", str(vpy.parent.parent)], cwd=d, stdout=log, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
            if r.returncode != 0 or not vpy.exists():
                shutil.rmtree(vpy.parent.parent, ignore_errors=True)
                self._set("error", "가상환경(.venv)을 만들지 못했습니다. " + venv_hint())
                return None
        if not tas_install(d, vpy, log) or not tas_libs_ok(vpy, d):
            self._set("error", f"{self.NAME} 의 라이브러리를 설치하지 못했습니다. 아래 로그의 마지막 줄을 확인하세요.")
            return None
        return vpy

    def _worker(self) -> None:
        try:
            d = self.tas_dir
            if self.port_open():
                if self.running_app():                                    # 사용자가 run_web.bat 으로 켜 둔 것: 그대로 씀
                    return self._set("running", "")
                return self._set("error", f"포트 {self.port} 를 다른 프로그램이 쓰고 있습니다. 그 프로그램을 끄거나 {self.OPT} 로 다른 포트를 지정하세요.")
            with open(self.log_path(), "w", encoding="utf-8", errors="replace") as log:
                log.write(f"[launcher] {self.NAME} 폴더: {d}\n"); log.flush()
                py = self._python(log)
            if not py:
                return
            self._set("starting", f"{self.NAME} 서버를 켜는 중…")
            log = open(self.log_path(), "a", encoding="utf-8", errors="replace")
            env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", **self.more_env()}
            self.proc = subprocess.Popen([str(py), *self.command()], stdin=self.STDIN, cwd=d, stdout=log, stderr=subprocess.STDOUT, env=env, creationflags=NO_WINDOW)
            log.close()                                               # 서버가 제 손잡이를 따로 가짐
            for _ in range(180):                                      # 처음에는 pandas 등을 읽느라 오래 걸릴 수 있음
                if self.port_open() and self.running_app():
                    return self._set("running", "")
                if self.proc.poll() is not None:
                    break
                time.sleep(0.5)
            if self.proc.poll() is None:
                self.proc.terminate()
            self._set("error", f"{self.NAME} 서버가 켜지지 않았습니다. 아래 로그를 확인하세요.")
        except Exception as e:  # noqa: BLE001
            self._set("error", f"실행 실패: {e}")

    def stop(self) -> dict:
        with self.lock:
            p = self.proc
            if not (p and p.poll() is None):
                return {"ok": False, "error": f"이 런처가 켠 {self.NAME} 서버가 아닙니다."}
            p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
        self._set("stopped", "")
        return {"ok": True}


class UtitManager(TasManager):
    """UT/IT Studio(sw_ut_it 저장소의 app.py): SWE.4 유닛 · SWE.5 통합 시험. 소스 폴더를 읽고 C 를 빌드하는 서버라 이 PC 에서만."""
    NAME, KEY, OPT, REPO = "UT/IT Studio", "utit_dir", "--utit-port", "sw_ut_it"
    NEEDS = "app.py 와 swts_integration.py 가 있는 sw_ut_it 저장소 폴더"

    STDIN = subprocess.PIPE         # 실행 창을 닫아 런처가 바로 꺼져도 옛 서버가 남지 않게 (남으면 업데이트한 뒤에도 옛 화면이 나옴)

    folder_of = staticmethod(utit_app_dir)

    def __init__(self, utit_dir: Path | None, port: int, alm_port: int = 8765):
        super().__init__(utit_dir, port, alm_port)

    def log_path(self) -> Path:
        return UTIT_LOG

    def command(self) -> list:
        return ["-u", "app.py", "--host", "127.0.0.1", "--port", str(self.port), "--with-parent"]

    def running_app(self) -> bool:
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{self.port}/api/ping", timeout=5) as r:
                return json.loads(r.read(4096)).get("app") == "ut-it-studio"
        except (OSError, ValueError, AttributeError):
            return False


# ---------------------------------------------------------------- AI 비서: ECU ALM 의 일정 · 추적성 · 감사 · 기록을 읽을 만큼만 추림
# ECU ALM 의 답은 화면용이라 크다 (감사 · 추적성은 수백 KB). 비서에게는 요약과 고른 줄만 넘기고, 몇 건을 뺐는지 적음.
ALM_ROWS = 60


def _alm_cut(rows: list, n: int = ALM_ROWS) -> tuple[list, int]:
    return rows[:n], max(0, len(rows) - n)


TEST_STAGE_RE = re.compile(r"^(SWE[456]|HWE[34]|SYS[45]|VAL1)$")
TEST_ONLY = ("missing", "fail", "open", "stale", "waiting", "draft", "not_run", "pass")


def alm_tests_digest(j: dict, stage: str = "", only: str = "") -> dict:
    """시험 현황: 단계마다 시험 케이스와 대상(유닛 · 요구사항)의 수, 고른 대상의 목록. 합격이 아닌 까닭(불합격 · 값 대기 · 검토 전 초안 · 미실행 …)을 섞지 않음.
    only 를 비우면 합격이 아닌 것을 불합격부터. missing 은 시험 케이스가 없는 대상."""
    order = {"fail": 0, "open": 1, "none": 2, "pass": 3}
    want = lambda r: (r["state"] != "pass" and (r["state"] != "none" or bool(stage)) if not only else r["state"] == "none" if only == "missing" else r["state"] == only if only in ("fail", "open", "pass") else r.get(only, 0) > 0)
    rows = sorted(({**r, "stage": s["stage"]} for s in j.get("stages") or [] for r in s.get("rows") or [] if want(r)), key=lambda r: (order.get(r["state"], 4), r["stage"], r["id"]))
    shown, more = _alm_cut(rows)
    keys = list(j.get("states") or {})
    ids = lambda r: {k: v[:12] + ([f"외 {len(v) - 12}개"] if len(v) > 12 else []) for k, v in (r.get("cases") or {}).items()}
    return {"words": {**(j.get("states") or {}), "missing": "시험 케이스 없음"}, "stage": stage, "only": only,
            "stages": [{k: s.get(k) for k in ("stage", "name", "target_name", "cases", "targets", "last")} for s in j.get("stages") or [] if stage or s["cases"]["total"] or s["stage"] in ("SWE4", "SWE5", "SWE6")],
            "targets": [{"id": r["id"], "stage": r["stage"], "title": str(r.get("title") or "")[:80], "state": {"none": "missing"}.get(r["state"], r["state"]), "tests": r["total"],
                         **{k: r[k] for k in keys if r.get(k)}, **({"cases": ids(r)} if r["total"] else {}), **({"coverage": r["coverage"]} if r.get("coverage") else {})} for r in shown], "more": more}


def alm_plan_digest(j: dict, only: str = "") -> dict:
    """일정(MAN.3): 지표, 상태별 수, 늦은 일, 마일스톤. only: late(늦은 것) · open(끝나지 않은 것, 기본) · milestones · all."""
    tasks = [t for t in j.get("tasks") or [] if not t.get("summary")]
    pick = lambda t: {k: t[k] for k in ("id", "wbs", "name", "process", "stage", "owner", "start", "finish", "progress", "status", "milestone", "flags", "slip_days")
                      if k in t and (t[k] not in (None, "", [], False, 0, 0.0) or k in ("id", "name", "status"))}
    late = [t for t in tasks if t.get("flags") and t.get("status") != "done"]
    rows = {"late": late, "milestones": [t for t in tasks if t.get("milestone")], "all": tasks}.get(only, [t for t in tasks if t.get("status") != "done"])
    rows = sorted(rows, key=lambda t: (t.get("finish") or "9999", t.get("id") or ""))
    shown, more = _alm_cut(rows)
    by: dict = {}
    for t in tasks:
        by[t.get("status") or "?"] = by.get(t.get("status") or "?", 0) + 1
    return {"today": j.get("today", ""), "metrics": j.get("metrics") or {}, "counts": {"tasks": len(tasks), **by, "late": len(late)}, "statuses": j.get("statuses") or {},
            "only": only or "open", "tasks": [pick(t) for t in shown], "more": more}


def alm_trace_digest(j: dict, stage: str = "", rule: str = "") -> dict:
    """추적성: 단계 · 규칙마다 빠진 수와, 고른 단계 · 규칙의 빠진 항목. rule: no_upstream · unallocated · unverified."""
    at = {n.get("id"): n for n in j.get("nodes") or []}
    rows = [d for d in j.get("defects") or [] if (not rule or d.get("rule") == rule) and (not stage or (at.get(d.get("id")) or {}).get("stage") == stage)]
    shown, more = _alm_cut(rows)
    return {"summary": j.get("summary") or {}, "rules": {k: v.get("label", k) for k, v in (j.get("rules") or {}).items()},
            "checks": [{k: c.get(k) for k in ("stage", "process", "name", "rule", "total", "missing")} for c in j.get("checks") or [] if c.get("missing")],
            "stage": stage, "rule": rule, "suspect_links": sum(1 for e in j.get("edges") or [] if e.get("suspect")),
            "missing": [{"id": d.get("id"), "stage": (at.get(d.get("id")) or {}).get("stage", ""), "rule": d.get("rule"), "msg": str(d.get("msg") or "")[:200]} for d in shown], "more": more}


def alm_audit_digest(j: dict, sev: str = "", rule: str = "", item: str = "") -> dict:
    """감사: 요약 · 커버리지 · 규칙마다 건수와, 고른 것의 경고. sev 를 비우면 error 와 warning (info 는 sev=info 일 때만)."""
    fs = j.get("findings") or []
    by: dict = {}
    for f in fs:
        k = (f.get("sev") or "", f.get("rule") or "")
        by[k] = by.get(k, 0) + 1
    order = {"error": 0, "warning": 1, "warn": 1, "info": 2}
    want = lambda f: (f.get("sev") == sev if sev else f.get("sev") != "info") and (not rule or f.get("rule") == rule) and (not item or f.get("item") == item or item in (f.get("related") or []))
    rows = sorted((f for f in fs if want(f)), key=lambda f: order.get(f.get("sev"), 3))
    shown, more = _alm_cut(rows)
    return {"summary": j.get("summary") or {}, "coverage": j.get("coverage") or {},
            "by_rule": [{"sev": s, "rule": r, "count": n} for (s, r), n in sorted(by.items(), key=lambda x: (order.get(x[0][0], 3), -x[1]))],
            "sev": sev, "rule": rule, "item": item,
            "findings": [{"sev": f.get("sev"), "rule": f.get("rule"), "item": f.get("item"), "msg": str(f.get("msg") or "")[:240], "related": (f.get("related") or [])[:4]} for f in shown], "more": more}


def alm_records_digest(j: dict, kind: str = "", open_only: bool = False) -> dict:
    """지원 프로세스의 기록: 변경 요청(CR) · 문제(PR) · 리스크(RSK) · 릴리스(REL) … kind 를 비우면 전부."""
    kinds = j.get("kinds") or {}
    done = lambda r: r.get("status") in ((kinds.get(r.get("kind")) or {}).get("terminal") or [])
    recs = j.get("records") or []
    counts: dict = {}
    for r in recs:
        c = counts.setdefault(r.get("kind") or "?", {"total": 0, "open": 0})
        c["total"] += 1
        c["open"] += 0 if done(r) else 1
    rows = [r for r in recs if (not kind or r.get("kind") == kind) and not (open_only and done(r))]
    shown, more = _alm_cut(rows)
    day = lambda t: time.strftime("%Y-%m-%d", time.localtime(t)) if isinstance(t, (int, float)) and t else ""
    return {"kinds": {k: {"label": v.get("label", k), "process": v.get("process", ""), "statuses": v.get("statuses") or {}} for k, v in kinds.items() if k in counts or k == kind},
            "counts": counts, "kind": kind, "open_only": open_only, "today": j.get("today", ""),
            "records": [{**{k: r.get(k) for k in ("id", "kind", "title", "status", "status_label", "owner", "due", "priority", "severity", "safety", "source", "items", "overdue", "created_by")
                            if r.get(k) not in (None, "", False)}, "created": day(r.get("created")), "updated": day(r.get("updated"))} for r in shown], "more": more}


def alm_helpers_digest(j: dict) -> dict:
    """ECU ALM 의 조력자 지도(/api/helpers)에서 총괄의 'ASPICE 전체 흐름'이 쓰는 것만: 걸음 · 산출물 · 진행 · 조력자(종류 · 상태 · 주고받는 것)."""
    S = lambda v, n=160: " ".join(str(v or "").split())[:n]
    state = lambda v: v if v in ("have", "part", "none") else "none"
    steps = []
    for s in (j.get("steps") or [])[:60]:
        steps.append({"id": S(s.get("id"), 8), "group": S(s.get("group"), 16), "name": S(s.get("name"), 80), "aspice": S(s.get("aspice"), 40), "product": S(s.get("product"), 100),
                      "way": [{"name": S(w.get("name"), 40), "state": S(w.get("state"), 12), "done": int(w.get("done") or 0), "sources": int(w.get("sources") or 0), "todo": int(w.get("todo") or 0)}
                              for w in (s.get("way") or [])[:4] if isinstance(w, dict)],
                      "helpers": [{"kind": S(h.get("kind"), 12), "name": S(h.get("name"), 60), "state": state(h.get("state")), "tool": S(h.get("tool"), 16), "dir": h.get("dir") if h.get("dir") in ("in", "out", "both") else "", "how": S(h.get("how"), 24),
                                   "takes": S(h.get("takes")), "gives": S(h.get("gives")), "note": S(h.get("note"))} for h in (s.get("helpers") or [])[:40] if isinstance(h, dict)]})
    return {"steps": steps, "groups": {S(k, 16): S(v, 24) for k, v in (j.get("groups") or {}).items()}, "kinds": {S(k, 12): S(v, 16) for k, v in (j.get("kinds") or {}).items()},
            "tools": [{"id": S(t.get("id"), 16), "name": S(t.get("name"), 40), "does": S(t.get("does"), 80), "last": S(t.get("last"), 20), "linked": bool(t.get("linked"))} for t in (j.get("tools") or [])[:40] if isinstance(t, dict)],
            "project": bool(j.get("project"))}


def alm_record_digest(j: dict) -> dict:
    """기록 하나: 내용 · 걸린 항목 · 이력 · 다음에 갈 수 있는 상태와 막는 것. 화면용 안내 글은 뺌."""
    day = lambda t: time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if isinstance(t, (int, float)) and t else ""
    out = {k: j.get(k) for k in ("id", "kind", "title", "status", "status_label", "owner", "due", "overdue", "fields", "created_by", "updated_by", "next", "blockers") if k in j}
    out["created"], out["updated"] = day(j.get("created")), day(j.get("updated"))
    out["items"] = [{k: r.get(k) for k in ("id", "role", "type", "title", "status", "version", "result") if r.get(k) not in (None, "")} for r in (j.get("item_rows") or [])[:80]]
    out["refs"] = [{k: r.get(k) for k in ("id", "kind", "title", "status") if r.get(k) not in (None, "")} for r in (j.get("ref_rows") or [])[:40]]
    out["history"] = [{"at": day(h.get("at")), "by": h.get("by", ""), "action": h.get("action", ""), "from": h.get("from_status", ""), "to": h.get("to_status", ""), "comment": str(h.get("comment") or "")[:300]}
                      for h in (j.get("history") or [])[-30:]]
    return out


# ---------------------------------------------------------------- AI 비서: 서버로 도는 다른 앱에 묻고 시키는 길 (/asst/<앱>/…)
# 정해 둔 경로 · 명령만 넘김. 바꾸는 것(POST · GitStudio 의 True)은 화면에서 사용자가 승인한 뒤에 비서가 부름.
# query: 넘길 물음 (나머지는 버림) · alm: ECU ALM 의 로그인과 비서가 읽는 프로젝트로 ECU ALM 에 닿는 경로 · slow: 오래 걸리는 경로의 기다리는 시간(초)
ASST_APPS = {
    "tas": {"name": "TestAutoStudio", "GET": {"/api/status", "/api/device_status", "/api/results", "/api/accumulated", "/api/history", "/api/specs", "/api/ecualm/cases", "/api/ecualm/runs", "/api/ecualm/run"},
            "POST": {"/api/run", "/api/stop", "/api/ecualm/pull", "/api/ecualm/spec", "/api/ecualm/send"},
            "query": ("run",), "alm": "/api/ecualm/", "slow": {"/api/ecualm/cases": 180, "/api/ecualm/pull": 180, "/api/ecualm/spec": 180, "/api/ecualm/send": 180}},
    "utit": {"name": "UT/IT Studio", "GET": {"/api/assist/state", "/api/assist/unit"},
             "POST": {"/api/assist/targets", "/api/assist/pull", "/api/assist/run", "/api/assist/outgoing", "/api/assist/send"},
             "query": ("name", "level"), "alm": "/api/assist/", "slow": {"/api/assist/run": 900, "/api/assist/state": 180, "/api/assist/pull": 180, "/api/assist/targets": 180, "/api/assist/outgoing": 300, "/api/assist/send": 300}},
    "meet": {"name": "회의", "GET": {"/api/me", "/api/meetings"}, "POST": {"/api/meetings"}},
}
MEET_ONE = re.compile(r"^/api/meetings/[\w-]{6,40}(/record\.md)?$")
# GitStudio 의 명령과 넘길 값. 강제 푸시 · 되돌리기 · 지우기 · 버리기 · amend 는 비서에게 주지 않음 (넘길 값에 없어 보내도 빠짐)
GITSTUDIO_OPS = {
    "config.get": (False, ()), "state": (False, ("repo",)), "log": (False, ("repo", "limit", "grep", "author", "path")), "commit.detail": (False, ("repo", "sha")),
    "fetch": (True, ("repo", "remote")), "pull": (True, ("repo", "rebase")), "push": (True, ("repo", "branch", "remote")), "stage": (True, ("repo", "paths")),
    "commit": (True, ("repo", "message")), "checkout": (True, ("repo", "name")), "branch.create": (True, ("repo", "name", "start", "checkout")),
}


def meet_cookie(cookie: str) -> str:
    """회의 앱의 로그인 쿠키만 (같은 PC 의 다른 포트라 브라우저가 런처에도 보냄). 다른 쿠키는 넘기지 않음."""
    m = re.search(r"(?:^|;\s*)(mtg_session=[A-Za-z0-9_.~+/=-]{8,200})", cookie or "")
    return m.group(1) if m else ""


# ---------------------------------------------------------------- 브라우저 라이브러리 (vendor/)
# AllInOneDesign 과 엑셀 앱이 쓰는 three.js · JSZip · SheetJS · pdf.js 를 처음 한 번 vendor/ 에 받아 두고
# /vendor/… 와 /aod/vendor/… 로 제공합니다. 그러면 인터넷이 없거나 cdnjs 가 막힌 회사망에서도 화면이 동작합니다
# (화면은 vendor/ → cdnjs → jsdelivr 순서로 불러오므로, 못 받아도 멈추지 않음).
# 출처는 npm 저장소(CDN 과 같은 패키지): 직접 받기(NPM_CONFIG_REGISTRY · ~/.npmrc 의 registry, 이 PC 의 프록시 설정) →
# 실패하면 npm 이 있을 때 `npm pack`(npm 의 프록시 · 인증서 설정 사용). 파일마다 sha256 이 맞을 때만 둡니다.
# 같은 목록이 pcb-viewer 의 scripts/vendor.json 에 있습니다.

VENDOR_DIR = HERE / "vendor"
VENDOR_FILES = [  # (파일, npm 패키지, 버전, 패키지 안 경로, sha256)
    ("three.min.js", "three", "0.128.0", "package/build/three.min.js", "9274bbcec8d96168626c732b5d31c775aa8cfb7eaa0599bec0c175908a2c1ce2"),
    ("jszip.min.js", "jszip", "3.10.1", "package/dist/jszip.min.js", "acc7e41455a80765b5fd9c7ee1b8078a6d160bbbca455aeae854de65c947d59e"),
    ("xlsx.full.min.js", "xlsx", "0.18.5", "package/dist/xlsx.full.min.js", "c9506197caf809a075b6dee1da0d36fb19da7158ffe8a88e7b0c96c5d8623c99"),
    ("pdf.min.js", "pdfjs-dist", "3.11.174", "package/build/pdf.min.js", "5b5799e6f8c680663207ac5b42ee14eed2a406fa7af48f50c154f0c0b1566946"),
    ("pdf.worker.min.js", "pdfjs-dist", "3.11.174", "package/build/pdf.worker.min.js", "feabdf309770ed24bba31a5467836cdc8cf639c705af27d52b585b041bb8527b"),
]


def _sha256(data: bytes) -> str:
    import hashlib
    return hashlib.sha256(data).hexdigest()


def vendor_missing(folder: Path = VENDOR_DIR) -> list[tuple]:
    out = []
    for f in VENDOR_FILES:
        p = folder / f[0]
        try:
            if _sha256(p.read_bytes()) == f[4]:
                continue
        except OSError:
            pass
        out.append(f)
    return out


def npm_registry() -> str:
    reg = os.environ.get("NPM_CONFIG_REGISTRY") or os.environ.get("npm_config_registry") or ""
    if not reg:
        try:
            for line in (Path.home() / ".npmrc").read_text(encoding="utf-8").splitlines():
                m = re.match(r"\s*registry\s*=\s*(\S+)", line)
                if m:
                    reg = m.group(1)
        except OSError:
            pass
    return (reg or "https://registry.npmjs.org").rstrip("/")


def _tarball(pkg: str, version: str, log) -> bytes:
    url = f"{npm_registry()}/{pkg}/-/{pkg.split('/')[-1]}-{version}.tgz"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "webdesktop-launcher"}), timeout=60) as r:
            return r.read()
    except Exception as e:  # noqa: BLE001
        err = e
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    if npm:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([npm, "pack", f"{pkg}@{version}", "--silent", "--pack-destination", tmp],
                               capture_output=True, text=True, timeout=300, creationflags=NO_WINDOW)
            got = [p for p in Path(tmp).iterdir() if p.suffix == ".tgz"]
            if r.returncode == 0 and got:
                return got[0].read_bytes()
    raise RuntimeError(f"{url}: {err}")


def _untar(tgz: bytes, member: str) -> bytes | None:
    import io
    import tarfile
    with tarfile.open(fileobj=io.BytesIO(tgz), mode="r:gz") as t:
        for m in t.getmembers():
            if m.isfile() and m.name.lstrip("./") == member:
                f = t.extractfile(m)
                return f.read() if f else None
    return None


def ensure_vendor(folder: Path = VENDOR_DIR, log=print, fetch=_tarball) -> dict:
    """없는 라이브러리를 받아 둠. {"ok", "fetched", "failed"} — 예외를 던지지 않음."""
    need = vendor_missing(folder)
    out = {"ok": True, "fetched": [], "failed": []}
    if not need:
        return out
    log(f"브라우저 라이브러리 준비 중 ({', '.join(f[0] for f in need)}) → {folder}")
    folder.mkdir(parents=True, exist_ok=True)
    cache: dict = {}
    for name, pkg, ver, member, sha in need:
        try:
            key = (pkg, ver)
            if key not in cache:
                try:
                    cache[key] = fetch(pkg, ver, log)
                except Exception as e:  # noqa: BLE001
                    cache[key] = e
            if isinstance(cache[key], Exception):
                raise cache[key]
            body = _untar(cache[key], member)
            if body is None:
                raise RuntimeError(f"{member} 가 {pkg}@{ver} 안에 없습니다")
            if _sha256(body) != sha:
                raise RuntimeError("체크섬이 다릅니다 (받은 파일을 버림)")
            part = folder / (name + ".part")
            part.write_bytes(body)
            os.replace(part, folder / name)
            out["fetched"].append(name)
        except Exception as e:  # noqa: BLE001
            out["ok"] = False
            out["failed"].append({"file": name, "error": str(e)})
    if out["fetched"]:
        log("  받음: " + ", ".join(out["fetched"]))
    if out["failed"]:
        log("  받지 못함: " + "; ".join(f"{x['file']} ({x['error']})" for x in out["failed"]))
        log("  화면은 CDN(cdnjs → jsdelivr)에서 대신 불러옵니다. 사내 npm 저장소가 있으면 NPM_CONFIG_REGISTRY 로 지정하세요.")
    return out


# ---------------------------------------------------------------- ECU ALM 프로세스 관리

class AlmManager:
    def __init__(self, alm_dir: Path | None, port: int):
        self.alm_dir = alm_dir
        self.port = port
        self.proc: subprocess.Popen | None = None
        self.state = "stopped"      # stopped | installing | starting | running | error
        self.message = ""
        self.lock = threading.Lock()
        self.desk_port: int | None = None      # 웹 데스크톱의 포트: ECU ALM 이 AI 연결을 함께 쓰는 주소 (share_env)

    # -- 상태
    def port_open(self) -> bool:
        with socket.socket() as s:
            s.settimeout(0.3)
            return s.connect_ex(("127.0.0.1", self.port)) == 0

    def status(self) -> dict:
        with self.lock:
            if self.port_open():
                self.state, self.message = "running", ""
            elif self.state == "running":
                self.state = "stopped"
            if self.proc and self.proc.poll() is not None and self.state == "starting":
                self.state, self.message = "error", "ECU ALM 이 시작 직후 종료되었습니다. 로그를 확인하세요."
            return {
                "state": self.state,
                "message": self.message,
                "url": f"http://localhost:{self.port}",
                "alm_dir": str(self.alm_dir) if self.alm_dir else "",
                "started_here": bool(self.proc and self.proc.poll() is None),
                "log": tail(LOG, 30),
            }

    # -- 포트에서 답하는 ECU ALM: 이 런처가 켠 것이 아닐 수 있음 (런처 창만 닫으면 ECU ALM 은 남아서 계속 돎)
    def home(self) -> str:
        """이 런처가 쓰는 ECU ALM 폴더의 표지. ECU ALM 의 /api/version 이 주는 home 과 같으면 같은 폴더의 서버."""
        import hashlib
        return hashlib.sha1(os.path.normcase(str(Path(self.alm_dir).resolve())).encode("utf-8")).hexdigest()[:12] if self.alm_dir else ""

    def running_alm(self) -> dict | None:
        """포트에서 답하는 것이 ECU ALM 이면 그 정보 {code, on_disk, stale, pid, home?}, 아니면 None."""
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/version", timeout=2) as r:
                info = json.loads(r.read().decode("utf-8") or "{}")
        except Exception:  # noqa: BLE001 - 답이 없거나 ECU ALM 이 아님
            return None
        return info if isinstance(info, dict) and info.get("app") == "ecu-alm" else None

    def ours(self, info: dict | None) -> bool:
        """같은 폴더의 ECU ALM 인가. 폴더 표지를 주지 않는 예전 서버는 같은 폴더로 봄 (런처 창만 닫아 남은 서버가 보통 이것)."""
        return bool(info) and (not info.get("home") or info["home"] == self.home())

    def ask_to_stop(self) -> bool:
        """이 런처가 켜지 않은 ECU ALM 에 종료를 요청 (ECU ALM 자신의 방식: 이 PC 에서, 앱의 헤더로). 포트가 비면 True."""
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/shutdown", data=b"{}", method="POST",
                                         headers={"X-ECUALM": "1", "Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=3).read()
        except Exception:  # noqa: BLE001
            return False
        for _ in range(40):                                # Windows 는 포트가 풀리는 데 잠깐 걸림
            if not self.port_open():
                return True
            time.sleep(0.25)
        return False

    def replace_stale(self) -> bool:
        """포트에 남아 있는 ECU ALM 이 같은 폴더의 것이고 업데이트 전 코드로 돌고 있으면 끄고 새 코드로 켬.
        런처가 켜질 때 한 번 부름: 런처 창만 닫고 업데이트하면 예전 서버가 남아 새 코드가 적용되지 않던 문제."""
        with self.lock:
            mine = bool(self.proc and self.proc.poll() is None)
        if mine or not self.port_open():
            return False
        info = self.running_alm()
        if not (info and info.get("stale") and self.ours(info)):
            return False
        if not self.ask_to_stop():
            return False
        return bool(self.start().get("ok"))

    # -- 파이썬 실행 파일: ALM 폴더의 .venv 우선
    def venv_python(self) -> Path:
        v = self.alm_dir / ".venv"
        return v / ("Scripts/python.exe" if IS_WIN else "bin/python")

    def alm_python(self) -> Path:
        """ALM 을 돌릴 Python: 묶음에 든 Python(라이브러리 포함)으로 런처가 떠 있으면 그것을 그대로, 아니면 ALM 폴더의 .venv."""
        return Path(sys.executable) if bundled_python(self.alm_dir) else self.venv_python()

    def start(self) -> dict:
        with self.lock:
            if self.state in ("installing", "starting"):
                return {"ok": True}
            if self.port_open():
                self.state = "running"
                return {"ok": True}
            if not self.alm_dir:
                self.state, self.message = "error", "ECU ALM 폴더를 찾을 수 없습니다. 폴더 경로를 입력하세요."
                return {"ok": False, "error": self.message}
            self.state, self.message = "starting", "준비 중…"
        threading.Thread(target=self._start_worker, daemon=True).start()
        return {"ok": True}

    def _start_worker(self) -> None:
        try:
            py = self.alm_python()
            with open(LOG, "w", encoding="utf-8", errors="replace") as log:
                log.write(f"[launcher] ECU ALM 폴더: {self.alm_dir}\n"); log.flush()
                if py == Path(sys.executable):
                    log.write(f"[launcher] 묶음에 든 Python 사용 (설치 없음): {py}\n"); log.flush()
                elif not prepare_alm(self.alm_dir, py, log, self._set):
                    return
            self._set("starting", "ECU ALM 서버를 켜는 중…")
            log = open(LOG, "a", encoding="utf-8", errors="replace")
            self.proc = subprocess.Popen(
                [str(py), "-u", "-m", "ecualm", "serve", "--host", "127.0.0.1", "--port", str(self.port)],
                cwd=self.alm_dir, stdout=log, stderr=subprocess.STDOUT,
                env={**os.environ, "PYTHONIOENCODING": "utf-8", **(share_env(self.desk_port) if self.desk_port else {})}, creationflags=NO_WINDOW,
            )
            for _ in range(60):
                if self.port_open():
                    self._set("running", "")
                    return
                if self.proc.poll() is not None:
                    break
                time.sleep(0.5)
            self._set("error", "ECU ALM 서버가 켜지지 않았습니다. 아래 로그를 확인하세요.")
        except Exception as e:  # noqa: BLE001 - 어떤 실패든 화면에 보여 줌
            self._set("error", f"실행 실패: {e}")

    def _set(self, state: str, message: str) -> None:
        with self.lock:
            self.state, self.message = state, message

    def stop(self) -> dict:
        with self.lock:
            p = self.proc
            if not (p and p.poll() is None):
                return {"ok": False, "error": "이 런처가 켠 ECU ALM 이 아닙니다. 직접 켠 창에서 종료하세요."}
            p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
        self._set("stopped", "")
        return {"ok": True}

    def restart(self) -> dict:
        """이 런처가 켠 ECU ALM 을 끄고 다시 켬 (프로그램 파일이 바뀐 뒤 새 코드로). 끄기는 바로, 켜기는 뒤에서 (start)."""
        with self.lock:
            mine = bool(self.proc and self.proc.poll() is None)
        if not mine:
            if self.port_open():                            # 이 런처가 켜지 않은 서버: 같은 폴더의 ECU ALM 이면 종료를 요청하고 새로 켬
                info = self.running_alm()
                if info and not self.ours(info):
                    return {"ok": False, "error": "다른 폴더에서 켠 ECU ALM 이 이 포트를 쓰고 있습니다. 그 ECU ALM 명령 창(검은 창)을 닫으면 웹 데스크톱이 다시 켭니다."}
                if not (info and self.ask_to_stop()):
                    return {"ok": False, "error": "이 웹 데스크톱이 켠 ECU ALM 이 아니고 종료 요청에도 답하지 않습니다. 직접 켠 ECU ALM 명령 창(검은 창)을 닫으면 웹 데스크톱이 다시 켭니다."}
            return self.start()
        r = self.stop()
        if not r.get("ok"):
            return r
        for _ in range(20):                                # 포트가 풀릴 때까지 (Windows 는 잠깐 걸림)
            if not self.port_open():
                break
            time.sleep(0.25)
        return self.start()

    def set_dir(self, path: str) -> dict:
        p = Path(path.strip().strip('"')).expanduser()
        if not is_alm_dir(p):
            return {"ok": False, "error": "ECU ALM 폴더가 아닙니다 (ecualm 폴더와 pyproject.toml 이 있는 폴더를 지정하세요)."}
        with self.lock:
            self.alm_dir = p.resolve()
            self.state, self.message = "stopped", ""
        cfg = load_config(); cfg["alm_dir"] = str(self.alm_dir); save_config(cfg)
        return {"ok": True, "alm_dir": str(self.alm_dir)}


# ---------------------------------------------------------------- ECU ALM 설치 (처음 한 번 + 라이브러리가 바뀌었을 때)
# ECU ALM 의 실행기(run_windows.bat 등)와 같은 방식: ALM 폴더의 .venv 에 requirements.txt 의 라이브러리만 설치하고,
# 프로그램은 그 폴더에서 바로 실행합니다(pip install -e 는 Python 3.9 초기의 오래된 pip 에서 실패하므로 쓰지 않음).
# 설치는 ALM 의 ecualm/deps.py 가 합니다: 버전까지 확인, 오프라인 묶음(wheels/) 우선, 회사 인증서 묶음(.venv/ca-bundle.pem) 사용.

def venv_hint() -> str:
    """venv 를 만들지 못했을 때 이 PC 에서 할 일."""
    if IS_WIN:
        return "Python 을 다시 설치하거나(https://www.python.org/downloads/) ALM 폴더의 .venv 를 지운 뒤 다시 시도하세요."
    if sys.platform == "darwin":
        return "brew install python@3.12  또는 https://www.python.org/downloads/macos/ 에서 설치한 뒤 다시 시도하세요."
    v = f"{sys.version_info[0]}.{sys.version_info[1]}"
    return f"Ubuntu/Debian 이면  sudo apt install python3-venv python{v}-venv  ,  Fedora 면  sudo dnf install python3  후 다시 시도하세요."


BUNDLED_MARK = "ecualm-bundled.txt"      # 묶음에 든 Python 폴더의 표시 (make_package.py --python 이 넣음)


def bundled_python(alm_dir: Path) -> bool:
    """런처가 '라이브러리까지 든 묶음의 Python'으로 떠 있는가. 그러면 .venv 도 설치도 필요 없다.
    표시 파일이 있고, ALM 이 쓰는 라이브러리를 그 Python 이 실제로 갖고 있을 때만 (없으면 평소처럼 .venv)."""
    if not (Path(sys.executable).parent / BUNDLED_MARK).is_file():
        return False
    deps = alm_dir / "ecualm" / "deps.py"
    cmd = [sys.executable, "-I", str(deps), "--check"] if deps.is_file() else [sys.executable, "-c", "import docx, openpyxl"]
    try:
        return subprocess.run(cmd, cwd=alm_dir, capture_output=True, creationflags=NO_WINDOW).returncode == 0
    except OSError:
        return False


def alm_libs_ok(alm_dir: Path, py: Path) -> bool:
    """필요한 라이브러리가 .venv 에 다 있고, 마지막 설치 뒤로 requirements.txt 가 그대로인가."""
    req, mark, deps = alm_dir / "requirements.txt", py.parent.parent / "requirements.installed", alm_dir / "ecualm" / "deps.py"
    if deps.is_file():
        ok = subprocess.run([str(py), "-I", str(deps), "--check"], cwd=alm_dir, capture_output=True, creationflags=NO_WINDOW).returncode == 0
    else:
        ok = subprocess.run([str(py), "-c", "import docx, openpyxl"], cwd=alm_dir, capture_output=True, creationflags=NO_WINDOW).returncode == 0
    if not ok:
        return False
    try:
        return not req.is_file() or req.read_bytes() == mark.read_bytes()
    except OSError:
        return False


_PAC = {}


def pac_proxy(url: str) -> str:
    """Windows 가 이 주소에 쓰는 프록시 (자동 구성 스크립트 PAC · WPAD 포함, 브라우저와 같은 답). 바로 가면 ""."""
    if not IS_WIN:
        return ""
    if url in _PAC:
        return _PAC[url]
    ps = ("$u=[Uri]'" + url + "'; $p=[System.Net.WebRequest]::GetSystemWebProxy().GetProxy($u); "
          "if ($p.Host -ne $u.Host) { $p.GetLeftPart([UriPartial]::Authority) }")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True,
                             timeout=30, creationflags=NO_WINDOW).stdout.strip().splitlines()
    except (OSError, subprocess.SubprocessError):
        out = []
    px = out[-1].strip() if out else ""
    _PAC[url] = px if re.fullmatch(r"https?://[A-Za-z0-9.\-\[\]:]+", px) else ""
    return _PAC[url]


def system_proxy(url: str = "https://pypi.org/simple/") -> str:
    """OS 에 설정된 HTTPS 프록시 (Windows 인터넷 옵션 · macOS 네트워크 설정), 없으면 Windows 의 자동 구성(PAC)이 고르는 것. 없으면 ""."""
    try:
        px = urllib.request.getproxies().get("https", "")
    except Exception:  # noqa: BLE001
        px = ""
    return px or pac_proxy(url)


def install_alm_libs(alm_dir: Path, py: Path, log) -> bool:
    """라이브러리 설치. 회사망이면 인증서 묶음 · 시스템 프록시로 한 번씩 더 시도. 성공하면 requirements.installed 를 남김."""
    deps, req = alm_dir / "ecualm" / "deps.py", alm_dir / "requirements.txt"
    if deps.is_file():
        cmd = [str(py), "-X", "utf8", "-I", str(deps), "--install"]   # -I 는 PYTHONIOENCODING 도 무시: 한국어 아닌 Windows 에서 로그 쓰다 멈추지 않게 -X utf8
    elif req.is_file():
        cmd = [str(py), "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "-r", str(req)]
    else:  # 아주 오래된 ALM
        cmd = [str(py), "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "-e", str(alm_dir)]
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    tried = set()
    while True:
        log.write(f"[launcher] 라이브러리 설치: {' '.join(cmd[2:])}\n"); log.flush()
        r = subprocess.run(cmd, cwd=alm_dir, stdout=log, stderr=subprocess.STDOUT, env=env, creationflags=NO_WINDOW)
        if r.returncode == 0:
            break
        log.flush()
        out = tail(Path(log.name), 40) if hasattr(log, "name") else ""
        if re.search(r"CERTIFICATE_VERIFY_FAILED|SSLError|SSL:", out) and "ca" not in tried and (alm_dir / "ecualm" / "winca.py").is_file() and IS_WIN:
            tried.add("ca")
            log.write("[launcher] 회사망이 HTTPS 를 검사합니다. 이 PC 가 믿는 인증서를 pip 에 넣고 다시 시도합니다 (인증서 확인은 그대로 켜 둠).\n"); log.flush()
            ca = py.parent.parent / "ca-bundle.pem"
            subprocess.run([str(py), "-I", str(alm_dir / "ecualm" / "winca.py"), str(ca)], cwd=alm_dir, stdout=log, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
            if ca.is_file():
                env["PIP_CERT"] = str(ca)
                continue
        # 인증서 묶음으로도 안 되면 (pip 의 --trusted-host): pypi.org · files.pythonhosted.org 만 인증서 확인 없이 한 번 더.
        # 회사의 HTTPS 검사 장비가 바꿔 끼운 인증서를 끝내 확인할 수 없을 때. ECUALM_PIP_STRICT=1 이면 하지 않음.
        if re.search(r"CERTIFICATE_VERIFY_FAILED|SSLError|SSL:", out) and "trusted" not in tried and os.environ.get("ECUALM_PIP_STRICT") != "1":
            tried.add("trusted")
            env["PIP_TRUSTED_HOST"] = "pypi.org files.pythonhosted.org"
            log.write("[launcher] 이 PC 의 인증서로도 pypi.org 를 확인하지 못했습니다. pypi.org · files.pythonhosted.org 만 인증서 확인 없이(trusted-host) 다시 시도합니다.\n"
                      "           (끄려면 ECUALM_PIP_STRICT=1)\n"); log.flush()
            continue
        if re.search(r"ProxyError|Max retries|ConnectTimeout|NewConnectionError|getaddrinfo|Temporary failure|timed out|Network is unreachable|No matching distribution|Could not fetch", out) \
                and "proxy" not in tried and not env.get("HTTPS_PROXY") and system_proxy():
            tried.add("proxy")
            env["HTTPS_PROXY"] = env["HTTP_PROXY"] = system_proxy()
            log.write(f"[launcher] pypi.org 에 바로 닿지 않아 이 PC 의 프록시 설정으로 다시 시도합니다: {env['HTTPS_PROXY']}\n"); log.flush()
            continue
        log.write("[launcher] 설치하지 못했습니다. 회사망이면: ALM 폴더의 run_windows.bat 로 한 번 실행하거나(프록시 자동 구성 · 인증서 처리),\n"
                  "           인터넷이 되는 PC 에서 만든 오프라인 묶음(ecualm-wheels-win64.zip, python build_wheels_bundle.py)을 ALM 폴더에 두세요.\n")
        return False
    if req.is_file():
        try:
            (py.parent.parent / "requirements.installed").write_bytes(req.read_bytes())
        except OSError:
            pass
    return True


def prepare_alm(alm_dir: Path, py: Path, log, set_state) -> bool:
    """ALM 을 켤 수 있게 준비: .venv 확인(망가졌으면 다시 만듦) → 라이브러리 확인 → 없으면 설치. 실패하면 상태를 error 로."""
    venv = py.parent.parent
    if sys.version_info < (3, 9):
        set_state("error", f"ECU ALM 은 Python 3.9 이상이 필요합니다 (런처는 {sys.version.split()[0]}). 새 Python 을 설치하고 다시 실행하세요.")
        return False
    if py.exists() and subprocess.run([str(py), "-c", "import sys"], capture_output=True, creationflags=NO_WINDOW).returncode != 0:
        log.write("[launcher] .venv 가 더 이상 동작하지 않아 다시 만듭니다 (Python 이 옮겨졌거나 업데이트됨)\n"); log.flush()
        shutil.rmtree(venv, ignore_errors=True)
    if not py.exists():
        set_state("installing", "처음 실행이라 가상환경을 만들고 라이브러리를 설치합니다 (몇 분 걸릴 수 있어요)…")
        log.write(f"[launcher] 가상환경 생성: {sys.executable} -m venv {venv}\n"); log.flush()
        r = subprocess.run([sys.executable, "-m", "venv", str(venv)], cwd=alm_dir, stdout=log, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
        if r.returncode != 0 or not py.exists():
            shutil.rmtree(venv, ignore_errors=True)
            set_state("error", "가상환경(.venv)을 만들지 못했습니다. " + venv_hint())
            return False
    if alm_libs_ok(alm_dir, py):
        log.write("[launcher] 라이브러리 이미 설치됨\n"); log.flush()
        return True
    set_state("installing", "필요한 라이브러리를 설치합니다 (처음 한 번 또는 업데이트 뒤, 몇 분 걸릴 수 있어요)…")
    if not install_alm_libs(alm_dir, py, log):
        set_state("error", "라이브러리를 설치하지 못했습니다. 아래 로그의 마지막 줄을 확인하세요.")
        return False
    return True


def tail(path: Path, n: int) -> str:
    try:
        return "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-n:])
    except OSError:
        return ""


# ---------------------------------------------------------------- LLM (AI 에이전트)
# 웹 데스크톱의 에이전트들이 쓰는 LLM 창구. 브라우저는 API 키를 다루지 않고, 런처가 대신 호출합니다.
#   provider "anthropic": Claude API (https://api.anthropic.com/v1/messages)
#   provider "openai"   : OpenAI 호환 /chat/completions (사내 게이트웨이, Ollama, vLLM 등)
# 설정은 launcher.json 의 "llm" 에 저장됩니다. 키는 환경 변수(ANTHROPIC_API_KEY / OPENAI_API_KEY)로도 줄 수 있습니다.

LLM_PROVIDERS = {
    "anthropic": {"base_url": "https://api.anthropic.com", "model": "claude-sonnet-5-5", "env": "ANTHROPIC_API_KEY"},
    "openai": {"base_url": "http://localhost:11434/v1", "model": "", "env": "OPENAI_API_KEY"},
}
ANTHROPIC_VERSION = "2026-10-21"


def llm_settings() -> dict:
    cfg = load_config().get("llm") or {}
    provider = cfg.get("provider") if cfg.get("provider") in LLM_PROVIDERS else "anthropic"
    d = LLM_PROVIDERS[provider]
    file_key = cfg.get("api_key") or ""
    env_key = os.environ.get(d["env"], "")
    return {
        "provider": provider,
        "base_url": (cfg.get("base_url") or d["base_url"]).rstrip("/"),
        "model": cfg.get("model") or d["model"],
        "api_key": file_key or env_key,
        "key_source": "file" if file_key else ("env" if env_key else ""),
    }


def llm_status() -> dict:
    s = llm_settings()
    key = s.pop("api_key")
    # Claude API 는 키가 필수, OpenAI 호환(로컬·사내)은 모델 이름만 있으면 됨
    s["configured"] = bool(key) if s["provider"] == "anthropic" else bool(s["model"])
    s["has_key"] = bool(key)
    s["share_alm"] = (load_config().get("llm") or {}).get("share_alm", True) is not False      # ECU ALM 도 이 연결을 씀 (끄지 않았으면)
    return s


def llm_set_config(data: dict) -> dict:
    provider = str(data.get("provider") or "anthropic")
    if provider not in LLM_PROVIDERS:
        return {"ok": False, "error": "provider 는 anthropic 또는 openai 여야 합니다."}
    base_url = str(data.get("base_url") or "").strip()
    if base_url and not base_url.startswith(("http://", "https://")):
        return {"ok": False, "error": "서버 주소는 http:// 또는 https:// 로 시작해야 합니다."}
    cfg = load_config()
    old = cfg.get("llm") or {}
    new_key = str(data.get("api_key") or "").strip()
    # 키를 비워 두면 기존 키 유지. 단, 제공자나 서버 주소가 바뀌면 예전 키를 다른 서버로 보내지 않도록 지움
    same_target = old.get("provider") == provider and (old.get("base_url") or "") == base_url
    cfg["llm"] = {
        "provider": provider,
        "base_url": base_url,
        "model": str(data.get("model") or "").strip(),
        "api_key": new_key or (old.get("api_key", "") if same_target else ""),
        "share_alm": bool(data["share_alm"]) if "share_alm" in data else old.get("share_alm", True) is not False,
    }
    save_config(cfg)
    return {"ok": True, **llm_status()}


# ---- ECU ALM 과 AI 연결 함께 쓰기
# AI 설정이 없는 ECU ALM 프로젝트(공급자 none)는 여기의 연결을 씁니다 (ecualm/desktop_llm.py).
#   런처가 ECU ALM 을 켤 때 주소(ECUALM_DESKTOP_LLM)와 토큰(ECUALM_DESKTOP_LLM_TOKEN)을 넘기고, ECU ALM 은 그 주소로
#   Claude API · OpenAI 호환 요청을 그대로 보내며 키 자리에 토큰을 넣습니다. 런처가 토큰을 확인하고 진짜 키로 바꿔 LLM 서버에 넘깁니다.
#   키는 런처 밖으로 나가지 않습니다. 토큰은 이 컴퓨터 안에서만 뜻이 있고 launcher.json 에 두어, 런처를 다시 켜도
#   켜져 있던 ECU ALM 이 그대로 씁니다. 'AI 연결' 창에서 함께 쓰기를 끄면 ECU ALM 에는 연결이 없다고 답합니다.
SHARE_PATH = "/api/llm/shared"
_share_token = ""


def share_token() -> str:
    global _share_token
    if not _share_token:
        cfg = load_config()
        t = cfg.get("share_token")
        if not (isinstance(t, str) and re.fullmatch(r"[0-9a-f]{48}", t)):
            t = cfg["share_token"] = secrets.token_hex(24)
            save_config(cfg)
        _share_token = t
    return _share_token


def share_env(port: int) -> dict:
    return {"ECUALM_DESKTOP_LLM": f"http://127.0.0.1:{port}{SHARE_PATH}", "ECUALM_DESKTOP_LLM_TOKEN": share_token()}


def share_info() -> dict:
    s = llm_status()
    return {"configured": bool(s["configured"] and s["share_alm"]),
            "provider": "anthropic" if s["provider"] == "anthropic" else "openai_compatible", "model": s["model"]}


def share_forward(path: str, body: bytes, version: str) -> tuple[int, bytes]:
    """ECU ALM 이 만든 요청을 연결된 LLM 서버로. 모델은 연결에 정해 둔 것만 쓰고, 공급자와 맞지 않는 길은 받지 않음."""
    err = lambda code, msg: (code, json.dumps({"type": "error", "error": {"type": "shared", "message": msg}}, ensure_ascii=False).encode("utf-8"))  # noqa: E731
    s = llm_settings()
    if not share_info()["configured"]:
        return err(401, "웹 데스크톱에 AI 가 연결되지 않았거나 ECU ALM 과 함께 쓰기가 꺼져 있습니다.")
    try:
        data = json.loads(body.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError
    except (ValueError, UnicodeDecodeError):
        return err(400, "JSON 요청이 아닙니다.")
    data["model"] = s["model"]
    data.pop("stream", None)
    headers = {"content-type": "application/json"}
    if s["provider"] == "anthropic" and path == "/v1/messages":
        url = s["base_url"] + "/v1/messages"
        headers.update({"x-api-key": s["api_key"], "anthropic-version": version or ANTHROPIC_VERSION})
    elif s["provider"] == "openai" and path == "/v1/chat/completions":
        url = s["base_url"] + "/chat/completions"
        if s["api_key"]:
            headers["Authorization"] = "Bearer " + s["api_key"]
    else:
        return err(404, "웹 데스크톱의 AI 연결과 맞지 않는 요청입니다.")
    req = urllib.request.Request(url, data=json.dumps(data, ensure_ascii=False).encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:  # noqa: BLE001
        return err(502, f"LLM 서버에 연결할 수 없습니다: {e}")


MAX_CHAT_TURNS = 200                # AI 비서: 앞서 한 말 60번과 그 답 + 최근 대화 30 + 한 요청의 단계 24 (주고받아 두 배)
MAX_CHAT_CHARS = 400_000
# 사용자 말에 붙인 그림 (웹 데스크톱 첫 화면 · AI 비서): [{media_type, data(base64)}]
MAX_CHAT_IMAGES = 4                 # 한 대화에 실어 보낼 수 있는 그림 수
MAX_IMAGE_B64 = 5_000_000           # 그림 하나의 base64 길이 (Claude API 한도 5 MB 아래)
IMAGE_TYPES = ("image/png", "image/jpeg", "image/webp", "image/gif")
_B64_RE = re.compile(r"[A-Za-z0-9+/]+={0,2}")


def chat_images(raw) -> list[dict] | str:
    if raw is None:
        return []
    if not isinstance(raw, list):
        return "images 는 목록이어야 합니다."
    out = []
    for im in raw:
        if not isinstance(im, dict) or im.get("media_type") not in IMAGE_TYPES or not isinstance(im.get("data"), str):
            return "그림은 {media_type: image/png · jpeg · webp · gif, data: base64} 이어야 합니다."
        data = im["data"]
        if not data or len(data) > MAX_IMAGE_B64 or not _B64_RE.fullmatch(data):
            return "그림이 너무 크거나 형식이 올바르지 않습니다 (한 장에 약 3.7 MB 까지)."
        out.append({"media_type": im["media_type"], "data": data})
    return out


def chat_messages(data: dict) -> list[dict] | str:
    """prompt 하나, 또는 여러 턴의 대화(messages: [{role: user|assistant, content}]). 마지막은 사용자 말이어야 함."""
    msgs = data.get("messages")
    if msgs is None:
        prompt = str(data.get("prompt") or "")
        return [{"role": "user", "content": prompt}] if prompt else "prompt 가 비어 있습니다."
    if not isinstance(msgs, list) or not msgs:
        return "messages 가 비어 있습니다."
    out = []
    for m in msgs[-MAX_CHAT_TURNS:]:
        if not isinstance(m, dict) or m.get("role") not in ("user", "assistant") or not isinstance(m.get("content"), str):
            return "messages 의 각 항목은 {role: user|assistant, content: 문자열} 이어야 합니다."
        images = chat_images(m.get("images"))
        if isinstance(images, str):
            return images
        if images and m["role"] != "user":
            return "그림은 사용자 말에만 붙일 수 있습니다."
        if out and out[-1]["role"] == m["role"]:          # 같은 쪽이 연달아 말하면 한 턴으로 합침 (Claude API 는 번갈아 와야 함)
            out[-1]["content"] += "\n\n" + m["content"]
            if images:
                out[-1]["images"] = out[-1].get("images", []) + images
        else:
            out.append({"role": m["role"], "content": m["content"], **({"images": images} if images else {})})
    while out and out[0]["role"] != "user":
        out.pop(0)
    if not out or out[-1]["role"] != "user":
        return "마지막 메시지는 사용자 말이어야 합니다."
    if sum(len(m["content"]) for m in out) > MAX_CHAT_CHARS:
        return "대화가 너무 깁니다. 새 대화로 시작하세요."
    if sum(len(m.get("images", ())) for m in out) > MAX_CHAT_IMAGES:
        return f"그림은 한 번에 {MAX_CHAT_IMAGES}장까지 보낼 수 있습니다."
    return out


def provider_turns(turns: list[dict], provider: str) -> list[dict]:
    """그림이 붙은 사용자 말을 각 서버의 형식으로 (Claude: image 블록, OpenAI 호환: image_url 데이터 주소). 그림이 없으면 글 그대로."""
    out = []
    for m in turns:
        ims = m.get("images")
        if not ims:
            out.append({"role": m["role"], "content": m["content"]})
        elif provider == "anthropic":
            out.append({"role": m["role"], "content": [{"type": "image", "source": {"type": "base64", "media_type": i["media_type"], "data": i["data"]}} for i in ims]
                        + [{"type": "text", "text": m["content"]}]})
        else:
            out.append({"role": m["role"], "content": [{"type": "text", "text": m["content"]}]
                        + [{"type": "image_url", "image_url": {"url": f"data:{i['media_type']};base64,{i['data']}"}} for i in ims]})
    return out


LLM_BUSY = (408, 409, 429, 500, 502, 503, 504, 529)


def retry_after(v) -> int | None:
    """서버가 알려 준 기다릴 초 (Retry-After). 날짜 꼴이거나 없으면 None."""
    try:
        return max(1, min(120, round(float(v))))
    except (TypeError, ValueError):
        return None


def llm_error_text(body: str) -> str:
    """LLM 서버의 오류 본문에서 사람이 읽을 말만 꺼냄: {"error": {"message": …}} · {"error": …} · {"message": …} · {"detail": …}. 아니면 앞부분 그대로."""
    try:
        j = json.loads(body)
        e = j.get("error", j) if isinstance(j, dict) else j
        for x in ([e.get("message"), e.get("detail")] if isinstance(e, dict) else [e]):
            if isinstance(x, str) and x.strip():
                return " ".join(x.split())[:300]
    except ValueError:
        pass
    return " ".join(re.sub(r"<(style|script)\b.*?</\1>|<[^>]*>", " ", body, flags=re.S | re.I).split())[:300]


# 프롬프트 캐시 (Claude API): 긴 지침과 앞선 대화에 표시(cache_control)를 붙이면, 서버가 거기까지를 5분 동안 기억해 두고
# 다음 호출에서는 다시 읽지 않습니다 (읽는 값은 보통 입력의 5~10%, 처음 올릴 때만 1.25배). AI 비서는 한 요청에 같은 지침을
# 여러 번(단계마다) 보내므로 그만큼 싸지고 빨라집니다. OpenAI 호환 서버는 앞부분이 같으면 스스로 캐시하므로 붙일 것이 없습니다.
CACHE_MIN = 2000                    # 이보다 짧은 지침에는 붙이지 않음 (캐시에 올라가는 최소 길이에 못 미침)
NO_CACHE: set[str] = set()          # cache_control 을 받지 않는 서버 (base_url). 한 번 거절하면 이 실행 동안 붙이지 않음
NO_STREAM: set[str] = set()         # stream 이 되지 않는 서버. 이 실행 동안 한꺼번에 받음
STREAM_FAILS: dict[str, int] = {}   # 스트림으로는 못 받고 한꺼번에는 받은 횟수 (두 번이면 NO_STREAM. 거절이라고 분명히 말하면 바로)
_CACHE_REFUSED = re.compile(r"cache|extra|unknown|unexpected|unrecogni|not permitted|additional propert", re.I)


def llm_prepare(data: dict):
    """요청에서 (설정, 지침, 대화, 답 길이 한도) 를 꺼냄. 보낼 수 없으면 화면에 줄 오류 dict."""
    s = llm_settings()
    turns = chat_messages(data)
    if isinstance(turns, str):
        return {"ok": False, "error": turns}
    try:
        max_tokens = max(1, min(8000, int(data.get("max_tokens") or 2000)))
    except (TypeError, ValueError):
        max_tokens = 2000
    if s["provider"] == "anthropic" and not s["api_key"]:
        return {"ok": False, "error": "Claude API 키가 없습니다. 'AI 연결' 탭에서 입력하세요."}
    if s["provider"] != "anthropic" and not s["model"]:
        return {"ok": False, "error": "모델 이름이 없습니다. 'AI 연결' 탭에서 입력하세요."}
    return s, str(data.get("system") or ""), turns, max_tokens


def llm_cached(s: dict, system: str) -> bool:
    return s["provider"] == "anthropic" and len(system) >= CACHE_MIN and s["base_url"] not in NO_CACHE


def llm_request(s: dict, system: str, turns: list[dict], max_tokens: int, stream: bool = False, cache: bool = True) -> tuple[str, dict, dict]:
    """LLM 서버에 보낼 (주소, 헤더, 본문)."""
    headers = {"content-type": "application/json"}
    if s["provider"] == "anthropic":
        url = s["base_url"] + "/v1/messages"
        headers.update({"x-api-key": s["api_key"], "anthropic-version": ANTHROPIC_VERSION})
        msgs = provider_turns(turns, "anthropic")
        body = {"model": s["model"], "max_tokens": max_tokens, "messages": msgs}
        if system and cache and llm_cached(s, system):
            mark = {"cache_control": {"type": "ephemeral"}}
            body["system"] = [{"type": "text", "text": system, **mark}]           # 표시 1: 지침 (단계마다 · 요청마다 같음)
            # 말은 모두 글 블록으로: 표시가 붙었던 말이 다음 단계에서 다른 꼴로 가면 앞부분이 달라 보일 수 있음
            msgs = [{"role": m["role"], "content": m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]} for m in msgs]
            last = msgs[-1]["content"]
            if last[-1].get("type") == "text" and last[-1].get("text", "").strip():
                msgs[-1]["content"] = last[:-1] + [{**last[-1], **mark}]          # 표시 2: 대화의 끝 (다음 단계가 여기까지를 캐시에서 읽음)
            body["messages"] = msgs
        elif system:
            body["system"] = system
    else:
        url = s["base_url"] + "/chat/completions"
        if s["api_key"]:
            headers["Authorization"] = "Bearer " + s["api_key"]
        msgs = ([{"role": "system", "content": system}] if system else []) + provider_turns(turns, "openai")
        body = {"model": s["model"], "max_tokens": max_tokens, "messages": msgs}
    if stream:
        body["stream"] = True
    return url, headers, body


def _num(v) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else 0


def llm_usage(provider: str, u) -> dict | None:
    """서버가 알려 준 토큰 수를 한 꼴로: in(캐시에 없어 새로 읽은 입력) · out · cache_read(캐시에서 읽음) · cache_write(캐시에 올림)."""
    if not isinstance(u, dict):
        return None
    if provider == "anthropic":
        return {"in": _num(u.get("input_tokens")), "out": _num(u.get("output_tokens")),
                "cache_read": _num(u.get("cache_read_input_tokens")), "cache_write": _num(u.get("cache_creation_input_tokens"))}
    d = u.get("prompt_tokens_details")
    hit = _num(d.get("cached_tokens")) if isinstance(d, dict) else 0
    return {"in": max(0, _num(u.get("prompt_tokens")) - hit), "out": _num(u.get("completion_tokens")), "cache_read": hit, "cache_write": 0}


def llm_http_error(e: urllib.error.HTTPError, detail: str | None = None) -> dict:
    detail = llm_error_text(e.read(20000).decode("utf-8", "replace")) if detail is None else detail
    # busy: 잠시 뒤 다시 보내면 될 만한 오류. 다시 보내는 일은 화면이 함 (기다리는 것을 보여 주고, 중지할 수 있게)
    return {"ok": False, "error": f"LLM 서버 오류 {e.code}: {detail}", "status": e.code,
            "busy": e.code in LLM_BUSY, "retry_after": retry_after(e.headers.get("Retry-After"))}


def llm_answer(s: dict, out: dict) -> dict:
    """한꺼번에 받은 답(JSON)에서 글 · 잘렸는지 · 토큰 수."""
    try:
        if s["provider"] == "anthropic":
            text = "".join(b.get("text", "") for b in out.get("content", []) if b.get("type") == "text")
            cut = out.get("stop_reason") == "max_tokens"
        else:
            text = out["choices"][0]["message"]["content"] or ""
            cut = out["choices"][0].get("finish_reason") == "length"
    except (KeyError, IndexError, TypeError, AttributeError):
        return {"ok": False, "error": "LLM 응답 형식을 해석하지 못했습니다."}
    return llm_done(s, text, cut, llm_usage(s["provider"], out.get("usage")))


def llm_done(s: dict, text: str, cut: bool, usage: dict | None) -> dict:
    if not text:
        return {"ok": False, "error": "LLM 이 빈 응답을 보냈습니다.", "empty": True}
    out = {"ok": True, "text": text, "model": s["model"], "cut": cut}      # cut: max_tokens 에 닿아 답이 끝까지 오지 않음
    if usage:
        out["usage"] = usage
    return out


def llm_chat(data: dict, timeout: float = 180) -> dict:
    """한꺼번에 받기. 답: {ok, text, model, cut, usage?} 또는 {ok: False, error, busy?, retry_after?, status?}"""
    ready = llm_prepare(data)
    if isinstance(ready, dict):
        return ready
    s, system, turns, max_tokens = ready
    for cache in (True, False):
        cached = cache and llm_cached(s, system)
        url, headers, body = llm_request(s, system, turns, max_tokens, cache=cache)
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = llm_error_text(e.read(20000).decode("utf-8", "replace"))
            if cached and e.code == 400 and _CACHE_REFUSED.search(detail):      # 캐시 표시를 모르는 서버: 빼고 다시 보냄
                NO_CACHE.add(s["base_url"])
                continue
            return llm_http_error(e, detail)
        except Exception as e:  # noqa: BLE001 - 연결 실패 사유를 그대로 화면에 보여 줌
            return {"ok": False, "error": f"LLM 서버에 연결할 수 없습니다: {e}"}
        return llm_answer(s, out)
    return {"ok": False, "error": "LLM 서버에 보내지 못했습니다."}


class StreamStopped(Exception):
    """받는 쪽(브라우저)이 끊음: LLM 서버에서 더 받지 않음."""


def sse_events(r):
    """SSE 응답에서 data 를 하나씩 (JSON 으로 읽은 것). "[DONE]" 과 읽지 못한 줄은 건너뜀."""
    buf: list[str] = []
    for raw in r:
        line = raw.decode("utf-8", "replace").rstrip("\r\n")
        if line.startswith("data:"):
            buf.append(line[5:].lstrip(" "))
            continue
        if line or not buf:
            continue                                  # event: · id: · 주석(:) 줄은 쓰지 않음
        data, buf = "\n".join(buf), []
        if data.strip() == "[DONE]":
            yield {"[DONE]": True}
            continue
        try:
            j = json.loads(data)
        except ValueError:
            continue
        if isinstance(j, dict):
            yield j
    if buf:                                           # 빈 줄 없이 끝난 마지막 것
        data = "\n".join(buf)
        if data.strip() == "[DONE]":
            yield {"[DONE]": True}
            return
        try:
            j = json.loads(data)
            if isinstance(j, dict):
                yield j
        except ValueError:
            pass


def llm_stream(data: dict, emit, timeout: float = 180) -> dict:
    """만들어지는 대로 받기: 글 조각마다 emit(조각) 을 부르고, 끝나면 llm_chat 과 같은 답을 돌려줌.
    emit 이 StreamStopped 를 던지면(받는 쪽이 끊음) 바로 그만 받음.
    스트림으로 받지 못하면(서버나 사이의 프록시가 모름) 한꺼번에 받아 한 조각으로 넘기고, 그런 서버는 다음부터 묻지 않음.
    글이 오다가 끊기면 busy 로 알림 (화면이 받던 글을 지우고 다시 보냄)."""
    ready = llm_prepare(data)
    if isinstance(ready, dict):
        return ready
    s, system, turns, max_tokens = ready
    base = s["base_url"]
    if base in NO_STREAM:
        return llm_whole(data, emit, timeout)
    sent = [0]

    def out(text: str) -> None:
        sent[0] += 1
        emit(text)

    def whole(refused: bool) -> dict:
        res = llm_whole(data, emit, timeout)
        if res.get("ok"):
            STREAM_FAILS[base] = STREAM_FAILS.get(base, 0) + 1
            if refused or STREAM_FAILS[base] >= 2:
                NO_STREAM.add(base)
        return res

    for cache in (True, False):
        cached = cache and llm_cached(s, system)
        url, headers, body = llm_request(s, system, turns, max_tokens, stream=True, cache=cache)
        headers["accept"] = "text/event-stream"
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                if "event-stream" not in (r.headers.get("Content-Type") or "").lower():      # stream 을 무시하고 한꺼번에 답한 서버
                    res = llm_answer(s, json.loads(r.read().decode("utf-8")))
                    if res.get("ok"):
                        emit(res["text"])
                    return res
                return llm_read_stream(s, r, out)
        except urllib.error.HTTPError as e:
            detail = llm_error_text(e.read(20000).decode("utf-8", "replace"))
            if cached and e.code == 400 and _CACHE_REFUSED.search(detail):
                NO_CACHE.add(base)
                continue
            if e.code in LLM_BUSY or e.code in (401, 403):                # 바쁨 · 키 문제는 한꺼번에 받아도 같음
                return llm_http_error(e, detail)
            res = whole(bool(re.search(r"stream", detail, re.I)))
            return res if res.get("ok") else llm_http_error(e, detail)
        except StreamStopped:
            return {"ok": False, "error": "중지했습니다.", "stopped": True}
        except Exception as e:  # noqa: BLE001 - 연결 실패 · 도중에 끊김 · 읽지 못한 답
            if sent[0]:
                return {"ok": False, "busy": True, "error": f"AI 의 답을 받다가 끊겼습니다: {e}"}
            try:
                return whole(False)
            except StreamStopped:
                return {"ok": False, "error": "중지했습니다.", "stopped": True}
    return {"ok": False, "error": "LLM 서버에 보내지 못했습니다."}


def llm_whole(data: dict, emit, timeout: float) -> dict:
    res = llm_chat(data, timeout)
    if res.get("ok"):
        try:
            emit(res["text"])
        except StreamStopped:
            return {"ok": False, "error": "중지했습니다.", "stopped": True}
    return res


def llm_read_stream(s: dict, r, emit) -> dict:
    """SSE 를 끝까지 읽음. Claude: content_block_delta 의 text_delta · message_start/message_delta 의 usage 와 stop_reason · error.
    OpenAI 호환: choices[0].delta.content · finish_reason · (있으면) usage.
    끝났다는 표시(message_stop · stop_reason · finish_reason · [DONE]) 없이 끊기면 다 받은 것이 아님 (busy 로 알림)."""
    parts: list[str] = []
    cut, raw, ended = False, {}, False
    for ev in sse_events(r):
        if s["provider"] == "anthropic":
            t = ev.get("type")
            if t == "content_block_delta":
                d = ev.get("delta") or {}
                if d.get("type") == "text_delta" and d.get("text"):
                    parts.append(d["text"])
                    emit(d["text"])
            elif t == "message_start":
                raw.update((ev.get("message") or {}).get("usage") or {})
            elif t == "message_delta":
                raw.update(ev.get("usage") or {})
                stop = (ev.get("delta") or {}).get("stop_reason")
                cut, ended = cut or stop == "max_tokens", ended or bool(stop)
            elif t == "message_stop":
                ended = True
            elif t == "error":
                e = ev.get("error") or {}
                kind = str(e.get("type") or "")
                return {"ok": False, "error": f"LLM 서버 오류: {' '.join(str(e.get('message') or kind or '알 수 없는 오류').split())[:300]}",
                        "busy": kind in ("overloaded_error", "rate_limit_error", "api_error", "timeout_error")}
        else:
            if ev.get("[DONE]"):
                ended = True
                continue
            if isinstance(ev.get("error"), (dict, str)):
                return {"ok": False, "error": f"LLM 서버 오류: {llm_error_text(json.dumps(ev))}"}
            if isinstance(ev.get("usage"), dict):
                raw = ev["usage"]
            for c in (ev.get("choices") or [])[:1]:
                text = (c.get("delta") or {}).get("content")
                if isinstance(text, str) and text:
                    parts.append(text)
                    emit(text)
                cut, ended = cut or c.get("finish_reason") == "length", ended or bool(c.get("finish_reason"))
    if not ended:
        return {"ok": False, "busy": True, "error": "AI 의 답이 도중에 끊겼습니다."}
    return llm_done(s, "".join(parts), cut, llm_usage(s["provider"], raw) if raw else None)


class LlmCheck:
    """AI 연결 확인 (POST /api/llm/check): 아주 짧은 말을 한 번 보내 정말 답이 오는지 봄.
    키 · 모델 이름 · 서버 주소 · 사용 한도가 모두 맞아야 답이 오므로, 설정만 보는 llm_status 와 달리 '쓸 수 있는지'를 앎.
    같은 설정이면 KEEP 초 동안 앞의 답을 그대로 줌(창을 여러 번 열거나 새로고침해도 다시 보내지 않게). force 는 MIN_GAP 초만 지킴."""
    KEEP, MIN_GAP, TIMEOUT = 45.0, 3.0, 20.0

    def __init__(self):
        self.lock = threading.Lock()
        self.key: tuple | None = None
        self.at = 0.0
        self.out: dict = {}

    def run(self, force: bool = False) -> dict:
        with self.lock:                                   # 한꺼번에 물어도 한 번만 보냄
            s = llm_settings()
            st = llm_status()
            if not st["configured"]:
                return {"ok": False, "state": "setup", "error": "AI 연결 설정이 없습니다"}
            key = (s["provider"], s["base_url"], s["model"], s["api_key"])
            if key == self.key and time.monotonic() - self.at < (self.MIN_GAP if force else self.KEEP):
                return self.out
            t0 = time.monotonic()
            r = llm_chat({"prompt": "‘연결됨’이라고만 답하세요.", "max_tokens": 16}, timeout=self.TIMEOUT)
            ok = bool(r.get("ok") or r.get("empty"))      # 생각하는 모델은 짧은 한도에서 글 없이 끝나기도 함: 답은 온 것
            self.out = {"ok": ok, "state": "ok" if ok else "fail", "model": s["model"], "error": "" if ok else r.get("error") or "알 수 없는 오류",
                        "ms": round((time.monotonic() - t0) * 1000)}
            self.key, self.at = key, time.monotonic()
            return self.out


LLM_CHECK = LlmCheck()


# ---------------------------------------------------------------- AI 비서의 변경 기록 (assistant-log.jsonl)
# 승인 카드에 사람이 답한 것과 그 결과를 한 줄씩 덧붙임. 고치거나 지우지 않음: 같은 id 의 뒷줄이 앞줄에 더해짐(되돌림 표시 등).
# 누가 했는지와 시각은 화면이 보낸 값이 아니라 여기서 적음. 자기 기록만 볼 수 있음.
ASST_LOG = HERE / "assistant-log.jsonl"
ASST_LOG_ID = re.compile(r"^[A-Za-z0-9_-]{4,40}$")
ASST_LOG_KEYS = ("request", "tool", "agent", "what", "before", "after", "from", "lines", "decision", "state", "summary", "changed", "undo", "undoes", "undone")
ASST_LOG_MAX = 32 * 1024            # 한 줄
_ASST_LOG_LOCK = threading.Lock()


def assistant_log_add(entry: dict, user: str) -> dict:
    if not isinstance(entry, dict) or not ASST_LOG_ID.match(str(entry.get("id") or "")):
        return {"ok": False, "error": "기록의 id 가 올바르지 않습니다"}
    row = {"id": entry["id"], "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "user": user,
           **{k: entry[k] for k in ASST_LOG_KEYS if entry.get(k) not in (None, "", [])}}
    line = json.dumps(row, ensure_ascii=False)
    if len(line.encode("utf-8")) > ASST_LOG_MAX:      # 되돌리는 데 쓰는 값은 자르지 않음: 너무 크면 빼고 글만 남김
        row = {k: (v[:1000] if isinstance(v, str) else v) for k, v in row.items() if k not in ("undo", "lines", "from")}
        line = json.dumps(row, ensure_ascii=False)
    try:
        with _ASST_LOG_LOCK, open(ASST_LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError as e:
        return {"ok": False, "error": f"변경 기록을 쓰지 못했습니다: {e}"}
    return {"ok": True, "at": row["at"]}


def assistant_log_list(user: str, limit: int = 200) -> dict:
    out: dict[str, dict] = {}
    try:
        with _ASST_LOG_LOCK, open(ASST_LOG, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    row = json.loads(line)
                    if row.get("user") != user:
                        continue
                    old = out.get(row["id"])
                    out[row["id"]] = {**old, **row, "at": old["at"]} if old else row
                except (ValueError, KeyError, AttributeError, TypeError):
                    continue
    except FileNotFoundError:
        pass
    except OSError as e:
        return {"ok": False, "error": f"변경 기록을 읽지 못했습니다: {e}"}
    rows = list(out.values())
    return {"ok": True, "entries": rows[-limit:][::-1], "total": len(rows)}


# ---------------------------------------------------------------- AI 비서의 문제 · 개선 접수 (assistant-reports.jsonl)
# AI 비서로 일하다 안 되거나 고쳤으면 하는 것을 사용자가 접수함. 화면이 보낸 진단 정보(한 일의 흐름 · 오류 · 화면 상태)에
# 런처가 그때의 툴 상태 · 받은 버전 · 로그 끝부분을 붙여 한 줄로 덧붙임. 누가 · 언제 · 접수 번호는 화면이 보낸 값이 아니라 여기서 적음.
# 자기가 접수한 것은 누구나 보고(런처 쪽 정보는 빼고), 모든 접수와 런처 로그는 ECU ALM 의 관리자만 봄.
# 관리자의 상태 · 답은 같은 id 의 뒷줄로 덧붙이고, 지울 때만 파일을 다시 씀. API 키 · 비밀번호 · 로그인 쿠키로 보이는 글은 가려서 저장.
ASST_REPORTS = HERE / "assistant-reports.jsonl"
REPORT_KINDS = ("trouble", "idea")                       # 문제 · 오류 / 개선 제안
REPORT_STATES = ("new", "checking", "done", "hold")      # 접수 · 확인 중 · 해결 · 보류
REPORT_ID = re.compile(r"^R\d{6}-\d{3,6}$")
REPORT_BODY_MAX = 512 * 1024         # 화면이 보내는 요청 하나
REPORT_CONTEXT_MAX = 200 * 1024      # 그 안의 진단 정보
REPORT_SUMMARY = ("id", "at", "user", "name", "role", "kind", "title", "state", "note", "updated_at", "by")
REPORT_TOOLS = (("alm", "alm_dir"), ("aod", "aod_dir"), ("aic", "aic_dir"), ("diag", "diag_dir"), ("safety", "safety_dir"),
                ("voice", "voice_dir"), ("meet", "meet_dir"), ("dfmea", "dfmea_dir"))
_REPORT_LOCK = threading.Lock()
_SECRETS = (
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{8,}"), "sk-***"),
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/=\-]{8,}"), r"\1 ***"),
    (re.compile(r"(?i)\b(ecualm_sid|x-api-key|api[_-]?key|authorization|password|passwd|secret|token)(\\?\"?\s*[:=]\s*\\?\"?)[^\s\"',;&\\]{4,}"), r"\1\2***"),
)


def mask_secrets(v):
    """글 · 목록 · 사전 안의 모든 글에서 API 키 · 토큰 · 비밀번호 · 로그인 쿠키로 보이는 값을 *** 로."""
    if isinstance(v, str):
        for rx, to in _SECRETS:
            v = rx.sub(to, v)
        return v
    if isinstance(v, list):
        return [mask_secrets(x) for x in v]
    if isinstance(v, dict):
        return {str(k): mask_secrets(x) for k, x in v.items()}
    return v


def git_rev(folder) -> str:
    """그 폴더가 받은 저장소의 커밋 (앞 12자). git 을 부르지 않고 .git 만 읽음. 저장소가 아니거나 모르면 ''."""
    try:
        g = Path(folder) / ".git"
        if g.is_file():                                  # worktree: "gitdir: 경로"
            t = g.read_text(encoding="utf-8", errors="replace").strip()
            if not t.startswith("gitdir:"):
                return ""
            g = (Path(folder) / t[7:].strip()).resolve()
        head = (g / "HEAD").read_text(encoding="utf-8", errors="replace").strip()
        if head.startswith("ref:"):
            ref = head[4:].strip()
            if not re.fullmatch(r"refs/[A-Za-z0-9._/\-]+", ref) or ".." in ref:
                return ""
            if (g / ref).is_file():
                head = (g / ref).read_text(encoding="utf-8", errors="replace").strip()
            else:
                packed = (g / "packed-refs").read_text(encoding="utf-8", errors="replace").splitlines()
                head = next((ln.split(" ")[0] for ln in packed if ln.endswith(" " + ref)), "")
        return head[:12] if re.fullmatch(r"[0-9a-f]{40,64}", head) else ""
    except OSError:
        return ""


def report_logs() -> dict:
    """런처가 남기는 로그의 끝부분 (ECU ALM · SW DFMEA · 회의 서버가 찍은 것). 비밀로 보이는 글은 가림."""
    return {name: mask_secrets(tail(path, n)) for name, path, n in (("alm.log", LOG, 200), ("swdfmea.log", DFMEA_LOG, 120), ("meeting.log", MEET_LOG, 80))}


def report_server_info(h) -> dict:
    """지금 런처 쪽 사정: 툴마다 상태 · 폴더 · 받은 버전, AI 연결(키는 빼고), 로그 끝부분. 접수할 때 함께 적고, 관리자가 다시 볼 수도 있음."""
    tools = {}
    for name, key in REPORT_TOOLS:
        obj = getattr(h, name, None)
        if obj is None:
            continue
        try:
            st = obj.status()
        except Exception as e:  # noqa: BLE001
            st = {"error": str(e)[:200]}
        folder = str(st.get(key) or "")
        tools[name] = {**{k: st[k] for k in ("state", "message", "found", "started_here", "error") if st.get(k) not in (None, "")},
                       "dir": folder, "rev": git_rev(folder) if folder else ""}
    llm = llm_status()
    return {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "launcher": {"rev": git_rev(HERE), "dir": str(HERE), "python": sys.version.split()[0], "os": f"{platform.system()} {platform.release()}".strip()},
            "tools": tools, "llm": {k: llm.get(k) for k in ("provider", "base_url", "model", "configured", "has_key", "key_source")},
            "logs": report_logs()}


def _report_rows() -> dict:
    """id -> 접수 (뒷줄의 상태 · 답이 더해진 것). 깨진 줄과 바탕 줄이 없는 뒷줄은 건너뜀. 부르는 쪽이 잠금을 잡음."""
    out: dict[str, dict] = {}
    try:
        with open(ASST_REPORTS, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    row = json.loads(line)
                    rid = row["id"]
                    if rid in out:
                        out[rid] = {**out[rid], **{k: row[k] for k in ("state", "note", "updated_at", "by") if k in row}}
                    elif row.get("kind") in REPORT_KINDS:
                        out[rid] = row
                except (ValueError, KeyError, TypeError):
                    continue
    except FileNotFoundError:
        pass
    return out


def report_add(data, user: dict | None, server: dict | None) -> dict:
    """접수 하나를 적음. user: 로그인한 사람(모르면 None), server: report_server_info 의 결과."""
    if not isinstance(data, dict) or data.get("kind") not in REPORT_KINDS:
        return {"ok": False, "error": "접수 종류가 올바르지 않습니다"}
    title = " ".join(str(data.get("title") or "").split())[:200] if isinstance(data.get("title"), str) else ""
    detail = data.get("detail").strip()[:8000] if isinstance(data.get("detail"), str) else ""
    if not title:
        return {"ok": False, "error": "제목을 적어 주세요"}
    ctx = mask_secrets(data.get("context")) if isinstance(data.get("context"), dict) else {}
    size = lambda v: len(json.dumps(v, ensure_ascii=False).encode("utf-8"))      # noqa: E731
    if size(ctx) > REPORT_CONTEXT_MAX and "talk" in ctx:                         # 너무 크면 대화부터 뺌
        ctx = {**{k: v for k, v in ctx.items() if k != "talk"}, "cut": "너무 커서 대화 내용을 뺐습니다"}
    if size(ctx) > REPORT_CONTEXT_MAX:
        ctx = {"cut": "진단 정보가 너무 커서 싣지 못했습니다"}
    u = user or {}
    row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "user": str(u.get("username") or ""), "name": str(u.get("name") or ""),
           "role": str(u.get("role_label") or u.get("role") or ""), "kind": data["kind"], "title": mask_secrets(title), "detail": mask_secrets(detail),
           "state": "new", "context": ctx, "server": server or {}}
    try:
        with _REPORT_LOCK:
            day = "R" + time.strftime("%y%m%d") + "-"
            n = 1 + max((int(i[len(day):]) for i in _report_rows() if i.startswith(day)), default=0)
            row = {"id": f"{day}{n:03d}", **row}
            with open(ASST_REPORTS, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError as e:
        return {"ok": False, "error": f"접수를 저장하지 못했습니다: {e}"}
    return {"ok": True, "id": row["id"], "at": row["at"]}


def report_list(user: str, admin: bool, full: bool = False) -> dict:
    """접수 목록, 새것부터. 관리자는 모두, 아니면 자기가 접수한 것만. full(관리자만): 진단 정보 · 로그까지 통째로."""
    try:
        with _REPORT_LOCK:
            rows = list(_report_rows().values())
    except OSError as e:
        return {"ok": False, "error": f"접수를 읽지 못했습니다: {e}"}
    if not admin:
        rows = [r for r in rows if r.get("user") == user]
    counts = {s: sum(1 for r in rows if r.get("state") == s) for s in REPORT_STATES}
    if not (full and admin):
        rows = [{**{k: r[k] for k in REPORT_SUMMARY if k in r}, "trouble": ((r.get("context") or {}).get("trouble") or [])[:3]} for r in rows]
    return {"ok": True, "admin": admin, "user": user, "reports": rows[::-1], "counts": counts}


def report_get(rid: str, user: str, admin: bool) -> dict:
    """접수 하나. 남의 것은 관리자만. 런처 쪽 정보(툴 폴더 · 로그)는 관리자에게만 줌."""
    try:
        with _REPORT_LOCK:
            row = _report_rows().get(rid)
    except OSError as e:
        return {"ok": False, "error": f"접수를 읽지 못했습니다: {e}"}
    if not row or not (admin or row.get("user") == user):
        return {"ok": False, "error": "없는 접수입니다"}
    return {"ok": True, "admin": admin, "report": row if admin else {k: v for k, v in row.items() if k != "server"}}


def report_update(rid: str, data, by: str) -> dict:
    """관리자가 상태를 바꾸거나 답을 적음. 뒷줄로 덧붙임."""
    if not isinstance(data, dict):
        return {"ok": False, "error": "바꿀 내용이 없습니다"}
    new: dict = {}
    if "state" in data:
        if data["state"] not in REPORT_STATES:
            return {"ok": False, "error": "없는 상태입니다"}
        new["state"] = data["state"]
    if "note" in data:
        if not isinstance(data["note"], str):
            return {"ok": False, "error": "답은 글이어야 합니다"}
        new["note"] = mask_secrets(data["note"].strip()[:4000])
    if not new:
        return {"ok": False, "error": "바꿀 내용이 없습니다"}
    new.update(updated_at=time.strftime("%Y-%m-%dT%H:%M:%S%z"), by=by)
    try:
        with _REPORT_LOCK:
            if rid not in _report_rows():
                return {"ok": False, "error": "없는 접수입니다"}
            with open(ASST_REPORTS, "a", encoding="utf-8") as f:
                f.write(json.dumps({"id": rid, **new}, ensure_ascii=False) + "\n")
    except OSError as e:
        return {"ok": False, "error": f"접수를 고치지 못했습니다: {e}"}
    return {"ok": True, **new}


def report_delete(rid: str) -> dict:
    """관리자가 접수 하나를 지움 (그 접수의 줄을 모두 뺌). 다른 줄은 그대로."""
    try:
        with _REPORT_LOCK:
            if rid not in _report_rows():
                return {"ok": False, "error": "없는 접수입니다"}
            keep = []
            with open(ASST_REPORTS, encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        if json.loads(line).get("id") == rid:
                            continue
                    except (ValueError, AttributeError):
                        pass
                    keep.append(line if line.endswith("\n") else line + "\n")
            tmp = ASST_REPORTS.with_name("assistant-reports.tmp.jsonl")       # .jsonl 로 끝나야 화면에 내보내지 않음
            tmp.write_text("".join(keep), encoding="utf-8")
            os.replace(tmp, ASST_REPORTS)
    except OSError as e:
        return {"ok": False, "error": f"접수를 지우지 못했습니다: {e}"}
    return {"ok": True}


# ---------------------------------------------------------------- AllInOne ↔ ECU ALM (/alm/*)
# AllInOne 페이지의 [ECU-ALM에서 불러오기]·[ECU-ALM에 보내기]가 부르는 경로입니다 (pcb-viewer 의 scripts/almproxy.mjs 와 같은 약속).
# 토큰 대신, 브라우저가 이미 가진 ECU ALM 로그인 쿠키(같은 localhost)를 ECU ALM 에 그대로 넘깁니다.
# 그래서 ECU ALM 창에서 로그인한 사람의 권한으로만 동작하고, 이 경로들 말고는 ECU ALM 에 닿지 않습니다.

ALM_COOKIES = ("ecualm_sid", "ecualm_proj")
MAX_PKG = 64 * 1024 * 1024
# AI 비서가 SW DFMEA 에 쓸 수 있는 경로. 행 지우기는 되살리기(restore)와 함께만. 시험 지우기 · 진행자의 결정(feedback/decide) · 설정은 넣지 않음: 그 창에서 사람이 함
DFMEA_API = {"GET": {"/api/version", "/api/projects", "/api/dictionary", "/api/state", "/api/history", "/api/apply",
                     "/api/export/dfmea", "/api/export/tests", "/api/export/links", "/api/export/status", "/api/export/evidence"},
             "POST": {"/api/dfmea", "/api/dfmea/delete", "/api/dfmea/restore", "/api/link/confirm", "/api/apply/spec", "/api/apply/alm", "/api/alm/sync", "/api/impact", "/api/ask"}}
# AI 비서가 만들어 달라고 할 수 있는 ECU ALM 의 파일: (문서, 꼴) -> ECU ALM 의 내보내기 주소. {s} 는 단계
ALM_FILES = {("stage", "word"): "/api/export/docx/{s}?mode=pam", ("stage", "pdf"): "/api/export/pdf/{s}?mode=pam",
             ("hsis", "word"): "/api/export/docx/SYS3?mode=hsis", ("hsis", "pdf"): "/api/export/pdf/SYS3?mode=hsis",
             ("verify_plan", "word"): "/api/export/docx/{s}?mode=plan", ("verify_plan", "pdf"): "/api/export/pdf/{s}?mode=plan",
             ("verify_report", "word"): "/api/export/docx/{s}?mode=report", ("verify_report", "pdf"): "/api/export/pdf/{s}?mode=report",
             ("schedule", "word"): "/api/plan/docx", ("schedule", "excel"): "/api/plan/xlsx", ("items", "excel"): "/api/export/xlsx",
             ("rtm", "excel"): "/api/rtm/xlsx", ("compliance", "excel"): "/api/compliance/xlsx", ("evidence", "excel"): "/api/evidence/xlsx"}
ALM_FILE_TYPES = {"word": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", b"PK"), "pdf": ("application/pdf", b"%PDF"),
                  "excel": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", b"PK")}
ALM_FILE_STAGE_RE = re.compile(r"^(SYS[1-5]|VAL1|HWE[1-4]|SWE[1-6])$")
ALM_OLD = "이 ECU ALM 에는 아직 없는 기능입니다. Update.bat 으로 ECU ALM 을 업데이트하세요."
PROJECT_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
HANDDOWN_IDS = 400          # 안전 분석이 참조한다고 밝힐 수 있는 항목 수
SAFETY_KINDS = ("SG", "SA")            # 안전 분석이 읽고 쓰는 ECU ALM 기록: 안전 목표 · 고장 분석
AGENT_JOB_RE = re.compile(r"^[0-9a-f]{6,32}$")
ROLL_STAGE = re.compile(r"^(SYS[1-5]|SWE[1-6]|HWE[1-4])$")


def roll_body(what: str, d: dict):
    """전개의 한 단계로 ECU ALM 에 넘길 것만 추림. 형식이 틀리면 그 까닭(글)."""
    if what == "run":
        return {"plan": d["plan"]} if AGENT_JOB_RE.match(str(d.get("plan") or "")) else "계획 ID 형식이 아닙니다"
    if what == "stop":
        return {"job": d["job"]} if AGENT_JOB_RE.match(str(d.get("job") or "")) else "작업 ID 형식이 아닙니다"
    a, b = str(d.get("from") or ""), str(d.get("to") or "")
    if not (ROLL_STAGE.match(a) and ROLL_STAGE.match(b)):
        return "단계 이름 형식이 아닙니다"
    if what == "plan":
        out = {"from": a, "to": b, "only": "approved" if d.get("only") == "approved" else "all"}
        # ai 없음: AI 가 연결되어 있으면 건수 · 예상 비용만 옴. true: AI 가 초안을 씀 (비용 카드를 승인한 뒤에만), false: AI 없이
        if isinstance(d.get("ai"), bool):
            out["ai"] = d["ai"]
        if d.get("ai") is True and isinstance(d.get("limit_usd"), (int, float)) and not isinstance(d["limit_usd"], bool) and 0 < d["limit_usd"] < 10000:
            out["limit_usd"] = d["limit_usd"]
        return out
    picks = d.get("picks")
    if not isinstance(picks, list) or not 0 < len(picks) <= 5000:
        return "고른 항목이 없습니다"
    out = []
    for p in picks:
        if not (isinstance(p, dict) and PROJECT_RE.match(str(p.get("id") or "")) and PROJECT_RE.match(str(p.get("up") or ""))
                and p.get("choice") in ("apply", "keep", "remake", "unlink") and isinstance(p.get("version"), int) and isinstance(p.get("up_version"), int)):
            return "고른 항목의 형식이 아닙니다"                # 삭제는 비서로 하지 않음: ECU ALM 화면에서
        out.append({k: p[k] for k in ("id", "up", "version", "up_version", "choice")})
    return {"from": a, "to": b, "picks": out}


STAGE_PREFIX_RE = re.compile(r"^(SYS[1-5]|VAL1|HWE[1-4]|SWE[1-6]|SUP|MAN)")   # 항목 ID 앞부분의 ASPICE 단계 (단계 색)


def alm_cookie(header: str) -> str:
    """브라우저 쿠키 중 ECU ALM 것만 남김 (다른 쿠키는 ECU ALM 으로 보내지 않음)."""
    out = []
    for part in (header or "").split(";"):
        k, _, v = part.strip().partition("=")
        if k in ALM_COOKIES and v:
            out.append(f"{k}={v}")
    return "; ".join(out)


def alm_call(base: str, method: str, path: str, cookie: str, project: str = "", body: bytes | None = None,
             timeout: float = 60, name: list | None = None) -> tuple[int, bytes]:
    headers = {"Accept": "application/json"}
    if cookie:
        headers["Cookie"] = cookie
        headers["X-ECUALM"] = "1"         # ECU ALM 이 쿠키로 들어온 POST 에 요구하는 앱 헤더
    if project:
        headers["X-Project"] = project
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base + path, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if name is not None:              # 내려받는 파일이면 ECU ALM 이 붙인 이름도
                name.append(r.headers.get("Content-Disposition") or "")
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def alm_error(code: int, body: bytes) -> str:
    try:
        j = json.loads(body.decode("utf-8"))
        m = j.get("error") or j.get("message") or ""
    except (ValueError, AttributeError):
        m = body.decode("utf-8", "replace")[:200]
    if code == 401:
        return "ECU-ALM 에 로그인하세요 (웹 데스크톱에 로그인한 뒤 다시 누르세요)"
    if code == 403:
        return "ECU-ALM 권한 부족: 엔지니어 이상 권한이 필요합니다" + (f" ({m})" if m else "")
    return m or f"ECU-ALM 오류 {code}"


# ---- 바탕화면 위젯 (GET /alm/widgets?parts=notify,plan,stages): 화면이 그릴 만큼만 추려서 줌
WIDGET_PARTS = ("notify", "plan", "stages")
WIDGET_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_WIDGET_SINCE = {"token": ""}      # /api/state 의 지난번 items_at: 다음에는 그 뒤에 바뀐 항목만 받음 (항목 전체는 몇 MB)


def _short(v, n: int = 120) -> str:
    return " ".join(str(v or "").split())[:n]


def _date(v) -> str:
    return v if isinstance(v, str) and WIDGET_DATE_RE.match(v) else ""


def widget_notify(j: dict) -> dict:
    """ECU ALM 의 알림(내 항목의 변경 · 재검토 · 기한 · 할 일)."""
    items = []
    for x in j.get("items") or []:
        ref = x.get("ref") if isinstance(x.get("ref"), dict) else {}
        rid = str(ref.get("id") or "")
        items.append({"kind": _short(x.get("kind"), 16), "sev": x.get("sev") if x.get("sev") in ("error", "warn") else "info",
                      "title": _short(x.get("title")), "detail": _short(x.get("detail")),
                      "type": _short(ref.get("type"), 16), "id": rid if PROJECT_RE.match(rid) else ""})
    return {"count": int(j.get("count") or len(items)), "urgent": int(j.get("urgent") or 0),
            "personal": bool(j.get("personal")), "items": items[:30]}


def widget_plan(j: dict) -> dict:
    """프로젝트 일정: 끝나지 않은 작업과 마일스톤 (끝나는 날 차례)."""
    tasks, flags = [], [f for t in j.get("tasks") or [] for f in t.get("flags") or []]
    for t in j.get("tasks") or []:
        day = _date(t.get("finish"))
        if t.get("summary") or not day or t.get("status") == "done" or float(t.get("progress") or 0) >= 100:
            continue
        tasks.append({"wbs": _short(t.get("wbs"), 16), "name": _short(t.get("name"), 80), "finish": day, "start": _date(t.get("start")),
                      "progress": round(float(t.get("progress") or 0)), "milestone": bool(t.get("milestone")),
                      "late_start": "late_start" in (t.get("flags") or []), "owner": _short(t.get("owner"), 40)})
    tasks.sort(key=lambda t: (t["finish"], t["wbs"]))
    m = j.get("metrics") if isinstance(j.get("metrics"), dict) else {}
    return {"today": _date(j.get("today")), "progress": round(float(m.get("progress") or 0)), "late": flags.count("late"), "late_start": flags.count("late_start"),
            "total": sum(1 for t in j.get("tasks") or [] if not t.get("summary")), "tasks": tasks[:200]}


def widget_stages(j: dict) -> list:
    """단계마다 항목 수 · 승인된 수 · 재검토(Suspect) 수. 항목이 없는 단계는 뺌."""
    counts, out = j.get("stage_counts") or {}, []
    for s in j.get("stages") or []:
        sid = str(s.get("id") or "")
        c = counts.get(sid) or {}
        if not PROJECT_RE.match(sid) or not c.get("total"):
            continue
        out.append({"id": sid, "aspice": _short(s.get("aspice"), 12) or sid, "name": _short(s.get("name"), 40), "total": int(c["total"]),
                    "approved": int((c.get("status") or {}).get("approved") or 0), "suspect": int(c.get("suspect") or 0)})
    return out


# ---------------------------------------------------------------- 로그인 (웹 데스크톱 · ECU ALM · AllInOne 공통)
# 계정은 ECU ALM 에만 있습니다(사용자 · 역할 · 비밀번호). 웹 데스크톱의 로그인 화면은 런처의 /api/auth/* 를 거쳐 ECU ALM 에
# 로그인하고, ECU ALM 이 준 로그인 쿠키(ecualm_sid)를 그대로 브라우저에 넘깁니다. 쿠키는 포트를 가리지 않아서
# localhost:8000(웹 데스크톱 · AllInOneDesign · AllInOneCode)과 localhost:8765(ECU ALM 창) 모두 같은 로그인으로 동작하고,
# 어디서 로그아웃해도 ECU ALM 의 세션이 지워져 모두 로그아웃됩니다.
AUTH_POST = {"/api/auth/login": False, "/api/auth/setup": False, "/api/auth/logout": True, "/api/auth/password": True}  # 경로: 쿠키가 필요한지
AUTH_FIELDS = {"username", "password", "name", "old", "new"}
SID_COOKIE_RE = re.compile(r"^ecualm_sid=[A-Za-z0-9_\-]*;")


def alm_auth_call(base: str, path: str, cookie: str, body: dict | None = None, timeout: float = 15) -> tuple[int, dict, list[str]]:
    """ECU ALM 의 /api/auth/* 를 부름. (상태 코드, JSON, ECU ALM 이 보낸 로그인 쿠키 Set-Cookie 들)"""
    headers = {"Accept": "application/json"}
    if cookie:
        headers["Cookie"] = cookie
        headers["X-ECUALM"] = "1"
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(base + path, data=data, headers=headers, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            code, raw, hdrs = r.status, r.read(), r.headers
    except urllib.error.HTTPError as e:
        code, raw, hdrs = e.code, e.read(), e.headers
    try:
        j = json.loads(raw.decode("utf-8") or "{}")
    except ValueError:
        j = {}
    cookies = [c for c in (hdrs.get_all("Set-Cookie") or []) if SID_COOKIE_RE.match(c)]   # ECU ALM 로그인 쿠키만 넘김
    return code, (j if isinstance(j, dict) else {}), cookies


def public_user(u) -> dict | None:
    """화면에 보여 줄 사용자 정보만 (아이디 · 이름 · 역할)."""
    if not isinstance(u, dict) or not u.get("username"):
        return None
    return {k: u.get(k) for k in ("username", "name", "role", "role_label", "must_change")}


# ---------------------------------------------------------------- AllInOne AI (/v1/backend, /v1/messages)
# AllInOne 의 AI 모드는 Claude Messages API 를 부릅니다. 런처의 'AI 연결'이 Claude API 로 설정돼 있으면
# 그 키로 대신 보내고, 키는 페이지로 가지 않습니다. OpenAI 호환 서버는 AllInOne 의 도구 호출 형식과 달라 지원하지 않습니다.

def ai_backend() -> dict:
    s = llm_settings()
    ok = s["provider"] == "anthropic" and bool(s["api_key"])
    return {"backend": "anthropic" if ok else "", "key": ok, "model": "api.anthropic.com" if ok else "",
            "error": "" if ok else "웹 데스크톱의 AI 연결 창에서 Claude API 키를 넣으세요."}


def ai_messages(body: bytes, version: str) -> tuple[int, bytes]:
    s = llm_settings()
    if s["provider"] != "anthropic" or not s["api_key"]:
        return 401, json.dumps({"type": "error", "error": {"type": "not_configured", "message": ai_backend()["error"]}},
                               ensure_ascii=False).encode("utf-8")
    headers = {"content-type": "application/json", "x-api-key": s["api_key"], "anthropic-version": version or ANTHROPIC_VERSION}
    req = urllib.request.Request(s["base_url"] + "/v1/messages", data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:  # noqa: BLE001
        return 502, json.dumps({"type": "error", "error": {"type": "network", "message": f"Claude API 에 연결할 수 없습니다: {e}"}},
                               ensure_ascii=False).encode("utf-8")


# ---------------------------------------------------------------- PC 상태 (위젯)
# 'PC 상태' 위젯이 2초마다 GET /api/system/usage 로 읽는, 이 PC의 CPU · 메모리와 툴마다 쓰는 메모리. 표준 라이브러리만 씀.
#   Windows: kernel32 의 GetSystemTimes · GlobalMemoryStatusEx      Linux: /proc/stat · /proc/meminfo
#   macOS  : host_statistics(HOST_CPU_LOAD_INFO) · sysctl hw.memsize · vm_stat
# 읽지 못하는 PC에서는 그 값만 null 로 주고 까닭을 why 에 적음 (위젯이 그대로 보여 줌).
# 명령을 띄워 그 글자를 읽지 않고 Windows 의 함수를 바로 부르므로, 한글 Windows 의 이름 · 인코딩과 관계없음.

SYS_WHY: dict[str, str] = {}                       # 마지막으로 읽지 못한 까닭 {"cpu": .., "mem": .., "tools": ..}


class FILETIME(ctypes.Structure):                 # Windows 의 FILETIME (100ns 단위 64비트를 둘로 나눔)
    _fields_ = [("lo", ctypes.c_uint32), ("hi", ctypes.c_uint32)]


class MEMORYSTATUSEX(ctypes.Structure):           # Windows 의 MEMORYSTATUSEX (64바이트)
    _fields_ = [("dwLength", ctypes.c_uint32), ("dwMemoryLoad", ctypes.c_uint32),
                ("ullTotalPhys", ctypes.c_uint64), ("ullAvailPhys", ctypes.c_uint64),
                ("ullTotalPageFile", ctypes.c_uint64), ("ullAvailPageFile", ctypes.c_uint64),
                ("ullTotalVirtual", ctypes.c_uint64), ("ullAvailVirtual", ctypes.c_uint64),
                ("ullAvailExtendedVirtual", ctypes.c_uint64)]


def parse_proc_stat(text: str) -> tuple[float, float]:
    """/proc/stat 첫 줄 → (쉰 시간, 전체 시간). user nice system idle iowait irq softirq steal 순서."""
    f = [float(x) for x in text.split("\n", 1)[0].split()[1:9]]
    return f[3] + (f[4] if len(f) > 4 else 0.0), sum(f)


def parse_meminfo(text: str) -> tuple[int, int]:
    """/proc/meminfo → (전체, 쓸 수 있는) 바이트. MemAvailable 이 없는 옛 커널은 Free+Buffers+Cached."""
    kb = {}
    for ln in text.splitlines():
        k, _, v = ln.partition(":")
        if v.split():
            kb[k.strip()] = int(v.split()[0])
    avail = kb["MemAvailable"] if "MemAvailable" in kb else kb.get("MemFree", 0) + kb.get("Buffers", 0) + kb.get("Cached", 0)
    return kb["MemTotal"] * 1024, avail * 1024


def parse_vm_stat(text: str) -> int:
    """macOS vm_stat → 쓸 수 있는 바이트 (free + inactive + speculative 쪽)."""
    m = re.search(r"page size of (\d+) bytes", text)
    page = int(m.group(1)) if m else 4096
    n = {k.strip(): int(v.strip().rstrip(".")) for k, _, v in (ln.partition(":") for ln in text.splitlines()) if v.strip().rstrip(".").isdigit()}
    return (n.get("Pages free", 0) + n.get("Pages inactive", 0) + n.get("Pages speculative", 0)) * page


def why_text(e: Exception) -> str:
    return f"{type(e).__name__}: {e}"[:160]


def cpu_times() -> tuple[float, float] | None:
    """켠 뒤로 쌓인 (쉰 시간, 전체 시간). 두 번 재서 그 사이의 비율로 사용률을 셈. 읽지 못하면 None."""
    try:
        if IS_WIN:
            idle, kernel, user = FILETIME(), FILETIME(), FILETIME()
            if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
                raise OSError(f"GetSystemTimes 오류 {ctypes.windll.kernel32.GetLastError()}")
            v = lambda f: (f.hi << 32) | f.lo  # noqa: E731
            return float(v(idle)), float(v(kernel) + v(user))        # kernel 시간에 idle 이 들어 있음
        if sys.platform == "darwin":
            libc = ctypes.CDLL(ctypes.util.find_library("c"))
            libc.mach_host_self.restype = ctypes.c_uint
            ticks, n = (ctypes.c_uint * 4)(), ctypes.c_uint(4)      # user, system, idle, nice
            if libc.host_statistics(libc.mach_host_self(), 3, ticks, ctypes.byref(n)) != 0:   # 3 = HOST_CPU_LOAD_INFO
                raise OSError("host_statistics 오류")
            return float(ticks[2]), float(sum(ticks))
        return parse_proc_stat(Path("/proc/stat").read_text())
    except Exception as e:  # noqa: BLE001 - 읽지 못하는 PC에서는 값 없이 (까닭은 남김: 삼켜 버려서 Windows 에서 늘 실패하던 것을 몰랐음)
        SYS_WHY["cpu"] = why_text(e)
        return None


_MAC_MEM = {"total": 0, "at": 0.0, "value": None}   # macOS 는 명령을 띄워 읽으므로 5초마다만


def mem_info() -> tuple[int, int] | None:
    """(전체, 쓸 수 있는) 물리 메모리 바이트. 읽지 못하면 None."""
    try:
        if IS_WIN:
            m = MEMORYSTATUSEX()
            m.dwLength = ctypes.sizeof(m)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                raise OSError(f"GlobalMemoryStatusEx 오류 {ctypes.windll.kernel32.GetLastError()}")
            return int(m.ullTotalPhys), int(m.ullAvailPhys)
        if sys.platform == "darwin":
            if time.monotonic() - _MAC_MEM["at"] >= 5 or _MAC_MEM["value"] is None:
                if not _MAC_MEM["total"]:
                    _MAC_MEM["total"] = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=3).stdout)
                out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=3).stdout
                _MAC_MEM.update(at=time.monotonic(), value=(_MAC_MEM["total"], min(_MAC_MEM["total"], parse_vm_stat(out))))
            return _MAC_MEM["value"]
        return parse_meminfo(Path("/proc/meminfo").read_text())
    except Exception as e:  # noqa: BLE001
        SYS_WHY["mem"] = why_text(e)
        return None


class SysMon:
    """CPU 사용률은 '앞에 잰 때부터 지금까지'의 비율. 위젯이 2초마다 물으면 지난 2초의 평균이 됨.
    - 처음이거나 오래(STALE) 묻지 않았으면 0.2초 간격으로 두 번 재서 바로 답함
    - 너무 자주(MIN_GAP 안에) 물으면 앞의 답을 그대로 줌 (창을 여러 개 띄워도 값이 흔들리지 않게)"""
    MIN_GAP, STALE, FIRST = 0.5, 10.0, 0.2

    def __init__(self):
        self.lock = threading.Lock()
        self.prev: tuple[float, float] | None = None
        self.at = 0.0
        self.cpu: float | None = None
        self.clock, self.sleep = time.monotonic, time.sleep       # 시험에서 바꿔 끼움

    def usage(self) -> dict:
        with self.lock:
            now = self.clock()
            if self.prev is None or now - self.at >= self.MIN_GAP:
                if self.prev is None or now - self.at > self.STALE:
                    self.prev = cpu_times()
                    self.sleep(self.FIRST)
                cur = cpu_times()
                if cur and self.prev and cur[1] > self.prev[1]:
                    busy = 1 - (cur[0] - self.prev[0]) / (cur[1] - self.prev[1])
                    self.cpu = round(max(0.0, min(100.0, busy * 100)), 1)
                elif not cur:
                    self.cpu = None
                self.prev, self.at = cur, self.clock()
            cpu = self.cpu
        mem = mem_info()
        out: dict = {"ok": cpu is not None or bool(mem), "cpu": cpu, "cores": os.cpu_count() or 0, "mem": None}
        if mem and mem[0] > 0:
            total, used = mem[0], max(0, mem[0] - mem[1])
            out["mem"] = {"total": total, "used": used, "percent": round(used * 100 / total, 1)}
        why = {k: SYS_WHY.get(k, "") for k, v in (("cpu", cpu), ("mem", out["mem"])) if v is None}
        if why:
            out["why"] = why
        return out


SYSMON = SysMon()


# -- 툴마다 쓰는 메모리
# 재는 것: 이 런처가 켠 툴 서버(+ 그 서버가 띄운 프로그램), 따로 켜 두어 그 포트에서 답하는 툴 서버, 런처 자신.
# 값은 작업 관리자의 '메모리'와 같은 것(다른 프로그램과 나눠 쓰지 않는 몫)이라 더해도 겹치지 않음.
#   Windows: NtQuerySystemInformation 한 번 (권한 · 프로세스 열기 필요 없음), 포트 주인은 GetExtendedTcpTable
#   Linux  : /proc/<pid>/stat · statm (RSS - 공유)        macOS: ps (RSS, 5초마다만)
# 재지 못하는 것: 툴의 화면. 브라우저 안에서 돌고, 브라우저는 여러 탭을 한 프로세스에 넣기도 해 툴별로 나눌 수 없음
# → Windows 에서는 이 화면을 띄운 브라우저 전체(다른 탭 포함)를 따로 주고, 합계에는 넣지 않음.

TOOL_NAMES = (("alm", "ECU ALM"), ("dfmea", "SW DFMEA"), ("utit", "UT/IT Studio"), ("tas", "TestAutoStudio"),
              ("gitstudio", "GitStudio"), ("misra", "MISRA C 검사"), ("meet", "회의"))
BROWSERS = {"msedge": "Edge", "chrome": "Chrome", "whale": "웨일", "firefox": "Firefox", "brave": "Brave", "opera": "Opera",
            "vivaldi": "Vivaldi", "chromium": "Chromium", "google chrome": "Chrome", "microsoft edge": "Edge", "safari": "Safari"}


class SPI(ctypes.Structure):                      # Windows 의 SYSTEM_PROCESS_INFORMATION (앞부분, Vista 부터 같은 모양)
    _fields_ = [("next", ctypes.c_uint32), ("threads", ctypes.c_uint32), ("private_ws", ctypes.c_int64),
                ("hard_faults", ctypes.c_uint32), ("threads_high", ctypes.c_uint32), ("cycles", ctypes.c_uint64),
                ("created", ctypes.c_int64), ("user", ctypes.c_int64), ("kernel", ctypes.c_int64),
                ("name_len", ctypes.c_uint16), ("name_max", ctypes.c_uint16), ("name", ctypes.c_void_p),
                ("priority", ctypes.c_int32), ("pid", ctypes.c_void_p), ("ppid", ctypes.c_void_p),
                ("handles", ctypes.c_uint32), ("session", ctypes.c_uint32), ("key", ctypes.c_void_p),
                ("peak_virtual", ctypes.c_size_t), ("virtual", ctypes.c_size_t), ("faults", ctypes.c_uint32),
                ("peak_ws", ctypes.c_size_t), ("ws", ctypes.c_size_t)]


class Proc:
    __slots__ = ("ppid", "name", "start", "mem")

    def __init__(self, ppid: int, name: str, start: float, mem: int):
        self.ppid, self.name, self.start, self.mem = ppid, name, start, mem

    def browser(self) -> str:
        """브라우저이면 그 이름, 아니면 ""."""
        n = os.path.basename(self.name).lower()
        return BROWSERS.get(n[:-4] if n.endswith(".exe") else n, "")


def parse_spi(buf) -> dict[int, Proc]:
    """NtQuerySystemInformation(SystemProcessInformation) 의 답 → {pid: Proc}."""
    rows, at, size = [], 0, ctypes.sizeof(SPI)
    while at + size <= len(buf):
        p = SPI.from_buffer(buf, at)
        name = ctypes.string_at(p.name, p.name_len).decode("utf-16-le", "replace") if p.name and p.name_len else ""
        rows.append((p.pid or 0, p.ppid or 0, name, p.created, p.private_ws, p.ws))
        if not p.next:
            break
        at += p.next
    private = any(r[4] for r in rows)             # 나눠 쓰지 않는 몫을 주지 않는 Windows 면 전체(작업 집합)로
    return {pid: Proc(ppid, name, start, own if private else ws) for pid, ppid, name, start, own, ws in rows}


_SPI = {"buf": None}


def windows_procs() -> dict[int, Proc]:
    buf = _SPI["buf"]
    if buf is None:
        buf = _SPI["buf"] = ctypes.create_string_buffer(1 << 20)
    for _ in range(6):
        need = ctypes.c_uint32(0)
        st = ctypes.windll.ntdll.NtQuerySystemInformation(5, buf, len(buf), ctypes.byref(need)) & 0xFFFFFFFF
        if st == 0:
            return parse_spi(buf)
        if st != 0xC0000004:                      # STATUS_INFO_LENGTH_MISMATCH: 자리가 모자람 → 늘려서 다시
            raise OSError(f"NtQuerySystemInformation 오류 0x{st:08X}")
        buf = _SPI["buf"] = ctypes.create_string_buffer(max(len(buf) * 2, need.value + (1 << 16)))
    raise OSError("프로세스 목록이 너무 깁니다")


def parse_tcp_table(raw: bytes) -> list[tuple[int, int, int, int]]:
    """GetExtendedTcpTable(IPv4, OWNER_PID_ALL) 의 답 → [(상태, 이쪽 포트, 저쪽 포트, pid)]. 상태 2 = 기다리는 중(서버)."""
    n = int.from_bytes(raw[:4], sys.byteorder)
    port = lambda b: (b[0] << 8) | b[1]  # noqa: E731 - 포트만 네트워크 순서
    out = []
    for i in range(min(n, (len(raw) - 4) // 24)):
        r = raw[4 + i * 24:28 + i * 24]
        out.append((int.from_bytes(r[0:4], sys.byteorder), port(r[8:10]), port(r[16:18]), int.from_bytes(r[20:24], sys.byteorder)))
    return out


def windows_tcp() -> list[tuple[int, int, int, int]]:
    need = ctypes.c_uint32(1 << 16)
    for _ in range(6):
        buf = ctypes.create_string_buffer(need.value)
        st = ctypes.windll.iphlpapi.GetExtendedTcpTable(buf, ctypes.byref(need), 0, 2, 5, 0)   # 2 = AF_INET, 5 = TCP_TABLE_OWNER_PID_ALL
        if st == 0:
            return parse_tcp_table(buf.raw)
        if st != 122:                             # ERROR_INSUFFICIENT_BUFFER: need 에 필요한 크기가 들어 있음
            raise OSError(f"GetExtendedTcpTable 오류 {st}")
        need.value += 4096
    raise OSError("연결 목록이 너무 깁니다")


def linux_procs() -> dict[int, Proc]:
    page, out = os.sysconf("SC_PAGE_SIZE"), {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open(f"/proc/{d}/stat", encoding="utf-8", errors="replace") as f:
                    head, _, rest = f.read().rpartition(")")
                with open(f"/proc/{d}/statm") as f:
                    m = f.read().split()
            except OSError:                       # 그 사이 끝난 프로세스
                continue
            r = rest.split()
            out[int(d)] = Proc(int(r[1]), head.partition("(")[2], float(r[19]), max(0, int(m[1]) - int(m[2])) * page)
    return out


def parse_ps(text: str) -> dict[int, Proc]:
    """macOS 의 ps -axo pid=,ppid=,rss=,comm= (rss 는 KB)."""
    out = {}
    for ln in text.splitlines():
        f = ln.split(None, 3)
        if len(f) == 4 and f[0].isdigit() and f[1].isdigit() and f[2].isdigit():
            out[int(f[0])] = Proc(int(f[1]), f[3], 0.0, int(f[2]) * 1024)
    return out


def all_procs() -> dict[int, Proc]:
    if IS_WIN:
        return windows_procs()
    if sys.platform == "darwin":
        return parse_ps(subprocess.run(["ps", "-axo", "pid=,ppid=,rss=,comm="], capture_output=True, text=True, errors="replace", timeout=5).stdout)
    return linux_procs()


class ProcTree:
    """프로세스 목록에서 '이것과 이것이 띄운 것들'을 모음. 부모의 번호를 다른 프로그램이 다시 쓴 경우는 시작한 때로 걸러 냄."""

    def __init__(self, procs: dict[int, Proc]):
        self.procs, self.kids = procs, {}
        for pid, p in procs.items():
            up = procs.get(p.ppid)
            if up and pid != p.ppid and p.start >= up.start:
                self.kids.setdefault(p.ppid, []).append(pid)

    def under(self, root: int, skip=()) -> list[int]:
        """root 와 그 아래. skip 에 있는 것과 브라우저는 그 아래까지 뺌 (브라우저가 꺼져 있었으면 런처가 띄운 것이 되어 런처 아래에 있음)."""
        got, todo = [], [root] if root in self.procs else []
        while todo:
            pid = todo.pop()
            got.append(pid)
            todo += [k for k in self.kids.get(pid, ()) if k not in skip and not self.procs[k].browser()]
        return got

    def mem(self, pids) -> int:
        return sum(self.procs[p].mem for p in pids)

    def browser_of(self, pid: int) -> dict | None:
        """이 프로세스가 속한 브라우저 전체 {name, mem}. 같은 이름의 부모를 따라 맨 위까지 올라가 그 아래를 다 더함."""
        p = self.procs.get(pid)
        name = p.browser() if p else ""
        if not name:
            return None
        while (up := self.procs.get(p.ppid)) and up.name == p.name and p.start >= up.start and p.ppid != pid:
            pid, p = p.ppid, up
        got, todo = 0, [pid]
        while todo:
            k = todo.pop()
            got += self.procs[k].mem
            todo += [c for c in self.kids.get(k, ()) if self.procs[c].name == p.name]
        return {"name": name, "mem": got}


class ToolMem:
    """툴마다 쓰는 메모리. 위젯이 여럿이거나 자주 물어도 GAP 초에 한 번만 셈."""
    GAP = 5.0 if sys.platform == "darwin" else 1.5
    AGAIN = 60.0                                  # 그 포트의 주인이 툴이 아니면 이만큼 지나야 다시 물어봄

    def __init__(self):
        self.lock = threading.Lock()
        self.at = None
        self.tree: ProcTree | None = None
        self.tcp: list | None = []
        self.out: dict = {}
        self.known: dict = {}                     # (툴, pid, 시작한 때) → (그 툴이 맞는가, 물어본 때)
        self.clock = time.monotonic

    @staticmethod
    def ours(m) -> int:
        """이 런처가 켠 서버의 pid, 아니면 0."""
        p = getattr(m, "proc", None)
        return p.pid if p and p.poll() is None else 0

    def is_tool(self, key: str, m, pid: int, p: Proc) -> bool:
        """따로 켜 둔 것이 그 포트에서 답할 때: 정말 그 툴인가 (다른 프로그램이 같은 포트를 쓰는 PC 도 있음). 프로세스마다 한 번만 물어봄."""
        k, now = (key, pid, p.start), self.clock()
        yes, at = self.known.get(k, (False, None))
        if at is None or (not yes and now - at > self.AGAIN):
            ask = getattr(m, "running_alm", None) or getattr(m, "running_app", None)
            try:
                yes = bool(ask()) if ask else p.name.lower() in ("node", "node.exe")      # 회의 서버는 이름을 알려 주지 않음
            except Exception:  # noqa: BLE001
                yes = False
            self.known[k] = (yes, now)
        return yes

    def _count(self, managers: dict) -> dict:
        self.tree = tree = ProcTree(all_procs())
        tcp_ok, self.tcp = True, []
        if IS_WIN:
            try:
                self.tcp = windows_tcp()
            except Exception:  # noqa: BLE001 - 툴 서버는 셀 수 있으므로 계속
                tcp_ok = False
        listen = {port: pid for st, port, _, pid in self.tcp if st == 2}
        roots, missing = {}, []
        for key, name in TOOL_NAMES:
            m = managers.get(key)
            if not m:
                continue
            pid = self.ours(m)
            if not pid and IS_WIN:
                pid = listen.get(m.port, 0)
                if not pid or pid not in tree.procs or not self.is_tool(key, m, pid, tree.procs[pid]):
                    pid = 0
            elif not pid and m.port_open():       # Windows 가 아니면 포트의 주인을 찾지 않음 → 켜져 있지만 재지 못했다고 알림
                missing.append(name)
            if pid and pid in tree.procs:          # 0 은 Windows 의 '유휴' 프로세스
                roots[pid] = name
        if not tcp_ok:
            missing.append("따로 켜 둔 툴")
        rows = []
        for pid, name in [*roots.items(), (os.getpid(), "웹 데스크톱")]:
            got = tree.under(pid, skip=set(roots) - {pid})
            rows.append({"name": name, "mem": tree.mem(got), "procs": len(got)})
        rows.sort(key=lambda r: -r["mem"])
        return {"total": sum(r["mem"] for r in rows), "list": rows, "missing": missing}

    def read(self, managers: dict, client: int = 0, server: int = 0) -> dict | None:
        """{total, list: [{name, mem, procs}], missing: [이름], browser: {name, mem} | None}. 읽지 못하면 None (까닭은 SYS_WHY)."""
        with self.lock:
            if self.at is None or self.clock() - self.at >= self.GAP:
                try:
                    self.out = self._count(managers)
                except Exception as e:  # noqa: BLE001
                    SYS_WHY["tools"] = why_text(e)
                    self.out, self.tree = {}, None
                self.at = self.clock()
            if not self.out:
                return None
            pid = next((p for st, a, b, p in self.tcp if st != 2 and a == client and b == server), 0) if client else 0
            return {**self.out, "browser": self.tree.browser_of(pid) if pid else None}


TOOLMEM = ToolMem()


# ---------------------------------------------------------------- HTTP

class Handler(SimpleHTTPRequestHandler):
    alm: AlmManager
    aod: AodSite
    aic: AicSite
    diag: DiagSite
    eol: EolSite
    safety: SafetySite
    voice: VoiceSite
    meet: MeetManager
    dfmea: DfmeaManager
    tas: TasManager
    utit: UtitManager
    gitstudio: GitStudioManager
    misra: MisraManager
    allowed_origins: set[str]
    allowed_hosts: set[str]

    def log_message(self, fmt, *args):  # 조용히
        pass

    # Windows 에서는 확장자의 형식을 레지스트리에서 읽어, 다른 프로그램이 바꿔 두면 브라우저가 스타일시트를 받지 않음
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8"}
    cache = "no-store"

    def end_headers(self):
        self.send_header("Cache-Control", self.cache)
        super().end_headers()

    def _json(self, obj: dict, code: int = 200) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _trusted(self) -> bool:
        # 다른 웹사이트가 내 PC의 런처를 조작하지 못하게: 같은 출처 + 사용자 정의 헤더만 허용
        origin = self.headers.get("Origin")
        return self.headers.get("X-Web-Desktop") == "1" and (origin is None or origin in self.allowed_origins)

    def _raw(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _font(self, name: str) -> None:
        """글꼴 파일. 자기 서버로 여는 툴(SW DFMEA · 회의 …)의 화면은 다른 출처라 CORS 가 있어야 받을 수 있음. 바뀌지 않는 파일이라 한 번만 받음."""
        f = font_file(name)
        if not f:
            return self._json({"error": "not found"}, 404)
        body = f.read_bytes()
        self.cache = "public, max-age=31536000, immutable"
        self.send_response(200)
        self.send_header("Content-Type", "font/woff2")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cross-Origin-Resource-Policy", "cross-origin")
        self.end_headers()
        self.wfile.write(body)
        self.cache = "no-store"

    def _same_site(self) -> bool:
        # AllInOne 페이지(같은 출처)에서 온 요청만: Host 를 확인해 DNS 리바인딩을 막고, 다른 사이트의 Origin 은 거절
        origin = self.headers.get("Origin")
        return self.headers.get("Host", "") in self.allowed_hosts and (origin is None or origin in self.allowed_origins)

    def _body(self, limit: int) -> bytes | None:
        n = int(self.headers.get("Content-Length") or 0)
        if n > limit:
            return None
        return self.rfile.read(n)

    def _alm_base(self) -> str:
        return f"http://127.0.0.1:{self.alm.port}"

    def _auth_state(self) -> dict:
        """웹 데스크톱의 로그인 상태. available=False 면 ECU ALM 이 꺼져 있거나 없어 로그인할 수 없음(alm 에 그 상태)."""
        out = {"available": False, "enabled": True, "setup": False, "user": None, "alm": "running", "message": "", "alm_dir": True}
        if not self.alm.port_open():
            st = self.alm.status()
            out.update(alm=st.get("state", ""), message=st.get("message", ""), alm_dir=bool(st.get("alm_dir")))
            return out
        try:   # peek=1: 확인만 하고, 쓰지 않는 세션이 끝나는 시간(ECU ALM 의 idle_minutes)은 늘리지 않음
            code, j, _ = alm_auth_call(self._alm_base(), "/api/auth/state?peek=1", alm_cookie(self.headers.get("Cookie", "")), timeout=5)
        except Exception as e:  # noqa: BLE001
            out["message"] = f"ECU ALM 에 닿지 않습니다 ({e})"
            return out
        if code != 200:
            out["message"] = j.get("error") or f"ECU ALM 오류 {code}"
            return out
        out.update(available=True, enabled=bool(j.get("enabled", True)), setup=bool(j.get("setup")),
                   can_setup=bool(j.get("can_setup")), user=public_user(j.get("user")), message="")
        return out

    def _login_needed(self) -> bool:
        """ECU ALM 계정을 쓰는데 이 요청에 살아 있는 로그인이 없으면 True. ECU ALM 이 꺼져 있거나 로그인을 끈 경우는 False."""
        st = self._auth_state()
        return st["available"] and st["enabled"] and not st["user"]

    def _auth_post(self, path: str):
        if not self._trusted() or not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            return self._json({"error": "forbidden"}, 403)
        raw = self._body(64 * 1024)
        if raw is None:
            return self._json({"error": "요청이 너무 큽니다"}, 413)
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            data = {}
        body = {k: str(v) for k, v in (data.items() if isinstance(data, dict) else []) if k in AUTH_FIELDS and isinstance(v, str)}
        if not self.alm.port_open():
            return self._json({"error": "ECU ALM 이 꺼져 있어 로그인할 수 없습니다. 잠시 뒤 다시 하세요."}, 503)
        cookie = alm_cookie(self.headers.get("Cookie", "")) if AUTH_POST[path] else ""
        try:
            code, j, cookies = alm_auth_call(self._alm_base(), path, cookie, body)
        except Exception as e:  # noqa: BLE001
            return self._json({"error": f"ECU ALM 에 닿지 않습니다 ({e})"}, 502)
        out = {"ok": code == 200}
        if code == 200:
            if "user" in j:
                out["user"] = public_user(j.get("user"))
        else:
            out["error"] = j.get("error") or f"ECU ALM 오류 {code}"
            for k in ("must_change", "login"):
                if k in j:
                    out[k] = bool(j[k])
        if path == "/api/auth/logout" and code in (200, 401):   # 이미 끝난 세션이어도 이 브라우저의 쿠키는 지움
            out = {"ok": True}
            cookies = cookies or ["ecualm_sid=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"]
        payload = json.dumps(out, ensure_ascii=False).encode("utf-8")
        self.send_response(200 if out["ok"] else code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        for c in cookies:
            self.send_header("Set-Cookie", c)
        self.end_headers()
        self.wfile.write(payload)
        return None

    def _need_login(self):
        return self._json({"error": "웹 데스크톱에 로그인하세요", "login": True}, 401)

    def _llm_stream(self, data: dict):
        """AI 의 답을 만들어지는 대로 넘김. 한 줄에 JSON 하나: {"d": 글 조각} … 마지막 줄은 llm_chat 과 같은 답({ok, text, …}).
        받는 쪽(화면)이 끊으면 LLM 서버에서도 그만 받음 (중지하면 그 뒤의 글 값을 내지 않게)."""
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

        def line(obj: dict) -> None:
            try:
                self.wfile.write(json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n")
                self.wfile.flush()
            except OSError as e:                      # 끊긴 연결에 씀
                raise StreamStopped() from e
        out = llm_stream(data, lambda text: line({"d": text}))
        try:
            line(out)
        except StreamStopped:
            pass

    def _llm_shared(self, method: str, path: str):
        """ECU ALM 이 부르는 길 (share_forward). 브라우저가 부르는 길이 아니라서 쿠키 · Origin 이 아니라 토큰으로 확인함:
        이 컴퓨터에서 왔고, 브라우저가 붙이는 Origin · Sec-Fetch-Site 가 없고, 토큰이 맞아야 함."""
        auth = self.headers.get("Authorization") or ""
        tok = self.headers.get("x-api-key") or (auth[7:] if auth[:7].lower() == "bearer " else "")
        if (self.client_address[0] not in ("127.0.0.1", "::1") or self.headers.get("Host", "") not in self.allowed_hosts
                or self.headers.get("Origin") is not None or self.headers.get("Sec-Fetch-Site") is not None
                or not hmac.compare_digest(tok.encode("utf-8"), share_token().encode("utf-8"))):
            return self._json({"type": "error", "error": {"type": "forbidden", "message": "forbidden"}}, 403)
        rest = path[len(SHARE_PATH):]
        if method == "GET":
            return self._json(share_info()) if rest == "/info" else self._json({"error": {"message": "없는 경로입니다"}}, 404)
        body = self._body(16 * 1024 * 1024)
        if body is None:
            return self._json({"type": "error", "error": {"type": "too_large", "message": "요청이 너무 큽니다"}}, 413)
        code, out = share_forward(rest, body, self.headers.get("anthropic-version", ""))
        return self._raw(code, out)

    def _alm_get(self, path: str, query: str):
        if not self._same_site():
            return self._json({"error": "ECU-ALM 연결은 이 컴퓨터의 웹 데스크톱 주소로 연 페이지에서만 씁니다"}, 403)
        q = parse_qs(query)
        project = (q.get("project") or [""])[0]
        if project and not PROJECT_RE.match(project):
            return self._json({"error": "프로젝트 ID 형식이 아닙니다"}, 400)
        cookie = alm_cookie(self.headers.get("Cookie", ""))
        if path == "/alm/status":
            out = {"configured": True, "url": f"http://localhost:{self.alm.port}", "token": False, "project": "",
                   "reachable": False, "projects": []}
            if not self.alm.port_open():
                out["error"] = "ECU-ALM 이 꺼져 있습니다. 웹 데스크톱에서 ECU ALM 을 켜세요."
                return self._json(out)
            try:
                code, body = alm_call(self._alm_base(), "GET", "/api/projects", cookie, timeout=5)
            except Exception as e:  # noqa: BLE001
                out["error"] = f"ECU-ALM 서버에 닿지 않습니다 ({e})"
                return self._json(out)
            out["reachable"] = True
            if code == 200:
                j = json.loads(body.decode("utf-8"))
                out["current"] = j.get("current", "")
                out["projects"] = [{"id": p.get("id"), "name": p.get("name") or p.get("id"), "items": p.get("items")} for p in j.get("projects", [])]     # items: 빈 프로젝트를 가리려고
                try:   # 웹 데스크톱에 로그인한 사람 (AllInOne 화면의 ECU-ALM 단추에 이름을 보여 줌)
                    c2, a, _ = alm_auth_call(self._alm_base(), "/api/auth/state?peek=1", cookie, timeout=5)
                    out["user"] = public_user(a.get("user")) if c2 == 200 else None
                except Exception:  # noqa: BLE001
                    out["user"] = None
            else:
                out["error"] = alm_error(code, body)
                out["login"] = code == 401
            return self._json(out)
        if path == "/alm/hwpkg":
            blocks = [b.strip() for b in (q.get("blocks") or [""])[0].split(",") if PROJECT_RE.match(b.strip() or "-")]
            sub = "/api/hwpkg" + ("?blocks=" + quote(",".join(blocks)) if blocks else "")
            try:
                code, body = alm_call(self._alm_base(), "GET", sub, cookie, project)
            except Exception as e:  # noqa: BLE001
                return self._json({"error": f"ECU-ALM 서버에 닿지 않습니다 ({e})"}, 502)
            if code != 200:
                return self._json({"error": alm_error(code, body)}, code)
            return self._raw(200, body)
        if path == "/alm/hwpkg/design":
            # EOL 스튜디오: ECU-ALM 이 받아 둔 마지막 설계 결과 (부품 · 넷 · 레일 · 시험점, 파일 내용은 없음). 읽기만
            try:
                code, body = alm_call(self._alm_base(), "GET", "/api/hwpkg/design", cookie, project)
            except Exception as e:  # noqa: BLE001
                return self._json({"error": f"ECU-ALM 서버에 닿지 않습니다 ({e})"}, 502)
            if code != 200:
                return self._json({"error": alm_error(code, body)}, code)
            return self._raw(200, body)
        if path == "/alm/design/project":
            # AllInOneDesign 이 ECU-ALM 에 마지막으로 보낸 프로젝트 파일 (ECU-ALM 이 가리킨 항목으로 바로 이동할 때 그 설계를 엶)
            try:
                code, body = alm_call(self._alm_base(), "GET", "/api/hwpkg/project", cookie, project)
            except Exception as e:  # noqa: BLE001
                return self._json({"error": f"ECU-ALM 서버에 닿지 않습니다 ({e})"}, 502)
            if code != 200:
                return self._json({"error": alm_error(code, body)}, code)
            return self._raw(200, body)
        if path == "/alm/swpkg":
            q2 = []
            comps = [c.strip() for c in (q.get("components") or [""])[0].split(",") if PROJECT_RE.match(c.strip() or "-")]
            if comps:
                q2.append("components=" + quote(",".join(comps)))
            style = (q.get("style") or [""])[0]
            if style:
                if style not in ("autosar", "c"):
                    return self._json({"error": "style 은 autosar / c"}, 400)
                q2.append("style=" + style)
            try:
                code, body = alm_call(self._alm_base(), "GET", "/api/swpkg" + ("?" + "&".join(q2) if q2 else ""), cookie, project)
            except Exception as e:  # noqa: BLE001
                return self._json({"error": f"ECU-ALM 서버에 닿지 않습니다 ({e})"}, 502)
            if code != 200:
                return self._json({"error": alm_error(code, body)}, code)
            return self._raw(200, body)
        if path == "/alm/find":
            # AI 비서의 항목 찾기: ECU ALM 의 검색으로 제목 · 본문 · 속성에서 찾음 (맞은 자리와 함께). 예전 ECU ALM 은 이 길을 몰라
            # 404 로 답하고, 화면이 ID · 제목 찾기(/alm/search)로 돌아감
            text = " ".join((q.get("q") or [""])[0].split())[:200]
            if not text:
                return self._json({"items": [], "found": 0, "more": False})
            return self._alm_forward("GET", "/api/find?" + urlencode({"q": text, "limit": "30"}), cookie, project, timeout=30, old=True)
        if path == "/alm/search":
            # 작업 표시줄의 찾기(Ctrl+K): ECU ALM 창에서 로그인한 계정으로 항목을 ID · 제목으로 찾음. ID · 제목 · 단계만 돌려줌
            text = " ".join((q.get("q") or [""])[0].split())[:80].casefold()
            if not text:
                return self._json({"items": []})
            try:
                code, body = alm_call(self._alm_base(), "GET", "/api/state", cookie, project, timeout=15)
            except Exception as e:  # noqa: BLE001
                return self._json({"error": f"ECU-ALM 서버에 닿지 않습니다 ({e})"}, 502)
            if code != 200:
                return self._json({"error": alm_error(code, body)}, code)
            try:
                items = json.loads(body.decode("utf-8")).get("items") or []
            except ValueError:
                return self._json({"error": "ECU-ALM 응답을 읽지 못했습니다"}, 502)
            words, found = text.split(" "), []
            for it in items:
                if not isinstance(it, dict) or it.get("status") == "deleted":
                    continue
                iid, title = str(it.get("id") or ""), str(it.get("title") or "")
                if not PROJECT_RE.match(iid):
                    continue
                hay = (iid + " " + title).casefold()
                if all(w in hay for w in words):
                    m = STAGE_PREFIX_RE.match(iid)
                    found.append({"id": iid, "title": title[:120], "stage": m.group(1) if m else "",
                                  "rank": 0 if iid.casefold().startswith(words[0]) else 1})
            found.sort(key=lambda x: x.pop("rank"))
            return self._json({"items": found[:30], "more": len(found) > 30})
        if path == "/alm/item":      # AI 비서: 항목 하나를 ID 로 (추적한 앞뒤 항목 포함). 읽기만
            iid = (q.get("id") or [""])[0]
            if not PROJECT_RE.match(iid):
                return self._json({"error": "항목 ID 형식이 아닙니다"}, 400)
            return self._alm_forward("GET", "/api/item/" + quote(iid), cookie, project, timeout=30)
        if path == "/alm/safety":    # 안전 분석: 그 프로젝트에 이미 있는 안전 목표(SG) · 고장 분석(SA) 기록의 목록만
            return self._alm_safety(cookie, project)
        if path == "/alm/diag":      # AI 비서: ECU ALM 이 받은 DiagStudio 결과 (SYS.3 > 진단)
            return self._alm_forward("GET", "/api/diag", cookie, project, timeout=60)
        if path == "/alm/sends":     # AI 비서: 다른 툴이 ECU ALM 에 보낸 것과 되돌릴 수 있는지
            return self._alm_forward("GET", "/api/sends", cookie, project, timeout=60, old=True)
        g = lambda k: (q.get(k) or [""])[0]
        if path in ("/alm/handdown/safety", "/alm/handdown/diag"):
            # 안전 분석 · DiagStudio: ECU ALM 이 내려보내는 입력 (안전 분석은 요구사항 · 아키텍처, DiagStudio 는 FTTI · 진단 사양). 읽기만.
            # ids: 안전 분석이 참조하는 항목 ID — 없어진 것까지 답을 받으려고 보냄
            ids = [x for x in g("ids").split(",") if x]
            if len(ids) > HANDDOWN_IDS or any(not PROJECT_RE.match(x) for x in ids):
                return self._json({"error": "항목 ID 형식이 아닙니다"}, 400)
            return self._alm_forward("GET", "/api/handdown/" + path.rsplit("/", 1)[1] + ("?ids=" + quote(",".join(ids)) if ids else ""), cookie, project, timeout=60, old=True)
        if path == "/alm/plan":      # AI 비서: 일정 (MAN.3) — 지표 · 늦은 일 · 마일스톤
            return self._alm_digest("/api/plan", cookie, project, lambda j: alm_plan_digest(j, g("only") if g("only") in ("late", "open", "milestones", "all") else ""))
        if path == "/alm/trace":     # AI 비서: 추적성 — 단계마다 빠진 연결
            if (g("stage") and not PROJECT_RE.match(g("stage"))) or (g("rule") and not PROJECT_RE.match(g("rule"))):
                return self._json({"error": "단계 · 규칙 이름 형식이 아닙니다"}, 400)
            return self._alm_digest("/api/trace", cookie, project, lambda j: alm_trace_digest(j, g("stage"), g("rule")), timeout=120)
        if path == "/alm/tests":     # AI 비서: 시험 현황 — 대상마다 합격 · 불합격 · 미실행 · 값 대기 · 시험 없음
            if (g("stage") and not TEST_STAGE_RE.match(g("stage"))) or (g("only") and g("only") not in TEST_ONLY):
                return self._json({"error": "단계 · 고르기의 형식이 아닙니다"}, 400)
            return self._alm_digest("/api/tests/standing" + (f"?stage={g('stage')}" if g("stage") else ""), cookie, project, lambda j: alm_tests_digest(j, g("stage"), g("only")), timeout=120, old=True)
        if path == "/alm/audit":     # AI 비서: 감사 경고 — 규칙마다 건수와 고른 것
            if any(g(k) and not PROJECT_RE.match(g(k)) for k in ("sev", "item")) or (g("rule") and not re.fullmatch(r"[A-Za-z0-9_.:-]{1,64}", g("rule"))):
                return self._json({"error": "정도 · 규칙 · 항목 ID 형식이 아닙니다"}, 400)
            return self._alm_digest("/api/audit", cookie, project, lambda j: alm_audit_digest(j, g("sev"), g("rule"), g("item")), timeout=120)
        if path == "/alm/records":   # AI 비서: 변경 요청(CR) · 문제(PR) · 리스크 … 의 목록
            if g("kind") and not re.fullmatch(r"[A-Z]{2,4}", g("kind")):
                return self._json({"error": "기록 종류 형식이 아닙니다 (CR · PR · RSK …)"}, 400)
            return self._alm_digest("/api/sup", cookie, project, lambda j: alm_records_digest(j, g("kind"), g("open") == "1"))
        if path == "/alm/record":    # AI 비서: 기록 하나 (CR-001)
            if not PROJECT_RE.match(g("id")):
                return self._json({"error": "기록 ID 형식이 아닙니다"}, 400)
            return self._alm_digest("/api/sup/" + quote(g("id")), cookie, project, alm_record_digest)
        if path == "/alm/rollout":   # AI 비서 · 총괄: SYS.1 부터 시험 초안까지의 전개가 어디까지 왔고 다음은 무엇인지
            return self._alm_forward("GET", "/api/rollout", cookie, project, timeout=120, old=True)
        if path == "/alm/helpers":   # 총괄의 ASPICE 전체 흐름: 걸음마다 어느 조력자와 툴이 무엇을 주고받는지 (ECU ALM 의 조력자 지도)
            return self._alm_digest("/api/helpers", cookie, project, alm_helpers_digest, timeout=120, old=True)
        if path == "/alm/rollout/changes":        # 전개한 뒤 상위가 바뀐 항목: 옛 문장 · 새 문장 · 제안
            if not (ROLL_STAGE.match(g("from")) and ROLL_STAGE.match(g("to"))):
                return self._json({"error": "단계 이름 형식이 아닙니다"}, 400)
            return self._alm_forward("GET", f"/api/rollout/changes?from={g('from')}&to={g('to')}", cookie, project, timeout=120, old=True)
        if path.startswith("/alm/rollout/job/"):
            jid = path[len("/alm/rollout/job/"):]
            if not AGENT_JOB_RE.match(jid):
                return self._json({"error": "작업 ID 형식이 아닙니다"}, 400)
            return self._alm_forward("GET", "/api/rollout/job/" + jid, cookie, project)
        if path == "/alm/file":
            return self._alm_file(q, cookie, project)
        if path == "/alm/ai":                        # ECU ALM 안의 AI 가 쓸 수 있는 상태인지 (프로젝트의 AI 설정, 없으면 함께 쓰는 이 연결)
            try:
                code, body = alm_call(self._alm_base(), "GET", "/api/ai/status", cookie, timeout=5)
                j = json.loads(body.decode("utf-8")) if code == 200 else {}
            except Exception:  # noqa: BLE001 - 꺼져 있음
                j = {}
            sh = j.get("shared") if isinstance(j.get("shared"), dict) else None      # 프로젝트에 AI 설정이 없어 이 연결을 함께 쓰는 중
            return self._json({"mode": j.get("mode") or "", "model": (sh or j).get("model") or "", **({"shared": True} if sh else {})})
        if path == "/alm/widgets":
            return self._alm_widgets([x for x in (q.get("parts") or [""])[0].split(",") if x in WIDGET_PARTS], cookie, project)
        if path.startswith("/alm/agent/job/"):     # AI 비서: ECU ALM 에이전트 작업의 진행 상황
            jid = path[len("/alm/agent/job/"):]
            if not AGENT_JOB_RE.match(jid):
                return self._json({"error": "작업 ID 형식이 아닙니다"}, 400)
            return self._alm_forward("GET", "/api/agent/job/" + jid, cookie, project)
        return self._json({"error": "없는 ECU-ALM 경로입니다"}, 404)

    def _alm_widgets(self, parts: list, cookie: str, project: str):
        """바탕화면 위젯이 보여 줄 것을 한 번에. 로그인한 계정으로만 읽고, 한 부분이 실패해도 나머지는 돌려줌(errors)."""
        if not self.alm.port_open():
            return self._json({"error": "ECU ALM 이 꺼져 있습니다", "off": True}, 503)
        out: dict = {"url": f"http://localhost:{self.alm.port}", "project": {"id": "", "name": ""}, "errors": {}}

        def read(sub: str) -> dict:
            code, body = alm_call(self._alm_base(), "GET", sub, cookie, project, timeout=20)
            if code == 401:
                raise PermissionError
            if code != 200:
                raise ValueError(alm_error(code, body))
            return json.loads(body.decode("utf-8"))

        def stages() -> list:
            j = read("/api/state" + ("?since=" + quote(_WIDGET_SINCE["token"]) if _WIDGET_SINCE["token"] else ""))
            _WIDGET_SINCE["token"] = str(j.get("items_at") or "")[:200]
            return widget_stages(j)

        jobs = {"notify": lambda: widget_notify(read("/api/notify")), "plan": lambda: widget_plan(read("/api/plan")), "stages": stages}
        try:
            j = read("/api/projects")
            cur = project or str(j.get("current") or "")
            out["project"] = {"id": cur, "name": next((_short(p.get("name"), 80) for p in j.get("projects") or [] if p.get("id") == cur), "") or cur}
            for k in dict.fromkeys(parts):
                try:
                    out[k] = jobs[k]()
                except (ValueError, TypeError, AttributeError) as e:      # 이 부분만 빼고 계속
                    out["errors"][k] = _short(e, 200) or "ECU ALM 응답을 읽지 못했습니다"
        except PermissionError:
            return self._json({"error": "로그인이 필요합니다", "login": True}, 401)
        except Exception as e:  # noqa: BLE001
            return self._json({"error": f"ECU ALM 에 닿지 않습니다 ({_short(e, 200)})"}, 502)
        return self._json(out)

    def _alm_file(self, q: dict, cookie: str, project: str):
        """AI 비서가 사용자에게 줄 Word · PDF · Excel. ECU ALM 의 내보내기를 그대로 받아 넘김: 읽기만, 로그인한 사람의 권한으로."""
        if self.headers.get("X-Web-Desktop") != "1":
            return self._json({"error": "웹 데스크톱 화면에서 온 요청만 받습니다"}, 403)
        doc, fmt, stage = ((q.get(k) or [""])[0] for k in ("doc", "format", "stage"))
        sub = ALM_FILES.get((doc, fmt))
        if not sub or (stage and not ALM_FILE_STAGE_RE.match(stage)) or ("{s}" in sub and not stage):
            return self._json({"error": "만들 수 없는 파일입니다"}, 400)
        only = doc == "items" and stage
        name: list = []
        try:                                         # 큰 프로젝트의 Word · PDF 는 오래 걸림
            code, out = alm_call(self._alm_base(), "GET", sub.replace("{s}", stage) + (f"?stage={stage}" if only else ""), cookie, project, timeout=300, name=name)
        except Exception as e:  # noqa: BLE001
            return self._json({"error": f"ECU-ALM 서버에 닿지 않습니다 ({e})"}, 502)
        if code == 404 or (code == 200 and only and stage not in name[0]):      # 예전 ECU ALM 은 단계를 몰라 전체를 줌
            return self._json({"error": ALM_OLD}, 404)
        if code != 200:
            return self._json({"error": alm_error(code, out)}, code)
        ctype, magic = ALM_FILE_TYPES[fmt]
        if not out.startswith(magic):
            return self._json({"error": "ECU-ALM 이 파일이 아닌 것을 보냈습니다"}, 502)
        return self._raw(200, out, ctype)

    def _alm_forward(self, method: str, upstream: str, cookie: str, project: str = "", body: bytes | None = None, timeout: float = 60, old: bool = False):
        try:
            code, out = alm_call(self._alm_base(), method, upstream, cookie, project, body, timeout=timeout)
        except Exception as e:  # noqa: BLE001
            return self._json({"error": f"ECU-ALM 서버에 닿지 않습니다 ({e})"}, 502)
        if code == 404 and old:                      # 이 길을 모르는 예전 ECU ALM
            return self._json({"error": ALM_OLD}, 404)
        if code != 200:
            return self._json({"error": alm_error(code, out)}, code)
        return self._raw(200, out)

    def _alm_digest(self, upstream: str, cookie: str, project: str, digest, timeout: float = 60, old: bool = False):
        """ECU ALM 에서 읽어 비서가 볼 만큼만 추려서 줌. 읽기만."""
        try:
            code, out = alm_call(self._alm_base(), "GET", upstream, cookie, project, timeout=timeout)
        except Exception as e:  # noqa: BLE001
            return self._json({"error": f"ECU-ALM 서버에 닿지 않습니다 ({e})"}, 502)
        if code == 404 and old:
            return self._json({"error": ALM_OLD}, 404)
        if code != 200:
            return self._json({"error": alm_error(code, out)}, code)
        try:
            return self._json(digest(json.loads(out.decode("utf-8"))))
        except (ValueError, AttributeError, TypeError) as e:
            return self._json({"error": f"ECU ALM 의 답을 읽지 못했습니다 ({type(e).__name__}). ECU ALM 을 업데이트하세요."}, 502)

    def _asst_app(self, method: str, path: str, query: str):
        """AI 비서가 UT/IT Studio · TestAutoStudio · 회의 · GitStudio 서버에 묻고 시키는 길 (/asst/<앱>/…). 웹 데스크톱 화면에서 온, 정해 둔 경로만 넘김.
        바꾸는 요청은 웹 데스크톱에 로그인한 사람만. 회의는 그 앱의 로그인(mtg_session)으로 그 사람의 회의만 보임.
        시험 툴이 ECU ALM 에 닿는 경로에는 ECU ALM 의 로그인만, 비서가 읽는 프로젝트(?project=)로 바꾸어 넘김."""
        if not self._same_site() or self.headers.get("X-Web-Desktop") != "1":
            return self._json({"error": "웹 데스크톱 화면에서 온 요청만 받습니다"}, 403)
        kind, _, rest = path[len("/asst/"):].partition("/")
        api, body = "/" + rest, None
        if method == "POST":
            if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
                return self._json({"error": "JSON 만 받습니다"}, 415)
            body = self._body(64 * 1024)
            if body is None:
                return self._json({"error": "요청이 너무 큽니다"}, 413)
        if kind == "gitstudio":
            return self._asst_git(rest, body)
        spec = ASST_APPS.get(kind)
        if not spec or not (api in spec[method] or (kind == "meet" and method == "GET" and MEET_ONE.match(api))):
            return self._json({"error": "없는 경로입니다"}, 404)
        if method == "POST" and self._login_needed():
            return self._need_login()
        q = {k: v[0] for k, v in parse_qs(query).items()}
        project = q.get("project", "")
        if project and not PROJECT_RE.match(project):
            return self._json({"error": "프로젝트 이름 형식이 아닙니다"}, 400)
        mgr = getattr(self, kind)
        if not mgr.port_open() or (kind != "meet" and not mgr.running_app()):
            return self._json({"error": f"{spec['name']} 서버가 꺼져 있습니다. 그 창을 먼저 여세요.", "off": True}, 503)
        headers = {"Accept": "application/json"}
        if kind == "meet":
            headers["Cookie"] = meet_cookie(self.headers.get("Cookie", ""))
        elif api.startswith(spec["alm"]):
            own = [c for c in alm_cookie(self.headers.get("Cookie", "")).split("; ") if c and not (project and c.startswith("ecualm_proj="))]
            headers["Cookie"] = "; ".join(own + ([f"ecualm_proj={quote(project)}"] if project else []))
        if body is not None:
            headers["Content-Type"] = "application/json"
        ask = urlencode({k: q[k][:200] for k in spec.get("query", ()) if q.get(k)})
        req = urllib.request.Request(f"http://127.0.0.1:{mgr.port}{api}{'?' + ask if ask else ''}", data=body, headers=headers, method=method)
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=spec.get("slow", {}).get(api, 60)) as r:
                out = r.read(4 * 1024 * 1024)
        except urllib.error.HTTPError as e:
            try:
                j = json.loads(e.read().decode("utf-8"))
            except ValueError:
                j = {}
            msg = (j.get("error") or j.get("message") or f"오류 {e.code}") if isinstance(j, dict) else f"오류 {e.code}"
            if kind == "meet" and e.code == 401:
                msg = "회의 앱에 로그인하지 않았습니다. 회의 창에서 로그인하세요."
            if kind == "utit" and e.code == 404:
                msg = "이 UT/IT Studio 는 AI 비서를 모르는 예전 버전입니다. Update.bat 으로 업데이트한 뒤 UT/IT Studio 를 다시 켜세요."
            if api.startswith("/api/ecualm/") and e.code == 404:
                msg = "이 TestAutoStudio 는 AI 비서의 이 요청을 모르는 예전 버전입니다. Update.bat 으로 업데이트한 뒤 다시 켜세요."
            return self._json({"error": msg}, e.code)
        except TimeoutError:
            return self._json({"error": f"{spec['name']} 의 답이 제때 오지 않았습니다. 끝났을 수도 있으니 그 창을 확인하세요."}, 504)
        except (OSError, ValueError) as e:
            return self._json({"error": f"{spec['name']} 서버에 닿지 않습니다 ({e})"}, 502)
        if api.endswith("/record.md"):
            return self._json({"text": out.decode("utf-8", "replace")})
        if out[:200].lstrip().startswith(b"{"):         # 두 시험 툴은 못 했을 때도 200 으로 {ok: false, 이유} 를 줌
            try:
                j = json.loads(out)
            except ValueError:
                j = {}
            if j.get("ok") is False:
                return self._json({"error": str(j.get("error") or j.get("message") or "이유를 알리지 않고 실패했습니다")[:1500]}, 409)
        return self._raw(200, out)

    def _asst_git(self, op: str, body: bytes | None):
        if op not in GITSTUDIO_OPS or body is None:
            return self._json({"error": "없는 GitStudio 명령입니다"}, 404)
        change, keys = GITSTUDIO_OPS[op]
        if change and self._login_needed():
            return self._need_login()
        try:
            b = json.loads(body.decode("utf-8") or "{}")
        except ValueError:
            b = None
        if not isinstance(b, dict):
            return self._json({"error": "JSON 객체가 아닙니다"}, 400)
        b = {k: b[k] for k in keys if k in b}
        if op == "log":
            n = b.get("limit")
            b["limit"] = max(1, min(n, 100)) if isinstance(n, int) and not isinstance(n, bool) else 30
        gs = self.gitstudio
        if not gs.port_open() or not gs.running_app():
            return self._json({"error": "GitStudio 서버가 꺼져 있습니다. 그 창을 먼저 여세요.", "off": True}, 503)
        for fresh in (False, True):                       # 서버가 다시 켜졌으면 토큰이 바뀌었으니 한 번 새로 읽음
            req = urllib.request.Request(f"http://127.0.0.1:{gs.port}/api/{op}", data=json.dumps(b).encode("utf-8"), method="POST",
                                         headers={"Content-Type": "application/json", "X-GS-Token": gs.token(fresh), "Cookie": alm_cookie(self.headers.get("Cookie", ""))})
            try:
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=180) as r:
                    return self._raw(200, r.read())
            except urllib.error.HTTPError as e:
                if e.code == 403 and not fresh:
                    continue
                return self._raw(e.code, e.read())
            except (OSError, ValueError) as e:
                return self._json({"error": f"GitStudio 서버에 닿지 않습니다 ({e})"}, 502)

    def _alm_undo_send(self, query: str):
        """AI 비서가 ECU ALM 에 보낸 것 하나를 되돌림. apply 가 없으면 무엇이 되돌아가는지만 (승인 카드에 보일 것).
        권한과 이력, 그 뒤에 바뀐 것을 지키는 일은 ECU ALM 이 함."""
        if not self._same_site() or self.headers.get("X-Web-Desktop") != "1":
            return self._json({"error": "웹 데스크톱 화면에서 온 요청만 받습니다"}, 403)
        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            return self._json({"error": "JSON 만 받습니다"}, 415)
        project = (parse_qs(query).get("project") or [""])[0]
        if not PROJECT_RE.match(project):                   # 어느 프로젝트인지 반드시 밝혀야 함
            return self._json({"error": "프로젝트 ID 형식이 아닙니다"}, 400)
        raw = self._body(16 * 1024)
        if raw is None:
            return self._json({"error": "요청이 너무 큽니다"}, 413)
        try:
            d = json.loads(raw.decode("utf-8"))
        except ValueError:
            return self._json({"error": "JSON 을 읽지 못했습니다"}, 400)
        sid = d.get("id") if isinstance(d, dict) else None
        if not isinstance(sid, str) or not PROJECT_RE.match(sid):
            return self._json({"error": "보낸 기록의 ID 형식이 아닙니다"}, 400)
        body: dict = {"id": sid}
        if d.get("apply") is True:
            mark = d.get("expect")
            if not isinstance(mark, str) or not mark:       # 무엇을 승인했는지 없이는 되돌리지 않음
                return self._json({"error": "되돌릴 내용을 먼저 확인해야 합니다"}, 400)
            body.update(apply=True, expect=mark[:64])
        return self._alm_forward("POST", "/api/sends/undo", alm_cookie(self.headers.get("Cookie", "")), project, json.dumps(body).encode("utf-8"), timeout=300, old=True)

    def _alm_agent_post(self, path: str, query: str):
        """AI 비서가 ECU ALM 의 에이전트에게 일을 맡기거나(/alm/agent) 전개의 한 단계를 하는(/alm/rollout) 경로. 웹 데스크톱 화면(X-Web-Desktop)에서 온 것만 받음.
        에이전트는 ECU ALM 창에서 로그인한 사람의 권한으로 돌고, 데이터를 바꾸는 모든 단계에서 멈춰 승인을 기다림(confirm_all)."""
        if not self._same_site() or self.headers.get("X-Web-Desktop") != "1":
            return self._json({"error": "웹 데스크톱 화면에서 온 요청만 받습니다"}, 403)
        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            return self._json({"error": "JSON 만 받습니다"}, 415)
        project = (parse_qs(query).get("project") or [""])[0]
        if project and not PROJECT_RE.match(project):
            return self._json({"error": "프로젝트 ID 형식이 아닙니다"}, 400)
        raw = self._body(8 << 20 if path == "/alm/assist/answer" else 256 * 1024)
        if raw is None:
            return self._json({"error": "요청이 너무 큽니다"}, 413)
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except ValueError:
            return self._json({"error": "JSON 을 읽지 못했습니다"}, 400)
        if not isinstance(data, dict):
            return self._json({"error": "JSON 객체여야 합니다"}, 400)
        cookie = alm_cookie(self.headers.get("Cookie", ""))
        if path in ("/alm/assist/question", "/alm/assist/answer"):      # 전개 전에 조력 툴에 물을 말을 받고, 그 답을 ECU ALM 에 둠. 항목은 바뀌지 않음
            out = {"answer": data.get("answer")}
            if path.endswith("/question"):
                a, b = str(data.get("from") or ""), str(data.get("to") or "")
                if not (ROLL_STAGE.match(a) and ROLL_STAGE.match(b)):
                    return self._json({"error": "단계 이름 형식이 아닙니다"}, 400)
                out = {"from": a, "to": b, "ids": [i for i in data.get("ids") or [] if isinstance(i, str) and PROJECT_RE.match(i)][:2000]}
            return self._alm_forward("POST", "/api/assist/" + path.rsplit("/", 1)[-1], cookie, project, json.dumps(out, ensure_ascii=False).encode("utf-8"), timeout=120, old=True)
        if path == "/alm/agent/start":
            msgs = [{"role": m["role"], "content": m["content"][:4000]} for m in (data.get("messages") or [])[-10:]
                    if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)]
            if not msgs or msgs[-1]["role"] != "user":
                return self._json({"error": "마지막 메시지는 요청이어야 합니다"}, 400)
            ctx = data.get("context") if isinstance(data.get("context"), dict) else {}
            ctx = {k: str(v)[:200] for k, v in ctx.items() if k in ("stage", "selected")}
            # 비서를 거친 일은 항상 바꾸기 전에 묻게 함 (페이지가 무엇을 보내든)
            # remote: 화면은 여기 있음. ECU ALM 이 자기 화면을 여는 대신 그 단계를 승인 카드로 묻고 실행하게
            body = json.dumps({"messages": msgs, "context": ctx, "confirm_all": True, "remote": True}, ensure_ascii=False).encode("utf-8")
            return self._alm_forward("POST", "/api/agent/start", cookie, project, body, timeout=120)
        if path in ("/alm/rollout/plan", "/alm/rollout/run", "/alm/rollout/revise", "/alm/rollout/stop"):      # 계획(아무것도 쓰지 않음) → 승인 카드 → 그 계획대로 만들기
            out = roll_body(path.rsplit("/", 1)[-1], data)
            if isinstance(out, str):
                return self._json({"error": out}, 400)
            return self._alm_forward("POST", "/api/rollout/" + ("changes/apply" if path.endswith("/revise") else path.rsplit("/", 1)[-1]), cookie, project,
                                     json.dumps(out, ensure_ascii=False).encode("utf-8"), timeout=120, old=True)
        if path in ("/alm/agent/decide", "/alm/agent/stop"):
            jid = str(data.get("job") or "")
            if not AGENT_JOB_RE.match(jid):
                return self._json({"error": "작업 ID 형식이 아닙니다"}, 400)
            out = {"job": jid}
            if path.endswith("/decide"):
                out["approve"] = data.get("approve") is True
            return self._alm_forward("POST", "/api/agent/" + path.rsplit("/", 1)[-1], cookie, project,
                                     json.dumps(out).encode("utf-8"))
        return self._json({"error": "없는 ECU-ALM 경로입니다"}, 404)

    def _alm_safety(self, cookie: str, project: str):
        try:
            code, out = alm_call(self._alm_base(), "GET", "/api/sup", cookie, project)
            if code != 200:
                return self._json({"error": alm_error(code, out)}, code)
            rows = json.loads(out.decode("utf-8")).get("records") or []
        except Exception as e:  # noqa: BLE001
            return self._json({"error": f"ECU-ALM 서버에 닿지 않습니다 ({e})"}, 502)
        return self._json({"records": [{k: r.get(k, "") for k in ("id", "kind", "title", "status")} for r in rows if r.get("kind") in SAFETY_KINDS]})

    def _alm_safety_save(self, query: str):
        """안전 분석이 안전 목표 · 고장 분석 기록 하나를 ECU ALM 에 넣거나 고침. 다른 종류의 기록은 받지 않음.
        누가 했는지와 권한은 ECU ALM 이 로그인으로 확인하고, 이력도 거기에 남음."""
        if not self._same_site() or self.headers.get("X-Safety-ALM") != "1":
            return self._json({"error": "안전 분석 화면에서 온 요청만 받습니다"}, 403)
        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            return self._json({"error": "JSON 만 받습니다"}, 415)
        project = (parse_qs(query).get("project") or [""])[0]
        if not PROJECT_RE.match(project):                   # 어느 프로젝트인지 반드시 밝혀야 함
            return self._json({"error": "프로젝트 ID 형식이 아닙니다"}, 400)
        raw = self._body(64 * 1024)
        if raw is None:
            return self._json({"error": "요청이 너무 큽니다"}, 413)
        try:
            d = json.loads(raw.decode("utf-8"))
        except ValueError:
            return self._json({"error": "JSON 을 읽지 못했습니다"}, 400)
        kind, rid = (d.get("kind"), d.get("id") or "") if isinstance(d, dict) else ("", "")
        if kind not in SAFETY_KINDS or not isinstance(d.get("title"), str) or not isinstance(d.get("fields"), dict) or not isinstance(d.get("items"), list):
            return self._json({"error": "안전 목표(SG) · 고장 분석(SA) 기록만 받습니다"}, 400)
        if rid and not (isinstance(rid, str) and re.fullmatch(kind + r"-\d{1,6}", rid)):
            return self._json({"error": "기록 ID 형식이 아닙니다"}, 400)
        body = {k: d[k] for k in ("title", "fields", "items")} | ({"id": rid} if rid else {"kind": kind})
        return self._alm_forward("POST", "/api/sup/" + ("update" if rid else "create"), alm_cookie(self.headers.get("Cookie", "")), project,
                                 json.dumps(body, ensure_ascii=False).encode("utf-8"))

    def _alm_safety_import(self, query: str):
        """안전 분석의 기록을 한 번에 ECU ALM 에 넣음. apply 가 없으면 무엇이 바뀌는지만 (승인 전에 보일 것).
        안전 목표(SG) · 고장 분석(SA) 기록의 정해진 칸만 넘기고, 권한 · 이력 · 되돌리기는 ECU ALM 이 함."""
        if not self._same_site() or (self.headers.get("X-Safety-ALM") != "1" and self.headers.get("X-Web-Desktop") != "1"):
            return self._json({"error": "안전 분석이나 웹 데스크톱 화면에서 온 요청만 받습니다"}, 403)
        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            return self._json({"error": "JSON 만 받습니다"}, 415)
        project = (parse_qs(query).get("project") or [""])[0]
        if not PROJECT_RE.match(project):                   # 어느 프로젝트인지 반드시 밝혀야 함
            return self._json({"error": "프로젝트 ID 형식이 아닙니다"}, 400)
        raw = self._body(1024 * 1024)
        if raw is None:
            return self._json({"error": "요청이 너무 큽니다"}, 413)
        try:
            d = json.loads(raw.decode("utf-8"))
        except ValueError:
            return self._json({"error": "JSON 을 읽지 못했습니다"}, 400)
        recs = d.get("records") if isinstance(d, dict) else None
        if not isinstance(recs, list) or not recs or not all(
                isinstance(r, dict) and r.get("kind") in SAFETY_KINDS and isinstance(r.get("title"), str) and isinstance(r.get("fields"), dict) and isinstance(r.get("items"), list) for r in recs):
            return self._json({"error": "안전 목표(SG) · 고장 분석(SA) 기록만 받습니다"}, 400)
        body: dict = {"records": [{k: r[k] for k in ("kind", "title", "fields", "items")} for r in recs]}
        if d.get("apply") is True:
            mark = d.get("expect")
            if not isinstance(mark, str) or not mark:       # 무엇을 승인했는지 없이는 넣지 않음
                return self._json({"error": "보낼 내용을 먼저 확인해야 합니다"}, 400)
            body.update(apply=True, expect=mark[:64])
        return self._alm_forward("POST", "/api/safety/import", alm_cookie(self.headers.get("Cookie", "")), project,
                                 json.dumps(body, ensure_ascii=False).encode("utf-8"), timeout=120, old=True)

    def _alm_handdown_taken(self, query: str):
        """안전 분석 · DiagStudio 가 ECU ALM 의 입력을 받았다고 알림. ECU ALM 은 그 뒤에 바뀐 것을 알려 주려고 적어 둘 뿐이고,
        프로젝트의 항목은 바뀌지 않음. 도구 이름 · 서명 · 참조 ID 만 넘김."""
        if not self._same_site() or not any(self.headers.get(h) == "1" for h in ("X-Safety-ALM", "X-Diag-ALM", "X-Web-Desktop")):
            return self._json({"error": "안전 분석 · DiagStudio · 웹 데스크톱 화면에서 온 요청만 받습니다"}, 403)
        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            return self._json({"error": "JSON 만 받습니다"}, 415)
        project = (parse_qs(query).get("project") or [""])[0]
        if not PROJECT_RE.match(project):
            return self._json({"error": "프로젝트 ID 형식이 아닙니다"}, 400)
        raw = self._body(64 * 1024)
        if raw is None:
            return self._json({"error": "요청이 너무 큽니다"}, 413)
        try:
            d = json.loads(raw.decode("utf-8"))
        except ValueError:
            return self._json({"error": "JSON 을 읽지 못했습니다"}, 400)
        ids = d.get("ids", []) if isinstance(d, dict) else None
        if (not isinstance(d, dict) or d.get("tool") not in ("safety", "diag") or not isinstance(d.get("sig"), str) or not re.fullmatch(r"[0-9a-f]{16}", d["sig"])
                or not isinstance(ids, list) or len(ids) > HANDDOWN_IDS or any(not isinstance(x, str) or not PROJECT_RE.match(x) for x in ids)):
            return self._json({"error": "도구 이름(safety · diag)과 받은 입력의 서명이 있어야 합니다"}, 400)
        body = {"tool": d["tool"], "sig": d["sig"], **({"ids": ids} if ids and d["tool"] == "safety" else {})}
        return self._alm_forward("POST", "/api/handdown/taken", alm_cookie(self.headers.get("Cookie", "")), project, json.dumps(body, ensure_ascii=False).encode("utf-8"), timeout=60, old=True)

    def _alm_post(self, path: str, query: str):
        if path == "/alm/handdown/taken":
            return self._alm_handdown_taken(query)
        if path == "/alm/safety/import":
            return self._alm_safety_import(query)
        if path == "/alm/safety/save":
            return self._alm_safety_save(query)
        if path == "/alm/sends/undo":
            return self._alm_undo_send(query)
        # 보내기는 그 페이지만의 헤더가 있어야 함: AllInOneDesign 은 X-AOD-ALM, AllInOneCode 는 X-AIC-ALM
        if path.startswith(("/alm/agent/", "/alm/rollout/", "/alm/assist/")):
            return self._alm_agent_post(path, query)
        # DiagStudio 결과(ecualm-diag/1)는 웹 데스크톱의 AI 비서가 승인을 받은 뒤 보냄 (X-Web-Desktop)
        # /alm/hwpkg/check: 보내기 전에 ECU-ALM 에서 고친 부품 번호와 설계가 다른 블록 (아무것도 쓰지 않음)
        routes = {"/alm/hwpkg/import": ("X-AOD-ALM", "/api/hwpkg/import"), "/alm/hwpkg/check": ("X-AOD-ALM", "/api/hwpkg/check"), "/alm/swpkg/import": ("X-AIC-ALM", "/api/swpkg/import"),
                  "/alm/diag/import": ("X-Web-Desktop", "/api/diag/import")}
        if path not in routes:
            return self._json({"error": "없는 ECU-ALM 경로입니다"}, 404)
        app_header, upstream = routes[path]
        if not self._same_site() or self.headers.get(app_header) != "1":
            return self._json({"error": "AllInOne 페이지에서 온 요청만 받습니다"}, 403)
        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            return self._json({"error": "JSON 만 받습니다"}, 415)
        project = (parse_qs(query).get("project") or [""])[0]
        if project and not PROJECT_RE.match(project):
            return self._json({"error": "프로젝트 ID 형식이 아닙니다"}, 400)
        body = self._body(MAX_PKG)
        if body is None:
            return self._json({"error": "패키지가 너무 큽니다 (64 MB 초과)"}, 413)
        try:
            json.loads(body.decode("utf-8"))
        except ValueError:
            return self._json({"error": "JSON 을 읽지 못했습니다"}, 400)
        try:
            code, out = alm_call(self._alm_base(), "POST", upstream, alm_cookie(self.headers.get("Cookie", "")),
                                 project, body, timeout=300)
        except Exception as e:  # noqa: BLE001
            return self._json({"error": f"ECU-ALM 서버에 닿지 않습니다 ({e})"}, 502)
        if code != 200:
            return self._json({"error": alm_error(code, out)}, code)
        return self._raw(200, out)

    def _dfmea(self, method: str, path: str, query: str):
        """AI 비서가 SW DFMEA 서버에 묻고 시키는 길 (/dfmea/api/…). 웹 데스크톱 화면에서 온, 정해 둔 경로만 넘김.
        누가 하는지는 SW DFMEA 가 ECU ALM 로그인(ecualm_sid)으로 스스로 확인함: 권한이 없으면 거기서 거절."""
        if not self._same_site() or self.headers.get("X-Web-Desktop") != "1":
            return self._json({"error": "웹 데스크톱 화면에서 온 요청만 받습니다"}, 403)
        api = path[len("/dfmea"):]
        if api not in DFMEA_API[method]:
            return self._json({"error": "없는 SW DFMEA 경로입니다"}, 404)
        body = None
        if method == "POST":
            if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
                return self._json({"error": "JSON 만 받습니다"}, 415)
            if self._login_needed():
                return self._need_login()
            body = self._body(8 << 20 if api == "/api/ask" else 256 * 1024)      # 묻는 말에는 전개할 항목의 본문이 모두 들어감
            if body is None:
                return self._json({"error": "요청이 너무 큽니다"}, 413)
        q = parse_qs(query)
        keep = {k: q[k][0] for k in ("project", "id", "target", "reaction") if q.get(k)}
        if not self.dfmea.ours():
            return self._json({"error": "SW DFMEA 가 꺼져 있습니다"}, 503)
        headers = {"Accept": "application/json", "X-SWDFMEA": "1", "Cookie": alm_cookie(self.headers.get("Cookie", ""))}
        if body is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(f"http://127.0.0.1:{self.dfmea.port}{api}" + ("?" + urlencode(keep) if keep else ""),
                                     data=body, headers=headers, method=method)
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=120) as r:
                return self._raw(200, r.read(), r.headers.get("Content-Type") or "application/json; charset=utf-8") if api.startswith("/api/export/") else self._raw(200, r.read())
        except urllib.error.HTTPError as e:
            return self._raw(e.code, e.read())
        except (OSError, ValueError) as e:
            return self._json({"error": f"SW DFMEA 서버에 닿지 않습니다 ({e})"}, 502)

    def _asst_who(self) -> tuple[bool, dict, bool]:
        """(로그인해야 하는데 안 했는지, 로그인한 사람, 관리자인지). 관리자는 ECU ALM 의 역할로 정함 (로그인을 끈 ECU ALM 은 모두 관리자).
        ECU ALM 이 꺼져 있으면 누구인지 모름: 접수는 이름 없이 받고, 관리자 일은 하지 못함."""
        st = self._auth_state()
        user = st["user"] or {}
        return bool(st["available"] and st["enabled"] and not st["user"]), user, bool(st["available"] and user.get("role") == "admin")

    def _reports_get(self, path: str, query: str):
        """AI 비서의 문제 · 개선 접수를 읽음. 자기 것은 누구나, 모든 접수 · 런처 쪽 정보 · 지금 로그는 관리자만."""
        if not self._trusted():
            return self._json({"error": "forbidden"}, 403)
        need, user, admin = self._asst_who()
        if need:
            return self._need_login()
        name, q = user.get("username") or "", parse_qs(query)
        if path == "/api/assistant/reports":
            full = (q.get("full") or [""])[0] == "1"
            if full and not admin:
                return self._json({"ok": False, "error": "관리자만 모두 내려받을 수 있습니다"}, 403)
            return self._json(report_list(name, admin, full))
        if path == "/api/assistant/logs":
            if not admin:
                return self._json({"ok": False, "error": "관리자만 볼 수 있습니다"}, 403)
            return self._json({"ok": True, **report_server_info(self)})
        rid = (q.get("id") or [""])[0]
        if not REPORT_ID.fullmatch(rid):
            return self._json({"ok": False, "error": "접수 번호 형식이 아닙니다"}, 400)
        out = report_get(rid, name, admin)
        return self._json(out, 200 if out["ok"] else 404)

    def _reports_post(self, path: str, data):
        """접수하기(누구나) · 상태와 답 적기 · 지우기(관리자만)."""
        need, user, admin = self._asst_who()
        if need:
            return self._need_login()
        if path == "/api/assistant/report":
            out = report_add(data, user, report_server_info(self))
            return self._json(out, 200 if out["ok"] else 400)
        if not admin:
            return self._json({"ok": False, "error": "관리자만 할 수 있습니다"}, 403)
        rid = data.get("id") if isinstance(data, dict) else None
        if not isinstance(rid, str) or not REPORT_ID.fullmatch(rid):
            return self._json({"ok": False, "error": "접수 번호 형식이 아닙니다"}, 400)
        out = report_delete(rid) if path.endswith("/delete") else report_update(rid, data, user.get("username") or "")
        return self._json(out, 200 if out["ok"] else 400)

    def do_GET(self):
        u = urlparse(self.path)
        path = u.path
        if path.startswith(SHARE_PATH + "/"):
            return self._llm_shared("GET", path)
        if path == "/aod":
            self.send_response(301); self.send_header("Location", "/aod/"); self.end_headers(); return None
        if path.startswith("/aod/"):
            f = self.aod.file(path)
            if not f:
                return self._json({"error": "AllInOneDesign 을 찾지 못했습니다. 웹 데스크톱의 AllInOne 창에서 폴더를 지정하세요."}, 404)
            ctype = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
                     ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png"}.get(f.suffix, "application/octet-stream")
            return self._raw(200, f.read_bytes(), ctype)
        if path in ("/aic", "/aic/"):
            self.send_response(301); self.send_header("Location", AicSite.INDEX); self.end_headers(); return None
        if path.startswith("/dfmea/"):
            return self._dfmea("GET", path, u.query)
        if path.startswith("/asst/"):
            return self._asst_app("GET", path, u.query)
        if path.startswith(("/aic/alm/agent/", "/aic/alm/assist", "/aic/alm/rollout", "/aic/alm/diag", "/aic/alm/item", "/aic/alm/safety", "/aic/alm/sends", "/aic/alm/file", "/aic/alm/find")):   # 웹 데스크톱의 AI 비서만 부르는 길
            return self._json({"error": "없는 경로입니다"}, 404)
        if path.startswith("/aic/alm/"):         # AllInOneCode 화면의 ECU-ALM 연결 (/alm/* 와 같은 약속)
            return self._alm_get(path[len("/aic"):], u.query)
        if path.startswith("/aic/ai/"):          # AllInOneCode 의 AI 초안은 웹 데스크톱에서는 쓰지 않음 (회사 자료가 밖으로 나가지 않게)
            return self._json({"error": "웹 데스크톱의 AllInOneCode 에서는 AI 초안을 쓰지 않습니다"}, 404)
        if path.startswith("/aic/"):
            f = self.aic.file(path)
            if not f:
                return self._json({"error": "AllInOneCode 를 찾지 못했습니다. 웹 데스크톱의 AllInOneCode 창에서 폴더를 지정하세요."}, 404)
            ctype = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
                     ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png"}.get(f.suffix, "application/octet-stream")
            return self._raw(200, f.read_bytes(), ctype)
        if path == "/diag":
            self.send_response(301); self.send_header("Location", "/diag/"); self.end_headers(); return None
        if path.startswith("/diag/"):
            f = self.diag.file(path)
            if not f:
                return self._json({"error": "DiagStudio를 찾지 못했습니다. 받기(Update.bat)로 diaginfo 를 받거나 폴더를 지정하세요."}, 404)
            return self._raw(200, f.read_bytes(), "text/html; charset=utf-8")
        if path == "/eol":
            self.send_response(301); self.send_header("Location", "/eol/"); self.end_headers(); return None
        if path.startswith("/eol/"):
            f = self.eol.file(path)
            if not f:
                return self._json({"error": "EOL 스튜디오를 찾지 못했습니다. 받기(Update.bat)로 eol-studio 를 받거나 폴더를 지정하세요."}, 404)
            return self._raw(200, f.read_bytes(), "text/html; charset=utf-8")
        if path == "/safety":
            self.send_response(301); self.send_header("Location", "/safety/"); self.end_headers(); return None
        if path.startswith("/safety/"):
            f = self.safety.file(path)
            if not f:
                return self._json({"error": "안전 분석을 찾지 못했습니다. 받기(Update.bat)로 safety-analysis 를 받거나 폴더를 지정하세요."}, 404)
            return self._raw(200, f.read_bytes(), "text/html; charset=utf-8")
        if path == "/voice":
            self.send_response(301); self.send_header("Location", "/voice/"); self.end_headers(); return None
        if path.startswith("/voice/"):
            f = self.voice.file(path)
            if not f:
                return self._json({"error": "음성 기록을 찾지 못했습니다. 받기(Update.bat)로 voice-history 를 받거나 폴더를 지정하세요."}, 404)
            return self._raw(200, f.read_bytes(), VoiceSite.TYPES[f.suffix])
        if path.startswith("/vendor/"):
            f = vendor_file(path[len("/vendor/"):])
            if not f:
                return self._json({"error": "not found"}, 404)
            return self._raw(200, f.read_bytes(), "text/javascript; charset=utf-8")
        if path.startswith("/fonts/"):
            return self._font(path[len("/fonts/"):])
        if path.startswith("/alm/"):
            return self._alm_get(path, u.query)
        if path == "/v1/backend":
            return self._json(ai_backend()) if self._same_site() else self._json({"error": "forbidden"}, 403)
        if path == "/api/aod/status":
            return self._json(self.aod.status())
        if path == "/api/aic/status":
            return self._json(self.aic.status())
        if path == "/api/diag/status":
            return self._json(self.diag.status())
        if path == "/api/eol/status":
            return self._json(self.eol.status())
        if path == "/api/safety/status":
            return self._json(self.safety.status())
        if path == "/api/voice/status":
            return self._json(self.voice.status())
        if path == "/api/meet/status":
            return self._json(self.meet.status())
        if path == "/api/dfmea/status":
            return self._json(self.dfmea.status())
        if path == "/api/tas/status":
            return self._json(self.tas.status())
        if path == "/api/utit/status":
            return self._json(self.utit.status())
        if path == "/api/gitstudio/status":
            return self._json(self.gitstudio.status())
        if path == "/api/misra/status":
            return self._json(self.misra.status())
        if path == "/api/alm/status":
            return self._json(self.alm.status())
        if path == "/api/auth/state":
            return self._json(self._auth_state())
        if path == "/api/llm/status":
            return self._json(llm_status())
        if path == "/api/system/usage":              # PC 상태 위젯: 이 PC의 CPU · 메모리와 툴마다 쓰는 메모리 (웹 데스크톱 화면에서 온 요청만)
            if not self._same_site() or not self._trusted():
                return self._json({"error": "forbidden"}, 403)
            out = SYSMON.usage()
            out["tools"] = TOOLMEM.read({k: getattr(self, k, None) for k, _ in TOOL_NAMES}, self.client_address[1], self.server.server_address[1])
            if out["tools"] is None:
                out.setdefault("why", {})["tools"] = SYS_WHY.get("tools", "")
            return self._json(out)
        if path == "/api/assistant/log":             # AI 비서의 변경 기록: 로그인한 사람 자기 것만
            if not self._trusted():
                return self._json({"error": "forbidden"}, 403)
            st = self._auth_state()
            if st["available"] and st["enabled"] and not st["user"]:
                return self._need_login()
            return self._json(assistant_log_list((st["user"] or {}).get("username") or ""))
        if path in ("/api/assistant/reports", "/api/assistant/report", "/api/assistant/logs"):
            return self._reports_get(path, u.query)
        if path.startswith("/api/"):
            return self._json({"error": "not found"}, 404)
        plain = unquote(path).lower()                # %2E 처럼 적거나 대문자로 적은 이름도 같은 파일
        if plain.startswith(("/launcher", "/.", "/assistant-log")) or plain.endswith((".json", ".jsonl", ".log", ".py")):
            return self._json({"error": "forbidden"}, 403)   # 설정·로그·코드는 내보내지 않음
        return super().do_GET()

    def do_POST(self):
        u = urlparse(self.path)
        if u.path.startswith(SHARE_PATH + "/"):
            return self._llm_shared("POST", u.path)
        if u.path.startswith("/alm/"):
            return self._alm_post(u.path, u.query)
        if u.path.startswith("/dfmea/"):
            return self._dfmea("POST", u.path, u.query)
        if u.path.startswith("/asst/"):
            return self._asst_app("POST", u.path, u.query)
        if u.path.startswith(("/aic/alm/agent/", "/aic/alm/assist", "/aic/alm/rollout", "/aic/alm/diag", "/aic/alm/safety", "/aic/alm/sends")):
            return self._json({"error": "없는 경로입니다"}, 404)
        if u.path.startswith("/aic/alm/"):
            return self._alm_post(u.path[len("/aic"):], u.query)
        if u.path.startswith("/aic/ai/"):
            return self._json({"error": "웹 데스크톱의 AllInOneCode 에서는 AI 초안을 쓰지 않습니다"}, 404)
        if u.path in AUTH_POST:
            return self._auth_post(u.path)
        if u.path == "/v1/messages":
            if self._same_site() and self._login_needed():
                return self._need_login()
            # 다른 사이트는 JSON 요청을 보내려면 사전 요청(preflight)을 거쳐야 하고, 런처는 CORS 를 허용하지 않음
            if not self._same_site() or not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
                return self._json({"error": "forbidden"}, 403)
            body = self._body(8 * 1024 * 1024)
            if body is None:
                return self._json({"error": "요청이 너무 큽니다"}, 413)
            code, out = ai_messages(body, self.headers.get("anthropic-version", ""))
            return self._raw(code, out)
        if not self._trusted():
            return self._json({"error": "forbidden"}, 403)
        path = u.path
        length = int(self.headers.get("Content-Length") or 0)
        if path.startswith("/api/assistant/report") and length > REPORT_BODY_MAX:
            left = min(length, 16 * REPORT_BODY_MAX)             # 읽지 않고 끊으면 화면이 답을 받지 못하므로, 버리면서 읽음
            while left > 0:
                chunk = self.rfile.read(min(left, 65536))
                if not chunk:
                    break
                left -= len(chunk)
            return self._json({"ok": False, "error": "접수 내용이 너무 큽니다. 진단 정보를 빼고 다시 보내 주세요."}, 413)
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            data = {}
        if path == "/api/alm/start":
            return self._json(self.alm.start())
        if path in ("/api/alm/stop", "/api/alm/restart", "/api/llm/config", "/api/llm/chat") and self._login_needed():
            return self._need_login()      # AI 키 · AI 사용 · ECU ALM 끄기는 로그인한 사람만
        if path == "/api/alm/stop":
            return self._json(self.alm.stop())
        if path == "/api/alm/restart":
            return self._json(self.alm.restart())
        if path == "/api/alm/config":
            return self._json(self.alm.set_dir(str(data.get("alm_dir", ""))))
        if path == "/api/aod/config":
            return self._json(self.aod.set_dir(str(data.get("aod_dir", ""))))
        if path == "/api/aic/config":
            return self._json(self.aic.set_dir(str(data.get("aic_dir", ""))))
        if path == "/api/diag/config":
            return self._json(self.diag.set_dir(str(data.get("diag_dir", ""))))
        if path == "/api/eol/config":
            return self._json(self.eol.set_dir(str(data.get("eol_dir", ""))))
        if path == "/api/safety/config":
            return self._json(self.safety.set_dir(str(data.get("safety_dir", ""))))
        if path == "/api/voice/config":
            return self._json(self.voice.set_dir(str(data.get("voice_dir", ""))))
        if path == "/api/meet/start":
            return self._json(self.meet.start())
        if path == "/api/meet/stop":
            return self._json(self.meet.stop())
        if path == "/api/meet/config":
            return self._json(self.meet.set_dir(str(data.get("meet_dir", ""))))
        if path == "/api/dfmea/start":
            return self._json(self.dfmea.start())
        if path == "/api/dfmea/stop":
            return self._json(self.dfmea.stop())
        if path == "/api/dfmea/config":
            return self._json(self.dfmea.set_dir(str(data.get("dfmea_dir", ""))))
        if path == "/api/tas/start":
            return self._json(self.tas.start())
        if path == "/api/tas/stop":
            return self._json(self.tas.stop())
        if path == "/api/tas/config":
            return self._json(self.tas.set_dir(str(data.get("tas_dir", ""))))
        if path == "/api/utit/start":
            return self._json(self.utit.start())
        if path == "/api/utit/stop":
            return self._json(self.utit.stop())
        if path == "/api/utit/config":
            return self._json(self.utit.set_dir(str(data.get("utit_dir", ""))))
        if path == "/api/gitstudio/start":
            return self._json(self.gitstudio.start())
        if path == "/api/gitstudio/stop":
            return self._json(self.gitstudio.stop())
        if path == "/api/gitstudio/config":
            return self._json(self.gitstudio.set_dir(str(data.get("gitstudio_dir", ""))))
        if path == "/api/misra/start":
            return self._json(self.misra.start())
        if path == "/api/misra/stop":
            return self._json(self.misra.stop())
        if path == "/api/misra/config":
            return self._json(self.misra.set_dir(str(data.get("misra_dir", ""))))
        if path == "/api/llm/config":
            return self._json(llm_set_config(data))
        if path == "/api/llm/chat":
            return self._llm_stream(data) if data.get("stream") is True else self._json(llm_chat(data))
        if path == "/api/llm/check":                 # 켜자마자(로그인 전에) 부름: 정해 둔 말만 보내고 KEEP 초에 한 번이라 로그인을 요구하지 않음
            return self._json(LLM_CHECK.run(data.get("force") is True))
        if path == "/api/assistant/log":
            st = self._auth_state()
            if st["available"] and st["enabled"] and not st["user"]:
                return self._need_login()
            return self._json(assistant_log_add(data, (st["user"] or {}).get("username") or ""))
        if path in ("/api/assistant/report", "/api/assistant/report/update", "/api/assistant/report/delete"):
            return self._reports_post(path, data)
        return self._json({"error": "not found"}, 404)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):          # 한글을 못 쓰는 출력(다른 언어의 Windows 에서 파일 · 파이프로 돌릴 때)에서도 멈추지 않게
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Web Desktop launcher")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--alm-dir")
    ap.add_argument("--alm-port", type=int, default=8765)
    ap.add_argument("--aod-dir", help="AllInOneDesign(pcb-viewer) 저장소 폴더")
    ap.add_argument("--aic-dir", help="AllInOneCode(allinonecode) 저장소 폴더")
    ap.add_argument("--diag-dir", help="DiagStudio(diaginfo) 저장소 폴더")
    ap.add_argument("--eol-dir", help="EOL 스튜디오(eol-studio) 저장소 폴더")
    ap.add_argument("--safety-dir", help="안전 분석(safety-analysis) 저장소 폴더")
    ap.add_argument("--voice-dir", help="음성 기록(voice-history) 저장소 폴더")
    ap.add_argument("--meet-dir", help="회의(meeting-app) 저장소 폴더")
    ap.add_argument("--meet-port", type=int, default=8780, help="회의 서버 포트 (기본 8780)")
    ap.add_argument("--dfmea-dir", help="SW DFMEA 워크벤치(swdfmea) 저장소 폴더")
    ap.add_argument("--dfmea-port", type=int, default=8790, help="SW DFMEA 서버 포트 (기본 8790)")
    ap.add_argument("--tas-dir", help="TestAutoStudio 폴더 (swts_web_server.py 가 있는 폴더나 test-automation-studio 저장소 폴더)")
    ap.add_argument("--tas-port", type=int, default=5000, help="TestAutoStudio 웹 대시보드 포트 (기본 5000)")
    ap.add_argument("--utit-dir", help="UT/IT Studio(sw_ut_it) 저장소 폴더")
    ap.add_argument("--utit-port", type=int, default=5050, help="UT/IT Studio 서버 포트 (기본 5050)")
    ap.add_argument("--gitstudio-dir", help="GitStudio(git-studio) 저장소 폴더")
    ap.add_argument("--gitstudio-port", type=int, default=8770, help="GitStudio 서버 포트 (기본 8770)")
    ap.add_argument("--misra-dir", help="MISRA C Rule Checker(misrac-rule-checker) 저장소 폴더")
    ap.add_argument("--misra-port", type=int, default=8795, help="MISRA C 검사 서버 포트 (기본 8795)")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--no-vendor", action="store_true", help="브라우저 라이브러리를 vendor/ 에 받지 않음 (CDN 만 사용)")
    args = ap.parse_args()

    alm = AlmManager(find_alm_dir(args.alm_dir), args.alm_port)
    atexit.register(lambda: alm.proc and alm.proc.poll() is None and alm.proc.terminate())

    Handler.alm = alm
    alm.desk_port = args.port
    Handler.aod = AodSite(find_aod_dir(args.aod_dir))
    Handler.aic = AicSite(find_aic_dir(args.aic_dir))
    Handler.diag = DiagSite(find_diag_dir(args.diag_dir))
    Handler.eol = EolSite(find_eol_dir(args.eol_dir))
    Handler.safety = SafetySite(find_safety_dir(args.safety_dir))
    Handler.voice = VoiceSite(find_voice_dir(args.voice_dir))
    meet = Handler.meet = MeetManager(find_meet_dir(args.meet_dir), args.meet_port, args.port)
    atexit.register(lambda: meet.proc and meet.proc.poll() is None and meet.proc.terminate())
    dfmea = Handler.dfmea = DfmeaManager(find_dfmea_dir(args.dfmea_dir), args.dfmea_port, args.alm_port)
    atexit.register(lambda: dfmea.proc and dfmea.proc.poll() is None and dfmea.proc.terminate())
    tas = Handler.tas = TasManager(find_tas_dir(args.tas_dir), args.tas_port, args.alm_port)
    atexit.register(lambda: tas.proc and tas.proc.poll() is None and tas.proc.terminate())
    utit = Handler.utit = UtitManager(find_utit_dir(args.utit_dir), args.utit_port, args.alm_port)
    atexit.register(lambda: utit.proc and utit.proc.poll() is None and utit.proc.terminate())
    gitstudio = Handler.gitstudio = GitStudioManager(find_gitstudio_dir(args.gitstudio_dir), args.gitstudio_port, args.alm_port)
    atexit.register(lambda: gitstudio.proc and gitstudio.proc.poll() is None and gitstudio.proc.terminate())
    misra = Handler.misra = MisraManager(find_misra_dir(args.misra_dir), args.misra_port, args.alm_port)
    atexit.register(lambda: misra.proc and misra.proc.poll() is None and misra.proc.terminate())
    Handler.allowed_origins = {f"http://localhost:{args.port}", f"http://127.0.0.1:{args.port}"}
    Handler.allowed_hosts = {f"localhost:{args.port}", f"127.0.0.1:{args.port}"}
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", args.port), partial(Handler, directory=str(HERE)))
    except OSError as e:
        raise SystemExit(f"포트 {args.port} 를 열 수 없습니다 ({e}). 이미 웹 데스크톱이 실행 중이면 그 창을 쓰세요.")

    url = f"http://localhost:{args.port}/"
    print(f"Web Desktop: {url}  (Ctrl+C 또는 창 닫기로 종료)")
    print(f"ECU ALM 폴더: {alm.alm_dir or '찾지 못함 - 웹 데스크톱의 ECU ALM 창에서 지정하세요'}")
    print(f"AllInOneDesign 폴더: {Handler.aod.aod_dir or '찾지 못함 - 웹 데스크톱의 AllInOne 창에서 지정하세요'}")
    print(f"AllInOneCode 폴더: {Handler.aic.aic_dir or '찾지 못함 - 웹 데스크톱의 AllInOneCode 창에서 지정하세요'}")
    print(f"DiagStudio 폴더: {Handler.diag.diag_dir or '찾지 못함 (diaginfo)'}")
    print(f"EOL 스튜디오 폴더: {Handler.eol.eol_dir or '찾지 못함 (eol-studio)'}")
    print(f"안전 분석 폴더: {Handler.safety.safety_dir or '찾지 못함 (safety-analysis)'}")
    print(f"음성 기록 폴더: {Handler.voice.voice_dir or '찾지 못함 (voice-history)'}")
    print(f"회의 앱 폴더: {meet.meet_dir or '찾지 못함 (meeting-app)'}")
    print(f"SW DFMEA 폴더: {dfmea.dfmea_dir or '찾지 못함 (swdfmea)'}")
    print(f"TestAutoStudio 폴더: {tas.tas_dir or '찾지 못함 (test-automation-studio)'}")
    print(f"UT/IT Studio 폴더: {utit.tas_dir or '찾지 못함 (sw_ut_it)'}")
    print(f"GitStudio 폴더: {gitstudio.gitstudio_dir or '찾지 못함 (git-studio)'}")
    print(f"MISRA C 검사 폴더: {misra.misra_dir or '찾지 못함 (misrac-rule-checker)'}")
    threading.Thread(target=alm.replace_stale, daemon=True).start()      # 업데이트 전 코드로 남아 있는 ECU ALM 은 새 코드로 바꿔 켬
    if not args.no_vendor:
        threading.Thread(target=ensure_vendor, daemon=True).start()
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, [url]).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if alm.proc and alm.proc.poll() is None:
            print("ECU ALM 종료 중…")
            alm.stop()
        if meet.proc and meet.proc.poll() is None:
            meet.stop()
        if dfmea.proc and dfmea.proc.poll() is None:
            dfmea.stop()
        if tas.proc and tas.proc.poll() is None:
            tas.stop()
        if utit.proc and utit.proc.poll() is None:
            utit.stop()
        if gitstudio.proc and gitstudio.proc.poll() is None:
            gitstudio.stop()
        if misra.proc and misra.proc.poll() is None:
            misra.stop()


if __name__ == "__main__":
    main()
