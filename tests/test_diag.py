"""진단 임계 툴(diag-threshold)을 /diag/ 로 제공 — launcher.py, index.html.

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


class DiagSiteTest(unittest.TestCase):
    def test_only_the_built_page(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td) / "diag-threshold"
            for name in ("dist/index.html", "src/diagcal.js", "package.json"):
                (d / name).parent.mkdir(parents=True, exist_ok=True); (d / name).write_text("x")
            site = launcher.DiagSite(d)
            self.assertEqual(site.status(), {"found": True, "diag_dir": str(d), "url": "/diag/"})
            self.assertEqual(site.file("/diag/"), d / "dist" / "index.html")
            for bad in ("/diag/package.json", "/diag/src/diagcal.js", "/diag/../package.json", "/diag/%2e%2e/package.json"):
                self.assertIsNone(site.file(bad), bad)
            with mock.patch.object(launcher, "HERE", Path(td) / "webdesktop"), mock.patch.object(launcher, "load_config", return_value={}):
                self.assertEqual(launcher.find_diag_dir(None), d.resolve())                       # found next to webdesktop
            self.assertFalse(launcher.DiagSite(None).status()["found"])
            self.assertFalse(launcher.DiagSite(None).set_dir(td)["ok"])

    def test_the_desktop_has_the_window(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for part in ('diag: { name: "진단 임계"', "function mountDiag(", "/api/diag/status", 'class="diagframe"'):
            self.assertIn(part, html)


if __name__ == "__main__":
    unittest.main()
