"""AI 비서 테스트.

- index.html 의 비서 핵심부(ASSISTANT-CORE-BEGIN ~ END)를 Node 로 따로 돌려, 형식 해석 · 인자 확인 · 승인 규칙 · 한 번의 실행 흐름을 확인
- 런처의 /alm/agent/* (ECU ALM 에이전트에게 맡기기)와 여러 턴 LLM 대화(/api/llm/chat 의 messages)를 가짜 서버로 확인

python -m unittest discover -s tests
"""
from __future__ import annotations

import http.client
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import launcher  # noqa: E402

HTML = (ROOT / "index.html").read_text(encoding="utf-8")


def core_js() -> str:
    a = HTML.index("/* ASSISTANT-CORE-BEGIN")
    b = HTML.index("/* ASSISTANT-CORE-END */")
    return HTML[a:b]


NODE_CASES = r"""
const out = {};
const eq = (name, v) => { out[name] = v; };
eq("parse_tool", asstParse('생각…\n```json\n{"say":"확인","tool":"alm.status","args":{}}\n```'));
eq("parse_final", asstParse('{"final":"끝 {중괄호} \\"따옴표\\""}'));
eq("parse_plain", asstParse("그냥 글"));
eq("parse_bad", asstParse('{"tool": '));
eq("check_ok", asstCheck("alm.ask", { request: "SWE.1 빈 칸 찾아줘", project: "DADU" }));
eq("check_missing", asstCheck("alm.ask", {}));
eq("check_bad_id", asstCheck("alm.open", { id: "<img src=x>" }));
eq("check_extra", asstCheck("alm.status", { x: 1 }));
eq("check_app", asstCheck("desktop.open", { app: "evil" }, ["alm", "aic"]));
eq("check_unknown", asstCheck("rm.rf", {}));
eq("check_kinds", [
  asstCheck("aod.query", { console: "schematic", command: "erc" }), asstCheck("aod.query", { console: "shell", command: "erc" }), asstCheck("aod.run", { console: "pcb", command: "drc\nreset" }),
  asstCheck("diag.edit", { id: "vbat.uv", field: "limit", value: 24 }), asstCheck("diag.edit", { id: "vbat.uv", field: "limit", value: "24" }), asstCheck("diag.edit", { id: "vbat.uv", field: "thr", value: "auto" }),
  asstCheck("dfmea.update", { id: "D-1", fields: { o: 3, swe4: ["SWE4-1"] } }), asstCheck("dfmea.update", { id: "D-1", fields: { status: "x" } }), asstCheck("dfmea.update", { id: "D-1", fields: {} }), asstCheck("dfmea.update", { id: "D-1", fields: { swe4: "SWE4-1" } }),
  asstCheck("constructor", {}),
].map(x => x.length));
eq("changes", ASST_AGENTS.flatMap(a => a.tools).filter(t => t.kind === "change").map(t => t.name));
eq("agents", ASST_AGENTS.map(a => [a.id, a.tools.some(t => t.kind === "read"), a.tools.some(t => t.kind === "view"), a.tools.some(t => t.kind === "change" || t.kind === "delegate")]));
eq("described", ASST_AGENTS.flatMap(a => a.tools).filter(t => asstDescribe(t.name, { id: "X", project: "P", fields: {}, ids: [], what: "zip" }) === t.name).map(t => t.name));

// 근거: 사용자 말과 도구 결과만. 화면이 모델에게 한 말(오류)에 되돌아온 ID 는 근거가 아님
{
  const known = asstKnown([
    { role: "user", content: "DADU 의 저전압 한계를 24 V 로, DFMEA-OPU-014 의 O 는 3, ASIL B" },
    { role: "assistant", content: '{"tool":"x","args":{"id":"SWE3-9999"}}' },
    { role: "user", kind: "note", content: "[도구 오류] SWE3-9999 는 없는 ID" },
    { role: "user", kind: "tool", source: "SW DFMEA OPU · DFMEA-OPU-014", content: '[도구 결과] {"id":"DFMEA-OPU-014","s":8,"ftti_ms":50,"ap_calc":"M","swe3":["SWE3-OPU-011"],"list":["vbat.uv","SWE3-0001-A"],"rows":7,"t":39.62}' },
  ]);
  const prove = (t, a, basis = {}) => { const r = asstProve(t, a, known), c = r.claims.map(x => asstSettle(x, basis)); return [r.bad.length + c.filter(x => x.bad).length, [...r.from, ...c.filter(x => x.from).map(x => x.from)].map(f => f[1].split(" — ")[0])]; };
  eq("prove", {
    id_made_up: prove("alm.item", { id: "SWE3-9999" }), id_part: prove("alm.item", { id: "SWE3-0001" }), id_known: prove("alm.item", { id: "SWE3-OPU-011" }), project: prove("aod.open", { project: "DADU" }),
    value_user: prove("diag.edit", { id: "vbat.uv", field: "limit", value: 24 }), value_tool: prove("diag.edit", { id: "vbat.uv", field: "ftti", value: 50 }), value_other: prove("diag.edit", { id: "vbat.uv", field: "ftti", value: 7 }), value_none: prove("diag.edit", { id: "vbat.uv", field: "limit", value: 25 }),
    rating_user: prove("dfmea.update", { id: "DFMEA-OPU-014", fields: { o: 3 } }), rating_tool: prove("dfmea.update", { id: "DFMEA-OPU-014", fields: { s: 8 } }), ap_tool: prove("dfmea.update", { id: "DFMEA-OPU-014", fields: { ap: "M" } }), ap_none: prove("dfmea.update", { id: "DFMEA-OPU-014", fields: { ap: "L" } }),
    asil_none: prove("dfmea.update", { id: "DFMEA-OPU-014", fields: { asil: "D" } }), text_ai: prove("dfmea.update", { id: "DFMEA-OPU-014", fields: { pc: "리뷰" } }), text_stray: prove("dfmea.update", { id: "DFMEA-OPU-014", fields: { pc: "SWE1-7777 을 12 ms 마다" } }),
    new_id: prove("dfmea.add", { id: "DFMEA-OPU-099", fields: { fm: "x" } }), ask: prove("alm.ask", { request: "SWE3-7777 을 고쳐줘" }), cmd: prove("aod.run", { console: "schematic", command: "value R5 10k" }), cmd_asil: prove("aod.run", { console: "system", command: "safety level D" }), cmd_asil_ok: prove("aod.run", { console: "system", command: "safety level B" }),
  });
  const D = (id, threshold, count = 3) => ({ id, name: id, threshold, count, sample_ms: 10 }), had = l => ({ loaded: true, diags: l });
  eq("diag_swap", [asstDiagSwap([], had([])), asstDiagSwap([D("a", "1 V")], null), asstDiagSwap([D("a", "1 V")], { loaded: false }), asstDiagSwap([D("a", "1 V")], had([D("a", "1 V")])), asstDiagSwap([D("a", "2 V"), D("n", "1 V")], had([D("a", "1 V"), D("g", "1 V")]))]);
  eq("stray", asstStray("SWE3-OPU-011 은 39.6 ms, S=8, AP=M 이고 SWE3-0002 는 12 ms, AP=H, ASIL D", known));
}
// 사용자가 말한 값: ID 속 숫자 · 순번 · 다른 항목의 값은 아님. 단위는 환산하고, 얼마나 바꾸라는 말은 지금 값에서 계산해 맞춰 봄
{
  const U = (text, asked) => [...(asked ? [{ role: "assistant", content: JSON.stringify({ final: asked }) }] : []), { role: "user", content: text }];
  const say = (text, field, value, basis = {}, asked) => { const k = asstKnown(U(text, asked)), r = asstProve("diag.edit", { id: "x.y", field, value }, asstKnown([...U(text, asked), { role: "user", kind: "tool", source: "진단", content: '{"id":"x.y"}' }]));
    if (r.bad.length) return "막음"; const s = r.claims.map(c => asstSettle(c, basis)); return s[0].bad ? "막음: " + s[0].bad : s[0].from[1]; };
  const rate = (text, f, v, was, asked) => { const r = asstProve("dfmea.update", { id: "DFMEA-OPU-017", fields: { [f]: v } }, asstKnown([...U(text, asked), { role: "user", kind: "tool", source: "행", content: '{"id":"DFMEA-OPU-017","o":4}' }]));
    if (r.bad.length) return "막음"; const s = r.claims.map(c => asstSettle(c, { was })); return s.length ? (s[0].bad ? "막음" : s[0].from[1]) : r.from[0][1]; };
  const ms = { unit: "ms", was: 100 }, V = { unit: "V", was: 24 };
  eq("said_no", { stage: rate("DFMEA-OPU-017 의 SWE.3 연결을 보고 O 를 적당히 낮춰줘", "o", 3, 4), id: say("x.y 하고 DFMEA-OPU-017 봐줘", "ftti", 17, ms), count: say("진단 3개 중 x.y 고쳐줘", "n", 3, { unit: "", was: 5 }), other: say("FTTI 는 80, 한계는 26", "limit", 80, V), dim: say("x.y 를 80 V 로", "ftti", 80, ms), from: say("한계를 24에서 26으로", "limit", 24, { unit: "V", was: 23 }),
    old_rate: rate("O 를 4에서 3으로", "o", 4, 4), pct_as_value: say("한계 10% 올려줘", "limit", 10, V), twice: say("위치를 10% 올려줘", "pos", 55, { unit: "%", was: 50 }), vague: say("한계를 조금 올려줘", "limit", 26, V), auto: say("위치를 5 올려줘", "pos", 55, { unit: "%", was: null }), rate_agreed: rate("네 그렇게 해", "o", 3, 4, "O 를 3 으로 할까요?"), part: rate("D4 다이오드 불량 행이야", "d", 4, 5), wrong_unit: say("한계는 24 mV", "limit", 24, V) });
  eq("said_yes", { sec: say("FTTI 를 0.08초로", "ftti", 80, ms), us: say("외란 500us", "glitch", 0.5, { unit: "ms", was: 1 }), plain: say("한계 26", "limit", 26, V), to: say("한계를 24에서 26으로 올려줘", "limit", 26, V), pct: say("한계 10% 올려줘", "limit", 26.4, V), half: say("FTTI 를 절반으로 줄여", "ftti", 50, ms), dbl: say("FTTI 2배로", "ftti", 200, ms), less: say("FTTI 를 5 ms 줄여줘", "ftti", 95, ms), less_s: say("FTTI 를 0.01초만 더 줄여줘", "ftti", 90, ms), count: say("확정 횟수는 3번으로", "n", 3, { unit: "", was: 5 }), neg: say("한계는 -40 도", "limit", -40, { unit: "°C", was: -30 }), agreed: say("응 그렇게 해줘", "limit", 26.4, V, "한계를 26.4 V 로 할까요?"),
    o: rate("DFMEA-OPU-017 에서 O 를 3 으로", "o", 3, 4), sod: rate("S8 O3 D4 로 해줘", "o", 3, 4), row: rate("S/O/D 는 8/3/4", "d", 4, 5), ko: rate("발생도는 3", "o", 3, 4), to_rate: rate("O 를 4에서 3으로", "o", 3, 4), only: rate("3으로 해줘", "o", 3, 4, "O 를 얼마로 할까요?"), minus: rate("O 를 1 낮춰줘", "o", 3, 4), comma: say("한계 1,200", "limit", 1200, { unit: "LSB", was: 1000 }) });
  eq("calc_hint", say("한계 10% 올려줘", "limit", 27, V));
  eq("stray_unit", asstStray("FTTI 를 80 ms 로 고쳤고 90 ms 는 아님", asstKnown(U("FTTI 를 0.08초로"))));
}
// 긴 작업 뒤에도 사용자가 한 말은 남음 (도구 결과는 최근 것만)
{
  const c = [{ role: "user", content: "FTTI 는 80 ms 로 할 거야" }, { role: "assistant", content: '{"final":"네, 80 ms 로 알고 있겠습니다."}' }, { role: "user", content: "상태 봐줘" }];
  for (let i = 0; i < 20; i++) c.push({ role: "assistant", content: '{"tool":"alm.status"}' }, { role: "user", kind: "tool", source: "s", content: "r" + i });
  c.push({ role: "assistant", content: '{"final":"끝"}' });
  const t = asstTrim(c), again = asstTrim([...t, ...c.slice(3)]);
  eq("memory", { len: t.length, first: t[0].content, talks: asstKnown(again).user, tools: again.filter(m => m.kind === "tool").length, ends: again.at(-1).role });
}
eq("wire", asstWire([{ role: "user", content: "q" }, ...Array.from({ length: 10 }, () => ({ role: "user", kind: "tool", source: "s", content: "x".repeat(5000) }))]).map(m => [m.content.length > 2000, Object.keys(m).join()]));
eq("check_ids", asstCheck("aod.open", { project: "DADU", blocks: ["HWE2-001", "bad id"] }));
eq("confirm_read", asstNeedsConfirm("alm.status"));
eq("confirm_delegate", asstNeedsConfirm("alm.ask"));
eq("confirm_view", asstNeedsConfirm("alm.open", () => true));
eq("confirm_replace_closed", asstNeedsConfirm("aic.open", () => false));
eq("confirm_replace_open", asstNeedsConfirm("aic.open", app => app === "aic"));
eq("confirm_unknown", asstNeedsConfirm("nope"));
eq("prompt", asstSystemPrompt(["alm", "aic"]));
eq("trim", asstTrim([{ role: "assistant", content: "a" }, { role: "user", content: "b" }]));

(async () => {
  // 모델이 차례로: 형식 틀림 → 없는 도구 → 상태 확인 → (열려 있는 창을 바꾸는) aic.open 을 거절당함 → 마무리
  const script = [
    '{"tool": ',
    '{"say":"지우기","tool":"alm.delete_all","args":{}}',
    '{"say":"상태","tool":"alm.status","args":{}}',
    '{"say":"코드 창","tool":"aic.open","args":{"project":"DADU","unit":"SWE3-0001"}}',
    '{"final":"현재 프로젝트는 **DADU** 입니다."}',
  ];
  const asked = [], events = [], ran = [], confirms = [];
  const convo = await asstRun({
    history: [{ role: "user", content: "지금 프로젝트 알려주고 DADU 의 SWE3-0001 코드 창 열어줘" }],
    apps: ["alm", "aic"], isOpen: app => app === "aic",
    ask: async (system, msgs) => { asked.push(msgs.length); return script.shift(); },
    exec: async (tool, args) => { ran.push(tool); return { current: "DADU", _summary: "현재 프로젝트 DADU" }; },
    confirm: async c => { confirms.push(c.what); return false; },
    on: ev => events.push(ev),
  });
  eq("run_ran", ran);
  eq("run_confirms", confirms);
  eq("run_events", events.map(e => e.type === "final" ? "final:" + e.text : `${e.tool}:${e.state}`));
  eq("run_feedback", convo.filter(m => m.role === "user").map(m => m.content.slice(0, 8)));
  eq("run_no_summary_to_model", convo.some(m => m.content.includes("_summary")));

  // 여러 툴에 걸친 일: 계획 → 읽기 → 바꾸기(미리 보기 · 승인) → 실패하면 거기서 끊음
  const chain = async (script, { fail = "", refuse = "", preview = async t => ({ before: "a", after: "b", ctx: { rev: 7 } }) } = {}) => {
    const ev = [], ran = [], cards = []; const s = [...script];
    await asstRun({ history: [{ role: "user", content: "DFMEA-1 의 O 를 3 으로, vbat.uv 한계 24 V, P1 에 보내" }], ask: async () => s.shift(), preview,
      exec: async (t, a, r, ctx) => { ran.push([t, ctx && ctx.rev]); if (t === fail) throw new Error("서버 꺼짐"); return { source: "출처 " + t, ...(t === "alm.ask" ? { _refused: "SYS2-1 수정을 승인하지 않음" } : {}) }; },
      confirm: async c => { cards.push([c.tool, c.before, c.from.map(f => f[1])]); return c.tool !== refuse; }, on: e => ev.push(e) });
    const plans = ev.filter(e => e.type === "plan"), fin = ev.at(-1);
    return { ran, cards, plan: plans.length ? plans.at(-1).items.map(p => p.state) : null, halt: ev.filter(e => e.type === "halt").map(e => e.text), final: fin.text, sources: fin.sources, changes: fin.changes, left: s.length };
  };
  const S = (step, tool, args, plan) => JSON.stringify({ step, tool, args, ...(plan ? { plan } : {}) });
  const P3 = ["읽기", "고치기", "보내기"], three = [S(1, "dfmea.row", { id: "DFMEA-1" }, P3), S(2, "dfmea.update", { id: "DFMEA-1", fields: { o: 3 } }), S(3, "diag.to_alm", { project: "P1" }), '{"final":"끝"}'];
  eq("chain_ok", await chain(three));
  eq("chain_fail", await chain([...three.slice(0, 2), S(3, "diag.to_alm", { project: "P1" }), '{"final":"x"}'], { fail: "dfmea.update" }));
  eq("chain_refuse", await chain([...three.slice(0, 2), '{"final":"고치지 않았습니다"}'], { refuse: "dfmea.update" }));
  eq("chain_agent_refused", await chain([S(1, "alm.ask", { request: "고쳐줘" }, P3), '{"final":"멈춤"}']));
  eq("chain_preview_error", await chain([S(1, "diag.edit", { id: "vbat.uv", field: "limit", value: 24 }), '{"final":"없는 진단"}'], { preview: async () => { throw new Error("없는 진단입니다"); } }));
  eq("chain_view_asks", [(await chain([S(1, "aod.open", { project: "P1" }), '{"final":"x"}'], { preview: async () => ({ needed: false }) })).cards.length, (await chain([S(1, "aod.open", { project: "P1" }), '{"final":"x"}'], { preview: async () => ({ needed: true }) })).cards.length]);
  eq("chain_stuck", await chain(Array(9).fill(S(1, "alm.item", { id: "SWE3-4242" }))));

  // 중지: 첫 단계 전에 멈춤
  const ev2 = [];
  await asstRun({ history: [{ role: "user", content: "x" }], run: { stopped: true },
                  ask: async () => { throw new Error("불리면 안 됨"); }, exec: async () => ({}), confirm: async () => true, on: e => ev2.push(e) });
  eq("stopped", ev2.map(e => e.type));

  // 단계 한도
  const ev3 = [];
  await asstRun({ history: [{ role: "user", content: "x" }], maxSteps: 3,
                  ask: async () => '{"tool":"desktop.windows","args":{}}', exec: async () => ({ windows: [] }), confirm: async () => true, on: e => ev3.push(e) });
  eq("limit", ev3.at(-1).text);

  // 도구 오류는 모델에게 돌려주고 계속
  const s4 = ['{"tool":"alm.status","args":{}}', '{"final":"꺼져 있어요"}'];
  const c4 = await asstRun({ history: [{ role: "user", content: "x" }], ask: async () => s4.shift(),
                             exec: async () => { throw new Error("ECU-ALM 이 꺼져 있습니다"); }, confirm: async () => true });
  eq("tool_error", c4[2].content);

  // 붙인 그림은 그 사용자 말에 실려 모델에게 감
  const seenImgs = [];
  await asstRun({ history: [{ role: "user", content: "이 그림", images: [{ media_type: "image/png", data: "AAAA" }] }],
                  ask: async (system, msgs) => { seenImgs.push(msgs.map(m => (m.images || []).length)); return '{"final":"봤어요"}'; },
                  exec: async () => ({}), confirm: async () => true });
  eq("images_to_model", seenImgs);
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
"""


