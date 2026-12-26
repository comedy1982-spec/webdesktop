"""AI 비서가 툴 창에 묻고 시키는 길.

- index.html 의 Bridge.ask (wd.ask → wd.answer) 를 Node 로 돌려 확인 (Node 가 없으면 건너뜀)
- 런처의 /dfmea/* · /alm/diag · /alm/item · /alm/diag/import 를 가짜 서버로 확인
"""
from __future__ import annotations

import http.client
import json
import shutil
import subprocess
import sys
import threading
import unittest
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_alm_windows import bridge_source  # noqa: E402
from test_assistant import launcher, serve  # noqa: E402

NODE = shutil.which("node")
SCRIPT = r"""
const vm = require('node:vm'), src = require('node:fs').readFileSync(0, 'utf8');
const wins = new Map(), sent = [], opened = []; let pid = 0;
const frame = p => ({ contentWindow: { postMessage: (m, o) => sent.push([p, m, o]) }, on: {}, addEventListener(t, f) { this.on[t] = f; }, isConnected: true });
const ctx = vm.createContext({ console, setTimeout: (f, ms) => setTimeout(f, ms > 1000 ? 60 : ms), clearTimeout, Math, URL, fetch: async () => ({ ok: false }), location: { origin: 'http://localhost:8000' },
  APPS: { aod: { name: 'AllInOneDesign' }, diag: { name: '진단 임계' }, dfmea: { name: 'SW DFMEA' }, aic: { name: 'AllInOneCode' }, alm: { name: 'ECU ALM' } }, Theme: { get: () => 'dark' }, window: { addEventListener() {} },
  WM: { wins, open(app) { const p = ++pid; wins.set(p, { pid: p, app }); opened.push(app); const f = frame(p); wins.get(p).f = f; ctx.Bridge.attach(p, app, f, 'http://localhost:8000'); return p; }, focus() {}, setTitle() {} } });
vm.runInContext(src + ';globalThis.Bridge = Bridge; globalThis.DiagLink = DiagLink;', ctx);
const B = ctx.Bridge, st = p => B.frames.get(p), wait = ms => new Promise(r => setTimeout(r, ms)), out = {}, no = p => p.then(() => 'ok', e => e.message);
(async () => {
  const a = B.ask('diag', 'state', { x: 1 }); await wait(5);
  out.opened = [...opened]; out.before_ready = sent.filter(x => x[1].type === 'wd.ask').length;
  B.handle(st(1), { wd: 1, type: 'diag.ready', ask: 1 }); await wait(5);
  const q = sent.find(x => x[1].type === 'wd.ask'); out.first = [q[1].op, q[1].args, q[1].approved, q[2]];
  B.ask('aic', 'state').catch(() => {}); await wait(5);
  B.handle(st(2), { wd: 1, type: 'wd.answer', rid: q[1].rid, ok: true, result: 'forged' });           // 다른 창이 대신 답함
  B.handle(st(1), { wd: 1, type: 'wd.answer', rid: 'q99', ok: true, result: 'unasked' });
  B.handle(st(1), { wd: 1, type: 'wd.answer', rid: q[1].rid, ok: true, result: { n: 13 } }); out.answer = await a;
  const e = no(B.ask('diag', 'edit', {}, { approved: 'yes' })); await wait(5); const q2 = sent.filter(x => x[1].type === 'wd.ask').at(-1)[1]; out.approved_only_true = q2.approved;
  B.handle(st(1), { wd: 1, type: 'wd.answer', rid: q2.rid, ok: false, error: '없는 진단' }); out.error = await e;
  out.silent = await no(B.ask('diag', 'edit', {}, { approved: true, timeout: 2000 }));
  const c = no(B.ask('diag', 'state')); await wait(5); wins.delete(1); B.detach(1); out.closed = await c;
  B.handle(st(2), { wd: 1, type: 'aic.ready' }); await wait(5); out.old = await no(B.ask('aic', 'state'));
  out.never_ready = await no(B.ask('aod', 'state'));
  out.left = [B.asks.size, B.waiting.size];
  // 진단 임계 창 ↔ 열린 설계: 고친 값은 그 회로가 온 설계로
  {
    wins.clear(); sent.length = 0; const L = ctx.DiagLink, d = ctx.WM.open('diag'), S = st(d); B.handle(S, { wd: 1, type: 'diag.ready', ask: 1 });
    const keep = { edits: { a: 1 }, custom: [], ctx: {} }, said = t => sent.filter(x => x[1].type === t).map(x => x[1]), push = (n, rev, more) => B.handle(S, { wd: 1, type: 'diag.changed', n, key: 'K', rev, keep, ...more });
    push(1, 'r0'); await L.last; const n0 = opened.length;
    const a = ctx.WM.open('aod'), T = st(a); B.handle(T, { wd: 1, type: 'aod.ready', ask: 1 });
    const reply = (i, result, ok = true, error) => B.handle(T, { wd: 1, type: 'wd.answer', rid: said('wd.ask')[i].rid, ok, result, error });
    push(2, 'r0'); push(3, 'r0'); await wait(5); const one = said('wd.ask').length; reply(0, { saved: true, link: { key: 'K', rev: 'r1', name: 'DADU' } }); await wait(5); reply(1, { saved: true, link: { key: 'K', rev: 'r2', name: 'DADU' } }); await L.last;
    push(4, 'x9'); await wait(5); reply(2, { saved: false, conflict: true, note: '따로 바뀜' }); await L.last;
    push(5, 'r2'); await wait(5); reply(3, null, false, '이 AllInOneDesign 이 모르는 명령입니다: diag_keep'); await L.last;
    B.handle(S, { wd: 1, type: 'diag.pull' }); await wait(5); reply(4, { project: { format: 'aod-diag' }, link: { key: 'K' }, other: 1 }); await wait(5);
    out.link = { closed: said('diag.kept')[0], not_opened: opened.slice(0, n0).filter(x => x === 'aod').length, one, asks: said('wd.ask').map(q => [q.op, q.args.rev, q.approved]), kept: said('diag.kept').slice(1).map(k => [k.n, k.ok, k.conflict, k.why]), take: Object.keys(said('diag.take')[0]) };
  }
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


@unittest.skipUnless(NODE, "Node.js 가 없어 건너뜀")
class ToolBridgeTest(unittest.TestCase):
    def test_ask_and_answer(self):
        r = subprocess.run([NODE, "-e", SCRIPT], input=bridge_source(), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout)
        self.assertEqual((o["opened"], o["before_ready"]), (["diag"], 0))                       # 창을 열고 준비될 때까지 기다림
        self.assertEqual(o["first"], ["state", {"x": 1}, False, "http://localhost:8000"])
        self.assertEqual(o["answer"], {"n": 13})                                                # 다른 창 · 묻지 않은 답은 버림
        self.assertIs(o["approved_only_true"], False)
        self.assertEqual(o["error"], "없는 진단")
        self.assertIn("실행됐을 수도 있으니", o["silent"])
        self.assertIn("창이 닫혀", o["closed"])
        self.assertIn("Update.bat", o["old"])                                                   # 명령을 모르는 예전 버전
        self.assertIn("준비되지 않았습니다", o["never_ready"])
        self.assertEqual(o["left"], [0, 0])
        k = o["link"]
        self.assertFalse(k["closed"]["ok"])                                                     # 설계 창이 닫혀 있으면 열지 않고 이유를 알림
        self.assertIn("설계를 연 뒤", k["closed"]["why"])
        self.assertEqual((k["not_opened"], k["one"]), (1, 1))                                   # (위에서 AI 비서가 연 것 하나뿐) · 한 번에 하나씩 저장
        self.assertEqual(k["asks"], [["diag_keep", "r0", True], ["diag_keep", "r1", True], ["diag_keep", "x9", True], ["diag_keep", "r2", True], ["diag", None, False]])   # 이어서 고친 것은 방금 저장한 rev 로
        self.assertEqual([x[:3] for x in k["kept"]], [[2, True, None], [3, True, None], [4, False, True], [5, False, None]])
        self.assertIn("Update.bat", k["kept"][3][3])
        self.assertEqual(sorted(k["take"]), ["link", "project", "type", "wd"])


class Fake(BaseHTTPRequestHandler):
    seen: list = []

    def log_message(self, *a):
        pass

    def _do(self):
        n = int(self.headers.get("Content-Length") or 0)
        Fake.seen.append((self.command, self.path, {k.lower(): v for k, v in self.headers.items()}, json.loads(self.rfile.read(n) or b"null")))
        code, out = (409, {"error": "그 사이에 바뀜"}) if self.path.startswith("/api/dfmea") else (200, {"ok": True, "user": {"username": "a"}, "enabled": True})
        b = json.dumps(out).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    do_GET = do_POST = _do


class LauncherToolPathsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.up = serve(Fake)
        port = cls.up.server_address[1]
        alm = launcher.AlmManager.__new__(launcher.AlmManager); alm.port = port; alm.port_open = lambda: True
        dfmea = launcher.DfmeaManager(None, port, port); cls.on = True; dfmea.ours = lambda: cls.on
        h = type("H", (launcher.Handler,), {}); h.alm, h.dfmea, h.aod, h.aic = alm, dfmea, launcher.AodSite(None), launcher.AicSite(None)
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(h, directory=str(launcher.HERE)))
        cls.port = cls.srv.server_address[1]
        h.allowed_origins, h.allowed_hosts = {f"http://localhost:{cls.port}"}, {f"localhost:{cls.port}"}
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for s in (cls.srv, cls.up):
            s.shutdown(); s.server_close()

    def setUp(self):
        Fake.seen.clear(); type(self).on = True

    def req(self, method, path, headers=None, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": f"localhost:{self.port}", "Cookie": "ecualm_sid=ok; other=1", "X-Web-Desktop": "1", **({"Content-Type": "application/json"} if body is not None else {}), **(headers or {})}
        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
        r = c.getresponse(); data = r.read(); c.close()
        return r.status, json.loads(data or b"{}")

    def test_dfmea_passes_only_what_the_assistant_uses(self):
        self.assertEqual(self.req("GET", "/dfmea/api/state?project=OPU&x=1")[0], 200)
        m, path, headers, _ = Fake.seen[-1]
        self.assertEqual((m, path, headers.get("cookie"), headers.get("x-swdfmea")), ("GET", "/api/state?project=OPU", "ecualm_sid=ok", "1"))
        self.assertEqual(self.req("POST", "/dfmea/api/dfmea?project=OPU", body={"id": "D-1", "o": 3, "expect_rev": 2}), (409, {"error": "그 사이에 바뀜"}))
        self.assertEqual(Fake.seen[-1][3], {"id": "D-1", "o": 3, "expect_rev": 2})
        Fake.seen.clear()
        for m, p in (("POST", "/dfmea/api/feedback/decide"), ("POST", "/dfmea/api/dfmea/delete"), ("POST", "/dfmea/api/settings"), ("POST", "/dfmea/api/shutdown"), ("GET", "/dfmea/api/apply.zip"), ("GET", "/dfmea/"), ("GET", "/dfmea/api/dfmea")):
            self.assertEqual(self.req(m, p, body={} if m == "POST" else None)[0], 404, p)            # 결정 · 지우기 · 설정은 그 창에서 사람이
        self.assertEqual(self.req("GET", "/dfmea/api/state", {"X-Web-Desktop": ""})[0], 403)
        self.assertEqual(self.req("GET", "/dfmea/api/state", {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.req("GET", "/dfmea/api/state", {"Host": "evil.example"})[0], 403)
        self.assertEqual(self.req("POST", "/dfmea/api/dfmea", {"Content-Type": "text/plain"}, {})[0], 415)
        self.assertEqual(Fake.seen, [])
        type(self).on = False
        self.assertEqual(self.req("GET", "/dfmea/api/state")[0], 503)

    def test_alm_item_and_diagnostics(self):
        self.assertEqual(self.req("GET", "/alm/item?id=SWE3-0001&project=DADU")[0], 200)
        self.assertEqual((Fake.seen[-1][1], Fake.seen[-1][2].get("x-project")), ("/api/item/SWE3-0001", "DADU"))
        self.assertEqual(self.req("GET", "/alm/item?id=../state")[0], 400)
        self.assertEqual(self.req("GET", "/alm/diag?project=DADU")[0], 200)
        self.assertEqual(Fake.seen[-1][1], "/api/diag")
        self.assertEqual(self.req("POST", "/alm/diag/import?project=DADU", body={"format": "ecualm-diag/1"})[0], 200)
        self.assertEqual((Fake.seen[-1][1], Fake.seen[-1][3], Fake.seen[-1][2].get("x-project")), ("/api/diag/import", {"format": "ecualm-diag/1"}, "DADU"))
        Fake.seen.clear()
        self.assertEqual(self.req("POST", "/alm/diag/import", {"X-Web-Desktop": ""}, {})[0], 403)
        for m, p in (("GET", "/aic/alm/diag"), ("GET", "/aic/alm/item?id=A"), ("POST", "/aic/alm/diag/import")):
            self.assertEqual(self.req(m, p, body={} if m == "POST" else None)[0], 404, p)             # AllInOneCode 의 길로는 닿지 않음
        self.assertEqual(Fake.seen, [])


if __name__ == "__main__":
    unittest.main()
