"""AI 비서가 AllInOneDesign 설계를 ECU ALM 에 보낼 때 변경 요청(CR) 사유를 함께 싣는지.

- aod.send 의 reason 인자: 정해진 낱말만 받고, 빼면 자동(ASIL 항목이면 안전)
- 미리 보기 카드에 그 사유가 보이고, 승인한 뒤 보내는 요청에도 같은 사유가 감
"""
from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
NODE = shutil.which("node")

SCRIPT = r"""
const vm = require('node:vm'), { src } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const asks = [], out = {};
const Bridge = { ask: async (app, op, args) => { asks.push([app, op, args === undefined ? null : args]);
  const reason = args && args.reason ? ({ customer: '고객 요구 변경', safety: '안전' }[args.reason] || args.reason) : '자동 (ASIL 항목이면 안전, 아니면 내부 개선)';
  const conflicts = [{ block: 'HWE2-0001', title: 'MCU', alm: 'Infineon OTHER', design: 'Infineon TC364' }];
  return { part_conflicts: conflicts, part_choice: args && args.overwrite ? '설계 값으로 덮어씀' : 'ECU-ALM 값 유지 (충돌로 남음)', to: 'DADU', parts: 2, nets: 1, analyses: 0, blocks_without_parts: [], parts_without_block: 0, diags: [], rev: 'r-' + reason, reason, revision: 'r4 CR-2 → ECU-ALM CR-4', unchanged: false }; } };
const ctx = vm.createContext({ console, JSON, Object, Math, String, Promise, Error, Bridge, asstSends: async () => 0, asstSent: async () => null, asstAlmRefresh() {}, asstDiagSwap: () => [], asstJSON: async () => null, asstQ: () => '' });
vm.runInContext(src + ';globalThis.E = ASST_EXEC; globalThis.P = ASST_PREVIEW;', ctx);
(async () => {
  const auto = await ctx.P['aod.send']({}); out.auto = [auto.lines.find(l => l.includes('사유')), auto.ctx.reason, asks.at(-1)[2]];
  const cust = await ctx.P['aod.send']({ reason: 'customer' }); out.cust = [cust.lines.find(l => l.includes('사유')), cust.ctx.reason, asks.at(-1)[2]];
  out.auto2 = (await ctx.P['aod.send']({ reason: 'auto' })).ctx.reason;
  out.revision = auto.lines.find(l => l.startsWith('보낼 리비전'));
  const ow = await ctx.P['aod.send']({ overwrite: 'yes' }); out.ow = [ow.lines.filter(l => l.includes('부품 번호')), ow.ctx.overwrite, asks.at(-1)[2]];
  out.keep = auto.lines.filter(l => l.includes('부품 번호'));
  await ctx.E['aod.send']({}, null, ow.ctx); out.sent_ow = asks.at(-1)[2];
  await ctx.E['aod.send']({}, null, cust.ctx); out.sent = asks.at(-1)[2];
  await ctx.E['aod.send']({}, null, auto.ctx); out.sent_auto = asks.at(-1)[2];
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
"""


class SpecTest(unittest.TestCase):
    def test_reason_is_an_optional_word_from_the_list(self):
        line = next(l for l in HTML.splitlines() if '{ name: "aod.send"' in l)
        self.assertIn('reason: "one:auto|customer|problem|internal|safety|security|regulation?"', line)
        self.assertIn("말하지 않았으면 빼서 auto", line)
        self.assertIn("마지막으로 승인한 리비전만 가고", line)
        self.assertIn('overwrite: "one:yes|no?"', line)
        self.assertIn("덮어쓰라고 했을 때만 yes", line)


@unittest.skipUnless(NODE, "node 가 없음")
class SendTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        a, c = HTML.index("const ASST_EXEC = {"), HTML.index("// ECU ALM 에이전트에게 맡기고")
        r = subprocess.run([NODE, "-e", SCRIPT], input=json.dumps({"src": HTML[a:c]}), capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert r.returncode == 0, r.stderr[-3000:]
        cls.o = json.loads(r.stdout)

    def test_the_card_says_the_reason_and_the_send_carries_it(self):
        o = self.o
        self.assertEqual(o["auto"], ["변경 요청을 열면 적을 사유: 자동 (ASIL 항목이면 안전, 아니면 내부 개선)", "", {}])
        self.assertEqual(o["cust"], ["변경 요청을 열면 적을 사유: 고객 요구 변경", "customer", {"reason": "customer"}])
        self.assertEqual(o["auto2"], "")
        self.assertEqual(o["revision"], "보낼 리비전: r4 CR-2 → ECU-ALM CR-4 (마지막으로 승인한 설계)")
        self.assertEqual(o["sent"], {"expect": "r-고객 요구 변경", "reason": "customer"})
        self.assertEqual(o["keep"], ["ECU ALM 에서 바뀐 부품 번호: HWE2-0001 MCU — ECU ALM Infineon OTHER / 설계 Infineon TC364", "부품 번호: ECU-ALM 값 유지 (충돌로 남음)"])
        self.assertEqual(o["ow"], [["ECU ALM 에서 바뀐 부품 번호: HWE2-0001 MCU — ECU ALM Infineon OTHER / 설계 Infineon TC364", "부품 번호: 설계 값으로 덮어씀"], True, {"overwrite": True}])
        self.assertEqual(o["sent_ow"]["overwrite"], True)                                                       # the choice on the approved card goes with the send       # the reason shown on the card that was approved
        self.assertEqual(o["sent_auto"], {"expect": "r-자동 (ASIL 항목이면 안전, 아니면 내부 개선)", "reason": ""})


if __name__ == "__main__":
    unittest.main()