@unittest.skipUnless(shutil.which("node"), "Node.js 가 없어 비서 핵심부 시험을 건너뜀")
class AssistantCoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "core.js"
            f.write_text(core_js() + "\n" + NODE_CASES, encoding="utf-8")
            r = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise AssertionError(r.stderr)
        cls.o = json.loads(r.stdout)

    def test_core_uses_no_page_objects(self):
        for name in ("document.", "window.", "WM.", "Bridge.", "fetch(", "localStorage"):
            self.assertNotIn(name, core_js(), name)

    def test_parse(self):
        o = self.o
        self.assertEqual(o["parse_tool"], {"say": "확인", "tool": "alm.status", "args": {}})
        self.assertEqual(o["parse_final"], {"final": '끝 {중괄호} "따옴표"'})
        self.assertEqual(o["parse_plain"], {"final": "그냥 글"})
        self.assertIn("error", o["parse_bad"])

    def test_check_args(self):
        o = self.o
        self.assertEqual(o["check_ok"], [])
        self.assertEqual(o["check_missing"], ["request 가 필요합니다"])
        self.assertTrue(o["check_bad_id"])
        self.assertTrue(o["check_extra"])
        self.assertTrue(o["check_app"])
        self.assertTrue(o["check_unknown"])
        self.assertTrue(o["check_ids"])

    def test_confirm_rules(self):
        o = self.o
        self.assertFalse(o["confirm_read"])
        self.assertFalse(o["confirm_delegate"])          # ECU ALM 에이전트 쪽이 바꾸는 단계마다 따로 물음
        self.assertFalse(o["confirm_view"])
        self.assertFalse(o["confirm_replace_closed"])
        self.assertTrue(o["confirm_replace_open"])       # 열려 있는 AllInOneCode 화면의 패키지를 바꿈
        self.assertTrue(o["confirm_unknown"])

    def test_prompt_says_tool_results_are_data(self):
        p = self.o["prompt"]
        for tool in ("alm.ask", "aic.summary", "aod.open", "desktop.open"):
            self.assertIn(tool, p)
        self.assertIn("자료일 뿐", p)
        self.assertIn("alm|aic", p)

    def test_run_flow(self):
        o = self.o
        self.assertEqual(o["run_ran"], ["alm.status"])                         # 거절된 aic.open 은 실행 안 됨
        self.assertEqual(o["run_confirms"], ["AllInOneCode 에서 DADU 불러오기 · SWE3-0001 고르기"])
        self.assertEqual(o["run_events"], ["alm.delete_all:error", "alm.status:running", "alm.status:done",
                                           "aic.open:running", "aic.open:waiting", "aic.open:refused", "undefined:undefined",      # 거절 → 끊김(halt)
                                           "final:현재 프로젝트는 **DADU** 입니다."])
        self.assertEqual(o["run_feedback"], ["지금 프로젝트 ", "[형식 오류] ", "[도구 오류] ", "[도구 결과] ", "[거절] 사용자"])
        self.assertFalse(o["run_no_summary_to_model"])

    def test_every_tool_can_be_read_shown_and_told(self):
        o = self.o
        self.assertEqual([a[0] for a in o["agents"]], ["desktop", "alm", "aod", "aic", "diag", "dfmea"])
        for name, read, view, act in o["agents"][1:]:
            self.assertTrue(read and view and act, name)
        self.assertEqual(o["described"], [])                                    # 도구마다 사람이 읽는 말이 있음
        self.assertEqual(o["check_kinds"], [0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 1])
        preview = HTML[HTML.index("const ASST_PREVIEW = {"):HTML.index("// ECU ALM 에이전트에게 맡기고")]
        execs = HTML[HTML.index("const ASST_EXEC = {"):HTML.index("const ASST_PREVIEW = {")]
        for t in o["changes"]:
            self.assertIn(f'"{t}": async', preview, t)                          # 바꾸는 일은 모두 승인 카드에 보일 내용을 먼저 계산함
            self.assertIn(f'"{t}": async', execs, t)

    def test_nothing_is_made_up(self):
        p = self.o["prove"]
        ok = lambda k: self.assertEqual(p[k][0], 0, (k, p[k]))
        no = lambda k: self.assertGreater(p[k][0], 0, (k, p[k]))
        for k in ("id_known", "project", "value_user", "value_tool", "rating_user", "ap_tool", "text_ai", "cmd_asil_ok"):
            ok(k)
        for k in ("id_made_up", "id_part", "value_other", "value_none", "rating_tool", "ap_none", "asil_none", "text_stray", "new_id", "ask", "cmd", "cmd_asil"):
            no(k)
        self.assertEqual(p["value_user"][1], ["사용자 말 “DADU 의 저전압 한계를 24 V 로, DFMEA-OPU-…”"])      # 사용자가 한 말을 그대로 따 옴
        self.assertEqual(p["value_tool"][1], ["SW DFMEA OPU · DFMEA-OPU-014"])   # 다른 툴에서 읽은 값은 그 출처가 카드에 보임
        self.assertEqual(p["text_ai"][1], ["AI 비서가 쓴 글 (확인하세요)"])
        self.assertEqual(self.o["stray"], ["SWE3-0002", "12 ms", "AP=H", "ASIL D"])       # 39.62 를 39.6 으로 줄인 것은 같은 값

    def test_sending_a_design_says_which_diagnostics_it_replaces(self):
        none, unread, first, same, swap = self.o["diag_swap"]
        self.assertEqual(none, [])
        self.assertIn("확인하지 못했습니다", unread[0])
        self.assertEqual(first, ["진단 1개도 함께 보냅니다"])
        self.assertIn("ECU ALM 과 같고", same[0])
        self.assertTrue(swap[0].startswith("주의"))
        self.assertIn("a 1 V · 3회 · 10 ms → 2 V · 3회 · 10 ms", swap[1])
        self.assertEqual(swap[2:], ["빠지는 진단 1개: g", "새로 들어가는 진단 1개"])

    def test_a_number_is_what_the_person_said(self):
        for k, v in self.o["said_no"].items():
            self.assertTrue(v.startswith("막음"), (k, v))
        for k, v in self.o["said_yes"].items():
            self.assertFalse(v.startswith("막음"), (k, v))
        y = self.o["said_yes"]
        self.assertEqual(y["sec"], "사용자 말 “FTTI 를 0.08초로” (0.08 초 = 80 ms)")
        self.assertEqual(y["pct"], "지금 값에서 계산: 24 × 1.1 = 26.4 V · 사용자 말 “한계 10% 올려줘”")
        self.assertIn("4 − 1 = 3", y["minus"])
        self.assertIn("AI 비서가 물었고", y["agreed"])
        self.assertIn("24 × 1.1 = 26.4 V", self.o["calc_hint"])          # 잘못 계산하면 맞는 계산을 알려 줌
        self.assertEqual(self.o["stray_unit"], ["90 ms"])

    def test_what_the_person_said_is_kept(self):
        m = self.o["memory"]
        self.assertEqual(m["first"], "FTTI 는 80 ms 로 할 거야")
        self.assertEqual(m["talks"], ["FTTI 는 80 ms 로 할 거야", "상태 봐줘"])
        self.assertLessEqual(m["tools"], 15)
        self.assertEqual(m["ends"], "assistant")

    def test_chain_over_tools(self):
        o = self.o
        ok = o["chain_ok"]
        self.assertEqual(ok["ran"], [["dfmea.row", None], ["dfmea.update", 7], ["diag.to_alm", 7]])         # 미리 본 리비전이 실행에 넘어감
        self.assertEqual(ok["cards"][0], ["dfmea.update", "a", ["사용자 말 “DFMEA-1 의 O 를 3 으로, vbat.uv 한…”"]])
        self.assertEqual((ok["plan"], ok["halt"], len(ok["changes"])), (["done"] * 3, [], 2))
        self.assertEqual(ok["sources"], ["출처 dfmea.row"])
        bad = o["chain_fail"]
        self.assertEqual([r[0] for r in bad["ran"]], ["dfmea.row", "dfmea.update"])                          # 실패한 뒤의 보내기는 실행 안 함
        self.assertEqual((bad["plan"], bad["changes"]), (["done", "error", "skipped"], []))
        self.assertIn("서버 꺼짐", bad["halt"][0]); self.assertIn("남은 1단계", bad["halt"][0]); self.assertIn("멈췄습니다", bad["final"])
        no = o["chain_refuse"]
        self.assertEqual((no["plan"], no["final"], len(no["ran"])), (["done", "refused", "skipped"], "고치지 않았습니다", 1))
        self.assertEqual(o["chain_agent_refused"]["plan"], ["refused", "skipped", "skipped"])                # ECU ALM 에이전트 안에서 거절해도 끊김
        self.assertEqual((o["chain_preview_error"]["cards"], o["chain_preview_error"]["ran"]), ([], []))     # 미리 보기가 실패하면 묻지도 실행하지도 않음
        self.assertEqual(o["chain_view_asks"], [0, 1])
        stuck = o["chain_stuck"]
        self.assertEqual((stuck["ran"], stuck["left"]), ([], 5)); self.assertIn("거듭 막혀", stuck["final"])

    def test_long_runs_fit_the_llm(self):
        w = self.o["wire"]
        self.assertEqual([x[0] for x in w], [False, False, False] + [True] * 8)
        self.assertEqual({x[1] for x in w}, {"role,content"})
        self.assertGreaterEqual(launcher.MAX_CHAT_TURNS, 30 + 2 * 24 + 1)

    def test_stop_limit_and_errors(self):
        o = self.o
        self.assertEqual(o["stopped"], ["final"])
        self.assertIn("단계 한도(3)", o["limit"])
        self.assertTrue(o["tool_error"].startswith("[도구 오류] ECU-ALM 이 꺼져"))
        self.assertEqual(o["images_to_model"], [[1]])
        self.assertEqual([m["role"] for m in o["trim"]], ["user", "assistant"])

    def test_page_wiring(self):
        self.assertIn("assistant: { name: \"AI 비서\"", HTML)
        self.assertIn('"/alm/agent/start" + q', HTML)
        self.assertIn('"/alm/agent/decide" + q, { job: jid, approve: ok }', HTML)
        self.assertIn('import("/aic/src/core/index.js")', HTML)


