"""Pruebas unitarias deterministas para Escala Proporcional Global (Spec 036).

Cubre la lógica pura de `src/backend/ui_scaling.py`, hidratación en `bootstrap.py`,
`blueprints/config.blueprint.json` y debounce en `tray_manager.py` usando únicamente
la librería estándar de Python (`unittest` + `tempfile.TemporaryDirectory`).
"""

import ast
import json
import math
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from bootstrap import _write_raw_atomic, run_bootstrap, update_config_atomic
from tray_manager import TrayManager
from ui_scaling import (
    ALLOWED_UI_SCALES,
    DEFAULT_UI_SCALE,
    DOCK_BASE_HEIGHT,
    DOCK_BASE_WIDTH_SPLIT,
    DOCK_MARGIN_PX,
    DOCK_MAX_HEIGHT,
    EXPANDED_DEFAULT_HEIGHT,
    EXPANDED_DEFAULT_WIDTH,
    EXPANDED_MIN_HEIGHT,
    EXPANDED_MIN_WIDTH,
    MINI_BOX_SIZE,
    MINI_CANVAS_SIZE,
    MINI_MARGIN_X,
    MINI_MARGIN_Y,
    MINI_PAD_SIZE,
    TOP_BREATH_MARGIN_LOGICAL_PX,
    build_ui_scale_payload,
    compute_dock_geometry,
    compute_dock_hit_rectangles,
    compute_expanded_geometry,
    compute_mini_geometry,
    compute_mini_snap_position,
    compute_onboarding_geometry,
    load_requested_ui_scale,
    load_spatial_memory,
    normalize_expanded_logical_size,
    preserve_or_normalize_expanded_size,
    resolve_dock_scale,
    resolve_effective_scale,
    sanitize_ui_scale,
    save_expanded_spatial_memory,
    save_mini_spatial_memory,
    save_requested_ui_scale,
)


class TestUiScaleSanitization(unittest.TestCase):
    def test_exact_six_levels(self) -> None:
        self.assertEqual(ALLOWED_UI_SCALES, (0.50, 0.75, 1.0, 1.25, 1.50, 1.75))
        for lvl in ALLOWED_UI_SCALES:
            self.assertEqual(sanitize_ui_scale(lvl), lvl)

    def test_snapping_intermediate_and_out_of_range(self) -> None:
        self.assertEqual(sanitize_ui_scale(1.37), 1.25)
        self.assertEqual(sanitize_ui_scale(1.38), 1.50)
        self.assertEqual(sanitize_ui_scale(0.1), 0.50)
        self.assertEqual(sanitize_ui_scale(0.25), 0.50)
        self.assertEqual(sanitize_ui_scale(3.0), 1.75)
        self.assertEqual(sanitize_ui_scale("1.5"), 1.50)

    def test_invalid_and_non_finite_values_fallback_to_default(self) -> None:
        for bad in (None, True, False, "abc", "", "   ", float("nan"), float("inf"), float("-inf"), [], {}):
            self.assertEqual(sanitize_ui_scale(bad), DEFAULT_UI_SCALE, f"Failed for {bad!r}")


