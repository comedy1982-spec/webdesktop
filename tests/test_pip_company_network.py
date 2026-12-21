"""ECU ALM 라이브러리(pip)를 회사망에서: 이 PC 의 인증서 → pypi.org 만 trusted-host → Windows 프록시(자동 구성 PAC 포함).

python -m unittest discover -s tests
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import launcher  # noqa: E402

SSL = "Could not fetch URL https://pypi.org/simple/docx/: There was a problem confirming the ssl certificate: (Caused by SSLError(SSLCertVerificationError(1, '[SSL: CERTIFICATE_VERIFY_FAILED]')))\n"
NET = "WARNING: Retrying ... NewConnectionError('Failed to establish a new connection: [WinError 10060]')\n"


class PipTest(unittest.TestCase):
    def run_install(self, outputs, strict="", proxy=""):
        with tempfile.TemporaryDirectory() as td:
            alm = Path(td) / "Alm"; (alm / "ecualm").mkdir(parents=True)
            for f in ("deps.py", "winca.py"):
                (alm / "ecualm" / f).write_text("")
            (alm / "requirements.txt").write_text("python-docx\n")
            py = alm / ".venv" / "Scripts" / "python.exe"; py.parent.mkdir(parents=True); py.write_text("")
            envs = []
            def fake_run(cmd, cwd, stdout, stderr, creationflags, env=None):
                if "winca.py" in " ".join(map(str, cmd)):
                    Path(cmd[-1]).write_text("pem")                  # the bundle of this PC's certificates
                    return mock.Mock(returncode=0)
                envs.append(dict(env))
                stdout.write(outputs[len(envs) - 1]); stdout.flush()
                return mock.Mock(returncode=0 if outputs[len(envs) - 1] == "ok\n" else 1)
            with open(Path(td) / "alm.log", "w+", encoding="utf-8") as log, mock.patch.object(launcher.subprocess, "run", side_effect=fake_run), \
                    mock.patch.object(launcher, "IS_WIN", True), mock.patch.object(launcher, "system_proxy", return_value=proxy), \
                    mock.patch.dict(os.environ, {"PATH": os.environ.get("PATH", ""), "ECUALM_PIP_STRICT": strict}, clear=True):
                ok = launcher.install_alm_libs(alm, py, log)
                log.seek(0)
                return ok, envs, log.read()

    def test_certificates_then_trusted_host(self):
        ok, envs, text = self.run_install([SSL, SSL, "ok\n"])
        self.assertTrue(ok)
        self.assertNotIn("PIP_CERT", envs[0])
        self.assertTrue(envs[1]["PIP_CERT"].endswith("ca-bundle.pem")); self.assertNotIn("PIP_TRUSTED_HOST", envs[1])
        self.assertEqual(envs[2]["PIP_TRUSTED_HOST"], "pypi.org files.pythonhosted.org")
        self.assertIn("trusted-host", text)

    def test_strict_stops_before_trusted_host(self):
        ok, envs, _ = self.run_install([SSL, SSL], strict="1")
        self.assertFalse(ok); self.assertEqual(len(envs), 2)

    def test_the_proxy_windows_would_use(self):
        ok, envs, _ = self.run_install([NET, "ok\n"], proxy="http://proxy.example.com:8080")
        self.assertTrue(ok)
        self.assertEqual(envs[1]["HTTPS_PROXY"], "http://proxy.example.com:8080")
        ok, envs, text = self.run_install([NET], proxy="")
        self.assertFalse(ok); self.assertIn("ecualm-wheels-win64.zip", text)

    def test_pac_proxy_answer_is_checked(self):
        with mock.patch.object(launcher, "IS_WIN", True), mock.patch.dict(launcher._PAC, clear=True):
            with mock.patch.object(launcher.subprocess, "run", return_value=mock.Mock(stdout="http://proxy.example.com:8080\n")):
                self.assertEqual(launcher.pac_proxy("https://pypi.org/simple/"), "http://proxy.example.com:8080")
            with mock.patch.object(launcher.subprocess, "run", return_value=mock.Mock(stdout="garbage; rm -rf\n")):
                self.assertEqual(launcher.pac_proxy("https://registry.npmjs.org/"), "")
        with mock.patch.object(launcher, "IS_WIN", False):
            self.assertEqual(launcher.pac_proxy("https://pypi.org/simple/"), "")


if __name__ == "__main__":
    unittest.main()
