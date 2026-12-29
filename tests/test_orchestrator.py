"""AI 비서의 오케스트레이션 테스트: 안전 분석 툴 · 이어진 일만 멈추기 · 계획 고치기 · 총괄에 보이는 것과 지난 요청.

index.html 의 ASSISTANT-CORE 와 CONDUCTOR-CORE 를 Node 로 따로 돌림. 모델의 답은 정해 둔 것을 차례로 줌

python -m unittest discover -s tests
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "index.html").read_text(encoding="utf-8")


def between(a: str, b: str) -> str:
    i = HTML.index(a)
    return HTML[i:HTML.index(b, i)]


CORE = between("/* ASSISTANT-CORE-BEGIN", "/* ASSISTANT-CORE-END */") + between("/* CONDUCTOR-CORE-BEGIN", "/* CONDUCTOR-CORE-END */")

CASES = r"""
const out = {}, J = JSON.stringify;
// 정해 둔 답(says)을 차례로 주고 끝까지 돌림. res: {도구: 결과 | Error}, yes: {도구: 답}
async function play(text, says, { res = {}, yes = {}, review = null, card = {} } = {}) {
  const ran = [], evs = [], seen = [], asked = [], logs = []; let i = 0;
  const convo = await asstRun({
    history: [{ role: "user", content: text }], isOpen: () => true, review,
    ask: async (sys, c) => { seen.push(c.at(-1).content); const x = says[i++]; if (x === undefined) return J({ final: "끝" }); return typeof x === "string" ? x : J(x); },
    exec: async (tool, args) => { ran.push(tool); const r = res[tool]; if (r instanceof Error) throw r; return typeof r === "function" ? r(args) : r ?? { ok: true }; },
    preview: async tool => card[tool] || {}, record: e => logs.push([e.tool, e.decision, e.state || ""]),
    confirm: async c => { asked.push(c.tool); return yes[c.tool] ?? true; }, on: ev => evs.push(JSON.parse(J(ev))),
  });
  const plan = evs.filter(e => e.type === "plan").at(-1), fin = evs.find(e => e.type === "final");
  return { ran, asked, logs, seen, evs, convo, states: plan && plan.items.map(p => p.state), why: plan && plan.items.map(p => p.why || ""), items: plan && plan.items.map(p => p.text), missed: fin.missed, final: fin.text, resume: fin.resume, halt: evs.filter(e => e.type === "halt").length, partial: evs.filter(e => e.type === "partial").map(e => e.text), moves: evs.filter(e => e.moves).map(e => e.moves), view: condView([...evs, { type: "end" }].reduce(condReduce, condStart(text)), ASST_AGENT_NAME) };
}
const P = (...l) => l.map(([d, after, change]) => ({ do: d, ...(after ? { after } : {}), ...(change === undefined ? {} : { change }) }));
(async () => {
  // ---- 안전 분석: 값의 근거
  const known = (u, tool = []) => asstKnown([{ role: "user", content: u }, ...tool.map(t => ({ role: "user", kind: "tool", source: "안전 분석 · 값", agent: "safety", content: t }))]);
  const bad = (a, u, tool) => { const k = known(u, tool), p = asstProve("safety.edit", a, k), b = p.claims.map(c => asstSettle(c, { unit: "ms", was: 500 })).filter(x => x.bad); return [...p.bad, ...b.map(x => x.bad)].length; };
  const sec = (f, v, u) => bad({ id: "HZ-01", field: f, value: v }, "HZ-01 " + u);
  out.sec_yes = [sec("e", 3, "의 E를 3으로"), sec("e", 3, "의 E3으로 바꿔줘"), sec("e", 3, "의 E2→E3"), sec("e", 3, "노출 빈도를 2에서 3으로"), sec("s", 2, "심각도 S2로 낮춰줘"), sec("c", 1, "S3/E2/C1 로 해줘"), sec("c", 2, "제어 가능성은 2로")];
  out.sec_no = [sec("e", 3, "의 ASIL을 올려줘"), sec("e", 2, "의 E2→E3"), sec("s", 3, "의 E를 3으로"), sec("e", 4, "의 E를 3으로"), sec("c", 1, "을 봐줘 C-1 은 두고")];
  out.ftti = [bad({ id: "SG-01", field: "ftti", value: 400 }, "SG-01 FTTI 400ms 로"), bad({ id: "SG-01", field: "ftti", value: 400 }, "SG-01 FTTI 0.4초로"), bad({ id: "SG-01", field: "ftti", value: 300 }, "SG-01 FTTI 줄여줘"), bad({ id: "SG-02", field: "ftti", value: 400 }, "SG-01 FTTI 400ms 로")];
  out.check = [asstCheck("safety.edit", { id: "HZ-01", field: "asil", value: 3 }).length, asstCheck("safety.edit", { id: "HZ-01", field: "e", value: "3" }).length, asstCheck("safety.edit", { id: "SG-01", field: "ftti", value: "auto" }).length];
  const k2 = known("안전 목표 알려줘", ['{"id":"SG-01","asil":"C","asil_from":"HZ-01 S3/E3/C2","ftti_ms":500}']);
  out.stray = [asstStray("SG-01 은 ASIL C (S3/E3/C2), FTTI 500 ms 입니다", k2), asstStray("SG-01 은 ASIL D (S3/E4/C3) 입니다", k2), asstStray("HZ-07 과 TSR-09 를 보세요", k2)];
  out.target = [asstTarget("safety.edit", { id: "HZ-01", field: "e", value: 3 }), asstTarget("safety.edit", { id: "HZ-01", field: "s", value: 3 })];
  out.links = (asstLinks("HZ-01 SG-02 TSR-03 SG-0001 SA-0002", []).match(/data-to="(\w+)"/g) || []).join();

  // ---- 이어진 일만 멈춤
  const boom = new Error("꺼져 있음"), four = P(["DFMEA 행 고치기", [], true], ["그 행을 ECU ALM에 만들기", [1], true], ["안전 목표 읽기", [], false], ["정리해서 알리기", [3], false]);
  const says = [{ plan: four, step: 1, tool: "dfmea.sync", args: {} }, { step: 3, tool: "safety.state", args: {} }, { step: 4, final: "안전 목표를 읽었습니다." }];
  const a = await play("DFMEA 동기화하고, 별개로 안전 목표도 알려줘", says, { res: { "dfmea.sync": boom } });
  out.goes_on = [a.ran, a.states, a.why, a.halt, a.partial, a.missed, a.resume.left, a.view.status, a.view.tone];
  // 이어짐을 적지 않으면 모두 이어진 것으로 봄 (예전과 같음)
  const b = await play("셋 해줘", [{ plan: ["하나", "둘", "셋"], step: 1, tool: "dfmea.sync", args: {} }, { step: 3, tool: "safety.state", args: {} }], { res: { "dfmea.sync": boom } });
  out.unknown = [b.ran, b.states, b.halt];
  const c = await play("셋 해줘", [{ plan: P(["하나", []], ["둘"], ["셋", []]), step: 1, tool: "dfmea.sync", args: {} }, { step: 3, tool: "safety.state", args: {} }], { res: { "dfmea.sync": boom } });
  out.half = [c.ran, c.states];
  // 건너 건너 이어진 것도 멈춤
  const d = await play("넷 해줘", [{ plan: P(["하나", []], ["둘", [1]], ["셋", [2]], ["넷", []]), step: 1, tool: "dfmea.sync", args: {} }, { step: 3, tool: "alm.status", args: {} }, { step: 4, tool: "safety.state", args: {} }], { res: { "dfmea.sync": boom } });
  out.far = [d.ran, d.states];
  // 모델이 상관없다고 적었어도, 실패한 내용을 싣고 가는 보내기는 하지 않음
  const e = await play("진단 vbat.uv 의 FTTI 100 ms 로 고치고 ECU ALM 에 보내고 상태 봐줘", [{ plan: P(["값 고치기", []], ["보내기", []], ["상태 보기", []]), step: 1, tool: "diag.edit", args: { id: "vbat.uv", field: "ftti", value: 100 } }, { step: 2, tool: "diag.to_alm", args: {} }, { step: 3, tool: "alm.status", args: {} }], { res: { "diag.edit": boom }, card: { "diag.edit": { basis: { ftti: { unit: "ms", was: 80 } } } } });
  out.drag = [e.ran, e.states, e.why[1]];
  // 거절은 모두 멈춤. "이것만 빼고 계속"은 그대로
  const f = await play("DFMEA 동기화하고 안전 목표", says, { yes: { "dfmea.sync": false } }), g = await play("DFMEA 동기화하고 안전 목표", says, { yes: { "dfmea.sync": "skip" } });
  out.refused = [f.ran, f.states, f.halt, g.ran, g.halt];
  out.after = [asstPlanOf(["a", "b"]).map(x => x.after), asstPlanOf(P(["a", []], ["b", [2]], ["c", [1, 9]], ["d", [1]])).map(x => x.after), asstPlanOf([{ do: "a", after: [] }, { do: "" }, { do: "b", after: [] }]).map(x => x.after)];
  out.drags = [["diag.edit", "diag.to_alm"], ["diag.load", "diag.edit"], ["safety.edit", "safety.to_alm"], ["safety.state", "safety.to_alm"], ["safety.edit", "diag.to_alm"], ["alm.ask", "dfmea.sync"], ["dfmea.sync", "alm.ask"]].map(([x, y]) => asstDrags(x, y));
  out.known = Object.entries(ASST_DOWN).flatMap(([k, l]) => [...(ASST_AGENT_NAME[k] ? [] : [k]), ...l]).concat(ASST_BASE).filter(t => !Object.hasOwn(ASST_TOOLS, t));

  // 바꾸는 할 일은 바꾼 것이 있어야 한 것. 대상을 읽기만 하고 넘어가면 까닭과 함께 남음
  const three0 = P(["저전압 진단 고치기", [], true], ["보내기", [1], true], ["안전 목표 읽기", [], false]);
  const h = await play("셋 해줘", [{ plan: three0, step: 1, tool: "diag.state", args: {} }, { step: 3, tool: "safety.state", args: {} }, { step: 3, final: "저전압 진단이 없습니다" }]);
  out.nothing = [h.ran, h.states, h.why, h.missed.map(m => m.n)];
  // 다른 번호로 한꺼번에 바꾼 것은 한 것
  const j = await play("DFMEA-A-001 S 9, DFMEA-A-002 D 6", [{ plan: P(["1행 고치기", [], true], ["2행 고치기", [], true]), step: 1, tool: "dfmea.list", args: {} }, { step: 2, batch: [{ tool: "dfmea.update", args: { id: "DFMEA-A-001", fields: { s: 9 } } }, { tool: "dfmea.update", args: { id: "DFMEA-A-002", fields: { d: 6 } } }] }, { final: "끝" }]);
  out.together = [j.ran, j.states, j.missed];

  // ---- 시작하기 전에 계획 고치기
  const three = P(["DFMEA-SBC-001 의 O를 읽기", [], false], ["안전 목표 읽기", [], false], ["보내기", [1], true]), R = fn => async items => fn(items);
  const run3 = fn => play("셋 해줘", [{ plan: three, step: 1, tool: "alm.status", args: {} }, { step: 1, tool: "safety.state", args: {} }, { final: "끝" }], { review: R(fn) });
  const u = await run3(x => x.map(({ id, text }) => ({ id, text }))), v = await run3(x => [{ id: 2, text: x[1].text }, { id: 1, text: "DFMEA-SBC-001 의 O를 4로 고치기" }]), w = await run3(() => null);
  out.same = [u.ran, u.seen.length];
  out.edited = [v.ran, v.items, v.convo.filter(m => m.role === "user" && !m.kind).map(m => m.content), v.seen[1]];
  out.cancel = [w.ran, w.final, w.missed, w.resume, w.convo.at(-1).content];
  // 비서가 계획에 적은 값은 사용자가 말한 값이 되지 않음
  out.said = [asstPlanSaid("FTTI를 100 ms로", "FTTI를 80 ms로"), asstPlanSaid("DFMEA-1의 O를 3으로", "DFMEA-1의 O를 3으로 하고 D도 보기")];
  const it = l => l.map(([text, change]) => ({ text, change }));
  out.when = [asstPlanAsk(it([["읽기", false], ["값 고치기", true]])), asstPlanAsk(it([["값 고치기", true], ["보내기", true]])), asstPlanAsk(it([["값 고치기", null], ["ALM에 보내기", null]])), asstPlanAsk(it([["읽기", false], ["알리기", false]])), asstPlanAsk(it([["읽기", false], ["알리기", false]]), "always"), asstPlanAsk(it([["값 고치기", true], ["보내기", true]]), "never")];
  const ed = asstPlanEdit(asstPlanOf(P(["a", []], ["b", [1]], ["c", [2]])).map((p, i) => ({ id: i + 1, state: "pending", ...p })), [{ id: 3, text: "c" }, { id: 1, text: "a" }]);
  out.edit = [ed.plan.map(p => [p.id, p.after]), ed.same, ed.said, /뺀 할 일\(하지 마세요\): b/.test(ed.note)];

  // ---- 툴 사이로 넘긴 값: 읽어서 넣은 것만
  const mv = async (text, value) => (await play(text, [{ tool: "safety.state", args: {} }, { tool: "diag.edit", args: { id: "can.timeout", field: "ftti", value } }, { final: "끝" }], { res: { "safety.state": { goals: [{ id: "SG-01", ftti_ms: 500 }] } }, card: { "diag.edit": { basis: { ftti: { unit: "ms", was: 100 } } } } }));
  const m1 = await mv("진단 can.timeout 의 FTTI 를 SG-01 의 FTTI 로 고쳐줘", 500), m2 = await mv("진단 can.timeout 의 FTTI 를 500 ms 로 고쳐줘", 500);
  // 방금 넣은 값이 바꾼 결과에 되돌아와도, 처음 읽은 툴에서 온 것
  const m3 = await play("SG-01 의 FTTI 를 DFMEA-A-003 과 진단 can.timeout 에 넣어줘", [{ tool: "safety.state", args: {} }, { tool: "dfmea.update", args: { id: "DFMEA-A-003", fields: { ftti_ms: 500 } } }, { tool: "diag.edit", args: { id: "can.timeout", field: "ftti", value: 500 } }, { final: "끝" }], { res: { "safety.state": { goals: [{ id: "SG-01", ftti_ms: 500 }] }, "dfmea.update": { row: { ftti_ms: 500 } } }, card: { "diag.edit": { basis: { ftti: { unit: "ms", was: 100 } } } } });
  out.first = m3.moves.flat().map(m => [m.from, m.to]);
  out.moved = [m1.ran, m1.moves, m2.ran, m2.moves, m1.view.moves];

  // ---- 총괄
  const st = (n, tool, agent, state, more) => ({ type: "step", n, tool, agent, what: tool, state, ...more }), names = ASST_AGENT_NAME, see = l => condView(l.reduce(condReduce, condStart("요청")), names);
  const sub = (id, state, summary) => ({ type: "sub", id, agent: "alm", who: "ECU ALM", what: "요구사항 찾기 " + id, state, summary });
  const s1 = see([st(1, "alm.ask", "alm", "running"), sub("1", "running"), sub("1", "done", "3건"), sub("2", "running")]), s2 = see([st(1, "alm.ask", "alm", "running"), sub("1", "running"), { type: "end" }]);
  out.subs = [s1.subs.map(x => [x.k, x.summary]), s1.tools.alm.inner, s2.subs[0].k, /안에서: 요구사항 찾기 2/.test(condSvg(s1, { names })), /요구사항 찾기 1/.test(condMore(s1, { names }))];
  const snd = st(1, "diag.to_alm", "diag", "done"), un = st(2, "desktop.undo", "alm", "done", { back: { a: "diag", b: "alm" } }), fl = l => see(l).flows[4];
  out.back = [fl([snd]), fl([snd, un]), fl([snd, un, st(3, "diag.to_alm", "diag", "done")]), see([st(1, "desktop.undo", "alm", "done", { back: { a: "safety", b: "alm" } })]).flows[0], see([st(1, "desktop.undo", "diag", "done", { back: { a: "diag", b: "diag" } })]).flows.join("")];
  out.sends = Object.values(ASST_SENT).filter(x => !COND_FLOWS.some(f => [f.a, f.b].includes(x) && [f.a, f.b].includes("alm")) && !COND_SIDE.some(t => t.id === x && t.alm && t.by));
  const evil = "<img src=x onerror=alert(1)>", ev = see([st(1, "alm.ask", "alm", "done", { moves: [{ from: "diag", to: "alm", what: evil }] }), { ...sub("1", "done", evil), who: evil, what: evil }, { type: "final", missed: [{ n: 1, text: evil, why: evil }] }]);
  out.safe = [condSvg(ev, { names }), condMore(ev, { names })].map(h => /<img/.test(h));
  out.review = (x => [x.tone, x.stations[0][2], x.review])(see([{ type: "plan", items: [{ text: "a", state: "pending" }] }, { type: "review", on: true }]));

  // ---- 지난 요청
  const rec = (id, more = {}) => ({ ...condStart("요청 " + id), id, at: 1, busy: false, final: true, ...more });
  let l = []; for (let i = 0; i < 35; i++) l = condPut(l, rec("r" + i));
  const big = condPut(Array.from({ length: 20 }, (_, i) => condSlim(rec("b" + i, { steps: Array.from({ length: 80 }, (_, n) => ({ n, at: -1, tool: "t", agent: "alm", what: "가".repeat(500), state: "done", summary: "나".repeat(500) })) }))), rec("last"), 30, 100000);
  out.hist = [l.length, l[0].id, l.at(-1).id, condPut(l, rec("r34", { halt: "고침" })).length, big.length < 20, big.at(-1).id, J(big).length <= 100000, condPut("깨짐", rec("a")).length, condPut([null, { v: 1 }, 3], rec("a")).length];
  out.slim = Object.keys(condSlim(rec("a", { secret: "x" }))).sort();
  const cut = condView(condOpen(condSlim({ ...a.view && [{ type: "plan", items: [{ text: "a", state: "running" }] }, st(1, "diag.to_alm", "diag", "running")].reduce(condReduce, condStart("x")), id: "x", at: 1 })), names);
  out.cut = [cut.busy, cut.cards[0].k, cut.cards[0].sub, cut.flows[4], cut.halt];
  console.log(J(out));
})();
"""


@unittest.skipUnless(shutil.which("node"), "Node.js 가 없음")
class Orchestrator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "o.js"
            f.write_text(CORE + CASES, encoding="utf-8")
            r = subprocess.run(["node", str(f)], capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert r.returncode == 0, r.stderr[-1500:]
        cls.o = json.loads(r.stdout)

    def test_safety_values_come_from_the_person(self):
        o = self.o
        self.assertEqual(o["sec_yes"], [0] * 7)
        self.assertEqual([x > 0 for x in o["sec_no"]], [True] * 5)               # ASIL 을 올려 달라는 말만으로는 S · E · C 를 정하지 않음
        self.assertEqual([x > 0 for x in o["ftti"]], [False, False, True, True])
        self.assertEqual([x > 0 for x in o["check"]], [True, True, False])       # ASIL 은 고칠 수 있는 값이 아님
        self.assertEqual(o["stray"][0], [])
        self.assertTrue(any("ASIL D" in x for x in o["stray"][1]) and any("S3/E4/C3" in x for x in o["stray"][1]))
        self.assertEqual(o["stray"][2], ["HZ-07", "TSR-09"])
        self.assertNotEqual(*o["target"])
        self.assertEqual(re.findall(r'"(\w+)"', o["links"]), ["safety"] * 3 + ["alm"] * 1)

    def test_only_what_depends_on_a_failure_stops(self):
        ran, states, why, halts, partial, missed, left, status, tone = self.o["goes_on"]
        self.assertEqual((ran, states, halts), (["dfmea.sync", "safety.state"], ["error", "skipped", "done", "told"], 0))
        self.assertEqual(why, ["꺼져 있음", "1번 결과가 있어야 하는 일이라서", "", ""])
        self.assertIn("이어지지 않은 3 · 4번은 계속합니다", partial[0])
        self.assertEqual([m["n"] for m in missed], [1, 2])                       # 모델이 답에 적지 않아도 하지 못한 것과 까닭이 남음
        self.assertEqual(left, ["1. DFMEA 행 고치기", "2. 그 행을 ECU ALM에 만들기"])
        self.assertEqual((status, tone), ("4단계 가운데 2단계를 했습니다. 끝내지 못한 일이 2가지 있습니다.", "err"))

    def test_unclear_means_dependent(self):
        self.assertEqual(self.o["unknown"], [["dfmea.sync"], ["error", "skipped", "skipped"], 1])
        self.assertEqual(self.o["half"], [["dfmea.sync", "safety.state"], ["error", "skipped", "done"]])
        self.assertEqual(self.o["far"], [["dfmea.sync", "safety.state"], ["error", "skipped", "skipped", "done"]])      # 멈춘 단계를 부르면 실행하지 않음
        self.assertEqual(self.o["after"], [[[], None], [[], None, None, [1]], [None, None]])

    def test_a_failed_change_is_never_sent_on(self):
        ran, states, why = self.o["drag"]
        self.assertEqual((ran, states), (["diag.edit", "alm.status"], ["error", "skipped", "done"]))
        self.assertIn("1번이 실패해", why)
        self.assertEqual(self.o["drags"], [True, True, True, False, False, True, False])
        self.assertEqual(self.o["known"], [])

    def test_a_change_that_did_not_happen_is_not_done(self):
        self.assertEqual(self.o["nothing"], [["diag.state", "safety.state"], ["skipped", "skipped", "done"], ["이 단계에서 바꾼 것이 없음", "1번 결과가 있어야 하는 일이라서", ""], [1, 2]])
        self.assertEqual(self.o["together"], [["dfmea.list", "dfmea.update", "dfmea.update"], ["done", "done"], []])

    def test_refusing_still_stops_everything(self):
        ran, states, halts, ran2, halts2 = self.o["refused"]
        self.assertEqual((ran, states, halts), ([], ["refused", "skipped", "skipped", "skipped"], 1))
        self.assertEqual((ran2, halts2), (["safety.state"], 0))

    def test_plan_can_be_changed_before_it_starts(self):
        self.assertEqual(self.o["same"], [["alm.status", "safety.state"], 3])    # 그대로 시작하면 모델에게 다시 묻지 않음
        ran, items, said, note = self.o["edited"]
        self.assertEqual((ran, items), (["safety.state"], ["안전 목표 읽기", "DFMEA-SBC-001 의 O를 4로 고치기"]))      # 예전 계획으로 고른 도구는 실행하지 않음
        self.assertEqual(said[1:], ["계획을 이렇게 고쳤습니다: … 의 O를 4로 고치기"])
        self.assertIn("뺀 할 일(하지 마세요): 보내기", note)
        ran, final, missed, resume, last = self.o["cancel"]
        self.assertEqual((ran, missed, resume), ([], [], None))
        self.assertIn("시작하지 않았습니다", final)
        self.assertIn("실행한 것이 없습니다", last)
        self.assertEqual(self.o["edit"], [[[3, []], [1, []]], False, "", True])

    def test_what_the_assistant_wrote_is_not_what_the_person_said(self):
        self.assertEqual(self.o["said"], ["FTTI를 80 ms로", "…의 O를 …으로 하고 D도 보기"])

    def test_the_plan_is_shown_only_when_it_matters(self):
        self.assertEqual(self.o["when"], [False, True, True, False, True, False])

    def test_moves_are_only_real_ones(self):
        ran, moves, ran2, moves2, seen = self.o["moved"]
        self.assertEqual((ran, ran2), (["safety.state", "diag.edit"],) * 2)
        self.assertEqual([[(m["from"], m["to"], m["what"]) for m in x] for x in moves], [[("safety", "diag", "FTTI 500 ms")]])
        self.assertEqual(self.o["first"], [["safety", "dfmea"], ["safety", "diag"]])
        self.assertEqual(moves2, [])                                            # 사용자가 말한 값은 옮긴 것이 아님
        self.assertEqual([(m["from"], m["to"], m["n"]) for m in seen], [("safety", "diag", 2)])

    def test_conductor_shows_inner_steps_and_undo(self):
        self.assertEqual(self.o["subs"], [[["done", "3건"], ["run", ""]], {"n": 2, "now": "요구사항 찾기 2"}, "off", True, True])
        self.assertEqual(self.o["back"], ["done", "back", "done", "back", ""])
        self.assertEqual(self.o["sends"], [])
        self.assertEqual(self.o["safe"], [False, False])
        self.assertEqual(self.o["review"], ["wait", "wait", True])

    def test_past_requests(self):
        self.assertEqual(self.o["hist"], [30, "r5", "r34", 30, True, "last", True, 1, 1])
        self.assertEqual(self.o["slim"], sorted(["v", "id", "at", "end", "request", "busy", "asked", "halt", "final", "missed", "plan", "steps"]))
        busy, k, sub, flow, halt = self.o["cut"]
        self.assertEqual((busy, k, sub, flow), (False, "off", "끝난 것을 확인하지 못함", ""))
        self.assertIn("확인하지 못했습니다", halt)


class Wiring(unittest.TestCase):
    def test_page_uses_them(self):
        a = between("function mountAssistant(root", "/* =========================================================")
        for s in ("review: resume ? null : async items", 'type: "review", on: true', 'type: "sub"', "ev.missed", 'class="planmode"'):
            self.assertIn(s, a)
        c = between("const COND = {", "const COND_ART")
        for s in ('replace("assistant.", "conductor.")', "condPut", "this.who === this.key()"):
            self.assertIn(s, c)
        self.assertIn('if (d.type === "safety.ready") return this.ready(st, d.ask);', HTML)


if __name__ == "__main__":
    unittest.main()
