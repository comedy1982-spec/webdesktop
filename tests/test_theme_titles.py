"""화면 밝기와 단계 색.
- 작업 표시줄의 [화면] 단추: 밝게 · 어둡게 · 시스템 따라. hello {theme} 로 알리고, 바꾸면 모든 툴 창에 wd.theme {theme}
  툴 안의 밝기 단추는 wd.theme.set {theme} 로 부탁해 모든 창이 함께 바뀜. 툴의 첫 그림은 쿠키 aio_theme 로 맞춤
- ECU ALM · AllInOneDesign · AllInOneCode 창이 알려 준 제목과 단계 색 (alm.title · aod.title · aic.title) 을 그 창의 제목 표시줄에
- ECU ALM 창의 첫 화면이 워크벤치면 (alm.ready {dock: 1}) 창 모서리의 [↗ 새 탭]을 숨김
- shared/aio-theme.js: 모든 툴이 함께 쓰는 밝기 규칙의 원본. 각 저장소의 사본이 이것과 같은지 (그 폴더를 찾을 때만)
- shared/aio-stages.js: 네 툴이 함께 쓰는 단계 색의 원본. 각 저장소의 사본이 이것과 같은지 (그 폴더를 찾을 때만)
index.html 의 코드를 Node 로 돌려 확인합니다 (Node 가 없으면 건너뜀).
python -m unittest discover -s tests
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
SHARED = HERE / "shared" / "aio-stages.js"
THEME = HERE / "shared" / "aio-theme.js"

HARNESS = r"""
const src = require('fs').readFileSync(process.argv[1], 'utf8');
const a = src.indexOf('const BRIDGE_ID'), b = src.indexOf('addEventListener("message"', a);
const out = { sent: [], titles: [], stored: {}, root: {}, tabs: {} };
const WM = { wins: new Map([[1, { pid: 1, app: 'aod' }], [2, { pid: 2, app: 'aic' }], [3, { pid: 3, app: 'alm' }], [4, { pid: 4, app: 'almwin' }]]),
             focus() {}, open() { return 9; }, setTitle(pid, t, c) { out.titles.push([pid, t, c]); } };
