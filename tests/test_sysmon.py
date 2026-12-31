"""PC 상태 위젯 (index.html 9-4 의 WIDGETS.system, 런처의 GET /api/system/usage).
- 런처: /proc/stat · /proc/meminfo · vm_stat 읽기, Windows 구조체 크기, CPU 사용률은 앞에 잰 때부터의 비율,
  웹 데스크톱 화면에서 온 요청만 받음
- Windows: 실제 Windows 의 함수가 채워 주는 모양 그대로의 가짜 kernel32 · ntdll · iphlpapi 로 (한글 프로그램 이름 포함)
- 툴마다 쓰는 메모리: 툴 서버와 그 아래, 따로 켜 둔 서버, 웹 데스크톱 자신, 브라우저 전체는 따로
- 화면(Playwright · Chromium 이 있을 때만): 숫자 · 막대 · 선, 75% · 90% 에서 색, 읽지 못할 때의 안내와 다시 읽기
python -m unittest discover -s tests
"""
from __future__ import annotations

import ctypes
import http.client
import json
import os
import socket
import struct
import subprocess
import sys
import time
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_widgets as W  # noqa: E402

launcher = W.launcher
GB, MB = 1024 ** 3, 1024 ** 2


def spi_bytes(rows):
    """SYSTEM_PROCESS_INFORMATION (64비트) 을 Windows 처럼: 항목마다 스레드 정보가 딸려 길이가 다르고, 이름은 같은 버퍼 안의 UTF-16.
    rows: (pid, ppid, 이름, 시작한 때, 나눠 쓰지 않는 몫, 작업 집합)"""
    buf = ctypes.create_string_buffer(64 * 1024)
    base, at = ctypes.addressof(buf), 0
    for i, (pid, ppid, name, start, own, ws) in enumerate(rows):
        nm, body = name.encode("utf-16-le"), 256 + 80 * (i % 3 + 1)
        size = (body + len(nm) + 2 + 7) // 8 * 8
        struct.pack_into("<IIqIIQqqq", buf, at, 0 if i == len(rows) - 1 else size, 3, own, 0, 0, 0, start, 0, 0)
        struct.pack_into("<HHxxxxQ", buf, at + 56, len(nm), len(nm) + 2, base + at + body if nm else 0)
        struct.pack_into("<ixxxxQQ", buf, at + 72, 8, pid, ppid)
        struct.pack_into("<QQ", buf, at + 136, ws * 2, ws)          # PeakWorkingSetSize, WorkingSetSize
        buf[at + body:at + body + len(nm)] = nm
        at += size
    return buf, at


def tcp_bytes(rows):
    """MIB_TCPTABLE_OWNER_PID. rows: (상태, 이쪽 포트, 저쪽 포트, pid)"""
    lo, port = socket.inet_aton("127.0.0.1"), lambda n: struct.pack(">H", n) + b"\0\0"      # noqa: E731
    return struct.pack("<I", len(rows)) + b"".join(struct.pack("<I", st) + lo + port(a) + lo + port(b) + struct.pack("<I", pid) for st, a, b, pid in rows)


class FakeWindows:
    """ctypes.windll 대신: launcher 가 부르는 함수 다섯 개가 실제처럼 답함."""

    def __init__(self, procs, tcp=(), cpu_ok=True, room=0):
        self.procs, self.tcp, self.cpu_ok, self.room, self.calls = procs, list(tcp), cpu_ok, room, 0
        self.kernel32 = self.ntdll = self.iphlpapi = self
        self.t = 0

    def GetLastError(self):
        return 5

    def GetSystemTimes(self, idle, kernel, user):
        if not self.cpu_ok:
            return 0
        self.t += 1                                            # 한 번 잴 때마다: 쉼 +7억, 커널(쉼 포함) +8억, 사용자 +2억 → 30%
        for ref, step in ((idle, 7), (kernel, 8), (user, 2)):
            v = (self.t + 50) * step * 10 ** 8                  # 32비트를 넘는 값
            ref._obj.lo, ref._obj.hi = v & 0xFFFFFFFF, v >> 32
        return 1

    def GlobalMemoryStatusEx(self, ref):
        ref._obj.ullTotalPhys, ref._obj.ullAvailPhys = 16 * GB, 7 * GB
        return 1

    def NtQuerySystemInformation(self, kind, buf, size, need):
        assert kind == 5
        self.calls += 1
        src, n = spi_bytes(self.procs)
        if size < max(n, self.room):
            need._obj.value = max(n, self.room)
            return -1073741820                                  # 0xC0000004 을 ctypes 가 부호 있는 수로 준 것
        struct_move(buf, src, n)
        return 0

    def GetExtendedTcpTable(self, buf, need, order, family, kind, _):
        assert (family, kind) == (2, 5)
        raw = tcp_bytes(self.tcp)
        if need._obj.value < len(raw):
            need._obj.value = len(raw)
            return 122
        ctypes.memmove(buf, raw, len(raw))
        return 0


