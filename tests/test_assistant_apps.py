"""AI 비서가 ECU ALM 의 일정 · 추적성 · 감사 · 기록을 읽고, TestAutoStudio · GitStudio · 회의 · 음성 기록에 묻고 시키는 길.

- 런처: ECU ALM 의 답을 추리는 것(alm_*_digest), /alm/plan · trace · audit · records · record, /asst/<앱>/… (가짜 서버)
- index.html: 그 도구들의 실행 · 미리 보기 부분을 Node 로 돌려 확인 (Node 가 없으면 건너뜀)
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

PLAN = {"today": "2026-12-28", "statuses": {"done": "완료"}, "metrics": {"late": 1, "next_milestone": {"name": "A 샘플", "date": "2027-03-08"}},
        "tasks": [{"id": "T001", "name": "묶음", "summary": True, "status": "not_started", "finish": "2027-01-01"},
                  {"id": "T002", "name": "킥오프", "status": "done", "finish": "2026-11-02", "milestone": True},
                  {"id": "T003", "name": "요구사항 분석", "status": "in_progress", "finish": "2026-12-01", "flags": ["late_finish"], "owner": "PM", "progress": 40.0, "note": "길다" * 50},
                  {"id": "T004", "name": "설계", "status": "not_started", "finish": "2027-02-01", "flags": [], "owner": ""}]}
TRACE = {"summary": {"defects": 3, "coverage": 74.6}, "rules": {"no_upstream": {"label": "상위 근거 누락"}}, "checks": [{"stage": "SWE1", "rule": "unallocated", "total": 2, "missing": 2}, {"stage": "SYS2", "rule": "unverified", "total": 5, "missing": 0}],
         "nodes": [{"id": "SWE1-1", "stage": "SWE1"}, {"id": "SWE1-2", "stage": "SWE1"}, {"id": "SYS2-1", "stage": "SYS2"}], "edges": [{"suspect": True}, {"suspect": False}],
         "defects": [{"id": "SWE1-1", "rule": "unallocated", "msg": "하위 없음"}, {"id": "SWE1-2", "rule": "unallocated", "msg": "하위 없음"}, {"id": "SYS2-1", "rule": "no_upstream", "msg": "상위 없음"}]}
AUDIT = {"summary": {"errors": 1, "warnings": 2, "infos": 70}, "coverage": {"SWE.1 · 검증 연결": {"total": 2, "covered": 2, "pct": 100.0}},
         "findings": [{"sev": "info", "rule": "lint:no_unit", "item": f"SWE1-{i}", "msg": "단위"} for i in range(70)] + [{"sev": "warn", "rule": "proposed_link", "item": "SWE1-1", "msg": "제안", "related": ["SYS2-1"]},
                      {"sev": "warn", "rule": "proposed_link", "item": "SWE1-2", "msg": "제안"}, {"sev": "error", "rule": "test_fail", "item": "HWE4-TC-1", "msg": "FAIL " + "x" * 400, "related": ["HWE1-1", "a", "b", "c", "d"]}]}
SUP = {"today": "2026-12-28", "guideline": {"entries": ["길다"] * 99}, "kinds": {"CR": {"label": "변경 요청", "process": "SUP.10", "statuses": {"submitted": "접수", "closed": "종결"}, "terminal": ["closed"], "fields": ["화면용"]},
                                                                                "PR": {"label": "문제", "process": "SUP.9", "statuses": {"new": "접수"}, "terminal": ["closed"]}, "RSK": {"label": "리스크", "terminal": []}},
       "records": [{"id": "CR-002", "kind": "CR", "title": "한계 변경", "status": "submitted", "status_label": "접수", "priority": "높음", "created": 1798440159.0, "updated": 1798440159.0, "items": 1, "owner": ""},
                   {"id": "CR-001", "kind": "CR", "title": "끝난 것", "status": "closed", "created": 1798000000.0, "updated": 1798000000.0}, {"id": "PR-001", "kind": "PR", "title": "FAIL", "status": "new", "severity": "Major", "created": 1798440140.0}]}
REC = {"id": "CR-002", "kind": "CR", "title": "한계 변경", "status": "submitted", "status_label": "접수", "fields": {"reason": "고객 요구 변경"}, "created": 1798440159.0, "updated": 1798440159.0, "guide": "화면용 안내 " * 200,
       "item_rows": [{"id": "SYS2-PWR-0003", "role": "scope", "type": "SYS2", "title": "암전류", "status": "draft", "version": 1, "result": ""}], "ref_rows": [], "next": [{"to": "analyzing", "label": "영향 분석"}], "blockers": {"analyzing": []},
       "history": [{"at": 1798440159.0, "by": "pm1", "action": "created", "from_status": "", "to_status": "submitted", "comment": "", "changes": {"x": 1}}]}


class DigestTest(unittest.TestCase):
    def test_schedule(self):
        d = launcher.alm_plan_digest(PLAN)
        self.assertEqual([t["id"] for t in d["tasks"]], ["T003", "T004"])                      # open work, earliest finish first; the roll-up row and the finished one stay out
        self.assertEqual(d["counts"], {"tasks": 3, "done": 1, "in_progress": 1, "not_started": 1, "late": 1})
        self.assertEqual(d["tasks"][0], {"id": "T003", "name": "요구사항 분석", "owner": "PM", "finish": "2026-12-01", "progress": 40.0, "status": "in_progress", "flags": ["late_finish"]})
        self.assertEqual(d["metrics"]["next_milestone"]["name"], "A 샘플")
        self.assertEqual([t["id"] for t in launcher.alm_plan_digest(PLAN, "late")["tasks"]], ["T003"])
        self.assertEqual([t["id"] for t in launcher.alm_plan_digest(PLAN, "milestones")["tasks"]], ["T002"])
        self.assertEqual(len(launcher.alm_plan_digest(PLAN, "all")["tasks"]), 3)
        many = launcher.alm_plan_digest({"tasks": [{"id": f"T{i:03}", "name": "n", "status": "not_started"} for i in range(75)]})
        self.assertEqual((len(many["tasks"]), many["more"]), (60, 15))
        self.assertEqual(launcher.alm_plan_digest({})["counts"], {"tasks": 0, "late": 0})    # a project with no schedule yet

    def test_traceability(self):
        d = launcher.alm_trace_digest(TRACE)
        self.assertEqual((d["summary"]["coverage"], d["suspect_links"], len(d["missing"]), d["more"]), (74.6, 1, 3, 0))
        self.assertEqual(d["checks"], [{"stage": "SWE1", "process": None, "name": None, "rule": "unallocated", "total": 2, "missing": 2}])      # only where something is missing
        self.assertEqual(d["rules"], {"no_upstream": "상위 근거 누락"})
        self.assertEqual([m["id"] for m in launcher.alm_trace_digest(TRACE, "SWE1")["missing"]], ["SWE1-1", "SWE1-2"])
        self.assertEqual(launcher.alm_trace_digest(TRACE, "", "no_upstream")["missing"], [{"id": "SYS2-1", "stage": "SYS2", "rule": "no_upstream", "msg": "상위 없음"}])
        self.assertNotIn("nodes", d); self.assertNotIn("edges", d)

    def test_audit(self):
        d = launcher.alm_audit_digest(AUDIT)
        self.assertEqual([f["rule"] for f in d["findings"]], ["test_fail", "proposed_link", "proposed_link"])     # errors first; the 70 notes only when asked for
        self.assertEqual(d["by_rule"], [{"sev": "error", "rule": "test_fail", "count": 1}, {"sev": "warn", "rule": "proposed_link", "count": 2}, {"sev": "info", "rule": "lint:no_unit", "count": 70}])
        self.assertEqual((len(d["findings"][0]["msg"]), d["findings"][0]["related"]), (240, ["HWE1-1", "a", "b", "c"]))
        info = launcher.alm_audit_digest(AUDIT, "info")
        self.assertEqual((len(info["findings"]), info["more"]), (60, 10))
        self.assertEqual([f["item"] for f in launcher.alm_audit_digest(AUDIT, "", "", "SYS2-1")["findings"]], ["SWE1-1"])      # by the item or what it is tied to
        self.assertEqual(len(launcher.alm_audit_digest(AUDIT, "", "lint:no_unit")["findings"]), 0)                             # a rule of notes only: ask with sev=info

    def test_records(self):
        d = launcher.alm_records_digest(SUP)
        self.assertEqual(d["counts"], {"CR": {"total": 2, "open": 1}, "PR": {"total": 1, "open": 1}})
        self.assertEqual(sorted(d["kinds"]), ["CR", "PR"]); self.assertNotIn("fields", d["kinds"]["CR"]); self.assertNotIn("guideline", d)
        self.assertEqual(d["records"][0], {"id": "CR-002", "kind": "CR", "title": "한계 변경", "status": "submitted", "status_label": "접수", "priority": "높음", "items": 1,
                                           "created": launcher.time.strftime("%Y-%m-%d", launcher.time.localtime(1798440159.0)), "updated": launcher.time.strftime("%Y-%m-%d", launcher.time.localtime(1798440159.0))})
        self.assertEqual([r["id"] for r in launcher.alm_records_digest(SUP, "CR", True)["records"]], ["CR-002"])
        self.assertEqual(sorted(launcher.alm_records_digest(SUP, "RSK")["kinds"]), ["CR", "PR", "RSK"])
        r = launcher.alm_record_digest(REC)
        self.assertNotIn("guide", r)
        self.assertEqual((r["items"], r["next"], r["history"][0]["to"], r["fields"]), ([{"id": "SYS2-PWR-0003", "role": "scope", "type": "SYS2", "title": "암전류", "status": "draft", "version": 1}],
                                                                                   [{"to": "analyzing", "label": "영향 분석"}], "submitted", {"reason": "고객 요구 변경"}))


class Up(BaseHTTPRequestHandler):
    """ECU ALM · TestAutoStudio · 회의 · GitStudio 를 한 서버가 흉내 냄: 받은 요청을 적고 정해 둔 답을 줌."""
    seen: list = []
    token = "tok-12345678"

    def log_message(self, *a):
        pass

    def _go(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n)
        body = json.loads(raw) if raw else None
        Up.seen.append((self.command, self.path, body, {k: self.headers.get(k) for k in ("Cookie", "X-Project", "X-GS-Token")}))
        code, out, ctype = 200, {"ok": True}, "application/json"
        p = self.path
        if p == "/":
            out, ctype = f'<html><head><meta name="gs-token" content="{Up.token}"><title>SwTS Test Dashboard</title></head></html>', "text/html"
        elif p == "/api/version":
            out = {"app": "gitstudio", "version": "0.2.0"}
        elif p == "/api/plan":
            out = PLAN
        elif p == "/api/trace":
            out = TRACE
        elif p == "/api/audit":
            out = AUDIT
        elif p == "/api/sup":
            out = SUP
        elif p == "/api/sup/CR-002":
            out = REC
        elif p == "/api/sup/CR-404":
            code, out = 400, {"error": "CR-404 없음"}
        elif p == "/api/run" and not (body or {}).get("spec"):
            code, out = 400, {"ok": False, "message": "spec 경로 필요"}
        elif p == "/api/me" and "mtg_session" not in (self.headers.get("Cookie") or ""):
            code, out = 401, {"error": "로그인이 필요합니다."}
        elif p.endswith("/record.md"):
            out, ctype = "# 주간 회의\n\n- 결정: 한계 80 µA", "text/markdown"
        elif p.startswith("/api/") and self.command == "POST" and self.headers.get("X-GS-Token") is not None and self.headers.get("X-GS-Token") != Up.token:
            code, out = 403, {"error": "화면을 새로 고치세요"}
        elif p == "/api/log":
            out = {"commits": [], "limit": body.get("limit")}
        data = out.encode("utf-8") if isinstance(out, str) else json.dumps(out).encode("utf-8")
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    do_GET = do_POST = _go


class RoutesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.up = serve(Up)
        port = cls.up.server_address[1]
        alm = launcher.AlmManager.__new__(launcher.AlmManager); alm.port = port; alm.port_open = lambda: True
        cls.on = True
        tas = launcher.TasManager(None, port); tas.port_open = lambda: cls.on
        meet = launcher.MeetManager(None, port, port); meet.port_open = lambda: cls.on
        gs = launcher.GitStudioManager(None, port, port); gs.port_open = lambda: cls.on
        cls.gs = gs
        h = type("H", (launcher.Handler,), {"_login_needed": lambda self: cls.locked})
        h.alm, h.tas, h.meet, h.gitstudio, h.aod, h.aic = alm, tas, meet, gs, launcher.AodSite(None), launcher.AicSite(None)
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(h, directory=str(launcher.HERE)))
        cls.port = cls.srv.server_address[1]
        h.allowed_origins, h.allowed_hosts = {f"http://localhost:{cls.port}"}, {f"localhost:{cls.port}"}
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for s in (cls.srv, cls.up):
            s.shutdown(); s.server_close()

    def setUp(self):
        Up.seen.clear(); Up.token = "tok-12345678"; type(self).on = True; type(self).locked = False; self.gs._token = ""

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": f"localhost:{self.port}", "Cookie": "ecualm_sid=ok; mtg_session=abcdefgh1234; other=1", "X-Web-Desktop": "1", **({"Content-Type": "application/json"} if body is not None else {}), **(headers or {})}
        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
        r = c.getresponse(); data = r.read(); c.close()
        return r.status, json.loads(data or b"{}")

    def api(self):
        return [(m, p) for m, p, _, _ in Up.seen if p.startswith("/api/") and p != "/api/version"]

    def test_alm_schedule_trace_audit_records(self):
        code, j = self.req("GET", "/alm/plan?only=late&project=DADU")
        self.assertEqual((code, [t["id"] for t in j["tasks"]], Up.seen[-1][3]["X-Project"]), (200, ["T003"], "DADU"))
        self.assertEqual(Up.seen[-1][3]["Cookie"], "ecualm_sid=ok")                                    # only the ECU ALM sign-in goes along
        self.assertEqual(self.req("GET", "/alm/plan?only=everything")[1]["only"], "open")
        self.assertEqual([m["id"] for m in self.req("GET", "/alm/trace?stage=SWE1&rule=unallocated")[1]["missing"]], ["SWE1-1", "SWE1-2"])
        self.assertEqual(len(self.req("GET", "/alm/audit?sev=info&rule=lint:no_unit")[1]["findings"]), 60)
        self.assertEqual([r["id"] for r in self.req("GET", "/alm/records?kind=CR&open=1")[1]["records"]], ["CR-002"])
        code, j = self.req("GET", "/alm/record?id=CR-002")
        self.assertEqual((code, j["title"], "guide" in j), (200, "한계 변경", False))
        code, j = self.req("GET", "/alm/record?id=CR-404")
        self.assertEqual(code, 400); self.assertIn("없음", j["error"])                                 # ECU ALM's own answer comes through
        for bad in ("/alm/record?id=../state", "/alm/record", "/alm/records?kind=cr;x", "/alm/trace?stage=a/b", "/alm/audit?rule=a%20b", "/alm/audit?item=a/b"):
            self.assertEqual(self.req("GET", bad)[0], 400, bad)
        self.assertEqual(self.req("GET", "/alm/plan", headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual({p for _, p in self.api()}, {"/api/plan", "/api/trace", "/api/audit", "/api/sup", "/api/sup/CR-002", "/api/sup/CR-404"})      # read only, and only these

    def test_testautostudio_only_what_the_assistant_uses(self):
        self.assertEqual(self.req("GET", "/asst/tas/api/status")[0], 200)
        self.assertEqual(Up.seen[-1][3]["Cookie"], None)                                               # no sign-in of another tool is passed to it
        self.assertEqual(self.req("POST", "/asst/tas/api/run", {"spec": "C:/s.xlsx", "params": {}})[0], 200)
        self.assertEqual(Up.seen[-1][:3], ("POST", "/api/run", {"spec": "C:/s.xlsx", "params": {}}))
        code, j = self.req("POST", "/asst/tas/api/run", {})
        self.assertEqual((code, j["error"]), (400, "spec 경로 필요"))                                   # its own words come back as the error
        n = len(self.api())
        for method, path in (("POST", "/asst/tas/api/psw/on"), ("POST", "/asst/tas/api/relay/set"), ("POST", "/asst/tas/api/t32/download"), ("GET", "/asst/tas/api/file/content"), ("POST", "/asst/tas/api/status"),
                             ("GET", "/asst/tas/api/run"), ("GET", "/asst/tas/docs/x"), ("GET", "/asst/other/api/status")):
            self.assertEqual(self.req(method, path, {} if method == "POST" else None)[0], 404, path)   # power, relay, flashing, files: not for the assistant
        self.assertEqual(self.req("GET", "/asst/tas/api/status", headers={"X-Web-Desktop": ""})[0], 403)
        self.assertEqual(self.req("GET", "/asst/tas/api/status", headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.req("POST", "/asst/tas/api/stop", {}, {"Content-Type": "text/plain"})[0], 415)
        type(self).locked = True
        self.assertEqual(self.req("POST", "/asst/tas/api/stop", {})[0], 401)                           # changing needs the desktop sign-in; reading does not start anything
        self.assertEqual(self.req("GET", "/asst/tas/api/results")[0], 200)
        type(self).locked = False; type(self).on = False
        code, j = self.req("GET", "/asst/tas/api/status")
        self.assertEqual((code, j["off"]), (503, True)); self.assertIn("창을 먼저 여세요", j["error"])
        self.assertEqual(len(self.api()), n + 1)

    def test_meetings_of_the_signed_in_person(self):
        code, j = self.req("GET", "/asst/meet/api/me")
        self.assertEqual(code, 200); self.assertEqual(Up.seen[-1][3]["Cookie"], "mtg_session=abcdefgh1234")       # the meeting app's own sign-in, nothing else
        code, j = self.req("GET", "/asst/meet/api/me", headers={"Cookie": "ecualm_sid=ok"})
        self.assertEqual(code, 401); self.assertIn("회의 창에서 로그인", j["error"])
        code, j = self.req("GET", "/asst/meet/api/meetings/abc123-def/record.md")
        self.assertEqual((code, j["text"].split("\n")[0]), (200, "# 주간 회의"))
        self.assertEqual(self.req("GET", "/asst/meet/api/meetings/abc123-def")[0], 200)
        self.assertEqual(self.req("POST", "/asst/meet/api/meetings", {"title": "주간"})[0], 200)
        for method, path in (("POST", "/asst/meet/api/login"), ("POST", "/asst/meet/api/signup"), ("POST", "/asst/meet/api/meetings/abc123-def/summary"), ("GET", "/asst/meet/api/meetings/abc123-def/files/abcdef12"),
                             ("GET", "/asst/meet/api/meetings/../config")):
            self.assertEqual(self.req(method, path, {} if method == "POST" else None)[0], 404, path)
        self.assertEqual(launcher.meet_cookie("a=1; mtg_session=tok_en-12345; b=2"), "mtg_session=tok_en-12345")
        self.assertEqual(launcher.meet_cookie("xmtg_session=nope12345; ecualm_sid=ok"), "")

    def test_gitstudio_commands_and_what_is_left_out(self):
        code, j = self.req("POST", "/asst/gitstudio/state", {"repo": "C:/r"})
        self.assertEqual(code, 200); self.assertEqual((Up.seen[-1][1], Up.seen[-1][2], Up.seen[-1][3]["X-GS-Token"]), ("/api/state", {"repo": "C:/r"}, "tok-12345678"))
        self.req("POST", "/asst/gitstudio/push", {"repo": "C:/r", "force": True, "tags": True, "branch": "main"})
        self.assertEqual(Up.seen[-1][2], {"repo": "C:/r", "branch": "main"})                           # a forced push cannot be asked for
        self.req("POST", "/asst/gitstudio/commit", {"repo": "C:/r", "message": "CR-002 한계", "amend": True, "push": True})
        self.assertEqual(Up.seen[-1][2], {"repo": "C:/r", "message": "CR-002 한계"})
        for n, want in ((5000, 100), ("7", 30), (True, 30), (12, 12)):
            self.assertEqual(self.req("POST", "/asst/gitstudio/log", {"limit": n})[1]["limit"], want, n)
        for op in ("reset", "discard", "revert", "branch.delete", "tag.delete", "stash.op", "diff", "hunk", "config.set", "repo.clone", "fs.list", "alm.transition", "pr.create", "shutdown", "merge", "rebase", "cherrypick"):
            self.assertEqual(self.req("POST", "/asst/gitstudio/" + op, {})[0], 404, op)                # no code contents, nothing that throws work away
        self.assertEqual(self.req("GET", "/asst/gitstudio/state")[0], 404)
        Up.token = "tok-after-restart"                                                                  # GitStudio was restarted: the token is read again once
        self.assertEqual(self.req("POST", "/asst/gitstudio/fetch", {})[0], 200)
        self.assertEqual(Up.seen[-1][3]["X-GS-Token"], "tok-after-restart")
        type(self).locked = True
        self.assertEqual(self.req("POST", "/asst/gitstudio/pull", {})[0], 401)
        self.assertEqual(self.req("POST", "/asst/gitstudio/log", {})[0], 200)
        self.assertEqual({k for k, (change, _) in launcher.GITSTUDIO_OPS.items() if change}, {"fetch", "pull", "push", "stage", "commit", "checkout", "branch.create"})


SCRIPT = r"""
const vm = require('node:vm'), { src, voice } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const calls = [], reply = new Map(), out = {};
const SPECS = ['C:\\ts\\SwTS_Battery.xlsx', 'C:\\ts\\SwTS_Motor.xlsx', 'D:\\old\\SwTS_Motor.xlsx'];
const STATE = { status: { branch: 'feat/cr-002', upstream: 'origin/feat/cr-002', ahead: 2, behind: 0, staged: [{ path: 'a.c', code: 'M' }], unstaged: [{ path: 'b.c', code: 'M' }, { path: 'n.txt', code: '?' }], conflicts: [], state: '' },
  refs: { branches: [{ name: 'main' }, { name: 'feat/cr-002', current: true }], remote_branches: [{ name: 'origin/main' }], remotes: [{ name: 'origin' }], stashes: [] }, identity: { name: 'Lee', email: 'l@x' }, alm_ids: ['CR-002'], default_base: 'main' };
