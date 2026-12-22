"""Offline unit tests for `src/backend/fast_path_router.py` (Spec 031).

Uses exclusively Python's standard-library `unittest` and `unittest.mock` (`0` external deps).
"""

import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import fast_path_router
from fast_path_router import (
    FastPathRouter,
    build_rgb_packet,
    build_warm_white_packet,
    has_foreign_location_or_target,
    is_scheduling_query,
    normalize_text,
    number_to_spanish_words,
)


class TestFastPathPureFunctions(unittest.TestCase):
    def test_normalize_text(self) -> None:
        self.assertEqual(normalize_text(""), "")
        self.assertEqual(normalize_text(None), "")  # type: ignore[arg-type]
        self.assertEqual(
            normalize_text("  ¡Hola, Sofía!   ¿Cómo   estás?  "),
            "hola sofia como estas",
        )
        self.assertEqual(normalize_text("ÑOÑO-123"), "nono123")

    def test_number_to_spanish_words(self) -> None:
        self.assertEqual(number_to_spanish_words(0), "cero")
        self.assertEqual(number_to_spanish_words(1), "uno")
        self.assertEqual(number_to_spanish_words(1, apocope=True), "un")
        self.assertEqual(number_to_spanish_words(15), "quince")
        self.assertEqual(number_to_spanish_words(21), "veintiuno")
        self.assertEqual(number_to_spanish_words(21, apocope=True), "veintiun")
        self.assertEqual(number_to_spanish_words(31, apocope=True), "treinta y un")
        self.assertEqual(number_to_spanish_words(35), "treinta y cinco")
        self.assertEqual(number_to_spanish_words(100), "cien")
        self.assertEqual(number_to_spanish_words(105), "ciento cinco")
        self.assertEqual(number_to_spanish_words(205), "doscientos cinco")
        self.assertEqual(number_to_spanish_words(999), "novecientos noventa y nueve")
        self.assertEqual(number_to_spanish_words(1999), "1999")
        self.assertEqual(number_to_spanish_words(-5), "menos cinco")

    def test_magic_home_packets_structure_and_checksum(self) -> None:
        pkt_rgb = build_rgb_packet(214, 11, 11)
        self.assertEqual(len(pkt_rgb), 8)
        self.assertEqual(pkt_rgb[0], 0x41)
        self.assertEqual(list(pkt_rgb[1:4]), [214, 11, 11])
        self.assertEqual(list(pkt_rgb[4:6]), [0x00, 0x00])
        self.assertEqual(pkt_rgb[6], 0x0F)
        self.assertEqual(pkt_rgb[7], sum(pkt_rgb[:7]) & 0xFF)

        # Clamping out-of-range values
        pkt_clamped = build_rgb_packet(-10, 300, 128)
        self.assertEqual(list(pkt_clamped[1:4]), [0, 255, 128])
        self.assertEqual(pkt_clamped[7], sum(pkt_clamped[:7]) & 0xFF)

        pkt_ww = build_warm_white_packet(50)
        self.assertEqual(len(pkt_ww), 8)
        self.assertEqual(pkt_ww[0], 0x41)
        self.assertEqual(list(pkt_ww[1:4]), [0x00, 0x00, 0x00])
        self.assertEqual(pkt_ww[4], int(round(50 * 2.55)))
        self.assertEqual(pkt_ww[5], 0x00)
        self.assertEqual(pkt_ww[6], 0x0F)
        self.assertEqual(pkt_ww[7], sum(pkt_ww[:7]) & 0xFF)

        pkt_ww_max = build_warm_white_packet(150)
        self.assertEqual(pkt_ww_max[4], 255)
        self.assertEqual(pkt_ww_max[7], sum(pkt_ww_max[:7]) & 0xFF)

    def test_scheduling_and_foreign_location_guards(self) -> None:
        self.assertTrue(is_scheduling_query("a que hora es la reunion"))
        self.assertTrue(is_scheduling_query("para que hora quedo"))
        self.assertFalse(is_scheduling_query("que hora es"))

        self.assertTrue(has_foreign_location_or_target("que hora es en rumania"))
        self.assertTrue(has_foreign_location_or_target("como esta el clima de tokio"))
        self.assertFalse(has_foreign_location_or_target("que hora es aqui"))
        self.assertFalse(
            has_foreign_location_or_target(
                "como esta el clima en medellin",
                local_location_text="Medellín, Colombia",
            )
        )
        self.assertTrue(
            has_foreign_location_or_target(
                "como esta el clima en bogota",
                local_location_text="Medellín, Colombia",
            )
        )


