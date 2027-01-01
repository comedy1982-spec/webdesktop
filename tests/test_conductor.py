"""총괄(AI 비서와 툴이 이어진 모습)과 AI 연결 창 테스트.

- index.html 의 CONDUCTOR-CORE 를 Node 로 따로 돌려, 비서가 알린 것이 그림에 그대로 옮겨지는지 확인
- 예전 ASPICE 총괄에서 만든 내용이 보이고 내려받아지는지, 저장된 AI 연결이 그대로 이어지는지 확인

python -m unittest discover -s tests
"""
from __future__ import annotations

import csv
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import launcher  # noqa: E402

HTML = (ROOT / "index.html").read_text(encoding="utf-8")


def between(a: str, b: str) -> str:
    i = HTML.index(a)
    return HTML[i:HTML.index(b, i)]


CORE = between("/* ASSISTANT-CORE-BEGIN", "/* ASSISTANT-CORE-END */") + between("/* CONDUCTOR-CORE-BEGIN", "/* CONDUCTOR-CORE-END */")

CASES = r"""
const names = { aod: "AllInOneDesign", diag: "DiagStudio", alm: "ECU ALM", aic: "AllInOneCode", dfmea: "SW DFMEA", safety: "안전 분석", utit: "UT/IT Studio", misra: "MISRA C 검사", tas: "TestAutoStudio", eol: "EOL 스튜디오", gitstudio: "GitStudio", meet: "회의", voice: "음성 기록" }, out = {};
const see = (evs, open) => condView(evs.reduce(condReduce, condStart("요청")), names, open);
const pick = v => ({ cards: v.cards.map(c => [c.n, c.k, c.sub]), st: v.stations.map(x => x[2]), flows: v.flows, tone: v.tone, status: v.status, alm: v.tools.alm.line, diag: v.tools.diag.line, now: Object.entries(v.tools).filter(([, t]) => t.now).map(([k]) => k), nums: Object.fromEntries(Object.entries(v.tools).map(([k, t]) => [k, t.nums.map(m => m.n)])) });
const plan = (...st) => ({ type: "plan", items: ["회로 읽기", "값 고치기", "보내기"].map((text, i) => ({ text, state: st[i] || "pending" })) });
const step = (n, tool, agent, what, state, summary) => ({ type: "step", n, tool, agent, what, state, summary });
out.idle = pick(condView(null, names, { alm: true }));
{ const st = (doing, from, to) => condRoll({ project: "DADU", done: 2, total: 14, next: { do: doing, from, to, say: "…", why: "" }, steps: [{ name: "SYS.1 → SYS.2", state: "done", done: 4, sources: 4 }, { name: "SYS.2 → SWE.1", state: "todo", done: 1, sources: 4, todo: 3, shared: { with: "HWE.1", count: 2 }, may_change: "SYS.2 → SYS.3 전개 뒤 달라질 수 있음" }, { name: "x", state: "new" }] });
  out.roll = st("derive", "SYS2", "SWE1"); out.roll_other = [st("recheck", "SYS1", "SYS2").ask, st("approve", "SYS2", "SWE1").ask, st("reply", "SYS1", "SYS2").ask, condRoll(null), condRoll({ error: "x" })];
  out.left = [condLeft({ name: "SYS.2 → HWE.1", sources: 467, todo: 122 }), condLeft({ name: "SYS.2 → HWE.1", sources: 467, todo: 0 }), condLeft({ of: "SYS.2", name: "x", sources: 5, todo: 1, shared: {}, may_change: "" })];      // 앞의 것: 이 말을 주지 않는 예전 ECU ALM
  out.roll_thin = (r => [r.rows[0].word, r.rows[0].note, r.rows[0].state, r.ask])(condRoll({ total: 1, done: 1, steps: [{ name: "SWE.2 → SWE.3", state: "done", done: 10, sources: 10, thin: ["SW 유닛 20건 중 20건에 로직이 없음"], redo: 10 }], next: { do: "redo", from: "SWE2", to: "SWE3", say: "…" } }));
  out.roll_person = condRoll({ total: 1, done: 0, steps: [], next: { do: "recheck", from: "SYS1", to: "SYS2", say: "…", suggested: 0 } }).ask; }
const a = [plan("running"), step(1, "diag.load", "diag", "회로로 진단 만들기", "waiting"), { type: "wait", agent: "DiagStudio", what: "회로로 진단 만들기" }];
out.wait = pick(see(a));
const b = [...a, { type: "wait" }, step(1, "diag.load", "diag", "회로로 진단 만들기", "running"), step(1, "diag.load", "diag", "회로로 진단 만들기", "done", "진단 13개"), plan("done", "running")];
out.mid = pick(see(b));
out.error = pick(see([...b, step(2, "diag.to_alm", "diag", "보내기", "error", "꺼져 있음"), plan("done", "error", "skipped"), { type: "halt", text: "여기서 멈췄습니다" }, { type: "final" }, { type: "end" }]));
out.sent = pick(see([...b, step(2, "diag.to_alm", "diag", "보내기", "done", "진단 13개"), plan("done", "done", "done"), { type: "final" }, { type: "end" }])).flows;
// ECU ALM 에이전트 안에서 묻는 승인: 단계는 running 이지만 사용자를 기다리는 중
out.inner = pick(see([step(1, "alm.ask", "alm", "ECU ALM 에이전트에게: 정리", "running"), { type: "wait", agent: "ECU ALM 에이전트", what: "링크 추가" }]));
out.noplan = pick(see([step(1, "alm.status", "alm", "ECU ALM 상태 확인", "done", "현재 프로젝트 DADU"), { type: "final" }, { type: "end" }]));
out.opened = [["aod.open", "AllInOneDesign 에서 DADU 설계 열기"], ["aod.open", "AllInOneDesign 에서 DADU 변경 반영"]].map(([t, w]) => see([step(1, t, "aod", w, "done")]).flows);
out.cut = see([{ type: "step", n: 1, tool: "alm.find", agent: "alm", what: "찾기", state: "running" }, { type: "end" }]).cards[0].k;
const many = [{ type: "plan", items: Array.from({ length: 9 }, (_, i) => ({ text: `할 일 ${i + 1}`, state: i < 6 ? "done" : i === 6 ? "running" : "pending" })) }];
const mv = see(many); out.slice = [condSlice(mv.cards).from, condSlice(mv.cards).list.length, condSlice(mv.cards.slice(0, 3)).list.length];
// 모든 도구와 이름이 실제로 있는지
out.unknown = COND_FLOWS.flatMap(f => f.by.filter(t => !Object.hasOwn(ASST_TOOLS, t)).concat([f.a, f.b].filter(x => !names[x])));
const by = f => ASST_AGENTS.filter(x => x.id !== "desktop" && f(x)).map(x => x.id).sort(), ids = l => l.map(t => t.id).sort();
out.agents = [ids(COND_TOOLS), by(x => !x.aside)]; out.side = [ids(COND_SIDE.filter(t => !t.own)), by(x => x.aside)]; out.all = ids(COND_ALL);        // 비서가 쓰는 툴은 모두 그림에. own 은 비서의 도구가 없는 것
out.own = ids(COND_SIDE.filter(t => t.own)); out.linked = ids(COND_SIDE.filter(t => t.alm));
{ const has = (n, tool, what, state, summary, more) => ({ ...step(n, tool, ASST_TOOLS[tool].agent, what, state, summary), ...more });
  const v = see([plan("running"), has(1, "tas.results", "마지막 실행의 결과 읽기", "done", "TC 12개 · FAIL 1"), plan("done", "running"), has(2, "gitstudio.log", "커밋 이력 읽기", "running")], { misra: true }), svg = condSvg(v, { names, kinds: { tas: "조회 4" } });
  out.tas = [v.cards[0].sub, v.tools.tas.line, v.tools.tas.nums.length, v.tools.gitstudio.now, v.status, v.flows.filter(Boolean).length, v.tools.misra.line, v.tools.utit.line];
  out.drawn = [COND_ALL.every(t => svg.includes(`data-app="${t.id}"`) && condList(v, { names }).includes(`data-app="${t.id}"`)), (svg.match(/비서는 창만 엽니다<\/text>/g) || []).length, /NaN|undefined/.test(svg)];
  // 아랫줄 툴에 넘긴 값은 그림의 선이 아니라 아래 목록에
  const m = see([has(1, "gitstudio.commit", "커밋하기", "done", "커밋함", { moves: [{ from: "alm", to: "gitstudio", what: "CR-003" }, { from: "alm", to: "dfmea", what: "SWE1-1" }] })]), g = condSvg(m, { names });
  out.sidemove = [m.moves.length, /NaN|undefined/.test(g), g.includes("CR-003</text>"), g.includes("SWE1-1</text>"), condMore(m, { names }).includes("CR-003")]; }
// 시험 툴: 비서가 결과를 보내면 ECU ALM 까지 색이 들어오고, 읽기만 하면 들어오지 않음. 되돌리면 되돌림으로
{ const v = (...l) => see(l.map(([t, state], i) => step(i + 1, t, ASST_TOOLS[t].agent, asstDescribe(t, {}), state, "합격 3 · 불합격 1"))), side = (...l) => { const x = v(...l).side; return [x.utit, x.tas]; };
  out.tests = [side(["utit.state", "done"], ["tas.runs", "done"]), side(["utit.run", "running"]), side(["utit.send", "done"], ["tas.send", "error"]), side(["tas.send", "done"])];
  const g = condSvg(v(["utit.send", "done"]), { names }); out.captions = [["비서가 돌리고 ECU ALM에 보내는 시험", "자기 화면에서 ECU ALM과 주고받는 툴", "연결 없이 비서가 쓰는 앱"].map(t => g.split(t).length - 1), /NaN|undefined/.test(g)];
  out.byknown = COND_SIDE.flatMap(t => (t.by || []).filter(x => !Object.hasOwn(ASST_TOOLS, x) || ASST_TOOLS[x].agent !== t.id)); }
// 글은 글자로만
const evil = "<img src=x onerror=alert(1)>\"'&", ev = see([{ type: "plan", items: [{ text: evil, state: "running" }] }, step(1, "alm.find", "alm", evil, "running"), { type: "wait", agent: evil, what: evil }]);
out.safe = [condSvg(ev, { names }), condList(ev, { names })].map(h => /<img|onerror=alert\(1\)>/.test(h.replace(/&lt;img[^<]*/g, "")));
out.fit = [condFit("가나다", 100, 13), condFit("가나다라마바사아자차카타파하", 60, 13).endsWith("…")];
const sample = condView(condSample(), names); out.sample = [sample.tone, sample.cards.length, sample.flows.filter(Boolean)];
// 예전 내용
const S = { need: "내 요구", sample: false, status: { "SYS.1": "ok" }, scripts: { "UT-001": "int a = 1;\n// \"x\", y" }, data: { "SYS.1": [{ id: "STK-001", title: "=HYPERLINK(1)", text: "a", links: [] }], "SWE.4": [{ id: "UT-001", title: "시험", text: "-절차", links: ["SWU-001", "SWU-002"], tool: "TRACE32", expected: "합격" }] } };
out.old = aspOld(S); out.csv = aspOldCsv(aspOld(S));
out.none = [aspOld(null), aspOld({}), aspOld({ data: {} }), aspOld({ sample: true, need: ASP_OLD_SAMPLE, scripts: {}, data: { "SYS.1": [{ id: "STK-001" }] } }), aspOld({ sample: false, data: { "SYS.1": "x" } })];
out.kept = [aspOld({ sample: true, need: "내가 쓴 요구", data: {} })?.need, aspOld({ sample: true, need: ASP_OLD_SAMPLE, scripts: { "UT-001": "code" }, data: {} })?.ns];
// ASPICE 전체 흐름: ECU ALM 의 조력자 지도를 그대로 옮김
{ const H = { project: true, groups: { spec: "요구 · 설계", verify: "검증" }, tools: [{ id: "aod", name: "AllInOneDesign", linked: true }, { id: "meet", name: "회의", linked: false }, { id: "newtool", name: "새 툴", linked: true }],
    steps: [{ id: "S5", group: "spec", name: "HWE.1 → HWE.2", aspice: "HWE.2", product: "HwDS", way: [{ name: "HWE.1 → HWE.2", state: "todo", done: 3, sources: 5, todo: 2 }],
              helpers: [{ kind: "judge", name: "블록 할당", state: "have" }, { kind: "lead", name: "보내기를 걸음으로", state: "none", note: "사람이 따로 함" },
                        { kind: "tool", name: "설계 받기", tool: "aod", state: "have", dir: "in", how: "비서 · 화면", takes: "<b>회로</b>", gives: "부품" }, { kind: "tool", name: "새 연결", tool: "newtool", state: "weird", takes: "a", gives: "b" }] },
            { id: "S0", group: "spec", name: "문서 받기", aspice: "SYS.1", product: "목록", way: [], helpers: [{ kind: "intake", name: "읽기", state: "have" }, { kind: "tool", name: "협의 기록", tool: "meet", state: "none", takes: "회의", gives: "답", note: "없음" }] },
            { id: "Z9", group: "other", name: "모르는 묶음", aspice: "?", product: "", helpers: [] }] };
  const v = condFlow(H, names), s = v.groups[0].steps[0];
  out.flow = { groups: v.groups.map(g => [g.id, g.steps.map(x => x.id)]), count: v.count, unlinked: v.unlinked, project: v.project, way: s.way, alm: s.alm,
               tools: s.tools.map(t => [t.app, t.open, t.name, t.state, t.word, t.dir, t.how]), none: [condFlow(null, names), condFlow({ steps: [] }, names), condFlow({ error: "x" }, names)] }; }
// 툴과 선의 설명: 그림의 선에서 받는 것 · 내는 것을 뽑고, 걸음별 내용은 ECU ALM 의 조력자 지도에서
{ const L = condLinks(), keys = L.map(l => l.key), v0 = condView(null, names, { aod: true }), svg = condSvg(v0, { names }), list = condList(v0, { names });
  out.links = { keys, ways: Object.fromEntries(L.map(l => [l.key, l.ways.map(w => `${w.from}>${w.to}:${w.what}`)])), own: L.filter(l => l.sent === "own").map(l => l.key), unknown: L.flatMap(l => [l.a, l.b]).filter(x => !names[x]) };
  const io = id => { const r = condIo(id); return [r.ins.map(x => `${x.from}:${x.what}`), r.outs.map(x => `${x.to}:${x.what}`)]; };
  out.io = { aod: io("aod"), diag: io("diag"), meet: io("meet"), alm: [condIo("alm").ins.length, condIo("alm").outs.length], line: [condIoLine(condIo("aod").outs), condIoLine([])] };
  out.info_drawn = [COND_ALL.every(t => svg.includes(`data-info="tool:${t.id}"`) && list.includes(`data-info="tool:${t.id}"`)), keys.every(k => svg.includes(`data-info="${k}"`)), COND_FLOWS.every((f, i) => list.includes(`data-info="flow:${i}"`)),
                    /NaN|undefined/.test(svg + list), COND_ALL.every(t => typeof t.about === "string" && t.about.length > 20), svg.includes("받음: 요구사항 · 블록 · 핀</text>") && svg.includes("받음: 요구사항 · 아키텍처</text>") && !svg.includes("받음: 없음</text>"),   // every tool of the picture takes something now: the safety analysis too
                    COND_ALL.every(t => svg.includes(`data-app="${t.id}"`))];
  const H = { project: true, groups: { spec: "요구 · 설계" }, tools: [{ id: "aod", name: "AllInOneDesign", linked: true, last: "2026-12-28 01:04" }, { id: "meet", name: "회의", linked: false }],
    steps: [{ id: "S5", group: "spec", name: "HWE.1 → HWE.2", aspice: "HWE.2", product: "HwDS", way: [], helpers: [{ kind: "judge", name: "블록 할당", state: "have" },
              { kind: "tool", name: "설계로 보내기", tool: "aod", state: "have", dir: "out", how: "비서 · 화면", takes: "HWE.1 · <b>HSI</b>", gives: "설계의 입력" }, { kind: "tool", name: "설계 받기", tool: "aod", state: "part", dir: "in", how: "화면", takes: "회로", gives: "부품", note: "일부만" },
              { kind: "tool", name: "부품값 · 공차 → 진단", tool: "diag", state: "have", dir: "in", how: "비서", takes: "부품값", gives: "임계값" }, { kind: "tool", name: "진단 · DTC", tool: "diag", state: "have", dir: "in", takes: "진단", gives: "DTC 제안" }] },
            { id: "S0", group: "spec", name: "문서 받기", aspice: "SYS.1", product: "목록", way: [], helpers: [{ kind: "tool", name: "협의 기록", tool: "meet", state: "none", takes: "회의", gives: "답", note: "없음" }] }] };
  const t = condInfo("tool:aod", v0, H, names), bare = condInfo("tool:aod", v0, null, names), hub = condInfo("tool:alm", v0, H, names), m = condInfo("tool:meet", v0, H, names), l = condInfo("flow:1", v0, H, names);
  const ran = see([step(1, "aod.send", "aod", "설계 결과를 ECU ALM 에", "done", "보냄")], {});
  out.info = { tool: [t.kind, t.name, t.does, t.open, t.line, t.last, t.read, t.alone, t.hub], ins: t.ins.map(x => [x.key, x.app, x.who, x.what]), outs: t.outs.map(x => [x.key, x.app, x.who, x.what]),
               rows: t.rows.map(r => [r.step, r.aspice, r.at, r.what, r.state, r.word, r.dir, r.how, r.takes, r.note]), bare: [bare.rows, bare.read, bare.ins.length, bare.outs.length, bare.about === t.about],
               hub: [hub.hub, hub.rows, hub.ins.length, hub.outs.length], meet: [m.alone, m.ins.length + m.outs.length, m.rows.map(r => [r.what, r.state])],
               link: [l.kind, l.title, l.label, l.ways, l.sent, l.state, l.idle, l.rows.map(r => r.what)], part: [condInfo("flow:3", v0, H, names).rows.map(r => r.what), condInfo("flow:4", v0, H, names).rows.map(r => r.what)],
               side: [condInfo("side:misra", v0, H, names).sent, condInfo("side:misra", v0, H, names).title, condInfo("side:utit", v0, null, names).rows, condInfo("side:eol", v0, H, names).ways.length],
               ran: [condInfo("flow:1", ran, null, names).state, condInfo("flow:1", ran, null, names).idle, condInfo("flow:5", ran, null, names).state],
               bad: [condInfo("tool:nope", v0, H, names), condInfo("flow:99", v0, H, names), condInfo("side:meet", v0, H, names), condInfo("", v0, H, names), condInfo("tool:aod", null, null).name] }; }
// 단계별 조력의 V 그림: 왼쪽 요구 · 설계, 오른쪽은 짝의 검증, 아래는 지원
{ const mk = (id, group, hs) => ({ id, group, name: id + " 걸음", aspice: "A-" + id, product: "P", way: [], helpers: hs });
  const hv = (n, st, tool) => ({ kind: tool ? "tool" : "judge", name: n, state: st, ...(tool ? { tool, takes: "i", gives: "o" } : { gives: n + " 결과" }) });
  const R = { project: false, groups: { spec: "요구 · 설계", verify: "검증", support: "지원" }, kinds: { judge: "판단" }, tools: [{ id: "aod", name: "AllInOneDesign", linked: true }],
    steps: [...["S0", "S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"].map((id, i) => mk(id, "spec", [hv("가", "have"), hv("나", i === 3 ? "none" : "have"), ...(i === 5 ? [hv("받기", "part", "aod"), hv("보내기", "have", "aod")] : [])])),
            ...["V1", "V2", "V3", "V4", "V5"].map(id => mk(id, "verify", [hv("값", "have")])), ...["X1", "X2"].map(id => mk(id, "support", [hv("지원", "have")])), mk("V9", "verify", [])] };
  const f = condFlow(R, names), g = condV(f), svg = condVSvg(g, { pick: "S3" }), all = [...g.left, ...g.right, ...g.support];
  out.vee = { rows: g.rows, left: g.left.map(n => [n.id, n.row]), right: g.right.map(n => [n.id, n.top, n.row, n.pairs.map(q => `${q.left}:${q.label}`)]), by: g.left.map(n => n.by.map(b => `${b.step}:${b.label}`)), support: g.support.map(n => n.id),
              s3: [g.left[3].have, g.left[3].part, g.left[3].none, g.left[3].does, g.left[3].gaps], s5: [g.left[5].have, g.left[5].part, g.left[5].none, g.left[5].tools, g.left[5].gaps.map(x => x.name)],
              drawn: [all.every(n => svg.includes(`data-step="${n.id}"`)), /NaN|undefined/.test(svg), (svg.match(/class="vn on"/g) || []).length, (svg.match(/class="vp"/g) || []).length, ["VAL.1", "SYS.5", "SYS.4", "HWE.4", "HWE.3"].every(l => svg.includes(`>${l}</text>`)), (svg.match(/시험으로 확인/g) || []).length >= 5, svg.includes(">아직 없음 1</text>"), svg.includes(">일부 1</text>"), svg.includes(">모두 이어짐</text>"),
                       svg.includes("ECU ALM: 가, 나</text>") && svg.includes("툴: AllInOneDesign</text>") && svg.includes("툴: 없음</text>")],
              none: [condV(null), condVSvg(condV(condFlow({ steps: [mk("Q1", "odd", [])], groups: { odd: "기타" } }, names))).includes('data-step="Q1"')], row: f.groups[0].steps[0].alm.rows[0] }; }
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(shutil.which("node"), "Node.js 가 없음")
class ConductorCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "c.js"
            f.write_text(CORE + CASES, encoding="utf-8")
            r = subprocess.run(["node", str(f)], capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert r.returncode == 0, r.stderr[-1500:]
        cls.o = json.loads(r.stdout)

    def test_the_roll_out_of_the_project_and_its_next_step(self):
        r = self.o["roll"]
        self.assertEqual((r["done"], r["ask"], [d["state"] for d in r["dots"]]), ("2 / 14단계", "SYS.2 → SWE.1 전개해줘", ["done", "todo", "empty"]))
        self.assertIn("SYS.2 4건 중 3건 남음 (2건은 HWE.1 에도 감) · SYS.2 → SYS.3 전개 뒤 달라질 수 있음", r["dots"][1]["tip"])
        self.assertEqual(self.o["left"], ["SYS.2 467건 중 122건 남음", "", "SYS.2 5건 중 1건 남음"])               # 무엇을 센 수인지
        self.assertEqual(self.o["roll_other"], ["SYS.1 → SYS.2 에서 바뀐 상위 내용을 반영해줘", "", "", None, None]); self.assertEqual(self.o["roll_person"], "")      # 고객 회신 · 승인은 사람이 하는 일이라 맡기지 않음
        body = between("function condRollMount(roll)", "function mountConductor(root")
        for word in ("/alm/rollout/", "approve", "fetch("):                            # 읽고 비서에게 말만 넘김: 여기서 만들거나 승인하지 않음
            self.assertNotIn(word, body)
        self.assertIn("ASST_ASK.get(w.pid)(text)", body)

    def test_the_whole_flow_of_aspice_comes_from_ecu_alm(self):
        f = self.o["flow"]
        self.assertEqual(f["groups"], [["spec", ["S5", "S0"]]])                                   # 아는 묶음만, ECU ALM 이 준 차례로
        self.assertEqual(f["count"], {"steps": 2, "tools": 3, "have": 1, "part": 0, "none": 2, "alm": 3, "missing": 1})
        self.assertEqual((f["unlinked"], f["project"], f["none"]), (["회의"], True, [None, None, None]))
        self.assertEqual(f["way"], [{"name": "HWE.1 → HWE.2", "state": "todo", "text": "HWE.1 → HWE.2 3/5 · 남은 HWE.1 2"}])
        rows = f["alm"].pop("rows")
        self.assertEqual(f["alm"], {"all": 2, "missing": [{"name": "보내기를 걸음으로", "state": "none", "note": "사람이 따로 함"}]})
        self.assertEqual([[r["name"], r["state"], r["word"]] for r in rows], [[r["name"], r["state"], r["word"]] for r in rows if r["word"] in ("이어짐", "일부", "아직 없음")])
        self.assertEqual(len(rows), 2)                                                        # ECU ALM 이 해 주는 것은 줄마다 (단계별 조력의 상세)
        # 웹 데스크톱에 있는 툴은 열 수 있고, 없는 툴은 이름만. 모르는 상태는 '아직 없음'
        self.assertEqual(f["tools"], [["aod", True, "AllInOneDesign", "have", "이어짐", "ECU ALM 으로", "비서 · 화면"], ["newtool", False, "새 툴", "none", "아직 없음", "", ""]])
        body = between("function condFlowMount(flow)", "function mountConductor(root")
        for word in ("fetch(", "/alm/rollout/", "POST"):                                          # 읽기만
            self.assertNotIn(word, body)
        self.assertIn('asstJSON("/alm/helpers"', body); self.assertIn("e(t.takes)", body); self.assertIn("e(t.gives)", body); self.assertIn('data-act="flow"', HTML)

    def test_the_digest_of_the_helper_map(self):
        j = {"steps": [{"id": "S3", "group": "spec", "name": "n" * 300, "aspice": "SYS.3", "product": "SysDS", "secret": "x", "way": [{"name": "SYS.2 → SYS.3", "state": "todo", "done": "4", "sources": 9, "todo": None, "extra": 1}, "bad"],
                        "helpers": [{"kind": "tool", "name": "설계 받기", "state": "have", "tool": "aod", "dir": "in", "how": "화면", "takes": "a  b", "gives": "c", "where": "hwpkg.import_package", "broken": True}, {"state": "odd"}, 7]}],
             "groups": {"spec": "요구 · 설계"}, "kinds": {"tool": "외부 도구"}, "tools": [{"id": "aod", "name": "AllInOneDesign", "does": "회로", "last": "2026-12-28 01:04", "linked": 1, "rows": [1, 2]}], "project": 1, "missing": ["x"], "count": {}}
        d = launcher.alm_helpers_digest(j)
        s = d["steps"][0]
        self.assertEqual((len(s["name"]), set(s), s["way"]), (80, {"id", "group", "name", "aspice", "product", "way", "helpers"}, [{"name": "SYS.2 → SYS.3", "state": "todo", "done": 4, "sources": 9, "todo": 0}]))
        self.assertEqual(s["helpers"][0], {"kind": "tool", "name": "설계 받기", "state": "have", "tool": "aod", "dir": "in", "how": "화면", "takes": "a b", "gives": "c", "note": ""})      # 코드 위치는 넘기지 않음
        self.assertEqual((s["helpers"][1]["state"], len(s["helpers"])), ("none", 2))
        self.assertEqual((d["tools"], d["project"], set(d)), ([{"id": "aod", "name": "AllInOneDesign", "does": "회로", "last": "2026-12-28 01:04", "linked": True}], True, {"steps", "groups", "kinds", "tools", "project"}))
        self.assertEqual(launcher.alm_helpers_digest({})["steps"], [])

    def test_the_v_of_the_steps_and_what_helps_at_each(self):
        """단계별 조력의 V 그림: 요구 · 설계는 왼쪽에 차례로, 검증은 짝이 되는 걸음의 줄에, 지원은 아래 줄. 걸음마다 ECU ALM 이 해 주는 것 · 툴 · 덜 된 것."""
        v = self.o["vee"]
        self.assertEqual(v["left"], [[f"S{i}", i] for i in range(9)])
        # 검증 걸음은 ASPICE 의 짝이 되는 왼쪽 걸음의 줄에 걸쳐 놓임: V5 는 SYS.1 ↔ VAL.1, SYS.2 ↔ SYS.5, SYS.3 ↔ SYS.4 / V4 는 HWE.1 ↔ HWE.4, HWE.2 ↔ HWE.3
        self.assertEqual(v["right"], [["V1", 8, 8, ["S8:SWE.4"]], ["V2", 7, 7, ["S7:SWE.5"]], ["V3", 6, 6, ["S6:SWE.6"]], ["V4", 4, 5, ["S4:HWE.4", "S5:HWE.3"]],
                                      ["V5", 1, 3, ["S1:VAL.1", "S2:SYS.5", "S3:SYS.4"]], ["V9", 0, 0, []]])                # 모르는 검증 걸음은 빈 줄에, 선 없이
        self.assertEqual(v["by"], [[], ["V5:VAL.1"], ["V5:SYS.5"], ["V5:SYS.4"], ["V4:HWE.4"], ["V4:HWE.3"], ["V3:SWE.6"], ["V2:SWE.5"], ["V1:SWE.4"]])
        self.assertEqual([v["rows"], v["support"]], [9, ["X1", "X2"]])
        self.assertEqual(v["s3"], [1, 0, 1, ["가", "나"], [{"name": "나", "state": "none"}]])
        self.assertEqual(v["s5"], [3, 1, 0, ["AllInOneDesign"], ["AllInOneDesign: 받기"]])                                # 툴과 주고받는 것도 같이 셈
        self.assertEqual(v["drawn"], [True, False, 1, 8, True, True, True, True, True, True])     # 짝의 선 8개, 묶음 걸음 안에 프로세스 이름표
        self.assertEqual(v["none"], [None, True])                                             # 조력자 지도가 없으면 그림도 없음, 모르는 묶음은 아래 줄에
        self.assertEqual(v["row"], {"kind": "judge", "kindWord": "판단", "name": "가", "state": "have", "word": "이어짐", "takes": "", "gives": "가 결과", "note": ""})
        body = between("function condFlowMount(flow)", "function condInfoMount(")
        for word in ("condVSvg(G", "단계별 조력", 'closest("[data-step]")', "ECU ALM 이 해 주는 것", "같이 쓰는 툴", "시험으로 확인: ", "확인하는 것: "):
            self.assertIn(word, body)

    def test_what_a_tool_does_and_what_it_takes_and_gives(self):
        """툴마다 하는 일 한 줄과 받는 것 · 내는 것이 그림에 있고, ⓘ 와 선의 글이 설명을 엶. 설명의 걸음별 내용은 ECU ALM 의 조력자 지도에서 옴."""
        o = self.o
        L = o["links"]
        self.assertEqual(L["keys"], ["flow:0", "flow:1", "flow:2", "flow:3", "flow:4", "flow:5", "side:utit", "side:tas", "side:misra", "side:eol", "side:gitstudio"])
        self.assertEqual(L["ways"]["flow:1"], ["aod>alm:설계 결과 · 회로 진단", "alm>aod:요구사항 · 블록 · 핀"])          # ↔ 의 앞은 a → b, 뒤는 b → a
        self.assertEqual([L["ways"]["flow:3"], L["ways"]["side:utit"], L["ways"]["side:eol"]], [["aod>diag:부품값 · 공차"], ["alm>utit:유닛 · 시험", "utit>alm:결과"], ["alm>eol:HW 요구 · 설계 결과"]])
        self.assertEqual([L["own"], L["unknown"]], [["side:misra", "side:eol", "side:gitstudio"], []])                       # 비서가 대신 보내지 못하는 선
        self.assertEqual(o["io"]["aod"], [["alm:요구사항 · 블록 · 핀"], ["alm:설계 결과 · 회로 진단", "diag:부품값 · 공차"]])
        self.assertEqual(o["io"]["diag"], [["aod:부품값 · 공차", "alm:FTTI · 진단 사양"], ["alm:임계값 · DTC"]])   # ECU ALM hands the time and the specification down
        self.assertEqual([o["io"]["meet"], o["io"]["alm"], o["io"]["line"]], [[[], []], [9, 10], ["설계 결과 · 회로 진단, 부품값 · 공차", "없음"]])
        self.assertEqual(o["info_drawn"], [True, True, True, False, True, True, True])                                     # 설명을 여는 것이 툴 13개와 선 11개 모두에, 툴 상자는 전처럼 창을 엶
        i = o["info"]
        self.assertEqual(i["tool"], ["tool", "AllInOneDesign", "회로 · PCB 설계", True, "창이 열려 있음", "2026-12-28 01:04", True, False, False])
        self.assertEqual([i["ins"], i["outs"]], [[["flow:1", "alm", "ECU ALM", "요구사항 · 블록 · 핀"]], [["flow:1", "alm", "ECU ALM", "설계 결과 · 회로 진단"], ["flow:3", "diag", "DiagStudio", "부품값 · 공차"]]])
        self.assertEqual(i["rows"], [["S5", "HWE.2", "HWE.1 → HWE.2", "설계로 보내기", "have", "이어짐", "ECU ALM 에서", "비서 · 화면", "HWE.1 · <b>HSI</b>", ""],
                                     ["S5", "HWE.2", "HWE.1 → HWE.2", "설계 받기", "part", "일부", "ECU ALM 으로", "화면", "회로", "일부만"]])
        self.assertEqual(i["bare"], [None, False, 1, 2, True])                           # ECU ALM 에서 읽지 못해도 그림에 있는 것은 보임
        self.assertEqual([i["hub"], i["meet"]], [[True, None, 9, 10], [True, 0, [["협의 기록", "none"]]]])
        self.assertEqual(i["link"], ["link", "AllInOneDesign ↔ ECU ALM", "설계 결과 · 회로 진단 ↔ 요구사항 · 블록 · 핀",
                                     [{"from": "AllInOneDesign", "to": "ECU ALM", "what": "설계 결과 · 회로 진단"}, {"from": "ECU ALM", "to": "AllInOneDesign", "what": "요구사항 · 블록 · 핀"}], "asst", "", True, ["설계로 보내기", "설계 받기"]])
        self.assertEqual(i["part"], [["부품값 · 공차 → 진단"], ["진단 · DTC"]])                # DiagStudio 의 줄은 선에 맞게 나뉨
        self.assertEqual(i["side"], ["own", "ECU ALM ↔ MISRA C 검사", None, 1])
        self.assertEqual(i["ran"], ["done", False, ""])                                 # 이번 요청에서 오간 선만 '오갔다'
        self.assertEqual(i["bad"], [None, None, None, None, "aod"])
        m = between("function mountConductor(", "/* =========================================================\n   앱: AI 연결")
        for word in ('class="cold cflow cinfo"', "condInfoMount(", '"infoclose"', 'closest("[data-info]")'):
            self.assertIn(word, m)
        self.assertIn("ⓘ 나 선의 글을 누르면", m)
        self.assertIn('data-act="infoclose"', between("function condInfoMount(", "function mountConductor("))

    def test_how_far_every_stage_is(self):
        a, b, c = self.o["roll"]["rows"]
        self.assertEqual((a["name"], a["word"], a["done"], a["all"], a["pct"]), ("SYS.1 → SYS.2", "됨", 4, 4, 100))
        self.assertEqual((b["word"], b["pct"]), ("전개할 것 있음", round(b["done"] / b["all"] * 100)))
        self.assertIn("SYS.2 4건 중 3건 남음", b["note"])
        self.assertEqual(self.o["roll_thin"], ["됨 · 얇음", "SW 유닛 20건 중 20건에 로직이 없음", "done", ""])      # 건수는 찼어도 얇은 곳은 이유까지. 다시 쓰기는 초안을 지우는 일이라 비서에게 맡기지 않음
        self.assertIn("앞으로 만들어질 항목의 수가 아닙니다", between("function condRollMount(roll)", "function mountConductor(root"))
        self.assertEqual((c["word"], c["pct"]), ("상위가 비어 있음", 0))
        self.assertIn("시험 결과는 세지 않습니다", between("function condRollMount(roll)", "function mountConductor(root"))

    def test_every_tool_of_the_desktop_is_in_the_picture(self):
        self.assertEqual(*self.o["side"])                                          # 비서의 도구가 있는 앱은 '창만 엽니다'라고 하지 않음
        self.assertEqual(self.o["own"], ["eol", "misra"])
        self.assertEqual(self.o["linked"], ["eol", "gitstudio", "misra", "tas", "utit"])
        kinds = re.search(r"pending: \{([^}]*)\}", HTML)[1]                       # 웹 데스크톱이 말을 주고받는 툴 창
        self.assertEqual(set(re.findall(r"(\w+): \[\]", kinds)) - {"almwin"} - set(self.o["all"]), set())
        apps = between("const APPS = {", "\n};")
        for t in self.o["all"]:
            self.assertRegex(apps, rf"(?m)^\s*{t}: *\{{ name:")

    def test_tools_of_the_lower_row(self):
        self.assertEqual(self.o["tas"], ["TestAutoStudio · TC 12개 · FAIL 1", "TC 12개 · FAIL 1", 1, True, "GitStudio · 커밋 이력 읽기", 0, "창이 열려 있음", "아직 쓰지 않음"])
        self.assertEqual(self.o["drawn"], [True, 6, False])
        self.assertEqual(self.o["sidemove"], [2, False, False, True, True])

    def test_the_test_tools_reach_ecu_alm(self):
        self.assertEqual(self.o["tests"], [["", ""], ["now", ""], ["done", ""], ["", "done"]])      # 읽기 · 실패한 보내기는 오간 것이 아님
        self.assertEqual(self.o["captions"], [[1, 1, 1], False]); self.assertEqual(self.o["byknown"], [])

    def test_idle_shows_the_structure_only(self):
        o = self.o["idle"]
        self.assertEqual((o["cards"], o["st"], set(o["flows"]), o["now"]), ([], ["todo"] * 4, {""}, []))
        self.assertEqual((o["alm"], o["diag"]), ("창이 열려 있음", "창이 닫혀 있음"))

    def test_follows_what_the_assistant_reports(self):
        w = self.o["wait"]
        self.assertEqual((w["now"], w["tone"], w["st"][2]), (["diag"], "wait", "wait"))
        self.assertEqual(w["cards"][0][1:], ["wait", "승인을 기다리는 중"])
        self.assertEqual(w["cards"][2][1:], ["todo", "아직"])                    # 아직 하지 않은 일에는 툴을 적지 않음
        self.assertEqual(w["diag"], "승인: 회로로 진단 만들기")
        m = self.o["mid"]
        self.assertEqual((m["flows"], m["nums"]["diag"], m["cards"][0][2]), (["", "", "", "done", "", ""], [1], "DiagStudio · 진단 13개"))
        self.assertEqual(m["st"][2], "done")
        self.assertEqual(self.o["sent"], ["", "", "", "done", "done", ""])
        self.assertEqual(self.o["inner"]["alm"], "승인: 링크 추가")
        self.assertEqual((self.o["inner"]["tone"], self.o["inner"]["now"]), ("wait", ["alm"]))

    def test_failure_and_stop_are_told(self):
        e = self.o["error"]
        self.assertEqual((e["tone"], e["status"], e["st"][3]), ("err", "여기서 멈췄습니다", "err"))
        self.assertEqual([c[1] for c in e["cards"]], ["done", "err", "off"])
        self.assertEqual(e["flows"], ["", "", "", "done", "", ""])                  # 실패한 보내기는 오간 것이 아님
        self.assertEqual(self.o["cut"], "off")                                  # 끝났는데 '하는 중'으로 남지 않음

    def test_a_request_without_a_plan(self):
        o = self.o["noplan"]
        self.assertEqual((o["cards"], o["nums"]["alm"], o["alm"]), ([[1, "done", "ECU ALM · 현재 프로젝트 DADU"]], [1], "현재 프로젝트 DADU"))
        self.assertIn("끝났습니다", o["status"])

    def test_flows_light_only_when_data_moved(self):
        last, update = self.o["opened"]
        self.assertEqual((last[1], update[1]), ("", "done"))                    # 마지막 설계를 여는 것만으로는 ECU ALM 에서 온 것이 없음
        self.assertEqual(self.o["unknown"], [])
        self.assertEqual(*self.o["agents"])

    def test_text_is_only_text_and_fits(self):
        self.assertEqual(self.o["safe"], [False, False])
        self.assertEqual(self.o["fit"], ["가나다", True])
        self.assertEqual(self.o["slice"], [4, 5, 3])
        self.assertEqual(self.o["sample"], ["wait", 5, ["done", "now"]])

    def test_old_content_is_kept(self):
        old = self.o["old"]
        self.assertEqual(([s["id"] for s in old["stages"]], old["stages"][0]["state"], old["n"], old["ns"]), (["SYS.1", "SWE.4"], "승인됨", 2, 1))
        self.assertTrue(self.o["csv"].startswith("\ufeff"))
        rows = list(csv.reader(io.StringIO(self.o["csv"][1:], newline="")))
        self.assertEqual([len(r) for r in rows], [10] * 4)
        self.assertEqual(rows[1][5], "내 요구")
        self.assertEqual((rows[2][4], rows[3][5]), ("'=HYPERLINK(1)", "'-절차"))    # 엑셀이 수식으로 읽지 않게
        self.assertEqual((rows[3][6], rows[3][9]), ("SWU-001, SWU-002", 'int a = 1;\n// "x", y'))
        self.assertEqual(self.o["none"], [None] * 5)                             # 프로그램에 들어 있던 예시뿐이면 보일 것이 없음
        self.assertEqual(self.o["kept"], ["내가 쓴 요구", 1])


class Wiring(unittest.TestCase):
    def test_the_assistant_tells_the_conductor(self):
        a = between("function mountAssistant(root", "/* =========================================================")
        for s in ("COND.start(me, text)", "COND.on(me, ev);", 'COND.on(me, { type: "wait", agent, what })', 'COND.on(me, { type: "end" })', 'class="cond-open"'):
            self.assertIn(s, a)
        body = between("function mountConductor(root", "function mountAiSetup(")
        for word in ("fetch(", "asstJSON", "ASST_EXEC", "Bridge.send", "Bridge.ask", "approved", "store.set", "removeItem"):
            self.assertNotIn(word, body)                                        # 보여 주기만 함: 실행 · 승인 · 저장된 내용 지우기 없음

    def test_old_places_are_gone_and_led_to_the_new_window(self):
        both = HTML + (ROOT / "launcher.py").read_text(encoding="utf-8")
        self.assertEqual([w for w in ("mountAspice", "ASPICE 총괄 → AI 연결", 'data-tab="ai"') if w in both], [])
        self.assertIn('aspice:   { name: "총괄"', HTML)                          # 앱 ID 는 그대로: 바로가기 · 고정이 이어짐
        self.assertRegex(HTML, r'DEFAULT: \[[^\]]*"aspice"')

    def test_a_connection_saved_before_keeps_working(self):
        saved = {"llm": {"provider": "openai", "base_url": "http://llm:8000/v1", "model": "qwen3", "api_key": "k"}}
        with mock.patch.object(launcher, "load_config", return_value=json.loads(json.dumps(saved))), mock.patch.object(launcher, "save_config") as save:
            s = launcher.llm_status()
            self.assertEqual((s["configured"], s["model"], s["has_key"]), (True, "qwen3", True))
            self.assertNotIn("api_key", s)
            self.assertTrue(launcher.llm_set_config({"provider": "openai", "base_url": "http://llm:8000/v1", "model": "qwen4", "api_key": ""})["ok"])
            self.assertEqual(save.call_args[0][0]["llm"]["api_key"], "k")         # 키를 비워 두고 저장해도 예전 키 유지
        body = between("function mountAiSetup(root", "\nfunction mountBrowser(")
        self.assertEqual(re.findall(r'fetch\("([^"]+)"', body), ["/api/llm/config"])
        self.assertNotIn("api_key: ", body)


if __name__ == "__main__":
    unittest.main()