def struct_move(buf, src, n):
    """이름의 주소가 새 버퍼 안을 가리키게 옮김 (커널이 받은 버퍼에 바로 채우는 것처럼)."""
    ctypes.memmove(buf, src, n)
    a, b, at = ctypes.addressof(src), ctypes.addressof(buf), 0
    while True:
        p, = struct.unpack_from("<Q", buf, at + 64)
        if p:
            struct.pack_into("<Q", buf, at + 64, p - a + b)
        step, = struct.unpack_from("<I", buf, at)
        if not step:
            return
        at += step


# 한글 Windows 11 PC 의 모습: 탐색기에서 연 실행 창 → 런처 → 툴 서버들, 런처가 띄운 Edge, 지난번 런처가 남긴 ECU ALM
ME, T0 = 9000, 134431493930000000
PC = [(0, 0, "", 0, 8192, 8192), (4, 0, "System", T0 - 9, 40960, 151552), (4312, 4300, "explorer.exe", T0, 90 * MB, 210 * MB),
      (8996, 4312, "cmd.exe", T0 + 1, 1 * MB, 5 * MB), (ME, 8996, "python.exe", T0 + 2, 47 * MB, 60 * MB),
      (9100, ME, "python.exe", T0 + 3, 1 * MB, 6 * MB), (9104, 9100, "python.exe", T0 + 4, 95 * MB, 120 * MB),        # UT/IT: .venv 의 python.exe 가 진짜 Python 을 띄움
      (9110, 9104, "gcc.exe", T0 + 5, 20 * MB, 30 * MB),                                                                # 그 시험이 띄운 컴파일러
      (9200, ME, "msedge.exe", T0 + 6, 300 * MB, 420 * MB), (9210, 9200, "msedge.exe", T0 + 7, 900 * MB, 990 * MB),     # 브라우저가 꺼져 있었으면 런처 아래에 뜸
      (9220, 9200, "msedge.exe", T0 + 7, 50 * MB, 90 * MB),
      (7000, 1234, "python.exe", T0 - 5, 318 * MB, 350 * MB),                                                           # 지난번 런처가 남긴 ECU ALM (부모는 이미 끝남)
      (7100, 4312, "한글 문서 도구.exe", T0 + 8, 700 * MB, 800 * MB),
      (6000, 9104, "SearchHost.exe", T0 - 7, 500 * MB, 600 * MB)]                                                       # 부모 번호가 다시 쓰임: 부모보다 먼저 시작
TCP = [(2, 8765, 0, 7000), (2, 5000, 0, 7100), (2, 8000, 0, ME), (5, 51515, 8000, 9220), (5, 8000, 51515, ME), (5, 51516, 443, 9220)]


def tools(*rows, browser=None, missing=()):
    """/api/system/usage 의 tools"""
    return {"total": sum(m for _, m in rows) * MB, "list": [{"name": n, "mem": m * MB, "procs": 1} for n, m in rows], "missing": list(missing), "browser": browser}


def proc(pid):
    return types.SimpleNamespace(pid=pid, poll=lambda: None)