const store = { get: (k, d) => (k in out.stored ? out.stored[k] : d), set: (k, v) => { out.stored[k] = v; return true; } };
const document = { documentElement: { dataset: out.root }, getElementById: () => null };
const code = src.slice(a, b) + `
for (const [pid, kind, ready] of [[1, 'aod', true], [2, 'aic', true], [3, 'alm', true], [4, 'almwin', false]])
  Bridge.frames.set(pid, { pid, kind, frame: { contentWindow: { postMessage: m => out.sent.push([kind, m]) },
    parentElement: { querySelector: q => q === '.almtab' && kind === 'alm' ? out.tabs : null } }, origin: 'x', ready });
const steps = JSON.parse(process.argv[2]);
return (async () => {
  for (const s of steps) {
    if (s.handle) Bridge.handle(Bridge.frames.get(s.handle), s.msg);
    if (s.theme) Theme.set(s.theme);
    if (s.hello) { Bridge.aiReady = false; await Bridge.hello(Bridge.frames.get(s.hello)); }
  }
})();
`;
new Function('WM', 'store', 'document', 'out', code)(WM, store, document, out).then(() => process.stdout.write(JSON.stringify({ ...out, cookie: document.cookie })));
"""


@unittest.skipUnless(NODE, "node 가 없음")
class ThemeAndTitleTest(unittest.TestCase):
    def run_desktop(self, steps):
        r = subprocess.run([NODE, "-e", HARNESS, str(HERE / "index.html"), json.dumps(steps)], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_each_tool_colours_its_own_window(self):
        out = self.run_desktop([
            {"handle": 1, "msg": {"wd": 1, "type": "aod.title", "title": "AllInOneDesign · 회로 (HWE.2)", "color": "#C2410C"}},
            {"handle": 2, "msg": {"wd": 1, "type": "aic.title", "title": "AllInOneCode\n· 코드", "color": "#4D7C0F"}},
            {"handle": 3, "msg": {"wd": 1, "type": "alm.title", "title": "SWE.1", "color": "red;background:url(x)"}},
            {"handle": 4, "msg": {"wd": 1, "type": "alm.title", "title": "HWE.2 항목", "color": "#991B1B"}},
            # a window can only name itself with its own kind of message
            {"handle": 1, "msg": {"wd": 1, "type": "alm.title", "title": "x", "color": "#000000"}},
            {"handle": 3, "msg": {"wd": 1, "type": "aod.title", "title": "x", "color": "#000000"}},
        ])
        self.assertEqual(out["titles"], [
            [1, "AllInOneDesign · 회로 (HWE.2)", "#C2410C"],
            [2, "AllInOneCode · 코드", "#4D7C0F"],
            [3, "SWE.1", ""],
            [4, "HWE.2 항목", "#991B1B"],
        ])

    def test_the_workbench_has_the_corner_of_its_window(self):
        ready = lambda pid, **m: {"handle": pid, "msg": {"wd": 1, "type": "alm.ready", "ask": 1, **m}}
        self.assertEqual(self.run_desktop([ready(3, dock=1)])["tabs"], {"hidden": True})
        self.assertEqual(self.run_desktop([ready(3, dock=1), ready(3)])["tabs"], {"hidden": False})      # back on the existing screen
        self.assertEqual(self.run_desktop([ready(4, dock=1)])["tabs"], {})                               # a window that has no such link

    def test_theme_goes_with_hello_and_to_every_window_when_changed(self):
        out = self.run_desktop([{"hello": 2}, {"theme": "dark"}, {"theme": "purple"}, {"hello": 1}, {"theme": "system"}])
        self.assertEqual(out["stored"], {"webdesktop.theme": "system"})
        self.assertNotIn("theme", out["root"])
        sent = [[k, m["type"], m.get("theme")] for k, m in out["sent"]]
        self.assertEqual(sent, [
            ["aic", "hello", "system"],
            ["aod", "wd.theme", "dark"], ["aic", "wd.theme", "dark"], ["alm", "wd.theme", "dark"], ["almwin", "wd.theme", "dark"],   # also a window that has not answered yet
            ["aod", "hello", "dark"],
            ["aod", "wd.theme", "system"], ["aic", "wd.theme", "system"], ["alm", "wd.theme", "system"], ["almwin", "wd.theme", "system"],
        ])
        self.assertTrue(out["cookie"].startswith("aio_theme=system;"), out["cookie"])      # the first paint of every tool, on any port
        self.assertNotIn("ai", out["sent"][0][1])          # AllInOneCode still gets no AI in hello

    def test_the_button_of_a_tool_changes_every_window(self):
        ask = lambda t: {"handle": 1, "msg": {"wd": 1, "type": "wd.theme.set", "theme": t}}
        out = self.run_desktop([ask("dark"), ask("purple"), ask(None)])
        self.assertEqual(out["stored"], {"webdesktop.theme": "dark"})
        self.assertEqual(out["root"].get("theme"), "dark")
        self.assertEqual([[k, m["type"], m["theme"]] for k, m in out["sent"]], [[k, "wd.theme", "dark"] for k in ("aod", "aic", "alm", "almwin")])

    def test_the_built_in_apps_follow_too(self):
        html = (HERE / "index.html").read_text(encoding="utf-8")
        for name in (".calc", ".calc .disp", ".memo .list", ".term", ".sheet"):       # these had the colours of one mode only
            rule = re.search(r"\n\s*" + re.escape(name) + r" \{([^}]*)\}", html)
            self.assertRegex(rule.group(1), r"background: var\(--wd-", name)

    def test_tool_frames_take_the_theme_background(self):
        html = (HERE / "index.html").read_text(encoding="utf-8")
        frames = re.findall(r"<iframe[^>]*style=\"[^\"]*\"", html)
        tool_frames = [f for f in frames if "100%" in f]
        self.assertEqual(len(tool_frames), 13, tool_frames)          # UT/IT Studio, ALM, frame windows, the two AllInOne tools, diagnostic thresholds, EOL Studio, safety analysis, voice, meeting, SW DFMEA, GitStudio, MISRA C, TestAutoStudio
        self.assertTrue(all("background:var(--aio-bg)" in f for f in tool_frames), tool_frames)
        self.assertIn(':root[data-theme="dark"] { --aio-bg:', html)
        self.assertIn('<button id="theme"', html)


def _contrast_with_white(h: str) -> float:
    def lin(c: float) -> float:
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(int(h[i:i + 2], 16)) for i in (1, 3, 5))
    return 1.05 / (0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05)


class SharedStagesTest(unittest.TestCase):
    def test_palette_is_readable_and_distinct(self):
        src = SHARED.read_text(encoding="utf-8")
        colors = dict(re.findall(r"(\w+):'(#[0-9A-Fa-f]{6})'", re.search(r"var colors=\{(.*?)\};", src, re.S).group(1)))
        tools = dict(re.findall(r"(\w+):'(#[0-9A-Fa-f]{6})'", re.search(r"var tools=\{(.*?)\};", src, re.S).group(1)))
        self.assertTrue({"SYS3", "HWE2", "SWE3"} <= set(colors))
        self.assertEqual(len({c.lower() for c in colors.values()}), len(colors))
        self.assertEqual(set(tools), {"alm", "aod", "aic"})
        low = {k: c for k, c in {**colors, **tools}.items() if _contrast_with_white(c) < 4.5}
        self.assertFalse(low, low)
        self.assertRegex(src, r"if\(typeof module!=='undefined'\)module\.exports=[^;]+;")  # AllInOneDesign's build strips this line

    def test_copies_in_the_other_repositories_match(self):
        sys.path.insert(0, str(HERE))
        import launcher
        copies = {
            "ECU ALM": (launcher.find_alm_dir(None), "ecualm/web/js/00-aio-stages.js"),
            "AllInOneDesign": (launcher.find_aod_dir(None), "src/app/aio-stages.js"),
            "AllInOneCode": (launcher.find_aic_dir(None), "web/aio-stages.js"),
        }
        found = {k: Path(d) / rel for k, (d, rel) in copies.items() if d and (Path(d) / rel).exists()}
        if not found:
            self.skipTest("다른 저장소 폴더를 찾지 못함 (ECUALM_DIR · AOD_DIR · AIC_DIR)")
        want = SHARED.read_bytes()
        for name, p in found.items():
            self.assertEqual(p.read_bytes(), want, f"{name} 의 {p} 가 shared/aio-stages.js 와 다름: 원본을 그대로 복사하세요")



# where each repository keeps its copy of shared/aio-theme.js. True: the page holds the text of the file inside itself
THEME_COPIES = {
    "ECU ALM": ("alm", {"ecualm/web/aio-theme.js": False}),
    "AllInOneDesign": ("aod", {"src/app/aio-theme.js": False, "dist/index.html": True, "dist/diagtool.html": True}),
    "AllInOneCode": ("aic", {"web/aio-theme.js": False}),
    "DiagStudio": ("diag", {"web/aio-theme.js": False, "dist/index.html": True}),
    "EOL Studio": ("eol", {"web/aio-theme.js": False, "dist/index.html": True}),
    "안전 분석": ("safety", {"web/index.html": True, "web/vehicle.html": True}),
    "음성 기록": ("voice", {"aio-theme.js": False}),
    "회의": ("meet", {"public/js/aio-theme.js": False}),
    "SW DFMEA": ("dfmea", {"swdfmea/web/aio-theme.js": False}),
    "GitStudio": ("gitstudio", {"gitstudio/web/aio-theme.js": False}),
    "MISRA C": ("misra", {"misrac_checker/web/aio-theme.js": False}),
    "UT/IT Studio": ("utit", {"static/aio-theme.js": False}),
    "TestAutoStudio": ("tas", {"swts_aio_theme.js": False}),
}


class SharedThemeTest(unittest.TestCase):
    def test_copies_in_the_other_repositories_match(self):
        sys.path.insert(0, str(HERE))
        import launcher
        want, found = THEME.read_text(encoding="utf-8"), 0
        self.assertRegex(want, r"^/\* AllInOne 밝기 \(version \d+\)")
        for name, (key, copies) in THEME_COPIES.items():
            got = getattr(launcher, f"find_{key}_dir")(None)
            d = got[0] if isinstance(got, tuple) else got
            if not d:
                continue
            for rel, inside in copies.items():
                with self.subTest(name, file=rel):
                    p = Path(d) / rel
                    if not p.exists():
                        self.fail(f"{name} 에 {rel} 가 없음: shared/aio-theme.js 를 복사하고 <head> 에서 부르세요")
                    text = p.read_text(encoding="utf-8")
                    found += 1
                    if inside:
                        self.assertIn(want.strip(), text, f"{name} 의 {rel} 안에 든 밝기 규칙이 원본과 다름: 다시 만드세요")
                    else:
                        self.assertEqual(text, want, f"{name} 의 {rel} 가 shared/aio-theme.js 와 다름: 원본을 그대로 복사하세요")
        if not found:
            self.skipTest("다른 저장소 폴더를 찾지 못함")


if __name__ == "__main__":
    unittest.main()
