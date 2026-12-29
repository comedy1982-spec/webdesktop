"""AI 를 덜 기다리고 덜 쓰게 (launcher.py 의 LLM 호출).
- 프롬프트 캐시: 긴 지침과 대화의 끝에 cache_control 을 붙임 (Claude API). 짧은 지침 · OpenAI 호환 서버에는 붙이지 않음.
  서버가 그 표시를 모르면 빼고 다시 보내고, 그 뒤로는 붙이지 않음
- 토큰 수: 두 서버의 것을 한 꼴로 (in · out · cache_read · cache_write)
- 스트림: 글 조각이 오는 대로 넘기고, 끝나면 한꺼번에 받을 때와 같은 답. 받는 쪽이 끊으면 LLM 서버에서도 그만 받음.
  stream 을 모르는 서버는 한꺼번에 받아 한 조각으로 넘김
python -m unittest discover -s tests
"""
from __future__ import annotations

import http.client
import json
import sys
import threading
import time
import unittest
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_assistant import launcher, serve  # noqa: E402

LONG = "지침 " * 1200            # CACHE_MIN 보다 김


class Llm(BaseHTTPRequestHandler):
    """가짜 LLM 서버. mode 로 어떻게 답할지 정함."""
    seen: list = []
    mode = "ok"
    wrote: list = []             # 스트림에서 실제로 써 보낸 조각 수 (끊겼는지 보려고)

    def log_message(self, *a):
        pass

    def _json(self, code, out):
        b = json.dumps(out).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def _sse(self, events, gap=0.0):
        self.send_response(200); self.send_header("Content-Type", "text/event-stream; charset=utf-8"); self.end_headers()
        n = 0
        try:
            for name, data in events:
                self.wfile.write(((f"event: {name}\n" if name else "") + f"data: {data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)}\n\n").encode("utf-8"))
                self.wfile.flush(); n += 1
                if gap:
                    time.sleep(gap)
        except OSError:
            pass
        Llm.wrote.append(n)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        Llm.seen.append((self.path, body))
        claude, mode = self.path == "/v1/messages", Llm.mode
        marked = claude and (isinstance(body.get("system"), list) or any(isinstance(m["content"], list) and any("cache_control" in b for b in m["content"]) for m in body["messages"]))
        if mode == "no_cache" and marked:
            return self._json(400, {"type": "error", "error": {"type": "invalid_request_error", "message": "system.0.cache_control: Extra inputs are not permitted"}})
        if mode == "too_long":
            return self._json(400, {"type": "error", "error": {"type": "invalid_request_error", "message": "prompt is too long: 250000 tokens > 200000 maximum"}})
        if mode == "no_stream" and body.get("stream"):
            return self._json(400, {"error": {"message": "stream is not supported by this gateway"}})
        if mode == "stream_400" and body.get("stream"):                  # 까닭을 말하지 않고 스트림만 안 되는 서버 (사이의 프록시)
            return self._json(400, {"error": {"message": "bad request"}})
        if not body.get("stream") or mode == "ignores_stream":
            if claude:
                return self._json(200, {"content": [{"type": "text", "text": "한꺼번에"}], "stop_reason": "end_turn",
                                        "usage": {"input_tokens": 12, "output_tokens": 5, "cache_read_input_tokens": 9000, "cache_creation_input_tokens": 300}})
            return self._json(200, {"choices": [{"message": {"content": "한꺼번에"}, "finish_reason": "stop"}],
                                    "usage": {"prompt_tokens": 1000, "completion_tokens": 7, "prompt_tokens_details": {"cached_tokens": 800}}})
        if claude:
            ev = [("message_start", {"type": "message_start", "message": {"usage": {"input_tokens": 20, "cache_read_input_tokens": 7000, "cache_creation_input_tokens": 0, "output_tokens": 1}}}),
                  ("ping", {"type": "ping"}),
                  ("content_block_start", {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}})]
            ev += [("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": t}}) for t in ('{"final": "', "과전류 ", "보호는 ", 'SWE1-SAFE-0049"}')]
            if mode == "overloaded":
                ev.append(("error", {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}))
            else:
                ev += [("message_delta", {"type": "message_delta", "delta": {"stop_reason": "max_tokens" if mode == "cut" else "end_turn"}, "usage": {"output_tokens": 15}}), ("message_stop", {"type": "message_stop"})]
            if mode == "drop":                                           # 글이 오다가 끊김 (끝났다는 표시가 없음)
                ev = ev[:5]
            if mode == "slow":
                ev = ev[:3] + [("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": f"{i} "}}) for i in range(200)] + ev[-2:]
            return self._sse(ev, gap=0.01 if mode == "slow" else 0)
        ev = [("", {"choices": [{"delta": {"role": "assistant", "content": ""}}]})]
        ev += [("", {"choices": [{"delta": {"content": t}, "finish_reason": None}]}) for t in ("사내 ", "서버의 ", "답")]
        ev += [("", {"choices": [{"delta": {}, "finish_reason": "length" if mode == "cut" else "stop"}]}), ("", {"choices": [], "usage": {"prompt_tokens": 50, "completion_tokens": 3}}), ("", "[DONE]")]
        return self._sse(ev)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.up = serve(Llm)
        cls.base = f"http://127.0.0.1:{cls.up.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.up.shutdown(); cls.up.server_close()

    def setUp(self):
        Llm.seen.clear(); Llm.wrote.clear(); Llm.mode = "ok"
        launcher.NO_CACHE.clear(); launcher.NO_STREAM.clear(); launcher.STREAM_FAILS.clear()
        self.use("anthropic")

    def use(self, provider):
        s = {"provider": provider, "base_url": self.base + ("" if provider == "anthropic" else "/v1"), "model": "m", "api_key": "k", "key_source": "file"}
        p = mock.patch.object(launcher, "llm_settings", return_value=s); p.start(); self.addCleanup(p.stop)
        return s


