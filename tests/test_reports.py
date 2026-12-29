"""AI 비서의 문제 · 개선 접수와 [문제 접수함].

- 핵심부(index.html 의 ASSISTANT-CORE): 흔적 · 잘못된 것 찾기 · 접수 묶음 · 비밀 가리기 · Markdown 글 · "접수해줘" 알아듣기를 Node 로 확인
- 런처(/api/assistant/report*): 접수 · 목록 · 상세 · 상태와 답 · 지우기 · 지금 로그. 자기 것만 보이고 관리자만 모두 보는지, 비밀이 가려지는지
- 화면(Playwright 가 있을 때): 실패 → 접수 권유 → 접수 → 접수함에서 사용자와 관리자가 보는 것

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

try:
    from playwright.sync_api import sync_playwright
except ImportError:                                                   # pragma: no cover
    sync_playwright = None

HTML = (ROOT / "index.html").read_text(encoding="utf-8")


def core_js() -> str:
    return HTML[HTML.index("/* ASSISTANT-CORE-BEGIN"):HTML.index("/* ASSISTANT-CORE-END */")]


NODE_CASES = r"""
const out = {};
const names = { diag: "DiagStudio", alm: "ECU ALM" };
const clock = () => { let t = 0; return () => (t += 1000); };
// 한 요청: 계획 → 읽기 실패 → 승인 → 비서가 스스로 멈춤
const tr = asstTrace(50, clock());
tr.ask("진단 값 고쳐줘 api_key=abcd1234", 2);
tr.event({ type: "plan", items: [{ text: "읽기", state: "running" }, { text: "고치기", state: "pending" }] });
tr.event({ type: "plan", items: [{ text: "읽기", state: "running" }, { text: "고치기", state: "pending" }] });       // 바뀐 것이 없으면 적지 않음
tr.event({ type: "step", n: 1, tool: "diag.state", agent: "diag", what: "진단 목록 읽기", state: "running" });
tr.event({ type: "step", n: 1, tool: "diag.state", agent: "diag", what: "진단 목록 읽기", state: "error", summary: "DiagStudio 창이 답하지 않습니다 token: abcdefgh" });
tr.event({ type: "plan", items: [{ text: "읽기", state: "error", why: "창이 답하지 않음" }, { text: "고치기", state: "skipped", why: "1번에서 멈춰서" }] });
tr.add("card", { what: "한계 24 → 25", answer: "승인" });
tr.note("llm", "서버가 바빠 3초 뒤 다시 보냄 (1/3)");
tr.event({ type: "halt", text: "여기서 멈췄습니다 — 진단 목록 읽기: 창이 답하지 않음" });
tr.event({ type: "final", text: "중간에 멈췄습니다.", halt: "진단 목록 읽기: 창이 답하지 않음", missed: [{ n: 2, text: "고치기", why: "1번에서 멈춰서", state: "skipped" }], unsure: ["SWE3-9"], changes: [] });
tr.event(null); tr.event({ type: "wait" });
out.trace = tr.rows.map(r => asstTraceLine(r, names));
out.times = tr.rows.map(r => r.t);
out.troubles = asstTroubles(tr.rows);

// 거절 · 중지는 문제가 아님. 비서가 스스로 멈춘 것과 화면의 오류는 문제
const calm = asstTrace(50, clock());
calm.ask("값 고쳐줘");
calm.event({ type: "step", n: 1, tool: "diag.edit", agent: "diag", what: "값 고치기", state: "refused", summary: "실행하지 않음" });
calm.event({ type: "halt", text: "여기서 멈췄습니다 — 값 고치기: 승인하지 않음" });
calm.event({ type: "final", text: "중지했습니다. 여기까지 한 일은 위에 있습니다.", halt: "값 고치기: 승인하지 않음", missed: [{ n: 1, text: "값 고치기", why: "승인하지 않음", state: "refused" }] });
out.calm = asstTroubles(calm.rows);
calm.ask("다시");
calm.event({ type: "final", text: "같은 단계가 거듭 막혀 멈췄습니다. 필요한 ID 나 값을 알려 주시면 이어서 하겠습니다." });
calm.note("error", "요청을 끝내지 못했습니다: 런처에 연결할 수 없습니다");
calm.note("error", "요청을 끝내지 못했습니다: 런처에 연결할 수 없습니다");
out.stuck = asstTroubles(calm.rows);
out.stuck_re = [["AI 의 답을 읽지 못해 멈췄습니다. 다시 요청해 주세요.", "같은 단계가 거듭 막혀 멈췄습니다. 필요한", "앞에서 실패한 것 때문에 더 할 수 있는 일이 없어 멈췄습니다.", "AI 의 답을 받지 못해 멈췄습니다 (오류 502).", "한 번에 할 수 있는 24단계를 다 써서 멈췄습니다.", "3번이 끝나지 않아 여기까지 했습니다."].map(t => ASST_STUCK.test(t)),
  ["중지했습니다. 여기까지 한 일은 위에 있습니다.", "시작하지 않았습니다. 바꾼 것은 없습니다.", "중간에 멈췄습니다. 값 고치기: 승인하지 않음", "3개를 바꿨습니다."].map(t => ASST_STUCK.test(t))];
calm.ask("새 요청");                                // 새 요청 뒤에는 앞 요청의 문제를 세지 않음
out.fresh = asstTroubles(calm.rows);

// 오래된 것부터 버리고, 저장해 둔 것(seed)은 꼴이 맞는 것만 이어 씀
const small = asstTrace(3, clock());
for (let i = 0; i < 5; i++) small.note("sys", "줄 " + i);
out.small = small.rows.map(r => r.text);
out.seed = asstTrace(10, clock(), [{ t: 5, k: "ask", text: "예전" }, { k: "step" }, null, "x", { t: "1", k: "x" }]).rows;
out.seed_bad = asstTrace(10, clock(), "x").rows;

// 비밀로 보이는 글은 가림
out.mask = asstMask('키 sk-ant-abc12345678, "api_key":"abcd1234", Authorization: Bearer abcdefgh12345, max_tokens: 2000, ecualm_sid=abcdef; password = hunter22, token 수 3');

