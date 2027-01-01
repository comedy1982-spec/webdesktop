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
  APPS: { aod: { name: 'AllInOneDesign' }, diag: { name: 'DiagStudio' }, dfmea: { name: 'SW DFMEA' }, aic: { name: 'AllInOneCode' }, alm: { name: 'ECU ALM' }, safety: { name: '안전 분석' } }, Theme: { get: () => 'dark' }, window: { addEventListener() {} },
  WM: { wins, open(app) { const p = ++pid; wins.set(p, { pid: p, app }); opened.push(app); const f = frame(p); wins.get(p).f = f; ctx.Bridge.attach(p, app, f, 'http://localhost:8000'); return p; }, focus() {}, setTitle() {} } });
vm.runInContext(src + ';globalThis.Bridge = Bridge; globalThis.DiagLink = DiagLink; globalThis.Helpers = Helpers;', ctx);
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
  // DiagStudio 창 ↔ 열린 설계: 고친 값은 그 회로가 온 설계로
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
  // ECU ALM 이 전개하기 전에 조력 툴에 물음
  {
    wins.clear(); sent.length = 0; B.frames.clear(); const H = ctx.Helpers, q = { format: 'ecualm-ask/1', project: 'DADU 과제', items: [{ id: 'S-1', title: 't', text: 'x' }] }, back = () => sent.filter(x => x[1].type === 'wd.assist').map(x => x[1]);
    const m = ctx.WM.open('alm'), M = st(m), d = ctx.WM.open('diag'), D = st(d); B.handle(M, { wd: 1, type: 'alm.ready', ask: 1 }); B.handle(D, { wd: 1, type: 'diag.ready', ask: 1 });
    const say = (S, tool, more) => { const a = sent.filter(x => x[1].type === 'wd.ask').at(-1)[1]; B.handle(S, { wd: 1, type: 'wd.answer', rid: a.rid, ok: true, result: { format: 'ecualm-answer/1', tool, findings: [] }, ...more }); return a; };
    const n0 = opened.length; B.handle(M, { wd: 1, type: 'alm.assist', rid: 'as1', tools: ['diag', 'dfmea', 'safety', 'aic'], open: false, question: q }); await wait(5); const asked = say(D, 'diag'); await wait(5);
    const quiet = { opened: opened.length - n0, op: [asked.op, asked.approved, asked.args.question.items.length], back: back().map(x => [x.tool, x.rid, !!x.answer, !!x.closed]).sort() };
    sent.length = 0; B.handle(M, { wd: 1, type: 'alm.assist', rid: 'as2', tools: ['diag'], open: true, question: q }); await wait(5); say(D, 'diag', { ok: false, error: 'DiagStudio 에서 모르는 명령입니다: ask' }); await wait(5); const old = back()[0].error;
    sent.length = 0; B.handle(M, { wd: 1, type: 'alm.assist', rid: 'as3', tools: ['diag'], open: true, question: q }); await wait(5); say(D, 'safety'); await wait(5); const wrong = back()[0].error;
    sent.length = 0; for (const bad of [{ rid: 'a b' }, { question: { ...q, format: 'x' } }, { question: null }, { tools: 'diag' }]) B.handle(M, { wd: 1, type: 'alm.assist', rid: 'as4', tools: ['diag'], open: true, question: q, ...bad });
    B.handle(D, { wd: 1, type: 'alm.assist', rid: 'as5', tools: ['diag'], open: true, question: q }); await wait(5); const none = sent.length;
    ctx.asstDfmea = { up: async () => {} }; ctx.asstQ = o => '?' + new URLSearchParams(Object.entries(o).filter(([, v]) => v)); const urls = [];
    ctx.asstJSON = async (u, b) => { urls.push([u, Object.keys(b)]); return u.startsWith('/alm/assist/question') ? { ...q, tools: ['dfmea', 'safety'] } : u.startsWith('/alm/assist/answer') ? { findings: 3 } : { format: 'ecualm-answer/1', tool: 'dfmea', findings: [1] }; };
    ctx.WM.open('dfmea'); const line = await H.forAssistant('DADU', 'SYS1', 'SYS2', ['S-1']);
    ctx.asstJSON = async () => { throw new Error('예전'); };
    out.helpers = { quiet, old, wrong, none, line, urls, before: await H.forAssistant('DADU', 'SYS1', 'SYS2', ['S-1']) };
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
        h = o["helpers"]
        self.assertEqual(h["quiet"], {"opened": 0, "op": ["ask", False, 1], "back": [["dfmea", "as1", False, True], ["diag", "as1", True, False], ["safety", "as1", False, True]]})      # 닫힌 창은 누르기 전에는 열지 않음
        self.assertIn("Update.bat", h["old"])
        self.assertIn("형식", h["wrong"])                                                       # 다른 툴의 답을 제 것이라 하지 못함
        self.assertEqual(h["none"], 0)                                                          # 꼴이 틀린 물음, ECU ALM 이 아닌 창의 물음
        self.assertEqual(h["line"], "조력 툴에 물음: SW DFMEA 결과 3개 · 안전 분석 창이 닫혀 있어 묻지 않음")
        self.assertEqual([u for u, _ in h["urls"]], ["/alm/assist/question?project=DADU", "/dfmea/api/ask?", "/alm/assist/answer?project=DADU"])
        self.assertEqual(h["before"], "")                                                       # 이 길을 모르는 예전 ECU ALM 이면 말없이 그대로 전개


class Fake(BaseHTTPRequestHandler):
    seen: list = []

    def log_message(self, *a):
        pass

    def _do(self):
        n = int(self.headers.get("Content-Length") or 0)
        Fake.seen.append((self.command, self.path, {k.lower(): v for k, v in self.headers.items()}, json.loads(self.rfile.read(n) or b"null")))
        if self.path.startswith("/api/export/") or self.path.endswith("/xlsx") or self.path == "/api/plan/docx":      # ECU ALM · SW DFMEA 의 내보내기
            b, kind, name = {"docx": (b"PKword", "x", "SWE1_PAM40.docx"), "pdf": (b"<html>", "x", "a.pdf"), "xlsx": (b"PKexcel", "x", Fake.name), "dfmea": ("행".encode(), "text/csv; charset=utf-8", "d.csv")}[next(k for k in ("docx", "pdf", "xlsx", "dfmea") if k in self.path)]
            self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Content-Disposition", f"attachment; filename={name}"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        if self.path.startswith("/api/sends") and Fake.old:
            self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers(); return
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
        Fake.seen.clear(); Fake.old = False; Fake.name = "SWE1_items.xlsx"; type(self).on = True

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
        for m, p in (("POST", "/dfmea/api/feedback/decide"), ("POST", "/dfmea/api/test/delete"), ("POST", "/dfmea/api/settings"), ("POST", "/dfmea/api/shutdown"), ("GET", "/dfmea/api/apply.zip"), ("GET", "/dfmea/"), ("GET", "/dfmea/api/dfmea")):
            self.assertEqual(self.req(m, p, body={} if m == "POST" else None)[0], 404, p)            # 결정 · 시험 지우기 · 설정은 그 창에서 사람이
        self.assertEqual(self.req("GET", "/dfmea/api/state", {"X-Web-Desktop": ""})[0], 403)
        self.assertEqual(self.req("GET", "/dfmea/api/state", {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.req("GET", "/dfmea/api/state", {"Host": "evil.example"})[0], 403)
        self.assertEqual(self.req("POST", "/dfmea/api/dfmea", {"Content-Type": "text/plain"}, {})[0], 415)
        self.assertEqual(Fake.seen, [])
        type(self).on = False
        self.assertEqual(self.req("GET", "/dfmea/api/state")[0], 503)

    def test_the_helper_tools_are_asked_before_a_roll_out(self):
        q = {"format": "ecualm-ask/1", "items": [{"id": "S-1", "text": "가" * 200000}]}                  # 전개할 항목의 본문이 모두 들어가 다른 요청보다 큼
        self.assertEqual(self.req("POST", "/dfmea/api/ask?project=DADU", body={"question": q})[0], 200)
        self.assertEqual((Fake.seen[-1][1], Fake.seen[-1][3]), ("/api/ask?project=DADU", {"question": q}))
        self.assertEqual(self.req("POST", "/alm/assist/question?project=DADU", body={"from": "SYS1", "to": "SYS2", "ids": ["S-1", "../x", 3], "more": 1})[0], 200)
        self.assertEqual((Fake.seen[-1][1], Fake.seen[-1][3], Fake.seen[-1][2].get("x-project")), ("/api/assist/question", {"from": "SYS1", "to": "SYS2", "ids": ["S-1"]}, "DADU"))
        self.assertEqual(self.req("POST", "/alm/assist/answer?project=DADU", body={"answer": {"format": "ecualm-answer/1", "text": "가" * 200000}, "more": 1})[0], 200)
        self.assertEqual((Fake.seen[-1][1], list(Fake.seen[-1][3])), ("/api/assist/answer", ["answer"]))
        Fake.seen.clear()
        self.assertEqual(self.req("POST", "/alm/assist/question", body={"from": "x", "to": "SYS2"})[0], 400)
        self.assertEqual(self.req("POST", "/alm/assist/answer", {"X-Web-Desktop": ""}, {})[0], 403)
        self.assertEqual(self.req("POST", "/aic/alm/assist/answer", body={})[0], 404)
        self.assertEqual(Fake.seen, [])

    def raw(self, path, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", path, headers={"Host": f"localhost:{self.port}", "Cookie": "ecualm_sid=ok", "X-Web-Desktop": "1", **(headers or {})})
        r = c.getresponse(); data = r.read(); c.close()
        return r.status, r.headers.get("Content-Type"), data

    def test_rows_are_deleted_and_put_back(self):
        for p in ("delete", "restore"):
            self.req("POST", f"/dfmea/api/dfmea/{p}?project=OPU", body={"id": "D-1", "expect_rev": 2})
            self.assertEqual((Fake.seen[-1][1], Fake.seen[-1][3]), (f"/api/dfmea/{p}?project=OPU", {"id": "D-1", "expect_rev": 2}))
        self.assertEqual(self.raw("/dfmea/api/export/dfmea?project=OPU"), (200, "text/csv; charset=utf-8", "행".encode()))

    def test_files_come_from_ecu_alm(self):
        code, kind, data = self.raw("/alm/file?doc=stage&format=word&stage=SWE1&project=DADU")
        self.assertEqual((code, data, "wordprocessingml" in kind), (200, b"PKword", True))
        self.assertEqual((Fake.seen[-1][1], Fake.seen[-1][2].get("x-project"), Fake.seen[-1][2].get("cookie")), ("/api/export/docx/SWE1?mode=pam", "DADU", "ecualm_sid=ok"))
        self.assertEqual(self.raw("/alm/file?doc=items&format=excel&stage=SWE1&project=DADU")[2], b"PKexcel")
        self.assertEqual(Fake.seen[-1][1], "/api/export/xlsx?stage=SWE1")
        self.assertEqual(self.raw("/alm/file?doc=evidence&format=excel&project=DADU")[0], 200)
        self.assertEqual(self.raw("/alm/file?doc=stage&format=pdf&stage=SWE1&project=DADU")[0], 502)      # PDF 가 아닌 것이 오면 파일로 주지 않음
        Fake.name = "alm_export.xlsx"                                                                      # 단계를 모르는 예전 ECU ALM 은 전체를 줌
        code, _, data = self.raw("/alm/file?doc=items&format=excel&stage=SWE1&project=DADU")
        self.assertEqual(code, 404); self.assertIn("업데이트", data.decode())
        Fake.seen.clear()
        for q in ("doc=stage&format=word", "doc=stage&format=word&stage=../x", "doc=rtm&format=pdf", "doc=x&format=word", "doc=stage&format=word&stage=SWE1&project=../x"):
            self.assertEqual(self.raw("/alm/file?" + q)[0], 400, q)
        self.assertEqual(self.raw("/alm/file?doc=rtm&format=excel", {"X-Web-Desktop": ""})[0], 403)
        self.assertEqual(self.raw("/aic/alm/file?doc=rtm&format=excel")[0], 404)
        self.assertEqual(Fake.seen, [])

    def test_a_send_is_undone_only_as_it_was_shown(self):
        self.assertEqual(self.req("GET", "/alm/sends?project=DADU")[0], 200)
        self.assertEqual(self.req("POST", "/alm/sends/undo?project=DADU", body={"id": "hwpkg-005-CR-1", "expect": "m"})[0], 200)
        self.assertEqual((Fake.seen[-1][1], Fake.seen[-1][3]), ("/api/sends/undo", {"id": "hwpkg-005-CR-1"}))       # apply 가 없으면 보기만
        self.req("POST", "/alm/sends/undo?project=DADU", body={"id": "hwpkg-005-CR-1", "apply": True, "expect": "m"})
        self.assertEqual(Fake.seen[-1][3], {"id": "hwpkg-005-CR-1", "apply": True, "expect": "m"})
        Fake.seen.clear()
        for body, q in (({"id": "a", "apply": True}, "?project=DADU"), ({"id": "../x"}, "?project=DADU"), ({"id": "a"}, "")):
            self.assertEqual(self.req("POST", "/alm/sends/undo" + q, body=body)[0], 400, body)
        self.assertEqual(self.req("POST", "/alm/sends/undo?project=DADU", {"X-Web-Desktop": ""}, {"id": "a"})[0], 403)
        for m, p in (("GET", "/aic/alm/sends"), ("POST", "/aic/alm/sends/undo")):
            self.assertEqual(self.req(m, p, body={} if m == "POST" else None)[0], 404, p)
        self.assertEqual(Fake.seen, [])
        h = self.srv.RequestHandlerClass.func; up = h.alm.port; h.alm.port = 1
        try:                                                                                               # ECU ALM 이 꺼져 있으면 바로 그렇게 답함
            for m, p, b in (("GET", "/alm/sends?project=DADU", None), ("GET", "/alm/file?doc=rtm&format=excel&project=DADU", None), ("POST", "/alm/sends/undo?project=DADU", {"id": "a"})):
                code, j = self.req(m, p, body=b)
                self.assertEqual(code, 502, p); self.assertIn("닿지 않습니다", j["error"])
        finally:
            h.alm.port = up
        self.assertEqual(Fake.seen, [])
        Fake.old = True
        code, j = self.req("GET", "/alm/sends?project=DADU")
        self.assertEqual(code, 404); self.assertIn("업데이트", j["error"])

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
