"""Deterministic unit tests for Spec 035: Onboarding, Presets, Free-Tier Quota & Fail Gracefully."""

import asyncio
import base64
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from antigravity_daemon import AntigravityDaemon
from bootstrap import load_config, run_bootstrap, update_config_atomic
from fail_gracefully import (
    ERROR_CATALOG,
    build_error_card,
    build_neon_fallback_notice,
    classify_agy_error,
    classify_groq_error,
    format_runtime_dock_payload,
    log_technical_error,
    mask_secret_value,
    sanitize_secret_leaks,
)
from onboarding_manager import (
    OnboardingApi,
    complete_onboarding,
    defer_onboarding,
    read_env_vars,
    run_environment_audit,
    save_fastpath_preferences,
    save_user_name_to_ltm,
    start_agy_login,
    validate_and_save_groq_key,
    verify_agy_connection,
    write_env_atomic,
)
from presets_manager import (
    apply_consumption_preset,
    ensure_brain_artifacts_for_preset,
    get_active_preset,
    get_reasoning_profiles,
)
from quota_monitor import QuotaMonitor


def _sha256_bytes(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _copy_all_blueprints(dst_root: Path) -> None:
    src_bp = Path(_REPO_ROOT) / "blueprints"
    dst_bp = dst_root / "blueprints"
    dst_bp.mkdir(parents=True, exist_ok=True)
    for item in src_bp.iterdir():
        if item.is_file():
            shutil.copy2(item, dst_bp / item.name)


class TestFailGracefullyCatalog(unittest.TestCase):
    def test_catalog_covers_all_required_scenarios_without_tracebacks_or_secrets(self) -> None:
        required_codes = (
            "AGY_NOT_FOUND",
            "GOOGLE_AUTH_REQUIRED",
            "GROQ_KEY_INVALID",
            "GROQ_KEY_MISSING",
            "NETWORK_OFFLINE",
            "QUOTA_EXHAUSTED",
            "MODEL_NOT_ALLOWED",
            "AGY_OUTPUT_INVALID",
            "ENV_WRITE_ERROR",
        )
        for code in required_codes:
            self.assertIn(code, ERROR_CATALOG)
            card = build_error_card(
                code,
                detail="Traceback (most recent call last):\n  File \"C:\\Users\\Alice\\secret.py\" gsk_1234567890abcdef",
            )
            self.assertEqual(card["code"], code)
            self.assertTrue(card["title"])
            self.assertTrue(card["cause"])
            self.assertGreaterEqual(len(card["steps"]), 1)
            self.assertLessEqual(len(card["orb_text"]), 60)
            self.assertNotIn("Traceback", card["detail_hint"])
            self.assertNotIn("gsk_1234567890abcdef", card["detail_hint"])
            self.assertNotIn("C:\\Users\\Alice", card["detail_hint"])

            dock_payload = format_runtime_dock_payload(code)
            self.assertEqual(set(("voz", "texto_orbe", "modulo_izquierdo", "espera_respuesta")) - set(dock_payload.keys()), set())
            self.assertFalse(dock_payload["espera_respuesta"])
            self.assertLessEqual(len(dock_payload["texto_orbe"]), 60)
            self.assertNotIn("Traceback", dock_payload["modulo_izquierdo"])

    def test_secret_sanitization_and_classifiers(self) -> None:
        raw = "Error with gsk_abc1234567890xyz and Bearer tok_secret_987654 and GROQ_API_KEY=my_secret_val"
        sanitized = sanitize_secret_leaks(raw)
        self.assertNotIn("gsk_abc1234567890xyz", sanitized)
        self.assertNotIn("tok_secret_987654", sanitized)
        self.assertNotIn("my_secret_val", sanitized)
        self.assertTrue(mask_secret_value("gsk_1234567890abcdef").startswith("gsk_"))
        self.assertTrue(mask_secret_value("gsk_1234567890abcdef").endswith("cdef"))

        self.assertEqual(classify_agy_error("", not_found=True), "AGY_NOT_FOUND")
        self.assertEqual(classify_agy_error("Permission denied for model gemini-4-neon-high"), "MODEL_NOT_ALLOWED")
        self.assertEqual(classify_agy_error("User is not logged in. Run agy login."), "GOOGLE_AUTH_REQUIRED")
        self.assertEqual(classify_agy_error("HTTP 429 RESOURCE_EXHAUSTED"), "QUOTA_EXHAUSTED")
        self.assertEqual(classify_agy_error("getaddrinfo ENOTFOUND", timed_out=True), "NETWORK_OFFLINE")
        self.assertEqual(classify_agy_error("unexpected non-json junk"), "AGY_OUTPUT_INVALID")

        self.assertEqual(classify_groq_error(missing=True), "GROQ_KEY_MISSING")
        self.assertEqual(classify_groq_error(status_code=401), "GROQ_KEY_INVALID")
        self.assertEqual(classify_groq_error(status_code=429), "QUOTA_EXHAUSTED")
        self.assertEqual(classify_groq_error(status_code=None, raw_error="urlopen error timed out"), "NETWORK_OFFLINE")

    def test_log_technical_error_redacts_secrets_and_build_notice(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_technical_error("TestSpec035", "GROQ_KEY_INVALID", "Key gsk_supersecret12345 failed", repo_root=tmp)
            log_text = (Path(tmp) / "logs" / "akai.log").read_text(encoding="utf-8")
            self.assertIn("[GROQ_KEY_INVALID]", log_text)
            self.assertNotIn("gsk_supersecret12345", log_text)

        voz, mod = build_neon_fallback_notice("Aquí tienes tu respuesta.", "### Detalle")
        self.assertIn("perfil base", voz)
        self.assertIn("Cambio automático al perfil base", mod or "")


class TestPresetsAndMemoryPreservation(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _copy_all_blueprints(self.root)
        run_bootstrap(repo_root=str(self.root))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_reasoning_profiles_and_blueprint_materialization_preserve_ltm_sha256(self) -> None:
        self.assertEqual(
            get_reasoning_profiles("efficient", repo_root=str(self.root)),
            {"LOW": ("gemini-helium-low", "low"), "HIGH": ("gemini-helium-high", "high")},
        )
        self.assertEqual(
            get_reasoning_profiles("maximum", repo_root=str(self.root)),
            {"LOW": ("gemini-helium-high", "high"), "HIGH": ("gemini-4-neon-high", "high")},
        )

        # Sembrar memoria y sesión real antes de aplicar o cambiar presets
        ltm_path = self.root / "src" / "akai_brain" / "long_term_memory.json"
        ctx_path = self.root / "src" / "akai_brain" / "last_session_context.json"
        ltm_path.write_text(
            json.dumps({"next_id": 2, "contexto_general": [{"id": 1, "title": "Proyecto", "content": "Akai"}], "reglas": [], "contexto_usuario": []}),
            encoding="utf-8",
        )
        ctx_path.write_text(
            json.dumps({"session_turns": [{"role": "user", "text": "Hola"}, {"role": "akai", "voz": "Hola"}]}),
            encoding="utf-8",
        )
        ltm_sha_before = _sha256_bytes(ltm_path)
        ctx_sha_before = _sha256_bytes(ctx_path)

        # Aplicar Eficiente
        res_eff = apply_consumption_preset("efficient", repo_root=str(self.root))
        self.assertTrue(res_eff["ok"])
        self.assertTrue(res_eff["restart_required"])
        self.assertTrue(res_eff["ltm_preserved"])
        self.assertEqual(get_active_preset(str(self.root)), "efficient")

        agents_eff = (self.root / "src" / "akai_brain" / "AGENTS.md").read_text(encoding="utf-8")
        mcp_eff = json.loads((self.root / "src" / "akai_brain" / "mcp_config.json").read_text(encoding="utf-8"))
        self.assertIn("Helium Low", agents_eff)
        self.assertIn("Helium High", agents_eff)
        self.assertNotIn("Herramientas de Iluminación Local", agents_eff)
        self.assertEqual(mcp_eff, {"mcpServers": {}})
        self.assertEqual(_sha256_bytes(ltm_path), ltm_sha_before)
        self.assertEqual(_sha256_bytes(ctx_path), ctx_sha_before)

        # Cambiar a Máximo
        res_max = apply_consumption_preset("maximum", repo_root=str(self.root))
        self.assertTrue(res_max["ok"])
        self.assertEqual(get_active_preset(str(self.root)), "maximum")
        agents_max = (self.root / "src" / "akai_brain" / "AGENTS.md").read_text(encoding="utf-8")
        mcp_max = json.loads((self.root / "src" / "akai_brain" / "mcp_config.json").read_text(encoding="utf-8"))
        self.assertIn("Neon High", agents_max)
        self.assertIn("Herramientas de Iluminación Local", agents_max)
        self.assertIn("magichome-lighting", mcp_max["mcpServers"])
        self.assertEqual(_sha256_bytes(ltm_path), ltm_sha_before)
        self.assertEqual(_sha256_bytes(ctx_path), ctx_sha_before)

        # Config default check
        cfg = load_config(repo_root=str(self.root))
        self.assertEqual(cfg["consumption_preset"], "maximum")
        ens = ensure_brain_artifacts_for_preset(repo_root=str(self.root))
        self.assertEqual(ens["created"], [])


class TestOnboardingManager(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _copy_all_blueprints(self.root)
        run_bootstrap(repo_root=str(self.root))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_write_env_atomic_preserves_comments_and_other_keys(self) -> None:
        env_path = self.root / ".env"
        env_path.write_text(
            "# Comentario del usuario\n"
            "WAKE_WORD_MODEL_PATH=models/custom.onnx\n"
            "GROQ_API_KEY=old_key\n"
            "PICOVOICE_ACCESS_KEY=pv_12345\n"
            "CUSTOM_VAR=keep_me\n",
            encoding="utf-8",
        )
        ok, err = write_env_atomic({"GROQ_API_KEY": "gsk_new_key_999"}, repo_root=str(self.root))
        self.assertTrue(ok)
        self.assertIsNone(err)
        raw = env_path.read_text(encoding="utf-8")
        self.assertIn("# Comentario del usuario", raw)
        vars_map = read_env_vars(str(self.root))
        self.assertEqual(vars_map["GROQ_API_KEY"], "gsk_new_key_999")
        self.assertEqual(vars_map["WAKE_WORD_MODEL_PATH"], "models/custom.onnx")
        self.assertEqual(vars_map["PICOVOICE_ACCESS_KEY"], "pv_12345")
        self.assertEqual(vars_map["CUSTOM_VAR"], "keep_me")

        # Simular error de escritura sin corromper .env original
        with mock.patch("onboarding_manager.os.replace", side_effect=PermissionError("Read-only")):
            ok_fail, err_fail = write_env_atomic({"GROQ_API_KEY": "gsk_fail"}, repo_root=str(self.root))
        self.assertFalse(ok_fail)
        self.assertEqual(err_fail, "ENV_WRITE_ERROR")
        self.assertEqual(read_env_vars(str(self.root))["GROQ_API_KEY"], "gsk_new_key_999")

    def test_validate_groq_key_omitted_valid_invalid_and_offline(self) -> None:
        omitted = validate_and_save_groq_key("   ", repo_root=str(self.root))
        self.assertTrue(omitted["ok"])
        self.assertTrue(omitted["skipped"])
        self.assertFalse(omitted["saved"])

        class _FakeResp:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *args): return False

        with mock.patch("onboarding_manager.urllib.request.urlopen", return_value=_FakeResp()):
            ok_res = validate_and_save_groq_key("  gsk_validkey123456  ", repo_root=str(self.root))
        self.assertTrue(ok_res["ok"])
        self.assertTrue(ok_res["saved"])
        self.assertEqual(read_env_vars(str(self.root))["GROQ_API_KEY"], "gsk_validkey123456")

        http_err = urllib.error.HTTPError("https://api.groq.com", 401, "Unauthorized", {}, io.BytesIO(b"invalid_api_key"))
        with mock.patch("onboarding_manager.urllib.request.urlopen", side_effect=http_err):
            bad_res = validate_and_save_groq_key("gsk_wrong", repo_root=str(self.root))
        self.assertFalse(bad_res["ok"])
        self.assertEqual(bad_res["error"]["code"], "GROQ_KEY_INVALID")

        with mock.patch("onboarding_manager.urllib.request.urlopen", side_effect=urllib.error.URLError("offline")):
            net_res = validate_and_save_groq_key("gsk_validkey123456", repo_root=str(self.root))
        self.assertFalse(net_res["ok"])
        self.assertEqual(net_res["error"]["code"], "NETWORK_OFFLINE")

    def test_ltm_fastpath_and_strict_onboarding_sealing(self) -> None:
        ltm_path = self.root / "src" / "akai_brain" / "long_term_memory.json"
        ltm_path.write_text(
            json.dumps({
                "next_id": 3,
                "contexto_general": [{"id": 1, "title": "Equipo", "content": "PC"}],
                "reglas": [{"id": 2, "title": "Tono", "content": "Conciso"}],
                "contexto_usuario": [],
            }),
            encoding="utf-8",
        )
        self.assertTrue(save_user_name_to_ltm("Alex", repo_root=str(self.root)))
        ltm_after = json.loads(ltm_path.read_text(encoding="utf-8"))
        self.assertEqual(len(ltm_after["contexto_general"]), 1)
        self.assertEqual(len(ltm_after["reglas"]), 1)
        self.assertEqual(ltm_after["contexto_usuario"][0]["title"], "Nombre del usuario")
        self.assertIn("Alex", ltm_after["contexto_usuario"][0]["content"])

        fp_path = self.root / "src" / "akai_brain" / "fast_path_config.json"
        fp_data = json.loads(fp_path.read_text(encoding="utf-8"))
        fp_data["routines"]["mi_rutina"] = {
            "name": "Trabajo", "enabled": True, "triggers": ["modo trabajo"], "voice_phrase": "Listo",
            "steps": [{"type": "wait", "ms": 200}],
        }
        fp_path.write_text(json.dumps(fp_data), encoding="utf-8")
        self.assertTrue(
            save_fastpath_preferences(
                enabled_modules={"weather": False},
                selected_apps=[{"label": "Warp", "exe_or_path": "warp.exe", "launch_type": "path"}],
                repo_root=str(self.root),
            )
        )
        fp_after = json.loads(fp_path.read_text(encoding="utf-8"))
        self.assertIn("mi_rutina", fp_after["routines"])
        self.assertFalse(fp_after["enabled_modules"]["weather"])
        self.assertIn("Warp", fp_after["apps"]["custom_apps"])

        # Cierre abrupto NO sella; complete rechaza si agy no está autenticado y sella cuando sí
        self.assertFalse(load_config(str(self.root))["onboarding_completed"])
        with mock.patch("onboarding_manager._resolve_agy_bin", return_value=None):
            no_agy = complete_onboarding({"preset": "maximum"}, repo_root=str(self.root))
        self.assertFalse(no_agy["ok"])
        self.assertEqual(no_agy["error"]["code"], "AGY_NOT_FOUND")
        self.assertFalse(load_config(str(self.root))["onboarding_completed"])

        with mock.patch("onboarding_manager._resolve_agy_bin", return_value="C:\\Tools\\agy.exe"), \
             mock.patch("onboarding_manager._check_agy_auth_status", return_value=(False, None)):
            no_auth = complete_onboarding({"preset": "maximum"}, repo_root=str(self.root))
        self.assertFalse(no_auth["ok"])
        self.assertEqual(no_auth["error"]["code"], "GOOGLE_AUTH_REQUIRED")
        self.assertFalse(load_config(str(self.root))["onboarding_completed"])

        with mock.patch("onboarding_manager._resolve_agy_bin", return_value="C:\\Tools\\agy.exe"), \
             mock.patch("onboarding_manager._check_agy_auth_status", return_value=(True, None)):
            comp_res = complete_onboarding({"preset": "maximum", "user_name": "Sam"}, repo_root=str(self.root))
        self.assertTrue(comp_res["ok"])
        self.assertTrue(load_config(str(self.root))["onboarding_completed"])
        self.assertEqual(load_config(str(self.root))["consumption_preset"], "maximum")

        # Pre-carga de nombre/apps al reabrir Onboarding y whitelist de URLs externas
        with mock.patch("onboarding_manager.run_environment_audit", return_value={"ok": True, "checks": [], "all_required_ready": True}):
            api = OnboardingApi(repo_root=str(self.root))
            init_state = api.get_initial_state()
        self.assertEqual(init_state["profile"]["name"], "Sam")
        reg_labels = {a["label"] for a in init_state["profile"]["apps"]}
        self.assertIn("Warp", reg_labels)
        bad_url = api.open_external_url("https://evil.example.com")
        self.assertFalse(bad_url["ok"])
        with mock.patch("onboarding_window.webbrowser.open", return_value=True) as wb_open:
            good_url = api.open_external_url("https://antigravity.google")
        self.assertTrue(good_url["ok"])
        wb_open.assert_called_once_with("https://antigravity.google")

    def test_agy_cli_subprocesses_use_devnull_and_create_no_window(self) -> None:
        weekly_only_json = json.dumps({
            "usage": {"total_tokens": 0},
            "command": {"data": {"groups": [{"name": "Gemini Models", "buckets": [
                {"id": "gemini-weekly", "window": "weekly", "remaining_fraction": 0.90, "reset_time": "2026-12-20T18:00:00Z"}
            ]}]}},
        })
        fake_proc = subprocess.CompletedProcess(args=["agy"], returncode=0, stdout=weekly_only_json, stderr="")
        with mock.patch("onboarding_manager._resolve_agy_bin", return_value="C:\\Tools\\agy.exe"), \
             mock.patch("onboarding_manager.subprocess.run", return_value=fake_proc) as run_mock:
            ver = verify_agy_connection(repo_root=str(self.root))
            login = start_agy_login(no_browser=True, repo_root=str(self.root))
            audit = run_environment_audit(repo_root=str(self.root))

        self.assertTrue(ver["ok"])
        self.assertEqual(ver["total_tokens"], 0)
        self.assertEqual(ver["weekly_remaining_pct"], 90.0)
        self.assertIsNone(ver["five_hour_remaining_pct"])
        self.assertTrue(login["ok"])
        self.assertTrue(audit["ok"])
        self.assertEqual([c["id"] for c in audit["checks"]], ["agy_cli", "google_auth", "network", "voice_stack"])

        for call_obj in run_mock.call_args_list:
            self.assertEqual(call_obj.kwargs.get("stdin"), subprocess.DEVNULL)
            self.assertEqual(call_obj.kwargs.get("creationflags"), 0x08000000)

    def test_first_run_tts_watchdog_scales_above_audio_duration(self) -> None:
        from onboarding_window import _compute_tts_watchdog_timeout, cancel_onboarding_tts_watchdog, run_first_run_sequence

        # 126288 bytes (~21s Edge-TTS MP3) debe superar ampliamente 45s para no cortar el cierre vocal
        long_audio = b"\x00" * 126288
        b64_long = base64.b64encode(long_audio).decode("ascii")
        timeout = _compute_tts_watchdog_timeout(b64_long)
        self.assertGreaterEqual(timeout, 45.0)
        self.assertGreaterEqual(_compute_tts_watchdog_timeout(None), 35.0)

        captured_timeouts: list[float] = []

        class _FakeTimer:
            def __init__(self, interval, fn):
                captured_timeouts.append(interval)
                self.daemon = False
            def start(self): pass
            def cancel(self): pass

        class _FakeDock:
            def evaluate_js(self, _js): return None

        loaded = threading.Event()
        loaded.set()

        with mock.patch("onboarding_manager.check_internet_fast", return_value=True), \
             mock.patch("onboarding_window._synthesize_dock_payload_audio", return_value=b64_long), \
             mock.patch("onboarding_window.threading.Timer", side_effect=_FakeTimer):
            run_first_run_sequence(
                repo_root=str(self.root),
                synthesize_tts_fn=lambda _t: None,
                backend_loop=None,
                dock_loaded_event=loaded,
                dock_window=_FakeDock(),
                audio_engine=None,
                tray_manager=None,
                acquire_media_hold_fn=lambda _k: None,
                release_media_hold_fn=lambda _k: None,
                set_dock_hit_region_fn=lambda _v: None,
                set_window_visible_fn=lambda _w, _v: None,
                parse_markdown_fn=lambda s: s,
                sanitize_orb_fn=lambda s: s,
                on_speaking_started_fn=lambda _h: None,
                on_fallback_standby_fn=lambda: None,
                open_window_fn=lambda: None,
            )
        cancel_onboarding_tts_watchdog()
        self.assertEqual(len(captured_timeouts), 1)
        self.assertEqual(captured_timeouts[0], timeout)


class TestQuotaFreeTierAndDaemonFallback(unittest.TestCase):
    def test_quota_monitor_weekly_only_without_five_hour_bucket(self) -> None:
        qm = QuotaMonitor()
        fixed_now = datetime(2026, 12, 14, 10, 0, 0, tzinfo=timezone(timedelta(hours=-5)))
        free_payload = {
            "usage": {"total_tokens": 0},
            "command": {
                "data": {
                    "groups": [{
                        "name": "Gemini Models",
                        "buckets": [{
                            "id": "gemini-weekly",
                            "window": "1w",
                            "remaining_percentage": 65.0,
                            "reset_time": "2026-12-20T22:00:00Z",
                        }],
                    }]
                }
            },
        }
        snap = qm._parse_usage_json(json.dumps(free_payload), now_local=fixed_now)
        self.assertTrue(snap["ok"])
        self.assertIsNone(snap["five_hour"])
        self.assertTrue(snap["is_weekly_only"])
        self.assertEqual(snap["weekly"]["remaining_pct"], 65.0)
        self.assertEqual(snap["overall_severity"], "optimal")

        # Cooldown recovery cuando five_hour es None
        qm.activate_cooldown(fixed_now + timedelta(hours=2), "gemini-5h", "la ventana de 5 horas")
        self.assertTrue(qm.clear_cooldown_if_recovered(snap))
        self.assertIsNone(qm.get_active_cooldown(now_local=fixed_now))

        # handle_quota_exhausted sin five_hour
        with mock.patch.object(qm, "get_usage", return_value=snap):
            ex_payload = asyncio.run(qm.handle_quota_exhausted("HTTP 429 RESOURCE_EXHAUSTED", current_model="gemini-4-hydrogen-low"))
        self.assertTrue(ex_payload["quota_exceeded"])
        self.assertFalse(ex_payload["espera_respuesta"])

    def test_daemon_dynamic_profiles_and_model_not_allowed_classification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _copy_all_blueprints(root)
            run_bootstrap(repo_root=str(root))
            apply_consumption_preset("efficient", repo_root=str(root))

            daemon_eff = AntigravityDaemon(workspace_dir=str(root))
            try:
                self.assertEqual(daemon_eff.current_model, "gemini-helium-low")
                self.assertEqual(daemon_eff._resolve_reasoning_mode("gemini-helium-high"), "HIGH")
                daemon_eff.current_reasoning_mode = "HIGH"
                self.assertIn("Helium High", daemon_eff._format_reasoning_mode_banner())

                apply_consumption_preset("maximum", repo_root=str(root))
                daemon_max = AntigravityDaemon(workspace_dir=str(root))
                self.assertEqual(daemon_max.current_model, "gemini-helium-high")
                daemon_max.current_reasoning_mode = "HIGH"
                daemon_max.current_model = "gemini-4-neon-high"
                self.assertIn("Neon High", daemon_max._format_reasoning_mode_banner())

                # Simular FileNotFoundError en send_instruction -> AGY_NOT_FOUND sin popup ni crash
                with mock.patch.object(daemon_max, "_start_unlocked", side_effect=FileNotFoundError("agy.exe missing")):
                    resp = asyncio.run(daemon_max.send_instruction("hola"))
                self.assertEqual(resp["error_code"], "AGY_NOT_FOUND")
                self.assertFalse(resp["espera_respuesta"])
                self.assertNotIn("Traceback", resp["modulo_izquierdo"])

                # Clasificación directa de rechazo Neon -> MODEL_NOT_ALLOWED
                self.assertEqual(
                    daemon_max._classify_runtime_error("Model gemini-4-neon-high not allowed for your account"),
                    "MODEL_NOT_ALLOWED",
                )

                # Regresión A1: evento result con is_error=False y rechazo de modelo sin JSON Akai
                class _FakeStream:
                    def __init__(self, lines):
                        self._lines = list(lines)
                    async def readline(self):
                        return self._lines.pop(0) if self._lines else b""

                class _FakeStdin:
                    def write(self, _data): pass
                    async def drain(self): pass
                    def close(self): pass

                class _FakeProc:
                    def __init__(self):
                        self.pid = 99999
                        self.returncode = None
                        self.stdin = _FakeStdin()
                        result_line = json.dumps({
                            "event": "result",
                            "result": {
                                "response": "Permission denied for model gemini-4-neon-high on your plan",
                                "is_error": False,
                            },
                        }).encode("utf-8") + b"\n"
                        self.stdout = _FakeStream([result_line])
                        self.stderr = _FakeStream([])
                    async def wait(self):
                        self.returncode = 0
                        return 0

                daemon_max.process = _FakeProc()
                daemon_max._is_started = True
                daemon_max._initialized_session = True
                with mock.patch.object(daemon_max, "_stop_unlocked", new=mock.AsyncMock()):
                    res_no_flag = asyncio.run(daemon_max.send_instruction("analiza esto en profundidad"))
                self.assertEqual(res_no_flag["error_code"], "MODEL_NOT_ALLOWED")
                self.assertEqual(res_no_flag["failed_model"], "gemini-4-neon-high")
                self.assertFalse(res_no_flag["espera_respuesta"])
            finally:
                for h in list(daemon_eff.logger.handlers):
                    h.close()
                    daemon_eff.logger.removeHandler(h)


if __name__ == "__main__":
    unittest.main()
