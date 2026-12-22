"""Offline unit tests for `src/backend/fastpath_config.py` (Spec 032).

Uses exclusively Python's standard-library `unittest` and `tempfile.TemporaryDirectory`.
"""

import json
import os
import sys
import tempfile
import time
import unittest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from fastpath_config import (
    FASTPATH_MODULES,
    FastPathConfigManager,
    validate_fastpath_config,
    validate_routine_steps,
    validate_trigger_phrase,
)


def _make_base_config() -> dict:
    return {
        "version": 1,
        "enabled_modules": {m: True for m in FASTPATH_MODULES},
        "apps": {
            "homophones": {"spotify": "Spotify"},
            "display_names": {"Spotify": "Spotify"},
            "voice_phrases": {"Spotify": "Abriendo Spotify."},
            "native_system_apps": {"Notepad": "notepad.exe"},
            "custom_apps": {},
        },
        "lighting": {"device_aliases": {}, "scene_voice_phrases": {}},
        "routines": {},
    }


class TestFastPathConfigValidation(unittest.TestCase):
    def test_validate_trigger_phrase_blocks_short_and_generic(self) -> None:
        ok_short, _, _ = validate_trigger_phrase("abc")
        self.assertFalse(ok_short)

        for generic in ("abre", "trabajo", "ver", "akai", "modo"):
            ok_gen, _, _ = validate_trigger_phrase(generic)
            self.assertFalse(ok_gen, msg=f"Should reject generic trigger '{generic}'")

        ok_valid, norm, _ = validate_trigger_phrase("  ¡Modo Estudio!  ")
        self.assertTrue(ok_valid)
        self.assertEqual(norm, "modo estudio")

    def test_validate_routine_steps_whitelist_and_bounds(self) -> None:
        valid_steps = [
            {"type": "app", "target": "Code"},
            {"type": "file", "target": r"C:\Temp\notes.txt"},
            {"type": "url", "target": "https://docs.python.org"},
            {"type": "scene", "target": "modo_calido"},
            {"type": "wait", "ms": 500},
        ]
        ok, errs = validate_routine_steps(valid_steps)
        self.assertTrue(ok, msg=str(errs))

        # > 8 pasos
        ok_len, _ = validate_routine_steps([{"type": "app", "target": "Code"}] * 9)
        self.assertFalse(ok_len)

        # wait fuera de [100, 3000] y bool
        for bad_wait in (50, 3500, True):
            ok_w, _ = validate_routine_steps([{"type": "wait", "ms": bad_wait}])
            self.assertFalse(ok_w, msg=f"Should reject wait={bad_wait!r}")

        # URLs peligrosas
        for bad_url in ("javascript:alert(1)", "file:///C:/Windows/calc.exe", "ftp://example.com"):
            ok_u, _ = validate_routine_steps([{"type": "url", "target": bad_url}])
            self.assertFalse(ok_u, msg=f"Should reject url={bad_url}")

        # Tipo fuera de lista blanca
        ok_cmd, _ = validate_routine_steps([{"type": "shell", "target": "whoami"}])
        self.assertFalse(ok_cmd)

    def test_validate_fastpath_config_rejects_bad_routine_trigger_or_traversal(self) -> None:
        cfg = _make_base_config()
        cfg["routines"]["bad"] = {
            "name": "Bad",
            "triggers": ["abc"],
            "enabled": True,
            "voice_phrase": "Hola",
            "cached_audio": None,
            "steps": [{"type": "app", "target": "Code"}],
        }
        ok, _ = validate_fastpath_config(cfg)
        self.assertFalse(ok)

        cfg["routines"]["bad"]["triggers"] = ["modo prueba"]
        cfg["routines"]["bad"]["cached_audio"] = "../secret.mp3"
        ok_trav, _ = validate_fastpath_config(cfg)
        self.assertFalse(ok_trav)

    def test_validate_optional_device_phrases(self) -> None:
        cfg = _make_base_config()
        cfg["lighting"]["device_phrases"] = {
            "escritorio": {"display_phrase": "del escritorio", "on": "Escritorio encendido", "off": "Escritorio apagado"},
            "lampara": "de la lámpara",
        }
        ok, errs = validate_fastpath_config(cfg)
        self.assertTrue(ok, msg=str(errs))

        cfg["lighting"]["device_phrases"] = {"escritorio": 123}
        ok_bad, _ = validate_fastpath_config(cfg)
        self.assertFalse(ok_bad)


