"""Offline unit tests for `src/backend/routine_executor.py` and routine precedence (Spec 032).

Uses exclusively Python's standard-library `unittest` and `unittest.mock`.
"""

import json
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import fast_path_router
import routine_executor
from fast_path_router import FastPathRouter
from fastpath_config import FASTPATH_MODULES
from routine_executor import RoutineExecutor


class TestRoutineExecutorAndPrecedence(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_root = self._tmp.name
        brain_dir = os.path.join(self.tmp_root, "src", "akai_brain")
        cache_dir = os.path.join(self.tmp_root, "assets", "cached_fastpath")
        os.makedirs(brain_dir, exist_ok=True)
        os.makedirs(cache_dir, exist_ok=True)

        self.existing_file = os.path.join(self.tmp_root, "doc.txt")
        with open(self.existing_file, "w", encoding="utf-8") as f:
            f.write("notas")

        self.cached_mp3 = "routine_entorno_dev.mp3"
        with open(os.path.join(cache_dir, self.cached_mp3), "wb") as f:
            f.write(b"ID3" + b"\x00" * 200)

        with open(os.path.join(brain_dir, "lighting_devices.json"), "w", encoding="utf-8") as f:
            json.dump({"devices": {"escritorio": {"name": "Escritorio", "ip": "127.0.0.50", "port": 5577}}}, f)

        with open(os.path.join(brain_dir, "lighting_scenes.json"), "w", encoding="utf-8") as f:
            json.dump(
                {
                    "scenes": {
                        "modo_calido": {
                            "name": "Modo cálido",
                            "actions": {"escritorio": {"power": True, "mode": "white", "brightness": 30}},
                        }
                    }
                },
                f,
            )

        self.cfg_path = os.path.join(brain_dir, "fast_path_config.json")
        self._write_config(routines_enabled=True)

        self._indexer_patcher = patch.object(
            fast_path_router.StartMenuAppIndexer,
            "refresh_index",
            return_value=None,
        )
        self._indexer_patcher.start()
        self.router = FastPathRouter(repo_root=self.tmp_root)
        self.router.app_indexer._cache = {"code": r"C:\Fake\Code.exe", "spotify": r"C:\Fake\Spotify.exe"}
        self.router.app_indexer._last_index_time = 9999999999.0

    def tearDown(self) -> None:
        self._indexer_patcher.stop()
        self._tmp.cleanup()

    def _write_config(self, routines_enabled: bool = True, include_missing_file: bool = False) -> None:
        steps = [
            {"type": "app", "target": "Code"},
            {"type": "file", "target": os.path.join(self.tmp_root, "missing.pdf") if include_missing_file else self.existing_file},
            {"type": "url", "target": "https://docs.python.org"},
            {"type": "scene", "target": "modo_calido"},
        ]
        cfg = {
            "version": 1,
            "enabled_modules": {m: (routines_enabled if m == "routines" else True) for m in FASTPATH_MODULES},
            "apps": {
                "homophones": {"spotify": "Spotify", "code": "Code"},
                "display_names": {"Spotify": "Spotify", "Code": "Visual Studio Code"},
                "voice_phrases": {"Spotify": "Abriendo Spotify.", "Code": "Abriendo Code."},
                "native_system_apps": {},
                "custom_apps": {},
            },
            "lighting": {"device_aliases": {"escritorio": ["escritorio"]}, "scene_voice_phrases": {}},
            "routines": {
                "entorno_dev": {
                    "name": "Entorno Dev",
                    "triggers": ["entorno dev", "spotify"],  # Colisión intencional para validar precedencia
                    "enabled": True,
                    "voice_phrase": "Listo, preparando entorno dev.",
                    "cached_audio": self.cached_mp3,
                    "steps": steps,
                }
            },
        }
        with open(self.cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)

    def test_routine_precedence_and_module_toggle(self) -> None:
        with patch.object(self.router.app_indexer, "launch_app", return_value=True) as mock_app, \
             patch.object(routine_executor.os, "startfile", create=True) as mock_file, \
             patch.object(routine_executor.webbrowser, "open", return_value=True) as mock_url, \
             patch.object(fast_path_router, "send_raw_magic_home_packet", return_value=True):
            t0 = time.perf_counter()
            res = self.router.evaluate_and_execute("spotify")
            elapsed_ms = (time.perf_counter() - t0) * 1000.0

            self.assertIsNotNone(res)
            assert res is not None
            self.assertEqual(res.action, "routine:entorno_dev")
            self.assertIsNotNone(res.cached_audio_path)
            self.assertLess(elapsed_ms, 150.0)
            mock_app.assert_called_once()
            mock_file.assert_called_once_with(os.path.normpath(self.existing_file))
            mock_url.assert_called_once_with("https://docs.python.org")

        # Deshabilitar módulo routines -> debe delegar a apps ('spotify' abre app, o si no coincide retorna None)
        self.router.config_manager.toggle_module("routines", False)
        with patch.object(self.router.app_indexer, "launch_app", return_value=True):
            res_disabled = self.router.evaluate_and_execute("entorno dev")
            self.assertIsNone(res_disabled)

    def test_partial_failure_continues_remaining_steps_and_disables_cached_audio(self) -> None:
        self._write_config(routines_enabled=True, include_missing_file=True)
        with patch.object(self.router.app_indexer, "launch_app", return_value=True) as mock_app, \
             patch.object(routine_executor.webbrowser, "open", return_value=True) as mock_url, \
             patch.object(fast_path_router, "send_raw_magic_home_packet", return_value=True):
            res = self.router.evaluate_and_execute("entorno dev")
            self.assertIsNotNone(res)
            assert res is not None
            self.assertEqual(res.action, "routine:entorno_dev:partial")
            self.assertIn("se omitieron", res.voz)
            self.assertIsNone(res.cached_audio_path)
            mock_app.assert_called_once()
            mock_url.assert_called_once()

    def test_async_wait_tail_runs_without_blocking_dispatch(self) -> None:
        executor = RoutineExecutor(repo_root=self.tmp_root)
        url_called = threading.Event()

        def _fake_open(url: str) -> bool:
            url_called.set()
            return True

        routine_def = {
            "name": "Con Pausa",
            "steps": [
                {"type": "file", "target": self.existing_file},
                {"type": "wait", "ms": 150},
                {"type": "url", "target": "https://example.com"},
            ],
        }
        with patch.object(routine_executor.os, "startfile", create=True), \
             patch.object(routine_executor.webbrowser, "open", side_effect=_fake_open), \
             patch.object(routine_executor.time, "sleep") as mock_sleep:
            t0 = time.perf_counter()
            summary = executor.execute_routine(
                "con_pausa",
                routine_def,
                app_indexer=self.router.app_indexer,
                scene_manager=self.router.scene_manager,
                device_manager=self.router.device_manager,
                config_snapshot=self.router.config_manager.get_snapshot(),
            )
            dispatch_ms = (time.perf_counter() - t0) * 1000.0
            self.assertLess(dispatch_ms, 150.0)
            self.assertTrue(summary.has_async_tail)
            self.assertEqual(summary.immediate_ok, 1)
            self.assertTrue(url_called.wait(timeout=1.5))
            mock_sleep.assert_called_once_with(0.15)


if __name__ == "__main__":
    unittest.main()