TALK = [{"role": "user", "content": "과전류 보호 요구사항 찾아줘"}, {"role": "assistant", "content": '{"tool":"alm.find"}'}, {"role": "user", "content": "[도구 결과] …"}]


class CacheTest(Base):
    def test_a_long_instruction_and_the_end_of_the_talk_are_marked(self):
        out = launcher.llm_chat({"system": LONG, "messages": TALK})
        self.assertEqual((out["ok"], out["text"]), (True, "한꺼번에"))
        body = Llm.seen[-1][1]
        self.assertEqual(body["system"], [{"type": "text", "text": LONG, "cache_control": {"type": "ephemeral"}}])
        self.assertEqual(body["messages"][:2], [{"role": m["role"], "content": [{"type": "text", "text": m["content"]}]} for m in TALK[:2]])   # 앞의 말은 표시 없이, 같은 꼴(글 블록)로
        self.assertEqual(body["messages"][2], {"role": "user", "content": [{"type": "text", "text": "[도구 결과] …", "cache_control": {"type": "ephemeral"}}]})
        self.assertEqual(json.dumps(body).count("cache_control"), 2)                             # 표시는 4개까지만 붙일 수 있음
        # 서버가 알려 준 토큰 수: 캐시에서 읽은 것과 새로 읽은 것을 따로
        self.assertEqual(out["usage"], {"in": 12, "out": 5, "cache_read": 9000, "cache_write": 300})

    def test_short_instructions_and_other_servers_are_left_alone(self):
        launcher.llm_chat({"system": "짧은 지침", "messages": TALK})
        self.assertEqual((Llm.seen[-1][1]["system"], Llm.seen[-1][1]["messages"]), ("짧은 지침", TALK))
        launcher.llm_chat({"prompt": "‘연결됨’이라고만 답하세요.", "max_tokens": 16})          # 연결 확인
        self.assertNotIn("cache_control", json.dumps(Llm.seen[-1][1]))
        self.use("openai")
        out = launcher.llm_chat({"system": LONG, "messages": TALK})
        self.assertNotIn("cache_control", json.dumps(Llm.seen[-1][1]))
        self.assertEqual(Llm.seen[-1][1]["messages"][0], {"role": "system", "content": LONG})
        self.assertEqual(out["usage"], {"in": 200, "out": 7, "cache_read": 800, "cache_write": 0})   # 스스로 캐시한 서버가 알려 준 것

    def test_a_picture_keeps_its_place_and_the_text_is_marked(self):
        pic = {"media_type": "image/png", "data": "iVBORw0KGgo="}
        launcher.llm_chat({"system": LONG, "messages": [{"role": "user", "content": "이 회로 봐줘", "images": [pic]}]})
        blocks = Llm.seen[-1][1]["messages"][0]["content"]
        self.assertEqual([b["type"] for b in blocks], ["image", "text"])
        self.assertEqual((blocks[1]["text"], blocks[1]["cache_control"], "cache_control" in blocks[0]), ("이 회로 봐줘", {"type": "ephemeral"}, False))

    def test_a_server_that_does_not_know_the_mark_gets_it_without(self):
        Llm.mode = "no_cache"
        out = launcher.llm_chat({"system": LONG, "messages": TALK})
        self.assertTrue(out["ok"])
        self.assertEqual([isinstance(b["system"], list) for _, b in Llm.seen], [True, False])    # 빼고 다시 보냄
        self.assertEqual(Llm.seen[-1][1]["messages"], TALK)
        launcher.llm_chat({"system": LONG, "messages": TALK})
        self.assertEqual(len(Llm.seen), 3); self.assertEqual(Llm.seen[-1][1]["system"], LONG)    # 그 뒤로는 처음부터 붙이지 않음
        # 다른 까닭의 400 은 다시 보내지 않고 그대로 알림 (캐시도 끄지 않음)
        launcher.NO_CACHE.clear(); Llm.seen.clear(); Llm.mode = "too_long"
        out = launcher.llm_chat({"system": LONG, "messages": TALK})
        self.assertEqual((out["ok"], out["status"], len(Llm.seen), launcher.NO_CACHE), (False, 400, 1, set()))
        self.assertIn("too long", out["error"])