const routes = {
  '/alm/status': () => ({ reachable: true, current: 'DADU', projects: [{ id: 'DADU' }] }),
  '/alm/plan': () => ({ metrics: { next_milestone: { name: 'A 샘플', date: '2027-03-08' } }, counts: { tasks: 28, late: 10 }, tasks: [{ id: 'T003' }], more: 4 }),
  '/alm/trace': () => ({ summary: { coverage: 74.6, defects: 422 }, suspect_links: 3, missing: [], more: 0 }),
  '/alm/audit': () => ({ summary: { errors: 220, warnings: 413 }, findings: [], more: 0 }),
  '/alm/records': () => ({ records: [{ id: 'CR-002' }], more: 0, counts: {} }),
  '/alm/record': () => ({ id: 'CR-002', title: '한계 변경', status: 'submitted', status_label: '접수' }),
  '/asst/tas/api/status': () => ({ connected: out.t32 || false, running: out.running || false, spec: SPECS[0], last_run: 'R1' }),
  '/asst/tas/api/device_status': () => ({ devices: [{ id: 't32', name: 'Trace32', connected: out.t32 || false }, { id: 'psu', name: 'Power Supply', connected: false }], power_status: { psu_voltage: 13.5 } }),
  '/asst/tas/api/specs': () => ({ current: 'C:\\ts', specs: SPECS }),
  '/asst/tas/api/accumulated': () => ({ tcs: [{ tc_id: 'TC-1', status: 'PASS', elapsed_sec: 1 }, { tc_id: 'TC-2', status: 'FAIL', elapsed_sec: 2 }, { tc_id: 'TC-3', status: 'SKIP', elapsed_sec: 0 }] }),
  '/asst/tas/api/results': () => { if (out.none) throw new Error('결과 없음'); return { result: { run_id: 'R1', started_at: 't', total_elapsed_sec: 3, summary: { pass: 1, fail: 1 }, big: 'x'.repeat(9999) } }; },
  '/asst/tas/api/history': () => ({ history: Array.from({ length: 40 }, (_, i) => ({ run_id: 'R' + i, success: true })) }),
  '/asst/tas/api/run': b => ({ ok: true, message: '실행 시작' }), '/asst/tas/api/stop': () => ({ message: '중단 요청 전송됨' }),
  '/asst/gitstudio/config.get': () => ({ repos: out.repos || [{ name: 'dadu-sw', path: 'C:\\w\\dadu-sw' }, { name: 'tools', path: 'C:\\w\\tools' }], active: 'C:\\w\\dadu-sw' }),
  '/asst/gitstudio/state': () => JSON.parse(JSON.stringify(out.state || STATE)),
  '/asst/gitstudio/log': () => ({ commits: [{ sha: 'a'.repeat(40), time: 1798440190, author: 'Lee', subject: 'CR-002 한계', refs: [{ name: 'main' }], alm: ['CR-002'] }] }),
  '/asst/gitstudio/commit.detail': () => ({ sha: 'b'.repeat(40), time: 1798440190, author: 'Lee', message: 'CR-002 한계\n\n본문', files: [{ code: 'M', path: 'a.c' }], alm: ['CR-002'] }),
  '/asst/gitstudio/commit': () => ({ ok: true, sha: 'c'.repeat(40) }),
  '/asst/meet/api/me': () => ({ user: { username: 'lee', displayName: '이' } }),
  '/asst/meet/api/meetings': b => (b ? { meeting: { id: 'm-new-0001', title: b.title, code: 'abc-defg-hij' } } : { meetings: [{ id: 'm-000001', title: '주간', status: 'ended', code: 'aaa-bbbb-ccc', hostName: '이', createdAt: '2026-12-28T01:00:00Z', summaryStatus: 'done' }] }),
  '/asst/meet/api/meetings/m-000001/record.md': () => ({ text: '# 주간 회의록\n\n- 결정: 80 µA' }),
};
const asstJSON = async (url, body) => { const p = url.split('?')[0]; calls.push([p, url.includes('?') ? url.split('?')[1] : '', body]); const f = routes[p]; if (!f) return { ok: true, output: 'done' }; return f(body); };
const ctx = vm.createContext({ console, JSON, Object, Math, String, Promise, Error, URLSearchParams, encodeURIComponent, asstJSON,
  asstQ: o => { const q = new URLSearchParams(Object.entries(o).filter(([, v]) => v)).toString(); return q ? '?' + q : ''; },
  asstAlm: async p => p || 'DADU', asstAlmSrc: (pj, w) => `ECU ALM ${pj} · ${w}`, asstWhen: t => 'T' + (typeof t === 'number' ? t : String(t).slice(0, 10)),
  asstClip: (v, n = 10000) => (String(v).length > n ? String(v).slice(0, n) + ' …(잘림)' : String(v)), localStorage: { getItem: k => (k === 'voice-history.v1' ? voice : null) } });
