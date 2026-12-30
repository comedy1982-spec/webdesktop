"""웹 데스크톱 Bridge 의 alm.goto: ECU ALM 이 가리킨 항목을 AllInOneDesign(aod.goto)·AllInOneCode(aic.goto) 로 넘김.
index.html 의 Bridge 코드를 Node 로 돌려 확인합니다 (Node 가 없으면 건너뜀).
python -m unittest discover -s tests
"""
from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")

HARNESS = r"""
const src = require('fs').readFileSync(process.argv[1], 'utf8');
const a = src.indexOf('const BRIDGE_ID'), b = src.indexOf('addEventListener("message"', a);
const sent = [], wm = [];
const WM = { wins: new Map([[1, { pid: 1, app: 'aod' }], [2, { pid: 2, app: 'aic' }], [3, { pid: 3, app: 'alm' }], [4, { pid: 4, app: 'dfmea' }]]),
             focus(pid) { wm.push(['focus', pid]); }, open(app) { wm.push(['open', app]); return 9; } };
const code = src.slice(a, b) + `
for (const [pid, kind] of [[1, 'aod'], [2, 'aic'], [3, 'alm'], [4, 'dfmea']]) Bridge.frames.set(pid, { pid, kind, frame: { contentWindow: { postMessage: m => sent.push([kind, m]) } }, origin: 'x', ready: true });
const alm = Bridge.frames.get(3);
for (const m of JSON.parse(process.argv[2])) Bridge.handle(alm, m);
`;
new Function('WM', 'sent', code)(WM, sent);
process.stdout.write(JSON.stringify(process.argv[3] === 'wm' ? wm : sent));
"""


@unittest.skipUnless(NODE, "node 가 없음")
class BridgeGotoTest(unittest.TestCase):
    def run_bridge(self, msgs, what="sent"):
        out = subprocess.run([NODE, "-e", HARNESS, str(HERE / "index.html"), json.dumps(msgs), what], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_goto_reaches_the_right_app_with_known_fields_only(self):
        sent = self.run_bridge([
            {"wd": 1, "type": "alm.goto", "tool": "aod", "target": {"project": "BLDC", "kind": "HWPART", "id": "HWPART-1", "view": "pcb",
                                                                    "ref": "U1", "nets": ["PWM_UH", "<b>", 3], "evil": "x"}},
            {"wd": 1, "type": "alm.goto", "tool": "aic", "target": {"project": "BLDC", "id": "SWE3-0001", "view": "test", "ref": "U1"}},
        ])
        self.assertEqual(sent, [
            ["aod", {"wd": 1, "type": "aod.goto", "target": {"project": "BLDC", "kind": "HWPART", "id": "HWPART-1", "view": "pcb", "ref": "U1", "nets": ["PWM_UH"]}}],
            ["aic", {"wd": 1, "type": "aic.goto", "target": {"project": "BLDC", "id": "SWE3-0001", "view": "test"}}],
        ])

    def test_goto_drops_bad_tools_projects_and_empty_targets(self):
        sent = self.run_bridge([
            {"wd": 1, "type": "alm.goto", "tool": "alm", "target": {"id": "X-1"}},
            {"wd": 1, "type": "alm.goto", "tool": "aod", "target": {"project": "../x", "id": "X-1"}},
            {"wd": 1, "type": "alm.goto", "tool": "aod", "target": {"project": "BLDC", "view": "pcb"}},
            {"wd": 1, "type": "alm.goto", "tool": "aic", "target": ["id"]},
        ])
        self.assertEqual(sent, [])

    def test_older_messages_still_work(self):
        sent = self.run_bridge([{"wd": 1, "type": "alm.show-in-design", "alm_id": "HWE2-001"}])
        self.assertEqual(sent, [["aod", {"wd": 1, "type": "aod.select", "alm_id": "HWE2-001"}]])

    def test_a_dfmea_row_opens_in_the_workbench(self):
        sent = self.run_bridge([{"wd": 1, "type": "alm.dfmea", "project": "DADU", "id": "DFMEA-OPU-017", "evil": "x"},
                                {"wd": 1, "type": "alm.dfmea", "project": "../x", "id": "DFMEA-OPU-017"}, {"wd": 1, "type": "alm.dfmea", "project": "DADU", "id": "<b>"}])
        self.assertEqual(sent, [["dfmea", {"wd": 1, "type": "dfmea.goto", "project": "DADU", "id": "DFMEA-OPU-017", "sub": "chain"}]])

    def test_a_hand_off_of_the_roll_out_opens_the_tool_window(self):
        """ECU ALM 전개 지휘의 '도구 인계': 정해진 도구의 창만 열고(열려 있으면 앞으로), 그 밖의 앱이나 데이터는 받지 않음."""
        sent = self.run_bridge([{"wd": 1, "type": "alm.app", "app": "diag", "url": "http://x", "project": "DADU"}, {"wd": 1, "type": "alm.app", "app": "aod"},
                                {"wd": 1, "type": "alm.app", "app": "terminal"}, {"wd": 1, "type": "alm.app", "app": "aiset"}, {"wd": 1, "type": "alm.app", "app": "alm"},
                                {"wd": 1, "type": "alm.app", "app": ["diag"]}, {"wd": 1, "type": "alm.app"}, {"wd": 1, "type": "alm.app", "app": "__proto__"}], "wm")
        self.assertEqual(sent, [["open", "diag"], ["focus", 1]])
        src = (HERE / "index.html").read_text(encoding="utf-8")
        apps = src[src.index("const ALM_APPS"):].split("]", 1)[0]
        for app in ("aod", "diag", "aic", "utit", "tas", "misra", "safety", "dfmea"):      # ECU ALM 의 할 일 목록이 여는 도구는 모두 앱으로 있음
            self.assertIn(f'"{app}"', apps)
            self.assertRegex(src, rf"\n  {app}: \{{")

if __name__ == "__main__":
    unittest.main()