class StreamTest(Base):
    def run_stream(self, data=None, emit=None):
        got = []
        out = launcher.llm_stream(data or {"system": LONG, "messages": TALK}, emit or got.append)
        return out, got

    def test_claude_text_comes_piece_by_piece(self):
        out, got = self.run_stream()
        self.assertEqual(got, ['{"final": "', "과전류 ", "보호는 ", 'SWE1-SAFE-0049"}'])
        self.assertEqual((out["ok"], out["text"], out["cut"], out["model"]), (True, '{"final": "과전류 보호는 SWE1-SAFE-0049"}', False, "m"))
        self.assertEqual(out["usage"], {"in": 20, "out": 15, "cache_read": 7000, "cache_write": 0})   # 시작할 때의 입력 + 끝날 때의 출력
        body = Llm.seen[-1][1]
        self.assertIs(body["stream"], True); self.assertIsInstance(body["system"], list)             # 스트림에도 캐시 표시
        Llm.mode = "cut"
        self.assertTrue(self.run_stream()[0]["cut"])
        Llm.mode = "overloaded"                                                                       # 도중의 오류: 화면이 기다렸다 다시 보내게
        out, got = self.run_stream()
        self.assertEqual((out["ok"], out["busy"], len(got)), (False, True, 4)); self.assertIn("Overloaded", out["error"])

    def test_an_in_house_server_streams_too(self):
        self.use("openai")
        out, got = self.run_stream()
        self.assertEqual((got, out["text"], out["cut"]), (["사내 ", "서버의 ", "답"], "사내 서버의 답", False))
        self.assertEqual(out["usage"], {"in": 50, "out": 3, "cache_read": 0, "cache_write": 0})
        self.assertEqual((Llm.seen[-1][0], Llm.seen[-1][1]["stream"]), ("/v1/chat/completions", True))
        Llm.mode = "cut"
        self.assertTrue(self.run_stream()[0]["cut"])

    def test_servers_that_cannot_stream_answer_in_one_piece(self):
        Llm.mode = "ignores_stream"                    # stream 을 무시하고 JSON 으로 답함
        out, got = self.run_stream()
        self.assertEqual((out["text"], got, len(Llm.seen)), ("한꺼번에", ["한꺼번에"], 1))
        Llm.mode = "no_stream"; Llm.seen.clear()        # stream 을 거절함: 한꺼번에 받고, 그 뒤로는 묻지 않음
        out, got = self.run_stream()
        self.assertEqual((out["text"], got, [b.get("stream", False) for _, b in Llm.seen]), ("한꺼번에", ["한꺼번에"], [True, False]))
        self.run_stream()
        self.assertEqual([b.get("stream", False) for _, b in Llm.seen], [True, False, False])
        Llm.mode = "no_cache"; launcher.NO_STREAM.clear(); Llm.seen.clear()                          # 캐시 표시를 모르는 서버도 스트림은 됨
        out, got = self.run_stream()
        self.assertEqual((out["ok"], len(got), [isinstance(b["system"], list) for _, b in Llm.seen]), (True, 4, [True, False]))

    def test_a_stream_that_fails_falls_back_to_one_piece(self):
        Llm.mode = "stream_400"                        # 까닭 없이 스트림만 안 됨: 한꺼번에 받아 보고, 두 번 그러면 그 뒤로는 묻지 않음
        streams = lambda: [b.get("stream", False) for _, b in Llm.seen]
        out, got = self.run_stream()
        self.assertEqual((out["text"], got, streams(), launcher.NO_STREAM), ("한꺼번에", ["한꺼번에"], [True, False], set()))
        self.run_stream()
        self.assertEqual((streams(), launcher.NO_STREAM), ([True, False, True, False], {self.base}))
        self.run_stream()
        self.assertEqual(streams(), [True, False, True, False, False])
        launcher.NO_STREAM.clear(); launcher.STREAM_FAILS.clear(); Llm.seen.clear(); Llm.mode = "too_long"     # 한꺼번에 받아도 안 되는 것은 스트림 탓이 아님
        out, got = self.run_stream()
        self.assertEqual((out["ok"], out["status"], got, launcher.NO_STREAM, launcher.STREAM_FAILS), (False, 400, [], set(), {}))
        Llm.mode = "drop"                              # 글이 오다가 끊김: 다 받은 것으로 치지 않고, 화면이 다시 보내게
        out, got = self.run_stream()
        self.assertEqual((out["ok"], out["busy"], got), (False, True, ['{"final": "', "과전류 "])); self.assertIn("끊겼습니다", out["error"])

    def test_stopping_stops_the_llm_server_too(self):
        Llm.mode = "slow"
        seen = []

        def emit(t):
            seen.append(t)
            if len(seen) == 3:
                raise launcher.StreamStopped()
        out, _ = self.run_stream(emit=emit)
        self.assertEqual((out["ok"], out.get("stopped"), len(seen)), (False, True, 3))
        for _ in range(100):                           # 가짜 서버가 끊긴 것을 알 때까지
            if Llm.wrote:
                break
            time.sleep(0.05)
        self.assertTrue(Llm.wrote and Llm.wrote[0] < 150, Llm.wrote)                                 # 200 조각을 다 쓰기 전에 끊김

    def test_sse_lines(self):
        import io
        raw = b": comment\n\nevent: a\ndata: {\"x\": 1}\n\ndata: {\"y\":\ndata: 2}\n\ndata: [DONE]\n\ndata: not json\n\ndata: {\"z\": 3}"
        self.assertEqual(list(launcher.sse_events(io.BytesIO(raw))), [{"x": 1}, {"y": 2}, {"[DONE]": True}, {"z": 3}])


