"""Offline unit tests for shared logger, extracted routine catalog, and QA modularity ratchet."""

import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
_TOOLS_DIR = os.path.join(_REPO_ROOT, "tools")
for _d in (_BACKEND_DIR, _TOOLS_DIR):
    if _d not in sys.path:
        sys.path.insert(0, _d)

from akai_logger import log_akai_message
import qa_baseline
from routine_catalog import build_routines_catalog


class TestAkaiLogger(unittest.TestCase):
    def test_log_akai_message_writes_formatted_line_and_fails_silently(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            log_akai_message("TestMod", "warning", "Evento de prueba", repo_root=tmp_dir)
            log_file = Path(tmp_dir) / "logs" / "akai.log"
            self.assertTrue(log_file.is_file())
            content = log_file.read_text(encoding="utf-8")
            self.assertIn("[TestMod] [WARNING] Evento de prueba", content)

            # Ruta bloqueada por un archivo regular llamado 'logs': debe fallar en silencio
            bad_root = Path(tmp_dir) / "blocked_root"
            bad_root.mkdir()
            (bad_root / "logs").write_text("not_a_dir", encoding="utf-8")
            log_akai_message("TestMod", "error", "No debe lanzar", repo_root=str(bad_root))


class TestRoutineCatalog(unittest.TestCase):
    def test_build_routines_catalog_health_and_cached_audio(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            existing_file = Path(tmp_dir) / "doc.txt"
            existing_file.write_text("ok", encoding="utf-8")

            audio_dir = Path(tmp_dir) / "cached_fastpath"
            audio_dir.mkdir()
            (audio_dir / "ok_audio.mp3").write_bytes(b"ID3" + b"\x00" * 150)

            snap = SimpleNamespace(
                enabled_modules={"routines": True},
                routines={
                    "sana": {
                        "name": "Rutina Sana",
                        "enabled": True,
                        "triggers": ["modo sano"],
                        "voice_phrase": "Listo.",
                        "cached_audio": "ok_audio.mp3",
                        "steps": [
                            {"type": "app", "target": "Code"},
                            {"type": "file", "target": str(existing_file)},
                            {"type": "url", "target": "https://example.com"},
                            {"type": "scene", "target": "modo_normal"},
                            {"type": "wait", "ms": 350},
                        ],
                    },
                    "aviso": {
                        "name": "Rutina Con Avisos",
                        "enabled": False,
                        "triggers": ["modo aviso"],
                        "voice_phrase": "",
                        "cached_audio": "../escape.mp3",
                        "steps": [
                            {"type": "file", "target": str(Path(tmp_dir) / "missing.txt")},
                            {"type": "scene", "target": "escena_fantasma"},
                            {"type": "url", "target": "javascript:alert(1)"},
                            {"type": "wait", "ms": 50},
                        ],
                    },
                },
            )

            cat = build_routines_catalog(
                snap,
                known_scenes={"modo_normal"},
                audio_cache_dir=str(audio_dir),
            )
            self.assertTrue(cat["module_enabled"])
            self.assertEqual(cat["routines_total"], 2)
            self.assertEqual(cat["routines_active"], 1)
            self.assertEqual(cat["routines_warnings"], 1)

            by_id = {r["id"]: r for r in cat["routines"]}
            self.assertEqual(by_id["sana"]["health"], "ok")
            self.assertTrue(by_id["sana"]["has_cached_audio"])
            self.assertEqual(by_id["sana"]["steps"][4]["target"], "350 ms")

            self.assertEqual(by_id["aviso"]["health"], "warning")
            self.assertFalse(by_id["aviso"]["has_cached_audio"])
            self.assertEqual(len(by_id["aviso"]["issues"]), 4)
            for step in by_id["aviso"]["steps"]:
                self.assertEqual(step["status"], "warning")


class TestModularityRatchet(unittest.TestCase):
    def test_repo_passes_modularity_check(self) -> None:
        res = qa_baseline.evaluate_modularity(Path(_REPO_ROOT))
        self.assertTrue(res["passed"], msg=f"Modularity issues: {res['issues']}")
        self.assertGreater(res["checked_files"], 10)

    def test_hard_cap_and_legacy_ratchet_failures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            backend = root / "src" / "backend"
            backend.mkdir(parents=True)

            # Archivo regular > 850 líneas -> FAIL
            (backend / "bloated_module.py").write_text(
                "\n".join(["x = 1"] * 860) + "\n", encoding="utf-8"
            )
            # Archivo legacy > ratchet -> FAIL
            (backend / "core.py").write_text(
                "\n".join(["y = 2"] * 120) + "\n", encoding="utf-8"
            )

            res = qa_baseline.evaluate_modularity(
                root,
                legacy_caps={"src/backend/core.py": 100},
            )
            self.assertFalse(res["passed"])
            self.assertEqual(len(res["issues"]), 2)
            joined = "\n".join(res["issues"])
            self.assertIn("bloated_module.py", joined)
            self.assertIn("core.py", joined)

    def test_warnings_without_failure_for_large_file_and_long_function(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            backend = root / "src" / "backend"
            backend.mkdir(parents=True)

            # Función > 120 líneas y archivo entre 700 y 850 líneas -> PASS con WARN
            body_lines = ["def very_long_func():"] + ["    a = 1"] * 130
            filler_lines = ["z = 0"] * (720 - len(body_lines))
            (backend / "near_limit.py").write_text(
                "\n".join(body_lines + filler_lines) + "\n", encoding="utf-8"
            )

            res = qa_baseline.evaluate_modularity(root, legacy_caps={})
            self.assertTrue(res["passed"])
            self.assertEqual(res["issues"], [])
            self.assertTrue(any("near_limit.py" in w and "700L" in w for w in res["warnings"]))
            self.assertTrue(any("very_long_func" in w for w in res["warnings"]))


if __name__ == "__main__":
    unittest.main()
