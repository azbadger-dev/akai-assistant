"""Deterministic unit tests for Spec 037: Onboarding UX Polish, Safe Reinstall & Cascade."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_REPO_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_DIR = _REPO_ROOT / "src" / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

import agy_auth_session as aas  # noqa: E402
from bootstrap import run_bootstrap, update_config_atomic  # noqa: E402
from onboarding_window import OnboardingApi  # noqa: E402


class TestReinstallAgyCliWindows(unittest.TestCase):
    def test_reinstall_success_removes_temp_backup_and_detects_new_binary(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            agy_dir = root / "agy" / "bin"
            agy_dir.mkdir(parents=True)
            agy_exe = agy_dir / "agy.exe"
            agy_exe.write_bytes(b"OLD_BINARY_V1")

            def _fake_install(*_args, **_kwargs):
                agy_exe.write_bytes(b"NEW_BINARY_V2")
                return subprocess.CompletedProcess(args=["powershell.exe"], returncode=0, stdout="OK", stderr="")

            with mock.patch("agy_auth_session.sys.platform", "win32"), \
                 mock.patch("agy_auth_session.resolve_agy_bin_live", side_effect=[str(agy_exe), str(agy_exe)]), \
                 mock.patch("agy_auth_session.subprocess.run", side_effect=_fake_install) as run_mock:
                res = aas.reinstall_agy_cli_windows(repo_root=str(root))

            self.assertTrue(res["ok"])
            self.assertTrue(res["reinstalled"])
            self.assertFalse(res["restored_previous"])
            self.assertEqual(res["agy_path"], str(agy_exe))
            self.assertIsNone(res["error"])
            self.assertEqual(agy_exe.read_bytes(), b"NEW_BINARY_V2")
            self.assertEqual(run_mock.call_args.kwargs.get("stdin"), subprocess.DEVNULL)
            self.assertEqual(run_mock.call_args.kwargs.get("creationflags"), aas.CREATE_NO_WINDOW)
            self.assertEqual(run_mock.call_args.kwargs.get("timeout"), 120.0)
            leftover = [p for p in Path(tempfile.gettempdir()).glob("akai_agy_backup_*")]
            self.assertEqual(leftover, [])

    def test_reinstall_failure_and_timeout_triggers_automatic_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            agy_dir = root / "agy" / "bin"
            agy_dir.mkdir(parents=True)
            agy_exe = agy_dir / "agy.exe"
            agy_exe.write_bytes(b"ORIGINAL_INTACT_BIN")

            failed_proc = subprocess.CompletedProcess(
                args=["powershell.exe"], returncode=1, stdout="", stderr="Network resolve error"
            )
            with mock.patch("agy_auth_session.sys.platform", "win32"), \
                 mock.patch("agy_auth_session.resolve_agy_bin_live", side_effect=[str(agy_exe), None]), \
                 mock.patch("agy_auth_session.subprocess.run", return_value=failed_proc):
                res_fail = aas.reinstall_agy_cli_windows(repo_root=str(root))

            self.assertFalse(res_fail["ok"])
            self.assertFalse(res_fail["reinstalled"])
            self.assertTrue(res_fail["restored_previous"])
            self.assertEqual(res_fail["agy_path"], str(agy_exe))
            self.assertEqual(res_fail["error"]["code"], "NETWORK_OFFLINE")
            self.assertEqual(agy_exe.read_bytes(), b"ORIGINAL_INTACT_BIN")

            with mock.patch("agy_auth_session.sys.platform", "win32"), \
                 mock.patch("agy_auth_session.resolve_agy_bin_live", return_value=str(agy_exe)), \
                 mock.patch("agy_auth_session.subprocess.run", side_effect=subprocess.TimeoutExpired("ps", 120.0)):
                res_to = aas.reinstall_agy_cli_windows(repo_root=str(root))

            self.assertFalse(res_to["ok"])
            self.assertFalse(res_to["reinstalled"])
            self.assertTrue(res_to["restored_previous"])
            self.assertEqual(res_to["error"]["code"], "NETWORK_OFFLINE")
            self.assertEqual(agy_exe.read_bytes(), b"ORIGINAL_INTACT_BIN")

    def test_reinstall_fails_gracefully_when_no_previous_binary_exists(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            with mock.patch("agy_auth_session.sys.platform", "win32"), \
                 mock.patch("agy_auth_session.resolve_agy_bin_live", return_value=None):
                res = aas.reinstall_agy_cli_windows(repo_root=td)

            self.assertFalse(res["ok"])
            self.assertFalse(res["reinstalled"])
            self.assertFalse(res["restored_previous"])
            self.assertIsNone(res["agy_path"])
            self.assertEqual(res["error"]["code"], "AGY_NOT_FOUND")


class TestOnboardingApiReinstall(unittest.TestCase):
    def test_onboarding_api_reinstall_delegates_with_repo_root(self) -> None:
        api = OnboardingApi(repo_root=str(_REPO_ROOT))
        expected = {"ok": True, "agy_path": r"C:\agy\bin\agy.exe", "reinstalled": True, "restored_previous": False, "error": None}
        with mock.patch("onboarding_window.reinstall_agy_cli_windows", return_value=expected) as m:
            res = api.reinstall_agy_cli()
        self.assertEqual(res, expected)
        m.assert_called_once_with(repo_root=api.repo_root)

    def test_get_initial_state_reports_first_run_vs_existing_setup(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "blueprints").mkdir(parents=True)
            for bp in ("config.blueprint.json", "fast_path_config.blueprint.json", "long_term_memory.blueprint.json"):
                src = _REPO_ROOT / "blueprints" / bp
                if src.exists():
                    (root / "blueprints" / bp).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
            run_bootstrap(repo_root=str(root))
            api = OnboardingApi(repo_root=str(root))
            with mock.patch("onboarding_manager.run_environment_audit", return_value={"ok": True, "checks": [], "all_required_ready": False}), \
                 mock.patch("onboarding_manager.detect_windows_apps", return_value=[]):
                fresh = api.get_initial_state()
            self.assertFalse(fresh["onboarding_completed"])
            self.assertFalse(fresh["has_saved_config"])

            update_config_atomic({"onboarding_completed": True}, repo_root=str(root))
            with mock.patch("onboarding_manager.run_environment_audit", return_value={"ok": True, "checks": [], "all_required_ready": True}), \
                 mock.patch("onboarding_manager.detect_windows_apps", return_value=[]):
                saved = api.get_initial_state()
            self.assertTrue(saved["onboarding_completed"])
            self.assertTrue(saved["has_saved_config"])


class TestOnboardingUxContracts(unittest.TestCase):
    def test_html_css_js_structural_contracts(self) -> None:
        html = (_REPO_ROOT / "src" / "frontend" / "onboarding.html").read_text(encoding="utf-8")
        css = (_REPO_ROOT / "src" / "frontend" / "onboarding.css").read_text(encoding="utf-8")
        js = (_REPO_ROOT / "src" / "frontend" / "onboarding.js").read_text(encoding="utf-8")

        # 1. CSS global [hidden] override + Flat Matte Dark components + input altura fija
        self.assertRegex(css, r"\[hidden\]\s*\{\s*display:\s*none\s*!important;\s*\}")
        for cls in (".ob-card.is-locked", ".ob-switch", ".ob-chevron", ".ob-modal-backdrop", ".ob-conn-banner", ".ob-details-cta", ".ob-input-group .ob-input"):
            self.assertIn(cls, css)
        self.assertNotIn(".ob-fallback-box", css)

        # 2. Paso 1 sin bloque de instalación duplicado
        self.assertNotIn("step1-install-box", html)
        self.assertNotIn("btn-install-agy-1", html)

        # 3. Paso 2 sin sub-numeración 1., 2., 3. ni botón fallback intermedio
        self.assertNotIn("1. Conexión", html)
        self.assertNotIn("2. Preset", html)
        self.assertNotIn("3. Personalización", html)
        self.assertNotIn("chk-no-browser", html)
        self.assertNotIn("agy-browser-fallback", html)
        self.assertNotIn("btn-switch-manual-login", html)

        # 4. Controles requeridos en HTML
        required_ids_and_attrs = (
            'id="agy-installed-bar"',
            'id="btn-open-reinstall-modal"',
            'id="reinstall-modal"',
            'id="agy-connection-banner"',
            'id="btn-agy-verify"',
            'id="manual-mode-wrap"',
            'id="btn-no-browser-toggle"',
            'role="switch"',
            'id="manual-mode-hint"',
            'class="ob-details-cta"',
            'class="ob-chevron"',
            'id="profile-summary-meta"',
            'id="btn-back-step1" class="ob-btn ob-btn-ghost" type="button" hidden',
            'id="btn-finish-onboarding" class="ob-btn ob-btn-primary" type="button" disabled hidden',
        )
        for token in required_ids_and_attrs:
            self.assertIn(token, html)

        # 5. Contratos en JS
        for token in (
            "reinstall_agy_cli",
            "openReinstallModal",
            "closeReinstallModal",
            "BROWSER_FALLBACK_TIMEOUT_MS = 20000",
            "is_weekly_only",
            "profile-summary-meta",
            "stopLoginFallbackTimer",
            "switchToManualLogin",
            "toggleManualLinkMode",
            "showManualCodePanel",
            "isExistingSetup",
            "'Guardar'",
            "'Finalizar y comenzar'",
        ):
            self.assertIn(token, js)


if __name__ == "__main__":
    unittest.main()