// 묶음: 종류 · 제목 · 진단 정보. 대화는 보내기로 했을 때만, 그림은 넣지 않음
const hist = [{ role: "user", content: "hi token: abcdefgh", images: [{ data: "QUJD" }] }, { role: "user", kind: "tool", source: "ECU ALM DADU · 상태", content: "가".repeat(3000) }, { role: "assistant", content: '{"final":"네"}' }];
const pack = asstReportPack({ kind: "zzz", title: "  제목\n둘  ", detail: " 내용 ", rows: tr.rows, history: hist, env: { page: "http://localhost:8000/" }, errors: [{ t: 1000, text: "TypeError: x", at: "index.html:1" }] });
out.pack = { kind: pack.kind, title: pack.title, detail: pack.detail, keys: Object.keys(pack.context), trouble: pack.context.trouble, rows: pack.context.trace.length,
  talk: pack.context.talk.map(m => [m.role, m.kind || "", m.source || "", m.content.length, Object.keys(m).includes("images")]), said: pack.context.talk[0].content };
const bare = asstReportPack({ kind: "idea", title: "제안", detail: "", rows: [] });
out.bare = [bare.kind, Object.keys(bare.context), bare.context.trace.length];
const big = asstReportPack({ kind: "idea", title: "t", rows: Array.from({ length: 300 }, (_, i) => ({ t: i, k: "step", what: "가".repeat(200), summary: "나".repeat(300), state: "done" })), history: Array.from({ length: 20 }, () => ({ role: "user", kind: "tool", content: "다".repeat(5000) })) });
out.big = [asstBytes(JSON.stringify(big)) <= 180000, big.context.trace.length < 200, big.context.trace.at(-1).t];
out.bytes = [asstBytes("abc"), asstBytes("가나"), asstBytes("é")];

// 관리자가 붙여 넣을 글
const full = { ...pack, id: "R261228-001", at: "2026-12-28T10:00:00+0900", user: "jw", name: "홍길동", role: "엔지니어", state: "checking", note: "확인 중입니다", by: "admin", updated_at: "2026-12-28T11:00:00+0900",
  server: { launcher: { rev: "abc123", python: "3.13.1", os: "Windows 11", dir: "C:/suite/webdesktop" }, llm: { provider: "openai", model: "m", base_url: "http://llm", configured: true },
    tools: { alm: { state: "running", rev: "123abc", dir: "C:/suite/Alm" }, diag: { found: false, rev: "", dir: "" } }, logs: { "alm.log": "line1\n```x", "meeting.log": "" } } };
out.text = asstReportText(full, { names });
out.text_user = asstReportText({ ...full, server: undefined }, { names });
out.text_nolog = asstReportText(full, { names, logs: false });
out.text_new = asstReportText({ ...bare, state: "new" }).split("\n")[0];
out.kinds = [Object.keys(ASST_REPORT_KINDS), Object.keys(ASST_REPORT_STATES)];