class TestFastPathRouterOffline(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_root = self._tmp.name
        brain_dir = os.path.join(self.tmp_root, "src", "akai_brain")
        os.makedirs(brain_dir, exist_ok=True)

        # Perfil temporal mínimo para probar saludo/ubicación sin tocar archivos vivos
        with open(os.path.join(brain_dir, "long_term_memory.json"), "w", encoding="utf-8") as f:
            json.dump(
                {
                    "contexto_general": [],
                    "reglas": [],
                    "contexto_usuario": [
                        {"title": "Nombre", "content": "Me llamo Azbadger"},
                        {"title": "Ubicación", "content": "Vivo en Medellín, Colombia"},
                    ],
                },
                f,
            )

        with open(os.path.join(brain_dir, "lighting_devices.json"), "w", encoding="utf-8") as f:
            json.dump(
                {
                    "devices": {
                        "monitor": {"ip": "127.0.0.10", "port": 5577},
                        "cama": {"ip": "127.0.0.11", "port": 5577},
                    }
                },
                f,
            )

        with open(os.path.join(brain_dir, "lighting_scenes.json"), "w", encoding="utf-8") as f:
            json.dump(
                {
                    "scenes": {
                        "modo_akai": {
                            "name": "Modo Akai",
                            "actions": {
                                "monitor": {"power": True, "mode": "colour", "rgb": [214, 11, 11]},
                                "cama": {"power": True, "mode": "colour", "rgb": [214, 11, 11]},
                            },
                        }
                    }
                },
                f,
            )

        self._indexer_patcher = patch.object(
            fast_path_router.StartMenuAppIndexer,
            "refresh_index",
            return_value=None,
        )
        self._indexer_patcher.start()
        self.router = FastPathRouter(repo_root=self.tmp_root)
        self.router.app_indexer._cache = {"spotify": r"C:\Fake\Spotify.exe"}
        self.router.app_indexer._last_index_time = 9999999999.0

    def tearDown(self) -> None:
        self._indexer_patcher.stop()
        self._tmp.cleanup()

    def test_silence_exclusion(self) -> None:
        self.assertIsNone(self.router.evaluate_and_execute("silencio"))
        self.assertIsNone(self.router.evaluate_and_execute("por favor silencio"))

    def test_shutdown_confirmation_and_negation(self) -> None:
        res = self.router.evaluate_and_execute("apaga la computadora")
        self.assertIsNotNone(res)
        assert res is not None
        self.assertEqual(res.action, "prompt_shutdown")
        self.assertTrue(res.espera_respuesta)

        self.assertIsNone(self.router.evaluate_and_execute("no apagues la pc"))

    def test_local_time_date_weather_vs_foreign_or_scheduling(self) -> None:
        time_res = self.router.evaluate_and_execute("qué hora es")
        self.assertIsNotNone(time_res)
        assert time_res is not None
        self.assertFalse(time_res.espera_respuesta)

        date_res = self.router.evaluate_and_execute("qué día es hoy")
        self.assertIsNotNone(date_res)

        self.assertIsNone(self.router.evaluate_and_execute("a qué hora es la reunión"))
        self.assertIsNone(self.router.evaluate_and_execute("qué hora es en Rumania"))

        with patch.object(
            fast_path_router,
            "fetch_local_weather",
            return_value=(24.0, "cielo despejado", "Medellín"),
        ) as mock_weather:
            weather_res = self.router.evaluate_and_execute("cómo está el clima")
            self.assertIsNotNone(weather_res)
            assert weather_res is not None
            self.assertIn("Medellín", weather_res.voz)
            self.assertIn("24°C", weather_res.texto_orbe)
            mock_weather.assert_called_once()

        with patch.object(fast_path_router, "fetch_local_weather") as mock_weather_foreign:
            self.assertIsNone(self.router.evaluate_and_execute("cómo está el clima en Tokio"))
            mock_weather_foreign.assert_not_called()

    def test_app_launch_by_homophone_with_mocked_launch(self) -> None:
        with patch.object(self.router.app_indexer, "launch_app", return_value=True) as mock_launch:
            res = self.router.evaluate_and_execute("abre espotifai")
            self.assertIsNotNone(res)
            assert res is not None
            self.assertEqual(res.texto_orbe, "Abriendo Spotify")
            mock_launch.assert_called_once()

        self.assertIsNone(self.router.evaluate_and_execute("abre el modo"))

    def test_lighting_scene_and_power_with_mocked_socket(self) -> None:
        import threading

        called_event = threading.Event()
        calls = []

        def _fake_send(ip: str, port: int, packet: bytes, timeout: float = 1.0) -> bool:
            calls.append((ip, port, packet))
            if len(calls) >= 4:
                called_event.set()
            return True

        with patch.object(fast_path_router, "send_raw_magic_home_packet", side_effect=_fake_send):
            res = self.router.evaluate_and_execute("pon el modo akai")
            self.assertIsNotNone(res)
            assert res is not None
            self.assertEqual(res.texto_orbe, "Modo Akai")

            res_off = self.router.evaluate_and_execute("apaga las luces")
            self.assertIsNotNone(res_off)
            assert res_off is not None
            self.assertEqual(res_off.texto_orbe, "Luces apagadas")

            self.assertTrue(called_event.wait(timeout=2.0))
            self.assertGreaterEqual(len(calls), 4)

    def test_truncated_commands_and_clarification_flow(self) -> None:
        cases = [
            ("abre", "clarify_app"),
            ("pon el modo", "clarify_scene"),
            ("enciende", "clarify_power_on"),
            ("apaga", "clarify_power_off"),
            ("pon", "clarify_ambiguous_pon"),
        ]
        for phrase, expected_action in cases:
            with self.subTest(phrase=phrase):
                res = self.router.evaluate_and_execute(phrase)
                self.assertIsNotNone(res)
                assert res is not None
                self.assertEqual(res.action, expected_action)
                self.assertTrue(res.espera_respuesta)

        # Cancelación de aclaración
        self.assertTrue(self.router.is_clarification_cancellation("ya nada"))
        self.assertTrue(self.router.is_clarification_cancellation("olvídalo akai"))
        self.assertFalse(self.router.is_clarification_cancellation("spotify"))

        cancel_res, escal = self.router.resolve_clarification("clarify_app", "ya nada")
        self.assertIsNotNone(cancel_res)
        assert cancel_res is not None
        self.assertEqual(cancel_res.action, "clarification_cancelled")
        self.assertIsNone(escal)

        # Resolución de app en 2do turno
        with patch.object(self.router.app_indexer, "launch_app", return_value=True) as mock_launch:
            app_res, app_escal = self.router.resolve_clarification("clarify_app", "espotifai")
            self.assertIsNotNone(app_res)
            assert app_res is not None
            self.assertEqual(app_res.texto_orbe, "Abriendo Spotify")
            self.assertIsNone(app_escal)
            mock_launch.assert_called_once()

        # Escalado contextual a Deep Brain cuando app no coincide
        miss_res, miss_escal = self.router.resolve_clarification("clarify_app", "Mi App Personal")
        self.assertIsNone(miss_res)
        self.assertEqual(miss_escal, "abre Mi App Personal")

        # Resolución de escena y apagado PC desde clarify_power_off
        with patch.object(fast_path_router, "send_raw_magic_home_packet", return_value=True):
            scene_res, scene_escal = self.router.resolve_clarification("clarify_scene", "akai")
            self.assertIsNotNone(scene_res)
            assert scene_res is not None
            self.assertEqual(scene_res.texto_orbe, "Modo Akai")
            self.assertIsNone(scene_escal)

        shut_res, shut_escal = self.router.resolve_clarification("clarify_power_off", "la computadora")
        self.assertIsNotNone(shut_res)
        assert shut_res is not None
        self.assertEqual(shut_res.action, "prompt_shutdown")
        self.assertIsNone(shut_escal)

        # Guarda anti-bucle ante nueva respuesta truncada
        abort_res, abort_escal = self.router.resolve_clarification("clarify_app", "abre")
        self.assertIsNotNone(abort_res)
        assert abort_res is not None
        self.assertEqual(abort_res.action, "clarification_aborted")
        self.assertIsNone(abort_escal)

    def test_module_toggles_disable_individual_domains(self) -> None:
        # Deshabilitar datetime -> hora y fecha retornan None
        self.router.config_manager.toggle_module("datetime", False)
        self.assertIsNone(self.router.evaluate_and_execute("qué hora es"))
        self.assertIsNone(self.router.evaluate_and_execute("qué día es hoy"))

        # Deshabilitar weather -> clima retorna None
        self.router.config_manager.toggle_module("weather", False)
        self.assertIsNone(self.router.evaluate_and_execute("cómo está el clima"))

        # Deshabilitar telemetry -> telemetría retorna None
        self.router.config_manager.toggle_module("telemetry", False)
        self.assertIsNone(self.router.evaluate_and_execute("telemetría"))

        # Deshabilitar lighting -> luces y aclaraciones de luces retornan None
        self.router.config_manager.toggle_module("lighting", False)
        self.assertIsNone(self.router.evaluate_and_execute("apaga las luces"))
        self.assertIsNone(self.router.evaluate_and_execute("enciende"))

        # Deshabilitar apps -> apps y aclaraciones de app retornan None
        self.router.config_manager.toggle_module("apps", False)
        self.assertIsNone(self.router.evaluate_and_execute("abre espotifai"))
        self.assertIsNone(self.router.evaluate_and_execute("abre"))

    def test_dynamic_lighting_device_and_empty_devices_neutral_response(self) -> None:
        # (a) Sin device_phrases -> fallback neutro portable
        devices_path = os.path.join(self.tmp_root, "src", "akai_brain", "lighting_devices.json")
        with open(devices_path, "w", encoding="utf-8") as f:
            json.dump({"devices": {"escritorio": {"name": "Escritorio", "ip": "127.0.0.77", "port": 5577}}}, f)

        fp_path = os.path.join(self.tmp_root, "src", "akai_brain", "fast_path_config.json")
        with open(os.path.join(_REPO_ROOT, "blueprints", "fast_path_config.blueprint.json"), "r", encoding="utf-8") as f:
            bp = json.load(f)
        bp["lighting"]["device_aliases"] = {"escritorio": ["escritorio", "led"]}
        with open(fp_path, "w", encoding="utf-8") as f:
            json.dump(bp, f, indent=2)

        with patch.object(fast_path_router, "send_raw_magic_home_packet", return_value=True):
            res = self.router.evaluate_and_execute("apaga el led")
            self.assertIsNotNone(res)
            assert res is not None
            self.assertEqual(res.voz, "Listo, apagando la luz de escritorio.")
            self.assertEqual(res.texto_orbe, "Escritorio apagada")

        # (b) Con device_phrases configurado -> fraseo exacto personalizado
        with open(devices_path, "w", encoding="utf-8") as f:
            json.dump({"devices": {"monitor": {"name": "Monitor", "ip": "127.0.0.78", "port": 5577}}}, f)
        bp["lighting"]["device_aliases"] = {"monitor": ["monitor", "barra"]}
        bp["lighting"]["device_phrases"] = {
            "monitor": {
                "display_phrase": "del monitor",
                "on": "Monitor encendido",
                "off": "Monitor apagado",
            }
        }
        with open(fp_path, "w", encoding="utf-8") as f:
            json.dump(bp, f, indent=2)

        with patch.object(fast_path_router, "send_raw_magic_home_packet", return_value=True):
            res_off = self.router.evaluate_and_execute("apaga la barra")
            self.assertIsNotNone(res_off)
            assert res_off is not None
            self.assertEqual(res_off.voz, "Listo, apagando la luz del monitor.")
            self.assertEqual(res_off.texto_orbe, "Monitor apagado")

            res_on = self.router.evaluate_and_execute("enciende el monitor")
            self.assertIsNotNone(res_on)
            assert res_on is not None
            self.assertEqual(res_on.voz, "Listo, encendiendo la luz del monitor.")
            self.assertEqual(res_on.texto_orbe, "Monitor encendido")

        # Sin dispositivos configurados -> respuesta neutra
        with open(devices_path, "w", encoding="utf-8") as f:
            json.dump({"devices": {}}, f)
        res_empty = self.router.evaluate_and_execute("apaga las luces")
        self.assertIsNotNone(res_empty)
        assert res_empty is not None
        self.assertEqual(res_empty.action, "no_lighting_devices")

    def test_dynamic_gpu_telemetry_without_hardcoded_model(self) -> None:
        with patch.object(fast_path_router, "_fetch_gpu_telemetry", return_value=(None, None)):
            res_no_gpu = fast_path_router.get_pc_telemetry_fast()
            self.assertNotIn("2060", res_no_gpu.voz)


if __name__ == "__main__":
    unittest.main()
