"""Deterministic unit tests for `src/backend/quota_monitor.py` (Spec 031).

Uses fixed `now_local` timestamps and zero real calls to `agy.exe`.
"""

import json
import logging
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from quota_monitor import (
    QuotaMonitor,
    evaluate_bucket_severity,
    format_reset_datetime_es,
    is_quota_exhausted_text,
    parse_resets_in_duration,
)

_TZ_COT = timezone(timedelta(hours=-5))
_FIXED_NOW = datetime(2026, 12, 7, 14, 0, 0, tzinfo=_TZ_COT)  # Lunes 7 dic 2026, 2:00 PM UTC-5


class TestQuotaPureFunctions(unittest.TestCase):
    def test_is_quota_exhausted_text(self) -> None:
        self.assertTrue(is_quota_exhausted_text("Error HTTP 429 RESOURCE_EXHAUSTED"))
        self.assertTrue(is_quota_exhausted_text("Individual quota reached for model"))
        self.assertTrue(is_quota_exhausted_text("Please wait. Resets in 2h15m"))
        self.assertTrue(is_quota_exhausted_text("status: 429", allow_bare_429=False))
        self.assertTrue(is_quota_exhausted_text("429", allow_bare_429=True))
        self.assertFalse(is_quota_exhausted_text("429", allow_bare_429=False))
        self.assertFalse(is_quota_exhausted_text("All good 200 OK"))
        self.assertFalse(is_quota_exhausted_text(""))
        self.assertFalse(is_quota_exhausted_text(None))  # type: ignore[arg-type]

    def test_evaluate_bucket_severity_boundaries(self) -> None:
        # Ventana 5h: <15 critical, 15..29.99 warning, >=30 optimal
        self.assertEqual(evaluate_bucket_severity("gemini-5h", -5.0), "critical")
        self.assertEqual(evaluate_bucket_severity("gemini-5h", 14.9), "critical")
        self.assertEqual(evaluate_bucket_severity("gemini-5h", 15.0), "warning")
        self.assertEqual(evaluate_bucket_severity("gemini-5h", 29.9), "warning")
        self.assertEqual(evaluate_bucket_severity("gemini-5h", 30.0), "optimal")
        self.assertEqual(evaluate_bucket_severity("gemini-5h", 120.0), "optimal")

        # Ventana semanal: <10 critical, 10..19.99 warning, >=20 optimal
        self.assertEqual(evaluate_bucket_severity("gemini-weekly", 9.9), "critical")
        self.assertEqual(evaluate_bucket_severity("gemini-weekly", 10.0), "warning")
        self.assertEqual(evaluate_bucket_severity("gemini-weekly", 19.9), "warning")
        self.assertEqual(evaluate_bucket_severity("gemini-weekly", 20.0), "optimal")

    def test_format_reset_datetime_es_deterministic(self) -> None:
        # Hoy 10:00 PM UTC-5 -> 2026-12-08T03:00:00Z
        hoy = format_reset_datetime_es("2026-12-08T03:00:00Z", now_local=_FIXED_NOW, remaining_pct=45.0)
        self.assertFalse(hoy["is_idle_cycle"])
        self.assertEqual(hoy["reset_label"], "hoy a las 10:00 PM")
        self.assertEqual(hoy["reset_label_ui"], "Hoy a las 10:00 PM")
        self.assertEqual(hoy["countdown_seconds"], 8 * 3600)

        # Mañana 5:00 PM UTC-5 -> 2026-12-08T22:00:00Z
        manana = format_reset_datetime_es("2026-12-08T22:00:00Z", now_local=_FIXED_NOW, remaining_pct=20.0)
        self.assertFalse(manana["is_idle_cycle"])
        self.assertEqual(manana["reset_label"], "mañana a las 5:00 PM")
        self.assertEqual(manana["reset_label_ui"], "Mañana a las 5:00 PM")

        # Otro día futuro: miércoles 9 dic 5:00 PM UTC-5 -> 2026-12-09T22:00:00Z
        futuro = format_reset_datetime_es("2026-12-09T22:00:00Z", now_local=_FIXED_NOW, remaining_pct=10.0)
        self.assertFalse(futuro["is_idle_cycle"])
        self.assertEqual(futuro["reset_label"], "miércoles 9 de diciembre a las 5:00 PM")
        self.assertEqual(futuro["reset_label_ui"], "Miércoles 9 de diciembre a las 5:00 PM")

        # Ciclo inactivo por remaining_pct >= 99.9
        idle_pct = format_reset_datetime_es("2026-12-08T03:00:00Z", now_local=_FIXED_NOW, remaining_pct=99.9)
        self.assertTrue(idle_pct["is_idle_cycle"])
        self.assertEqual(idle_pct["reset_label"], "Sin consumo activo")
        self.assertEqual(idle_pct["status_sublabel"], "Lista para usar")

        # Año <= 1970 e inválidos
        for bad_iso in ("1970-01-01T00:00:00Z", "not-a-date", ""):
            with self.subTest(bad_iso=bad_iso):
                idle = format_reset_datetime_es(bad_iso, now_local=_FIXED_NOW, remaining_pct=50.0)
                self.assertTrue(idle["is_idle_cycle"])
                self.assertEqual(idle["reset_label"], "Sin consumo activo")

    def test_parse_resets_in_duration_5h_vs_weekly(self) -> None:
        info_5h = parse_resets_in_duration("Resets in 3h50m12s", now_local=_FIXED_NOW)
        self.assertIsNotNone(info_5h)
        assert info_5h is not None
        self.assertEqual(info_5h["total_seconds"], 3 * 3600 + 50 * 60 + 12)
        self.assertEqual(info_5h["window_id"], "gemini-5h")
        self.assertEqual(info_5h["window_label"], "la ventana de 5 horas")

        # Umbral exacto 19800s (5h30m) sigue en 5h; > 19800s pasa a weekly
        boundary = parse_resets_in_duration("Resets in 5h30m", now_local=_FIXED_NOW)
        self.assertIsNotNone(boundary)
        assert boundary is not None
        self.assertEqual(boundary["total_seconds"], 19800)
        self.assertEqual(boundary["window_id"], "gemini-5h")

        info_weekly = parse_resets_in_duration("Resets in 5h30m1s", now_local=_FIXED_NOW)
        self.assertIsNotNone(info_weekly)
        assert info_weekly is not None
        self.assertEqual(info_weekly["window_id"], "gemini-weekly")
        self.assertEqual(info_weekly["window_label"], "la ventana semanal")

        self.assertIsNone(parse_resets_in_duration("Resets in 0s", now_local=_FIXED_NOW))
        self.assertIsNone(parse_resets_in_duration("sin duracion", now_local=_FIXED_NOW))
        self.assertIsNone(parse_resets_in_duration("", now_local=_FIXED_NOW))


