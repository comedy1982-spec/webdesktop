"""웹 데스크톱 로그인 화면(index.html 의 Auth)과 Bridge 의 로그인 알림을 Node 로 돌려 확인합니다 (Node 가 없으면 건너뜀).
런처의 /api/auth/state 답을 차례로 주고, 모드(로그인 · 잠금 · ECU ALM 켜는 중 …)와 툴 창에 보내는 wd.auth 를 봅니다.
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

AUTH_HARNESS = r"""
const src = require('fs').readFileSync(process.argv[1], 'utf8');
const a = src.indexOf('const Auth = {'), b = src.indexOf('// AllInOneDesign · AllInOneCode 창:', a);
const states = JSON.parse(process.argv[2]), out = [], told = [], started = [];
let i = 0;
const fetch = async (url) => {
  const s = states[i++];
  if (s === 'nolauncher') throw new Error('no launcher');
  return { ok: true, json: async () => s };
};
const el = () => ({ hidden: true, innerHTML: '', querySelector: () => null, setAttribute() {}, classList: { add() {}, remove() {}, contains: () => false }, contains: () => false });
const document = { getElementById: el, addEventListener() {} };
const Bridge = { auth: u => told.push(u) };
const Launcher = { post: p => { started.push(p); return Promise.resolve({}); } };
const code = src.slice(a, b) + `
Auth.paint = () => {};
(async () => {
  for (let k = 0; k < states.length; k++) { await Auth.refresh(); out.push([Auth.mode, Auth.user && Auth.user.username]); }
  process.stdout.write(JSON.stringify({ out, told, started }));
})();
`;
new Function('document', 'fetch', 'Bridge', 'Launcher', 'setTimeout', 'clearTimeout', 'location', code)
  (document, fetch, Bridge, Launcher, () => 0, () => {}, { protocol: 'http:' });
"""

BRIDGE_HARNESS = r"""
const src = require('fs').readFileSync(process.argv[1], 'utf8');
const a = src.indexOf('const BRIDGE_ID'), b = src.indexOf('addEventListener("message"', a);
const sent = [], asked = [];
const WM = { wins: new Map(), focus() {}, open() { return 9; } };
const Auth = { pub: () => ({ username: 'pm', name: '박PM', role: 'admin', role_label: '관리자' }), refresh: () => asked.push('refresh') };
const store = { get: (k, d) => d, set() {} };
const code = src.slice(a, b) + `
const mk = (pid, kind, ready) => ({ pid, kind, ready, origin: 'o' + pid, frame: { contentWindow: { postMessage: (m, o) => sent.push([kind, m, o]) } } });
Bridge.frames.set(1, mk(1, 'alm', true)); Bridge.frames.set(2, mk(2, 'aod', true)); Bridge.frames.set(3, mk(3, 'aic', false));
Bridge.aiReady = false;
(async () => {
  await Bridge.hello(Bridge.frames.get(3));
  Bridge.auth(null);
  Bridge.handle(Bridge.frames.get(1), { wd: 1, type: 'alm.auth' });
  Bridge.handle(Bridge.frames.get(2), { wd: 1, type: 'alm.auth' });     // AllInOne 창은 로그인을 바꾸라고 할 수 없음
  process.stdout.write(JSON.stringify({ sent, asked }));
})();
`;
new Function('WM', 'Auth', 'store', 'document', code)(WM, Auth, store, { getElementById: () => null, documentElement: { dataset: {} } });
"""


@unittest.skipUnless(NODE, "node 가 없음")
class DesktopSignInTest(unittest.TestCase):
    def run_auth(self, states):
        r = subprocess.run([NODE, "-e", AUTH_HARNESS, str(HERE / "index.html"), json.dumps(states)], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    PM = {"username": "pm", "name": "박PM", "role": "admin", "role_label": "관리자", "must_change": False}

    def test_lock_until_signed_in_then_follow_changes(self):
        on = {"available": True, "enabled": True, "setup": False}
        r = self.run_auth([
            {**on, "user": None},                               # 잠금 화면
            {**on, "user": self.PM},                            # 로그인 → 툴 창에 알림
            {**on, "user": self.PM},                            # 같은 사람: 알리지 않음
            {"available": False, "alm": "stopped", "alm_dir": True, "user": None},   # 로그인한 뒤 ECU ALM 이 꺼짐: 그대로
            {**on, "user": None},                               # 다른 곳에서 로그아웃 → 잠금, 툴 창에 null
            {**on, "user": {**self.PM, "username": "kim", "must_change": True}},     # 임시 비밀번호: 바꾸기 화면
        ])
        self.assertEqual(r["out"], [["out", None], ["in", "pm"], ["in", "pm"], ["in", "pm"], ["out", None], ["pw", "kim"]])
        self.assertEqual([u and u["username"] for u in r["told"]], ["pm", None, "kim"])
        self.assertEqual(r["started"], [])

    def test_waits_for_alm_and_starts_it_once(self):
        r = self.run_auth([
            {"available": False, "alm": "stopped", "alm_dir": True, "user": None},
            {"available": False, "alm": "stopped", "alm_dir": True, "user": None},
            {"available": False, "alm": "starting", "alm_dir": True, "user": None},
            {"available": False, "alm": "error", "alm_dir": True, "user": None, "message": "설치 실패"},
        ])
        self.assertEqual([m for m, _ in r["out"]], ["wait", "wait", "wait", "fail"])
        self.assertEqual(r["started"], ["start"])
        self.assertEqual(r["told"], [])

    def test_no_lock_without_launcher_or_with_sign_in_off(self):
        r = self.run_auth(["nolauncher", {"available": True, "enabled": False, "user": None}])
        self.assertEqual([m for m, _ in r["out"]], ["none", "none"])
        self.assertEqual(r["told"], [])

    def test_bridge_tells_windows_and_asks_alm_again(self):
        r = subprocess.run([NODE, "-e", BRIDGE_HARNESS, str(HERE / "index.html")], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        hello = [m for k, m, o in out["sent"] if m["type"] == "hello"]
        self.assertEqual(hello[0]["user"]["username"], "pm")           # 늦게 뜬 창은 hello 에 로그인이 담겨 감
        auth = [(k, m["user"]) for k, m, o in out["sent"] if m["type"] == "wd.auth"]
        self.assertEqual(auth, [("alm", None), ("aod", None)])         # 준비된 창에만 (aic 는 아직 hello 전)
        self.assertEqual(out["asked"], ["refresh"])


if __name__ == "__main__":
    unittest.main()
