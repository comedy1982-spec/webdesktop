"""ECU ALM windows in the web desktop: a window ECU ALM opens (an item, an ASPICE stage …) is tied to the desktop like
the main ECU ALM window, so its page can open further windows (alm.window) and say which stage it shows (alm.title: the
stage name and colour on its title bar and taskbar button). Runs the desktop's Bridge code from index.html in Node with a
stand-in window manager; skipped when Node is not installed."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "index.html").read_text(encoding="utf-8")
NODE = shutil.which("node")

SCRIPT = r"""
const vm = require('vm');
const src = require('fs').readFileSync(0, 'utf8');
const calls = [];
const frame = src => ({ src, contentWindow: {}, addEventListener() {} });
const WM = { wins: new Map(), n: 100,
  openFrame(o) { const pid = this.n++; this.wins.set(pid, { pid, app: 'frame' }); calls.push(['frame', o]);
                 if (o.bridge) ctx.Bridge.attach(pid, 'almwin', frame(o.url), o.bridge);
                 return pid; },
  focus(pid) { calls.push(['focus', pid]); },
  setTitle(pid, t, c) { calls.push(['title', pid, t, c]); } };
const ctx = { WM, URL, console, addEventListener() {}, fetch: async () => ({ ok: false }) };
vm.createContext(ctx);
vm.runInContext(src + ';globalThis.Bridge = Bridge;', ctx);
const B = ctx.Bridge;
WM.wins.set(1, { pid: 1, app: 'alm' });
B.attach(1, 'alm', frame('http://localhost:8765/'), 'http://localhost:8765');
const main = B.frames.get(1);
B.handle(main, { type: 'alm.title', title: 'SWE.1 SW 요구사항', color: '#15803D' });
B.handle(main, { type: 'alm.title', title: 'x\u0007<b>y</b>' + 'z'.repeat(200), color: 'red;background:url(x)' });
B.handle(main, { type: 'alm.title', title: '', color: '' });
B.handle(main, { type: 'alm.window', path: '/#item=SWE1-PWR-0001', title: 'SWE1-PWR-0001', key: 'item_SWE1-PWR-0001', w: 720, h: 900 });
const win = B.frames.get(100);
B.handle(win, { type: 'alm.title', title: 'SWE1-PWR-0001 · SWE.1 SW 요구사항', color: '#15803D' });   // an item window tells its own stage
B.handle(win, { type: 'alm.window', path: '/#item=SYS2-PWR-0001', title: 'SYS2-PWR-0001', key: 'item_SYS2-PWR-0001' });   // and opens links in windows too
B.handle(win, { type: 'alm.window', path: 'https://evil.example/', key: 'x' });                    // not an ECU ALM screen
const other = { pid: 7, kind: 'aod', frame: frame('http://localhost:8000/aod/'), origin: 'http://localhost:8000' };
B.handle(other, { type: 'alm.title', title: 'not ALM', color: '#000000' });                       // only ECU ALM windows set titles this way
B.detach(100);
console.log(JSON.stringify({ calls, kinds: [...B.frames.values()].map(x => [x.pid, x.kind]) }));
"""


def bridge_source():
    start = HTML.index("const BRIDGE_ID")
    end = HTML.index("addEventListener(\"message\"", start)
    return HTML[start:end]


@unittest.skipUnless(NODE, "Node is not installed")
class AlmWindows(unittest.TestCase):
    def test_alm_windows_tell_their_stage(self):
        r = subprocess.run([NODE, "-e", SCRIPT], input=bridge_source(), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        calls = out["calls"]
        titles = [c for c in calls if c[0] == "title"]
        self.assertEqual(titles[0], ["title", 1, "SWE.1 SW 요구사항", "#15803D"])
        self.assertEqual(titles[1][3], "")                                   # not a colour: the usual title bar
        self.assertEqual(len(titles[1][2]), 120)
        self.assertNotIn("\u0007", titles[1][2])
        self.assertEqual(titles[2], ["title", 1, "", ""])                     # back to the window's own title
        self.assertEqual(titles[3], ["title", 100, "SWE1-PWR-0001 · SWE.1 SW 요구사항", "#15803D"])
        self.assertEqual(len(titles), 4)
        frames = [c[1] for c in calls if c[0] == "frame"]
        self.assertEqual([(f["url"], f["key"], f["bridge"]) for f in frames], [
            ("http://localhost:8765/#item=SWE1-PWR-0001", "alm:item_SWE1-PWR-0001", "http://localhost:8765"),
            ("http://localhost:8765/#item=SYS2-PWR-0001", "alm:item_SYS2-PWR-0001", "http://localhost:8765"),
        ])
        self.assertEqual(out["kinds"], [[1, "alm"], [101, "almwin"]])          # a closed window leaves the bridge

    def test_title_is_plain_text_and_frames_join_the_bridge(self):
        set_title = HTML[HTML.index("  setTitle(pid, text, color) {"):HTML.index("  close(pid) {")]
        self.assertIn(".textContent = ", set_title)
        self.assertNotIn("innerHTML", set_title)
        mount = HTML[HTML.index("function mountFrame("):HTML.index("function mountAlm(")]
        self.assertIn('Bridge.attach(opts.pid, "almwin", fr, opts.bridge)', mount)
        self.assertLess(mount.index("Bridge.attach"), mount.index("fr.src ="))   # tied before it loads, so it gets hello
        # the stage colour is a band along the top of the title bar, with the stage on a chip (text keeps its contrast in light and dark)
        self.assertTrue(re.search(r"\.win\.tinted\.active \.titlebar \{[^}]*box-shadow: inset 0 3px 0 var\(--tint\)", HTML))
        self.assertIn('chip.textContent = g && /^((SYS|SWE|HWE|VAL)\\.\\d|SUP|MAN)$/.test(g.label) ? g.label : "";', set_title)


if __name__ == "__main__":
    unittest.main()
