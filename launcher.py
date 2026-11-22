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

표준 라이브러리만 사용합니다.
"""
from __future__ import annotations

import argparse
import atexit
import json
import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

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


# ---------------------------------------------------------------- HTTP

class Handler(SimpleHTTPRequestHandler):
    alm: AlmManager
    allowed_origins: set[str]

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

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/alm/status":
            return self._json(self.alm.status())
        if path.startswith("/api/"):
            return self._json({"error": "not found"}, 404)
        if path.startswith(("/launcher", "/.")) or path.endswith((".json", ".log", ".py")):
            return self._json({"error": "forbidden"}, 403)   # 설정·로그·코드는 내보내지 않음
        return super().do_GET()

    def do_POST(self):
        if not self._trusted():
            return self._json({"error": "forbidden"}, 403)
        path = urlparse(self.path).path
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
        return self._json({"error": "not found"}, 404)


def main() -> None:
    ap = argparse.ArgumentParser(description="Web Desktop launcher")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--alm-dir")
    ap.add_argument("--alm-port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    alm = AlmManager(find_alm_dir(args.alm_dir), args.alm_port)
    atexit.register(lambda: alm.proc and alm.proc.poll() is None and alm.proc.terminate())

    Handler.alm = alm
    Handler.allowed_origins = {f"http://localhost:{args.port}", f"http://127.0.0.1:{args.port}"}
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", args.port), partial(Handler, directory=str(HERE)))
    except OSError as e:
        raise SystemExit(f"포트 {args.port} 를 열 수 없습니다 ({e}). 이미 웹 데스크톱이 실행 중이면 그 창을 쓰세요.")

    url = f"http://localhost:{args.port}/"
    print(f"Web Desktop: {url}  (Ctrl+C 또는 창 닫기로 종료)")
    print(f"ECU ALM 폴더: {alm.alm_dir or '찾지 못함 - 웹 데스크톱의 ECU ALM 창에서 지정하세요'}")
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
