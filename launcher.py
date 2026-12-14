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

표준 라이브러리만 사용합니다.
"""
from __future__ import annotations

import argparse
import atexit
import json
import os
import re
import socket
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
from urllib.parse import parse_qs, quote, urlparse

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
            return None
        return f


# ---------------------------------------------------------------- ECU ALM 프로세스 관리

class AlmManager:
    def __init__(self, alm_dir: Path | None, port: int):
        self.alm_dir = alm_dir
        self.port = port
        self.proc: subprocess.Popen | None = None
        self.state = "stopped"      # stopped | installing | starting | running | error
        self.message = ""
        self.lock = threading.Lock()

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

    # -- 파이썬 실행 파일: ALM 폴더의 .venv 우선
    def venv_python(self) -> Path:
        v = self.alm_dir / ".venv"
        return v / ("Scripts/python.exe" if IS_WIN else "bin/python")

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
            py = self.venv_python()
            with open(LOG, "w", encoding="utf-8", errors="replace") as log:
                log.write(f"[launcher] ECU ALM 폴더: {self.alm_dir}\n")
                if not py.exists():
                    # 처음 한 번: run_windows.bat 과 같은 방식으로 가상환경 + 패키지 설치
                    self._set("installing", "처음 실행이라 패키지를 설치합니다 (몇 분 걸릴 수 있어요)…")
                    log.write("[launcher] 가상환경 생성\n"); log.flush()
                    run([sys.executable, "-m", "venv", str(self.alm_dir / ".venv")], log, self.alm_dir)
                    log.write("[launcher] pip install -e .\n"); log.flush()
                    run([str(py), "-m", "pip", "install", "-e", str(self.alm_dir), "--no-input"], log, self.alm_dir)
                elif subprocess.run([str(py), "-c", "import ecualm"], cwd=self.alm_dir,
                                    capture_output=True, creationflags=NO_WINDOW).returncode != 0:
                    self._set("installing", "패키지를 설치합니다…")
                    run([str(py), "-m", "pip", "install", "-e", str(self.alm_dir), "--no-input"], log, self.alm_dir)

            self._set("starting", "ECU ALM 서버를 켜는 중…")
            log = open(LOG, "a", encoding="utf-8", errors="replace")
            self.proc = subprocess.Popen(
                [str(py), "-u", "-m", "ecualm", "serve", "--host", "127.0.0.1", "--port", str(self.port)],
                cwd=self.alm_dir, stdout=log, stderr=subprocess.STDOUT,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"}, creationflags=NO_WINDOW,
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

    def set_dir(self, path: str) -> dict:
        p = Path(path.strip().strip('"')).expanduser()
        if not is_alm_dir(p):
            return {"ok": False, "error": "ECU ALM 폴더가 아닙니다 (ecualm 폴더와 pyproject.toml 이 있는 폴더를 지정하세요)."}
        with self.lock:
            self.alm_dir = p.resolve()
            self.state, self.message = "stopped", ""
        cfg = load_config(); cfg["alm_dir"] = str(self.alm_dir); save_config(cfg)
        return {"ok": True, "alm_dir": str(self.alm_dir)}


def run(cmd: list[str], log, cwd: Path) -> None:
    r = subprocess.run(cmd, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:4])} … 실패 (코드 {r.returncode})")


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
    }
    save_config(cfg)
    return {"ok": True, **llm_status()}


def llm_chat(data: dict) -> dict:
    s = llm_settings()
    system, prompt = str(data.get("system") or ""), str(data.get("prompt") or "")
    if not prompt:
        return {"ok": False, "error": "prompt 가 비어 있습니다."}
    try:
        max_tokens = max(1, min(8000, int(data.get("max_tokens") or 2000)))
    except (TypeError, ValueError):
        max_tokens = 2000
    headers = {"content-type": "application/json"}
    if s["provider"] == "anthropic":
        if not s["api_key"]:
            return {"ok": False, "error": "Claude API 키가 없습니다. 'AI 연결' 탭에서 입력하세요."}
        url = s["base_url"] + "/v1/messages"
        headers.update({"x-api-key": s["api_key"], "anthropic-version": ANTHROPIC_VERSION})
        body = {"model": s["model"], "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
        if system:
            body["system"] = system
    else:
        if not s["model"]:
            return {"ok": False, "error": "모델 이름이 없습니다. 'AI 연결' 탭에서 입력하세요."}
        url = s["base_url"] + "/chat/completions"
        if s["api_key"]:
            headers["Authorization"] = "Bearer " + s["api_key"]
        msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        body = {"model": s["model"], "max_tokens": max_tokens, "messages": msgs}
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            out = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        return {"ok": False, "error": f"LLM 서버 오류 {e.code}: {detail}"}
    except Exception as e:  # noqa: BLE001 - 연결 실패 사유를 그대로 화면에 보여 줌
        return {"ok": False, "error": f"LLM 서버에 연결할 수 없습니다: {e}"}
    try:
        if s["provider"] == "anthropic":
            text = "".join(b.get("text", "") for b in out.get("content", []) if b.get("type") == "text")
        else:
            text = out["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError, AttributeError):
        return {"ok": False, "error": "LLM 응답 형식을 해석하지 못했습니다."}
    if not text:
        return {"ok": False, "error": "LLM 이 빈 응답을 보냈습니다."}
    return {"ok": True, "text": text, "model": s["model"]}


# ---------------------------------------------------------------- AllInOne ↔ ECU ALM (/alm/*)
# AllInOne 페이지의 [ECU-ALM에서 불러오기]·[ECU-ALM에 보내기]가 부르는 경로입니다 (pcb-viewer 의 scripts/almproxy.mjs 와 같은 약속).
# 토큰 대신, 브라우저가 이미 가진 ECU ALM 로그인 쿠키(같은 localhost)를 ECU ALM 에 그대로 넘깁니다.
# 그래서 ECU ALM 창에서 로그인한 사람의 권한으로만 동작하고, 이 경로들 말고는 ECU ALM 에 닿지 않습니다.

ALM_COOKIES = ("ecualm_sid", "ecualm_proj")
MAX_PKG = 64 * 1024 * 1024
PROJECT_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")


def alm_cookie(header: str) -> str:
    """브라우저 쿠키 중 ECU ALM 것만 남김 (다른 쿠키는 ECU ALM 으로 보내지 않음)."""
    out = []
    for part in (header or "").split(";"):
        k, _, v = part.strip().partition("=")
        if k in ALM_COOKIES and v:
            out.append(f"{k}={v}")
    return "; ".join(out)


def alm_call(base: str, method: str, path: str, cookie: str, project: str = "", body: bytes | None = None,
             timeout: float = 60) -> tuple[int, bytes]:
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
        return "ECU-ALM 에 로그인하세요 (웹 데스크톱의 ECU ALM 창에서 로그인한 뒤 다시 누르세요)"
    if code == 403:
        return "ECU-ALM 권한 부족: 엔지니어 이상 권한이 필요합니다" + (f" ({m})" if m else "")
    return m or f"ECU-ALM 오류 {code}"


# ---------------------------------------------------------------- AllInOne AI (/v1/backend, /v1/messages)
# AllInOne 의 AI 모드는 Claude Messages API 를 부릅니다. 런처의 'AI 연결'이 Claude API 로 설정돼 있으면
# 그 키로 대신 보내고, 키는 페이지로 가지 않습니다. OpenAI 호환 서버는 AllInOne 의 도구 호출 형식과 달라 지원하지 않습니다.

def ai_backend() -> dict:
    s = llm_settings()
    ok = s["provider"] == "anthropic" and bool(s["api_key"])
    return {"backend": "anthropic" if ok else "", "key": ok, "model": "api.anthropic.com" if ok else "",
            "error": "" if ok else "웹 데스크톱의 AI 연결(ASPICE 총괄 → AI 연결)에서 Claude API 키를 넣으세요."}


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


# ---------------------------------------------------------------- HTTP

class Handler(SimpleHTTPRequestHandler):
    alm: AlmManager
    aod: AodSite
    allowed_origins: set[str]
    allowed_hosts: set[str]

    def log_message(self, fmt, *args):  # 조용히
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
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
                out["projects"] = [{"id": p.get("id"), "name": p.get("name") or p.get("id")} for p in j.get("projects", [])]
            else:
                out["error"] = alm_error(code, body)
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
        return self._json({"error": "없는 ECU-ALM 경로입니다"}, 404)

    def _alm_post(self, path: str, query: str):
        if not self._same_site() or self.headers.get("X-AOD-ALM") != "1":
            return self._json({"error": "AllInOne 페이지에서 온 요청만 받습니다"}, 403)
        if path != "/alm/hwpkg/import":
            return self._json({"error": "없는 ECU-ALM 경로입니다"}, 404)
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
            code, out = alm_call(self._alm_base(), "POST", "/api/hwpkg/import", alm_cookie(self.headers.get("Cookie", "")),
                                 project, body, timeout=300)
        except Exception as e:  # noqa: BLE001
            return self._json({"error": f"ECU-ALM 서버에 닿지 않습니다 ({e})"}, 502)
        if code != 200:
            return self._json({"error": alm_error(code, out)}, code)
        return self._raw(200, out)

    def do_GET(self):
        u = urlparse(self.path)
        path = u.path
        if path == "/aod":
            self.send_response(301); self.send_header("Location", "/aod/"); self.end_headers(); return None
        if path.startswith("/aod/"):
            f = self.aod.file(path)
            if not f:
                return self._json({"error": "AllInOneDesign 을 찾지 못했습니다. 웹 데스크톱의 AllInOne 창에서 폴더를 지정하세요."}, 404)
            ctype = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
                     ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png"}.get(f.suffix, "application/octet-stream")
            return self._raw(200, f.read_bytes(), ctype)
        if path.startswith("/alm/"):
            return self._alm_get(path, u.query)
        if path == "/v1/backend":
            return self._json(ai_backend()) if self._same_site() else self._json({"error": "forbidden"}, 403)
        if path == "/api/aod/status":
            return self._json(self.aod.status())
        if path == "/api/alm/status":
            return self._json(self.alm.status())
        if path == "/api/llm/status":
            return self._json(llm_status())
        if path.startswith("/api/"):
            return self._json({"error": "not found"}, 404)
        if path.startswith(("/launcher", "/.")) or path.endswith((".json", ".log", ".py")):
            return self._json({"error": "forbidden"}, 403)   # 설정·로그·코드는 내보내지 않음
        return super().do_GET()

    def do_POST(self):
        u = urlparse(self.path)
        if u.path.startswith("/alm/"):
            return self._alm_post(u.path, u.query)
        if u.path == "/v1/messages":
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
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            data = {}
        if path == "/api/alm/start":
            return self._json(self.alm.start())
        if path == "/api/alm/stop":
            return self._json(self.alm.stop())
        if path == "/api/alm/config":
            return self._json(self.alm.set_dir(str(data.get("alm_dir", ""))))
        if path == "/api/aod/config":
            return self._json(self.aod.set_dir(str(data.get("aod_dir", ""))))
        if path == "/api/llm/config":
            return self._json(llm_set_config(data))
        if path == "/api/llm/chat":
            return self._json(llm_chat(data))
        return self._json({"error": "not found"}, 404)


def main() -> None:
    ap = argparse.ArgumentParser(description="Web Desktop launcher")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--alm-dir")
    ap.add_argument("--alm-port", type=int, default=8765)
    ap.add_argument("--aod-dir", help="AllInOneDesign(pcb-viewer) 저장소 폴더")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    alm = AlmManager(find_alm_dir(args.alm_dir), args.alm_port)
    atexit.register(lambda: alm.proc and alm.proc.poll() is None and alm.proc.terminate())

    Handler.alm = alm
    Handler.aod = AodSite(find_aod_dir(args.aod_dir))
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


if __name__ == "__main__":
    main()
