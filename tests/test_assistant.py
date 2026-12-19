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
    history: [{ role: "user", content: "지금 프로젝트 알려주고 코드 창 열어줘" }],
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
                                           "aic.open:running", "aic.open:refused", "final:현재 프로젝트는 **DADU** 입니다."])
        self.assertEqual(o["run_feedback"], ["지금 프로젝트 ", "[형식 오류] ", "[도구 오류] ", "[도구 결과] ", "[거절] 사용자"])
        self.assertFalse(o["run_no_summary_to_model"])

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
