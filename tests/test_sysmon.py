"""PC 상태 위젯 (index.html 9-4 의 WIDGETS.system, 런처의 GET /api/system/usage).
- 런처: /proc/stat · /proc/meminfo · vm_stat 읽기, Windows 구조체 크기, CPU 사용률은 앞에 잰 때부터의 비율,
  웹 데스크톱 화면에서 온 요청만 받음
- 화면(Playwright · Chromium 이 있을 때만): 숫자 · 막대 · 선, 75% · 90% 에서 색, 읽지 못할 때의 안내와 다시 읽기
python -m unittest discover -s tests
"""
from __future__ import annotations

import ctypes
import http.client
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_widgets as W  # noqa: E402

launcher = W.launcher
GB = 1024 ** 3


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
            self.assertEqual(m.usage(), {"ok": False, "cpu": None, "cores": m.usage()["cores"], "mem": None})

    def test_widget_draws_text_as_text(self):
        a = W.HTML.index("  system: { name: \"PC 상태\""); part = W.HTML[a:W.HTML.index("var Widgets = {", a)]
        self.assertNotIn("innerHTML", part)
        self.assertIn('"X-Web-Desktop": "1"', part)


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
        self.assertEqual(sorted(j), ["cores", "cpu", "mem", "ok"])
        if sys.platform.startswith("linux"):                    # 이 PC의 실제 값
            self.assertTrue(j["ok"] and 0 <= j["cpu"] <= 100 and 0 < j["mem"]["used"] <= j["mem"]["total"])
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
        """/api/system/usage 를 정해 둔 답으로 (마지막 답은 되풀이). 답이 숫자면 그 상태 코드."""
        left = list(answers)
        def handle(route):
            a = left.pop(0) if len(left) > 1 else left[0]
            route.fulfill(status=a, json={"error": "x"}) if isinstance(a, int) else route.fulfill(json=a)
        pg.route("**/api/system/usage", handle)

    def test_numbers_bars_and_line(self):
        pg = self.page()
        one = lambda cpu, used: {"ok": True, "cpu": cpu, "cores": 8, "mem": {"total": 16 * GB, "used": int(used * GB), "percent": round(used * 100 / 16, 1)}}   # noqa: E731
        self.serve(pg, [one(23.4, 9.8), one(80.0, 9.8), one(93.6, 14.6)])
        self.add(pg, "system")
        sy = ".widget[data-type=system] "
        pg.wait_for_selector(sy + ".sy")
        text = lambda: pg.inner_text(sy + ".wb").split()          # noqa: E731
        self.assertEqual(text(), ["CPU", "8코어", "23%", "메모리", "9.8", "/", "16.0", "GB", "61%"])
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.widget[data-type=system] .sy')].map(x => x.className)"), ["sy", "sy"])
        self.assertEqual(pg.evaluate("(() => { const b = document.querySelector('.widget[data-type=system] .wb'); return b.scrollHeight <= b.clientHeight; })()"), True)   # 스크롤 없이 다 보임
        self.assertIn("지난 2분", pg.inner_text(sy + ".wf"))
        pg.wait_for_function("document.querySelector('.widget[data-type=system] .v').textContent === '80%'", timeout=6000)
        self.assertEqual(pg.evaluate("document.querySelector('.widget[data-type=system] .sy').className"), "sy warn")            # 75% 부터
        pg.wait_for_function("document.querySelector('.widget[data-type=system] .v').textContent === '94%'", timeout=6000)
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.widget[data-type=system] .sy')].map(x => x.className)"), ["sy high", "sy high"])   # 90% 부터
        self.assertEqual(pg.get_attribute(sy + ".bar", "aria-valuenow"), "94")
        pts = pg.evaluate("document.querySelector('.widget[data-type=system] .syg .c').getAttribute('points').split(' ')")
        self.assertEqual(len(pts), 3)                                                    # 읽을 때마다 선이 한 칸 늘고, 가장 새 값이 오른쪽 끝
        self.assertEqual(pts[-1], "236.0,4.3")
        # 빼면 더 읽지 않음
        n = pg.evaluate("window.__n = 0, performance.getEntriesByType('resource').filter(e => e.name.includes('/api/system/usage')).length")
        pg.hover(sy.strip()); pg.click(sy + "[aria-label='위젯 빼기']"); pg.wait_for_timeout(4500)
        self.assertLessEqual(pg.evaluate("performance.getEntriesByType('resource').filter(e => e.name.includes('/api/system/usage')).length") - n, 1)

    def test_says_why_when_it_cannot_read(self):
        pg = self.page()
        self.serve(pg, [404, {"ok": False, "cpu": None, "cores": 0, "mem": None}, {"ok": True, "cpu": None, "cores": 4, "mem": {"total": 8 * GB, "used": 2 * GB, "percent": 25.0}}])
        self.add(pg, "system")
        sy = ".widget[data-type=system] "
        pg.wait_for_selector(sy + ".say button")
        self.assertIn("런처가 예전 것입니다", pg.inner_text(sy + ".say"))
        pg.click(sy + ".say button")
        pg.wait_for_function("document.querySelector('.widget[data-type=system] .say')?.textContent.includes('읽을 수 없습니다')")
        pg.click(sy + ".say button")                                                    # 다시 읽기 → CPU 만 못 읽는 PC
        pg.wait_for_selector(sy + ".sy")
        self.assertEqual(pg.inner_text(sy + ".wb").split(), ["CPU", "읽을", "수", "없음", "–", "메모리", "2.0", "/", "8.0", "GB", "25%"])

    def test_reads_this_pc_through_the_launcher(self):
        pg = self.page()
        self.add(pg, "system")
        pg.wait_for_selector(".widget[data-type=system] .sy")
        self.assertRegex(pg.inner_text(".widget[data-type=system] .wb"), r"CPU[\s\S]*\d+%[\s\S]*메모리[\s\S]*GB[\s\S]*\d+%")


if __name__ == "__main__":
    unittest.main()