class PageTest(Base):
    """화면이 부르는 길: POST /api/llm/chat {stream: true} → 줄마다 JSON 하나."""
    def setUp(self):
        super().setUp()
        alm = launcher.AlmManager.__new__(launcher.AlmManager); alm.port = 1; alm.port_open = lambda: False
        alm.status = lambda: {"state": "stopped", "message": "", "alm_dir": True}
        h = type("H", (launcher.Handler,), {}); h.alm, h.aod, h.aic = alm, launcher.AodSite(None), launcher.AicSite(None)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(h, directory=str(launcher.HERE)))
        self.port = self.srv.server_address[1]
        h.allowed_origins, h.allowed_hosts = {f"http://127.0.0.1:{self.port}"}, {f"127.0.0.1:{self.port}"}
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (self.srv.shutdown(), self.srv.server_close()))

    def post(self, body):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("POST", "/api/llm/chat", body=json.dumps(body), headers={"Content-Type": "application/json", "X-Web-Desktop": "1", "Origin": f"http://127.0.0.1:{self.port}"})
        r = c.getresponse()
        return c, r

    def test_the_page_gets_one_json_per_line(self):
        c, r = self.post({"system": LONG, "messages": TALK, "stream": True})
        self.assertEqual((r.status, r.getheader("Content-Type"), r.getheader("Content-Length")), (200, "application/x-ndjson; charset=utf-8", None))
        lines = [json.loads(x) for x in r.read().decode("utf-8").splitlines()]; c.close()
        self.assertEqual("".join(x["d"] for x in lines[:-1]), '{"final": "과전류 보호는 SWE1-SAFE-0049"}')
        self.assertEqual((lines[-1]["ok"], lines[-1]["text"], lines[-1]["usage"]["cache_read"]), (True, '{"final": "과전류 보호는 SWE1-SAFE-0049"}', 7000))
        # stream 을 달라고 하지 않으면 예전처럼 JSON 하나
        c, r = self.post({"system": LONG, "messages": TALK})
        out = json.loads(r.read()); c.close()
        self.assertEqual((r.getheader("Content-Type"), out["text"]), ("application/json; charset=utf-8", "한꺼번에"))
        # 오류도 한 줄로 (화면이 같은 꼴로 읽음)
        Llm.mode = "too_long"
        c, r = self.post({"system": LONG, "messages": TALK, "stream": True})
        lines = [json.loads(x) for x in r.read().decode("utf-8").splitlines()]; c.close()
        self.assertEqual((len(lines), lines[0]["ok"], lines[0]["status"]), (1, False, 400))

    def test_closing_the_page_side_stops_the_llm_server(self):
        Llm.mode = "slow"
        c, r = self.post({"system": LONG, "messages": TALK, "stream": True})
        self.assertTrue(json.loads(r.readline())["d"])
        r.close(); c.close()                           # 중지를 누름 (브라우저가 연결을 끊음)
        for _ in range(100):
            if Llm.wrote:
                break
            time.sleep(0.05)
        self.assertTrue(Llm.wrote and Llm.wrote[0] < 150, Llm.wrote)


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------- 화면 쪽 (index.html 의 ASSISTANT-CORE · LLM)
import shutil      # noqa: E402
import subprocess  # noqa: E402
import tempfile    # noqa: E402

from test_assistant import HTML, core_js  # noqa: E402