class CodeTest(unittest.TestCase):
    def test_reads_what_the_os_says(self):
        stat = "cpu  100 0 50 800 40 5 5 0 0 0\ncpu0 50 0 25 400 20 2 3 0 0 0\nintr 1\n"
        self.assertEqual(launcher.parse_proc_stat(stat), (840.0, 1000.0))                      # 쉰 시간 = idle + iowait
        self.assertEqual(launcher.parse_meminfo("MemTotal:       16000000 kB\nMemFree:         1000000 kB\nMemAvailable:    6000000 kB\nBuffers: 5 kB\n"),
                         (16000000 * 1024, 6000000 * 1024))
        self.assertEqual(launcher.parse_meminfo("MemTotal: 1000 kB\nMemFree: 100 kB\nBuffers: 50 kB\nCached: 250 kB\n"), (1024000, 409600))   # 옛 커널
        vm = ("Mach Virtual Memory Statistics: (page size of 16384 bytes)\nPages free:                               10.\n"
              "Pages active:                            500.\nPages inactive:                           20.\nPages speculative:                         5.\n"
              '"Translation faults":                    123.\n')
        self.assertEqual(launcher.parse_vm_stat(vm), 35 * 16384)

    def test_windows_structs_have_the_size_windows_expects(self):
        self.assertEqual((ctypes.sizeof(launcher.FILETIME), ctypes.sizeof(launcher.MEMORYSTATUSEX)), (8, 64))
        self.assertEqual(launcher.MEMORYSTATUSEX.ullTotalPhys.offset, 8)
        self.assertEqual(launcher.MEMORYSTATUSEX.ullAvailPhys.offset, 16)

    def test_cpu_is_the_share_since_last_asked(self):
        p = mock.patch.dict(launcher.SYS_WHY, clear=True); p.start(); self.addCleanup(p.stop)
        m = launcher.SysMon()
        now = [100.0]
        slept = []
        m.clock = lambda: now[0]
        m.sleep = slept.append
        reads = iter([(800.0, 1000.0), (810.0, 1100.0), (1010.0, 1300.0), (5000.0, 9000.0), (5050.0, 9100.0), None])
        with mock.patch.object(launcher, "cpu_times", lambda: next(reads)), mock.patch.object(launcher, "mem_info", lambda: (16 * GB, 4 * GB)):
            first = m.usage()                                   # 처음: 잠깐 쉬고 두 번 재서 바로 답함
            self.assertEqual((first["cpu"], slept), (90.0, [m.FIRST]))
            self.assertEqual(first["mem"], {"total": 16 * GB, "used": 12 * GB, "percent": 75.0})
            self.assertTrue(first["ok"] and first["cores"] >= 1)
            now[0] += 0.1
            self.assertEqual(m.usage()["cpu"], 90.0)            # 바로 또 물으면 앞의 답 (다시 재지 않음)
            now[0] += 2
            self.assertEqual(m.usage()["cpu"], 0.0)             # 지난 2초 동안은 다 쉼
            now[0] += 60
            self.assertEqual(m.usage()["cpu"], 50.0)            # 오래 묻지 않았으면 그동안의 평균이 아니라 새로 잼
            self.assertEqual(len(slept), 2)
            now[0] += 2
            self.assertEqual(m.usage()["cpu"], None)            # 읽지 못하면 값 없이 (메모리는 그대로)
        with mock.patch.object(launcher, "cpu_times", lambda: None), mock.patch.object(launcher, "mem_info", lambda: None):
            now[0] += 2
            self.assertEqual(m.usage(), {"ok": False, "cpu": None, "cores": m.usage()["cores"], "mem": None, "why": {"cpu": "", "mem": ""}})

    def test_widget_draws_text_as_text(self):
        a = W.HTML.index("  system: { name: \"PC 상태\""); part = W.HTML[a:W.HTML.index("var Widgets = {", a)]
        self.assertNotIn("innerHTML", part)
        self.assertIn('"X-Web-Desktop": "1"', part)


