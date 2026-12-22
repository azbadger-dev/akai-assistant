"""Pruebas unitarias deterministas para Spec 040: Resolución Dinámica de Modelos y Preset Custom."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

_REPO_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_DIR = _REPO_ROOT / "src" / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from bootstrap import load_config, run_bootstrap, update_config_atomic  # noqa: E402
from fail_gracefully import build_model_fallback_notice, classify_agy_error  # noqa: E402
from model_resolver import (  # noqa: E402
    CACHE_TTL_SECONDS,
    build_preset_summaries,
    build_ui_model_labels,
    is_cache_fresh,
    load_catalog_cache,
    migrate_legacy_model_config,
    parse_agy_models_output,
    pick_effort,
    refresh_models_catalog_now,
    resolve_auto_roles,
    resolve_preset_profiles,
    save_catalog_cache,
    validate_custom_selection,
)
from onboarding_window import OnboardingApi  # noqa: E402
from presets_manager import (  # noqa: E402
    ALLOWED_PRESETS,
    apply_consumption_preset,
    get_preset_display_labels,
    sync_brain_agents_if_models_changed,
)

_REAL_AGY_MODELS_TSV = """Fetching available models...
gemini-4-neon-high\tGemini Neon (High)
gemini-4-neon-xhigh\tGemini Neon (XHigh)
gemini-4-neon-medium\tGemini Neon (Medium)
gemini-4-neon-low\tGemini Neon (Low)
gemini-4-carbon-medium\tGemini Carbon (Medium)
gemini-4-carbon-high\tGemini Carbon (High)
gemini-4-carbon-low\tGemini Carbon (Low)
gemini-helium-high\tGemini Helium (High)
gemini-helium-xhigh\tGemini Helium (XHigh)
gemini-helium-medium\tGemini Helium (Medium)
gemini-helium-low\tGemini Helium (Low)
gemini-4-hydrogen-high\tGemini Hydrogen (High)
gemini-4-hydrogen-xhigh\tGemini Hydrogen (XHigh)
gemini-4-hydrogen-medium\tGemini Hydrogen (Medium)
gemini-4-hydrogen-low\tGemini Hydrogen (Low)
gemini-pro-orchestrator-neon\tOrchestrator (Neon)
gemini-pro-orchestrator\tOrchestrator (Carbon)
claude-opus-5-5-low\tClaude Opus 5.5 (Low)
claude-opus-5-5-medium\tClaude Opus 5.5 (Medium)
claude-opus-5-5-high\tClaude Opus 5.5 (High)
claude-sonnet-5-5-low\tClaude Sonnet 5.5 (Low)
claude-sonnet-5-5-medium\tClaude Sonnet 5.5 (Medium)
claude-sonnet-5-5-high\tClaude Sonnet 5.5 (High)
"""


def _copy_blueprints(root: Path) -> None:
    dst = root / "blueprints"
    dst.mkdir(parents=True, exist_ok=True)
    for src in (_REPO_ROOT / "blueprints").glob("*"):
        if src.is_file():
            shutil.copy2(src, dst / src.name)


class TestModelResolverParsingAndRoles(unittest.TestCase):
    def test_parse_real_agy_output_excludes_orchestrators_and_claude(self) -> None:
        families = parse_agy_models_output(_REAL_AGY_MODELS_TSV)
        keys = [f["family_key"] for f in families]
        self.assertEqual(keys, ["neon", "carbon", "helium", "hydrogen"])
        # Orden descendente de potencia
        ranks = [f["power_rank"] for f in families]
        self.assertEqual(ranks, [3, 2, 1, 0])
        # Sin prefijo numérico `4-` en helium
        helium = next(f for f in families if f["family_key"] == "helium")
        self.assertEqual([e["effort"] for e in helium["efforts"]], ["low", "medium", "high", "xhigh"])
        self.assertEqual(helium["efforts"][0]["id"], "gemini-helium-low")
        self.assertEqual(helium["efforts"][2]["id"], "gemini-helium-high")

    def test_auto_roles_and_presets_with_current_catalog(self) -> None:
        catalog = {"schema_version": 1, "fetched_at": time.time(), "source": "agy_models", "families": parse_agy_models_output(_REAL_AGY_MODELS_TSV)}
        base_fam, adv_fam = resolve_auto_roles(catalog)
        self.assertEqual(base_fam["family_key"], "helium")
        self.assertEqual(adv_fam["family_key"], "neon")

        self.assertEqual(
            resolve_preset_profiles("efficient", catalog),
            {"LOW": ("gemini-helium-low", "low"), "HIGH": ("gemini-helium-high", "high")},
        )
        self.assertEqual(
            resolve_preset_profiles("maximum", catalog),
            {"LOW": ("gemini-helium-high", "high"), "HIGH": ("gemini-4-neon-high", "high")},
        )

    def test_future_catalog_renames_and_partial_efforts(self) -> None:
        future_tsv = """Fetching available models...
