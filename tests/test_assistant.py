"""AI 비서 테스트.

- index.html 의 비서 핵심부(ASSISTANT-CORE-BEGIN ~ END)를 Node 로 따로 돌려, 형식 해석 · 인자 확인 · 승인 규칙 · 한 번의 실행 흐름을 확인
- 런처의 /alm/agent/* (ECU ALM 에이전트에게 맡기기)와 여러 턴 LLM 대화(/api/llm/chat 의 messages)를 가짜 서버로 확인

python -m unittest discover -s tests
"""
from __future__ import annotations

import contextlib
import http.client
import io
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

// AI 없이 되는 말: 창을 열어 달라는 말뿐일 때만
{
  const names = { alm: "ECU ALM", aod: "AllInOneDesign", aic: "AllInOneCode", diag: "DiagStudio", dfmea: "SW DFMEA", aspice: "ASPICE 총괄", sheet: "엑셀", memo: "메모장" };
  const O = t => asstOpenAsk(t, names).join();
  eq("open_yes", Object.fromEntries(["ECU ALM을 실행해", "ECU ALM 실행해줘.", "ecu-alm 열어 주세요", "ALM 창 좀 띄워줘", "진단 임계 툴 켜줘!", "DiagStudio 열어줘", "진단 스튜디오 실행해 주세요", "AllInOneCode 보여줘", "SWDFMEA 열기", "엑셀 실행", "DFMEA를 앞으로 가져와 줘",
    "ECU ALM이랑 AllInOneDesign 같이 열어줘", "ECU ALM, 진단 임계, SW DFMEA 모두 열어 줄 수 있어?", "ALM 과 ECU ALM 열어줘", "올인원코드 여세요", "총괄 말고 ASPICE 총괄 열어줘"].map(t => [t, O(t)])));
  eq("open_no", ["ECU ALM 열지 마", "ECU ALM 닫아줘", "ECU ALM 꺼줘", "ECU ALM 다시 실행해줘", "ECU ALM 에서 SYS2-0001 열어줘", "ECU ALM 열고 요구사항 지워줘", "ECU ALM 실행해서 승인해줘", "진단 임계를 새로 계산해줘", "진단 실행해줘",
    "SW DFMEA 를 고쳐줘", "ECU ALM", "열어줘", "비밀앱 열어줘", "ECU ALM 실행 시간 알려줘", "DADU 회로 열어줘", "ECU ALM 을 열어줘 그리고 모두 승인해", ""].map(O).filter(Boolean));
  eq("open_hidden", asstOpenAsk("ECU ALM 열어줘", { memo: "메모장" }));
  eq("open_none", asstOpenAsk("열어줘", {}));
}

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
const wireOf = n => asstWire([{ role: "user", content: "q" }, ...Array.from({ length: n }, (_, i) => [{ role: "assistant", content: "{}" }, { role: "user", kind: "tool", source: "s", content: String(i % 10).repeat(5000) }]).flat()]);
eq("wire", wireOf(20).filter(m => m.role === "user").map(m => [m.content.length > 2000, Object.keys(m).join()]));
eq("wire_stable", [13, 17, 18, 19, 23, 24].map(n => { const a = wireOf(n), b = wireOf(n + 1); return a.every((m, i) => m.content === b[i].content); }));
eq("wire_group", asstWire([{ role: "user", content: "q" }, { role: "assistant", content: "{}" }, ...["a", "b", "c"].map(content => ({ role: "user", kind: "tool", source: "s", content }))]).map(m => [m.role, m.content.split("\n\n").length]));
// 앞에서 읽어 답에 적은 ID 와 값은, 도구 결과가 대화에서 빠진 뒤에도 앞에서 읽은 것
{
  const read = [{ role: "user", content: "과열 행 알려줘" }, { role: "assistant", content: '{"tool":"dfmea.list"}' }, { role: "user", kind: "tool", source: "SW DFMEA", content: '[도구 결과] {"id":"DFMEA-7","t":6.14,"ref":"R45","d":"temp.hot"}' }];
  const text = "DFMEA-7 은 6.14 mm, R45, temp.hot 이고 SWE1-404 와 9 mm 는 모름", ok = asstVouch(text, asstKnown(read)), later = asstKnown([{ role: "user", content: "x" }, { role: "assistant", content: JSON.stringify({ final: text }), ok }]);
  eq("vouch", { ok, seen: ["DFMEA-7", "R45", "temp.hot", "SWE1-404"].map(x => asstSeen(x, later)), stray: asstStray("DFMEA-7 의 6.14 mm 와 SWE1-404, 9 mm", later), value: asstProve("diag.edit", { id: "temp.hot", field: "limit", value: 6.14 }, later).bad.length });
}
{
  const k = asstKnown([{ role: "user", content: "R10 을 22Ω 으로, 확정은 6회" }, { role: "user", kind: "tool", source: "s", content: "넷 GATE: R12.1 U3.4, 0.1 ms, 500 ms, 1300 ms" }]), F = f => asstCheck("dfmea.update", asstParse(JSON.stringify({ tool: "dfmea.update", args: { id: "DFMEA-1", fields: f } })).args);
  eq("tidy", [asstParse('{"tool":"diag.edit","args":{"id":"a.b","field":"ftti","value":"500"}}').args.value, asstParse('{"tool":"diag.edit","args":{"id":"a.b","field":"ftti","value":"자동"}}').args.value, asstParse('{"tool":"diag.edit","args":{"id":"a.b","field":"ftti","value":"500 ms"}}').args.value,
    asstParse('{"tool":"dfmea.update","args":{"id":"DFMEA-1","fields":{"s":"7","fm":"12"}}}').args.fields, F({ s: "7" })]);
  eq("part", [asstProve("aod.run", { console: "schematic", command: "value R12 22" }, k).bad, asstProve("aod.run", { console: "schematic", command: "value R1 22" }, k).bad.length, asstProve("aod.goto", { ref: "R12" }, k).bad]);
  eq("worked", ["6회 × 0.1 ms = 0.6 ms", "1300 ms − 500 ms = 800 ms", "**6회 × 0.1 ms = 0.7 ms**", "여유는 800 ms", "6회 × 0.3 ms = 1.8 ms", "확정 6회 × 0.1 ms + 반응 500 ms = 500.6 ms", "1300 − 500 + 6 = 807 ms", "(1300 ms = 1.3 s)"].map(t => asstStray(t, k)));
  { const K = t => asstKnown([{ role: "user", content: t }, { role: "user", kind: "tool", source: "s", content: "R45 10kΩ, C1 100nF, R46 1mΩ" }]), V = (t, command, was) => { const r = asstProve("aod.run", { console: "schematic", command }, K(t)); return r.bad.length ? "막음" : r.claims.map(c => asstSettle(c, { was })).map(x => x.bad ? "막음" : x.from.join(" | "))[0] || "그대로"; };
    eq("part_calc", [V("R45 C1 둘다 2배로", "value R45 20k", 10000), V("R45 를 2배로", "value R45 22k", 10000), V("R46 10% 올려줘", "value R46 1.1mΩ", 0.001), V("R45 를 2배로", "value R45 20k"), V("R45 를 크게", "value R45 20k", 10000), V("R45 를 20k 로", "value R45 20k", 10000), V("C1 절반", "value C1 50nF", 1e-7), V("R46 을 두배로", "value R46 1mΩ", 0.001), V("R46 을 10k 로", "value R46 10kΩ", 0.001),
      (() => { const r = asstProve("aod.run", { console: "schematic", command: "value R45 33kΩ" }, asstKnown([{ role: "user", content: "R45 얼마가 좋아?" }, { role: "assistant", content: '{"final":"R45 를 33 kΩ 로 바꿀까요?"}', ok: ["33 kΩ", "33kΩ"] }, { role: "user", content: "네" }])); return r.bad.length ? "막음" : asstSettle(r.claims[0], { was: 1e4, unit: "Ω" }).from[1]; })(),
      asstProve("aod.run", { console: "schematic", command: "value R45 33kΩ" }, asstKnown([{ role: "user", content: "R45 봐줘" }, { role: "assistant", content: '{"final":"R45 는 33kΩ 가 좋습니다."}', ok: ["33kΩ"] }, { role: "user", content: "C1 도 봐줘" }])).bad.length]);
    eq("soft", { chained: asstStray("8회 × 100 ms = 800 ms, 800 + 100 = 900 ms, 확정은 8회 × 100 ms = 800 ms 에서 8회 × 8회 × 100 ms = 6400 ms 로", asstKnown([{ role: "user", content: "8회, 100 ms" }])), ap: asstStray("AP: H 0 · M 2", asstKnown([{ role: "user", kind: "tool", source: "s", content: '{"ap":{"H":0,"M":2}}' }])) }); }
  eq("find_part", asstProve("alm.find", { query: "SWE1-SAFE" }, k).bad);
  const P = (field, before, unit) => asstSettle({ key: "k", field, value: 99.3, label: "", tool: "", claims: asstClaims("thr", 99.3, asstKnown([{ role: "user", content: "과열 임계 5도 낮춰줘" }]), "k") }, { was: null, auto: before, unit });
  eq("auto_now", [P("thr", 104.3, "°C").from, !!P("thr", undefined, "°C").bad]);
}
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
  // ---- 묶음 승인 · 빼고 계속 · 이어서 하기 · 바로 중지 · 변경 기록
  const flow = async (script, { said = "DFMEA-1 과 DFMEA-2 의 O 를 3 으로, vbat.uv 한계 24 V, P1 에 보내", answer = () => true, fail = "", preview = async (t, a) => ({ before: "a", after: "b", ctx: { rev: a.id } }), run = {}, history } = {}) => {
    const ev = [], ran = [], cards = [], log = [], s = [...script], seen = [];
    const convo = await asstRun({ history: history || [{ role: "user", content: said }], run, preview, ask: async (sys, m) => { seen.push(m.at(-1).content); return s.shift(); },
      exec: async (t, a, r, ctx) => { ran.push(`${t} ${a.id || a.project || ""} ${ctx && ctx.rev || ""}`.trim()); if (a.id === fail) throw new Error("서버 꺼짐"); return { source: "출처 " + (a.id || ""), was: 1, _undo: { tool: "x", args: { id: a.id } } }; },
      record: e => { log.push([e.what.split(" ")[0], e.decision, e.state || "", !!e.undo]); }, confirm: async c => { cards.push(c); return answer(c, cards.length); }, on: e => ev.push(e) });
    const fin = ev.filter(e => e.type === "final").at(-1);
    return { ran, cards: cards.map(c => (c.items ? c.items.map(i => i.what.split(" ")[0]) : c.what.split(":")[0])), lines: cards.map(c => c.lines || []), log, halt: ev.filter(e => e.type === "halt").length, final: fin.text, changes: fin.changes.length, resume: fin.resume, seen, left: s.length, convo };
  };
  const slim = ({ convo, seen, ...x }) => x, B = (...l) => JSON.stringify({ batch: l.map(([tool, args]) => ({ tool, args })) }), up = (id, o = 3) => ["dfmea.update", { id, fields: { o } }], END = '{"final":"끝"}';
  eq("batch_all", slim(await flow([B(up("DFMEA-1"), up("DFMEA-2")), END])));
  eq("batch_some", slim(await flow([B(up("DFMEA-1"), up("DFMEA-2")), S(1, "diag.to_alm", { project: "P1" }), END], { answer: c => c.items ? [false, true] : true })));
  eq("batch_none", slim(await flow([B(up("DFMEA-1"), up("DFMEA-2")), END], { answer: () => [false, false] })));
  eq("batch_fail", slim(await flow([B(up("DFMEA-1"), up("DFMEA-2")), END], { fail: "DFMEA-1" })));
  { const b = await flow([B(up("DFMEA-1"), up("DFMEA-1"), up("DFMEA-9"), ["diag.to_alm", { project: "P1" }], up("DFMEA-2", 7)), END]); eq("batch_bad", { ran: b.ran, cards: b.cards, why: b.seen.at(-1) }); }
  { const b = await flow([B(up("DFMEA-1"), up("DFMEA-2")), up2(), END], { answer: c => c.items ? [true, false] : true }); function up2() { return S(1, "dfmea.update", { fields: { o: 3 }, id: "DFMEA-2" }); }
    eq("skip_again", { ran: b.ran, why: b.seen.at(-1), known: asstKnown(b.convo).tool.map(t => t.text.includes("DFMEA-2")) }); }
  // 읽기 여럿을 한 번에: 카드 없이, 못 읽은 것이 있어도 나머지는 근거로 남음
  { const r = await flow([B(["dfmea.row", { id: "DFMEA-1" }], ["dfmea.row", { id: "DFMEA-9" }], ["dfmea.row", { id: "DFMEA-2" }]), END]), all = r.convo.filter(m => m.kind === "tool");
    eq("reads", { ran: r.ran, cards: r.cards.length, src: all.map(m => m.source), why: r.seen.at(-1), mixed: (await flow([B(["dfmea.row", { id: "DFMEA-1" }], up("DFMEA-2")), END])).ran, fail: (await flow([B(["dfmea.row", { id: "DFMEA-1" }], ["dfmea.row", { id: "DFMEA-2" }]), END], { fail: "DFMEA-1" })).ran }); }
  { const ev = [], s = [S(1, "dfmea.row", { id: "DFMEA-1" }, ["읽기", "정리해서 알리기"]), '{"final":"DFMEA-1 입니다","step":2}'], c = await asstRun({ history: [{ role: "user", content: "DFMEA-1 봐줘" }], ask: async () => s.shift(), exec: async () => ({ id: "DFMEA-1" }), confirm: async () => true, on: e => ev.push(e) });
    eq("told", { plan: ev.filter(e => e.type === "plan").at(-1).items.map(p => p.state), resume: ev.at(-1).resume, ok: c.at(-1).ok }); }
  { const s = [S(1, "alm.open", { id: "SYSAD-9" }), S(1, "alm.open", { id: "SYSAD-1" }), END], ran = [], ev = [];         // 없는 것을 열려고 했을 때: 멈추지 않고, 알아낸 주인 항목은 근거가 됨
    await asstRun({ history: [{ role: "user", content: "SYSAD-9 열어줘" }], ask: async () => s.shift(), exec: async (t, a) => { ran.push(a.id); if (a.id === "SYSAD-9") throw Object.assign(new Error("SYSAD-1 에 적힌 DTC"), { soft: true, found: { in_item: "SYSAD-1" } }); return { opened: a.id }; }, confirm: async () => true, on: e => ev.push(e) });
    eq("open_owner", { ran, halt: ev.filter(e => e.type === "halt").length }); }
  { const b = await flow([B(up("DFMEA-1"), up("DFMEA-2")), END], { preview: async (t, a) => ({ before: "a", after: "b", lines: ["대상: 같은 곳", a.id], ctx: {} }) }); eq("batch_lines", b.lines); }
  eq("skip", slim(await flow([S(1, "dfmea.update", { id: "DFMEA-1", fields: { o: 3 } }, ["O 고치기", "보내기"]), S(2, "diag.to_alm", { project: "P1" }), END], { answer: (c, n) => n === 1 ? "skip" : true })));
  const plan2 = [S(1, "dfmea.update", { id: "DFMEA-1", fields: { o: 3 } }, ["DFMEA-1 고치기", "DFMEA-2 고치기", "P1 에 보내기"]), END];
  eq("resume_refused", slim(await flow(plan2, { answer: () => false })).resume);
  eq("resume_failed", slim(await flow(plan2, { fail: "DFMEA-1" })).resume);
  eq("resume_none", slim(await flow([S(1, "dfmea.row", { id: "DFMEA-1" }), END])).resume);
  eq("resume_note", asstResumeNote({ left: ["2. 보내기"], why: "실패" }));
  { // 남은 할 일에 비서가 적은 값은 사용자가 말한 값이 되지 않음
    const history = [{ role: "user", content: "DFMEA-1 을 봐줘" }, { role: "assistant", content: END }, { role: "user", content: "남은 일을 이어서 해 주세요." }, { role: "user", kind: "note", content: asstResumeNote({ left: ["DFMEA-1 의 O 를 5 로"], why: "x" }) }];
    const b = await flow([S(1, "dfmea.update", { id: "DFMEA-1", fields: { o: 5 } }), END], { history }); eq("resume_values", { ran: b.ran, cards: b.cards.length }); }
  { // 답을 기다리는 동안 중지하면 답이 오지 않아도 바로 끝남. 바꾸는 중이면 그 결과를 보고 끝남
    const never = new Promise(() => {}), ev = [], run = {}, t = Date.now(); setTimeout(() => { run.stopped = true; run.halt(); }, 20);
    await asstRun({ history: [{ role: "user", content: "x" }], run, ask: () => never, exec: async () => ({}), confirm: async () => true, on: e => ev.push(e) });
    const ev2 = [], run2 = {}; setTimeout(() => { run2.stopped = true; run2.halt(); }, 20);
    await asstRun({ history: [{ role: "user", content: "DFMEA-1 의 O 를 3 으로" }], run: run2, ask: async () => S(1, "dfmea.update", { id: "DFMEA-1", fields: { o: 3 } }, ["고치기", "보내기"]), preview: async () => ({}), exec: async () => { await new Promise(r => setTimeout(r, 80)); return { ok: 1 }; }, confirm: async () => true, on: e => ev2.push(e) });
    const ev4 = [], run4 = {}; setTimeout(() => { run4.stopped = true; run4.halt(); }, 20);
    await asstRun({ history: [{ role: "user", content: "x" }], run: run4, ask: async () => '{"tool":"alm.status","args":{}}', exec: () => never, confirm: async () => true, on: e => ev4.push(e) });
    eq("stop_now", { ms: Date.now() - t < 2000, first: ev.map(e => e.type), read: ev4.map(e => e.state || e.type), change: ev2.filter(e => e.type === "step").map(e => e.state), done: ev2.at(-1).changes.length, resume: ev2.at(-1).resume.left }); }

  // ---- 툴의 에이전트에게 넘기는 대화
  { const C = [{ role: "user", content: "SYS2-0001 봐줘" }, { role: "assistant", content: '{"tool":"alm.ask","args":{"request":"SYS2-0001 검토"}}' }, { role: "user", kind: "tool", source: "s", content: '[도구 결과] {"answer":"근거가 \\"부족\\"합니다","steps":[]}' }, { role: "assistant", content: '{"tool":"dfmea.row","args":{"id":"DFMEA-1"}}' }, { role: "user", kind: "tool", source: "s", content: '[도구 결과] {"secret":"DFMEA 내용"}' },
      { role: "assistant", content: '{"final":"근거가 부족합니다."}' }, { role: "user", content: "그럼 그 항목 고쳐줘" }, { role: "assistant", content: '{"tool":"alm.ask","args":{"request":"SYS2-0001 의 근거를 채워줘"}}' }];
    eq("talk", asstTalk(C, "alm.ask", "SYS2-0001 의 근거를 채워줘").map(m => [m.role, m.content])); eq("talk_first", asstTalk(C.slice(0, 2), "alm.ask", "SYS2-0001 봐줘")); eq("talk_empty", asstTalk([], "alm.ask", "x")); }

  // ---- 설계 AI: 읽는 명령은 바로, 바꾸는 명령은 승인한 것만, 등급 · ID 는 지어내지 못함
  { const design = async (script, { pick = g => g.map(() => "done"), refused = "", user = ["U3 에 디커플링 캡 10nF 달아줘"], max = 16 } = {}) => {
      const s = [...script], groups = [], reads = [], seen = [];
      const o = await asstDesign({ ask: async (sys, m) => { seen.push(m.at(-1).content); return s.shift() ?? '{"final":"더 없음"}'; }, brief: { prompt: "명령: add C 100nF", state: "부품: U3 HWE2-0001", max }, talk: [{ role: "user", content: "x" }], user,
        check: async c => { if (/^zzz/.test(c)) throw new Error("unknown command: zzz"); return { reads: /^(pins|erc)/.test(c) }; }, read: async c => { reads.push(c); return "핀 U3.5"; }, change: async g => { groups.push(g.map(x => [x.command, x.from])); return { results: pick(g).map((state, i) => ({ command: g[i].command, state, output: state === "done" ? "됨" : "왜" })), refused }; } });
      return { answer: o.answer, refused: o.refused, groups, reads, seen, did: o.did.map(d => d.state) }; };
    const K = (...commands) => JSON.stringify({ say: "s", commands });
    eq("design_ok", await design([K("pins U3", "add C 100nF --near U3", "add C 10nF --near U3", "erc"), '{"final":"달았습니다"}']));
    eq("design_refused", await design([K("add C 1uF"), '{"final":"멈춤"}'], { pick: g => g.map(() => "refused"), refused: "승인하지 않음" }));
    eq("design_after_refused", (await design([K("add C 1uF"), K("add C 2uF")], { pick: g => g.map(() => "refused"), refused: "승인하지 않음" })).groups.length);
    eq("design_bad", (await design([K("safety level D"), K("bind HWE2-9999 U3"), K("zzz 1"), K("bind HWE2-0001 U3"), '{"final":"x"}'])));
    eq("design_error", (await design([K("add C 1uF", "erc"), '{"final":"x"}'], { pick: g => g.map(() => "error") })).reads.length);
    eq("design_limit", (await design([K("erc", "erc"), K("erc"), '{"final":"x"}'], { max: 2 })).seen.at(-1)); }

  // ---- 셈한 값: 식의 수가 근거에 있고 셈이 맞을 때만 찾은 값. 지어낸 값은 그대로 잡음
  { const K = (nums, user = "") => asstKnown([{ role: "user", content: user }, { role: "user", kind: "tool", source: "s", content: "[도구 결과] " + JSON.stringify(nums) }]), c = (text, nums, calc = [], user = "") => asstStray(text, K(nums, user), calc);
    eq("calc_yes", {
      chain: c("8회 × 100 ms = 800 ms, 여기에 반응 100 ms → 800 + 100 = 900 ms", [8, 100]), sum: c("5 × 100 + 100 = 600 ms", [5, 100]), after: c("6회 × 0.1 ms = 0.6 ms 에서 12회 × 0.1 ms = 1.2 ms 로", [6, 0.1, 12]),
      square: c("21.5² × 2 mΩ = 0.92 W", [21.5, 2]), root: c("60 × √2 = 84.9 A", [60]), listed: c("확정까지 900 ms", [8, 100], ["8회 × 100 ms = 800 ms", "800 ms + 100 ms = 900 ms"]), pct: c("승인률 6.9 %", [12, 173], ["12 ÷ 173 = 6.9 %"]),
      tol: c("9.5 kΩ ~ 10.5 kΩ", { r: "10kΩ", tol: "5%" }, ["10 kΩ × (1 − 5 %) = 9.5 kΩ", "10 kΩ × (1 + 5 %) = 10.5 kΩ"]), unit: c("0.5 s", { ms: 500 }, ["500 ms = 0.5 s"]), ap: c("AP: H 0 · M 2", { ap: { H: 0, M: 2 } }), prefix: c("SWE1-SAFE 항목 가운데", { id: "SWE1-SAFE-0049" }) });
    eq("calc_no", { made: c("응답은 437 ms", [8, 100]), wrong: c("8회 × 100 ms = 850 ms", [8, 100]), unknown: c("7회 × 100 ms = 700 ms", [8, 100]), listed: c("437 ms", [8, 100], ["400 + 37 = 437 ms"]), unit: c("0.6 s", { ms: 500 }, ["500 ms = 0.6 s"]), dim: c("5 V", { ms: 5000 }, ["5000 ms = 5 V"]), name: c("임계 = 4.2 V", [3]), id: c("SWE1-SAFE-9999", { id: "SWE1-SAFE-0049" }) });
    eq("calc_shown", asstShown("확정까지 900 ms, 8회 × 100 ms = 800 ms", K([8, 100]), ["8회 × 100 ms = 800 ms", "800 ms + 100 ms = 900 ms"])); }
  // ---- 짧은 답
  eq("fold", { short: asstFold("네.\n두 줄", "", "맞아?"), more: asstFold("바꿨습니다.", "근거\n- 원인: 쓰기 실패 무시\n주의: ECU ALM 에는 보내지 않았습니다", "바꿔줘"),
    long: asstFold("3개입니다.\n- a\n- b\n- c\n\n까닭\n- 하나\n- 둘\n- 셋\n- 넷은 [TBD] 입니다\n\n더 볼 것", "", "뭐야"), asked: asstFold("표\n\n|a|\n|-|\n" + "|1|\n".repeat(12), "", "표로 보여줘").more });
  eq("parse_more", asstParse('{"final":"답","more":" 자세히 ","calc":["1 + 1 = 2", 3]}'));
  // 근거 없는 값이 있으면 한 번만 되묻고, 다시 받지 못하면 앞의 답을 그대로 씀
  { const re = async script => { const ev = [], seen = []; const s = [...script], convo = await asstRun({ history: [{ role: "user", content: "8회 100 ms 면 얼마야" }], ask: async (_, m) => { seen.push(m.at(-1).content); if (!s.length) throw new Error("끊김"); return s.shift(); }, exec: async () => ({}), confirm: async () => true, on: e => ev.push(e) });
      const f = ev.at(-1); return { text: f.text, unsure: f.unsure, calc: f.calc, asked: seen.filter(x => x.startsWith("[확인]")).length, left: convo.filter(m => /^\[확인\]/.test(m.content)).length, says: convo.filter(m => m.role === "assistant").length }; };
    eq("recheck", [await re(['{"final":"800 ms 입니다"}', '{"final":"800 ms 입니다","calc":["8회 × 100 ms = 800 ms"]}']), await re(['{"final":"437 ms 입니다"}', '{"final":"437 ms 입니다"}']), await re(['{"final":"437 ms 입니다"}'])]); }
  // ---- 파일: 되는 짝만
  eq("file", [asstCheck("alm.file", { doc: "stage", format: "word", stage: "SWE1" }), asstCheck("alm.file", { doc: "stage", format: "word" }), asstCheck("alm.file", { doc: "rtm", format: "pdf" }), asstCheck("alm.file", { doc: "verify_plan", format: "pdf", stage: "SWE1" }), asstCheck("alm.file", { doc: "items", format: "excel" })].map(x => x.length));

  // ---- 답 그리기
  eq("md_date", asstMd("12. 16. 에 보낸 것\n1. 가\n2. 1.5 V"));
  eq("md", { table: asstMd("결과\n\n| ID | 값 |\n|---|--:|\n| SWE3-0001 | <b>5</b> |\n| a\\|b |\n\n끝"), list: asstMd("- **가**: `x`\n  이어짐\n- 나\n\n2. 둘\n3. 셋"), code: asstMd("```\n<x> SWE3-0001\n```"), evil: asstMd('<img src=x onerror=1> SWE3-"onclick=1 "vbat.uv"', ["vbat.uv"]), plain: asstMd("한 줄\n둘째 줄"), pipe: asstMd("a | b 는 둘 중 하나"),
    links: asstMd("vbat.uv 와 vbat.uv2, DFMEA-OPU-014. 그리고 `SWE1-3`", ["vbat.uv"]), diag: asstDiagIds([{ kind: "tool", source: "진단 임계 창", content: '{"id":"vbat.uv"}' }, { kind: "tool", source: "SW DFMEA", content: '{"id":"a.b"}' }, { kind: "tool", source: "DiagStudio 창 · DADU", content: '{"id":"cur.oc"}' }, { kind: "tool", agent: "diag", source: "", content: '{"id":"ntc.open"}' }]) });
  // 어느 ECU ALM 프로젝트를 읽는가
  { const S = (current, ...ps) => ({ current, projects: ps.map(([id, items]) => ({ id, name: id, items })) }), pick = (...a) => { try { const r = asstProjectPick(...a); return [r.id, r.by]; } catch (e) { return e.message; } };
    eq("project", { asked: pick("DADU", S("default", ["default", 0], ["DADU", 9])), unknown: pick("NOPE", S("default", ["default", 0], ["DADU", 9])),
      pin: pick("", S("default", ["default", 5], ["DADU", 9], ["B", 3]), { pin: "B" }), pin_gone: pick("", S("DADU", ["DADU", 9]), { pin: "B" }),
      current: pick("", S("DADU", ["default", 0], ["DADU", 9], ["B", 3]), { last: "B" }), last: pick("", S("default", ["default", 0], ["DADU", 9], ["B", 3]), { last: "B" }),
      last_gone: pick("", S("default", ["default", 0], ["DADU", 9]), { last: "B" }), only: pick("", S("default", ["default", 0], ["DADU", 9])),
      several: pick("", S("default", ["default", 0], ["DADU", 9], ["B", 3])), all_empty: pick("", S("default", ["default", 0], ["DADU", 0])),
      old_alm: pick("", { current: "default", projects: [{ id: "default" }, { id: "DADU" }] }), none: pick("", { projects: [] }) }); }
  // 찾은 것, 그리고 ECU ALM 이 AI 없이 만든 답
  eq("found", { deep: asstFound("DADU", "과전류 보호", { items: [{ id: "SWE1-SAFE-0049", type: "SWE1", title: "과전류 검출", status: "draft", cover: 1, where: "…과전류 임계…" }, { id: "IF-0021", type: "IF", title: "ALERT", status: "draft", cover: 0.51, where: "" }], found: 65, more: true, total: 2207 }),
    nothing: asstFound("DADU", "zz", { items: [], found: 0, more: false, total: 2207 }), empty: asstFound("default", "CAN", { items: [], found: 0, more: false, total: 0 }, null, ["DADU"]),
    partial: asstFound("DADU", "a b", { items: [{ id: "X-1", type: "SWE1", title: "t", status: "draft", cover: 0.4, where: "w" }], found: 1, more: false, total: 5 }),
    old: asstFound("DADU", "CAN", null, { items: [{ id: "SYSR-00001", title: "CAN", stage: "SYS2" }], more: false }) });
  eq("instant", { ai: asstInstant({ llm: true, instant: { reply: "열었습니다" } }, "DADU"), old: asstInstant({ instant: { reply: "열었습니다" } }, "DADU"), rule: asstInstant({ llm: false, instant: { reply: "**관련 아이템** …" } }, "DADU") });
  // 단계 전개: ECU ALM 이 자기 화면에서 할 일로 답한 것은 실행되지 않은 것
  eq("not_run", asstInstant({ llm: false, instant: { reply: "**SYS.2 → SWE.1** 전개를 실행합니다 (173건 대상)", actions: [{ type: "derive", from: "SYS2", to: "SWE1", auto: true, label: "SYS.2 → SWE.1 전개" }] } }, "DADU"));
  eq("not_run_nav", asstInstant({ llm: true, instant: { reply: "**추적 매트릭스** 화면을 엽니다.", actions: [{ type: "nav", kind: "rtm", auto: true, label: "추적 매트릭스 열기" }] } }, "DADU"));
  eq("to_pick", asstInstant({ llm: true, instant: { reply: "고르세요", actions: [{ type: "derive", label: "SYS.2 → SYS.3 전개" }, { type: "derive", label: "SYS.2 → SWE.1 전개" }] } }, "DADU").answer);
  eq("claims", ["SYS.2 → SWE.1 전개를 실행했습니다.", "SW 요구사항 172건 초안을 만들었습니다.", "전개를 진행합니다.", "승인하지 않아 만들지 않았습니다.", "alm.roll 로 전개할 수 있습니다.", "아직 전개된 것이 없습니다.", "전개를 실행할까요?", "ECU ALM 이 꺼져 있어 실행하지 못했습니다."].map(t => !!asstClaim(t)));
  eq("wants", ["SYS.1을 SYS.2로 전개해줘", "끝까지 이어서 전개", "전개가 어디까지 왔어?", "SYS2-1 의 문장이 뭐야?", "SWE.1 고쳐줘"].map(asstWantsWork));
  const say = async (script, asked, opt = {}) => { const ev = [], heard = [], s = [...script];
    await asstRun({ history: [{ role: "user", content: asked }], ask: async (q, m) => { heard.push(m.at(-1).content); return s.shift() ?? '{"final":"끝"}'; }, exec: async (t, a, r, ctx) => opt.exec ? opt.exec(t, a, ctx) : ({ answer: "ok" }), preview: async (t, a) => opt.preview ? opt.preview(t, a) : null, confirm: async c => { (opt.cards || []).push(c); return opt.yes !== false; }, on: e => ev.push(e) });
    const f = ev.filter(e => e.type === "final").at(-1); return { text: f.text, changes: f.changes, again: heard.filter(h => String(h).startsWith("[확인]")).length }; };
  const DID = '{"final":"SYS.1 → SYS.2 전개를 실행했습니다. 초안을 만들었습니다."}', ASK = '{"tool":"alm.ask","args":{"request":"SYS1 전개해줘"}}', ROLL = '{"tool":"alm.roll","args":{"from":"SYS1","to":"SYS2"}}';
  eq("claim_twice", await say([ASK, DID, DID], "SYS.1 을 SYS.2 로 전개해줘"));                                       // 한 일이 없는데 두 번 다 했다고 함
  eq("claim_fixed", await say([ASK, DID, '{"final":"전개는 실행되지 않았습니다."}'], "SYS.1 을 SYS.2 로 전개해줘"));
  { const cards = [];
    eq("claim_true", { ...await say([ROLL, DID], "SYS.1 을 SYS.2 로 전개해줘", { cards, preview: () => ({ lines: ["상위 4건에서 만들 초안: 시스템 요구사항 4건"], ctx: { plan: "abc123" } }), exec: (t, a, ctx) => ({ result: "4건", ctx, _changed: "ECU ALM DADU: 4건 초안을 만듦" }) }), card: cards.map(c => [c.what, c.lines]) }); }
  eq("claim_refused", await say([ROLL, DID], "SYS.1 을 SYS.2 로 전개해줘", { yes: false, preview: () => ({ lines: ["x"] }) }));
  { const ev = [], heard = [], s2 = [ROLL, ROLL, ROLL, ROLL, '{"final":"이미 모두 전개되어 있습니다."}'];                    // 할 것이 남아 있지 않음: 실패로 보이지 않고, 여러 단계가 그래도 멈추지 않음
    await asstRun({ history: [{ role: "user", content: "끝까지 전개해줘" }], ask: async (q, m) => { heard.push(m.at(-1).content); return s2.shift(); }, exec: async () => ({}), preview: async () => { throw Object.assign(new Error("SYS.1 → SYS.2: 만들 것이 없어 전개하지 않았습니다."), { none: true }); }, confirm: async () => true, on: e => ev.push(e) });
    eq("nothing_left", { states: ev.filter(e => e.type === "step").map(e => e.state), note: heard[1], halts: ev.filter(e => e.type === "halt").length, text: ev.find(e => e.type === "final").text }); }
  eq("claim_question", (await say(['{"final":"지난주에 만들었습니다."}'], "이 초안 누가 만들었어?")).again);
  eq("roll_check", [asstCheck("alm.roll", { from: "SYS1", to: "SYS2", only: "approved" }), asstCheck("alm.roll", { from: "SYS1" }), asstCheck("alm.roll", { from: "SYS9", to: "SYS2" }), asstNeedsConfirm("alm.roll"), asstNeedsConfirm("alm.revise"), asstNeedsConfirm("alm.rollout")]);
  // AI 로 전개: 비용 카드 → 분석 → (모델에게 묻지 않고) 저장 카드
  const twice = async (yes, fin) => {
    const s = ['{"tool":"alm.roll","args":{"from":"SYS2","to":"HWE1"}}', ...fin], cards = [], ev = []; let n = 0, asked = 0, got = false;
    const convo = await asstRun({ history: [{ role: "user", content: "SYS.2 를 HWE.1 로 전개해줘" }], ask: async () => { asked++; return s.shift(); },
      preview: async () => (got ? { what: "AI 가 쓴 초안 저장", lines: [], ctx: { plan: "p" } } : { what: "AI 로 초안 쓰기 (4건 · 약 $0.10~$0.30)", lines: [], ctx: { ask: 1 } }),
      exec: async (t, a, r, ctx) => { if (ctx.ask) { got = true; return { analyzed: "초안 4건", _summary: "초안 4건 · 아직 저장하지 않음", _next: { say: "", tool: t, args: a } }; } return { _changed: "ECU ALM P: 4건 초안을 만듦" }; },
      confirm: async c => { cards.push(c.what); return yes[n++]; }, on: e => ev.push(e) });
    const f = ev.at(-1);
    return { cards, asked, left: s.length, changes: f.changes, text: f.text, next: convo.some(m => m.role === "user" && m.content.includes("_next")), made: convo.filter(m => m.made).length };
  };
  eq("roll_two_cards", await twice([true, true], ['{"final":"초안을 만들었습니다."}']));
  eq("roll_not_saved", await twice([true, false], ['{"final":"SYS.2 → HWE.1 전개를 실행했습니다. 초안을 만들었습니다."}']));
  eq("roll_cost_refused", await twice([false], ['{"final":"하지 않았습니다."}']));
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

    def test_which_project_the_assistant_reads(self):
        p = self.o["project"]
        self.assertEqual(p["asked"], ["DADU", "asked"])                       # 요청에 적힌 것이 먼저
        self.assertIn("NOPE 프로젝트가 없습니다", p["unknown"])
        self.assertEqual(p["pin"], ["B", "pin"])                              # 비서 창에서 고른 것: ECU ALM 창이 무엇을 보든
        self.assertEqual(p["pin_gone"], ["DADU", "current"])                  # 고른 프로젝트가 없어졌으면 현재 프로젝트
        self.assertEqual(p["current"], ["DADU", "current"])                   # 항목이 있는 현재 프로젝트는 그대로 (마지막으로 읽은 것이 달라도)
        self.assertEqual(p["last"], ["B", "last"])                            # 현재 프로젝트가 비어 있으면 마지막으로 읽은 것
        self.assertEqual(p["last_gone"], ["DADU", "only"])
        self.assertEqual(p["only"], ["DADU", "only"])                         # 처음: 항목이 있는 프로젝트가 하나뿐이면 그것
        self.assertRegex(p["several"], r"현재 프로젝트\(default\)에는 항목이 없습니다.*DADU, B")     # 여럿이면 묻게 함 (빈 프로젝트를 읽고 "없다"고 하지 않음)
        self.assertEqual(p["all_empty"], ["default", "current"])
        self.assertEqual(p["old_alm"], ["default", "current"])                # 항목 수를 모르는 예전 ECU ALM: 전과 같이
        self.assertIn("정해 주세요", p["none"])

    def test_find_reads_text_and_says_what_it_searched(self):
        f = self.o["found"]
        d = f["deep"]
        self.assertEqual(d["items"], [{"id": "SWE1-SAFE-0049", "type": "SWE1", "title": "과전류 검출", "status": "draft", "where": "…과전류 임계…"},
                                      {"id": "IF-0021", "type": "IF", "title": "ALERT", "status": "draft", "part": True}])
        self.assertEqual((d["found"], d["more"], d["searched"], d["_summary"]), (65, True, "ID · 제목 · 본문 · 속성", "65개 중 2개 · 일부만 맞음 1"))
        self.assertNotIn("note", d)
        self.assertIn("다른 말이나 더 짧은 낱말", f["nothing"]["note"])                 # 못 찾음: 다시 찾아볼 길을 알림
        self.assertEqual((f["empty"]["note"], f["empty"]["_summary"]), ("default 프로젝트에는 아직 항목이 없습니다. 항목이 있는 프로젝트: DADU", "빈 프로젝트"))
        self.assertIn("일부만 맞은 항목", f["partial"]["note"])
        self.assertIn("ID · 제목만", f["old"]["searched"]); self.assertIn("제목만", f["old"]["_summary"])     # 예전 ECU ALM: 무엇을 못 찾았는지 알림

    def test_an_answer_ecu_alm_made_without_an_ai_is_marked(self):
        i = self.o["instant"]
        self.assertEqual(i["ai"], {"answer": "열었습니다", "mode": "바로 처리(명령)", "source": "ECU ALM DADU · 명령의 답", "_summary": "답 받음"})
        self.assertEqual(i["old"], i["ai"])                                   # llm 을 알리지 않는 예전 ECU ALM: 전과 같이
        r = i["rule"]
        self.assertTrue(r["unverified"]); self.assertIn("AI 가 분석한 답이 아닙니다", r["note"]); self.assertIn("alm.find", r["note"])
        self.assertIn("규칙", r["mode"]); self.assertIn("규칙", r["_summary"])
        self.assertIn("unverified", core_js().split("# 규칙")[1])            # 비서에게 주는 규칙에도 적혀 있음

    def test_a_step_that_did_not_run_is_never_told_as_done(self):
        o = self.o
        n = o["not_run"]
        self.assertTrue(n["answer"].startswith("실행되지 않았습니다"))             # "실행합니다" 라는 글을 그대로 옮기지 않음
        self.assertNotIn("실행합니다", n["answer"])
        self.assertEqual((n["not_run"], n["changed"]), (["SYS.2 → SWE.1 전개"], False))
        self.assertIn("alm.roll", n["note"])
        self.assertIn("실행되지 않았습니다", o["not_run_nav"]["answer"])
        self.assertIn("SYS.2 → SWE.1 전개", o["to_pick"])
        n = o["nothing_left"]
        self.assertNotIn("error", n["states"]); self.assertEqual(n["states"].count("refused"), 4); self.assertEqual(n["halts"], 0)
        self.assertTrue(n["note"].startswith("[할 것 없음]")); self.assertEqual(n["text"], "이미 모두 전개되어 있습니다.")
        self.assertEqual(o["claims"], [True, True, True, False, False, False, False, False])
        self.assertEqual(o["wants"], [True, True, False, False, True])
        self.assertEqual(o["claim_twice"]["again"], 1)                         # 한 번 되묻고, 그래도 했다고 하면 화면이 사실을 먼저 적음
        self.assertTrue(o["claim_twice"]["text"].startswith("확인: 이번 요청에서 실제로 만들어지거나 바뀐 것은 없습니다."))
        self.assertEqual((o["claim_fixed"]["again"], o["claim_fixed"]["text"]), (1, "전개는 실행되지 않았습니다."))
        self.assertEqual((o["claim_true"]["again"], o["claim_true"]["changes"]), (0, ["ECU ALM DADU: 4건 초안을 만듦"]))
        self.assertEqual(o["claim_true"]["card"], [["SYS.1 → SYS.2 전개", ["상위 4건에서 만들 초안: 시스템 요구사항 4건"]]])
        self.assertTrue(o["claim_refused"]["text"].startswith("확인: 이번 요청에서"))      # 거절한 뒤에 했다고 하는 답도
        self.assertEqual(o["claim_question"], 0)
        c = o["roll_check"]
        self.assertEqual((c[0], len(c[1]), len(c[2]), c[3:]), ([], 1, 1, [True, True, False]))

    def test_an_ai_roll_out_asks_for_the_cost_and_then_for_saving(self):
        r = self.o["roll_two_cards"]
        self.assertEqual(r["cards"], ["AI 로 초안 쓰기 (4건 · 약 $0.10~$0.30)", "AI 가 쓴 초안 저장"])      # 모델은 두 번만 물음: 도구 고르기와 마지막 답
        self.assertEqual((r["asked"], r["left"], r["changes"], r["next"], r["made"]), (2, 0, ["ECU ALM P: 4건 초안을 만듦"], False, 1))
        r = self.o["roll_not_saved"]                                                                      # 분석만 하고 저장하지 않은 것을 만들었다고 하지 못함
        self.assertEqual((len(r["cards"]), r["changes"], r["made"]), (2, [], 0))
        self.assertTrue(r["text"].startswith("확인: 이번 요청에서 실제로 만들어지거나 바뀐 것은 없습니다."))
        r = self.o["roll_cost_refused"]
        self.assertEqual((len(r["cards"]), r["changes"], r["text"]), (1, [], "하지 않았습니다."))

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
        self.assertEqual(o["run_events"], ["alm.delete_all:refused", "alm.status:running", "alm.status:done",
                                           "aic.open:running", "aic.open:waiting", "aic.open:refused", "undefined:undefined",      # 거절 → 끊김(halt)
                                           "final:현재 프로젝트는 **DADU** 입니다."])
        self.assertEqual(o["run_feedback"], ["[쓰는 법: a", "지금 프로젝트 ", "[형식 오류] ", "[도구 오류] ", "[도구 결과] ", "[거절] 사용자"])   # 맨 앞: 요청에 나온 툴(AllInOneCode)의 도구 설명
        self.assertFalse(o["run_no_summary_to_model"])

    def test_every_tool_can_be_read_shown_and_told(self):
        o = self.o
        self.assertEqual([a[0] for a in o["agents"]], ["desktop", "alm", "aod", "aic", "diag", "dfmea", "safety", "utit", "tas", "gitstudio", "meet", "voice"])
        for name, read, view, act in o["agents"][1:7]:
            self.assertTrue(read and view and act, name)
        for name, read, view, act in o["agents"][7:]:                          # the apps asked through their servers: read at least (the window is opened by desktop.open)
            self.assertTrue(read, name)
        self.assertEqual(o["described"], [])                                    # 도구마다 사람이 읽는 말이 있음
        self.assertEqual(o["check_kinds"], [0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 1])
        preview = HTML[HTML.index("const ASST_PREVIEW = {"):HTML.index("// ECU ALM 에이전트에게 맡기고")]
        execs = HTML[HTML.index("const ASST_EXEC = {"):HTML.index("const ASST_PREVIEW = {")]
        for t in o["changes"]:
            self.assertIn(f'"{t}": async', preview, t)                          # 바꾸는 일은 모두 승인 카드에 보일 내용을 먼저 계산함
            self.assertIn(f'"{t}": async', execs, t)

    def test_a_thin_step_is_not_called_done(self):
        for word in ("단계에 thin 이 있으면", "'AI 로 다시 쓰기'로 합니다", "alm.roll 은 이 일을 하지 않습니다", "p.divide && p.divide.on", "thin: condThin(x)"):
            self.assertIn(word, HTML)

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

    def test_worked_out_values_are_checked_not_flagged(self):
        self.assertEqual({k: v for k, v in self.o["calc_yes"].items() if v}, {})
        self.assertEqual([k for k, v in self.o["calc_no"].items() if not v], [])                  # 지어낸 값 · 틀린 셈 · 근거 없는 수로 만든 식
        self.assertEqual(self.o["calc_shown"], ["800 ms + 100 ms = 900 ms"])                      # 답에 이미 적힌 식은 되풀이하지 않음
        good, made, cut = self.o["recheck"]
        self.assertEqual(good, {"text": "800 ms 입니다", "unsure": [], "calc": ["8회 × 100 ms = 800 ms"], "asked": 1, "left": 0, "says": 1})
        self.assertEqual((made["unsure"], made["asked"], made["left"]), (["437 ms"], 1, 0))       # 그래도 남으면 화면이 알림
        self.assertEqual((cut["text"], cut["unsure"], cut["says"]), ("437 ms 입니다", ["437 ms"], 1))

    def test_answers_are_short_and_warnings_stay_in_sight(self):
        f = self.o["fold"]
        self.assertEqual(f["short"], {"text": "네.\n두 줄"})
        self.assertIn("보내지 않았습니다", f["more"]["text"]); self.assertNotIn("쓰기 실패", f["more"]["text"]); self.assertIn("쓰기 실패", f["more"]["more"])
        self.assertIn("[TBD]", f["long"]["text"]); self.assertIn("더 볼 것", f["long"]["more"]); self.assertNotIn("까닭", f["long"]["text"])
        self.assertIsNone(f.get("asked"))                                                         # 표를 달라고 했으면 접지 않음
        self.assertEqual(self.o["parse_more"], {"final": "답", "more": "자세히", "calc": ["1 + 1 = 2"]})
        self.assertTrue(self.o["md_date"].startswith("<p>12. 16. 에 보낸 것</p><ol"))

    def test_only_files_that_can_be_made(self):
        self.assertEqual(self.o["file"], [0, 1, 1, 1, 0])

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

    def test_many_changes_on_one_card(self):
        o = self.o
        a = o["batch_all"]
        self.assertEqual((a["cards"], a["ran"], a["changes"]), ([["DFMEA-1", "DFMEA-2"]], ["dfmea.update DFMEA-1 DFMEA-1", "dfmea.update DFMEA-2 DFMEA-2"], 2))     # 카드 하나, 항목마다 자기 리비전으로
        self.assertEqual(a["log"], [["DFMEA-1", "approved", "done", True], ["DFMEA-2", "approved", "done", True]])
        b = o["batch_some"]                                                                                          # 하나를 빼도 나머지와 뒤 단계는 계속
        self.assertEqual((b["ran"], b["halt"], b["final"]), (["dfmea.update DFMEA-2 DFMEA-2", "diag.to_alm P1"], 0, "끝"))
        self.assertEqual([x[1] for x in b["log"]], ["skipped", "approved", "approved"])
        self.assertTrue(any("앞에서 뺀 단계: DFMEA-1" in x for x in b["lines"][1]))                                    # 뒤 카드에 무엇을 뺐는지 보임
        c = o["batch_none"]
        self.assertEqual((c["ran"], c["halt"], {x[1] for x in c["log"]}), ([], 1, {"refused"}))
        d = o["batch_fail"]                                                                                          # 하나가 실패하면 뒤 항목은 실행하지 않음
        self.assertEqual((d["ran"], [x[1:3] for x in d["log"]], d["halt"]), (["dfmea.update DFMEA-1 DFMEA-1"], [["approved", "error"], ["approved", "notrun"]], 1))
        e = o["batch_bad"]
        self.assertEqual((e["ran"], e["cards"]), ([], []))
        for t in ("2번째: 1번째와 같은", "3번째: DFMEA-9", "4번째: diag.to_alm 은 묶을 수 없", "5번째: o = 7"):
            self.assertIn(t, e["why"])

    def test_leaving_one_step_out(self):
        o = self.o
        a = o["skip"]
        self.assertEqual((a["ran"], a["halt"], a["log"][0][1]), (["diag.to_alm P1"], 0, "skipped"))
        b = o["skip_again"]                                                                                          # 뺀 것을 다시 시키면 막음
        self.assertEqual(b["ran"], ["dfmea.update DFMEA-1 DFMEA-1"])
        self.assertIn("빼기로 한 단계", b["why"])
        self.assertEqual(b["known"], [False])                                                                        # 뺀 항목은 근거로 남지 않음

    def test_going_on_after_a_stop(self):
        o = self.o
        self.assertEqual(o["resume_refused"]["left"], ["2. DFMEA-2 고치기", "3. P1 에 보내기"])                         # 거절한 것은 빼고 남은 것만
        self.assertEqual(o["resume_failed"]["left"], ["1. DFMEA-1 고치기", "2. DFMEA-2 고치기", "3. P1 에 보내기"])
        self.assertIsNone(o["resume_none"])
        self.assertIn("남은 할 일: 2. 보내기", o["resume_note"])
        self.assertEqual(o["resume_values"], {"ran": [], "cards": 0})
        s = o["stop_now"]
        self.assertTrue(s["ms"])
        self.assertEqual((s["first"], s["read"], s["change"], s["done"], s["resume"]), (["final"], ["running", "refused", "final"], ["running", "waiting", "done"], 1, ["1. 고치기", "2. 보내기"]))

    def test_the_tools_own_agents_know_the_conversation(self):
        t = self.o["talk"]
        self.assertEqual([x[0] for x in t], ["user", "assistant", "user", "assistant", "user"])
        self.assertIn("SYS2-0001 봐줘", t[0][1])
        self.assertIn('근거가 "부족"합니다', t[1][1])
        self.assertEqual((t[2][1], t[4][1]), ("그럼 그 항목 고쳐줘", "SYS2-0001 의 근거를 채워줘"))
        self.assertNotIn("DFMEA 내용", json.dumps(t, ensure_ascii=False))                                             # 다른 툴에서 읽은 것은 넘기지 않음
        self.assertEqual(self.o["talk_first"], [{"role": "user", "content": "SYS2-0001 봐줘"}])
        self.assertEqual(self.o["talk_empty"], [{"role": "user", "content": "x"}])

    def test_design_ai_changes_only_what_was_approved(self):
        o = self.o
        a = o["design_ok"]
        self.assertEqual((a["answer"], a["reads"]), ("달았습니다", ["pins U3", "erc"]))
        self.assertEqual(a["groups"], [[["add C 100nF --near U3", [["100nF", "설계 AI 가 정한 값 (확인하세요)"]]], ["add C 10nF --near U3", [["10nF", "사용자 말"]]]]])
        self.assertEqual((o["design_refused"]["refused"], o["design_refused"]["did"], o["design_after_refused"]), ("승인하지 않음", ["refused"], 1))
        b = o["design_bad"]
        self.assertEqual([g[0][0] for g in b["groups"]], ["bind HWE2-0001 U3"])
        for i, t in enumerate(("ASIL D 는 사용자가 말한 등급이 아닙니다", "HWE2-9999 는", "unknown command: zzz")):
            self.assertIn(t, b["seen"][i + 1])
        self.assertEqual(o["design_error"], 0)                                                                       # 실패하면 뒤 명령은 실행하지 않음
        self.assertIn("명령 한도 2개", o["design_limit"])

    def test_answers_are_drawn_safely(self):
        m = self.o["md"]
        self.assertIn("<table>", m["table"]); self.assertIn('data-item="SWE3-0001" data-to="alm"', m["table"]); self.assertIn('<td class="r">&lt;b&gt;5&lt;/b&gt;</td>', m["table"]); self.assertIn("<td>a|b</td>", m["table"])
        self.assertEqual(m["list"], '<ul><li><b>가</b>: <code>x</code><br>이어짐</li><li>나</li></ul><ol start="2"><li>둘</li><li>셋</li></ol>')
        self.assertEqual(m["code"], "<pre>&lt;x&gt; SWE3-0001</pre>")
        self.assertNotIn("<img", m["evil"]); self.assertNotIn('"onclick', m["evil"])
        self.assertEqual((m["plain"], m["pipe"]), ("<p>한 줄<br>둘째 줄</p>", "<p>a | b 는 둘 중 하나</p>"))
        self.assertEqual([m["links"].count(f'data-to="{t}"') for t in ("diag", "dfmea", "alm")], [1, 1, 1]); self.assertIn('data-item="DFMEA-OPU-014"', m["links"])
        self.assertEqual(m["diag"], ["vbat.uv", "cur.oc", "ntc.open"])     # 예전 이름(진단 임계 창)의 출처도, 새 이름도, 에이전트로도

    def test_long_runs_fit_the_llm(self):
        w = self.o["wire"]
        self.assertEqual([x[0] for x in w], [False] * 7 + [True] * 14)                 # 앞의 6개만 줄임: 마지막 12~17개는 줄이지 않음 (한 번에 읽을 수 있는 수가 12)
        # 줄이는 경계는 6개씩 옮김: 그 사이에는 앞에 보낸 글이 그대로라 LLM 서버의 캐시를 씀
        self.assertEqual(self.o["wire_stable"], [True, False, True, True, False, True])
        self.assertEqual(self.o["wire_group"], [["user", 1], ["assistant", 1], ["user", 3]])        # 한 번에 읽은 결과는 한 말로
        self.assertEqual({x[1] for x in w}, {"role,content"})
        self.assertGreaterEqual(launcher.MAX_CHAT_TURNS, 30 + 2 * 24 + 1)

    def test_what_was_read_before_is_not_forgotten(self):
        v = self.o["vouch"]
        self.assertEqual(sorted(v["ok"]), sorted(["DFMEA-7", "R45", "temp.hot", "6.14 mm"]))        # 근거가 없던 SWE1-404 · 9 mm 는 남기지 않음
        self.assertEqual((v["seen"], v["stray"]), ([True, True, True, False], ["SWE1-404", "9 mm"]))
        self.assertEqual(v["value"], 1)                                                              # 답에 적었던 값이라도 바꾸는 값의 근거는 되지 않음

    def test_small_slips_do_not_stop_the_work(self):
        o = self.o
        self.assertEqual(o["tidy"], [500, "auto", "500 ms", {"s": 7, "fm": "12"}, []])                # 단위가 붙은 글은 숫자로 바꾸지 않음
        self.assertEqual((o["part"][0], o["part"][1], o["part"][2]), ([], 1, []))                     # "R12.1" 로 본 R12 는 본 것, R1 은 아님
        self.assertEqual(o["worked"], [[], [], ["0.7 ms"], ["800 ms"], ["0.3 ms", "1.8 ms"], [], ["807 ms"], []])         # 식이 있고 셈이 맞을 때만
        self.assertEqual(o["find_part"], [])
        p = o["part_calc"]                                                                            # "2배로": 지금 값을 읽어 셈이 맞을 때만
        self.assertIn("10000 × 2 = 20000", p[0]); self.assertIn("0.001 × 1.1 = 0.0011", p[2]); self.assertIn("× 0.5", p[6]); self.assertIn("확인하세요", p[7]); self.assertEqual(p[8], "그대로")
        self.assertIn("AI 비서가 물었고", p[9]); self.assertEqual(p[10], 1)                              # 비서가 답에 적었다고 사용자가 정한 값이 되지는 않음
        self.assertEqual((p[1], p[3], p[4], p[5]), ("막음", "막음", "막음", "그대로"))
        self.assertEqual(o["soft"], {"chained": [], "ap": []})
        self.assertIn("자동 계산된 지금 값에서 계산: 104.3 − 5 = 99.3 °C", o["auto_now"][0][1])
        self.assertTrue(o["auto_now"][1])

    def test_reads_go_together(self):
        r = self.o["reads"]
        self.assertEqual((r["ran"], r["cards"], r["src"]), (["dfmea.row DFMEA-1", "dfmea.row DFMEA-2"], 0, ["출처 DFMEA-1", "출처 DFMEA-2"]))
        self.assertIn("DFMEA-9 는 사용자 말이나 도구 결과에 없는 ID", r["why"])
        self.assertEqual((r["mixed"], r["fail"]), ([], ["dfmea.row DFMEA-1", "dfmea.row DFMEA-2"]))
        self.assertEqual(self.o["told"], {"plan": ["done", "told"], "resume": None, "ok": ["DFMEA-1"]})
        self.assertEqual(self.o["open_owner"], {"ran": ["SYSAD-9", "SYSAD-1"], "halt": 0})
        self.assertEqual(self.o["batch_lines"], [["대상: 같은 곳"]])

    def test_stop_limit_and_errors(self):
        o = self.o
        self.assertEqual(o["stopped"], ["final"])
        self.assertIn("3단계를 다 써서", o["limit"])
        self.assertTrue(o["tool_error"].startswith("[도구 오류] ECU-ALM 이 꺼져"))
        self.assertEqual(o["images_to_model"], [[1]])
        self.assertEqual([m["role"] for m in o["trim"]], ["user", "assistant"])

    def test_opening_a_window_needs_no_ai(self):
        y = self.o["open_yes"]
        self.assertEqual(y.pop("ECU ALM이랑 AllInOneDesign 같이 열어줘"), "alm,aod")
        self.assertEqual(y.pop("ECU ALM, 진단 임계, SW DFMEA 모두 열어 줄 수 있어?"), "alm,diag,dfmea")
        self.assertEqual(y.pop("ALM 과 ECU ALM 열어줘"), "alm")
        self.assertEqual(y.pop("총괄 말고 ASPICE 총괄 열어줘"), "")        # 뜻을 다 알아듣지 못한 말은 열지 않음
        self.assertEqual(list(y.values()), ["alm", "alm", "alm", "alm", "diag", "diag", "diag", "aic", "dfmea", "sheet", "dfmea", "aic"])    # 예전 이름(진단 임계)으로 불러도 DiagStudio 를 엶
        self.assertEqual(self.o["open_no"], [])            # 닫기 · 다시 실행 · 바꾸기가 섞인 말은 AI 가 있어야 함
        self.assertEqual((self.o["open_hidden"], self.o["open_none"]), ([], []))
        # AI 없이 부르는 것은 창 열기 하나뿐
        a = HTML.index("const openOnly = "); body = HTML[a:HTML.index("return true;", a)]
        self.assertEqual(body.count("ASST_EXEC["), 1)
        self.assertIn('ASST_EXEC["desktop.open"]({ app })', body)
        for word in ("Bridge.", "fetch(", "asstJSON", "approved"):
            self.assertNotIn(word, body)

    def test_not_connected_leads_to_the_settings(self):
        self.assertIn("data-aiset>AI 연결 열기</button>", HTML)
        self.assertIn('closest("[data-aiset]")) openAiSetup()', HTML)
        self.assertIn('had ? WM.focus(had.pid) : WM.open("aiset")', HTML)
        self.assertIn('aiset:    { name: "AI 연결"', HTML)
        self.assertNotIn("설정한 뒤 다시 열어 주세요", HTML)

    def test_page_wiring(self):
        self.assertIn("assistant: { name: \"AI 비서\"", HTML)
        self.assertIn('"/alm/agent/start" + q', HTML)
        self.assertIn('"/alm/agent/decide" + q, { job: jid, approve: ok === true }', HTML)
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
        if self.path.startswith("/api/auth/state"):
            who = {"ecualm_sid=ok": "jw", "ecualm_sid=two": "other"}.get(self.headers.get("Cookie", ""))
            return self._reply(200, {"enabled": True, "user": {"username": who, "name": who} if who else None})
        if "ecualm_sid=ok" not in self.headers.get("Cookie", ""):
            return self._reply(401, {"error": "login"})
        if self.path.startswith("/api/agent/job/"):
            return self._reply(200, {"id": self.path.rsplit("/", 1)[-1], "state": "waiting", "steps": [],
                                     "pending": {"step": 0, "tool": "edit_item", "what": "SYS2-1 수정"}})
        if self.path.startswith("/api/rollout"):
            return self._reply(200, {"done": 1, "total": 14} if self.path == "/api/rollout" else {"rows": []})
        if self.path == "/api/helpers":
            return self._reply(200, {"steps": [{"id": "S0", "group": "spec", "name": "문서 받기", "aspice": "SYS.1", "product": "목록", "way": [], "helpers": [{"kind": "intake", "name": "읽기", "state": "have", "where": "importer"}]}],
                                     "groups": {"spec": "요구 · 설계"}, "tools": [], "project": True})
        return self._reply(404, {"error": "nf"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        FakeAlm.seen.append(("POST", self.path, dict(self.headers), body))
        if "ecualm_sid=ok" not in self.headers.get("Cookie", "") or self.headers.get("X-ECUALM") != "1":
            return self._reply(401, {"error": "login"})
        if self.path == "/api/agent/start":
            return self._reply(200, {"job": "abc123def456"})
        if self.path in ("/api/rollout/plan", "/api/rollout/run", "/api/rollout/changes/apply"):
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
        self.assertEqual(body, {"messages": [{"role": "user", "content": "SYS2-1 고쳐줘"}], "context": {"stage": "SYS2"}, "confirm_all": True, "remote": True})
        self.assertEqual(headers.get("X-Project"), "DADU")
        self.assertEqual(headers.get("Cookie"), "ecualm_sid=ok")

    def test_the_roll_out_goes_through_checked_paths(self):
        code, j = self.req("GET", "/alm/rollout?project=DADU")
        self.assertEqual((code, j["done"]), (200, 1))
        code, j = self.req("GET", "/alm/helpers?project=DADU")                       # 총괄의 ASPICE 전체 흐름: ECU ALM 의 조력자 지도, 추려서
        self.assertEqual((code, FakeAlm.seen[-1][1], FakeAlm.seen[-1][2].get("X-Project"), j["steps"][0]["helpers"]),
                         (200, "/api/helpers", "DADU", [{"kind": "intake", "name": "읽기", "state": "have", "tool": "", "dir": "", "how": "", "takes": "", "gives": "", "note": ""}]))
        self.req("GET", "/alm/rollout/changes?from=SYS1&to=SYS2&project=DADU")
        self.assertEqual(FakeAlm.seen[-1][1], "/api/rollout/changes?from=SYS1&to=SYS2")
        self.assertEqual(self.req("GET", "/alm/rollout/changes?from=SYS1%26x&to=SYS2")[0], 400)
        self.assertEqual(self.req("GET", "/alm/rollout/job/zz")[0], 400)
        self.assertEqual(self.req("GET", "/alm/rollout/job/abc123")[0], 200)
        code, j = self.req("POST", "/alm/rollout/plan?project=DADU", self.WD, {"from": "SYS1", "to": "SYS2", "only": "weird", "ids": ["x"]})
        self.assertEqual((code, FakeAlm.seen[-1][1], FakeAlm.seen[-1][3]), (200, "/api/rollout/plan", {"from": "SYS1", "to": "SYS2", "only": "all"}))
        for sent, kept in (({"ai": True, "limit_usd": 3.1}, {"ai": True, "limit_usd": 3.1}), ({"ai": False, "limit_usd": 3}, {"ai": False}), ({"ai": "yes", "limit_usd": 3}, {}), ({"ai": True, "limit_usd": -1}, {"ai": True})):
            self.req("POST", "/alm/rollout/plan", self.WD, {"from": "SYS2", "to": "SWE1", **sent})
            self.assertEqual(FakeAlm.seen[-1][3], {"from": "SYS2", "to": "SWE1", "only": "all", **kept})      # AI 는 true 라고 적힌 것만
        self.assertIn(self.req("POST", "/alm/rollout/stop", self.WD, {"job": "../x"})[0], (400,))
        self.assertEqual(self.req("POST", "/alm/rollout/run", self.WD, {"plan": "abc123def456"})[0], 200)
        self.assertEqual(FakeAlm.seen[-1][3], {"plan": "abc123def456"})
        pick = {"id": "SYS2-1", "up": "CRS-1", "version": 1, "up_version": 2, "choice": "apply", "text": "몰래"}
        self.assertEqual(self.req("POST", "/alm/rollout/revise", self.WD, {"from": "SYS1", "to": "SYS2", "picks": [pick]})[0], 200)
        self.assertEqual((FakeAlm.seen[-1][1], FakeAlm.seen[-1][3]["picks"]), ("/api/rollout/changes/apply", [{k: pick[k] for k in ("id", "up", "version", "up_version", "choice")}]))
        n = len(FakeAlm.seen)
        for path, body in (("plan", {"from": "SYS1", "to": "../x"}), ("run", {"plan": "../x"}), ("revise", {"from": "SYS1", "to": "SYS2", "picks": []}),
                           ("revise", {"from": "SYS1", "to": "SYS2", "picks": [{**pick, "choice": "delete"}]}), ("gate", {"mode": "off"})):      # 삭제와 설정은 비서로 하지 않음
            self.assertIn(self.req("POST", "/alm/rollout/" + path, self.WD, body)[0], (400, 404), path)
        for h in ({"Content-Type": "application/json"}, {**self.WD, "Origin": "http://evil.example"}):
            self.assertEqual(self.req("POST", "/alm/rollout/run", h, {"plan": "abc123def456"})[0], 403)
        for m, path in (("GET", "/aic/alm/rollout"), ("POST", "/aic/alm/rollout/run")):
            self.assertEqual(self.req(m, path, self.WD if m == "POST" else {}, {"plan": "abc123def456"} if m == "POST" else None)[0], 404)
        self.assertEqual(len(FakeAlm.seen), n)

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

    def test_change_log(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(launcher, "ASST_LOG", Path(t) / "assistant-log.jsonl"):
            url, get = "/api/assistant/log", lambda **h: self.req("GET", "/api/assistant/log", {**self.WD, **h})[1]
            self.assertEqual(get()["entries"], [])
            one = {"id": "c1abc", "tool": "diag.edit", "what": "한계 24 → 25", "decision": "approved", "state": "done", "undo": {"tool": "diag.restore", "args": {"n": 1}},
                   "user": "someone", "at": "1999", "evil": "x"}
            self.assertTrue(self.req("POST", url, self.WD, one)[1]["ok"])
            self.req("POST", url, self.WD, {"id": "c2abc", "what": "둘", "decision": "refused"})
            self.req("POST", url, self.WD, {"id": "c1abc", "undone": True})                       # 덧붙인 줄이 앞줄에 더해짐
            self.req("POST", url, {**self.WD, "Cookie": "ecualm_sid=two"}, {"id": "c3abc", "what": "남의 것"})
            j = get()
            self.assertEqual([(e["id"], e.get("undone")) for e in j["entries"]], [("c2abc", None), ("c1abc", True)])      # 새것부터, 자기 것만
            e = j["entries"][1]
            self.assertEqual((e["user"], e["what"], e["undo"]["args"]), ("jw", "한계 24 → 25", {"n": 1}))              # 사람과 시각은 런처가 적음
            self.assertNotEqual(e["at"], "1999")
            self.assertNotIn("evil", e)
            self.assertEqual([x["id"] for x in get(Cookie="ecualm_sid=two")["entries"]], ["c3abc"])
            self.assertFalse(self.req("POST", url, self.WD, {"id": "../x"})[1]["ok"])
            self.req("POST", url, self.WD, {"id": "cbig1", "what": "x" * 5000, "undo": {"v": "y" * 40000}})
            self.assertNotIn("undo", get()["entries"][0])
            self.assertLess(max(len(x) for x in launcher.ASST_LOG.read_bytes().splitlines()), launcher.ASST_LOG_MAX)
            with launcher.ASST_LOG.open("a", encoding="utf-8") as f:
                f.write("깨진 줄\n[1]\n")
            self.assertEqual(len(get()["entries"]), 3)
        self.assertEqual(self.req("GET", "/api/assistant/log", {**self.WD, "Cookie": ""})[0], 401)
        self.assertEqual(self.req("GET", "/api/assistant/log")[0], 403)                          # 화면의 머리글 없이는 읽지 못함
        self.assertEqual(self.req("POST", "/api/assistant/log", {"Content-Type": "application/json"}, {"id": "c9abc"})[0], 403)

    def test_settings_and_logs_are_never_served(self):
        for path in ("/launcher.json", "/launcher%2Ejson", "/LAUNCHER.JSON", "/assistant-log.jsonl", "/assistant%2Dlog.jsonl", "/assistant-log%2Ejsonl", "/launcher.py", "/%2egitignore"):
            self.assertEqual(self.req("GET", path)[0], 403, path)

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

    def test_a_busy_server_and_a_cut_answer_are_told(self):
        settings = {"provider": "anthropic", "base_url": "http://llm", "model": "m", "api_key": "k", "key_source": "file"}
        def fail(code, headers):
            def f(req, timeout=0):
                raise launcher.urllib.error.HTTPError(req.full_url, code, "x", headers, io.BytesIO(b"slow down"))
            with mock.patch.object(launcher, "llm_settings", return_value=settings), mock.patch.object(launcher.urllib.request, "urlopen", f):
                return launcher.llm_chat({"prompt": "a"})
        busy = fail(429, {"Retry-After": "7"})
        self.assertEqual((busy["ok"], busy["busy"], busy["retry_after"], busy["status"]), (False, True, 7, 429))
        self.assertEqual((fail(529, {})["busy"], fail(529, {})["retry_after"], fail(401, {})["busy"]), (True, None, False))
        self.assertEqual([launcher.llm_error_text(x) for x in ('{"error": {"message": "model  not found", "type": "x"}}', '{"error": "no key"}', '{"detail": "꺼짐"}', "<html><style>a{}</style><b>502</b> Bad Gateway</html>", "[1]")],
                         ["model not found", "no key", "꺼짐", "502 Bad Gateway", "[1]"])
        self.assertIsNone(launcher.retry_after("Wed, 21 Oct 2026 07:28:00 GMT"))
        for provider, body in (("anthropic", {"stop_reason": "max_tokens", "content": [{"type": "text", "text": "{"}]}), ("openai", {"choices": [{"finish_reason": "length", "message": {"content": "{"}}]})):
            with mock.patch.object(launcher, "llm_settings", return_value={**settings, "provider": provider}), mock.patch.object(launcher.urllib.request, "urlopen", lambda req, timeout=0: contextlib.closing(io.BytesIO(json.dumps(body).encode()))):
                self.assertTrue(launcher.llm_chat({"prompt": "a"})["cut"])
        self.assertFalse(self._call("openai", {"prompt": "a"})[0]["cut"])

    @unittest.skipUnless(shutil.which("node"), "Node.js 가 없음")
    def test_connecting_is_told_to_open_windows(self):
        a = HTML.index("const LLM = {")
        js = "const IS_LOCAL = true; globalThis.window = {};\n" + HTML[a:HTML.index("\n};", a) + 3] + r"""
let cfg = { configured: false, provider: "anthropic" }; globalThis.fetch = async () => { await 0; return { ok: true, json: async () => cfg }; };
(async () => { const seen = []; LLM.watch.add(() => seen.push([LLM.mode, LLM.ready, LLM.label]));
  await LLM.detect(); cfg = { configured: true, model: "m1" }; await LLM.detect();
  const p = LLM.detect(), during = LLM.ready; await p;
  globalThis.fetch = async () => { throw new Error("x"); }; await LLM.detect();
  console.log(JSON.stringify({ seen, during, cfg: LLM.cfg })); })();
"""
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        o = json.loads(r.stdout)
        self.assertEqual(o["seen"], [["setup", False, ""], ["launcher", True, "m1"], ["launcher", True, "m1"], ["none", False, ""]])
        self.assertTrue(o["during"])                       # 다시 알아보는 동안에도 연결된 상태로 보임
        self.assertIsNone(o["cfg"])

    def test_the_page_waits_and_asks_again(self):
        a = HTML.index("const LLM = {")
        js = "const IS_LOCAL = true;\n" + HTML[a:HTML.index("\n};", a) + 3] + r"""
LLM.mode = "launcher"; LLM.BUSY_WAIT = [0.01, 0.01, 0.01];
const real = setTimeout; globalThis.setTimeout = (f, ms) => real(f, Math.min(ms, 5));
const go = async (answers, opt) => { const sent = [], waits = []; globalThis.fetch = async (u, o) => { sent.push(JSON.parse(o.body).max_tokens); o.signal?.throwIfAborted(); const a = answers.shift(); return { json: async () => a }; };
  try { return { text: await LLM.chat("s", [{ role: "user", content: "a" }], 2000, { onWait: w => waits.push(w && w.n), ...opt }), sent, waits }; } catch (e) { return { error: e.message, name: e.name, sent, waits }; } };
const busy = { ok: false, busy: true, error: "LLM 서버 오류 529" }, ok = { ok: true, text: "t" }, cut = { ok: true, text: "{", cut: true };
(async () => { const c = new AbortController(); c.abort();
  console.log(JSON.stringify([await go([busy, busy, ok]), await go([busy, busy, busy, busy]), await go([{ ok: false, error: "키 없음" }]), await go([cut, ok]), await go([cut, cut]), await go([ok], { signal: c.signal }), await go([{ ...busy, retry_after: 90 }])])); })();
"""
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        again, never, bad, cut, long, stopped, far = json.loads(r.stdout)
        self.assertEqual((again["text"], len(again["sent"]), again["waits"]), ("t", 3, [1, None, 2, None]))
        self.assertEqual(len(never["sent"]), 4)
        self.assertIn("3번 다시 보냈지만", never["error"])
        self.assertEqual((bad["error"], len(bad["sent"])), ("키 없음", 1))
        self.assertEqual((cut["text"], cut["sent"]), ("t", [2000, 8000]))                       # 잘리면 길이를 늘려 한 번 더
        self.assertIn("너무 길어", long["error"])
        self.assertEqual((stopped["name"], len(far["sent"])), ("AbortError", 1))
        self.assertIn("90초 뒤에", far["error"])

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