class WindowsTest(unittest.TestCase):
    def pc(self, **kw):
        win = FakeWindows(kw.pop("procs", PC), kw.pop("tcp", TCP), **kw)
        for p in (mock.patch.object(launcher, "IS_WIN", True), mock.patch.object(ctypes, "windll", win, create=True),
                  mock.patch.object(launcher.os, "getpid", lambda: ME), mock.patch.dict(launcher.SYS_WHY, clear=True), mock.patch.dict(launcher._SPI, {"buf": None})):
            p.start(); self.addCleanup(p.stop)
        return win

    def managers(self, **more):
        asked = self.asked = []
        def tool(name, port, yes, **kw):
            return types.SimpleNamespace(port=port, proc=None, running_app=lambda: asked.append(name) or yes, **kw)
        utit = tool("utit", 5050, True); utit.proc = proc(9100)
        alm = types.SimpleNamespace(port=8765, proc=None, running_alm=lambda: asked.append("alm") or {"app": "ecu-alm"})
        return {"alm": alm, "utit": utit, "tas": tool("tas", 5000, False), "dfmea": tool("dfmea", 8790, True), "misra": None, **more}

    def test_cpu_is_read_on_windows(self):
        """Windows 에서 CPU 가 늘 '읽을 수 없음' 이던 것: 함수 안의 import ctypes.util 이 ctypes 를 지역 이름으로 만들어 그 앞줄에서 멈췄음."""
        self.pc()
        self.assertEqual(launcher.cpu_times(), (51 * 7e8, 51 * 10e8))
        m = launcher.SysMon(); m.sleep = lambda s: None
        j = m.usage()
        self.assertEqual((j["cpu"], j["mem"]["percent"], "why" in j), (30.0, 56.2, False))
        self.assertNotIn("ctypes", launcher.cpu_times.__code__.co_varnames)

    def test_says_why_cpu_failed(self):
        self.pc(cpu_ok=False)
        m = launcher.SysMon(); m.sleep = lambda s: None
        j = m.usage()
        self.assertEqual((j["cpu"], j["why"]), (None, {"cpu": "OSError: GetSystemTimes 오류 5"}))

    def test_process_list(self):
        win = self.pc(room=(1 << 20) + 5)                       # 처음 버퍼(1MB)보다 길면 늘려서 다시
        got = launcher.windows_procs()
        self.assertEqual(win.calls, 2)
        self.assertEqual(sorted(got), sorted(p[0] for p in PC))
        p = got[7100]
        self.assertEqual((p.name, p.ppid, p.start, p.mem), ("한글 문서 도구.exe", 4312, T0 + 8, 700 * MB))
        self.pc(procs=[(*p[:4], 0, p[5]) for p in PC])           # 나눠 쓰지 않는 몫을 주지 않으면 작업 집합
        self.assertEqual(launcher.windows_procs()[ME].mem, 60 * MB)
        self.assertEqual(launcher.windows_tcp(), TCP)

    def test_memory_of_each_tool(self):
        self.pc()
        t = launcher.ToolMem()
        now = [0.0]; t.clock = lambda: now[0]
        ms = self.managers()
        j = t.read(ms, 51515, 8000)
        self.assertEqual([(r["name"], r["mem"] // MB, r["procs"]) for r in j["list"]],
                         [("ECU ALM", 318, 1), ("UT/IT Studio", 116, 3), ("웹 데스크톱", 47, 1)])
        self.assertEqual((j["total"] // MB, j["missing"]), (481, []))
        self.assertEqual(j["browser"], {"name": "Edge", "mem": 1250 * MB})     # 따로. 합계에도, 그것을 띄운 웹 데스크톱에도 들어가지 않음
        self.assertEqual(sorted(self.asked), ["alm", "tas"])                    # 포트의 주인이 정말 그 툴인지: 5000 번은 다른 프로그램
        now[0] += 2
        self.assertIsNone(t.read(ms)["browser"])                                # 어느 브라우저인지 모르면 없음
        self.assertEqual(sorted(self.asked), ["alm", "tas"])                    # 같은 프로세스에는 다시 묻지 않음
        now[0] += 61; t.read(ms)
        self.assertEqual(sorted(self.asked), ["alm", "tas", "tas"])

    def test_counts_once_for_many_widgets(self):
        win = self.pc()
        t = launcher.ToolMem(); t.clock = lambda: 5.0
        for _ in range(4):
            t.read(self.managers(), 51515, 8000)
        self.assertEqual(win.calls, 1)

    def test_when_windows_refuses(self):
        win = self.pc()
        win.GetExtendedTcpTable = lambda *a: 87                  # 연결 목록만 못 읽음: 이 런처가 켠 것은 세고, 나머지는 못 쟀다고 함
        j = launcher.ToolMem().read(self.managers(), 51515, 8000)
        self.assertEqual(([r["name"] for r in j["list"]], j["missing"], j["browser"]), (["UT/IT Studio", "웹 데스크톱"], ["따로 켜 둔 툴"], None))
        win.NtQuerySystemInformation = lambda *a: -1073741790    # 0xC0000022 (거부)
        self.assertIsNone(launcher.ToolMem().read(self.managers()))
        self.assertEqual(launcher.SYS_WHY["tools"], "OSError: NtQuerySystemInformation 오류 0xC0000022")


class ToolMemTest(unittest.TestCase):
    def test_ps_of_macos(self):
        got = launcher.parse_ps("  501     1  20480 /Applications/Google Chrome.app/Contents/MacOS/Google Chrome\n  7   501   1024 python3\nbad line\n")
        self.assertEqual((got[501].browser(), got[501].mem, got[7].ppid, got[7].browser()), ("Chrome", 20 * MB, 501, ""))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux 에서만")
    def test_real_processes(self):
        """정말 띄운 서버와 그 아래 것이 쓰는 메모리."""
        kid = "x = bytearray(30 << 20); import time; time.sleep(30)"
        p = subprocess.Popen([sys.executable, "-c", f"x = bytearray(60 << 20); import subprocess, sys; q = subprocess.Popen([sys.executable, '-c', {kid!r}]); print(1, flush=True); q.wait()"], stdout=subprocess.PIPE)
        self.addCleanup(lambda: (p.wait(), p.stdout.close()))
        p.stdout.readline()
        out = types.SimpleNamespace(port=1, proc=None, port_open=lambda: True)
        until = time.time() + 10
        while True:
            j = launcher.ToolMem().read({"dfmea": types.SimpleNamespace(port=1, proc=p), "meet": out})
            row = next(r for r in j["list"] if r["name"] == "SW DFMEA")
            if (row["procs"] == 2 and row["mem"] >= 90 * MB) or time.time() > until:
                break
            time.sleep(0.1)
        kids = [k for k, q in launcher.all_procs().items() if q.ppid == p.pid]
        for k in kids:
            os.kill(k, 9)
        self.assertEqual(row["procs"], 2)
        self.assertTrue(90 * MB <= row["mem"] <= 160 * MB, row)
        self.assertEqual(j["missing"], ["회의"])                 # 켜져 있지만 이 런처가 켜지 않아 재지 못한 것은 이름을 알림
        self.assertEqual(j["total"], sum(r["mem"] for r in j["list"]))


class LauncherTest(W.Servers):
    def get(self, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", "/api/system/usage", headers={"Host": f"localhost:{self.port}", **headers})
        r = c.getresponse()
        data = json.loads(r.read())
        c.close()
        return r.status, data

    def test_only_the_desktop_page_may_ask(self):
        code, j = self.get(**{"X-Web-Desktop": "1"})
        self.assertEqual(code, 200)
        self.assertEqual(sorted(j), ["cores", "cpu", "mem", "ok", "tools"])
        if sys.platform.startswith("linux"):                    # 이 PC의 실제 값
            self.assertTrue(j["ok"] and 0 <= j["cpu"] <= 100 and 0 < j["mem"]["used"] <= j["mem"]["total"])
            self.assertEqual([r["name"] for r in j["tools"]["list"]][-1:], ["웹 데스크톱"])
        self.assertEqual(self.get()[0], 403)                                                         # 화면의 헤더 없이
        self.assertEqual(self.get(**{"X-Web-Desktop": "1", "Origin": "https://evil.example"})[0], 403)   # 다른 사이트
        self.assertEqual(self.get(**{"X-Web-Desktop": "1", "Host": "evil.example"})[0], 403)             # DNS 리바인딩


@unittest.skipUnless(W.sync_playwright, "playwright 가 없음")
class ScreenTest(W.Servers):
    page, open, types, add = W.ScreenTest.page, W.ScreenTest.open, W.ScreenTest.types, W.ScreenTest.add

    @classmethod
    def setUpClass(cls):
        try:
            cls.pw = W.sync_playwright().start()
            cls.browser = cls.pw.chromium.launch()
        except Exception as e:                                        # pragma: no cover - no browser downloaded
            raise unittest.SkipTest(f"chromium 을 띄울 수 없음: {e}")
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.browser.close(); cls.pw.stop()

    def serve(self, pg, answers):
        """/api/system/usage 를 정해 둔 답으로. 돌려준 함수를 부르면 다음 답으로 넘어감 (위젯은 2초마다 읽으므로, 바쁜 PC 에서도 보기 전에 넘어가지 않게).
        답이 숫자면 그 상태 코드."""
        at = [0]
        def handle(route):
            a = answers[at[0]]
            route.fulfill(status=a, json={"error": "x"}) if isinstance(a, int) else route.fulfill(json=a)
        def go():
            at[0] += 1
        pg.route("**/api/system/usage", handle)
        return go

    def test_numbers_bars_and_line(self):
        pg = self.page()
        one = lambda cpu, used: {"ok": True, "cpu": cpu, "cores": 8, "mem": {"total": 16 * GB, "used": int(used * GB), "percent": round(used * 100 / 16, 1)},   # noqa: E731
                                  "tools": tools(("ECU ALM", 318), ("UT/IT Studio", 96), ("웹 데스크톱", 47), browser={"name": "Edge", "mem": int(1.9 * GB)})}
        go = self.serve(pg, [one(23.4, 9.8), one(80.0, 9.8), one(93.6, 14.6)])
        self.add(pg, "system")
        sy = ".widget[data-type=system] "
        pg.wait_for_selector(sy + ".sy")
        text = lambda: pg.inner_text(sy + ".wb").split()          # noqa: E731
        self.assertEqual(text(), "CPU 8코어 23% 툴 메모리 툴 서버 2개 461 MB PC 전체 9.8 / 16.0 GB 61% ECU ALM 318 MB UT/IT Studio 96 MB 웹 데스크톱 47 MB Edge 전체 1.9 GB".split()
                         + "툴 화면은 이 안에 있어 툴별로 나눌 수 없음. 다른 탭도 들어 있어 합계에서 뺌".split())
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.widget[data-type=system] .two span')].map(x => parseFloat(x.style.width).toFixed(1))"), ["2.8", "58.5"])   # PC 메모리에서 툴 · 나머지
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.widget[data-type=system] .sy')].map(x => x.className)"), ["sy", "sy"])
        self.assertEqual(pg.evaluate("(() => { const b = document.querySelector('.widget[data-type=system] .wb'); return b.scrollHeight <= b.clientHeight; })()"), True)   # 스크롤 없이 다 보임
        self.assertIn("지난 2분", pg.inner_text(sy + ".wf"))
        go(); pg.wait_for_function("document.querySelector('.widget[data-type=system] .v').textContent === '80%'", timeout=15000)
        self.assertEqual(pg.evaluate("document.querySelector('.widget[data-type=system] .sy').className"), "sy warn")            # 75% 부터
        go(); pg.wait_for_function("document.querySelector('.widget[data-type=system] .v').textContent === '94%'", timeout=15000)
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.widget[data-type=system] .sy')].map(x => x.className)"), ["sy high", "sy"])   # 90% 부터
        self.assertEqual(pg.evaluate("document.querySelector('.widget[data-type=system] .syp').className"), "syp high")            # PC 전체 메모리도
        self.assertEqual(pg.get_attribute(sy + ".bar", "aria-valuenow"), "94")
        pts = pg.evaluate("document.querySelector('.widget[data-type=system] .syg .c').getAttribute('points').split(' ')")
        self.assertGreaterEqual(len(pts), 3)                                                    # 읽을 때마다 선이 한 칸 늘고, 가장 새 값이 오른쪽 끝
        self.assertEqual(pts[-1], "236.0,4.3")
        # 빼면 더 읽지 않음
        n = pg.evaluate("window.__n = 0, performance.getEntriesByType('resource').filter(e => e.name.includes('/api/system/usage')).length")
        pg.hover(sy.strip()); pg.click(sy + "[aria-label='위젯 빼기']"); pg.wait_for_timeout(4500)
        self.assertLessEqual(pg.evaluate("performance.getEntriesByType('resource').filter(e => e.name.includes('/api/system/usage')).length") - n, 1)

    def test_says_why_when_it_cannot_read(self):
        pg = self.page()
        go = self.serve(pg, [404, {"ok": False, "cpu": None, "cores": 0, "mem": None}, {"ok": True, "cpu": None, "cores": 4, "mem": {"total": 8 * GB, "used": 2 * GB, "percent": 25.0},
                         "tools": tools(("웹 데스크톱", 47), missing=["회의"]), "why": {"cpu": "OSError: GetSystemTimes 오류 5"}}])
        self.add(pg, "system")
        sy = ".widget[data-type=system] "
        pg.wait_for_selector(sy + ".say button")
        self.assertIn("런처가 예전 것입니다", pg.inner_text(sy + ".say"))
        go(); pg.click(sy + ".say button")
        pg.wait_for_function("document.querySelector('.widget[data-type=system] .say')?.textContent.includes('읽을 수 없습니다')")
        go(); pg.click(sy + ".say button")                                              # 다시 읽기 → CPU 만 못 읽는 PC
        pg.wait_for_selector(sy + ".sy")
        self.assertEqual(pg.inner_text(sy + ".wb").split(), "CPU 읽을 수 없음 – 툴 메모리 켜진 툴 서버 없음 47 MB PC 전체 2.0 / 8.0 GB 25% 웹 데스크톱 47 MB".split()
                         + "CPU를 읽지 못함: OSError: GetSystemTimes 오류 5 브라우저 안에서 도는 툴 화면은 재지 못해 빠져 있음 재지 못한 서버: 회의".split())

    def test_old_launcher_still_running(self):
        """받기만 하고 웹 데스크톱을 다시 켜지 않았으면 런처는 예전 것: 다시 켜라고 함."""
        pg = self.page()
        self.serve(pg, [{"ok": True, "cpu": None, "cores": 4, "mem": {"total": 8 * GB, "used": 2 * GB, "percent": 25.0}}])
        self.add(pg, "system")
        pg.wait_for_selector(".widget[data-type=system] .syb")
        self.assertIn("웹 데스크톱을 껐다가 다시 켜세요", pg.inner_text(".widget[data-type=system] .syb"))

    def test_many_tools_fold_and_unfold(self):
        pg = self.page()
        names = ["ECU ALM", "TestAutoStudio", "UT/IT Studio", "회의", "SW DFMEA", "웹 데스크톱", "GitStudio", "MISRA C 검사"]
        self.serve(pg, [{"ok": True, "cpu": 5.0, "cores": 4, "mem": {"total": 16 * GB, "used": 8 * GB, "percent": 50.0},
                         "tools": tools(*[(n, 1300 - 100 * i) for i, n in enumerate(names)], browser={"name": "Edge", "mem": 2 * GB})}])
        self.add(pg, "system")
        sy = ".widget[data-type=system] "
        pg.wait_for_selector(sy + ".sym")
        rows = lambda: pg.evaluate("[...document.querySelectorAll('.widget[data-type=system] .syl .n')].map(x => x.textContent)")      # noqa: E731
        self.assertEqual((rows(), pg.inner_text(sy + ".sym")), (names[:4], "그 밖 4개 2.9 GB 보기"))
        self.assertTrue(pg.evaluate("(() => { const b = document.querySelector('.widget[data-type=system] .wb'); return b.scrollHeight <= b.clientHeight; })()"))
        pg.click(sy + ".sym")
        self.assertEqual((rows(), pg.inner_text(sy + ".sym")), (names, "줄여 보기"))

    def test_taller_widget_leaves_the_one_below(self):
        """위젯이 길어지기 전에 바로 아래에 다른 위젯을 둔 사람: PC 상태만 한 번 빈자리로 옮기고 나머지는 그대로."""
        pg = self.page()
        self.serve(pg, [{"ok": True, "cpu": 5.0, "cores": 4, "mem": None, "tools": tools(("웹 데스크톱", 47))}])
        put = lambda **k: pg.evaluate("v => localStorage.setItem('webdesktop.widgets', JSON.stringify(v))", k)        # noqa: E731
        got = lambda: pg.evaluate("Widgets.list.map(w => [w.type, w.side, w.x, w.y])")                                 # noqa: E731
        two = [{"id": "a", "type": "system", "side": "r", "x": 16, "y": 64}, {"id": "b", "type": "clock", "side": "r", "x": 16, "y": 280}]
        put(v=1, list=two); self.open(pg)
        self.assertEqual(got()[1], ["clock", "r", 16, 280])
        self.assertNotEqual(got()[0], ["system", "r", 16, 64])
        a, b = W.ScreenTest.rect(self, pg, "system"), W.ScreenTest.rect(self, pg, "clock")
        self.assertTrue(a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (a, b))
        now = got(); self.open(pg); self.assertEqual(got(), now)                                                       # 다음부터는 그 자리
        put(v=1, list=two[:1]); self.open(pg); self.assertEqual(got(), [["system", "r", 16, 64]])                      # 겹치지 않으면 그대로
        put(v=2, list=two); self.open(pg); self.assertEqual(got()[0], ["system", "r", 16, 64])                         # 새로 겹쳐 둔 것은 사람이 한 것

    def test_reads_this_pc_through_the_launcher(self):
        pg = self.page()
        self.add(pg, "system")
        pg.wait_for_selector(".widget[data-type=system] .sy")
        self.assertRegex(pg.inner_text(".widget[data-type=system] .wb"), r"CPU[\s\S]*\d+%[\s\S]*툴 메모리[\s\S]*MB[\s\S]*GB[\s\S]*\d+%[\s\S]*웹 데스크톱\s+\d+ MB")


if __name__ == "__main__":
    unittest.main()