class TestQuotaMonitorStateful(unittest.TestCase):
    @staticmethod
    def _make_monitor() -> QuotaMonitor:
        logger = logging.getLogger("QuotaMonitorTest")
        logger.handlers.clear()
        logger.addHandler(logging.NullHandler())
        logger.propagate = False
        return QuotaMonitor(logger=logger)

    def test_parse_usage_json_valid_and_errors(self) -> None:
        monitor = self._make_monitor()

        valid_payload = {
            "usage": {"total_tokens": 0},
            "command": {
                "data": {
                    "groups": [
                        {"name": "Other Group", "buckets": []},
                        {
                            "name": "Gemini Models",
                            "buckets": [
                                {
                                    "id": "gemini-5h",
                                    "window": "5h",
                                    "remaining_fraction": 0.25,
                                    "reset_time": "2026-12-08T03:00:00Z",
                                },
                                {
                                    "id": "gemini-weekly",
                                    "window": "weekly",
                                    "remaining_fraction": 0.80,
                                    "reset_time": "2026-12-10T22:00:00Z",
                                },
                            ],
                        },
                    ]
                }
            },
        }
        snap = monitor._parse_usage_json(json.dumps(valid_payload), now_local=_FIXED_NOW)
        self.assertTrue(snap["ok"])
        self.assertEqual(snap["total_tokens"], 0)
        self.assertEqual(snap["overall_severity"], "warning")
        self.assertEqual(snap["five_hour"]["remaining_pct"], 25.0)
        self.assertEqual(snap["five_hour"]["severity"], "warning")
        self.assertEqual(snap["weekly"]["remaining_pct"], 80.0)
        self.assertEqual(snap["weekly"]["severity"], "optimal")

        empty_snap = monitor._parse_usage_json("   ", now_local=_FIXED_NOW)
        self.assertFalse(empty_snap["ok"])
        self.assertEqual(empty_snap["error"], "empty_output")

        bad_json = monitor._parse_usage_json("{bad json", now_local=_FIXED_NOW)
        self.assertFalse(bad_json["ok"])
        self.assertEqual(bad_json["error"], "invalid_json")

        missing_grp = monitor._parse_usage_json(
            json.dumps({"command": {"data": {"groups": [{"name": "Other", "buckets": []}]}}}),
            now_local=_FIXED_NOW,
        )
        self.assertFalse(missing_grp["ok"])
        self.assertEqual(missing_grp["error"], "missing_gemini_group")

        missing_buckets = monitor._parse_usage_json(
            json.dumps({"command": {"data": {"groups": [{"name": "Gemini Models", "buckets": []}]}}}),
            now_local=_FIXED_NOW,
        )
        self.assertFalse(missing_buckets["ok"])
        self.assertEqual(missing_buckets["error"], "missing_buckets")

    def test_cooldown_lifecycle_and_recovery(self) -> None:
        monitor = self._make_monitor()
        blocked_until = _FIXED_NOW + timedelta(hours=2)

        cd_info = monitor.activate_cooldown(
            blocked_until_dt=blocked_until,
            window_id="gemini-5h",
            window_label="la ventana de 5 horas",
            model_name="gemini-3-flash",
        )
        self.assertEqual(cd_info["window_id"], "gemini-5h")

        active = monitor.get_active_cooldown(now_local=_FIXED_NOW)
        self.assertIsNotNone(active)
        assert active is not None
        self.assertEqual(active["countdown_seconds"], 7200)
        self.assertEqual(active["model_name"], "gemini-3-flash")

        # Si sigue en 0%, no limpia cooldown
        still_empty = {
            "ok": True,
            "buckets": {"gemini-5h": {"remaining_pct": 0.0}},
            "five_hour": {"remaining_pct": 0.0},
        }
        self.assertFalse(monitor.clear_cooldown_if_recovered(still_empty))
        self.assertIsNotNone(monitor.get_active_cooldown(now_local=_FIXED_NOW))

        # Cuando /usage reporta cuota > 0.5%, limpia el cooldown automáticamente
        recovered_snap = {
            "ok": True,
            "buckets": {"gemini-5h": {"remaining_pct": 100.0}},
            "five_hour": {"remaining_pct": 100.0},
        }
        self.assertTrue(monitor.clear_cooldown_if_recovered(recovered_snap))
        self.assertIsNone(monitor.get_active_cooldown(now_local=_FIXED_NOW))

        # Expiración automática al superar blocked_until
        monitor.activate_cooldown(
            blocked_until_dt=blocked_until,
            window_id="gemini-5h",
            window_label="la ventana de 5 horas",
        )
        self.assertIsNone(monitor.get_active_cooldown(now_local=blocked_until + timedelta(seconds=1)))

    def test_build_quota_exhausted_payload_contract(self) -> None:
        monitor = self._make_monitor()
        payload = monitor.build_quota_exhausted_payload(
            window_label="la ventana de 5 horas",
            reset_label="hoy a las 10:00 PM",
            reset_label_ui="Hoy a las 10:00 PM",
            is_cooldown_active=False,
            model_name="gemini-3-flash",
            snapshot={"ok": True},
        )
        self.assertIn("voz", payload)
        self.assertIn("texto_orbe", payload)
        self.assertIn("modulo_izquierdo", payload)
        self.assertFalse(payload["espera_respuesta"])
        self.assertTrue(payload["quota_exceeded"])
        self.assertEqual(payload["texto_orbe"], "Cuota agotada hasta las 10:00 PM")
        self.assertIn("gemini-3-flash", payload["modulo_izquierdo"])

        cd_payload = monitor.build_quota_exhausted_payload(
            window_label="la ventana semanal",
            reset_label="mañana a las 5:00 PM",
            reset_label_ui="Mañana a las 5:00 PM",
            is_cooldown_active=True,
        )
        self.assertIn("sigue sin cuota", cd_payload["voz"])
        self.assertEqual(cd_payload["texto_orbe"], "Sin cuota hasta mañana 5:00 PM")


if __name__ == "__main__":
    unittest.main()
