"""Pruebas unitarias para resolución viva de agy, instalación CLI, login interactivo y bienvenida post-onboarding."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import sys

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import agy_auth_session as aas  # noqa: E402
from onboarding_window import build_post_onboarding_payload  # noqa: E402


class TestAgyAuthSession(unittest.TestCase):
    def test_resolve_agy_bin_live_finds_registry_or_localappdata_and_updates_path(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            agy_dir = Path(td) / "agy" / "bin"
            agy_dir.mkdir(parents=True)
            agy_exe = agy_dir / "agy.exe"
            agy_exe.write_text("stub", encoding="utf-8")

            with mock.patch("agy_auth_session.shutil.which", return_value=None), \
                 mock.patch("agy_auth_session._read_windows_registry_paths", return_value=[str(agy_dir)]), \
                 mock.patch.dict(os.environ, {"PATH": r"C:\Windows\System32"}, clear=False):
                found = aas.resolve_agy_bin_live()
                self.assertEqual(found, str(agy_exe))
                self.assertIn(str(agy_dir), os.environ["PATH"])

                env_copy = aas.build_refreshed_env()
                self.assertIn(str(agy_dir), env_copy["PATH"])

    def test_install_agy_cli_windows_uses_devnull_and_create_no_window(self) -> None:
        fake_proc = subprocess.CompletedProcess(args=["powershell.exe"], returncode=0, stdout="Installed", stderr="")
        with mock.patch("agy_auth_session.sys.platform", "win32"), \
             mock.patch("agy_auth_session.resolve_agy_bin_live", side_effect=[None, r"C:\agy\bin\agy.exe"]), \
             mock.patch("agy_auth_session.subprocess.run", return_value=fake_proc) as run_mock:
            res = aas.install_agy_cli_windows()

        self.assertTrue(res["ok"])
        self.assertEqual(res["agy_path"], r"C:\agy\bin\agy.exe")
        self.assertEqual(run_mock.call_args.kwargs.get("stdin"), subprocess.DEVNULL)
        self.assertEqual(run_mock.call_args.kwargs.get("creationflags"), aas.CREATE_NO_WINDOW)

    def test_interactive_login_parses_needs_code_and_multiline_verification_url(self) -> None:
        sess = aas.AgyInteractiveLoginSession()

        class _FakeStdin:
            def __init__(self) -> None:
                self.written: list[str] = []

            def write(self, data: str) -> None:
                self.written.append(data)

            def flush(self) -> None:
                pass

        class _FakeProc:
            def __init__(self) -> None:
                self.stdin = _FakeStdin()
                self.stdout = None

            def poll(self):
                return None

            def terminate(self) -> None:
                pass

            def wait(self, timeout=None) -> int:
                return 0

        fake_proc = _FakeProc()
        sess._proc = fake_proc
        sess._lines = [
            "Open this URL in a browser to sign in with Google:",
            "  https://accounts.google.com/o/oauth2/auth?client_id=123&state=abc",
            "Paste the authorization code (or full callback URL) and press Enter:",
        ]
        sess._parse_buffer_locked()
        polled = sess.poll()
        self.assertEqual(polled["status"], "needs_code")
        self.assertEqual(polled["auth_url"], "https://accounts.google.com/o/oauth2/auth?client_id=123&state=abc")
        self.assertTrue(sess.is_allowed_dynamic_url(polled["auth_url"]))
        self.assertFalse(sess.is_allowed_dynamic_url("https://evil.example.com/phish"))

        sub_res = sess.submit_code("4/0A_test_code")
        self.assertEqual(sub_res["status"], "submitting_code")
        self.assertEqual(fake_proc.stdin.written, ["4/0A_test_code\n"])

        # Simular aviso ANSI de cuenta sin verificar con URL partida en dos líneas
        sess._lines = [
            "\x1b[33mYour current account is not eligible for Antigravity. Verify your account to continue.\x1b[0m",
            "Verify:",
            "https://accounts.google.com/v3/signin/continue?plt=PART1",
            "_PART2&continue=https://developers.google.com/ok",
            "Verification links expire after a few minutes.",
        ]
        sess._lines = [aas._ANSI_RE.sub("", l) for l in sess._lines]
        sess._parse_buffer_locked()
        ver_poll = sess.poll()
        self.assertEqual(ver_poll["status"], "needs_verification")
        self.assertEqual(
            ver_poll["verify_url"],
            "https://accounts.google.com/v3/signin/continue?plt=PART1_PART2&continue=https://developers.google.com/ok",
        )
        self.assertTrue(sess.is_allowed_dynamic_url(ver_poll["verify_url"]))

        # retry_verification detecta sesión lista si agy login --status devuelve 0
        ok_status = subprocess.CompletedProcess(args=["agy", "login", "--status"], returncode=0, stdout="Signed in", stderr="")
        with mock.patch("agy_auth_session.resolve_agy_bin_live", return_value="C:\\agy.exe"), \
             mock.patch("agy_auth_session.subprocess.run", return_value=ok_status):
            ret_res = sess.retry_verification()
        self.assertEqual(ret_res["status"], "authenticated")

    def test_post_onboarding_payload_contract(self) -> None:
        payload = build_post_onboarding_payload()
        self.assertEqual(set(payload.keys()), {"voz", "texto_orbe", "modulo_izquierdo", "espera_respuesta"})
        self.assertTrue(payload["espera_respuesta"])
        self.assertTrue(payload["voz"])
        self.assertTrue(payload["modulo_izquierdo"])


if __name__ == "__main__":
    unittest.main()
