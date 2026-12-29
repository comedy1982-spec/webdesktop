"""AI 비서와 두 시험 툴(UT/IT Studio · TestAutoStudio): 읽기 · 돌리기 · ECU ALM 에 보내기 · 되돌리기.

- 런처: 시험 현황을 추리는 것(alm_tests_digest), /alm/tests, /asst/utit/… · /asst/tas/api/ecualm/… (가짜 서버)
- index.html: 도구의 실행 · 미리 보기와, 답에 적은 판정 · 개수 · 커버리지를 도구 결과와 견주는 부분을 Node 로 돌려 확인

python -m unittest discover -s tests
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
from test_assistant import launcher, serve  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
NODE = shutil.which("node")

WORDS = {"pass": "합격", "fail": "불합격", "waiting": "값을 기다림", "draft": "검토 전 초안", "not_run": "미실행"}
STANDING = {"states": WORDS, "stages": [
    {"stage": "SWE4", "name": "SWE.4", "target_name": "SWE.3", "cases": {"total": 5, "pass": 2, "fail": 1, "waiting": 1, "draft": 1, "not_run": 0}, "targets": {"total": 5, "pass": 1, "fail": 1, "open": 2, "none": 1}, "last": {"at": 1798440159.0, "run_id": "r1"},
     "rows": [{"id": "SWE3-1", "title": "A", "state": "pass", "total": 1, "pass": 1, "cases": {"pass": ["TC-1"]}, "coverage": {"statement": 87.5}},
              {"id": "SWE3-2", "title": "B", "state": "open", "total": 1, "waiting": 1, "cases": {"waiting": ["TC-2"]}},
              {"id": "SWE3-3", "title": "C", "state": "none", "total": 0},
              {"id": "SWE3-4", "title": "D", "state": "fail", "total": 14, "pass": 1, "fail": 13, "cases": {"fail": [f"TC-1{i:02}" for i in range(13)], "pass": ["TC-9"]}},
              {"id": "SWE3-5", "title": "E", "state": "open", "total": 1, "draft": 1, "cases": {"draft": ["TC-5"]}}]},
    {"stage": "HWE3", "name": "HWE.3", "cases": {"total": 0}, "targets": {"total": 1, "none": 1}, "rows": [{"id": "HWE2-1", "title": "H", "state": "none", "total": 0}]}]}


class DigestTest(unittest.TestCase):
    def test_what_is_not_passed_first_and_never_mixed_up(self):
        d = launcher.alm_tests_digest(STANDING)
        self.assertEqual([(t["id"], t["state"]) for t in d["targets"]], [("SWE3-4", "fail"), ("SWE3-2", "open"), ("SWE3-5", "open")])       # 시험이 없는 것은 수로만
        self.assertEqual((d["targets"][1]["waiting"], "pass" in d["targets"][1], d["targets"][2]["draft"]), (1, False, 1))
        self.assertEqual(d["targets"][0]["cases"]["fail"][-1], "외 1개")
        self.assertEqual([s["stage"] for s in d["stages"]], ["SWE4"])                               # 시험이 없는 HW 단계는 묻지 않으면 빼고
        self.assertEqual(d["words"]["missing"], "시험 케이스 없음")

    def test_only_one_kind(self):
        ids = lambda **k: [t["id"] for t in launcher.alm_tests_digest(STANDING, **k)["targets"]]
        self.assertEqual(ids(only="missing"), ["HWE2-1", "SWE3-3"]); self.assertEqual(ids(only="pass"), ["SWE3-1"]); self.assertEqual(ids(only="fail"), ["SWE3-4"])
        self.assertEqual(ids(only="waiting"), ["SWE3-2"]); self.assertEqual(ids(only="draft"), ["SWE3-5"])
        self.assertIn("SWE3-3", ids(stage="SWE4"))                                                  # 단계를 물으면 시험이 없는 것도


class Up(BaseHTTPRequestHandler):
    seen: list = []
    old = False

    def log_message(self, *a):
        pass

    def _go(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        Up.seen.append((self.command, self.path, json.loads(raw) if raw else None, self.headers.get("Cookie") or ""))
        p, code, out, kind = self.path.split("?")[0], 200, {"ok": True}, "application/json"
        if p == "/":
            out, kind = "<html><title>SwTS Test Dashboard</title><title>UT/IT Studio</title></html>", "text/html"
        elif Up.old and p.startswith(("/api/assist/", "/api/ecualm/", "/api/tests/")):
            code, out = 404, {}
        elif p == "/api/tests/standing":
            out = STANDING
        elif p == "/api/assist/send":
            out = {"ok": False, "error": "보여 준 뒤에 바뀌었습니다"}                                    # 두 툴은 못 했을 때도 200
        data = (out if isinstance(out, str) else json.dumps(out)).encode()
        self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    do_GET = do_POST = _go


class RoutesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.up = serve(Up); port = cls.up.server_address[1]
        alm = launcher.AlmManager.__new__(launcher.AlmManager); alm.port = port; alm.port_open = lambda: True
        tas, ut = launcher.TasManager(None, port), launcher.UtitManager(None, port)
        for m in (tas, ut):
            m.port_open = lambda: cls.on
            m.running_app = lambda: True
        h = type("H", (launcher.Handler,), {"_login_needed": lambda self: cls.locked})
        h.alm, h.tas, h.utit = alm, tas, ut
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(h, directory=str(launcher.HERE))); cls.port = cls.srv.server_address[1]
        h.allowed_origins, h.allowed_hosts = {f"http://localhost:{cls.port}"}, {f"localhost:{cls.port}"}
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for s in (cls.srv, cls.up):
            s.shutdown(); s.server_close()

    def setUp(self):
        Up.seen.clear(); Up.old = False; type(self).on, type(self).locked = True, False

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, body=json.dumps(body) if body is not None else None,
                  headers={"Host": f"localhost:{self.port}", "Cookie": "ecualm_sid=ok; ecualm_proj=OLD; mtg_session=abcdefgh1234; other=1", "X-Web-Desktop": "1", **({"Content-Type": "application/json"} if body is not None else {}), **(headers or {})})
        r = c.getresponse(); data = r.read(); c.close()
        return r.status, json.loads(data or b"{}")

    def test_the_tools_reach_ecu_alm_as_the_signed_in_person_and_on_the_project_read(self):
        self.assertEqual(self.req("GET", "/asst/utit/api/assist/unit?name=PosCtrl_Init&level=unit&project=DADU&evil=1")[0], 200)
        self.assertEqual(Up.seen[-1][1], "/api/assist/unit?name=PosCtrl_Init&level=unit")          # 정해 둔 물음만
        self.assertEqual(sorted(Up.seen[-1][3].split("; ")), ["ecualm_proj=DADU", "ecualm_sid=ok"])      # ECU ALM 의 로그인만, 비서가 읽는 프로젝트로
        self.assertEqual(self.req("POST", "/asst/utit/api/assist/run?project=DADU", {"level": "unit", "ref": "a.c::f"})[0], 200)
        self.assertEqual(Up.seen[-1][2], {"level": "unit", "ref": "a.c::f"})
        self.assertEqual(self.req("POST", "/asst/tas/api/ecualm/send?project=DADU", {"run": "r", "dry": True})[0], 200); self.assertIn("ecualm_proj=DADU", Up.seen[-1][3])
        self.assertEqual(self.req("GET", "/asst/tas/api/status?project=DADU")[0], 200); self.assertEqual(Up.seen[-1][3], "")       # 장비 쪽 경로에는 로그인을 넘기지 않음
        self.assertEqual(self.req("GET", "/asst/utit/api/assist/state?project=../x")[0], 400)

    def test_nothing_else_can_be_asked(self):
        for method, path in (("POST", "/asst/utit/api/generate"), ("POST", "/asst/utit/api/confirm"), ("GET", "/asst/utit/api/file"), ("GET", "/asst/utit/api/assist/send"), ("POST", "/asst/tas/api/ecualm/save"), ("GET", "/asst/tas/api/ecualm/state")):
            self.assertEqual(self.req(method, path, {} if method == "POST" else None)[0], 404, path)      # 기대값을 확정하거나 명령을 고치는 것은 사람이
        type(self).locked = True
        self.assertEqual(self.req("POST", "/asst/utit/api/assist/run", {})[0], 401)
        self.assertEqual(self.req("GET", "/asst/utit/api/assist/state", headers={"X-Web-Desktop": ""})[0], 403)

    def test_a_refusal_an_old_tool_and_a_closed_one_are_told(self):
        self.assertEqual(self.req("POST", "/asst/utit/api/assist/send", {"mark": "x"}), (409, {"error": "보여 준 뒤에 바뀌었습니다"}))
        Up.old = True
        for m, p, w in (("GET", "/asst/utit/api/assist/state", "UT/IT Studio"), ("GET", "/asst/tas/api/ecualm/runs", "TestAutoStudio"), ("GET", "/alm/tests", "ECU ALM")):
            code, j = self.req(m, p); self.assertEqual(code, 404, p); self.assertIn("업데이트", j["error"], p)
        type(self).on = False
        code, j = self.req("GET", "/asst/utit/api/assist/state"); self.assertEqual((code, j["off"]), (503, True)); self.assertIn("창을 먼저 여세요", j["error"])

    def test_standing_of_the_tests(self):
        code, j = self.req("GET", "/alm/tests?stage=SWE4&only=fail&project=DADU")
        self.assertEqual((code, [t["id"] for t in j["targets"]], Up.seen[-1][1]), (200, ["SWE3-4"], "/api/tests/standing?stage=SWE4"))
        for bad in ("/alm/tests?stage=SYS2", "/alm/tests?only=x", "/alm/tests?stage=a/b"):
            self.assertEqual(self.req("GET", bad)[0], 400, bad)


SCRIPT = r"""
const vm = require('node:vm'), src = require('node:fs').readFileSync(0, 'utf8');
const calls = [], sent = [], out = {}, S = { running: false, t32: true, fail: null };
const row = (name, id, o) => ({ name, ref: 'x.c::' + name, level: 'unit', alm: { id, title: name, old_code: false }, tests: 1, pass: 0, fail: 0, manual: 0, waiting: 0, not_run: 0, unreviewed: 0, coverage: { statement: 87.5, branch: 66.7, mcdc: null }, at: 't', due: '', waits_for: [], state: 'pass', ...o });
const R = { Good: row('Good', 'SWE3-1', { pass: 2 }), Bad: row('Bad', 'SWE3-2', { pass: 1, fail: 1, state: 'fail' }), Wait: row('Wait', 'SWE3-3', { waiting: 1, state: 'waiting', waits_for: ['T_MAX'] }), Old: row('Old', 'SWE3-4', { pass: 9, due: '코드가 바뀜', state: 'due' }) };
const T = (id, status, o) => ({ id, title: id, status, note: 'got=1 != 3', verifies: ['SWE1-' + id.slice(-1)], unconfirmed: false, ...o });
const RUN = { run: 'R2', project: 'DADU', rev: '', at: '2026-12-29T10:00:00', why_not: '', sent: null, tests: [T('SWE6-TC-1', 'PASS'), T('SWE6-TC-2', 'FAIL')], skipped: [{ id: 'SWE6-TC-3', title: '', why: '장비 없음' }], not_run: [{ id: 'SWE6-TC-4' }] };
const routes = {
  '/asst/utit/api/assist/state': () => ({ folder: 'src', root: '/src', tools: { ok: true }, no_function: [], unit: { rows: Object.values(R), functions: { total: 4, pass: 1, fail: 1, open: 0, waiting: 1, due: 1, none: 0 }, cases: { pass: 3, fail: 1, manual: 0, not_run: 0, unreviewed: 0, waiting: 1 } }, it: { rows: [], functions: { total: 0 }, cases: { pass: 0, fail: 0, manual: 0, not_run: 0, unreviewed: 0, waiting: 0 } } }),
  '/asst/utit/api/assist/targets': b => { const l = Array.isArray(b.what) ? b.what : b.what === 'needed' ? ['Old'] : b.what === 'failed' ? [] : Object.keys(R); return { folder: 'src', root: '/src', tools: S.tools || { ok: true }, run: l.filter(x => R[x]).map(x => ({ level: 'unit', ref: 'x.c::' + x, name: x, id: R[x].alm.id, why: R[x].due, tests: 1 })), unknown: l.filter(x => !R[x]), many: {} }; },
  '/asst/utit/api/assist/pull': () => ({ root: S.root || '/src', folder: 'src', functions: 4, units: 4, unit_tests: 4, it_tests: 0, loose: [], old: [] }),
  '/asst/utit/api/assist/run': b => { const n = b.ref.split('::')[1]; if (S.fail === n) throw new Error('빌드 실패'); return { ...R[n], due: '', verdicts: { ['TC-' + n]: n === 'Bad' ? 'fail' : 'pass' }, failed: n === 'Bad' ? [{ id: 'T1', alm: 'TC-Bad', title: '', diff: ['x: 기대 1, 실측 2'] }] : [], stuck: [] }; },
  '/asst/utit/api/assist/outgoing': () => ({ folder: 'src', rev: 'r1', mark: 'M', units: S.none ? 0 : 1, results: S.none ? 0 : 2, new: 0, pass: 1, fail: 1, skipped: { '초안': ['Wait 1개'] }, rerun: [{ level: 'unit', name: 'Old' }], tests: [{ id: 'TC-Good', title: 'g', status: 'PASS', note: '' }, { id: 'TC-Bad', title: 'b', status: 'FAIL', note: 'x' }], covered: [{ id: 'SWE3-1', name: 'Good', coverage: { statement: 87.5, branch: 66.7, mcdc: null } }] }),
  '/asst/utit/api/assist/send': b => ({ text: '받음', root: '/src', send_id: S.same ? '' : 'utit-001-r1', unchanged: !!S.same, created: 0, sent: { pass: 1, fail: 1, units: 1, skipped: {}, tests: [{ id: 'TC-Good', status: 'PASS' }, { id: 'TC-Bad', status: 'FAIL' }], covered: [] } }),
  '/asst/tas/api/status': () => ({ connected: S.t32, running: S.running }), '/asst/tas/api/device_status': () => ({ devices: [{ id: 't32', name: 'Trace32', connected: S.t32 }] }), '/asst/tas/api/stop': () => { S.running = false; return {}; },
  '/asst/tas/api/ecualm/cases': () => ({ states: { ready: '실행 가능', words: '명령 변환 필요', waiting: '값 대기' }, tests: [{ id: 'SWE6-TC-1', stage: 'SWE6', state: 'ready', title: 'a', verifies: [], result: 'PASS' }, { id: 'SWE6-TC-2', stage: 'SWE6', state: 'waiting', title: 'b', verifies: [], result: '' }, { id: 'SYS4-TC-1', stage: 'SYS4', state: 'ready', title: 'c', unconfirmed: true, verifies: [], result: '' }] }),
  '/asst/tas/api/ecualm/pull': () => ({}), '/asst/tas/api/ecualm/spec': b => ({ path: '/s/A.xlsx', filename: 'A.xlsx', count: b.tcs.length }), '/asst/tas/api/run': () => { S.running = !!S.long; return { message: 'ok' }; },
  '/asst/tas/api/ecualm/runs': () => ({ build: '', runs: S.noruns ? [] : [{ run: 'R2', spec: 'A.xlsx', at: 't', rev: RUN.rev, project: 'DADU', count: 2, fail: 1, skipped: [1], why_not: '', sent: RUN.sent }] }),
  '/asst/tas/api/ecualm/run': () => ({ result: JSON.parse(JSON.stringify(RUN)) }),
  '/asst/tas/api/ecualm/send': b => ({ result: { text: '시험 결과 2개\n초안이라 받지 않음: SWE6-TC-9', rev: b.rev || RUN.rev, recorded: ['SWE6-TC-1', 'SWE6-TC-2'], sessions: { SWE6: 'TS-001' }, ...(b.dry === false ? { send_id: 'tas-001-x' } : { mark: 'TM' }) } }),
};
const asstJSON = async (url, body) => { const p = url.split('?')[0]; calls.push([p, url.split('?')[1] || '', body]); if (!routes[p]) throw new Error('없는 길 ' + p); return routes[p](body); };
const ctx = vm.createContext({ console, JSON, Object, Math, String, Promise, Error, Map, Set, Date, URLSearchParams, encodeURIComponent, asstJSON, setTimeout: f => setTimeout(f, 0),
  asstSleep: () => new Promise(r => setTimeout(r, 1)), asstQ: o => { const q = new URLSearchParams(Object.entries(o).filter(([, v]) => v)).toString(); return q ? '?' + q : ''; }, asstAlm: async p => p || 'DADU', asstAlmSrc: (pj, w) => `ECU ALM ${pj} · ${w}`,
  asstWhen: t => 'T' + String(t).slice(0, 10), asstClip: (v, n = 10000) => String(v).slice(0, n), asstStage: s => String(s).replace(/^([A-Z]{3})(\d)$/, '$1.$2'), asstIsOpen: () => false, APPS: { tas: { name: 'TestAutoStudio' }, utit: { name: 'UT/IT Studio' } },
  asstSends: async () => [{ id: 'tas-001-x', undone: S.undone }], asstAlmRefresh: () => sent.push('alm'), Bridge: { send: (...a) => sent.push(a) }, WM: { wins: new Map(), open: a => sent.push('open ' + a), focus() {} }, localStorage: { getItem: () => null } });