gemini-5-argon-medium\tGemini Argon (Medium)
gemini-5-argon-high\tGemini Argon (High)
gemini-krypton-medium\tGemini Krypton (Medium)
gemini-krypton-high\tGemini Krypton (High)
gemini-pro-orchestrator-argon\tOrchestrator (Argon)
"""
        families = parse_agy_models_output(future_tsv)
        catalog = {"schema_version": 1, "fetched_at": time.time(), "source": "agy_models", "families": families}
        base_fam, adv_fam = resolve_auto_roles(catalog)
        self.assertEqual(adv_fam["family_key"], "argon")
        self.assertEqual(base_fam["family_key"], "krypton")
        # Sin `low` disponible: `pick_effort("low")` debe elegir el más cercano (`medium`)
        self.assertEqual(pick_effort(base_fam, "low")["effort"], "medium")
        self.assertEqual(
            resolve_preset_profiles("efficient", catalog),
            {"LOW": ("gemini-krypton-medium", "medium"), "HIGH": ("gemini-krypton-high", "high")},
        )
        self.assertEqual(
            resolve_preset_profiles("maximum", catalog),
            {"LOW": ("gemini-krypton-high", "high"), "HIGH": ("gemini-5-argon-high", "high")},
        )

    def test_single_family_catalog_fallback(self) -> None:
        single = parse_agy_models_output("gemini-solo-medium\tGemini Solo (Medium)\ngemini-solo-high\tGemini Solo (High)\n")
        catalog = {"schema_version": 1, "fetched_at": time.time(), "source": "agy_models", "families": single}
        base_fam, adv_fam = resolve_auto_roles(catalog)
        self.assertEqual(base_fam["family_key"], "solo")
        self.assertEqual(adv_fam["family_key"], "solo")


class TestCustomValidation(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog = {
            "schema_version": 1,
            "fetched_at": time.time(),
            "source": "agy_models",
            "families": parse_agy_models_output(_REAL_AGY_MODELS_TSV),
        }

    def test_hierarchy_cases(self) -> None:
        gt = validate_custom_selection(self.catalog, "gemini-helium-low", "gemini-4-neon-high")
        self.assertTrue(gt["ok"])
        self.assertEqual(gt["relation"], "greater")
        self.assertIsNone(gt["warning"])

        eq = validate_custom_selection(self.catalog, "gemini-helium-high", "gemini-helium-high")
        self.assertTrue(eq["ok"])
        self.assertEqual(eq["relation"], "equal")
        self.assertTrue(bool(eq["warning"]))

        lt_same = validate_custom_selection(self.catalog, "gemini-4-neon-high", "gemini-4-neon-low")
        self.assertFalse(lt_same["ok"])
        self.assertEqual(lt_same["relation"], "lower")
        self.assertTrue(bool(lt_same["error"]))

        lt_diff = validate_custom_selection(self.catalog, "gemini-4-carbon-low", "gemini-helium-xhigh")
        self.assertFalse(lt_diff["ok"])
        self.assertEqual(lt_diff["relation"], "lower")

        inv = validate_custom_selection(self.catalog, "gemini-nonexistent-low", "gemini-4-neon-high")
        self.assertFalse(inv["ok"])
        self.assertEqual(inv["relation"], "invalid_model")


class TestCacheMigrationAndPresets(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _copy_blueprints(self.root)
        run_bootstrap(repo_root=str(self.root))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_cache_ttl_and_subprocess_fallback(self) -> None:
        fams = parse_agy_models_output(_REAL_AGY_MODELS_TSV)
        saved = save_catalog_cache(fams, repo_root=str(self.root), fetched_at=time.time())
        self.assertIsNotNone(saved)
        self.assertTrue(is_cache_fresh(load_catalog_cache(str(self.root))))

        # Caché expirada -> stale
        stale_saved = save_catalog_cache(fams, repo_root=str(self.root), fetched_at=time.time() - CACHE_TTL_SECONDS - 10)
        self.assertFalse(is_cache_fresh(stale_saved))

        # Fallo de subprocess -> conserva stale_cache sin romper
        with mock.patch("model_resolver._resolve_agy_bin", return_value="agy.exe"), \
             mock.patch("model_resolver.subprocess.run", side_effect=subprocess.TimeoutExpired("agy", 15)):
            res = refresh_models_catalog_now(str(self.root))
        self.assertFalse(res["ok"])
        self.assertEqual(res["source"], "stale_cache")
        self.assertEqual(len(res["catalog"]["families"]), 4)

        # Salida corrupta -> conserva stale_cache
        fake_proc = mock.MagicMock(returncode=0, stdout="garbage without tabs\n", stderr="")
        with mock.patch("model_resolver._resolve_agy_bin", return_value="agy.exe"), \
             mock.patch("model_resolver.subprocess.run", return_value=fake_proc):
            res_bad = refresh_models_catalog_now(str(self.root))
        self.assertFalse(res_bad["ok"])
        self.assertEqual(res_bad["source"], "stale_cache")

    def test_silent_legacy_migration_preserves_preset_and_ltm(self) -> None:
        fams = parse_agy_models_output(_REAL_AGY_MODELS_TSV)
        save_catalog_cache(fams, repo_root=str(self.root))
        update_config_atomic(
            {
                "consumption_preset": "custom",
                "custom_models": {
                    "base_model": "gemini-4-hydrogen-low",
                    "base_effort": "low",
                    "advanced_model": "gemini-removed-ultra-high",
                    "advanced_effort": "high",
                    "enable_lighting_mcp": True,
                },
            },
            repo_root=str(self.root),
        )
        res = migrate_legacy_model_config(repo_root=str(self.root))
        self.assertTrue(res["migrated"])
        cfg = load_config(repo_root=str(self.root))
        self.assertEqual(cfg["consumption_preset"], "custom")
        self.assertEqual(cfg["custom_models"]["base_model"], "gemini-helium-low")
        self.assertEqual(cfg["custom_models"]["advanced_model"], "gemini-4-neon-high")
        self.assertTrue(cfg["custom_models"]["enable_lighting_mcp"])

    def test_custom_preset_materialization_mcp_toggle_and_reject_invalid(self) -> None:
        self.assertEqual(ALLOWED_PRESETS, ("efficient", "maximum", "custom"))
        ltm_path = self.root / "src" / "akai_brain" / "long_term_memory.json"
        ltm_before = ltm_path.read_text(encoding="utf-8")

        # Rechazo inválido: Avanzado < Base no muta config.json
        bad = apply_consumption_preset(
            "custom",
            repo_root=str(self.root),
            custom_models={
                "base_model": "gemini-4-neon-high",
                "advanced_model": "gemini-helium-low",
                "enable_lighting_mcp": True,
            },
        )
        self.assertFalse(bad["ok"])
        self.assertNotEqual(load_config(repo_root=str(self.root)).get("consumption_preset"), "custom")

        # Válido con MCP apagado
        ok_off = apply_consumption_preset(
            "custom",
            repo_root=str(self.root),
            custom_models={
                "base_model": "gemini-helium-medium",
                "advanced_model": "gemini-4-carbon-high",
                "enable_lighting_mcp": False,
            },
        )
        self.assertTrue(ok_off["ok"])
        mcp_off = json.loads((self.root / "src" / "akai_brain" / "mcp_config.json").read_text(encoding="utf-8"))
        self.assertEqual(mcp_off, {"mcpServers": {}})
        agents_off = (self.root / "src" / "akai_brain" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("gemini-helium-medium", agents_off)
        self.assertIn("gemini-4-carbon-high", agents_off)

        # Válido con MCP encendido
        ok_on = apply_consumption_preset(
            "custom",
            repo_root=str(self.root),
            custom_models={
                "base_model": "gemini-helium-low",
                "advanced_model": "gemini-4-neon-high",
                "enable_lighting_mcp": True,
            },
        )
        self.assertTrue(ok_on["ok"])
        mcp_on = json.loads((self.root / "src" / "akai_brain" / "mcp_config.json").read_text(encoding="utf-8"))
        self.assertIn("magichome-lighting", mcp_on["mcpServers"])
        self.assertEqual(ltm_path.read_text(encoding="utf-8"), ltm_before)

        # sync_brain_agents_if_models_changed idempotente
        sync1 = sync_brain_agents_if_models_changed(str(self.root))
        self.assertFalse(sync1["updated"])

    def test_labels_summaries_fallback_and_onboarding_api(self) -> None:
        labels = build_ui_model_labels("maximum", repo_root=str(self.root))
        self.assertEqual(labels["advanced_badge"], "NEON")
        self.assertEqual(labels["profile_low"], "Base · Helium")
        self.assertEqual(labels["profile_high"], "Avanzado · Neon")
        self.assertIn("efficient", labels["preset_tooltips"])
        self.assertIn("custom", labels["preset_tooltips"])

        summaries = build_preset_summaries(repo_root=str(self.root))
        self.assertIn("Helium Low", summaries["efficient"]["desc"])
        self.assertIn("Neon High", summaries["maximum"]["desc"])

        # fail_gracefully dinámico para cualquier modelo Gemini futuro
        self.assertEqual(classify_agy_error("gemini-5-argon-high not allowed on this plan"), "MODEL_NOT_ALLOWED")
        voz, mod = build_model_fallback_notice("Respuesta lista.", "### Detalle", "Argon", "Krypton")
        self.assertIn("Argon", voz)
        self.assertIn("Krypton", voz)
        self.assertIn("Cambio automático a Krypton", mod or "")

        # OnboardingApi expone catálogo, validación y foco inicial
        api = OnboardingApi(repo_root=str(self.root), focus_section="preset", open_custom=True)
        with mock.patch("onboarding_manager.run_environment_audit", return_value={"ok": True, "checks": [], "all_required_ready": True}), \
             mock.patch("onboarding_manager.detect_windows_apps", return_value=[]):
            init = api.get_initial_state()
        self.assertEqual(init["initial_focus"], "preset")
        self.assertTrue(init["open_custom"])
        self.assertIn("models_catalog", init)
        self.assertIn("preset_summary", init)
        v_bad = api.validate_custom_models({"base_model": "gemini-4-neon-high", "advanced_model": "gemini-helium-low"})
        self.assertFalse(v_bad["ok"])
        self.assertEqual(get_preset_display_labels("efficient", str(self.root))["low_model"], "gemini-helium-low")


if __name__ == "__main__":
    unittest.main()