CORE_CASES = r"""
const out = {};
const eq = (name, v) => { out[name] = v; };
const APPS = ["alm", "aod", "aic", "diag", "dfmea", "safety", "tas", "gitstudio", "meet", "voice", "browser"];
// 지침: 늘 쓰는 에이전트만 자세히, 나머지는 이름만
{
  const lean = asstSystemPrompt(APPS), full = asstSystemPrompt(APPS, { full: true });
  eq("sizes", { lean: lean.length, full: full.length });
  eq("names", Object.keys(ASST_TOOLS).filter(n => !lean.includes(n)));                       // 이름은 모두 있어야 함
  eq("detail", { alm: lean.includes(ASST_TOOLS["alm.find"].desc), desktop: lean.includes(ASST_TOOLS["desktop.undo"].desc), aod: lean.includes(ASST_TOOLS["aod.goto"].desc), full_aod: full.includes(ASST_TOOLS["aod.goto"].desc) });
  eq("brief", asstAgentBrief(ASST_AGENTS.find(a => a.id === "diag")).split("\n").slice(2));
  eq("rule", [lean.includes("desktop.tools 로 먼저 읽습니다"), full.includes("desktop.tools 로 먼저 읽습니다"), lean === asstSystemPrompt(APPS)]);
  const note = asstToolsNote(["diag", "aod"], APPS);
  eq("note", { head: note.split("\n")[0], has: [ASST_TOOLS["aod.goto"].desc, ASST_TOOLS["diag.edit"].desc, ASST_TOOLS["dfmea.row"].desc].map(d => note.includes(d)), tool: note.startsWith("[도구") });
  eq("all_in_notes", Object.values(ASST_TOOLS).filter(t => !lean.includes(t.desc) && !asstToolsNote(ASST_AGENTS.map(a => a.id), APPS).includes(t.desc)).map(t => t.name));
}
// 어느 툴의 설명이 필요한가
{
  const need = (t, convo, open) => asstNeeds(t, convo, open).join(",");
  eq("needs", {
    alm: need("과전류 보호 요구사항 찾아줘"), aod: need("U3 가 PCB 어디에 있는지 보여줘"), aic: need("SWE3-0001 코드 창 열어줘"), diag: need("vbat.uv 임계값이 얼마야"),
    two: need("DFMEA-OPU-014 의 FTTI 를 진단 임계에 넣어줘"), safety: need("SG-01 의 ASIL 알려줘"), tas: need("TRACE32 실행 결과 알려줘"), utit: need("커버리지 알려줘"), tests: need("시험 결과 ALM에 보내줘"), git: need("방금 바꾼 것 커밋해줘"),
    meet: need("오늘 회의 정리해줘"), voice: need("받아쓴 것 요약해줘"), name: need("AllInOneDesign 에서 지금 뭐 하고 있어?"), tool: need("aic.summary 불러줘"),
    open: need("이거 뭐야", [], app => app === "safety"), throws: need("이거 뭐야", [], () => { throw new Error("x"); }),
    used: need("그 값 5로 바꿔줘", [{ role: "user", kind: "tool", agent: "diag", content: "[도구 결과] {}" }, { role: "user", kind: "tool", agent: "alm", content: "[도구 결과] {}" }]),
  });
  const convo = [{ role: "user", content: "q" }, { role: "user", kind: "note", content: asstToolsNote(["aod", "diag"], APPS) }, { role: "user", kind: "tool", content: "[쓰는 법: tas]" }, { role: "user", content: "[쓰는 법: meet]" }];
  eq("taught", [...asstTaught(convo)]);                                                       // 화면이 붙인 것(note)만. 도구 결과나 사용자 말에 같은 글이 있어도 아님
}
// 만들어지는 중인 답
{
  const whole = '```json\n{"plan": [{"do": "찾기 \\"A\\"", "after": []}, {"do": "고치기", "after": [1]}], "step": 1, "say": "ECU ALM 에서 \\"과전류\\" 를 찾는 중\\n(본문까지)", "tool": "alm.find", "args": {"q": "과전류 {보호}", "say": "아님"}}\n```';
  const at = k => asstPeek(whole.slice(0, whole.indexOf(k)));
  eq("peek", { none: asstPeek(""), junk: asstPeek("생각 중"), open: asstPeek("{"), plan: at('"do": "고치기"'), say: at("(본문까지)"), all: asstPeek(whole) });
  const fin = '{"final": "**SWE1-SAFE-0049** 입니다.\\n| 표 | \\u00e9 \\ud83d\\ude00 |", "more": "근거: {1}", "calc": ["1 + 1 = 2"]}';
  let grows = true, last = "";
  for (let i = 0; i <= fin.length; i++) { const p = asstPeek(fin.slice(0, i)); const f = p.final || ""; if (!f.startsWith(last.slice(0, Math.max(0, last.length - 1)))) grows = false; last = f; }
  eq("draft", ["**SWE1-SAFE-00", "**SWE1** 은 **확", "값은 *", "끝 **", "**a** b", ""].map(asstDraft));
  eq("peek_final", { grows, end: asstPeek(fin), half_escape: asstPeek('{"final": "a\\'), half_u: asstPeek('{"final": "a\\u00'), nested: asstPeek('{"args": {"final": "속"}, "say": "밖"}') });
}
// 토큰 수
{
  const u = asstUsage();
  eq("usage_none", [u.text(), (u.add(null), u.text()), (u.add({}), u.text())]);
  const v = asstUsage();
  v.add({ in: 1200, out: 300, cache_read: 0, cache_write: 9000 }); v.add({ in: 800, out: 260, cache_read: 9000, cache_write: 1500 }); v.add({ in: 400, out: 0, cache_read: 10500, cache_write: -5 });
  eq("usage", [v.text(), v.text(14.4), v.u]);
  const w = asstUsage(); w.add({ in: 50, out: 3, cache_read: 0, cache_write: 0 });
  eq("usage_plain", w.text(0.4));
}
(async () => {
  // 요청에 나온 툴의 설명은 요청 앞에 붙고, 아닌 툴은 비서가 desktop.tools 로 읽음. 설명 없이 불러도 인자가 맞으면 실행하고 그때 붙임
  const run = async (text, script, { history = [], isOpen = () => false } = {}) => {
    const sent = [], events = [], ran = [];
    const convo = await asstRun({
      history: [...history, { role: "user", content: text }], apps: APPS, isOpen,
      ask: async (system, msgs) => { sent.push({ system, msgs: asstWire(msgs) }); return script.shift(); },
      exec: async (tool, args) => { ran.push(tool); return { ok: true, id: "vbat.uv", threshold: "6.1 V", _summary: "읽음" }; },
      confirm: async () => true, on: ev => events.push(ev),
    });
    return { convo, sent, events, ran };
  };
  const heads = c => c.filter(m => m.role === "user").map(m => [m.kind || "", String(m.content).slice(0, 14)]);
  const a = await run("vbat.uv 진단의 임계값 알려줘", ['{"say":"읽기","tool":"diag.detail","args":{"id":"vbat.uv"}}', '{"final":"6.1 V 입니다."}']);
  eq("pre", { heads: heads(a.convo), ran: a.ran, first: a.sent[0].msgs.map(m => m.role), same_system: a.sent.every(s => s.system === a.sent[0].system), lean: !a.sent[0].system.includes(ASST_TOOLS["diag.edit"].desc),
    told: a.sent[0].msgs[0].content.includes(ASST_TOOLS["diag.edit"].desc), grows: a.sent[1].msgs[0].content === a.sent[0].msgs[0].content, known: asstKnown(a.convo).tool.length });
  // 낱말로는 알 수 없는 요청: 비서가 읽고 부름. 같은 툴을 또 읽으면 이미 있다고만 함
  const b = await run("그거 다시 보여줘", ['{"say":"설명","tool":"desktop.tools","args":{"agents":["diag","safety"]}}', '{"say":"또","tool":"desktop.tools","args":{"agents":["diag"]}}', '{"say":"없는 툴","tool":"desktop.tools","args":{"agents":["nope"]}}', '{"say":"보기","tool":"diag.show","args":{"view":"list"}}', '{"final":"보여 드렸습니다."}']);
  eq("ask", { heads: heads(b.convo), ran: b.ran, steps: b.events.filter(e => e.type === "step").map(e => [e.tool, e.state, e.summary || ""]), notes: b.convo.filter(m => String(m.content).startsWith("[쓰는 법")).map(m => [m.kind, m.content.length > 500]), err: b.convo.find(m => String(m.content).startsWith("[도구 오류]"))?.content || "" });
  // 설명 없이 바로 부름: 인자가 맞으면 실행하고 그 툴의 설명을 붙임. 틀리면 실행하지 않고 설명을 붙임
  const c = await run("그거 다시 보여줘", ['{"say":"읽기","tool":"safety.state","args":{}}', '{"say":"틀림","tool":"dfmea.row","args":{"row":"x"}}', '{"final":"끝"}']);
  eq("direct", { heads: heads(c.convo), ran: c.ran });
  // 한꺼번에 읽기 안에서도
  const d = await run("그거 다시 보여줘", ['{"say":"한 번에","batch":[{"tool":"desktop.tools","args":{"agents":["aod"]}},{"tool":"alm.status","args":{}},{"tool":"safety.state","args":{}}]}', '{"final":"끝"}']);
  eq("batch", { heads: heads(d.convo), ran: d.ran });
  // 이어지는 대화: 앞에서 붙인 설명은 다시 붙이지 않고, 오래돼 대화에서 빠졌으면 다시 붙임
  const e = await run("그 진단 임계값 다시", ['{"final":"6.1 V"}'], { history: asstTrim(a.convo) });
  const old = [...Array.from({ length: 40 }, (_, i) => [{ role: "user", content: "질문 " + i }, { role: "assistant", content: '{"final":"답"}' }]).flat()];
  const f = await run("그 진단 임계값 다시", ['{"final":"6.1 V"}'], { history: asstTrim([...a.convo, ...old]) });
  eq("again", { kept: e.convo.filter(m => String(m.content).startsWith("[쓰는 법")).length, re: f.convo.filter(m => String(m.content).startsWith("[쓰는 법")).length, at_end: heads(f.convo).slice(-2).map(h => h[1].slice(0, 6)) });
  console.log(JSON.stringify(out));
})();
"""

