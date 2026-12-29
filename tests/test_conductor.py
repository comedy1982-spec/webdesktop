"""총괄(AI 비서가 여섯 툴을 움직이는 모습)과 AI 연결 창 테스트.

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
const names = { aod: "AllInOneDesign", diag: "DiagStudio", alm: "ECU ALM", aic: "AllInOneCode", dfmea: "SW DFMEA", safety: "안전 분석" }, out = {};
const see = (evs, open) => condView(evs.reduce(condReduce, condStart("요청")), names, open);
const pick = v => ({ cards: v.cards.map(c => [c.n, c.k, c.sub]), st: v.stations.map(x => x[2]), flows: v.flows, tone: v.tone, status: v.status, alm: v.tools.alm.line, diag: v.tools.diag.line, now: Object.entries(v.tools).filter(([, t]) => t.now).map(([k]) => k), nums: Object.fromEntries(Object.entries(v.tools).map(([k, t]) => [k, t.nums.map(m => m.n)])) });
const plan = (...st) => ({ type: "plan", items: ["회로 읽기", "값 고치기", "보내기"].map((text, i) => ({ text, state: st[i] || "pending" })) });
const step = (n, tool, agent, what, state, summary) => ({ type: "step", n, tool, agent, what, state, summary });
out.idle = pick(condView(null, names, { alm: true }));
{ const st = (doing, from, to) => condRoll({ project: "DADU", done: 2, total: 14, next: { do: doing, from, to, say: "…", why: "" }, steps: [{ name: "SYS.1 → SYS.2", state: "done", done: 4, sources: 4 }, { name: "SYS.2 → SWE.1", state: "todo", done: 1, sources: 4, todo: 3 }, { name: "x", state: "new" }] });
  out.roll = st("derive", "SYS2", "SWE1"); out.roll_other = [st("recheck", "SYS1", "SYS2").ask, st("approve", "SYS2", "SWE1").ask, st("reply", "SYS1", "SYS2").ask, condRoll(null), condRoll({ error: "x" })];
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
out.agents = [COND_TOOLS.map(t => t.id).sort(), ASST_AGENTS.filter(x => x.id !== "desktop" && !x.aside).map(x => x.id).sort()];        // aside: 서버에 바로 묻는 앱은 그림의 여섯 툴에 들지 않음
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
        self.assertIn("남음 3", r["dots"][1]["tip"])
        self.assertEqual(self.o["roll_other"], ["SYS.1 → SYS.2 에서 바뀐 상위 내용을 반영해줘", "", "", None, None]); self.assertEqual(self.o["roll_person"], "")      # 고객 회신 · 승인은 사람이 하는 일이라 맡기지 않음
        body = between("function condRollMount(roll)", "function mountConductor(root")
        for word in ("/alm/rollout/", "approve", "fetch("):                            # 읽고 비서에게 말만 넘김: 여기서 만들거나 승인하지 않음
            self.assertNotIn(word, body)
        self.assertIn("ASST_ASK.get(w.pid)(text)", body)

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
