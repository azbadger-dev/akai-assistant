"""Offline unit tests for `akai-os-control` (`display_control.py`) (Spec 033).

Uses exclusively Python's standard-library `unittest` and `unittest.mock`.
"""

import contextlib
import io
import json
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SKILL_SCRIPTS_DIR = os.path.join(
    _REPO_ROOT, "src", "akai_brain", ".agents", "skills", "akai-os-control", "scripts"
)
if _SKILL_SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SKILL_SCRIPTS_DIR)

import display_control


def _make_sample_monitors() -> list[dict]:
    return [
        {
            "name": "Generic Non-PnP Monitor",
            "primary": False,
            "bounds": {"left": 442, "top": 823, "right": 1027, "bottom": 1166},
            "supported": False,
            "backend": "ddc_ci",
            "reason": "ddc_ci_unsupported",
        },
        {
            "name": "Generic PnP Monitor",
            "primary": False,
            "bounds": {"left": 179, "top": -617, "right": 1276, "bottom": 0},
            "supported": True,
            "backend": "ddc_ci",
            "brightness": 85,
            "raw_min": 0,
            "raw_current": 85,
            "raw_max": 100,
        },
        {
            "name": "G27q-20",
            "primary": True,
            "bounds": {"left": 0, "top": 0, "right": 1463, "bottom": 823},
            "supported": True,
            "backend": "ddc_ci",
            "brightness": 40,
            "raw_min": 0,
            "raw_current": 40,
            "raw_max": 100,
        },
    ]


class TestDisplayControlPureLogic(unittest.TestCase):
    def test_clamp_percentage_and_delay(self) -> None:
        self.assertEqual(display_control.clamp_percentage(-10), 0)
        self.assertEqual(display_control.clamp_percentage(0), 0)
        self.assertEqual(display_control.clamp_percentage(64), 64)
        self.assertEqual(display_control.clamp_percentage(150), 100)
        self.assertEqual(display_control.clamp_delay(-2.5), 0.0)
        self.assertEqual(display_control.clamp_delay(1.5), 1.5)
        self.assertEqual(display_control.clamp_delay(25.0), 10.0)

    def test_scaling_0_to_100_and_0_to_255_and_degenerate_range(self) -> None:
        self.assertEqual(display_control.raw_to_percent(81, 0, 100), 81)
        self.assertEqual(display_control.percent_to_raw(81, 0, 100), 81)
        self.assertEqual(display_control.raw_to_percent(255, 0, 255), 100)
        self.assertEqual(display_control.raw_to_percent(128, 0, 255), 50)
        self.assertEqual(display_control.percent_to_raw(50, 0, 255), 128)
        self.assertEqual(display_control.percent_to_raw(150, 0, 255), 255)
        self.assertEqual(display_control.raw_to_percent(50, 50, 50), 0)
        self.assertEqual(display_control.percent_to_raw(80, 50, 50), 50)

    def test_sort_monitors_primary_first_and_secondary_coords(self) -> None:
        raw = [
            {"name": "Right", "primary": False, "bounds": {"left": 1920, "top": 0}},
            {"name": "LeftBottom", "primary": False, "bounds": {"left": -1920, "top": 500}},
            {"name": "LeftTop", "primary": False, "bounds": {"left": -1920, "top": 0}},
            {"name": "Main", "primary": True, "bounds": {"left": 0, "top": 0}},
        ]
        sorted_mons = display_control.sort_monitors_primary_first(raw)
        self.assertEqual([m["name"] for m in sorted_mons], ["Main", "LeftTop", "LeftBottom", "Right"])
        self.assertEqual([m["index"] for m in sorted_mons], [1, 2, 3, 4])

    def test_select_target_monitors_valid_and_invalid(self) -> None:
        mons = display_control.sort_monitors_primary_first(_make_sample_monitors())
        sel_all, err_all = display_control.select_target_monitors(mons, "all")
        self.assertIsNone(err_all)
        self.assertEqual(len(sel_all), 3)

        sel_prim, err_prim = display_control.select_target_monitors(mons, "primary")
        self.assertIsNone(err_prim)
        self.assertEqual(len(sel_prim), 1)
        self.assertEqual(sel_prim[0]["name"], "G27q-20")

        sel_two, err_two = display_control.select_target_monitors(mons, "2")
        self.assertIsNone(err_two)
        self.assertEqual(sel_two[0]["name"], "Generic PnP Monitor")

        for bad in ("99", "0", "-1", "abc"):
            sel_bad, err_bad = display_control.select_target_monitors(mons, bad)
            self.assertEqual(sel_bad, [])
            self.assertIsNotNone(err_bad)
            self.assertEqual(err_bad["status"], "error")
            self.assertEqual(err_bad["available_monitors"], [1, 2, 3])


