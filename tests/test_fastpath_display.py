"""Pruebas unitarias deterministas para Spec 034: Fast-Path de Pantallas, Brillo y Paso `display`.

Usa exclusivamente `unittest` (stdlib) y un `FakeDisplayBackend` inyectado (0 hardware real).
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

import fastpath_config
import fastpath_display
from fast_path_router import FastPathResult, FastPathRouter
from routine_catalog import build_routines_catalog
from routine_executor import RoutineExecutor


class FakeDisplayBackend:
    """Backend falso en RAM para simular `display_control.py` sin Win32/DDC/WMI."""

    def __init__(self, mode: str = "ok") -> None:
        self.mode = mode
        self.calls = []
        self.power_off_event = threading.Event()

    def handle_list_or_get(self, action: str, target: str) -> dict:
        self.calls.append(("get", action, target))
        if self.mode == "raise":
            raise RuntimeError("Fallo simulado WMI")
        if self.mode == "unsupported":
            return {"status": "unsupported", "action": action, "monitors": []}
        if target == "9":
            return {"status": "error", "action": action, "available_monitors": [1, 2, 3]}
        if target in ("1", "2"):
            idx = int(target)
            return {
                "status": "ok",
                "action": action,
                "monitors": [{"index": idx, "name": f"Mon{idx}", "supported": True, "brightness": 65}],
            }
        return {
            "status": "ok",
            "action": action,
            "monitors": [
                {"index": 1, "name": "Mon1", "supported": True, "brightness": 70},
                {"index": 2, "name": "Mon2", "supported": True, "brightness": 50},
            ],
        }

    def handle_set_or_adjust(self, action: str, target: str, value, delta) -> dict:
        self.calls.append(("change", action, target, value, delta))
        if self.mode == "raise":
            raise RuntimeError("Fallo simulado DDC/CI")
        if self.mode == "unsupported":
            return {"status": "unsupported", "action": action, "updated": [], "unsupported": [{"index": 1}], "failed": []}
        if target == "9":
            return {"status": "error", "action": action, "available_monitors": [1, 2]}
        pct = int(value) if action == "set" else max(0, min(100, 60 + int(delta or 0)))
        if self.mode == "partial":
            return {
                "status": "partial",
                "action": action,
                "updated": [{"index": 1, "brightness": pct}, {"index": 2, "brightness": pct}],
                "unsupported": [{"index": 3, "reason": "ddc_ci_unsupported"}],
                "failed": [],
            }
        if self.mode == "partial_diff":
            return {
                "status": "partial",
                "action": action,
                "updated": [{"index": 1, "brightness": 60}, {"index": 2, "brightness": 80}],
                "unsupported": [{"index": 3}],
                "failed": [],
            }
        idx = int(target) if str(target).isdigit() else 1
        return {
            "status": "ok",
            "action": action,
            "updated": [{"index": idx, "brightness": pct}],
            "unsupported": [],
            "failed": [],
        }

    def handle_power_off(self, delay: float = 1.5) -> dict:
        self.calls.append(("power-off", delay))
        self.power_off_event.set()
        if self.mode == "power_fail":
            return {"status": "error", "action": "power-off", "executed": False, "message": "Win32 error"}
        return {"status": "ok", "action": "power-off", "delay_seconds": delay, "executed": True}


class TestDisplayIntentParser(unittest.TestCase):
    def test_set_digits_words_and_presets(self) -> None:
        cases = [
            ("pon el brillo al 40%", ("set", "all", 40, None)),
            ("pon el brillo al cuarenta y cinco por ciento", ("set", "all", 45, None)),
            ("fija el brillo en cero", ("set", "all", 0, None)),
            ("pon el brillo al cien", ("set", "all", 100, None)),
            ("pon el brillo al 150", ("set", "all", 100, None)),
            ("pon el brillo al minimo", ("set", "all", 0, None)),
            ("brillo a la mitad", ("set", "all", 50, None)),
            ("sube el brillo al maximo", ("set", "all", 100, None)),
            ("baja el brillo al 30", ("set", "all", 30, None)),
            ("sube el brillo a 80", ("set", "all", 80, None)),
            ("pon la pantalla 2 al 75", ("set", "2", 75, None)),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                intent = fastpath_display.parse_display_intent(text)
                self.assertIsNotNone(intent)
                self.assertEqual((intent.action, intent.monitor, intent.value, intent.delta), expected)

    def test_adjust_get_and_monitor_selectors(self) -> None:
        cases = [
            ("sube el brillo", ("adjust", "all", None, 20)),
            ("baja el brillo", ("adjust", "all", None, -20)),
            ("sube un poco el brillo", ("adjust", "all", None, 20)),
            ("atenua las pantallas", ("adjust", "all", None, -20)),
            ("sube el brillo 15", ("adjust", "all", None, 15)),
            ("baja el brillo un 10 por ciento", ("adjust", "all", None, -10)),
            ("baja el brillo veinticinco", ("adjust", "all", None, -25)),
            ("sube el brillo del monitor principal", ("adjust", "1", None, 20)),
            ("baja el brillo del monitor secundario 15", ("adjust", "2", None, -15)),
            ("pon el brillo del tercer monitor al 60", ("set", "3", 60, None)),
            ("pon el brillo de la pantalla 4 al 25", ("set", "4", 25, None)),
            ("sube el brillo de todos los monitores", ("adjust", "all", None, 20)),
            ("que brillo tengo", ("get", "all", None, None)),
            ("cuanto brillo tiene el monitor 2", ("get", "2", None, None)),
            ("brillo actual", ("get", "all", None, None)),
            ("apaga las pantallas", ("power-off", "all", None, None)),
            ("dormir monitores", ("power-off", "all", None, None)),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                intent = fastpath_display.parse_display_intent(text)
                self.assertIsNotNone(intent)
                self.assertEqual((intent.action, intent.monitor, intent.value, intent.delta), expected)

    def test_anti_collision_guards(self) -> None:
        blocked = [
            "",
            "silencio",
            "silencio apaga las pantallas",
            "baja el brillo de la lampara",
            "sube el brillo de la tira led",
            "pon el brillo de la luz al 50",
            "baja el brillo del foco de la habitacion",
            "pon el brillo del escritorio al 40",
            "apaga la computadora",
            "apaga la pantalla de mi pc",
            "apaga el sistema windows",
            "sube el volumen del monitor",
            "baja el audio de la pantalla",
            "no bajes el brillo",
            "nunca apagues las pantallas",
            "sin brillo",
            "apaga las pantallas en 5 minutos",
            "baja el brillo a las 10",
            "apaga las pantallas despues de comer",
            "cuando termine baja el brillo",
            "por que baja el brillo solo",
            "como funciona el brillo de las pantallas",
            "explicame que es el brillo nits",
            "cuentame sobre los monitores",
            "apaga",
        ]
        for text in blocked:
            with self.subTest(text=text):
                res = fastpath_display.parse_display_intent(text, lighting_aliases={"escritorio", "cama"})
                self.assertIsNone(res)


class TestDisplayExecutionAndFallbacks(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_root = self._tmp.name

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_set_partial_unsupported_missing_and_get(self) -> None:
        partial_res = fastpath_display.evaluate_display_command(
            "pon el brillo al 40%", display_backend=FakeDisplayBackend("partial"), repo_root=self.tmp_root
        )
        self.assertIsInstance(partial_res, FastPathResult)
        self.assertEqual(partial_res.action, "display:set")
        self.assertIn("pantallas compatibles", partial_res.voz)
        self.assertIn("40%", partial_res.voz)

        diff_res = fastpath_display.evaluate_display_command(
            "sube el brillo", display_backend=FakeDisplayBackend("partial_diff"), repo_root=self.tmp_root
        )
        self.assertEqual(diff_res.action, "display:adjust")
        self.assertIn("monitor 1 al 60%", diff_res.voz)

        unsup = fastpath_display.evaluate_display_command(
            "baja el brillo", display_backend=FakeDisplayBackend("unsupported"), repo_root=self.tmp_root
        )
        self.assertEqual(unsup.action, "display:adjust:unsupported")
        self.assertIn("compatible", unsup.voz)

        missing = fastpath_display.evaluate_display_command(
            "pon el brillo del monitor 9 al 50", display_backend=FakeDisplayBackend("ok"), repo_root=self.tmp_root
        )
        self.assertEqual(missing.action, "display:set:error")
        self.assertIn("2 pantallas", missing.voz)

        get_multi = fastpath_display.evaluate_display_command(
            "que brillo tengo", display_backend=FakeDisplayBackend("ok"), repo_root=self.tmp_root
        )
        self.assertEqual(get_multi.action, "display:get")
        self.assertIn("monitor 1 al 70%", get_multi.voz)

    def test_power_off_async_and_missing_backend_graceful(self) -> None:
        backend = FakeDisplayBackend("ok")
        res = fastpath_display.evaluate_display_command(
            "apaga las pantallas",
            display_backend=backend,
            repo_root=self.tmp_root,
            async_power_off=True,
            power_off_delay=0.01,
        )
        self.assertEqual(res.action, "display:power-off")
        self.assertFalse(res.espera_respuesta)
        self.assertTrue(backend.power_off_event.wait(timeout=1.5))

        err_res = fastpath_display.evaluate_display_command(
            "sube el brillo", display_backend=FakeDisplayBackend("raise"), repo_root=self.tmp_root
        )
        self.assertEqual(err_res.action, "display:adjust:error")
        self.assertTrue(os.path.isfile(os.path.join(self.tmp_root, "logs", "akai.log")))

        no_backend = fastpath_display.evaluate_display_command("sube el brillo", repo_root=self.tmp_root)
        self.assertEqual(no_backend.action, "display:adjust:error")


class TestFastPathRouterAndConfigDisplay(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_root = self._tmp.name
        brain_dir = os.path.join(self.tmp_root, "src", "akai_brain")
        os.makedirs(brain_dir, exist_ok=True)
        with open(os.path.join(_REPO_ROOT, "blueprints", "fast_path_config.blueprint.json"), "r", encoding="utf-8") as f:
            bp = json.load(f)
        bp["lighting"]["device_aliases"] = {"desk_strip": ["escritorio", "tira escritorio"]}
        bp["routines"] = {
            "modo_noche": {
                "name": "Modo Noche",
                "enabled": True,
                "triggers": ["modo noche"],
                "voice_phrase": "Listo, activando modo noche.",
                "steps": [
                    {"type": "display", "action": "set", "value": 20, "monitor": "all"},
                    {"type": "display", "action": "adjust", "delta": -10, "monitor": "1"},
                    {"type": "display", "action": "power-off", "delay": 0.01},
                ],
            }
        }
        with open(os.path.join(brain_dir, "fast_path_config.json"), "w", encoding="utf-8") as f:
            json.dump(bp, f, indent=2)
        with open(os.path.join(brain_dir, "lighting_devices.json"), "w", encoding="utf-8") as f:
            json.dump({"devices": {"desk_strip": {"name": "Escritorio", "ip": "127.0.0.1"}}}, f)
        with open(os.path.join(brain_dir, "lighting_scenes.json"), "w", encoding="utf-8") as f:
            json.dump({"scenes": {}}, f)
        self.router = FastPathRouter(repo_root=self.tmp_root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_router_dispatch_toggle_clarification_and_latency(self) -> None:
        backend = FakeDisplayBackend("ok")
        with patch("fastpath_display._load_display_control_module", return_value=backend):
            t0 = time.perf_counter()
            res = self.router.evaluate_and_execute("pon el brillo al 35%")
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            self.assertIsNotNone(res)
            self.assertEqual(res.action, "display:set")
            self.assertLess(elapsed_ms, 150.0)

            # Alias de luz NO debe caer en display
            self.assertIsNone(self.router.evaluate_and_execute("baja el brillo del escritorio"))

            # Apagar PC mantiene prompt_shutdown
            shut = self.router.evaluate_and_execute("apaga la computadora")
            self.assertIsNotNone(shut)
            self.assertEqual(shut.action, "prompt_shutdown")

            # Truncado "apaga" -> clarify_power_off -> "las pantallas"
            clar = self.router.evaluate_and_execute("apaga")
            self.assertEqual(clar.action, "clarify_power_off")
            resolved, escalated = self.router.resolve_clarification("clarify_power_off", "las pantallas")
            self.assertIsNone(escalated)
            self.assertEqual(resolved.action, "display:power-off")

            # Paso 2 autónomo en clarify_app
            auto_res, auto_esc = self.router.resolve_clarification("clarify_app", "mejor sube el brillo")
            self.assertIsNone(auto_esc)
            self.assertEqual(auto_res.action, "display:adjust")

            # Desactivar display omite intercepción, pero clarify_power_off sigue funcionando si lighting=True
            self.router.config_manager.toggle_module("display", False)
            self.assertIsNone(self.router.evaluate_and_execute("pon el brillo al 50%"))

            # Si lighting=False y display=True, "apaga" sigue pidiendo aclaración clarify_power_off
            self.router.config_manager.toggle_module("display", True)
            self.router.config_manager.toggle_module("lighting", False)
            clar2 = self.router.evaluate_and_execute("apaga")
            self.assertEqual(clar2.action, "clarify_power_off")

    def test_v1_legacy_config_compatibility_and_routine_pipeline(self) -> None:
        with open(os.path.join(_REPO_ROOT, "blueprints", "fast_path_config.blueprint.json"), "r", encoding="utf-8") as f:
            legacy = json.load(f)
        legacy["enabled_modules"].pop("display", None)
        ok, errors = fastpath_config.validate_fastpath_config(legacy)
        self.assertTrue(ok, errors)
        compiled = fastpath_config.compile_fastpath_config(legacy)
        self.assertTrue(compiled.enabled_modules["display"])

        legacy_bad = json.loads(json.dumps(legacy))
        legacy_bad["enabled_modules"]["display"] = "yes"
        ok_bad, _ = fastpath_config.validate_fastpath_config(legacy_bad)
        self.assertFalse(ok_bad)

        # Validación de pasos display válidos e inválidos
        valid_steps = [
            {"type": "display", "action": "set", "value": 30, "monitor": "all"},
            {"type": "display", "action": "adjust", "delta": -20, "monitor": "1"},
            {"type": "display", "action": "power-off", "delay": 1.5},
        ]
        self.assertTrue(fastpath_config.validate_routine_steps(valid_steps)[0])
        for bad in (
            [{"type": "display", "action": "set", "value": 101}],
            [{"type": "display", "action": "adjust", "delta": 0}],
            [{"type": "display", "action": "power-off", "delay": 15.0}],
            [{"type": "display", "action": "set", "value": 50, "monitor": "abc"}],
            [{"type": "display", "action": "unknown"}],
        ):
            self.assertFalse(fastpath_config.validate_routine_steps(bad)[0], bad)

        # Catálogo de rutinas
        snap = self.router.config_manager.get_snapshot()
        catalog = build_routines_catalog(snap)
        steps = catalog["routines"][0]["steps"]
        self.assertEqual(steps[0]["target"], "Brillo 20% (todos)")
        self.assertEqual(steps[1]["target"], "Brillo -10% (Mon 1)")
        self.assertEqual(steps[2]["target"], "Apagar pantallas")
        self.assertEqual(steps[0]["status"], "ok")

        bad_snap = type("Snap", (), {
            "enabled_modules": {"routines": True},
            "routines": {"bad_r": {"name": "Bad", "enabled": True, "triggers": ["test bad"], "steps": [{"type": "display", "action": "set", "value": 999}]}},
        })()
        bad_cat = build_routines_catalog(bad_snap)
        self.assertEqual(bad_cat["routines"][0]["steps"][0]["status"], "warning")

        # Ejecución de rutina con paso display exitoso y paso fallido tolerante
        backend_ok = FakeDisplayBackend("ok")
        executor = RoutineExecutor(repo_root=self.tmp_root, display_backend=backend_ok)
        summary_ok = executor.execute_routine("modo_noche", snap.routines["modo_noche"], None, None, None, snap)
        self.assertEqual(summary_ok.immediate_ok, 3)
        self.assertEqual(summary_ok.immediate_failed, 0)
        self.assertTrue(backend_ok.power_off_event.wait(timeout=1.5))

        executor_fail = RoutineExecutor(repo_root=self.tmp_root, display_backend=FakeDisplayBackend("unsupported"))
        summary_fail = executor_fail.execute_routine("modo_noche", snap.routines["modo_noche"], None, None, None, snap)
        self.assertEqual(summary_fail.immediate_failed, 2)
        self.assertEqual(summary_fail.immediate_ok, 1)
        self.assertTrue(os.path.isfile(os.path.join(self.tmp_root, "logs", "akai.log")))


if __name__ == "__main__":
    unittest.main()