class TestUiScalePersistence(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_missing_and_corrupt_config_detection_and_repair(self) -> None:
        scale, dirty = load_requested_ui_scale(repo_root=self.root)
        self.assertEqual(scale, 1.0)
        self.assertTrue(dirty)

        cfg_path = os.path.join(self.root, "config.json")
        with open(cfg_path, "w", encoding="utf-8") as f:
            f.write("{corrupt json")
        scale2, dirty2 = load_requested_ui_scale(repo_root=self.root)
        self.assertEqual(scale2, 1.0)
        self.assertTrue(dirty2)

        saved, ok = save_requested_ui_scale(1.25, repo_root=self.root)
        self.assertTrue(ok)
        self.assertEqual(saved, 1.25)
        loaded, dirty3 = load_requested_ui_scale(repo_root=self.root)
        self.assertEqual(loaded, 1.25)
        self.assertFalse(dirty3)

    def test_atomic_save_preserves_sibling_keys_and_clamping_never_mutates_disk(self) -> None:
        update_config_atomic(
            {"voice_volume": 0.65, "consumption_preset": "maximum", "ui": {"scale": 1.75}},
            repo_root=self.root,
        )
        # Simular monitor pequeño que acota 1.75 -> 0.75 en memoria sin escribir en disco
        res = resolve_dock_scale(1.75, (0, 0, 1366, 768), dpi_scale=1.25)
        self.assertTrue(res.is_clamped)
        self.assertEqual(res.effective_scale, 0.75)

        with open(os.path.join(self.root, "config.json"), "r", encoding="utf-8") as f:
            disk = json.load(f)
        self.assertEqual(disk["ui"]["scale"], 1.75)
        self.assertEqual(disk["voice_volume"], 0.65)
        self.assertEqual(disk["consumption_preset"], "maximum")

    def test_spatial_memory_sanitization_and_save(self) -> None:
        update_config_atomic(
            {"ui": {"spatial_memory": {"expanded_window": {"width": 100, "height": 50, "has_custom_geometry": True}}}},
            repo_root=self.root,
        )
        mem = load_spatial_memory(repo_root=self.root)
        self.assertEqual(mem["expanded_window"]["width"], EXPANDED_MIN_WIDTH)
        self.assertEqual(mem["expanded_window"]["height"], EXPANDED_MIN_HEIGHT)
        self.assertFalse(mem["expanded_window"]["has_custom_geometry"])  # x/y son None

        self.assertTrue(
            save_expanded_spatial_memory(
                {"x": 120, "y": 80, "width": 920, "height": 600, "monitor": "DISPLAY2", "has_custom_geometry": True},
                repo_root=self.root,
            )
        )
        self.assertTrue(
            save_mini_spatial_memory(
                {"x": 40, "y": 50, "monitor": "DISPLAY1", "has_custom_position": True},
                repo_root=self.root,
            )
        )
        mem2 = load_spatial_memory(repo_root=self.root)
        self.assertEqual(mem2["expanded_window"]["width"], 920)
        self.assertEqual(mem2["expanded_window"]["height"], 600)
        self.assertTrue(mem2["expanded_window"]["has_custom_geometry"])
        self.assertEqual(mem2["mini_widget"]["x"], 40)
        self.assertTrue(mem2["mini_widget"]["has_custom_position"])


class TestWorkAreaAndMultiMonitorResolution(unittest.TestCase):
    def test_1366x768_125dpi_clamps_1_0_to_0_75_with_breath_margin(self) -> None:
        geom = compute_dock_geometry((0, 0, 1366, 768), dpi_scale=1.25, requested_scale=1.0, has_left_module=True, settings_open=True)
        self.assertEqual(geom.effective_scale, 0.75)
        self.assertTrue(geom.is_clamped)
        self.assertGreaterEqual(geom.y_phys, math.ceil(TOP_BREATH_MARGIN_LOGICAL_PX * 1.25))

    def test_1920x1080_150dpi_clamps_1_75_to_1_0(self) -> None:
        res = resolve_dock_scale(1.75, (0, 0, 1920, 1080), dpi_scale=1.50)
        self.assertEqual(res.effective_scale, 1.0)
        self.assertTrue(res.is_clamped)
        self.assertEqual(res.max_allowed_scale, 1.0)

    def test_2560x1440_125dpi_allows_1_75_without_clamp(self) -> None:
        res = resolve_dock_scale(1.75, (0, 0, 2560, 1440), dpi_scale=1.25)
        self.assertEqual(res.effective_scale, 1.75)
        self.assertFalse(res.is_clamped)

    def test_multimonitor_transition_recovers_requested_scale(self) -> None:
        requested = 1.75
        small = resolve_dock_scale(requested, (0, 0, 1366, 768), dpi_scale=1.25)
        large = resolve_dock_scale(requested, (1366, 0, 1366 + 2560, 1440), dpi_scale=1.25)
        self.assertEqual(small.effective_scale, 0.75)
        self.assertTrue(small.is_clamped)
        self.assertEqual(large.effective_scale, 1.75)
        self.assertFalse(large.is_clamped)

    def test_tiny_640x480_150dpi_converges_to_0_50_floor(self) -> None:
        res = resolve_dock_scale(1.5, (0, 0, 640, 480), dpi_scale=1.50)
        self.assertEqual(res.effective_scale, 0.50)
        self.assertTrue(res.is_clamped)

        extreme = resolve_effective_scale(1.0, 514, 580, (0, 0, 200, 150), dpi_scale=1.50)
        self.assertEqual(extreme.effective_scale, 0.50)

    def test_ipc_payload_contract(self) -> None:
        res = resolve_dock_scale(1.5, (0, 0, 1920, 1080), dpi_scale=1.50)
        payload = build_ui_scale_payload(res, persisted=True)
        self.assertEqual(payload["ok"], True)
        self.assertEqual(payload["requested_scale"], 1.5)
        self.assertEqual(payload["effective_scale"], 1.0)
        self.assertEqual(payload["is_clamped"], True)
        self.assertEqual(payload["max_allowed_scale"], 1.0)
        self.assertEqual(payload["allowed_scales"], list(ALLOWED_UI_SCALES))
        self.assertEqual(payload["persisted"], True)


class TestDockHitRectangles(unittest.TestCase):
    def test_all_scales_and_dpis_produce_valid_non_clipping_rects(self) -> None:
        for dpi in (1.0, 1.25, 1.5):
            for eff in ALLOWED_UI_SCALES:
                phys = dpi * eff
                w_phys = max(1, int(round(DOCK_BASE_WIDTH_SPLIT * phys)))
                h_phys = max(1, int(round(DOCK_MAX_HEIGHT * phys)))
                for has_left in (False, True):
                    for settings_open in (False, True):
                        rects = compute_dock_hit_rectangles(w_phys, h_phys, phys, has_left, settings_open)
                        expected_len = 1 + (1 if settings_open else 0) + (1 if has_left else 0)
                        self.assertEqual(len(rects), expected_len)
                        for left, top, right, bottom in rects:
                            self.assertGreaterEqual(left, 0)
                            self.assertGreaterEqual(top, 0)
                            self.assertLessEqual(right, w_phys)
                            self.assertLessEqual(bottom, h_phys)
                            self.assertGreater(right, left)
                            self.assertGreater(bottom, top)
                        if not has_left:
                            # Cuadrante superior izquierdo (0,0) siempre click-through
                            for left, top, _, _ in rects:
                                self.assertFalse(left == 0 and top == 0)
                        else:
                            br_left = rects[0][0]
                            bl_right = rects[-1][2]
                            self.assertGreaterEqual(bl_right, br_left)


class TestWindowsGeometryAndNoDrift(unittest.TestCase):
    def test_mini_snap_all_four_corners_across_scales(self) -> None:
        work = (0, 0, 2560, 1440)
        for scale in (0.50, 1.0, 1.75):
            pad = int(round(MINI_PAD_SIZE * scale))
            box = int(round(MINI_BOX_SIZE * scale))
            mx = int(round(MINI_MARGIN_X * scale))
            my = int(round(MINI_MARGIN_Y * scale))
            expected_corners = {
                "br": (2560 - box - mx - pad, 1440 - box - my - pad),
                "bl": (mx - pad, 1440 - box - my - pad),
                "tr": (2560 - box - mx - pad, my - pad),
                "tl": (mx - pad, my - pad),
            }
            for name, (cx, cy) in expected_corners.items():
                res = compute_mini_snap_position(cx + 2, cy + 2, 500, 500, work, scale, None, 0, 0, None)
                self.assertEqual(res.active_snap_corner, name)
                self.assertEqual((res.new_x, res.new_y), (cx, cy))

    def test_mini_geometry_clamping(self) -> None:
        geom = compute_mini_geometry(
            (0, 0, 1920, 1040), (0, 0, 1920, 1080), True, 1.0, 1.0,
            {"x": 9999, "y": 9999, "has_custom_position": True},
        )
        self.assertEqual((geom.w_phys, geom.h_phys), (MINI_CANVAS_SIZE, MINI_CANVAS_SIZE))
        self.assertTrue(geom.clamped_to_work)
        self.assertLessEqual(geom.x_phys, 1920)
        self.assertLessEqual(geom.y_phys, 1080)

    def test_mini_shares_dock_effective_scale_when_dock_is_clamped(self) -> None:
        dock_geom = compute_dock_geometry((0, 0, 1366, 768), dpi_scale=1.25, requested_scale=1.75, has_left_module=True, settings_open=True)
        self.assertEqual(dock_geom.effective_scale, 0.75)

        mini_geom = compute_mini_geometry(
            (0, 0, 1366, 768), (0, 0, 1366, 768), True, 1.25, 1.75, None,
            dock_effective_scale=dock_geom.effective_scale,
        )
        self.assertEqual(mini_geom.effective_scale, 0.75)
        self.assertTrue(mini_geom.is_clamped)

        # Si el Mini-Widget se arrastra a un monitor aún más pequeño, puede bajar de dock_effective_scale sin superarlo
        tiny_mini = compute_mini_geometry(
            (0, 0, 120, 120), (0, 0, 120, 120), False, 1.50, 1.75, None,
            dock_effective_scale=dock_geom.effective_scale,
        )
        self.assertEqual(tiny_mini.effective_scale, 0.50)
        self.assertLessEqual(tiny_mini.effective_scale, dock_geom.effective_scale)

    def test_expanded_round_trip_zero_cumulative_drift(self) -> None:
        base_w, base_h = EXPANDED_DEFAULT_WIDTH, EXPANDED_DEFAULT_HEIGHT
        cur_w, cur_h = base_w, base_h
        for scale in (1.0, 1.50, 0.75, 1.0):
            phys_w = int(round(cur_w * scale))
            phys_h = int(round(cur_h * scale))
            cur_w, cur_h = preserve_or_normalize_expanded_size(phys_w, phys_h, cur_w, cur_h, 1.0, scale)
        self.assertEqual((cur_w, cur_h), (860, 520))

        # Redimensionado real sí actualiza tamaño base 1.0x correctamente
        resized_w, resized_h = normalize_expanded_logical_size(int(round(1000 * 1.5)), int(round(620 * 1.5)), 1.0, 1.5)
        self.assertEqual((resized_w, resized_h), (1000, 620))

    def test_expanded_clamps_on_small_secondary_monitor_without_mutating_state(self) -> None:
        state = {"x": None, "y": None, "width": 860, "height": 520, "has_custom_geometry": False}
        geom = compute_expanded_geometry((1920, 0, 1920 + 1024, 600), 1.25, 1.50, state)
        self.assertGreaterEqual(geom.x_phys, 1920)
        self.assertLessEqual(geom.x_phys + geom.w_phys, 1920 + 1024)
        self.assertGreaterEqual(geom.y_phys, math.ceil(24 * 1.25))
        self.assertLessEqual(geom.y_phys + geom.h_phys, 600)
        self.assertEqual(state["width"], 860)
        self.assertEqual(state["height"], 520)

    def test_onboarding_centered_and_respects_top_margin(self) -> None:
        geom = compute_onboarding_geometry((0, 0, 1920, 1040), 1.0, 1.0)
        self.assertEqual((geom.w_phys, geom.h_phys), (760, 620))
        self.assertEqual(geom.x_phys, (1920 - 760) // 2)
        self.assertGreaterEqual(geom.y_phys, 24)

        small_geom = compute_onboarding_geometry((0, 0, 800, 600), 1.0, 1.0)
        self.assertEqual(small_geom.effective_scale, 0.75)
        self.assertTrue(small_geom.is_clamped)
        self.assertGreaterEqual(small_geom.y_phys, 24)


class TestBlueprintAndTrayIntegration(unittest.TestCase):
    def test_blueprint_has_ui_scale_and_bootstrap_hydrates_cleanly(self) -> None:
        bp_path = os.path.join(_REPO_ROOT, "blueprints", "config.blueprint.json")
        with open(bp_path, "r", encoding="utf-8") as f:
            bp = json.load(f)
        self.assertEqual(bp["ui"]["scale"], 1.0)

        with tempfile.TemporaryDirectory() as tmp_dir:
            run_bootstrap(repo_root=tmp_dir)
            scale, dirty = load_requested_ui_scale(repo_root=tmp_dir)
            self.assertEqual(scale, 1.0)
            self.assertFalse(dirty)

            save_requested_ui_scale(1.5, repo_root=tmp_dir)
            run_bootstrap(repo_root=tmp_dir)
            scale_after, _ = load_requested_ui_scale(repo_root=tmp_dir)
            self.assertEqual(scale_after, 1.5)

    def test_tray_reset_ui_scale_debounce(self) -> None:
        evt = threading.Event()
        calls = []

        def _cb() -> None:
            calls.append(time.monotonic())
            evt.set()

        tm = TrayManager(icon_path="missing.ico", on_reset_ui_scale_cb=_cb)
        tm._handle_reset_ui_scale()
        tm._handle_reset_ui_scale()  # Bloqueado por debounce 0.5s
        self.assertTrue(evt.wait(timeout=1.0))
        time.sleep(0.05)
        self.assertEqual(len(calls), 1)

    def test_write_raw_atomic_retries_transient_winerror5_and_cleans_tmp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            target = os.path.join(tmp_dir, "config.json")
            real_replace = os.replace
            attempts = {"count": 0}

            def flaky_replace(src: str, dst: str) -> None:
                attempts["count"] += 1
                if attempts["count"] <= 3:
                    err = PermissionError(13, "Access is denied")
                    err.winerror = 5
                    raise err
                real_replace(src, dst)

            with mock.patch("bootstrap.os.replace", side_effect=flaky_replace), mock.patch("bootstrap.time.sleep"):
                _write_raw_atomic(target, '{"ok": true}\n')

            self.assertEqual(attempts["count"], 4)
            with open(target, "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), '{"ok": true}\n')
            self.assertEqual(os.listdir(tmp_dir), ["config.json"])

    def test_write_raw_atomic_cleans_tmp_when_retries_exhausted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            target = os.path.join(tmp_dir, "config.json")

            def always_locked(src: str, dst: str) -> None:
                err = PermissionError(13, "Access is denied")
                err.winerror = 5
                raise err

            with mock.patch("bootstrap.os.replace", side_effect=always_locked), mock.patch("bootstrap.time.sleep"):
                with self.assertRaises(PermissionError):
                    _write_raw_atomic(target, '{"ok": true}\n')

            self.assertEqual(os.listdir(tmp_dir), [])

    def test_dock_restores_to_primary_monitor_while_mini_keeps_secondary_monitor(self) -> None:
        primary_work = (0, 0, 2560, 1356)
        upper_work = (0, -1080, 1920, 0)
        upper_mon = (0, -1080, 1920, 0)
        mini_state = {"x": 1800, "y": -150, "has_custom_position": True}

        # El Mini-Widget permanece en el monitor secundario superior donde se dejó
        mini_geom = compute_mini_geometry(upper_work, upper_mon, False, 1.0, 1.0, mini_state, dock_effective_scale=1.0)
        self.assertGreaterEqual(mini_geom.x_phys, upper_work[0])
        self.assertLess(mini_geom.y_phys, 0)
        self.assertGreaterEqual(mini_geom.y_phys, upper_work[1])

        # Al desplegar, el Dock siempre se posiciona en el monitor principal (esquina inferior derecha)
        dock_geom = compute_dock_geometry(primary_work, 1.75, 1.0, has_left_module=True, settings_open=True, constant_canvas=True)
        self.assertGreaterEqual(dock_geom.x_phys, primary_work[0])
        self.assertGreaterEqual(dock_geom.y_phys, primary_work[1])
        self.assertEqual(dock_geom.x_phys + dock_geom.w_phys, primary_work[2] - int(round(DOCK_MARGIN_PX * 1.75 * dock_geom.effective_scale)))
        self.assertEqual(dock_geom.y_phys + dock_geom.h_phys, primary_work[3] - int(round(DOCK_MARGIN_PX * 1.75 * dock_geom.effective_scale)))

        # Verificación AST en core.py: ninguna función de Dock pasa `dock_window` a `_get_window_monitor_info`
        core_path = os.path.join(_REPO_ROOT, "src", "backend", "core.py")
        with open(core_path, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename=core_path)

        guarded_funcs = {
            "get_dock_physical_geometry",
            "get_mini_physical_geometry",
            "get_default_expanded_physical_geometry",
            "_sync_all_windows_ui_scale",
            "update_dock_hit_region",
            "_show_expanded_window",
            "get_ui_scale_state",
            "on_expanded_before_show",
        }
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in guarded_funcs:
                found.add(node.name)
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == "_get_window_monitor_info":
                        for arg in sub.args:
                            self.assertFalse(
                                isinstance(arg, ast.Name) and arg.id == "dock_window",
                                f"{node.name} no debe anclar el Dock al monitor actual de dock_window",
                            )
                            self.assertFalse(
                                any(isinstance(n, ast.Name) and n.id == "dock_window" for n in ast.walk(arg)),
                                f"{node.name} no debe depender de dock_window en _get_window_monitor_info",
                            )
        self.assertEqual(found, guarded_funcs)


if __name__ == "__main__":
    unittest.main()