vm.runInContext(src + ';globalThis.E = ASST_EXEC; globalThis.P = ASST_PREVIEW;', ctx);
const E = ctx.E, P = ctx.P, no = p => Promise.resolve().then(p).then(() => 'ok', e => [e.message, !!e.none, !!e.ask]), ui = () => ({ subs: [], phase() {}, now() {}, sub(x) { this.subs.push([x.state, x.summary]); } });
(async () => {
  let r = await E['utit.state']({}); out.state = [r.rows.map(x => [x.function, x.state, x.result || x.old_result || '']), r.unit.tests, r._tests.ids, r._tests.cov]; r = await E['utit.state']({ only: 'pass' }); out.state_pass = r.rows.map(x => [x.function, x.coverage]);
  let c = await P['utit.run']({ which: 'needed' }); out.card = c.lines; let run = { ui: ui() };
  out.pick = [await no(() => P['utit.run']({})), await no(() => P['utit.run']({ names: ['Good'], which: 'all' })), await no(() => P['utit.run']({ names: ['Nope'] })), await no(() => P['utit.run']({ which: 'failed' }))];
  S.tools = { ok: false, reason: 'clang 이 없음' }; out.noclang = await no(() => P['utit.run']({ which: 'all' })); S.tools = null;
  c = await P['utit.run']({ names: ['Good', 'Bad'] }); r = await E['utit.run']({}, run, c.ctx); out.run = [r.result, r.functions.map(f => [f.function, f.state]), r.functions[0].failed, r._undo ?? null, r._tests.ids['TC-Bad'], run.ui.subs, r._changed];
  S.fail = 'Bad'; r = await E['utit.run']({}, {}, c.ctx); out.partly = [r.ran, r.could_not_measure, r.result]; c = await P['utit.run']({ names: ['Bad'] }); out.allbad = await no(() => E['utit.run']({}, {}, c.ctx)); S.fail = null;
  c = await P['utit.run']({ which: 'all' }); r = await E['utit.run']({}, { stopped: true }, c.ctx); out.stopped = [r.ran, r.not_started_count, r.not_started_why, r._changed];
  S.root = '/other'; out.moved = (await no(() => E['utit.run']({}, {}, c.ctx)))[0]; S.root = '';
  c = await P['utit.send']({}); out.send_card = [c.lines, c.preview, c.ctx.mark]; r = await E['utit.send']({}, {}, c.ctx); out.send = [calls.at(-1)[2], r._undo, r.sent, r._tests.ids]; S.same = true; r = await E['utit.send']({}, {}, c.ctx); out.same = [r._undo, r.unchanged, r._changed];
  S.none = true; out.nothing = await no(() => P['utit.send']({}));
  // ---- TestAutoStudio
  r = await E['tas.tests']({}); out.tests = [r.can_run, r.recorded_in_alm, r.unreviewed_drafts];
  r = await E['tas.runs']({}); out.runs = [r.runs[0], r.latest.result, r.latest.requirements, r._tests.ids]; RUN.sent = { at: 't', send_id: 'tas-001-x', sessions: { SWE6: 'TS-001' } }; S.undone = true; out.undone = (await E['tas.runs']({ run: 'R2' })).sent_to_alm; RUN.sent = null;
  c = await P['tas.run_tests']({}); out.board_card = [c.lines, c.ctx.tcs]; out.board_no = [await no(() => P['tas.run_tests']({ tcs: ['SWE6-TC-2'] })), await no(() => P['tas.run_tests']({ tcs: ['X-1'] }))]; S.t32 = false; out.no_t32 = await no(() => P['tas.run_tests']({})); S.t32 = true;
  S.running = true; out.busy = await no(() => P['tas.run_tests']({})); S.running = false;
  r = await E['tas.run_tests']({}, {}, c.ctx); out.board = [r.result, r._changed, r._undo ?? null, calls.filter(x => x[0].endsWith('/spec')).at(-1)[2]];
  S.long = true; r = await E['tas.run_tests']({}, { stopped: true }, c.ctx); out.board_stop = [calls.some(x => x[0] === '/asst/tas/api/stop'), r.stopped]; S.long = false;
  out.ask = await no(() => P['tas.send']({})); c = await P['tas.send']({ rev: 'v1' }); out.tas_card = [c.lines, c.preview]; r = await E['tas.send']({}, {}, c.ctx); out.tas_send = [calls.at(-1)[2], r._undo, r.recorded];
  RUN.rev = 'v2'; out.rev = await no(() => P['tas.send']({ rev: 'v9' })); S.noruns = true; out.noruns = await no(() => P['tas.send']({}));
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
"""


@unittest.skipUnless(NODE, "Node.js 가 없음")
class PageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cut = lambda a, b: HTML[HTML.index(a):HTML.index(b)]
        src = cut("// 시험 툴의 서버가 켜지는 중이면", "// ---- 시험 (UT/IT Studio") if HTML.index("// 시험 툴의 서버가 켜지는 중이면") < HTML.index("// ---- TestAutoStudio · GitStudio · 회의 · 음성 기록: 런처의") else ""
        src += cut("// ---- TestAutoStudio · GitStudio · 회의 · 음성 기록: 런처의", "// ECU ALM 에이전트에게 맡기고")
        r = subprocess.run([NODE, "-e", SCRIPT], input=src, capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert r.returncode == 0, r.stderr[-2500:]
        cls.o = json.loads(r.stdout)

    def test_states_are_told_apart(self):
        rows, unit, ids, cov = self.o["state"]
        self.assertEqual(rows, [["Bad", "불합격", "합격 1 · 불합격 1"], ["Old", "다시 돌려야 함", "합격 9"], ["Wait", "값을 기다림", "값을 기다림 1"]])        # 합격한 것은 수로만, 급한 것부터
        self.assertEqual(unit, "합격 3 · 불합격 1 · 값을 기다림 1")
        self.assertEqual((ids["Bad"], ids["SWE3-3"], "Old" in ids, 87.5 in cov), ("fail", "waiting", False, True))        # 예전 결과는 판정의 근거가 아님
        self.assertEqual(self.o["state_pass"], [["Good", {"statement": "87.5%", "branch": "66.7%"}]])                     # 커버리지는 적힌 그대로, 재지 않은 것은 없음

    def test_running_unit_tests(self):
        o = self.o
        self.assertIn("보드 · TRACE32 · 전원에는 연결하지 않습니다", " ".join(o["card"])); self.assertIn("코드가 바뀜 1개", " ".join(o["card"]))
        self.assertIn("하나만", o["pick"][0][0]); self.assertIn("하나만", o["pick"][1][0]); self.assertIn("없는 이름", o["pick"][2][0]); self.assertTrue(o["pick"][3][1])
        self.assertIn("clang 이 없음", o["noclang"][0])
        result, functions, failed, undo, bad, subs, changed = o["run"]
        self.assertEqual((result, functions[0], undo, bad), ("합격 3 · 불합격 1", ["Bad", "불합격"], None, "fail"))
        self.assertEqual(failed[0]["differs"], ["x: 기대 1, 실측 2"]); self.assertEqual(len(subs), 2); self.assertIn("UT/IT Studio", changed)
        self.assertEqual(o["partly"][:2], ["1/2개 함수", [{"function": "Bad", "why": "빌드 실패"}]]); self.assertIn("빌드 실패", o["allbad"][0])
        self.assertEqual(o["stopped"][:3], ["0/4개 함수", 4, "사용자가 중지해 나머지는 돌리지 않음"]); self.assertIn("폴더가 바뀌었습니다", o["moved"])

    def test_sending_unit_results(self):
        lines, preview, mark = self.o["send_card"]; text = "\n".join(lines)
        self.assertIn("합격 1 · 불합격 1", text); self.assertIn("빠지는 함수 1개: Old", text); self.assertIn("보내지 않음 — 초안: Wait 1개", text)
        self.assertTrue(preview.startswith("불합격  TC-Bad")); self.assertIn("구문 87.5% · 분기 66.7%", preview); self.assertNotIn("null", preview)
        self.assertEqual(self.o["send"], [{"mark": mark}, {"tool": "alm.undo_send", "args": {"send": "utit-001-r1", "project": "DADU"}}, "합격 1 · 불합격 1", {"TC-Good": "pass", "TC-Bad": "fail"}])
        self.assertIsNone(self.o["same"][0]); self.assertIn("그대로", self.o["same"][2]); self.assertTrue(self.o["nothing"][1])

    def test_the_board_asks_for_itself_and_says_what_moves(self):
        lines, tcs = self.o["board_card"]; text = "\n".join(lines)
        self.assertTrue(lines[0].startswith("주의: 실제 장비가 움직입니다")); self.assertEqual(tcs, ["SWE6-TC-1", "SYS4-TC-1"])
        self.assertIn("돌리지 않는 시험 1개 — 값 대기 1개 (SWE6-TC-2)", text); self.assertIn("1개는 아직 검토하지 않은 초안", text)
        self.assertTrue(self.o["board_no"][0][1]); self.assertIn("없는 시험 케이스", self.o["board_no"][1][0]); self.assertIn("Trace32", self.o["no_t32"][0]); self.assertIn("이미", self.o["busy"][0])
        core = HTML[HTML.index("/* ASSISTANT-CORE-BEGIN"):HTML.index("/* ASSISTANT-CORE-END */")]
        self.assertNotIn("batch", core[core.index('{ name: "tas.run_tests"'):].split("\n")[0])                             # 다른 일과 한 카드로 묶이지 않음
        result, changed, undo, spec = self.o["board"]
        self.assertEqual((result, undo, spec), ("합격 1 · 불합격 1 · 미실행 1 · 판정하지 못함 1", None, {"tcs": tcs})); self.assertIn("결과를 받음", changed)
        self.assertTrue(self.o["board_stop"][0]); self.assertIn("중지", self.o["board_stop"][1])

    def test_the_last_run_and_sending_it(self):
        run, latest, reqs, ids = self.o["runs"]
        self.assertEqual((run["result"], run["sent_to_alm"], latest), ("합격 1 · 불합격 1 · 판정하지 못함 1", "보내지 않음", "합격 1 · 불합격 1 · 미실행 1 · 판정하지 못함 1"))
        self.assertEqual([(r["id"], r["in_this_run"]) for r in reqs], [("SWE1-1", "합격"), ("SWE1-2", "불합격")])
        self.assertEqual((ids["SWE6-TC-3"], ids["SWE6-TC-4"]), ("skipped", "not_run")); self.assertEqual(self.o["undone"], "보냈다가 되돌림")
        self.assertTrue(self.o["ask"][2]); self.assertIn("어느 SW", self.o["ask"][0])                                    # 모르는 SW 버전은 짐작하지 않고 물음
        self.assertIn("v2 로 적혀 있습니다", self.o["rev"][0]); self.assertTrue(self.o["noruns"][1])
        text = "\n".join(self.o["tas_card"][0]); self.assertIn("SW v1", text); self.assertIn("초안이라 받지 않음: SWE6-TC-9", text); self.assertIn("SWE6-TC-3", text)
        body, undo, recorded = self.o["tas_send"]
        self.assertEqual((body, undo["args"]["send"], recorded), ({"run": "R2", "rev": "v1", "dry": False, "expect": "TM"}, "tas-001-x", "합격 1 · 불합격 1"))
        self.assertEqual(self.o["tests"], [{"실행 가능": 2, "명령 변환 필요": 0, "값 대기": 1}, "합격 1 · 미실행 2", 1])


GUARD = r"""
const T = { ids: { 'TC-1': 'pass', 'TC-2': 'fail', 'TC-3': 'waiting', PosCtrl_Init: 'pass', PosCtrl_Run: 'fail' }, counts: { pass: 5, fail: 2, waiting: 3 }, cov: [87.5, 100], say: '합격 5 · 불합격 2 · 값을 기다림 3' };
const convo = [{ role: 'user', content: '시험 돌려줘' }, { role: 'user', kind: 'tool', content: '[도구 결과] {"result":"합격 5 · 불합격 2","x":"87.5% 100%"}', source: 's', tests: T }], q = t => asstTestStray(t, convo), out = {};
out.bad = ['TC-2 는 합격했습니다.', 'TC-3 은 통과했습니다.', 'PosCtrl_Run 합격, 커버리지 100%', '모두 합격했습니다.', '시험을 다 통과했습니다.', '합격 7개입니다.', '불합격 1개', '| 합격 | 6 |', '구문 커버리지는 88%입니다.', '분기 커버리지 약 90%'].map(q);
out.good = ['TC-1 은 합격, TC-2 는 불합격했습니다.', 'TC-3 은 아직 합격하지 않았습니다.', '합격 5개, 불합격 2개, 값을 기다리는 것 3개입니다.', '모두 합격한 것은 아닙니다. 불합격이 2개 있습니다.', 'PosCtrl_Init 합격 · 구문 커버리지 87.5%', 'PosCtrl_Run 은 불합격, PosCtrl_Init 은 합격입니다.', 'TC-2 가 합격하려면 코드를 고쳐야 합니다.', '시험을 돌렸습니다. PosCtrl_Init 은 합격했습니다.'].map(q);
out.nofacts = [asstTestStray('돌렸습니다. 모두 합격입니다.', [{ role: 'user', content: '시험 돌려줘' }]), asstTestStray('모두 합격입니까?', [{ role: 'user', content: '모두 합격이야?' }])];
const go = async (answers, exec = async () => ({ ok: 1, _tests: T }), text = '시험 결과 알려줘') => { const seen = [], s = [...answers]; let fin = null; const c = await asstRun({ history: [{ role: 'user', content: text }], ask: async (sys, h) => { seen.push(h.at(-1).content); return s.shift() || '{"final":"끝"}'; }, exec, preview: async t => { if (t === 'tas.send') throw Object.assign(new Error('어느 SW 인지 모름'), { ask: true }); return {}; }, confirm: async () => true, on: e => { if (e.type === 'final') fin = e; } }); return [seen, fin, c]; };
(async () => {
  const J = JSON.stringify, read = J({ tool: 'utit.state', args: {} });
  let [seen, fin] = await go([read, J({ final: '모두 합격했습니다.' }), J({ final: '합격 5개, 불합격 2개입니다.' })]); out.again = [seen.filter(x => /^\[확인\]/.test(x)).length, seen.at(-1).includes(T.say), fin.text];
  [seen, fin] = await go([read, J({ final: '모두 합격했습니다.' }), J({ final: '모두 합격했습니다.' })]); out.still = fin.text.split('\n')[0];
  [seen, fin] = await go([J({ tool: 'tas.send', args: {} }), J({ final: '어느 SW 로 시험했나요?' })], undefined, '결과 ALM 에 보내줘'); out.ask = [seen.at(-1).slice(0, 7), fin.text];
  out.leak = J((await go([read, J({ final: 'ok' })]))[0].at(-1)).includes('_tests');
  out.rev = [['v1.2', '보내줘'], ['v1.2', 'v1.2 로 시험했어 보내줘']].map(([rev, say]) => asstProve('tas.send', { rev }, asstKnown([{ role: 'user', content: say }])).bad.length);
  out.did = ['시험을 돌렸습니다.', '되돌렸습니다.', '돌리지 않았습니다.'].map(t => !!asstClaim(t)); out.wants = asstWantsWork('유닛 시험 돌려줘');
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
"""


@unittest.skipUnless(NODE, "Node.js 가 없음")
class VerdictTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        core = HTML[HTML.index("/* ASSISTANT-CORE-BEGIN"):HTML.index("/* ASSISTANT-CORE-END */")]
        r = subprocess.run([NODE, "-"], input=core + GUARD, capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert r.returncode == 0, r.stderr[-2500:]
        cls.o = json.loads(r.stdout)

    def test_a_wrong_verdict_count_or_coverage_is_caught(self):
        for i, x in enumerate(self.o["bad"]):
            self.assertTrue(x, f"{i}번째를 놓침")

    def test_a_right_answer_passes(self):
        self.assertEqual(self.o["good"], [[]] * len(self.o["good"]))
        self.assertEqual(self.o["nofacts"], [["모두 합격"], []])

    def test_asked_once_more_then_the_facts_come_first(self):
        self.assertEqual(self.o["again"], [1, True, "합격 5개, 불합격 2개입니다."])
        self.assertIn("합격 5 · 불합격 2 · 값을 기다림 3", self.o["still"]); self.assertTrue(self.o["still"].startswith("확인:"))
        self.assertFalse(self.o["leak"])                                                            # 견주는 데 쓰는 자료는 AI 에게 넘기지 않음

    def test_the_software_version_is_never_guessed(self):
        self.assertEqual(self.o["rev"], [1, 0]); self.assertEqual(self.o["ask"], ["[물을 것] ", "어느 SW 로 시험했나요?"])
        self.assertEqual((self.o["did"], self.o["wants"]), ([True, True, False], True))              # 돌렸다 · 되돌렸다도 하지 않았으면 걸림


if __name__ == "__main__":
    unittest.main()