class FakeAlm(BaseHTTPRequestHandler):
    seen: list = []

    def log_message(self, *a):
        pass

    def _reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        FakeAlm.seen.append(("GET", self.path, dict(self.headers), None))
        if "ecualm_sid=ok" not in self.headers.get("Cookie", ""):
            return self._reply(401, {"error": "login"})
        if self.path.startswith("/api/agent/job/"):
            return self._reply(200, {"id": self.path.rsplit("/", 1)[-1], "state": "waiting", "steps": [],
                                     "pending": {"step": 0, "tool": "edit_item", "what": "SYS2-1 수정"}})
        return self._reply(404, {"error": "nf"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        FakeAlm.seen.append(("POST", self.path, dict(self.headers), body))
        if "ecualm_sid=ok" not in self.headers.get("Cookie", "") or self.headers.get("X-ECUALM") != "1":
            return self._reply(401, {"error": "login"})
        if self.path == "/api/agent/start":
            return self._reply(200, {"job": "abc123def456"})
        if self.path in ("/api/agent/decide", "/api/agent/stop"):
            return self._reply(200, {"id": body.get("job"), "state": "running"})
        return self._reply(404, {"error": "nf"})


def serve(handler):
    s = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


class LauncherAgentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alm_srv = serve(FakeAlm)
        alm = launcher.AlmManager.__new__(launcher.AlmManager)
        alm.port = cls.alm_srv.server_address[1]
        alm.port_open = lambda: True
        handler = type("H", (launcher.Handler,), {})
        handler.alm = alm
        handler.aod = launcher.AodSite(None)
        handler.aic = launcher.AicSite(None)
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(handler, directory=str(launcher.HERE)))
        port = cls.srv.server_address[1]
        handler.allowed_origins = {f"http://localhost:{port}"}
        handler.allowed_hosts = {f"localhost:{port}"}
        cls.port = port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for s in (cls.srv, cls.alm_srv):
            s.shutdown()

    def setUp(self):
        FakeAlm.seen.clear()

    def req(self, method, path, headers=None, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": f"localhost:{self.port}", "Cookie": "ecualm_sid=ok; other=1"}
        h.update(headers or {})
        c.request(method, path, body=json.dumps(body) if isinstance(body, dict) else body, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, json.loads(data or b"{}")

    WD = {"X-Web-Desktop": "1", "Content-Type": "application/json"}

    def test_start_always_asks_before_changes(self):
        code, j = self.req("POST", "/alm/agent/start?project=DADU", self.WD,
                           {"messages": [{"role": "user", "content": "SYS2-1 고쳐줘"}], "confirm_all": False,
                            "context": {"stage": "SYS2", "evil": "x"}, "images": ["a"]})
        self.assertEqual((code, j), (200, {"job": "abc123def456"}))
        _, path, headers, body = FakeAlm.seen[-1]
        self.assertEqual(path, "/api/agent/start")
        self.assertEqual(body, {"messages": [{"role": "user", "content": "SYS2-1 고쳐줘"}], "context": {"stage": "SYS2"}, "confirm_all": True})
        self.assertEqual(headers.get("X-Project"), "DADU")
        self.assertEqual(headers.get("Cookie"), "ecualm_sid=ok")

    def test_start_needs_desktop_header_and_same_site(self):
        self.assertEqual(self.req("POST", "/alm/agent/start", {"Content-Type": "application/json"},
                                  {"messages": [{"role": "user", "content": "x"}]})[0], 403)
        self.assertEqual(self.req("POST", "/alm/agent/start", dict(self.WD, Origin="https://evil.example"),
                                  {"messages": [{"role": "user", "content": "x"}]})[0], 403)
        self.assertEqual(self.req("POST", "/alm/agent/start", self.WD, {"messages": []})[0], 400)
        self.assertEqual(self.req("POST", "/alm/agent/start?project=../x", self.WD, {"messages": [{"role": "user", "content": "x"}]})[0], 400)
        self.assertEqual(self.req("POST", "/aic/alm/agent/start", self.WD, {"messages": [{"role": "user", "content": "x"}]})[0], 404)
        self.assertEqual(FakeAlm.seen, [])

    def test_job_and_decide(self):
        code, j = self.req("GET", "/alm/agent/job/abc123def456")
        self.assertEqual((code, j["state"]), (200, "waiting"))
        self.assertEqual(self.req("GET", "/alm/agent/job/..%2Fapi")[0], 400)
        self.assertEqual(self.req("GET", "/aic/alm/agent/job/abc123def456")[0], 404)
        code, _ = self.req("POST", "/alm/agent/decide", self.WD, {"job": "abc123def456", "approve": "yes"})
        self.assertEqual(code, 200)
        self.assertEqual(FakeAlm.seen[-1][3], {"job": "abc123def456", "approve": False})   # true 만 승인
        self.req("POST", "/alm/agent/decide", self.WD, {"job": "abc123def456", "approve": True})
        self.assertEqual(FakeAlm.seen[-1][3]["approve"], True)
        self.req("POST", "/alm/agent/stop", self.WD, {"job": "abc123def456"})
        self.assertEqual(FakeAlm.seen[-1][1], "/api/agent/stop")
        self.assertEqual(self.req("POST", "/alm/agent/decide", self.WD, {"job": "x/../y"})[0], 400)

    def test_not_logged_in(self):
        code, j = self.req("GET", "/alm/agent/job/abc123def456", {"Cookie": ""})
        self.assertEqual(code, 401)
        self.assertIn("로그인", j["error"])


class ChatMessagesTest(unittest.TestCase):
    def test_prompt_or_turns(self):
        self.assertEqual(launcher.chat_messages({"prompt": "안녕"}), [{"role": "user", "content": "안녕"}])
        self.assertIsInstance(launcher.chat_messages({}), str)
        turns = launcher.chat_messages({"messages": [
            {"role": "assistant", "content": "먼저 말함"}, {"role": "user", "content": "a"}, {"role": "user", "content": "b"},
            {"role": "assistant", "content": "c"}, {"role": "user", "content": "d"}]})
        self.assertEqual(turns, [{"role": "user", "content": "a\n\nb"}, {"role": "assistant", "content": "c"}, {"role": "user", "content": "d"}])
        self.assertIsInstance(launcher.chat_messages({"messages": [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}]}), str)
        self.assertIsInstance(launcher.chat_messages({"messages": [{"role": "system", "content": "x"}]}), str)
        self.assertIsInstance(launcher.chat_messages({"messages": [{"role": "user", "content": "x" * (launcher.MAX_CHAT_CHARS + 1)}]}), str)

    def _call(self, provider, data):
        seen = {}

        class R:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                if provider == "anthropic":
                    return json.dumps({"content": [{"type": "text", "text": "ok"}]}).encode()
                return json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode()

        def fake(req, timeout=0):
            seen["url"], seen["body"] = req.full_url, json.loads(req.data)
            return R()
        settings = {"provider": provider, "base_url": "http://llm", "model": "m", "api_key": "k", "key_source": "file"}
        with mock.patch.object(launcher, "llm_settings", return_value=settings), mock.patch.object(launcher.urllib.request, "urlopen", fake):
            out = launcher.llm_chat(data)
        return out, seen

    def test_turns_reach_both_providers(self):
        data = {"system": "S", "messages": [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}, {"role": "user", "content": "c"}]}
        out, seen = self._call("anthropic", data)
        self.assertEqual(out["text"], "ok")
        self.assertEqual(seen["body"]["system"], "S")
        self.assertEqual([m["content"] for m in seen["body"]["messages"]], ["a", "b", "c"])
        out, seen = self._call("openai", data)
        self.assertEqual([m["role"] for m in seen["body"]["messages"]], ["system", "user", "assistant", "user"])

    def test_images_on_user_turn(self):
        png = "iVBORw0KGgo="
        data = {"messages": [{"role": "user", "content": "이 그림", "images": [{"media_type": "image/png", "data": png}]}]}
        out, seen = self._call("anthropic", data)
        self.assertTrue(out["ok"])
        blocks = seen["body"]["messages"][0]["content"]
        self.assertEqual(blocks[0], {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": png}})
        self.assertEqual(blocks[-1], {"type": "text", "text": "이 그림"})
        out, seen = self._call("openai", data)
        parts = seen["body"]["messages"][0]["content"]
        self.assertEqual(parts[0], {"type": "text", "text": "이 그림"})
        self.assertEqual(parts[1]["image_url"]["url"], "data:image/png;base64," + png)
        # 글만 있는 말은 그대로 문자열
        out, seen = self._call("anthropic", {"messages": [{"role": "user", "content": "a"}]})
        self.assertEqual(seen["body"]["messages"][0]["content"], "a")

    def test_images_are_checked(self):
        ok = {"media_type": "image/jpeg", "data": "AAAA"}
        cm = launcher.chat_messages
        self.assertIsInstance(cm({"messages": [{"role": "user", "content": "x", "images": [{"media_type": "text/html", "data": "AAAA"}]}]}), str)
        self.assertIsInstance(cm({"messages": [{"role": "user", "content": "x", "images": [{"media_type": "image/png", "data": "<script>"}]}]}), str)
        self.assertIsInstance(cm({"messages": [{"role": "user", "content": "x", "images": [{"media_type": "image/png", "data": "A" * (launcher.MAX_IMAGE_B64 + 4)}]}]}), str)
        self.assertIsInstance(cm({"messages": [{"role": "user", "content": "x", "images": [ok] * (launcher.MAX_CHAT_IMAGES + 1)}]}), str)
        self.assertIsInstance(cm({"messages": [{"role": "user", "content": "x"}, {"role": "assistant", "content": "y", "images": [ok]}, {"role": "user", "content": "z"}]}), str)
        self.assertIsInstance(cm({"messages": [{"role": "user", "content": "x", "images": "nope"}]}), str)
        merged = cm({"messages": [{"role": "user", "content": "a", "images": [ok]}, {"role": "user", "content": "b", "images": [ok]}]})
        self.assertEqual(merged, [{"role": "user", "content": "a\n\nb", "images": [ok, ok]}])


if __name__ == "__main__":
    unittest.main()
