"""Offline unit tests for `akai-fastpath-manager` (`manage_fastpath.py`) (Spec 032).

Uses exclusively Python's standard-library `unittest` and `unittest.mock`.
"""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SKILL_SCRIPTS_DIR = os.path.join(
    _REPO_ROOT, "src", "akai_brain", ".agents", "skills", "akai-fastpath-manager", "scripts"
)
if _SKILL_SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SKILL_SCRIPTS_DIR)

import manage_fastpath


class TestFastPathManagerSkillCLI(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_root = self._tmp.name
        self.cfg_path = os.path.join(self.tmp_root, "fast_path_config.json")
        self.cache_dir = os.path.join(self.tmp_root, "cached_fastpath")
        with open(os.path.join(_REPO_ROOT, "blueprints", "fast_path_config.blueprint.json"), "r", encoding="utf-8") as f:
            bp = json.load(f)
        with open(self.cfg_path, "w", encoding="utf-8") as f:
            json.dump(bp, f, indent=2)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run_cli(self, *args: str) -> tuple[int, dict]:
        buf = io.StringIO()
        argv = list(args) + ["--config", self.cfg_path, "--cache-dir", self.cache_dir]
        with contextlib.redirect_stdout(buf):
            rc = manage_fastpath.main(argv)
        return rc, json.loads(buf.getvalue())

    def test_validate_list_and_toggle_module(self) -> None:
        rc_val, out_val = self._run_cli("--action", "validate")
        self.assertEqual(rc_val, 0)
        self.assertTrue(out_val["valid"])

        rc_tog, out_tog = self._run_cli("--action", "toggle_module", "--module", "lighting", "--enabled", "false")
        self.assertEqual(rc_tog, 0)
        self.assertFalse(out_tog["enabled_modules"]["lighting"])

        rc_list, out_list = self._run_cli("--action", "list_entries", "--kind", "modules")
        self.assertEqual(rc_list, 0)
        self.assertFalse(out_list["enabled_modules"]["lighting"])

    def test_add_app_auto_discovery_collision_and_remove(self) -> None:
        with patch.object(manage_fastpath.StartMenuAppIndexer, "refresh_index", return_value=None), \
             patch.object(manage_fastpath.StartMenuAppIndexer, "find_target_for_canonical", return_value=r"C:\Apps\Notion.exe"), \
             patch.object(manage_fastpath.FastPathAudioCache, "synthesize_and_cache", return_value="app_notion.mp3") as mock_tts:
            rc, out = self._run_cli(
                "--action", "add_app",
                "--name", "Notion",
                "--aliases", "notion,mis apuntes",
                "--voice", "Listo, abriendo Notion.",
            )
            self.assertEqual(rc, 0)
            self.assertEqual(out["status"], "ok")
            self.assertEqual(out["cached_audio"], "app_notion.mp3")
            self.assertTrue(out["backup_created"])
            mock_tts.assert_called_once()

        # Colisión sin --force bloqueada
        rc_col, out_col = self._run_cli(
            "--action", "add_app",
            "--name", "Obsidian",
            "--aliases", "mis apuntes",
            "--target", r"C:\Apps\Obsidian.exe",
            "--no-tts",
        )
        self.assertEqual(rc_col, 1)
        self.assertEqual(out_col["code"], "collision")

        # Sobrescritura permitida con --force
        rc_force, out_force = self._run_cli(
            "--action", "add_app",
            "--name", "Obsidian",
            "--aliases", "mis apuntes",
            "--target", r"C:\Apps\Obsidian.exe",
            "--force",
            "--no-tts",
        )
        self.assertEqual(rc_force, 0)
        self.assertEqual(out_force["app"], "Obsidian")

        # Crear archivo MP3 simulado para validar limpieza en remove_entry
        os.makedirs(self.cache_dir, exist_ok=True)
        mp3_path = os.path.join(self.cache_dir, "app_notion.mp3")
        with open(mp3_path, "wb") as f:
            f.write(b"ID3" + b"\x00" * 150)

        rc_rem, out_rem = self._run_cli("--action", "remove_entry", "--kind", "app", "--key", "Notion")
        self.assertEqual(rc_rem, 0)
        self.assertEqual(out_rem["removed_audio"], "app_notion.mp3")
        self.assertFalse(os.path.exists(mp3_path))

    def test_add_routine_validation_tts_fallback_and_remove(self) -> None:
        # Triggers cortos o genéricos bloqueados incluso con --force
        for bad_trig in ("abc", "abre", "trabajo"):
            rc_bad, out_bad = self._run_cli(
                "--action", "add_routine",
                "--id", "bad_r",
                "--name", "Bad",
                "--triggers", bad_trig,
                "--steps", '[{"type":"app","target":"Code"}]',
                "--force",
                "--no-tts",
            )
            self.assertEqual(rc_bad, 1)
            self.assertEqual(out_bad["code"], "invalid_trigger")

        # Fallo de red TTS no aborta el registro (cached_audio: null)
        with patch.object(manage_fastpath.FastPathAudioCache, "synthesize_and_cache", return_value=None):
            rc_ok, out_ok = self._run_cli(
                "--action", "add_routine",
                "--id", "modo_estudio",
                "--name", "Modo Estudio",
                "--triggers", "modo estudio,hora de estudiar",
                "--steps", '[{"type":"app","target":"Code"},{"type":"wait","ms":500},{"type":"url","target":"https://docs.python.org"}]',
            )
            self.assertEqual(rc_ok, 0)
            self.assertEqual(out_ok["routine_id"], "modo_estudio")
            self.assertIsNone(out_ok["cached_audio"])

        # Eliminar rutina limpia configuración
        rc_rem, out_rem = self._run_cli("--action", "remove_entry", "--kind", "routine", "--key", "modo_estudio")
        self.assertEqual(rc_rem, 0)
        self.assertEqual(out_rem["key"], "modo_estudio")


if __name__ == "__main__":
    unittest.main()