class TestFastPathConfigManager(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_root = self._tmp.name
        self.cfg_path = os.path.join(self.tmp_root, "src", "akai_brain", "fast_path_config.json")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_fallback_to_blueprint_in_memory_without_writing_disk(self) -> None:
        mgr = FastPathConfigManager(repo_root=self.tmp_root)
        self.assertFalse(os.path.exists(self.cfg_path))
        snap = mgr.get_snapshot()
        self.assertTrue(snap.enabled_modules["apps"])
        self.assertIn("chrome", snap.homophones)
        self.assertNotIn("warp", snap.homophones)

    def test_reload_if_changed_performance_and_corrupt_retention(self) -> None:
        mgr = FastPathConfigManager(repo_root=self.tmp_root)
        payload = _make_base_config()
        mgr.save_config_atomic(payload, create_backup=False)
        self.assertFalse(mgr.reload_if_changed())

        # Medir recarga sin cambios (< 5 ms)
        t0 = time.perf_counter()
        changed = mgr.reload_if_changed()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertFalse(changed)
        self.assertLess(elapsed_ms, 5.0)

        # Editar externamente en disco (forzar cambio de tamaño y contenido)
        payload["apps"]["homophones"]["navegador"] = "Chrome"
        with open(self.cfg_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        self.assertTrue(mgr.reload_if_changed())
        self.assertEqual(mgr.get_snapshot().homophones.get("navegador"), "Chrome")

        # Corromper JSON en caliente -> retener última config válida en RAM
        with open(self.cfg_path, "w", encoding="utf-8") as f:
            f.write("{broken json !!!")
        self.assertFalse(mgr.reload_if_changed())
        self.assertEqual(mgr.get_snapshot().homophones.get("navegador"), "Chrome")

    def test_toggle_module_persists_atomic_with_backup_and_rejects_invalid(self) -> None:
        mgr = FastPathConfigManager(repo_root=self.tmp_root)
        mgr.save_config_atomic(_make_base_config(), create_backup=False)

        summary = mgr.toggle_module("lighting", False)
        self.assertFalse(summary["enabled_modules"]["lighting"])
        self.assertTrue(os.path.isfile(f"{self.cfg_path}.bak"))

        with open(self.cfg_path, "r", encoding="utf-8") as f:
            disk_data = json.load(f)
        self.assertFalse(disk_data["enabled_modules"]["lighting"])

        with self.assertRaises(ValueError):
            mgr.toggle_module("non_existent_module", False)

    def test_routines_catalog_health_and_individual_or_bulk_toggles(self) -> None:
        mgr = FastPathConfigManager(repo_root=self.tmp_root)
        valid_file = os.path.join(self.tmp_root, "notas.txt")
        with open(valid_file, "w", encoding="utf-8") as f:
            f.write("hola")
        missing_file = os.path.join(self.tmp_root, "no_existe.pdf")

        audio_dir = os.path.join(self.tmp_root, "assets", "cached_fastpath")
        os.makedirs(audio_dir, exist_ok=True)
        mp3_file = os.path.join(audio_dir, "routine_trabajo.mp3")
        with open(mp3_file, "wb") as f:
            f.write(b"ID3" + b"\x00" * 200)

        payload = _make_base_config()
        payload["routines"] = {
            "trabajo": {
                "name": "Entorno de Trabajo",
                "triggers": ["modo trabajo", "entorno de trabajo"],
                "enabled": True,
                "voice_phrase": "Listo, iniciando entorno de trabajo.",
                "cached_audio": "routine_trabajo.mp3",
                "steps": [
                    {"type": "app", "target": "Code"},
                    {"type": "file", "target": valid_file},
                    {"type": "url", "target": "https://github.com"},
                    {"type": "wait", "ms": 500},
                ],
            },
            "roto": {
                "name": "Rutina con Aviso",
                "triggers": ["rutina rota"],
                "enabled": True,
                "voice_phrase": "",
                "cached_audio": None,
                "steps": [
                    {"type": "file", "target": missing_file},
                    {"type": "scene", "target": "escena_inexistente"},
                ],
            },
        }
        mgr.save_config_atomic(payload, create_backup=False)

        cat = mgr.get_routines_catalog(known_scenes={"modo_normal"}, audio_cache_dir=audio_dir)
        self.assertTrue(cat["module_enabled"])
        self.assertEqual(cat["routines_total"], 2)
        self.assertEqual(cat["routines_active"], 2)
        self.assertEqual(cat["routines_warnings"], 1)

        by_id = {item["id"]: item for item in cat["routines"]}
        self.assertEqual(by_id["trabajo"]["health"], "ok")
        self.assertTrue(by_id["trabajo"]["has_cached_audio"])
        self.assertEqual(by_id["trabajo"]["steps"][3]["target"], "500 ms")

        self.assertEqual(by_id["roto"]["health"], "warning")
        self.assertFalse(by_id["roto"]["has_cached_audio"])
        self.assertEqual(by_id["roto"]["steps"][0]["status"], "warning")
        self.assertEqual(by_id["roto"]["steps"][1]["status"], "warning")

        # Toggle individual + backup .bak + KeyError
        summary = mgr.toggle_routine("trabajo", False)
        self.assertEqual(summary["routines_active"], 1)
        self.assertTrue(os.path.isfile(f"{self.cfg_path}.bak"))
        with self.assertRaises(KeyError):
            mgr.toggle_routine("no_existe", False)

        # Operación masiva
        summary_off = mgr.set_all_routines_enabled(False)
        self.assertEqual(summary_off["routines_active"], 0)
        summary_on = mgr.set_all_routines_enabled(True)
        self.assertEqual(summary_on["routines_active"], 2)


if __name__ == "__main__":
    unittest.main()