vm.runInContext(src + ';globalThis.E = ASST_EXEC; globalThis.P = ASST_PREVIEW;', ctx);
const E = ctx.E, P = ctx.P, no = p => Promise.resolve().then(p).then(() => 'ok', e => e.message), last = () => calls[calls.length - 1];
(async () => {
  let r = await E['alm.schedule']({ only: 'late' }); out.schedule = [r.project, r._summary, r.note, r.source, last()[1]];
  r = await E['alm.trace']({ stage: 'SWE1', project: 'P2' }); out.trace = [r.project, r._summary, last()[1]];
  r = await E['alm.audit']({ rule: 'lint:no_unit' }); out.audit = [r._summary, last()[1]];
  r = await E['alm.records']({ kind: 'CR', open: 'yes' }); out.records = [r._summary, r.source, last()[1]];
  r = await E['alm.record']({ id: 'CR-002' }); out.record = [r._summary, r.source];
  r = await E['tas.status'](); out.tas_status = [r.running, r.t32_connected, r.devices.length, r.power.voltage, r._summary];
  r = await E['tas.specs'](); out.tas_specs = [r.specs, r.folder];
  r = await E['tas.results'](); out.tas_results = [r.tcs.map(t => t.tc), r.counts, r.last_run, r._summary];
  out.none = true; r = await E['tas.results'](); out.tas_noresult = r.last_run; out.none = false;
  r = await E['tas.history'](); out.tas_history = [r.runs.length, r.runs[0].run_id]; out.tas_stop = (await E['tas.stop']())._summary;
  out.spec = [await no(() => E['tas.run']({ spec: 'SwTS_Battery.xlsx' })), last()[2], await no(() => E['tas.run']({ spec: 'swts_battery', tcs: ['TC-2'] })), last()[2].tc_filter,
              await no(() => E['tas.run']({ spec: 'SwTS_Motor.xlsx' })), await no(() => E['tas.run']({ spec: 'C:\\Windows\\x.xlsx' })), await no(() => E['tas.run']({ spec: 'D:\\old\\SwTS_Motor.xlsx' }))];
  r = await P['tas.run']({ spec: 'SwTS_Battery.xlsx', tcs: ['TC-2'] }); out.run_card = r.lines;
  out.t32 = true; out.run_card_live = (await P['tas.run']({ spec: 'SwTS_Battery.xlsx' })).lines[3]; out.running = true; out.run_busy = await no(() => P['tas.run']({ spec: 'SwTS_Battery.xlsx' }));
  out.stop_card = (await P['tas.stop']()).lines[0]; out.running = false; out.t32 = false; out.stop_idle = (await P['tas.stop']()).lines[0];
  r = await E['gitstudio.repos'](); out.repos_out = [r.repos.map(x => [x.name, x.active]), r._summary];
  r = await E['gitstudio.state']({}); out.git_state = [r.repo, r.branch, r.staged, r.changed, r.branches.map(b => b.name), r.remotes, r.committer, r._summary, last()[2]];
  out.git_repo = [await no(() => E['gitstudio.state']({ repo: 'tools' })), last()[2].repo, await no(() => E['gitstudio.state']({ repo: 'nope' }))];
  r = await E['gitstudio.log']({ grep: 'CR-002' }); out.git_log = [r.commits[0].sha, r.commits[0].alm, last()[2]];
  r = await E['gitstudio.show']({ sha: 'bbbbbbbbbb' }); out.git_show = [r.sha, r.files, r._summary];
  await E['gitstudio.stage']({}); out.stage_all = last()[2].paths; await E['gitstudio.stage']({ path: 'b.c' }); out.stage_one = last()[2].paths; out.stage_bad = await no(() => E['gitstudio.stage']({ path: 'a.c' }));
  r = await E['gitstudio.commit']({ message: 'CR-002 한계' }); out.commit = [r.sha, last()[0], last()[2]];
  await E['gitstudio.push']({}); out.push = [last()[0], last()[2]]; await E['gitstudio.checkout']({ branch: 'main' }); out.checkout = last()[2]; await E['gitstudio.branch']({ name: 'feat/x' }); out.branch = last()[2];
  out.cards = { commit: await P['gitstudio.commit']({ message: 'CR-002 한계' }), push: (await P['gitstudio.push']({})).lines, pull: (await P['gitstudio.pull']({})).lines, checkout: await P['gitstudio.checkout']({ branch: 'main' }),
    branch: await P['gitstudio.branch']({ name: 'feat/x' }), stage: (await P['gitstudio.stage']({})).lines, fetch: (await P['gitstudio.fetch']({})).lines };
  out.refused = [await no(() => P['gitstudio.checkout']({ branch: 'gone' })), await no(() => P['gitstudio.checkout']({ branch: 'feat/cr-002' })), await no(() => P['gitstudio.branch']({ name: 'main' }))];
  out.state = JSON.parse(JSON.stringify(STATE)); Object.assign(out.state.status, { staged: [], ahead: 0, upstream: '' }); out.state.refs.remotes = [];
  out.refused.push(await no(() => P['gitstudio.commit']({ message: 'x' })), await no(() => P['gitstudio.pull']({})), await no(() => P['gitstudio.push']({})), await no(() => P['gitstudio.fetch']({})));
  out.state = null; out.repos = []; out.no_repo = await no(() => E['gitstudio.state']({})); out.repos = null;
  r = await E['meet.list'](); out.meet = [r.signed_in, r.meetings[0].id, r.meetings[0].record, r._summary];
  r = await E['meet.record']({ id: 'm-000001' }); out.meet_record = [r.record.split('\n')[0], r._summary];
  r = await E['meet.create']({ title: '설계 검토' }); out.meet_create = [r.id, r.code, last()[2], (await P['meet.create']({ title: '설계 검토' })).lines.slice(0, 2)];
  r = E['voice.list'](); out.voice = [r.conversations.map(c => [c.id, c.title, c.lines]), r._summary];
  r = E['voice.read']({ id: 'c2' }); out.voice_read = [r.title, r.lines.map(l => [l.speaker, l.text]), r.more];
  r = E['voice.read']({ id: 'c1' }); out.voice_long = [r.lines.length, r.more, r.lines[r.lines.length - 1].text];
  out.voice_bad = [await no(() => E['voice.read']({ id: 'zz' })), await no(() => E['voice.read']({ id: 'constructor' }))];
  out.posts = [...new Set(calls.filter(c => c[2] !== undefined).map(c => c[0]))].sort();
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
"""


@unittest.skipUnless(NODE, "node 가 없음")
class ToolsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        a, b, c = HTML.index("// ---- TestAutoStudio · GitStudio · 회의 · 음성 기록: 런처의"), HTML.index("const ASST_PREVIEW = {"), HTML.index("// ECU ALM 에이전트에게 맡기고")
        voice = {"convs": {"c1": {"title": "긴 대화", "updatedAt": 2000, "count": 500}, "c2": {"title": "짧은 대화", "updatedAt": 3000, "count": 2}},
                 "parts": {"p2": {"conv": "c1", "n": 1, "lines": [{"at": 2, "sp": 1, "t": f"뒤 {i} " + "가" * 60} for i in range(250)]},
                           "p1": {"conv": "c1", "n": 0, "lines": [{"at": 1, "sp": 0, "t": f"앞 {i}"} for i in range(250)]},
                           "p3": {"conv": "c2", "n": 0, "lines": [{"at": 5, "sp": 0, "t": "고친 문장", "raw": "원래 문장"}, {"at": 6, "sp": 1, "raw": "받아쓴 그대로"}]}}}
        r = subprocess.run([NODE, "-e", SCRIPT], input=json.dumps({"src": HTML[a:c], "voice": json.dumps(voice)}), capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert r.returncode == 0, r.stderr[-3000:]
        cls.o = json.loads(r.stdout)
        assert a < b < c

    def test_ecu_alm_reads(self):
        o = self.o
        self.assertEqual(o["schedule"], ["DADU", "일 28 · 늦음 10 · 다음 마일스톤 A 샘플 2027-03-08", "4건은 싣지 않았습니다 (only 로 좁혀 다시 읽으세요)", "ECU ALM DADU · 일정", "only=late&project=DADU"])
        self.assertEqual(o["trace"], ["P2", "커버리지 74.6% · 빠진 연결 422 · suspect 3", "stage=SWE1&project=P2"])
        self.assertEqual(o["audit"], ["오류 220 · 경고 413", "rule=lint%3Ano_unit&project=DADU"])
        self.assertEqual(o["records"], ["1건", "ECU ALM DADU · CR 기록", "kind=CR&open=1&project=DADU"])
        self.assertEqual(o["record"], ["한계 변경 · 접수", "ECU ALM DADU · CR-002"])

    def test_testautostudio(self):
        o = self.o
        self.assertEqual(o["tas_status"], [False, False, 2, 13.5, "대기 · 연결된 장비 0/2"])
        self.assertEqual(o["tas_specs"], [["SwTS_Battery.xlsx", "SwTS_Motor.xlsx", "SwTS_Motor.xlsx"], "C:\\ts"])
        self.assertEqual(o["tas_results"][0], ["TC-2", "TC-3", "TC-1"])                                  # failures first
        self.assertEqual(o["tas_results"][1:], [{"FAIL": 1, "SKIP": 1, "PASS": 1}, {"run_id": "R1", "started_at": "t", "elapsed_sec": 3, "summary": {"pass": 1, "fail": 1}}, "FAIL 1 · SKIP 1 · PASS 1"])
        self.assertIsNone(o["tas_noresult"]); self.assertEqual(o["tas_history"], [30, "R39"]); self.assertEqual(o["tas_stop"], "중단 요청 전송됨")
        ok, body, ok2, tcs, twice, outside, by_path = o["spec"]
        self.assertEqual((ok, body, ok2, tcs, by_path), ("ok", {"spec": "C:\\ts\\SwTS_Battery.xlsx", "params": {}}, "ok", ["TC-2"], "ok"))      # the name is turned into the path the tool knows
        self.assertIn("여럿", twice); self.assertIn("사양이 없습니다", outside)                           # never a path the tool did not list
        self.assertEqual(o["run_card"][:3], ["사양: C:\\ts\\SwTS_Battery.xlsx", "TC 1개만: TC-2", "장비: Trace32 끊김 · Power Supply 끊김"])
        self.assertIn("정적 검사", o["run_card"][3]); self.assertIn("실제 장비", o["run_card_live"]); self.assertIn("이미 시험이 실행 중", o["run_busy"])
        self.assertIn("멈춥니다 (SwTS_Battery.xlsx)", o["stop_card"]); self.assertIn("실행 중인 시험이 없습니다", o["stop_idle"])

    def test_gitstudio(self):
        o = self.o
        self.assertEqual(o["repos_out"], [[["dadu-sw", True], ["tools", False]], "2개 · 지금 dadu-sw"])
        repo, branch, staged, changed, branches, remotes, who, summary, sent = o["git_state"]
        self.assertEqual((repo, branch, staged, changed, branches, remotes, who), ("dadu-sw", "feat/cr-002", ["M a.c"], ["M b.c", "? n.txt"], ["main", "feat/cr-002"], ["origin"], "Lee <l@x>"))
        self.assertEqual((summary, sent), ("feat/cr-002 · 스테이지 1 · 바뀜 2 · 앞섬 2", {"repo": "C:\\w\\dadu-sw"}))
        self.assertEqual(o["git_repo"][:2], ["ok", "C:\\w\\tools"]); self.assertIn("nope 저장소가 없습니다", o["git_repo"][2])
        self.assertEqual(o["git_log"], ["aaaaaaaaaa", ["CR-002"], {"repo": "C:\\w\\dadu-sw", "limit": 30, "grep": "CR-002", "author": "", "path": ""}])
        self.assertEqual(o["git_show"], ["bbbbbbbbbb", ["M a.c"], "CR-002 한계"])
        self.assertEqual((o["stage_all"], o["stage_one"]), (["b.c", "n.txt"], ["b.c"])); self.assertIn("바뀐 파일이 아닙니다", o["stage_bad"])
        self.assertEqual(o["commit"], ["cccccccccc", "/asst/gitstudio/commit", {"repo": "C:\\w\\dadu-sw", "message": "CR-002 한계"}])
        self.assertEqual(o["push"], ["/asst/gitstudio/push", {"repo": "C:\\w\\dadu-sw"}])
        self.assertEqual((o["checkout"], o["branch"]), ({"repo": "C:\\w\\dadu-sw", "name": "main"}, {"repo": "C:\\w\\dadu-sw", "name": "feat/x", "checkout": True}))
        c = o["cards"]
        self.assertEqual(c["commit"]["after"], "CR-002 한계")
        self.assertEqual(c["commit"]["lines"][:4], ["저장소: dadu-sw · 브랜치 feat/cr-002", "커밋하는 사람: Lee <l@x>", "커밋할 파일 1개:", "M a.c"])
        self.assertIn("스테이지하지 않은 2개는 이 커밋에 들어가지 않습니다.", c["commit"]["lines"])
        self.assertEqual(c["push"][1], "feat/cr-002 → origin/feat/cr-002 (커밋 2개)"); self.assertIn("되돌리지 못합니다", c["push"][-1])
        self.assertIn("origin/feat/cr-002 → feat/cr-002", c["pull"][1]); self.assertIn("커밋하지 않은 변경이 3개", c["pull"][2])
        self.assertEqual((c["checkout"]["before"], c["checkout"]["after"], c["branch"]["after"]), ("feat/cr-002", "main", "feat/x"))
        self.assertEqual(c["stage"][1:4], ["스테이지할 파일 2개:", "b.c", "n.txt"]); self.assertEqual(c["fetch"][1], "원격: origin")
        gone, same, exists, nothing, no_up, no_remote, no_remote2 = o["refused"]
        for text, part in ((gone, "gone 브랜치가 없습니다"), (same, "이미 feat/cr-002"), (exists, "이미 있습니다"), (nothing, "스테이지한 파일이 없습니다"), (no_up, "연결된 원격 브랜치가 없어"), (no_remote, "원격이 없습니다"), (no_remote2, "원격이 없습니다")):
            self.assertIn(part, text)
        self.assertIn("열어 둔 저장소가 없습니다", o["no_repo"])

    def test_meetings_and_voice(self):
        o = self.o
        self.assertEqual(o["meet"], ["이", "m-000001", "done", "1개"])
        self.assertEqual(o["meet_record"], ["# 주간 회의록", "주간 회의록"])
        self.assertEqual(o["meet_create"], ["m-new-0001", "abc-defg-hij", {"title": "설계 검토"}, ["회의 제목: 설계 검토", "진행자: 이"]])
        self.assertEqual(o["voice"], [[["c2", "짧은 대화", 2], ["c1", "긴 대화", 500]], "2개"])                # newest first
        self.assertEqual(o["voice_read"], ["짧은 대화", [[0, "고친 문장"], [1, "받아쓴 그대로"]], None])        # the corrected text where there is one
        n, more, tail = o["voice_long"]
        self.assertTrue(0 < n < 250 and more == 500 - n and tail.startswith("뒤 249"), (n, more, tail))        # the newest lines, within the size limit, and how many were left out
        for e in o["voice_bad"]:
            self.assertIn("대화가 없습니다", e)

    def test_only_changes_are_posted(self):
        self.assertEqual(self.o["posts"], ["/asst/gitstudio/branch.create", "/asst/gitstudio/checkout", "/asst/gitstudio/commit", "/asst/gitstudio/commit.detail", "/asst/gitstudio/config.get", "/asst/gitstudio/log",
                                           "/asst/gitstudio/push", "/asst/gitstudio/stage", "/asst/gitstudio/state", "/asst/meet/api/meetings", "/asst/tas/api/run", "/asst/tas/api/stop"])
        tools = {t for t in ("tas.run", "tas.stop", "gitstudio.fetch", "gitstudio.pull", "gitstudio.stage", "gitstudio.commit", "gitstudio.push", "gitstudio.checkout", "gitstudio.branch", "meet.create")}
        for t in tools:
            self.assertIn(f'{{ name: "{t}", kind: "change"', HTML, t)                                   # every one of them waits for the approval card
        for t in ("alm.schedule", "alm.trace", "alm.audit", "alm.records", "alm.record", "tas.status", "tas.results", "gitstudio.state", "gitstudio.log", "meet.list", "meet.record", "voice.list", "voice.read"):
            self.assertIn(f'{{ name: "{t}", kind: "read"', HTML, t)
        self.assertNotIn('"gitstudio/diff', HTML); self.assertNotIn('asstGit("diff"', HTML)             # code contents are not read


if __name__ == "__main__":
    unittest.main()