class TestDisplayControlActionsAndFallbacks(unittest.TestCase):
    def test_heterogeneous_set_and_adjust_partial_and_clamped(self) -> None:
        calls: list[tuple[str, int]] = []

        def fake_set_ddc(mon: dict, val: int) -> bool:
            calls.append((mon["name"], val))
            return True

        res_set = display_control.handle_set_or_adjust(
            "set",
            "all",
            value=150,
            delta=None,
            ddc_fn=_make_sample_monitors,
            wmi_fn=list,
            set_ddc_fn=fake_set_ddc,
        )
        self.assertEqual(res_set["status"], "partial")
        self.assertEqual(res_set["requested_value"], 100)
        self.assertEqual(len(res_set["updated"]), 2)
        self.assertEqual(len(res_set["unsupported"]), 1)
        self.assertEqual(calls, [("G27q-20", 100), ("Generic PnP Monitor", 100)])

        calls.clear()
        res_adj_up = display_control.handle_set_or_adjust(
            "adjust",
            "all",
            value=None,
            delta=20,
            ddc_fn=_make_sample_monitors,
            wmi_fn=list,
            set_ddc_fn=fake_set_ddc,
        )
        self.assertEqual(res_adj_up["status"], "partial")
        self.assertEqual(calls, [("G27q-20", 60), ("Generic PnP Monitor", 100)])

        calls.clear()
        res_adj_down = display_control.handle_set_or_adjust(
            "adjust",
            "1",
            value=None,
            delta=-50,
            ddc_fn=_make_sample_monitors,
            wmi_fn=list,
            set_ddc_fn=fake_set_ddc,
        )
        self.assertEqual(res_adj_down["status"], "ok")
        self.assertEqual(calls, [("G27q-20", 0)])

    def test_wmi_fallback_when_ddc_has_zero_supported_monitors(self) -> None:
        ddc_none = lambda: [{
            "name": "Laptop Panel",
            "primary": True,
            "bounds": {"left": 0, "top": 0, "right": 1920, "bottom": 1080},
            "supported": False,
            "backend": "ddc_ci",
            "reason": "ddc_ci_unsupported",
        }]
        wmi_one = lambda: [{
            "index": 1,
            "name": "DISPLAY\\LGD\\0",
            "primary": True,
            "bounds": {"left": 0, "top": 0, "right": 0, "bottom": 0},
            "supported": True,
            "backend": "wmi",
            "brightness": 70,
            "raw_min": 0,
            "raw_current": 70,
            "raw_max": 100,
        }]
        res_get = display_control.handle_list_or_get("get", "all", ddc_fn=ddc_none, wmi_fn=wmi_one)
        self.assertEqual(res_get["status"], "ok")
        self.assertEqual(res_get["backend"], "wmi")
        self.assertEqual(res_get["monitors"][0]["brightness"], 70)

        wmi_calls: list[int] = []
        res_set = display_control.handle_set_or_adjust(
            "set",
            "primary",
            value=55,
            delta=None,
            ddc_fn=ddc_none,
            wmi_fn=wmi_one,
            set_wmi_fn=lambda _m, v: wmi_calls.append(v) or True,
        )
        self.assertEqual(res_set["status"], "ok")
        self.assertEqual(res_set["updated"][0]["backend"], "wmi")
        self.assertEqual(wmi_calls, [55])

    def test_wmi_subprocess_flags_and_timeout_handled_silently(self) -> None:
        mock_proc = subprocess.CompletedProcess(
            args=[], returncode=0, stdout='{"InstanceName":"eDP","CurrentBrightness":65}', stderr=""
        )
        with patch.object(display_control.subprocess, "run", return_value=mock_proc) as mock_run:
            mons = display_control.query_wmi_monitors()
        self.assertEqual(len(mons), 1)
        self.assertEqual(mons[0]["brightness"], 65)
        kwargs = mock_run.call_args.kwargs
        self.assertEqual(kwargs["creationflags"], display_control.CREATE_NO_WINDOW)
        self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(kwargs["timeout"], 4)

        with patch.object(display_control.subprocess, "run", side_effect=subprocess.TimeoutExpired("ps", 4)):
            self.assertEqual(display_control.query_wmi_monitors(), [])

    def test_unsupported_when_ddc_and_wmi_both_fail(self) -> None:
        ddc_none = lambda: [{
            "name": "Virtual Display",
            "primary": True,
            "bounds": {"left": 0, "top": 0, "right": 800, "bottom": 600},
            "supported": False,
            "backend": "ddc_ci",
            "reason": "ddc_ci_unsupported",
        }]
        res_get = display_control.handle_list_or_get("get", "all", ddc_fn=ddc_none, wmi_fn=list)
        self.assertEqual(res_get["status"], "unsupported")
        self.assertEqual(res_get["backend"], "none")

        res_set = display_control.handle_set_or_adjust(
            "set", "all", value=50, delta=None, ddc_fn=ddc_none, wmi_fn=list
        )
        self.assertEqual(res_set["status"], "unsupported")
        self.assertEqual(res_set["updated"], [])

    def test_power_off_synchronous_and_dry_run(self) -> None:
        events: list[tuple[str, object]] = []

        def fake_sleep(seconds: float) -> None:
            events.append(("sleep", seconds))

        def fake_power_ok() -> bool:
            events.append(("power_off", True))
            return True

        dry = display_control.handle_power_off(
            delay=99.0, dry_run=True, sleep_fn=fake_sleep, power_off_fn=fake_power_ok
        )
        self.assertEqual(dry["status"], "ok")
        self.assertTrue(dry["dry_run"])
        self.assertFalse(dry["executed"])
        self.assertEqual(dry["delay_seconds"], 10.0)
        self.assertEqual(events, [])

        real = display_control.handle_power_off(
            delay=0.5, dry_run=False, sleep_fn=fake_sleep, power_off_fn=fake_power_ok
        )
        self.assertEqual(real["status"], "ok")
        self.assertFalse(real["dry_run"])
        self.assertTrue(real["executed"])
        self.assertEqual(real["delay_seconds"], 0.5)
        self.assertEqual(events, [("sleep", 0.5), ("power_off", True)])

        events.clear()
        zero_delay = display_control.handle_power_off(
            delay=-3.0, dry_run=False, sleep_fn=fake_sleep, power_off_fn=fake_power_ok
        )
        self.assertEqual(zero_delay["status"], "ok")
        self.assertEqual(zero_delay["delay_seconds"], 0.0)
        self.assertTrue(zero_delay["executed"])
        self.assertEqual(events, [("power_off", True)])

        failed = display_control.handle_power_off(
            delay=0.0, dry_run=False, sleep_fn=fake_sleep, power_off_fn=lambda: False
        )
        self.assertEqual(failed["status"], "error")
        self.assertFalse(failed["executed"])

    def test_send_monitor_power_off_64bit_and_postmessage_fallback(self) -> None:
        mock_user32 = unittest.mock.MagicMock()
        mock_user32.SendMessageTimeoutW.return_value = 1
        with patch.object(display_control.ctypes, "windll") as mock_windll:
            mock_windll.user32 = mock_user32
            self.assertTrue(display_control._send_monitor_power_off())
        mock_user32.SendMessageTimeoutW.assert_called_once()
        mock_user32.PostMessageW.assert_not_called()

        mock_user32_fb = unittest.mock.MagicMock()
        mock_user32_fb.SendMessageTimeoutW.return_value = 0
        mock_user32_fb.PostMessageW.return_value = 1
        with patch.object(display_control.ctypes, "windll") as mock_windll:
            mock_windll.user32 = mock_user32_fb
            self.assertTrue(display_control._send_monitor_power_off())
        mock_user32_fb.SendMessageTimeoutW.assert_called_once()
        self.assertEqual(mock_user32_fb.PostMessageW.call_args.args, (
            display_control.HWND_BROADCAST,
            display_control.WM_SYSCOMMAND,
            display_control.SC_MONITORPOWER,
            display_control.MONITOR_POWER_OFF,
        ))

    def test_private_win32_dlls_isolated_from_global_windll_argtypes(self) -> None:
        display_control._WIN32_LOCK_CACHE.clear()
        with patch.object(display_control.ctypes, "WinDLL") as mock_windll:
            u32 = unittest.mock.MagicMock()
            dxva = unittest.mock.MagicMock()
            mock_windll.side_effect = [u32, dxva]
            self.assertIs(display_control._get_user32(), u32)
            self.assertIs(display_control._get_dxva2(), dxva)
            self.assertIs(display_control._get_user32(), u32)
            self.assertEqual(len(u32.GetMonitorInfoW.argtypes), 2)
            self.assertEqual(u32.GetMonitorInfoW.argtypes[1], display_control.ctypes.POINTER(display_control.MONITORINFOEXW))
            self.assertEqual(len(dxva.GetMonitorBrightness.argtypes), 4)
        display_control._WIN32_LOCK_CACHE.clear()


class TestDisplayControlCLI(unittest.TestCase):
    def _run_main(self, argv: list[str]) -> dict:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = display_control.main(argv)
        self.assertEqual(rc, 0)
        return json.loads(buf.getvalue())

    def test_main_outputs_valid_json_on_success_and_argument_errors(self) -> None:
        dry_json = self._run_main(["--action", "power-off", "--dry-run", "--delay", "0.5"])
        self.assertEqual(dry_json["status"], "ok")
        self.assertTrue(dry_json["dry_run"])
        self.assertFalse(dry_json["executed"])
        self.assertEqual(dry_json["delay_seconds"], 0.5)

        missing_val = self._run_main(["--action", "set"])
        self.assertEqual(missing_val["status"], "error")

        missing_delta = self._run_main(["--action", "adjust"])
        self.assertEqual(missing_delta["status"], "error")

        bad_action = self._run_main(["--action", "invalid-action"])
        self.assertEqual(bad_action["status"], "error")


if __name__ == "__main__":
    unittest.main()