LLM_CASES = r"""
LLM.mode = "launcher"; LLM.BUSY_WAIT = [0.01, 0.01];
const real = setTimeout; globalThis.setTimeout = (f, ms) => real(f, Math.min(ms, 5));
const enc = new TextEncoder();
// 줄마다 JSON 하나로 오는 답 (조각이 줄 가운데서 끊겨 와도 됨)
const stream = chunks => ({ headers: { get: () => "application/x-ndjson; charset=utf-8" }, body: { getReader() { let i = 0; return { read: async () => (i < chunks.length ? { done: false, value: enc.encode(chunks[i++]) } : { done: true }) }; } } });
const plain = j => ({ headers: { get: () => "application/json" }, json: async () => j });
const go = async (answers, opt = {}) => {
  const sent = [], texts = [], usage = [];
  globalThis.fetch = async (u, o) => { sent.push(JSON.parse(o.body)); return answers.shift(); };
  try { return { text: await LLM.chat("s", [{ role: "user", content: "a" }], 2000, { onText: t => texts.push(t), onUsage: x => usage.push(x), ...opt }), sent, texts, usage }; } catch (e) { return { error: e.message, sent, texts, usage }; }
};
const L = o => JSON.stringify(o) + "\n";
(async () => {
  const ok = L({ ok: true, text: '{"final":"가나"}', usage: { in: 5, out: 2, cache_read: 9, cache_write: 0 } });
  console.log(JSON.stringify({
    pieces: await go([stream([L({ d: '{"final":"' }) + L({ d: "가" }).slice(0, 4), L({ d: "가" }).slice(4) + L({ d: '나"}' }), ok])]),
    whole: await go([plain({ ok: true, text: "한꺼번에" })]),                              // 예전 런처 · 로그인 요구처럼 JSON 하나로 답한 경우
    off: await go([plain({ ok: true, text: "t" })], { onText: null }),                     // onText 가 없으면 stream 을 달라고 하지 않음
    broken: await go([stream([L({ d: "앞" })]), stream([L({ d: "다시" }), L({ ok: true, text: "다시" })])]),      // 도중에 끊김: 기다렸다 다시 보내고, 앞에 받던 글은 지움
    busy: await go([stream([L({ d: "앞" }), L({ ok: false, busy: true, error: "LLM 서버 오류: Overloaded" })]), stream([ok])]),
    cut: await go([stream([L({ d: "{" }), L({ ok: true, text: "{", cut: true })]), stream([ok])]),
    bad: await go([stream([L({ ok: false, error: "키 없음" })])]),
  }));
})();
"""


