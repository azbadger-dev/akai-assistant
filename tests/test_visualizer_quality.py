"""
Pruebas unitarias puras para `src/backend/visualizer_quality.py` (Spec 039).

Sin dependencias externas (`unittest` stdlib) y sin tocar el `config.json` real.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch


_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import visualizer_quality as vq  # noqa: E402


class TestVisualizerQualitySanitize(unittest.TestCase):
    def test_valid_modes_exact_and_trimmed(self) -> None:
        for raw, expected in (
            ("auto", "auto"),
            ("high", "high"),
            ("low", "low"),
            ("  LOW  ", "low"),
            ("High", "high"),
            ("AUTO\n", "auto"),
        ):
            mode, fallback = vq.sanitize_visualizer_quality(raw)
            self.assertEqual(mode, expected)
            self.assertFalse(fallback)

    def test_invalid_or_missing_values_fallback_to_auto(self) -> None:
        for bad in (None, "", "   ", "ultra", "medium", 123, True, [], {}):
            mode, fallback = vq.sanitize_visualizer_quality(bad)
            self.assertEqual(mode, "auto")
            self.assertTrue(fallback)


class TestVisualizerQualityPersistence(unittest.TestCase):
    def test_blueprint_declares_default_auto(self) -> None:
        bp_path = os.path.join(_REPO_ROOT, "blueprints", "config.blueprint.json")
        with open(bp_path, "r", encoding="utf-8") as f:
            bp = json.load(f)
        self.assertIn("ui", bp)
        self.assertEqual(bp["ui"].get("visualizer_quality"), "auto")

    def test_load_missing_config_returns_auto(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mode, fallback = vq.load_visualizer_quality(repo_root=tmp)
            self.assertEqual(mode, "auto")
            self.assertTrue(fallback)

    def test_load_corrupt_config_returns_auto_and_logs_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = os.path.join(tmp, "config.json")
            with open(cfg_path, "w", encoding="utf-8") as f:
                f.write("{not valid json")
            mode, fallback = vq.load_visualizer_quality(repo_root=tmp)
            self.assertEqual(mode, "auto")
            self.assertTrue(fallback)
            log_path = os.path.join(tmp, "logs", "akai.log")
            self.assertTrue(os.path.exists(log_path))

    def test_load_invalid_value_normalizes_to_auto(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = os.path.join(tmp, "config.json")
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"ui": {"visualizer_quality": "turbo"}}, f)
            mode, fallback = vq.load_visualizer_quality(repo_root=tmp)
            self.assertEqual(mode, "auto")
            self.assertTrue(fallback)

    def test_save_preserves_ui_scale_and_spatial_memory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = os.path.join(tmp, "config.json")
            original = {
                "schema_version": 1,
                "voice_volume": 0.75,
                "ui": {
                    "scale": 1.25,
                    "spatial_memory": {
                        "expanded_window": {"x": 100, "y": 200, "width": 860, "height": 520, "monitor": "M1", "has_custom_geometry": True},
                        "mini_widget": {"x": 50, "y": 60, "monitor": "M1", "has_custom_position": True},
                    },
                },
            }
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump(original, f, indent=2)

            mode, persisted = vq.save_visualizer_quality("LOW", repo_root=tmp)
            self.assertEqual(mode, "low")
            self.assertTrue(persisted)

            with open(cfg_path, "r", encoding="utf-8") as f:
                saved = json.load(f)
            self.assertEqual(saved["voice_volume"], 0.75)
            self.assertEqual(saved["ui"]["scale"], 1.25)
            self.assertEqual(saved["ui"]["spatial_memory"], original["ui"]["spatial_memory"])
            self.assertEqual(saved["ui"]["visualizer_quality"], "low")

            loaded_mode, used_fallback = vq.load_visualizer_quality(repo_root=tmp)
            self.assertEqual(loaded_mode, "low")
            self.assertFalse(used_fallback)

    def test_save_write_error_returns_persisted_false(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(vq, "update_config_atomic", side_effect=PermissionError("locked")):
                mode, persisted = vq.save_visualizer_quality("high", repo_root=tmp)
            self.assertEqual(mode, "high")
            self.assertFalse(persisted)

    def test_payload_contract(self) -> None:
        self.assertEqual(
            vq.build_visualizer_quality_payload("low", persisted=True),
            {"ok": True, "mode": "low", "persisted": True},
        )
        self.assertEqual(
            vq.build_visualizer_quality_payload("invalid", persisted=False),
            {"ok": True, "mode": "auto", "persisted": False},
        )


class TestGpuRendererClassification(unittest.TestCase):
    def test_software_renderers_map_to_low(self) -> None:
        samples = [
            "Google Inc. (Google) ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)))",
            "llvmpipe (LLVM 15.0.7, 256 bits)",
            "Microsoft Basic Render Driver",
            "ANGLE (Microsoft, WARP Direct3D11)",
            "VMware SVGA 3D",
            "VirtualBox Graphics Adapter",
            "Mesa OffScreen",
        ]
        for renderer in samples:
            with self.subTest(renderer=renderer):
                self.assertEqual(
                    vq.classify_gpu_renderer(renderer),
                    {"profile": "low", "reason": "gpu_software"},
                )

    def test_integrated_gpus_map_to_low(self) -> None:
        samples = [
            "ANGLE (Intel, Intel(R) UHD Graphics 620 Direct3D11 vs_5_0 ps_5_0, D3D11)",
            "ANGLE (Intel, Intel(R) HD Graphics 4000 Direct3D11)",
            "ANGLE (Intel, Intel(R) Iris(R) Xe Graphics Direct3D11)",
            "ANGLE (Intel, Intel(R) Graphics Direct3D11)",
            "ANGLE (AMD, AMD Radeon(TM) Vega 8 Graphics Direct3D11)",
            "ANGLE (AMD, AMD Radeon(TM) Graphics Direct3D11)",
            "ANGLE (AMD, AMD Radeon 780M Direct3D11)",
            "ANGLE (AMD, AMD Radeon 660M Direct3D11)",
            "ANGLE (Qualcomm, Adreno (TM) 690)",
            "ARM Mali-G78",
        ]
        for renderer in samples:
            with self.subTest(renderer=renderer):
                self.assertEqual(
                    vq.classify_gpu_renderer(renderer),
                    {"profile": "low", "reason": "gpu_integrated"},
                )

    def test_dedicated_gpus_map_to_high(self) -> None:
        samples = [
            "ANGLE (NVIDIA, NVIDIA GeForce RTX 2060 (0x00001F08) Direct3D11 vs_5_0 ps_5_0, D3D11)",
            "ANGLE (NVIDIA, NVIDIA GeForce GTX 1650 Direct3D11)",
            "NVIDIA Quadro RTX 4000",
            "ANGLE (AMD, AMD Radeon RX 6700 XT Direct3D11)",
            "AMD Radeon Pro W6600",
            "ANGLE (Intel, Intel(R) Arc(TM) A770 Graphics Direct3D11)",
            "ANGLE (Intel, Intel Arc B580 Direct3D11)",
        ]
        for renderer in samples:
            with self.subTest(renderer=renderer):
                self.assertEqual(
                    vq.classify_gpu_renderer(renderer),
                    {"profile": "high", "reason": "gpu_dedicated"},
                )

    def test_unknown_or_empty_maps_to_high_unknown(self) -> None:
        for renderer, vendor in ((None, None), ("", ""), ("MysteryGPU 9000", "Acme")):
            self.assertEqual(
                vq.classify_gpu_renderer(renderer, vendor),
                {"profile": "high", "reason": "gpu_unknown"},
            )


if __name__ == "__main__":
    unittest.main()
