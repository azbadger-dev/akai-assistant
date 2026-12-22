"""Isolated unit tests for `src/backend/bootstrap.py` (Spec 031).

Uses exclusively Python's standard-library `unittest` and `tempfile.TemporaryDirectory`
so live user files (`config.json`, `.env`, `src/akai_brain/*.json`) are never touched.
"""

import json
import os
import shutil
import sys
import tempfile
import unittest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from bootstrap import (
    BLUEPRINT_MANIFEST,
    load_config,
    mark_onboarding_completed,
    run_bootstrap,
    update_config_atomic,
)


class TestBootstrapIsolated(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_root = self._tmp.name
        src_bp_dir = os.path.join(_REPO_ROOT, "blueprints")
        dst_bp_dir = os.path.join(self.tmp_root, "blueprints")
        os.makedirs(dst_bp_dir, exist_ok=True)
        for entry in BLUEPRINT_MANIFEST:
            fname = os.path.basename(entry.blueprint_rel)
            shutil.copy2(os.path.join(src_bp_dir, fname), os.path.join(dst_bp_dir, fname))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_first_run_creates_all_manifest_files(self) -> None:
        res = run_bootstrap(repo_root=self.tmp_root)
        self.assertTrue(res.is_first_run)
        self.assertFalse(res.onboarding_completed)
        self.assertEqual(res.indicator_count_before, 0)
        self.assertEqual(
            sorted(res.created_files),
            sorted(entry.target_rel for entry in BLUEPRINT_MANIFEST),
        )
        self.assertEqual(res.migrated_files, [])
        self.assertEqual(res.recovered_files, [])

        for entry in BLUEPRINT_MANIFEST:
            target = os.path.join(self.tmp_root, *entry.target_rel.split("/"))
            self.assertTrue(os.path.exists(target), msg=f"Missing target: {entry.target_rel}")

    def test_second_run_non_destructive_migration_preserves_user_values(self) -> None:
        run_bootstrap(repo_root=self.tmp_root)
        self.assertTrue(mark_onboarding_completed(repo_root=self.tmp_root))

        # Personalizar preferencias del usuario en config.json
        update_config_atomic(
            {"voice_volume": 0.42, "custom_user_flag": True},
            repo_root=self.tmp_root,
        )

        # Simular nueva clave añadida al blueprint en una actualización futura
        bp_cfg_path = os.path.join(self.tmp_root, "blueprints", "config.blueprint.json")
        with open(bp_cfg_path, "r", encoding="utf-8") as f:
            bp_data = json.load(f)
        bp_data["new_blueprint_feature"] = {"enabled": True, "level": 2}
        with open(bp_cfg_path, "w", encoding="utf-8") as f:
            json.dump(bp_data, f, indent=2)

        res2 = run_bootstrap(repo_root=self.tmp_root)
        self.assertFalse(res2.is_first_run)
        self.assertTrue(res2.onboarding_completed)
        self.assertEqual(res2.created_files, [])
        self.assertIn("config.json", res2.migrated_files)
        self.assertEqual(res2.recovered_files, [])

        cfg = load_config(repo_root=self.tmp_root)
        self.assertAlmostEqual(cfg["voice_volume"], 0.42)
        self.assertTrue(cfg["custom_user_flag"])
        self.assertTrue(cfg["onboarding_completed"])
        self.assertEqual(cfg["new_blueprint_feature"], {"enabled": True, "level": 2})

        # Tercer arranque sin cambios: idempotente
        res3 = run_bootstrap(repo_root=self.tmp_root)
        self.assertFalse(res3.is_first_run)
        self.assertEqual(res3.created_files, [])
        self.assertEqual(res3.migrated_files, [])
        self.assertEqual(res3.recovered_files, [])

    def test_corrupt_json_recovery_creates_bak_and_regenerates(self) -> None:
        run_bootstrap(repo_root=self.tmp_root)
        mark_onboarding_completed(repo_root=self.tmp_root)

        devices_path = os.path.join(self.tmp_root, "src", "akai_brain", "lighting_devices.json")
        scenes_path = os.path.join(self.tmp_root, "src", "akai_brain", "lighting_scenes.json")

        with open(devices_path, "w", encoding="utf-8") as f:
            f.write("{corrupt json !!!")
        with open(scenes_path, "w", encoding="utf-8") as f:
            json.dump([1, 2, 3], f)  # Raíz list inválida en lugar de dict

        res = run_bootstrap(repo_root=self.tmp_root)
        self.assertIn("src/akai_brain/lighting_devices.json", res.recovered_files)
        self.assertIn("src/akai_brain/lighting_scenes.json", res.recovered_files)
        self.assertTrue(os.path.exists(f"{devices_path}.corrupt.bak"))
        self.assertTrue(os.path.exists(f"{scenes_path}.corrupt.bak"))

        with open(devices_path, "r", encoding="utf-8") as f:
            recovered_devices = json.load(f)
        self.assertIsInstance(recovered_devices.get("devices"), dict)

        with open(scenes_path, "r", encoding="utf-8") as f:
            recovered_scenes = json.load(f)
        self.assertIsInstance(recovered_scenes.get("scenes"), dict)

    def test_load_config_update_atomic_and_mark_onboarding(self) -> None:
        # Antes de bootstrap, load_config retorna copia segura del blueprint
        initial_cfg = load_config(repo_root=self.tmp_root)
        self.assertIsInstance(initial_cfg, dict)
        self.assertFalse(initial_cfg.get("onboarding_completed", True))

        run_bootstrap(repo_root=self.tmp_root)
        merged = update_config_atomic(
            {"ui": {"spatial_memory": {"expanded_window": {"width": 920}}}},
            repo_root=self.tmp_root,
        )
        self.assertEqual(merged["ui"]["spatial_memory"]["expanded_window"]["width"], 920)
        # Claves hermanas preservadas por merge profundo
        self.assertEqual(merged["ui"]["spatial_memory"]["expanded_window"]["height"], 520)

        self.assertTrue(mark_onboarding_completed(repo_root=self.tmp_root))
        reloaded = load_config(repo_root=self.tmp_root)
        self.assertTrue(reloaded["onboarding_completed"])
        self.assertEqual(reloaded["ui"]["spatial_memory"]["expanded_window"]["width"], 920)

    def test_fastpath_config_non_destructive_migration_and_corrupt_recovery(self) -> None:
        run_bootstrap(repo_root=self.tmp_root)
        mark_onboarding_completed(repo_root=self.tmp_root)

        fp_path = os.path.join(self.tmp_root, "src", "akai_brain", "fast_path_config.json")
        with open(fp_path, "r", encoding="utf-8") as f:
            fp_data = json.load(f)

        # Usuario elimina deliberadamente una app estándar y desactiva un módulo
        fp_data["apps"]["homophones"].pop("chrome", None)
        fp_data["enabled_modules"]["lighting"] = False
        with open(fp_path, "w", encoding="utf-8") as f:
            json.dump(fp_data, f, indent=2)

        # Simular nuevo módulo estructural añadido en blueprint futuro
        bp_fp_path = os.path.join(self.tmp_root, "blueprints", "fast_path_config.blueprint.json")
        with open(bp_fp_path, "r", encoding="utf-8") as f:
            bp_fp = json.load(f)
        bp_fp["enabled_modules"]["future_domain"] = True
        with open(bp_fp_path, "w", encoding="utf-8") as f:
            json.dump(bp_fp, f, indent=2)

        res = run_bootstrap(repo_root=self.tmp_root)
        self.assertIn("src/akai_brain/fast_path_config.json", res.migrated_files)

        with open(fp_path, "r", encoding="utf-8") as f:
            migrated_fp = json.load(f)
        # No re-inyecta apps borradas ni pisa módulos apagados, pero sí migra clave nueva
        self.assertNotIn("chrome", migrated_fp["apps"]["homophones"])
        self.assertFalse(migrated_fp["enabled_modules"]["lighting"])
        self.assertTrue(migrated_fp["enabled_modules"]["future_domain"])

        # Recuperación .corrupt.bak ante JSON corrupto
        with open(fp_path, "w", encoding="utf-8") as f:
            f.write("{corrupt fastpath json")
        res_rec = run_bootstrap(repo_root=self.tmp_root)
        self.assertIn("src/akai_brain/fast_path_config.json", res_rec.recovered_files)
        self.assertTrue(os.path.exists(f"{fp_path}.corrupt.bak"))


if __name__ == "__main__":
    unittest.main()
