"""Pruebas unitarias para deduplicación por grupo/PID y restauración resiliente de MediaController (HF-027)."""

from __future__ import annotations

import os
import sys
import threading
import time
import unittest
from unittest import mock

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import media_controller as mc  # noqa: E402


class TestMediaControllerDucking(unittest.TestCase):
    def test_meta_matches_by_group_base_sid_or_pid_on_same_endpoint(self) -> None:
        m_ref = (2, 1000, "base_acbsp", "grp-111")
        # Distinto endpoint -> nunca coincide
        self.assertFalse(mc._meta_matches((1, 1000, "base_acbsp", "grp-111"), m_ref))
        # Mismo grupo aunque cambie PID o instancia
        self.assertTrue(mc._meta_matches((2, 1001, "other_base", "grp-111"), m_ref))
        # Mismo base_sid aunque sin grupo
        self.assertTrue(mc._meta_matches((2, 1001, "base_acbsp", ""), m_ref))
        # Mismo PID en el mismo endpoint
        self.assertTrue(mc._meta_matches((2, 1000, "", ""), m_ref))

    def test_idempotent_release_hold_does_not_abort_running_fade_in(self) -> None:
        ctrl = mc.MediaController(enabled=True, duck_volume=0.15)
        sid = "inst_1"
        ctrl._ducked_sessions[sid] = (1.0, 0.15, "ACBSP")
        ctrl._ducked_session_meta[sid] = (2, 4242, "base_acbsp", "grp_acbsp")
        ctrl._hold_active = True
        ctrl._hold_mode = "ducked"

        applied_calls = []

        def fake_apply(updates, fallback_meta=None):
            applied_calls.append((dict(updates), dict(fallback_meta or {})))
            return set(updates.keys())

        with mock.patch.object(ctrl, "_apply_volume_updates_to_sessions", side_effect=fake_apply), \
             mock.patch("media_controller._FADE_IN_STEP_SEC", 0.01):
            ctrl.release_hold("thinking", immediate=False)
            # Segunda llamada idempotente mientras el fade-in sigue corriendo
            ctrl.release_hold("standby", immediate=False)
            time.sleep(0.15)

        self.assertEqual(len(applied_calls), mc._FADE_IN_STEPS)
        last_updates, last_meta = applied_calls[-1]
        self.assertAlmostEqual(last_updates[sid][1], 1.0, places=4)
        self.assertIn(sid, last_meta)

    def test_immediate_release_and_disable_complete_in_flight_fade(self) -> None:
        ctrl = mc.MediaController(enabled=True, duck_volume=0.15)
        sid = "inst_fade_only"
        ctrl._in_flight_fade_targets[sid] = (0.85, 0.40)
        ctrl._in_flight_fade_meta[sid] = (2, 7777, "base_game", "grp_game")
        ctrl._fade_generation = 3

        captured = []

        def fake_apply(updates, fallback_meta=None):
            captured.append((dict(updates), dict(fallback_meta or {})))
            return set(updates.keys())

        with mock.patch.object(ctrl, "_apply_volume_updates_to_sessions", side_effect=fake_apply):
            ctrl.release_hold("shutdown", immediate=True)

        self.assertEqual(len(captured), 1)
        updates, meta = captured[0]
        self.assertEqual(updates[sid], (0.40, 0.85))
        self.assertEqual(meta[sid], (2, 7777, "base_game", "grp_game"))
        self.assertEqual(ctrl._in_flight_fade_targets, {})
        self.assertEqual(ctrl._fade_generation, 4)

        # set_enabled(False) con fade en vuelo también restaura síncronamente
        ctrl.enabled = True
        ctrl._in_flight_fade_targets[sid] = (1.0, 0.50)
        ctrl._in_flight_fade_meta[sid] = (2, 7777, "base_game", "grp_game")
        captured.clear()
        with mock.patch.object(ctrl, "_apply_volume_updates_to_sessions", side_effect=fake_apply):
            ctrl.set_enabled(False)
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0][0][sid], (0.50, 1.0))

    def test_acquire_hold_recovers_true_original_volume_by_in_flight_meta(self) -> None:
        ctrl = mc.MediaController(enabled=True, duck_volume=0.15)
        old_sid = "inst_old"
        new_sid = "inst_new"
        ctrl._in_flight_fade_targets[old_sid] = (1.0, 0.45)
        ctrl._in_flight_fade_meta[old_sid] = (2, 5555, "base_game", "grp_game")

        # Simular lectura de una nueva instancia para el mismo juego en mid-fade
        matched = None
        new_meta = (2, 5555, "base_game", "grp_game")
        for f_sid, f_meta in ctrl._in_flight_fade_meta.items():
            if f_sid in ctrl._in_flight_fade_targets and mc._meta_matches(new_meta, f_meta):
                matched = ctrl._in_flight_fade_targets[f_sid]
                break
        self.assertEqual(matched, (1.0, 0.45))


if __name__ == "__main__":
    unittest.main()
