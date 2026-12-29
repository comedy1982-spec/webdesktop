"""EOL 스튜디오(eol-studio)를 /eol/ 로 제공하고, 화면이 ECU ALM 의 요구사항과 받아 둔 설계 결과를 읽게 함 — launcher.py, index.html.

python -m unittest discover -s tests
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import launcher  # noqa: E402
import make_package  # noqa: E402
import suite_sync  # noqa: E402


class EolSiteTest(unittest.TestCase):
    def test_only_the_built_page(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td) / "eol-studio"
            for name in ("dist/index.html", "src/eolrules.js", "package.json"):
                (d / name).parent.mkdir(parents=True, exist_ok=True); (d / name).write_text("x")
            site = launcher.EolSite(d)
            self.assertEqual(site.status(), {"found": True, "eol_dir": str(d), "url": "/eol/"})
            self.assertEqual(site.file("/eol/"), d / "dist" / "index.html")
            for bad in ("/eol/package.json", "/eol/src/eolrules.js", "/eol/../package.json", "/eol/%2e%2e/package.json"):
                self.assertIsNone(site.file(bad), bad)
            with mock.patch.object(launcher, "HERE", Path(td) / "webdesktop"), mock.patch.object(launcher, "load_config", return_value={}):
                self.assertEqual(launcher.find_eol_dir(None), d.resolve())                        # found next to webdesktop
            self.assertFalse(launcher.EolSite(None).status()["found"])
            self.assertFalse(launcher.EolSite(None).set_dir(td)["ok"])

    def test_the_launcher_reads_the_design_from_the_alm(self):
        src = (ROOT / "launcher.py").read_text(encoding="utf-8")
        for part in ('if path == "/alm/hwpkg/design":', '"GET", "/api/hwpkg/design", cookie, project', 'if path == "/api/eol/status":', 'if path == "/api/eol/config":'):
            self.assertIn(part, src)
        self.assertNotIn("/alm/hwpkg/design", src.split("routes = {")[1].split("}")[0])        # 읽기만: 보내는 길은 없음

    def test_the_desktop_has_the_window(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for part in ('eol: { name: "EOL 스튜디오"', "function mountEol(", "/api/eol/status", 'class="eolframe"', 'Bridge.attach(opts.pid, "eol"',
                     'd.type === "eol.ready"', 'd.type === "eol.open-alm" && id(d.id)', "eol: []"):
            self.assertIn(part, html)

    def test_it_is_fetched_and_packaged_with_the_suite(self):
        self.assertEqual(suite_sync.REPOS["eol-studio"][0], "eol-studio")
        self.assertEqual(suite_sync.PROGRAM["eol-studio"], "dist")
        self.assertEqual(make_package.REPOS["eol"][0], "eol-studio")
        self.assertIn("eol", make_package.OPTIONAL)
        self.assertEqual(make_package.NEEDS["eol"], ("dist/index.html", "src/eolrules.js"))


if __name__ == "__main__":
    unittest.main()