// "접수해줘": 접수하겠다는 말뿐일 때만
out.ask_yes = ["이 문제 접수해줘", "방금 오류 접수해 줘", "개선 제안 접수할게", "문제 접수", "접수해줘", "버그 접수 창 열어줘", "불편한 점 접수할래"].map(asstReportAsk);
out.ask_no = ["문제 접수함 열어줘", "접수된 문제 보여줘", "접수한 것 답 왔어?", "이 문제 접수하고 SYS2 전개해줘", "접수 목록 보여줘", "SYS2 요구사항 중 SWE1 로 전개되지 않은 것 찾아줘", "접수 취소해줘", "", "문제를 정리해서 관리자에게 접수할 수 있게 긴 글로 자세히 써 주고 표도 만들어줘"].map(asstReportAsk).filter(Boolean);
process.stdout.write(JSON.stringify(out));
"""


@unittest.skipUnless(shutil.which("node"), "Node.js 가 없어 비서 핵심부 시험을 건너뜀")
class ReportCoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "core.js"
            f.write_text(core_js() + "\n" + NODE_CASES, encoding="utf-8")
            r = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise AssertionError(r.stderr)
        cls.o = json.loads(r.stdout)

    def test_trace_keeps_what_happened_in_order(self):
        o = self.o
        self.assertEqual(o["trace"], [
            "요청: 진단 값 고쳐줘 api_key=*** (그림 2장)",
            "할 일 1 … 읽기", "할 일 2 ○ 고치기",
            "… DiagStudio · 진단 목록 읽기 (diag.state)",
            "✕ DiagStudio · 진단 목록 읽기 — DiagStudio 창이 답하지 않습니다 token: *** (diag.state)",
            "할 일 1 ✕ 읽기 — 창이 답하지 않음", "할 일 2 – 고치기 — 1번에서 멈춰서",
            "승인 카드: 한계 24 → 25 → 승인",
            "AI 서버: 서버가 바빠 3초 뒤 다시 보냄 (1/3)",
            "멈춤: 여기서 멈췄습니다 — 진단 목록 읽기: 창이 답하지 않음",
            "답: 중간에 멈췄습니다. [멈춤: 진단 목록 읽기: 창이 답하지 않음]"])
        self.assertEqual(o["times"], [1000 * (i + 1) for i in range(len(o["trace"]))])     # 한 줄에 시각 하나
        self.assertEqual(o["small"], ["줄 2", "줄 3", "줄 4"])
        self.assertEqual((o["seed"], o["seed_bad"]), ([{"t": 5, "k": "ask", "text": "예전"}], []))

    def test_troubles_are_failures_not_refusals(self):
        o = self.o
        self.assertEqual(o["troubles"], ["진단 목록 읽기: DiagStudio 창이 답하지 않습니다 token: ***"])
        self.assertEqual(o["calm"], [])                                   # 사용자가 거절 · 중지한 것
        self.assertEqual(o["stuck"], ["같은 단계가 거듭 막혀 멈췄습니다. 필요한 ID 나 값을 알려 주시면 이어서 하겠습니다.", "요청을 끝내지 못했습니다: 런처에 연결할 수 없습니다"])
        self.assertEqual(o["fresh"], [])
        self.assertEqual(o["stuck_re"], [[True] * 6, [False] * 4])
        # 비서가 스스로 멈출 때 하는 말이 바뀌면 ASST_STUCK 도 함께 고쳐야 함
        for said in ('finish("AI 의 답을 읽지 못해 멈췄습니다.', 'finish("같은 단계가 거듭 막혀 멈췄습니다.', 'finish("앞에서 실패한 것 때문에 더 할 수 있는 일이 없어 멈췄습니다."',
                     "finish(`AI 의 답을 받지 못해 멈췄습니다 (", "단계를 다 써서 멈췄습니다.", "번이 끝나지 않아 여기까지 했습니다."):
            self.assertIn(said, core_js(), said)

    def test_secrets_are_masked(self):
        m = self.o["mask"]
        for secret in ("abc12345678", "abcd1234", "abcdefgh12345", "abcdef;", "hunter22"):
            self.assertNotIn(secret, m)
        self.assertIn("max_tokens: 2000", m)
        self.assertIn("token 수 3", m)
        self.assertNotIn("abcdefgh", self.o["pack"]["said"])

    def test_pack(self):
        p = self.o["pack"]
        self.assertEqual((p["kind"], p["title"], p["detail"]), ("trouble", "제목 둘", "내용"))      # 모르는 종류는 문제로
        self.assertEqual(p["keys"], ["v", "trouble", "trace", "talk", "env", "errors"])
        self.assertEqual((p["trouble"], p["rows"]), (self.o["troubles"], len(self.o["trace"])))
        self.assertEqual([t[:3] for t in p["talk"]], [["user", "", ""], ["user", "tool", "ECU ALM DADU · 상태"], ["assistant", "", ""]])
        self.assertLess(p["talk"][1][3], 1300)                           # 도구 결과는 끝을 줄임
        self.assertEqual([t[4] for t in p["talk"]], [False, False, False])  # 그림은 넣지 않음
        self.assertEqual(self.o["bare"], ["idea", ["v", "trouble", "trace"], 0])
        self.assertEqual(self.o["big"], [True, True, 299])               # 너무 크면 대화부터 줄이고 흔적은 끝부분을 남김
        self.assertEqual(self.o["bytes"], [3, 6, 2])
        self.assertEqual(self.o["kinds"], [list(launcher.REPORT_KINDS), list(launcher.REPORT_STATES)])       # 화면과 런처가 같은 이름을 씀

    def test_text_for_the_admin(self):
        t = self.o["text"]
        self.assertTrue(t.startswith("# [문제 · 오류] 제목 둘 (R261228-001)\n"))
        for part in ("- 접수: 2026-12-28T10:00:00+0900 · 홍길동 (jw) · 엔지니어", "- 상태: 확인 중 (admin, 2026-12-28T11:00:00+0900)", "- 관리자의 답: 확인 중입니다",
                     "## 사용자가 적은 내용\n\n내용", "## 잘못된 것\n\n- 진단 목록 읽기", "## 한 일의 흐름\n\n- ", "## 끝내지 못한 일\n\n- 2. 고치기 — 1번에서 멈춰서",
                     "## 도구 결과에서 찾지 못한 값\n\n- SWE3-9", "**도구 결과 · ECU ALM DADU · 상태**", "## 화면에서 난 오류", "TypeError: x (index.html:1)", "- 주소: http://localhost:8000/",
                     "## 런처와 툴 (접수할 때)", "- 웹 데스크톱: abc123 · Python 3.13.1 · Windows 11 · C:/suite/webdesktop", "- AI 연결: openai · m · http://llm",
                     "- ECU ALM: running · 123abc · C:/suite/Alm", "- DiagStudio: 찾지 못함 · 버전 모름", "### alm.log (끝부분)\n\n```\nline1\n` ` `x\n```"):
            self.assertIn(part, t, part)
        self.assertNotIn("meeting.log", t)                               # 빈 로그는 적지 않음
        self.assertNotIn("런처와 툴", self.o["text_user"])                # 런처 쪽 정보는 관리자가 받은 것에만
        self.assertIn("런처와 툴", self.o["text_nolog"])
        self.assertNotIn("alm.log", self.o["text_nolog"])
        self.assertEqual(self.o["text_new"], "# [개선 제안] 제안 (접수 전)")

    def test_asking_to_file_needs_no_ai(self):
        self.assertEqual(self.o["ask_yes"], ["trouble", "trouble", "idea", "trouble", "trouble", "trouble", "idea"])
        self.assertEqual(self.o["ask_no"], [])

    def test_page_wiring(self):
        self.assertIn('reports:  { name: "문제 접수함"', HTML)
        self.assertIn('<button class="rep-open" type="button"', HTML)
        self.assertIn('ta = $(".foot textarea")', HTML)                   # 접수 양식의 글칸이 아니라 요청 입력칸
        self.assertIn('asstJSON("/api/assistant/report", pack)', HTML)
        self.assertIn("trace.event(ev);", HTML)
        self.assertIn('if (bad.length) put("trouble", { why: bad[0], n: bad.length });', HTML)
        # 접수는 런처에만 감: 접수 묶음을 LLM 에 넘기는 곳이 없음
        a = HTML.index("const packNow = "); body = HTML[a:HTML.index('$(".rep-open").onclick', a)]
        for word in ("LLM.chat", "LLM.ask", "think("):
            self.assertNotIn(word, body)


USERS = {"ecualm_sid=ok": {"username": "jw", "name": "이정우", "role": "engineer", "role_label": "엔지니어"},
         "ecualm_sid=two": {"username": "other", "name": "other", "role": "viewer", "role_label": "조회"},
         "ecualm_sid=adm": {"username": "boss", "name": "관리자", "role": "admin", "role_label": "관리자"}}


class FakeAlm(BaseHTTPRequestHandler):
    open_mode = False              # True: 로그인을 끈 ECU ALM (모두 관리자)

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
        user = next((u for c, u in USERS.items() if c in self.headers.get("Cookie", "")), None)
        if self.path.startswith("/api/auth/state"):
            if FakeAlm.open_mode:
                return self._reply(200, {"enabled": False, "user": {"username": "web", "name": "web", "role": "admin"}})
            return self._reply(200, {"enabled": True, "user": user})
        if not user:
            return self._reply(401, {"error": "login"})
        if self.path.startswith("/api/projects"):
            return self._reply(500, {"error": "프로젝트 목록을 읽지 못했습니다 (database is locked)"})
        return self._reply(404, {"error": "nf"})

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        return self._reply(404, {"error": "nf"})


def serve(handler):
    s = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def start_launcher(alm_on=True):
    """가짜 ECU ALM 과, 그것을 바라보는 진짜 런처 핸들러. (런처 서버, ECU ALM 서버, 포트)"""
    alm_srv = serve(FakeAlm)
    alm = launcher.AlmManager.__new__(launcher.AlmManager)
    alm.port = alm_srv.server_address[1]
    alm.port_open = lambda: alm_on
    alm.status = lambda: {"state": "running" if alm_on else "stopped", "message": "", "alm_dir": "", "started_here": alm_on}
    handler = type("H", (launcher.Handler,), {})
    handler.alm = alm
    handler.aod = launcher.AodSite(None)
    handler.aic = launcher.AicSite(None)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(handler, directory=str(launcher.HERE)))
    port = srv.server_address[1]
    handler.allowed_origins = {f"http://localhost:{port}"}
    handler.allowed_hosts = {f"localhost:{port}"}
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, alm_srv, port


class Files:
    """접수 파일과 로그를 임시 폴더로 돌려놓음 (시험이 진짜 파일을 건드리지 않게)."""

    def __init__(self, case):
        t = tempfile.TemporaryDirectory()
        case.addCleanup(t.cleanup)
        d = Path(t.name)
        self.reports = d / "assistant-reports.jsonl"
        for name, value in (("ASST_REPORTS", self.reports), ("ASST_LOG", d / "assistant-log.jsonl"), ("LOG", d / "alm.log"), ("DFMEA_LOG", d / "swdfmea.log"), ("MEET_LOG", d / "meeting.log"), ("CONFIG", d / "launcher.json")):
            p = mock.patch.object(launcher, name, value)
            p.start()
            case.addCleanup(p.stop)
        (d / "alm.log").write_text("ECU ALM 시작\nsqlite3.OperationalError: database is locked\napi_key=sk-ant-SECRETSECRET1234\n", encoding="utf-8")
        (d / "launcher.json").write_text(json.dumps({"llm": {"provider": "anthropic", "api_key": "sk-ant-FILEKEY99999999"}}), encoding="utf-8")


class LauncherReportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv, cls.alm_srv, cls.port = start_launcher()

    @classmethod
    def tearDownClass(cls):
        for s in (cls.srv, cls.alm_srv):
            s.shutdown()

    def setUp(self):
        FakeAlm.open_mode = False
        self.files = Files(self)

    WD = {"X-Web-Desktop": "1", "Content-Type": "application/json"}

    def req(self, method, path, body=None, cookie="ecualm_sid=ok", headers=None, port=None):
        c = http.client.HTTPConnection("127.0.0.1", port or self.port, timeout=10)
        h = {"Host": f"localhost:{port or self.port}", "Cookie": cookie, **(self.WD if headers is None else headers)}
        c.request(method, path, body=json.dumps(body) if isinstance(body, (dict, list)) else body, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, json.loads(data or b"{}")

    def file(self, title="진단 값을 고치다 멈춤", cookie="ecualm_sid=ok", **more):
        body = {"kind": "trouble", "title": title, "detail": "값을 고치는데 멈췄습니다", "context": {"v": 1, "trouble": ["값 고치기: 창이 답하지 않습니다"], "trace": [{"t": 1, "k": "ask", "text": "고쳐줘"}], "talk": [{"role": "user", "content": "고쳐줘"}]}, **more}
        code, j = self.req("POST", "/api/assistant/report", body, cookie=cookie)
        self.assertEqual(code, 200, j)
        return j["id"]

    def test_filing_records_who_when_and_the_launcher_side(self):
        code, j = self.req("POST", "/api/assistant/report", {"kind": "trouble", "title": "  값을   고치다\n멈춤 ", "detail": " 창이 답하지 않음. password=hunter2222 ", "id": "R999999-999", "user": "evil", "at": "1999", "state": "done", "server": {"x": 1},
                                                              "context": {"v": 1, "trouble": ["a", "b", "c", "d"], "talk": [{"role": "user", "content": "Bearer abcdefgh12345678"}]}})
        self.assertEqual(code, 200, j)
        self.assertRegex(j["id"], r"^R\d{6}-001$")
        self.assertEqual(self.file("둘째")[-3:], "002")                     # 그날의 차례대로
        row = json.loads(self.files.reports.read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual((row["id"], row["user"], row["name"], row["role"], row["state"]), (j["id"], "jw", "이정우", "엔지니어", "new"))      # 번호 · 사람 · 상태는 런처가 적음
        self.assertNotEqual(row["at"], "1999")
        self.assertEqual((row["title"], row["detail"]), ("값을 고치다 멈춤", "창이 답하지 않음. password=***"))
        self.assertEqual(row["context"]["talk"][0]["content"], "Bearer ***")
        s = row["server"]
        self.assertEqual(sorted(s), ["at", "launcher", "llm", "logs", "tools"])
        self.assertIn("database is locked", s["logs"]["alm.log"])
        self.assertNotIn("SECRETSECRET", json.dumps(row))                 # 로그의 키도 가림
        self.assertNotIn("FILEKEY", json.dumps(row))                      # AI 연결의 키는 싣지 않음
        self.assertEqual((s["llm"]["provider"], s["llm"]["has_key"]), ("anthropic", True))
        self.assertEqual(s["tools"]["alm"]["state"], "running")
        self.assertLessEqual({"alm", "aod", "aic"}, set(s["tools"]))
        self.assertEqual(s["tools"]["aod"], {"found": False, "dir": "", "rev": ""})

    def test_what_is_not_a_report_is_refused(self):
        for body in ({"kind": "trouble", "title": "  "}, {"kind": "trouble"}, {"kind": "x", "title": "t"}, {"title": "t"}, {"kind": "idea", "title": 3}, [1]):
            self.assertEqual(self.req("POST", "/api/assistant/report", body)[0], 400, body)
        self.assertFalse(self.files.reports.exists())
        big = json.dumps({"kind": "idea", "title": "t", "detail": "x" * (launcher.REPORT_BODY_MAX + 10)})
        self.assertEqual(self.req("POST", "/api/assistant/report", big)[0], 413)
        # 진단 정보가 너무 크면 대화부터 빼고 받음
        code, j = self.req("POST", "/api/assistant/report", {"kind": "idea", "title": "t", "context": {"trace": [{"k": "ask"}], "talk": ["가" * 80000]}})
        self.assertEqual(code, 200)
        ctx = self.req("GET", "/api/assistant/report?id=" + j["id"])[1]["report"]["context"]
        self.assertEqual((sorted(ctx), ctx["trace"]), (["cut", "trace"], [{"k": "ask"}]))
        code, j = self.req("POST", "/api/assistant/report", {"kind": "idea", "title": "t", "context": {"trace": ["가" * 80000]}})
        self.assertEqual(sorted(self.req("GET", "/api/assistant/report?id=" + j["id"])[1]["report"]["context"]), ["cut"])

    def test_people_see_their_own_and_the_admin_sees_all(self):
        a, b = self.file("내 것 하나"), self.file("내 것 둘", kind="idea")
        code, j = self.req("POST", "/api/assistant/report", {"kind": "trouble", "title": "남의 것"}, cookie="ecualm_sid=two")
        c = j["id"]
        code, mine = self.req("GET", "/api/assistant/reports")
        self.assertEqual((code, mine["admin"], mine["user"]), (200, False, "jw"))
        self.assertEqual([r["id"] for r in mine["reports"]], [b, a])        # 새것부터, 자기 것만
        self.assertEqual(sorted(mine["reports"][1]), ["at", "id", "kind", "name", "role", "state", "title", "trouble", "user"])       # 목록에는 진단 정보 · 로그가 없음
        self.assertEqual(mine["reports"][1]["trouble"], ["값 고치기: 창이 답하지 않습니다"])
        self.assertEqual([r["id"] for r in self.req("GET", "/api/assistant/reports", cookie="ecualm_sid=two")[1]["reports"]], [c])
        code, all_ = self.req("GET", "/api/assistant/reports", cookie="ecualm_sid=adm")
        self.assertEqual((all_["admin"], [r["id"] for r in all_["reports"]], all_["counts"]), (True, [c, b, a], {"new": 3, "checking": 0, "done": 0, "hold": 0}))
        # 하나: 자기 것은 런처 쪽 정보 없이, 남의 것은 없는 것처럼, 관리자는 통째로
        code, one = self.req("GET", "/api/assistant/report?id=" + a)
        self.assertEqual((code, one["admin"], "server" in one["report"], one["report"]["context"]["trace"]), (200, False, False, [{"t": 1, "k": "ask", "text": "고쳐줘"}]))
        self.assertEqual(self.req("GET", "/api/assistant/report?id=" + c)[0], 404)
        self.assertEqual(self.req("GET", "/api/assistant/report?id=" + a, cookie="ecualm_sid=two")[0], 404)
        code, one = self.req("GET", "/api/assistant/report?id=" + a, cookie="ecualm_sid=adm")
        self.assertEqual((code, one["admin"], sorted(one["report"]["server"])), (200, True, ["at", "launcher", "llm", "logs", "tools"]))
        for bad in ("", "x", "R1", "../launcher.json", "R261228-001%0A"):
            self.assertEqual(self.req("GET", "/api/assistant/report?id=" + bad, cookie="ecualm_sid=adm")[0], 400, bad)
        self.assertEqual(self.req("GET", "/api/assistant/report?id=R000101-001", cookie="ecualm_sid=adm")[0], 404)
        # 통째로 내려받기와 지금 로그는 관리자만
        self.assertEqual(self.req("GET", "/api/assistant/reports?full=1")[0], 403)
        code, full = self.req("GET", "/api/assistant/reports?full=1", cookie="ecualm_sid=adm")
        self.assertEqual((code, len(full["reports"]), "server" in full["reports"][0], "context" in full["reports"][2]), (200, 3, True, True))
        self.assertEqual(self.req("GET", "/api/assistant/logs")[0], 403)
        code, now = self.req("GET", "/api/assistant/logs", cookie="ecualm_sid=adm")
        self.assertEqual((code, now["ok"], sorted(now["logs"])), (200, True, ["alm.log", "meeting.log", "swdfmea.log"]))
        self.assertNotIn("SECRETSECRET", json.dumps(now))
        self.assertNotIn("FILEKEY", json.dumps(now))

    def test_only_the_admin_answers_and_deletes(self):
        a, b = self.file("하나"), self.file("둘")
        upd, dele = "/api/assistant/report/update", "/api/assistant/report/delete"
        self.assertEqual(self.req("POST", upd, {"id": a, "state": "done"})[0], 403)                 # 접수한 사람도 상태는 못 바꿈
        self.assertEqual(self.req("POST", dele, {"id": a})[0], 403)
        code, j = self.req("POST", upd, {"id": a, "state": "checking", "note": " DB 잠금으로 보입니다. token=abcd1234 ", "by": "evil", "user": "evil", "title": "바꿈"}, cookie="ecualm_sid=adm")
        self.assertEqual((code, j["ok"], j["state"], j["note"], j["by"]), (200, True, "checking", "DB 잠금으로 보입니다. token=***", "boss"))
        r = self.req("GET", "/api/assistant/report?id=" + a)[1]["report"]                           # 접수한 사람이 답을 봄
        self.assertEqual((r["state"], r["note"], r["by"], r["user"], r["title"]), ("checking", "DB 잠금으로 보입니다. token=***", "boss", "jw", "하나"))
        self.req("POST", upd, {"id": a, "state": "done"}, cookie="ecualm_sid=adm")                  # 상태만 바꿔도 답은 남음
        lst = self.req("GET", "/api/assistant/reports", cookie="ecualm_sid=adm")[1]
        self.assertEqual((lst["reports"][1]["state"], lst["reports"][1]["note"], lst["counts"]), ("done", "DB 잠금으로 보입니다. token=***", {"new": 1, "checking": 0, "done": 1, "hold": 0}))
        for bad in ({"id": a, "state": "x"}, {"id": a}, {"id": a, "note": 3}, {"id": "R000101-001", "state": "done"}, {"id": "../x", "state": "done"}, {"state": "done"}, [1]):
            self.assertEqual(self.req("POST", upd, bad, cookie="ecualm_sid=adm")[0], 400, bad)
        # 지우면 그 접수의 줄만 없어짐
        self.assertEqual(self.req("POST", dele, {"id": a}, cookie="ecualm_sid=adm"), (200, {"ok": True}))
        self.assertEqual([r["id"] for r in self.req("GET", "/api/assistant/reports", cookie="ecualm_sid=adm")[1]["reports"]], [b])
        self.assertNotIn(a, self.files.reports.read_text(encoding="utf-8"))
        self.assertFalse(self.files.reports.with_name("assistant-reports.tmp.jsonl").exists())
        self.assertEqual(self.req("POST", dele, {"id": a}, cookie="ecualm_sid=adm")[0], 400)
        self.assertEqual(self.file("셋")[-3:], "003")                       # 지운 번호 뒤의 번호를 다시 쓰지 않음 (둘이 남아 있으므로)
        with self.files.reports.open("a", encoding="utf-8") as f:           # 깨진 줄과 바탕 없는 뒷줄은 건너뜀
            f.write('깨진 줄\n[1]\n{"id": "R000101-009", "state": "done"}\n')
        self.assertEqual(len(self.req("GET", "/api/assistant/reports", cookie="ecualm_sid=adm")[1]["reports"]), 2)

    def test_only_the_desktop_page_and_signed_in_people(self):
        a = self.file()
        for method, path, body in (("GET", "/api/assistant/reports", None), ("GET", "/api/assistant/report?id=" + a, None), ("GET", "/api/assistant/logs", None),
                                   ("POST", "/api/assistant/report", {"kind": "idea", "title": "t"}), ("POST", "/api/assistant/report/update", {"id": a, "state": "done"}), ("POST", "/api/assistant/report/delete", {"id": a})):
            self.assertEqual(self.req(method, path, body, cookie="ecualm_sid=adm", headers={"Content-Type": "application/json"})[0], 403, path)        # 화면의 머리글 없이
            self.assertEqual(self.req(method, path, body, cookie="ecualm_sid=adm", headers={**self.WD, "Origin": "https://evil.example"})[0], 403, path)
            code, j = self.req(method, path, body, cookie="")
            self.assertEqual((code, j.get("login")), (401, True), path)                                                                                # 로그인하지 않고
        for path in ("/assistant-reports.jsonl", "/assistant%2Dreports.jsonl", "/ASSISTANT-REPORTS.JSONL", "/assistant-reports.tmp.jsonl"):
            self.assertEqual(self.req("GET", path, cookie="ecualm_sid=adm")[0], 403, path)                                                             # 파일로는 내보내지 않음
        self.assertEqual(len(self.files.reports.read_text(encoding="utf-8").splitlines()), 1)

    def test_an_alm_without_sign_in_makes_everyone_the_admin(self):
        FakeAlm.open_mode = True
        a = self.file(cookie="")
        code, j = self.req("GET", "/api/assistant/reports", cookie="")
        self.assertEqual((code, j["admin"], j["user"], [r["id"] for r in j["reports"]]), (200, True, "web", [a]))
        self.assertEqual(self.req("POST", "/api/assistant/report/update", {"id": a, "state": "hold"}, cookie="")[1]["by"], "web")

    def test_filing_works_while_the_alm_is_off(self):
        srv, alm_srv, port = start_launcher(alm_on=False)
        self.addCleanup(srv.shutdown)
        self.addCleanup(alm_srv.shutdown)
        code, j = self.req("POST", "/api/assistant/report", {"kind": "trouble", "title": "ECU ALM 이 켜지지 않음"}, port=port)
        self.assertEqual(code, 200, j)
        row = json.loads(self.files.reports.read_text(encoding="utf-8"))
        self.assertEqual((row["user"], row["server"]["tools"]["alm"]["state"]), ("", "stopped"))      # 누구인지 모르지만 접수는 받음
        self.assertEqual(self.req("GET", "/api/assistant/reports", port=port)[1]["reports"][0]["id"], j["id"])
        # 누가 관리자인지 확인할 수 없는 동안에는 관리자 일을 하지 못함
        self.assertEqual(self.req("GET", "/api/assistant/logs", cookie="ecualm_sid=adm", port=port)[0], 403)
        self.assertEqual(self.req("POST", "/api/assistant/report/delete", {"id": j["id"]}, cookie="ecualm_sid=adm", port=port)[0], 403)
        self.assertEqual(self.req("GET", "/api/assistant/report?id=" + j["id"], cookie="ecualm_sid=adm", port=port)[1]["admin"], False)


class HelpersTest(unittest.TestCase):
    def test_mask_secrets(self):
        m = launcher.mask_secrets({"a": ['키 sk-ant-abc12345678 "api_key":"abcd1234" \\"token\\":\\"zzzz9999\\"', {"b": "Authorization: Bearer abcdefgh12345 ecualm_sid=abcdef; max_tokens: 2000"}], "n": 3, 4: None})
        text = json.dumps(m, ensure_ascii=False)
        for secret in ("abc12345678", "abcd1234", "zzzz9999", "abcdefgh12345", "abcdef;"):
            self.assertNotIn(secret, text)
        self.assertIn("max_tokens: 2000", text)
        self.assertEqual((m["n"], m["4"]), (3, None))

    def test_git_rev_reads_the_checkout_without_git(self):
        sha, sha2 = "a" * 40, "b" * 40
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            self.assertEqual(launcher.git_rev(d), "")                     # 저장소가 아님
            (d / ".git" / "refs" / "heads").mkdir(parents=True)
            (d / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
            self.assertEqual(launcher.git_rev(d), "")                     # 가리키는 가지가 없음
            (d / ".git" / "packed-refs").write_text(f"# pack-refs\n{sha2} refs/heads/main\n")
            self.assertEqual(launcher.git_rev(d), "b" * 12)
            (d / ".git" / "refs" / "heads" / "main").write_text(sha + "\n")
            self.assertEqual(launcher.git_rev(str(d)), "a" * 12)
            (d / ".git" / "HEAD").write_text(sha2 + "\n")                 # 가지 없이 커밋에 있음
            self.assertEqual(launcher.git_rev(d), "b" * 12)
            for bad in ("ref: refs/../../x\n", "ref: /etc/passwd\n", "not a sha\n"):
                (d / ".git" / "HEAD").write_text(bad)
                self.assertEqual(launcher.git_rev(d), "", bad)
            w = d / "wt"
            w.mkdir()
            (w / ".git").write_text("gitdir: ../.git\n")                  # worktree
            (d / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
            self.assertEqual(launcher.git_rev(w), "a" * 12)


STUB = """void (() => {
  LLM._look = async () => ({ mode: "launcher", label: "사내-llm", cfg: { provider: "openai", model: "사내-llm", configured: true } });
  LLM.chat = async (sys, msgs) => (msgs.some(m => String(m.content).startsWith("[도구")) ? '{"final":"ECU ALM 의 상태를 읽지 못해 더 진행하지 못했습니다."}' : '{"say":"현황을 봅니다","tool":"alm.overview","args":{}}');
})()"""


@unittest.skipUnless(sync_playwright, "playwright 가 없음")
class ScreenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.pw = sync_playwright().start()
            cls.browser = cls.pw.chromium.launch()
        except Exception as e:                                        # pragma: no cover - no browser downloaded
            raise unittest.SkipTest(f"chromium 을 띄울 수 없음: {e}")
        cls.srv, cls.alm_srv, cls.port = start_launcher()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close(); cls.pw.stop()
        for s in (cls.srv, cls.alm_srv):
            s.shutdown()

    def page(self, cookie, w=1440, h=900):
        url = f"http://localhost:{self.port}/"
        ctx = self.browser.new_context(viewport={"width": w, "height": h}, accept_downloads=True)
        self.addCleanup(ctx.close)
        if cookie:
            ctx.add_cookies([{"name": "ecualm_sid", "value": cookie, "url": url}])
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        pg.goto(url)
        pg.wait_for_function("typeof Auth !== 'undefined' && Auth.mode !== ''")
        pg.evaluate(STUB)
        return pg

    def test_a_failed_request_is_filed_and_the_admin_reads_it(self):
        FakeAlm.open_mode = False
        files = Files(self)
        pg = self.page("ok")
        pg.evaluate("void WM.open('assistant')")
        pg.fill(".asst .foot textarea", "SYS.2 요구사항 현황을 알려줘")
        pg.click(".asst .send")
        pg.wait_for_selector(".asst .trouble .rep-go")                    # 실패한 요청 끝에 접수를 권함
        self.assertEqual(pg.evaluate("document.querySelector('.asst .rep').hidden"), True)
        pg.click(".asst .trouble .rep-go")
        self.assertIn("database is locked", pg.input_value(".asst .rep input[name=title]"))      # 찾은 문제가 제목에
        self.assertIn("database is locked", pg.inner_text(".asst .rep .auto"))
        pg.fill(".asst .rep textarea[name=detail]", "현황을 물었는데 실패했습니다.")
        pg.click(".asst .rep .peek summary")
        pg.wait_for_function("document.querySelector('.asst .rep .peek pre').textContent.length > 0")
        peek = pg.inner_text(".asst .rep .peek pre")
        for part in ("## 한 일의 흐름", "요청: SYS.2 요구사항 현황을 알려줘", "(alm.overview)", "## 대화 (끝부분)", "## 화면"):
            self.assertIn(part, peek)
        pg.uncheck(".asst .rep input[name=talk]")                         # 대화는 빼고 보낼 수 있음
        self.assertNotIn("## 대화 (끝부분)", pg.inner_text(".asst .rep .peek pre"))
        pg.click(".asst .rep .ok")
        pg.wait_for_selector(".asst .filed")
        self.assertEqual(pg.evaluate("document.querySelector('.asst .rep').hidden"), True)
        self.assertRegex(pg.inner_text(".asst .trouble"), r"이 문제를 접수했습니다 \(R\d{6}-001\)")
        row = json.loads(files.reports.read_text(encoding="utf-8"))
        self.assertEqual((row["user"], row["kind"], row["detail"], "talk" in row["context"]), ("jw", "trouble", "현황을 물었는데 실패했습니다.", False))
        self.assertEqual([r["k"] for r in row["context"]["trace"]][0], "ask")
        self.assertEqual(row["context"]["env"]["llm"]["model"], "사내-llm")
        # 말로 양식 열기 (AI 를 부르지 않음), 개선 제안
        pg.fill(".asst .foot textarea", "개선 제안 접수할게")
        pg.click(".asst .send")
        pg.wait_for_function("!document.querySelector('.asst .rep').hidden")
        self.assertEqual(pg.evaluate("document.querySelector('.asst .rep').elements.kind.value"), "idea")
        pg.click(".asst .rep .ok")                                        # 제목 없이는 접수하지 않음
        self.assertIn("제목을 적어 주세요", pg.inner_text(".asst .rep .rmsg"))
        pg.fill(".asst .rep input[name=title]", "변경 기록을 날짜로 고르기")
        pg.click(".asst .rep .ok")
        pg.wait_for_function("document.querySelectorAll('.asst .filed').length === 2")
        # 접수한 사람의 접수함: 자기 것, 런처 쪽 정보는 없음
        pg.evaluate("void [...document.querySelectorAll('.asst .filed .rep-box')].at(-1).click()")
        pg.wait_for_selector(".rpt .rview .vh")
        self.assertIn("내가 접수한 것 2건", pg.inner_text(".rpt .rwho"))
        self.assertEqual(pg.inner_text(".rpt .rview h3"), "변경 기록을 날짜로 고르기")
        self.assertEqual(pg.evaluate("[document.querySelector('.rpt [data-act=logs]').hidden, document.querySelector('.rpt [data-act=all]').hidden, !!document.querySelector('.rpt .del'), !!document.querySelector('.rpt .ans .note')]"), [True, True, False, False])
        self.assertNotIn("런처와 툴", pg.inner_text(".rpt .rview"))
        # 관리자: 모두 보고, 그때의 로그를 보고, 상태와 답을 적고, 묶음을 받음
        ad = self.page("adm")
        ad.evaluate("void WM.open('reports')")
        ad.wait_for_selector(".rpt .ri")
        self.assertIn("관리자 · 모든 접수 2건", ad.inner_text(".rpt .rwho"))
        ad.click(".rpt .ri:last-child")
        ad.wait_for_function("document.querySelector('.rpt .rview h3')?.textContent.includes('database is locked')")
        view = ad.inner_text(".rpt .rview")
        for part in ("이정우 (jw)", "현황을 물었는데 실패했습니다.", "잘못된 것", "한 일의 흐름", "런처와 툴 (접수할 때)", "alm.log"):
            self.assertIn(part, view)
        self.assertNotIn("SECRETSECRET", ad.inner_html(".rpt .rview"))
        ad.select_option(".rpt .ans .st", "checking")
        ad.fill(".rpt .ans .note", "ECU ALM DB 잠금으로 보입니다.")
        ad.click(".rpt [data-act=save]")
        ad.wait_for_function("document.querySelector('.rpt .rmsg').textContent.includes('저장했습니다')")
        self.assertIn("확인 중 1", ad.inner_text(".rpt .rwho"))
        with ad.expect_download() as d:
            ad.click(".rpt [data-act=json]")
        got = json.loads(Path(d.value.path()).read_text(encoding="utf-8"))
        self.assertRegex(d.value.suggested_filename, r"^R\d{6}-001\.json$")
        self.assertEqual((got["state"], got["note"], "logs" in got["server"]), ("checking", "ECU ALM DB 잠금으로 보입니다.", True))
        with ad.expect_download() as d:
            ad.click(".rpt [data-act=mdfile]")
        self.assertIn("### alm.log (끝부분)", Path(d.value.path()).read_text(encoding="utf-8"))
        ad.click(".rpt [data-act=logs]")
        ad.wait_for_function("document.querySelector('.rpt .rview h3')?.textContent === '지금의 런처와 툴'")
        self.assertIn("database is locked", ad.inner_text(".rpt .rview"))
        # 관리자가 AI 비서 창을 열면 아직 손대지 않은 접수가 있다고 알림 (접수한 사람에게는 알리지 않음)
        ad.evaluate("void WM.open('assistant')")
        ad.wait_for_function("[...document.querySelectorAll('.asst .filed')].some(x => x.textContent.includes('새로 접수된 문제 · 개선 제안이 1건'))")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.asst .filed')].filter(x => x.textContent.includes('새로 접수된')).length"), 0)
        ad.evaluate("void [...WM.wins.values()].filter(w => w.app === 'assistant').forEach(w => WM.close(w.pid))")
        # 지우기는 한 번 더 눌러야 함
        ad.click(".rpt .ri:first-child")
        ad.wait_for_selector(".rpt .del")
        ad.click(".rpt .del")
        self.assertEqual(len(files.reports.read_text(encoding="utf-8").splitlines()), 3)
        self.assertIn("정말 지우기", ad.inner_text(".rpt .del"))
        ad.click(".rpt .del")
        ad.wait_for_function("document.querySelectorAll('.rpt .ri').length === 1")
        # 접수한 사람이 답을 봄
        pg.click(".rpt [data-act=reload]")
        pg.wait_for_function("document.querySelectorAll('.rpt .ri').length === 1")
        pg.wait_for_function("document.querySelector('.rpt .ans')?.textContent.includes('ECU ALM DB 잠금으로 보입니다.')")
        self.assertIn("확인 중", pg.inner_text(".rpt .ans"))

    def test_without_the_launcher_the_report_can_be_saved_as_a_file(self):
        ctx = self.browser.new_context(viewport={"width": 1200, "height": 800}, accept_downloads=True)
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        pg.goto((ROOT / "index.html").as_uri())
        pg.wait_for_timeout(300)
        pg.evaluate("document.getElementById('lock').hidden = true")
        pg.evaluate("void WM.open('assistant', { report: { kind: 'idea', title: '접수함에 검색이 있으면 좋겠습니다' } })")      # 접수함의 [새로 접수]가 여는 길
        pg.wait_for_function("!document.querySelector('.asst .rep').hidden")
        self.assertEqual(pg.evaluate("[document.querySelector('.asst .rep').elements.kind.value, document.querySelector('.asst .rep').elements.title.value]"), ["idea", "접수함에 검색이 있으면 좋겠습니다"])
        self.assertEqual(pg.evaluate("document.querySelector('.asst .rep .save').hidden"), True)
        pg.click(".asst .rep .ok")
        pg.wait_for_function("!document.querySelector('.asst .rep .save').hidden")
        self.assertIn("접수하지 못했습니다", pg.inner_text(".asst .rep .rmsg"))
        self.assertEqual(pg.evaluate("document.querySelector('.asst .rep').elements.title.value"), "접수함에 검색이 있으면 좋겠습니다")      # 적은 글은 그대로
        with pg.expect_download() as d:
            pg.click(".asst .rep .save")
        got = json.loads(Path(d.value.path()).read_text(encoding="utf-8"))
        self.assertRegex(d.value.suggested_filename, r"^ai-report-\d{8}-\d{4}\.json$")
        self.assertEqual((got["kind"], got["title"], got["context"]["v"]), ("idea", "접수함에 검색이 있으면 좋겠습니다", 1))
        pg.evaluate("void WM.open('reports')")                            # 런처 없이 연 접수함은 까닭을 알림
        pg.wait_for_function("document.querySelector('.rpt .rmsg').textContent.length > 0")
        self.assertIn("start_web_desktop", pg.inner_text(".rpt .rmsg"))


if __name__ == "__main__":
    unittest.main()