@unittest.skipUnless(shutil.which("node"), "Node.js 가 없음")
class PageSideTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "core.js"
            f.write_text(core_js() + "\n" + CORE_CASES, encoding="utf-8")
            r = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise AssertionError(r.stderr[-3000:])
        cls.o = json.loads(r.stdout)

    def test_the_instruction_carries_only_what_is_always_used(self):
        o = self.o
        self.assertLess(o["sizes"]["lean"], o["sizes"]["full"] * 0.65, o["sizes"])                # 지침이 1/3 넘게 줄어듦
        self.assertEqual(o["names"], [])                                                          # 도구 이름은 하나도 빠지지 않음 (계획을 세울 수 있게)
        self.assertEqual(o["detail"], {"alm": True, "desktop": True, "aod": False, "full_aod": True})
        self.assertEqual(o["brief"], ["- 읽기: diag.state · diag.detail · diag.conditions", "- 보기: diag.show · diag.save", "- 바꾸기: diag.load · diag.edit · diag.inhibit · diag.to_alm"])
        self.assertEqual(o["rule"], [True, False, True])                                          # 같은 앱 목록이면 늘 같은 글 (캐시가 맞게)
        self.assertEqual(o["note"], {"head": "[쓰는 법: aod · diag]", "has": [True, True, False], "tool": False})
        self.assertEqual(o["all_in_notes"], [])                                                   # 지침에서 뺀 설명은 모두 붙일 수 있음

    def test_which_tools_a_request_needs(self):
        n = self.o["needs"]
        self.assertEqual((n["alm"], n["aod"], n["aic"], n["diag"], n["safety"], n["tas"], n["git"], n["meet"], n["voice"]), ("", "aod", "aic", "diag", "safety", "tas", "gitstudio", "meet", "voice"))
        self.assertEqual((n["utit"], n["tests"]), ("utit", "utit,tas"))                            # 어느 시험인지 말하지 않으면 두 시험 툴을 모두 알려 줌
        self.assertEqual(set(n["two"].split(",")), {"diag", "dfmea", "safety"})                   # FTTI 는 세 툴의 말
        self.assertEqual((n["name"], n["tool"], n["open"], n["throws"], n["used"]), ("aod", "aic", "safety", "", "diag"))
        self.assertEqual(self.o["taught"], ["desktop", "alm", "aod", "diag"])

    def test_text_shows_while_it_is_being_written(self):
        p = self.o["peek"]
        self.assertEqual((p["none"], p["junk"], p["open"]), ({}, {}, {}))
        self.assertEqual(p["plan"], {"plan": True})
        self.assertEqual(p["say"], {"plan": True, "say": 'ECU ALM 에서 "과전류" 를 찾는 중\n'})
        self.assertEqual(p["all"], {"plan": True, "say": 'ECU ALM 에서 "과전류" 를 찾는 중\n(본문까지)', "tool": "alm.find"})    # args 안의 say 는 아님
        f = self.o["peek_final"]
        self.assertTrue(f["grows"])
        self.assertEqual(f["end"], {"final": "**SWE1-SAFE-0049** 입니다.\n| 표 | é 😀 |", "more": "근거: {1}"})
        self.assertEqual((f["half_escape"], f["half_u"], f["nested"]), ({"final": "a"}, {"final": "a"}, {"say": "밖"}))
        self.assertEqual(self.o["draft"], ["SWE1-SAFE-00", "**SWE1** 은 확", "값은 ", "끝 ", "**a** b", ""])            # 닫히지 않은 굵게 표시는 빼고 보임

    def test_what_a_request_cost(self):
        self.assertEqual(self.o["usage_none"], ["", "", ""])
        text, timed, u = self.o["usage"]
        self.assertEqual(u, {"calls": 3, "in": 2400, "out": 560, "cache_read": 19500, "cache_write": 10500})
        self.assertEqual(text, "AI 3번 · 입력 32,400토큰 (60% 는 캐시에서 읽음) · 출력 560토큰")
        self.assertEqual(timed, text + " · 14초")
        self.assertEqual(self.o["usage_plain"], "AI 1번 · 입력 50토큰 · 출력 3토큰")

    def test_tool_help_arrives_with_the_request(self):
        pre = self.o["pre"]
        self.assertEqual(pre["heads"], [["note", "[쓰는 법: diag]\n아"], ["", "vbat.uv 진단의 임계"], ["tool", "[도구 결과] {\"ok\":"]])
        self.assertEqual((pre["ran"], pre["first"]), (["diag.detail"], ["user", "user"]))         # 설명, 그다음 요청 (런처가 한 말로 이어 보냄)
        self.assertEqual((pre["same_system"], pre["lean"], pre["told"], pre["grows"]), (True, True, True, True))    # 지침은 그대로, 앞에 보낸 말도 그대로
        self.assertEqual(pre["known"], 1)                                                         # 붙인 설명의 예시 값은 근거가 아님

    def test_the_assistant_reads_help_it_was_not_given(self):
        ask = self.o["ask"]
        self.assertEqual(ask["ran"], ["diag.show"])                                               # 설명 읽기는 실행할 것이 없음
        self.assertEqual(ask["steps"][:2], [["desktop.tools", "done", "도구 15개"], ["desktop.tools", "done", "이미 알고 있음"]])
        self.assertEqual(ask["steps"][2][:2], ["desktop.tools", "refused"]); self.assertIn("nope 는 없음", ask["err"]); self.assertIn("aod, aic, diag", ask["err"])
        self.assertEqual(ask["notes"], [["note", True], ["note", False]])
        d = self.o["direct"]
        self.assertEqual(d["ran"], ["safety.state"])                                              # 인자가 맞으면 그대로 실행
        self.assertEqual([h[1][:12] for h in d["heads"]], ["그거 다시 보여줘", "[도구 결과] {\"ok", "[쓰는 법: safet", "[쓰는 법: dfmea", "[도구 오류] 실행하지"][:5])
        b = self.o["batch"]
        self.assertEqual(b["ran"], ["alm.status", "safety.state"])
        self.assertEqual(sum(h[1].startswith("[쓰는 법") for h in b["heads"]), 2)
        again = self.o["again"]
        self.assertEqual((again["kept"], again["re"]), (1, 1))                                    # 이미 있으면 한 번만, 대화에서 빠졌으면 다시
        self.assertEqual(again["at_end"], ["[쓰는 법:", "그 진단 임"])                             # 다시 붙일 때도 요청 바로 앞에

    def test_the_page_reads_the_answer_line_by_line(self):
        a = HTML.index("const LLM = {")
        js = "const IS_LOCAL = true;\n" + HTML[a:HTML.index("\n};", a) + 3] + LLM_CASES
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        o = json.loads(r.stdout)
        p = o["pieces"]
        self.assertEqual((p["text"], p["texts"], p["usage"]), ('{"final":"가나"}', ["", '{"final":"', '{"final":"가', '{"final":"가나"}'], [{"in": 5, "out": 2, "cache_read": 9, "cache_write": 0}]))
        self.assertIs(p["sent"][0]["stream"], True)
        self.assertEqual((o["whole"]["text"], o["whole"]["texts"]), ("한꺼번에", [""]))
        self.assertEqual((o["off"]["text"], "stream" in o["off"]["sent"][0]), ("t", False))
        self.assertEqual((o["broken"]["text"], o["broken"]["texts"], len(o["broken"]["sent"])), ("다시", ["", "앞", "", "", "다시"], 2))
        self.assertEqual((o["busy"]["text"], len(o["busy"]["sent"]), o["busy"]["texts"][:3]), ('{"final":"가나"}', 2, ["", "앞", ""]))
        self.assertEqual((o["cut"]["text"], [s["max_tokens"] for s in o["cut"]["sent"]]), ('{"final":"가나"}', [2000, 8000]))
        self.assertEqual((o["bad"]["error"], len(o["bad"]["sent"])), ("키 없음", 1))
