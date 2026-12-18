import asyncio
from datetime import datetime, timedelta, timezone
import json
import logging
import os
import re
import shutil
import subprocess
import threading
import time
from typing import Any, Dict, Optional, Tuple


SEVERITY_ORDER: Dict[str, int] = {
    "optimal": 0,
    "warning": 1,
    "critical": 2,
}

SEVERITY_LABELS_ES: Dict[str, str] = {
    "optimal": "Óptimo",
    "warning": "Precaución",
    "critical": "Crítico",
}

SEVERITY_COLORS: Dict[str, str] = {
    "optimal": "#FFFFFF",
    "warning": "#FF7A8A",
    "critical": "#D60B0B",
}

WEEKDAYS_ES: Tuple[str, ...] = (
    "lunes",
    "martes",
    "miércoles",
    "jueves",
    "viernes",
    "sábado",
    "domingo",
)

MONTHS_ES: Tuple[str, ...] = (
    "",
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)

_STRONG_QUOTA_REGEX = re.compile(
    r"(RESOURCE_EXHAUSTED|Individual\s+quota\s+reached|quota[\s_-]*(?:limit[\s_-]*)?(?:exhausted|exceeded)"
    r"|(?:status|code|error|http)[\s:=]*429\b|too\s+many\s+requests|Resets?\s+in\s+(?:\d+\s*[dhms])+)",
    re.IGNORECASE,
)
_BARE_429_REGEX = re.compile(r"\b429\b")
_RESETS_IN_REGEX = re.compile(r"resets?\s+in\s+((?:\d+\s*[dhms]\s*)+)", re.IGNORECASE)
_DURATION_TOKEN_REGEX = re.compile(r"(\d+)\s*([dhms])", re.IGNORECASE)


def is_quota_exhausted_text(text: str, allow_bare_429: bool = True) -> bool:
    """Detecta patrones de cuota agotada (429 / RESOURCE_EXHAUSTED / Resets in ...) en salidas de agy.exe."""
    if not text or not isinstance(text, str):
        return False
    if _STRONG_QUOTA_REGEX.search(text):
        return True
    if allow_bare_429 and _BARE_429_REGEX.search(text):
        return True
    return False


def evaluate_bucket_severity(bucket_id: str, remaining_pct: float) -> str:
    """Evalúa severidad oficial para gemini-5h y gemini-weekly según Spec 023 y ENVIRONMENT.md."""
    pct = max(0.0, min(100.0, float(remaining_pct)))
    norm_id = (bucket_id or "").lower()
    if "5h" in norm_id:
        if pct < 15.0:
            return "critical"
        if pct < 30.0:
            return "warning"
        return "optimal"

    # Ventana semanal (gemini-weekly) o por defecto
    if pct < 10.0:
        return "critical"
    if pct < 20.0:
        return "warning"
    return "optimal"


def _format_clock_12h(dt_local: datetime) -> str:
    """Formatea hora local en 12h sin cero inicial redundante (ej. '10:00 PM')."""
    hour_12 = dt_local.hour % 12 or 12
    ampm = "AM" if dt_local.hour < 12 else "PM"
    return f"{hour_12}:{dt_local.minute:02d} {ampm}"


def _idle_datetime_info(reset_iso: str = "") -> Dict[str, Any]:
    return {
        "is_idle_cycle": True,
        "reset_iso": reset_iso or "",
        "reset_epoch": 0,
        "countdown_seconds": 0,
        "reset_label": "Sin consumo activo",
        "reset_label_ui": "Sin consumo activo",
        "status_sublabel": "Lista para usar",
    }


def format_reset_datetime_es(
    reset_iso_utc: str,
    now_local: Optional[datetime] = None,
    remaining_pct: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Convierte un timestamp ISO UTC a hora local del sistema y genera etiqueta exacta en español:
    - 'hoy a las 10:00 PM'
    - 'mañana a las 5:00 PM'
    - 'martes 8 de diciembre a las 5:00 PM'
    Maneja remaining_pct >= 99.9 o año <= 1970 como 'Sin consumo activo' / 'Lista para usar'.
    """
    if remaining_pct is not None and float(remaining_pct) >= 99.9:
        return _idle_datetime_info(reset_iso_utc)

    if not reset_iso_utc or not isinstance(reset_iso_utc, str):
        return _idle_datetime_info("")

    raw = reset_iso_utc.strip()
    if not raw:
        return _idle_datetime_info("")

    local_now = now_local if now_local is not None else datetime.now().astimezone()
    if local_now.tzinfo is None:
        local_now = local_now.astimezone()

    try:
        parsed_dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed_dt.tzinfo is None:
            parsed_dt = parsed_dt.replace(tzinfo=timezone.utc)
        target_local = parsed_dt.astimezone(local_now.tzinfo)
    except Exception:
        return _idle_datetime_info(raw)

    if target_local.year <= 1970 or target_local <= local_now:
        return _idle_datetime_info(raw)

    countdown_seconds = max(0, int((target_local - local_now).total_seconds()))
    time_str = _format_clock_12h(target_local)

    today_date = local_now.date()
    target_date = target_local.date()

    if target_date == today_date:
        reset_label = f"hoy a las {time_str}"
        reset_label_ui = f"Hoy a las {time_str}"
    elif target_date == today_date + timedelta(days=1):
        reset_label = f"mañana a las {time_str}"
        reset_label_ui = f"Mañana a las {time_str}"
    else:
        weekday_name = WEEKDAYS_ES[target_local.weekday()]
        month_name = MONTHS_ES[target_local.month]
        reset_label = f"{weekday_name} {target_local.day} de {month_name} a las {time_str}"
        reset_label_ui = f"{weekday_name.capitalize()} {target_local.day} de {month_name} a las {time_str}"

    return {
        "is_idle_cycle": False,
        "reset_iso": raw,
        "reset_epoch": int(target_local.timestamp()),
        "countdown_seconds": countdown_seconds,
        "reset_label": reset_label,
        "reset_label_ui": reset_label_ui,
        "status_sublabel": "",
    }


def parse_resets_in_duration(
    text: str,
    now_local: Optional[datetime] = None,
) -> Optional[Dict[str, Any]]:
    """
    Parser de respaldo para textos como 'Resets in 3h50m12s', 'Resets in 45m10s',
    'Resets in 1d2h' o 'Resets in 20s'.
    """
    if not text or not isinstance(text, str):
        return None

    match = _RESETS_IN_REGEX.search(text)
    if not match:
        return None

    segment = match.group(1)
    tokens = _DURATION_TOKEN_REGEX.findall(segment)
    if not tokens:
        return None

    unit_seconds = {"d": 86400, "h": 3600, "m": 60, "s": 1}
    total_seconds = 0
    for amount_str, unit in tokens:
        total_seconds += int(amount_str) * unit_seconds[unit.lower()]

    if total_seconds <= 0:
        return None

    local_now = now_local if now_local is not None else datetime.now().astimezone()
    if local_now.tzinfo is None:
        local_now = local_now.astimezone()

    blocked_until = local_now + timedelta(seconds=total_seconds)
    dt_info = format_reset_datetime_es(blocked_until.isoformat(), now_local=local_now)

    # Inferir ventana afectada por duración (> 5h30m implica cuota semanal)
    inferred_window_id = "gemini-weekly" if total_seconds > 19800 else "gemini-5h"
    inferred_window_label = "la ventana semanal" if inferred_window_id == "gemini-weekly" else "la ventana de 5 horas"

    return {
        "total_seconds": total_seconds,
        "blocked_until": blocked_until,
        "blocked_until_ts": blocked_until.timestamp(),
        "blocked_until_iso": blocked_until.isoformat(),
        "window_id": inferred_window_id,
        "window_label": inferred_window_label,
        "reset_label": dt_info["reset_label"],
        "reset_label_ui": dt_info["reset_label_ui"],
        "countdown_seconds": dt_info["countdown_seconds"],
    }


def _resolve_agy_executable() -> str:
    direct = shutil.which("agy.exe") or shutil.which("agy")
    if direct:
        return direct
    try:
        from agy_auth_session import resolve_agy_bin_live
        found = resolve_agy_bin_live()
        if found:
            return found
    except Exception:
        pass
    return "agy"


class QuotaMonitor:
    """Monitor de cuota oficial (/usage con 0 tokens) y controlador de cooldown 429."""

    DEBOUNCE_SECONDS: float = 3.0
    DEFAULT_TIMEOUT_SECONDS: float = 15.0
    FAILSAFE_TIMEOUT_SECONDS: float = 8.0
    CREATE_NO_WINDOW: int = 0x08000000

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger("QuotaMonitor")
        self._state_lock = threading.Lock()
        self._last_snapshot: Optional[Dict[str, Any]] = None
        self._last_fetch_monotonic: float = 0.0

        self._quota_blocked_until: Optional[datetime] = None
        self._cooldown_window_id: Optional[str] = None
        self._cooldown_window_label: str = "Gemini Models"
        self._cooldown_model: str = ""

    @staticmethod
    def _extract_remaining_fraction(raw_bucket: Dict[str, Any]) -> float:
        """Extrae fracción restante [0.0, 1.0] soportando variantes de esquema en /usage."""
        raw_frac = raw_bucket.get("remaining_fraction")
        if raw_frac is not None:
            try:
                return max(0.0, min(1.0, float(raw_frac)))
            except (TypeError, ValueError):
                return 0.0

        for pct_key in ("remaining_percentage", "remaining_percent", "percent_remaining", "remaining_pct"):
            raw_pct_val = raw_bucket.get(pct_key)
            if raw_pct_val is not None:
                try:
                    return max(0.0, min(1.0, float(raw_pct_val) / 100.0))
                except (TypeError, ValueError):
                    return 0.0

        raw_used = raw_bucket.get("used_fraction")
        if raw_used is not None:
            try:
                return max(0.0, min(1.0, 1.0 - float(raw_used)))
            except (TypeError, ValueError):
                return 0.0
        return 0.0

    def _build_bucket_dict(
        self,
        raw_bucket: Dict[str, Any],
        now_local: datetime,
    ) -> Dict[str, Any]:
        bucket_id = str(raw_bucket.get("id") or "")
        raw_window = str(raw_bucket.get("window") or "")
        combined = f"{bucket_id} {raw_window}".lower()
        is_5h = ("5h" in combined or "5_hour" in combined or "5 hour" in combined)
        window = "5h" if is_5h else "weekly"
        frac = self._extract_remaining_fraction(raw_bucket)

        raw_pct = max(0.0, min(100.0, frac * 100.0))
        severity = evaluate_bucket_severity(bucket_id or window, raw_pct)
        remaining_pct = round(raw_pct, 1)
        used_pct = round(max(0.0, 100.0 - remaining_pct), 1)
        reset_iso = str(raw_bucket.get("reset_time") or "")
        dt_info = format_reset_datetime_es(reset_iso, now_local=now_local, remaining_pct=raw_pct)

        is_5h = window == "5h" or "5h" in bucket_id
        return {
            "id": bucket_id or ("gemini-5h" if is_5h else "gemini-weekly"),
            "window": "5h" if is_5h else "weekly",
            "title": "Ventana de 5 horas" if is_5h else "Ventana de 1 semana",
            "short_label": "5 horas" if is_5h else "1 semana",
            "remaining_fraction": frac,
            "remaining_pct": remaining_pct,
            "used_pct": used_pct,
            "severity": severity,
            "severity_label": SEVERITY_LABELS_ES[severity],
            "color_hex": SEVERITY_COLORS[severity],
            "reset_time": reset_iso,
            "reset_epoch": dt_info["reset_epoch"],
            "countdown_seconds": dt_info["countdown_seconds"],
            "is_idle_cycle": dt_info["is_idle_cycle"],
            "reset_label": dt_info["reset_label"],
            "reset_label_ui": dt_info["reset_label_ui"],
            "status_sublabel": dt_info["status_sublabel"],
            "description": str(raw_bucket.get("description") or ""),
        }

    def build_error_snapshot(self, error_code: str, error_message: str) -> Dict[str, Any]:
        now_local = datetime.now().astimezone()
        active_cd = self.get_active_cooldown(now_local=now_local)
        return {
            "ok": False,
            "cached": False,
            "source": "agy_usage",
            "total_tokens": 0,
            "group_name": "Gemini Models",
            "overall_severity": "critical" if active_cd else "unknown",
            "overall_label": "Crítico" if active_cd else "Sin conexión",
            "cooldown_active": active_cd is not None,
            "cooldown_until_label": active_cd["reset_label_ui"] if active_cd else None,
            "fetched_at_iso": now_local.isoformat(),
            "fetched_at_label": _format_clock_12h(now_local),
            "buckets": {},
            "five_hour": None,
            "weekly": None,
            "is_weekly_only": False,
            "error": error_code,
            "error_message": error_message,
        }

    def _parse_usage_json(self, raw_stdout: str, now_local: Optional[datetime] = None) -> Dict[str, Any]:
        local_now = now_local if now_local is not None else datetime.now().astimezone()
        if not raw_stdout or not raw_stdout.strip():
            return self.build_error_snapshot("empty_output", "agy /usage no devolvió datos.")

        try:
            payload = json.loads(raw_stdout.strip())
        except json.JSONDecodeError as ex:
            return self.build_error_snapshot("invalid_json", f"Respuesta JSON inválida de /usage: {ex}")

        if not isinstance(payload, dict):
            return self.build_error_snapshot("invalid_json", "Estructura de respuesta inesperada en /usage.")

        usage_obj = payload.get("usage")
        if not isinstance(usage_obj, dict):
            usage_obj = {}
        try:
            total_tokens = int(usage_obj.get("total_tokens", 0) or 0)
        except (TypeError, ValueError):
            total_tokens = 0

        cmd_obj = payload.get("command")
        cmd_data = (cmd_obj.get("data") if isinstance(cmd_obj, dict) else None) or {}
        groups = cmd_data.get("groups") or []
        gemini_group = None
        for grp in groups:
            if not isinstance(grp, dict):
                continue
            grp_name = str(grp.get("name", "")).strip().lower()
            if grp_name in ("gemini models", "gemini"):
                gemini_group = grp
                break

        if not gemini_group:
            return self.build_error_snapshot(
                "missing_gemini_group",
                "El reporte /usage no incluyó el grupo 'Gemini Models'.",
            )

        buckets_map: Dict[str, Dict[str, Any]] = {}
        bucket_5h: Optional[Dict[str, Any]] = None
        bucket_weekly: Optional[Dict[str, Any]] = None

        for raw_bucket in gemini_group.get("buckets") or []:
            if not isinstance(raw_bucket, dict):
                continue
            parsed_bucket = self._build_bucket_dict(raw_bucket, local_now)
            buckets_map[parsed_bucket["id"]] = parsed_bucket
            if parsed_bucket["window"] == "5h":
                bucket_5h = parsed_bucket
            elif parsed_bucket["window"] == "weekly":
                bucket_weekly = parsed_bucket

        if not bucket_5h and not bucket_weekly:
            return self.build_error_snapshot(
                "missing_buckets",
                "No se encontraron las ventanas de cuota de Gemini Models.",
            )

        severities = [b["severity"] for b in (bucket_5h, bucket_weekly) if b is not None]
        overall_severity = max(severities, key=lambda s: SEVERITY_ORDER.get(s, 0)) if severities else "optimal"

        active_cd = self.get_active_cooldown(now_local=local_now)
        return {
            "ok": True,
            "cached": False,
            "source": "agy_usage",
            "total_tokens": total_tokens,
            "group_name": str(gemini_group.get("name") or "Gemini Models"),
            "overall_severity": overall_severity,
            "overall_label": SEVERITY_LABELS_ES[overall_severity],
            "cooldown_active": active_cd is not None,
            "cooldown_until_label": active_cd["reset_label_ui"] if active_cd else None,
            "fetched_at_iso": local_now.isoformat(),
            "fetched_at_label": _format_clock_12h(local_now),
            "buckets": buckets_map,
            "five_hour": bucket_5h,
            "weekly": bucket_weekly,
            "is_weekly_only": bool(bucket_weekly is not None and bucket_5h is None),
            "error": None,
            "error_message": None,
        }

    def _refresh_cached_snapshot(self, cached: Dict[str, Any]) -> Dict[str, Any]:
        now_local = datetime.now().astimezone()
        copy_snap = json.loads(json.dumps(cached))
        copy_snap["cached"] = True
        now_epoch = int(now_local.timestamp())
        for key in ("five_hour", "weekly"):
            b = copy_snap.get(key)
            if isinstance(b, dict):
                if not b.get("is_idle_cycle") and b.get("reset_epoch", 0) > 0:
                    b["countdown_seconds"] = max(0, int(b["reset_epoch"]) - now_epoch)
                if b.get("id") and b["id"] in copy_snap.get("buckets", {}):
                    copy_snap["buckets"][b["id"]] = b
        active_cd = self.get_active_cooldown(now_local=now_local)
        copy_snap["cooldown_active"] = active_cd is not None
        copy_snap["cooldown_until_label"] = active_cd["reset_label_ui"] if active_cd else None
        return copy_snap

    def _record_snapshot_and_check_recovery(
        self,
        snapshot: Dict[str, Any],
        check_recovery: bool = True,
    ) -> Dict[str, Any]:
        if snapshot.get("ok"):
            if check_recovery:
                self.clear_cooldown_if_recovered(snapshot)
            now_local = datetime.now().astimezone()
            active_cd = self.get_active_cooldown(now_local=now_local)
            snapshot["cooldown_active"] = active_cd is not None
            snapshot["cooldown_until_label"] = active_cd["reset_label_ui"] if active_cd else None
            with self._state_lock:
                self._last_snapshot = snapshot
                self._last_fetch_monotonic = time.monotonic()
        return snapshot

    def fetch_usage_sync(self, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> Dict[str, Any]:
        """Ejecuta síncronamente 'agy -p \"/usage\" --output-format json --print-timeout 15s' sin consola."""
        agy_bin = _resolve_agy_executable()
        cmd = [agy_bin, "-p", "/usage", "--output-format", "json", "--print-timeout", "15s"]
        try:
            proc = subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                creationflags=self.CREATE_NO_WINDOW,
            )
        except subprocess.TimeoutExpired:
            self.logger.warning(f"Timeout ({timeout:.1f}s) ejecutando agy /usage.")
            return self.build_error_snapshot("timeout", "La consulta de cuota tardó demasiado en responder.")
        except FileNotFoundError:
            self.logger.warning("No se encontró el ejecutable agy para consultar /usage.")
            return self.build_error_snapshot("exec_missing", "No se encontró el binario de Antigravity (agy).")
        except Exception as ex:
            self.logger.warning(f"Error ejecutando agy /usage: {ex}")
            return self.build_error_snapshot("exec_error", f"No fue posible consultar la cuota: {ex}")

        if proc.returncode != 0:
            err_detail = (proc.stderr or proc.stdout or f"código {proc.returncode}").strip()
            self.logger.warning(f"agy /usage finalizó con código {proc.returncode}: {err_detail[:200]}")
            return self.build_error_snapshot(
                "nonzero_exit",
                f"Antigravity devolvió código {proc.returncode} al consultar cuota.",
            )

        return self._parse_usage_json(proc.stdout)

    async def fetch_usage_async(self, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> Dict[str, Any]:
        """Ejecuta asíncronamente 'agy -p \"/usage\" --output-format json --print-timeout 15s' sin bloquear el loop."""
        return await asyncio.to_thread(self.fetch_usage_sync, timeout)

    def _get_debounced_snapshot(self) -> Optional[Dict[str, Any]]:
        cached: Optional[Dict[str, Any]] = None
        with self._state_lock:
            if (
                self._last_snapshot is not None
                and self._last_snapshot.get("ok")
                and (time.monotonic() - self._last_fetch_monotonic) < self.DEBOUNCE_SECONDS
            ):
                cached = self._last_snapshot
        if cached is not None:
            return self._refresh_cached_snapshot(cached)
        return None

    async def get_usage(
        self,
        force: bool = False,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        check_recovery: bool = True,
    ) -> Dict[str, Any]:
        """Consulta /usage aplicando debounce >= 3.0s cuando force=False."""
        if not force:
            cached = self._get_debounced_snapshot()
            if cached is not None:
                return cached

        snapshot = await self.fetch_usage_async(timeout=timeout)
        return self._record_snapshot_and_check_recovery(snapshot, check_recovery=check_recovery)

    def get_usage_sync(
        self,
        force: bool = False,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        check_recovery: bool = True,
    ) -> Dict[str, Any]:
        """Versión síncrona con el mismo debounce >= 3.0s."""
        if not force:
            cached = self._get_debounced_snapshot()
            if cached is not None:
                return cached

        snapshot = self.fetch_usage_sync(timeout=timeout)
        return self._record_snapshot_and_check_recovery(snapshot, check_recovery=check_recovery)

    def activate_cooldown(
        self,
        blocked_until_dt: datetime,
        window_id: Optional[str],
        window_label: str,
        model_name: str = "",
    ) -> Dict[str, Any]:
        """Activa quota_blocked_until en memoria RAM."""
        target = blocked_until_dt.astimezone() if blocked_until_dt.tzinfo else blocked_until_dt.astimezone()
        with self._state_lock:
            self._quota_blocked_until = target
            self._cooldown_window_id = window_id
            self._cooldown_window_label = window_label or "Gemini Models"
            self._cooldown_model = model_name or ""

        dt_info = format_reset_datetime_es(target.isoformat())
        self.logger.warning(
            f"Cooldown de cuota activado hasta {dt_info['reset_label']} "
            f"(ventana={window_id or 'desconocida'}, modelo={model_name or 'N/D'})."
        )
        return {
            "blocked_until": target,
            "blocked_until_iso": target.isoformat(),
            "window_id": window_id,
            "window_label": self._cooldown_window_label,
            "model_name": self._cooldown_model,
            "reset_label": dt_info["reset_label"],
            "reset_label_ui": dt_info["reset_label_ui"],
            "countdown_seconds": dt_info["countdown_seconds"],
        }

    def clear_cooldown(self) -> None:
        with self._state_lock:
            self._quota_blocked_until = None
            self._cooldown_window_id = None
            self._cooldown_window_label = "Gemini Models"
            self._cooldown_model = ""

    def get_active_cooldown(self, now_local: Optional[datetime] = None) -> Optional[Dict[str, Any]]:
        """Retorna el cooldown vigente o limpia y retorna None si el reloj ya superó la marca."""
        local_now = now_local if now_local is not None else datetime.now().astimezone()
        if local_now.tzinfo is None:
            local_now = local_now.astimezone()

        with self._state_lock:
            blocked_until = self._quota_blocked_until
            if blocked_until is None:
                return None
            if local_now >= blocked_until:
                self._quota_blocked_until = None
                self._cooldown_window_id = None
                self._cooldown_window_label = "Gemini Models"
                self._cooldown_model = ""
                return None
            window_id = self._cooldown_window_id
            window_label = self._cooldown_window_label
            model_name = self._cooldown_model

        dt_info = format_reset_datetime_es(blocked_until.isoformat(), now_local=local_now)
        return {
            "blocked_until": blocked_until,
            "blocked_until_iso": blocked_until.isoformat(),
            "window_id": window_id,
            "window_label": window_label,
            "model_name": model_name,
            "reset_label": dt_info["reset_label"],
            "reset_label_ui": dt_info["reset_label_ui"],
            "countdown_seconds": dt_info["countdown_seconds"],
        }

    def clear_cooldown_if_recovered(self, snapshot: Dict[str, Any]) -> bool:
        """Limpia automáticamente el cooldown si /usage confirma cuota positiva en la ventana bloqueada."""
        if not snapshot or not snapshot.get("ok"):
            return False

        with self._state_lock:
            if self._quota_blocked_until is None:
                return False
            blocked_win = self._cooldown_window_id

        buckets = snapshot.get("buckets") or {}
        b5 = buckets.get("gemini-5h") or snapshot.get("five_hour")
        bw = buckets.get("gemini-weekly") or snapshot.get("weekly")

        recovered = False
        if blocked_win == "gemini-5h" and isinstance(b5, dict):
            recovered = float(b5.get("remaining_pct", 0.0)) > 0.5
        elif blocked_win == "gemini-weekly" and isinstance(bw, dict):
            recovered = float(bw.get("remaining_pct", 0.0)) > 0.5
        elif blocked_win == "gemini-5h" and b5 is None and isinstance(bw, dict):
            # Cuenta gratuita sin bucket 5h: evaluar recuperación usando el bucket semanal presente
            recovered = float(bw.get("remaining_pct", 0.0)) > 0.5
        else:
            values = [float(b.get("remaining_pct", 0.0)) for b in (b5, bw) if isinstance(b, dict)]
            recovered = bool(values) and all(v > 0.5 for v in values)

        if recovered:
            self.logger.info("Consulta /usage confirmó cuota recuperada; limpiando cooldown 429 activo.")
            self.clear_cooldown()
        return recovered

    def build_quota_exhausted_payload(
        self,
        window_label: str,
        reset_label: str,
        reset_label_ui: str,
        is_cooldown_active: bool = False,
        model_name: str = "",
        snapshot: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Construye la respuesta compuesta (voz + texto_orbe + tarjeta modulo_izquierdo)."""
        has_exact_time = bool(reset_label and reset_label != "Sin consumo activo")
        when_phrase = reset_label if has_exact_time else "en cuanto se renueve la ventana de uso"
        when_ui = reset_label_ui if has_exact_time else "Pendiente de renovación"

        if is_cooldown_active:
            voz = (
                f"La nube sigue sin cuota en {window_label}. "
                f"Volverá a estar disponible {when_phrase}. "
                f"Mientras tanto, tus comandos locales siguen activos."
            )
        else:
            voz = (
                f"Me quedé sin cuota de uso en la nube para Gemini Models en {window_label}. "
                f"Podrás volver a usarla {when_phrase}. "
                f"Tus comandos locales siguen operativos."
            )

        if has_exact_time and "a las " in reset_label:
            day_part, time_part = reset_label.split("a las ", 1)
            day_clean = day_part.strip()
            if day_clean == "hoy":
                texto_orbe = f"Cuota agotada hasta las {time_part}"
            elif day_clean == "mañana":
                texto_orbe = f"Sin cuota hasta mañana {time_part}"
            else:
                first_word = day_clean.split()[0] if day_clean else ""
                texto_orbe = f"Sin cuota hasta {first_word} {time_part}".strip()
        else:
            texto_orbe = "Cuota en nube agotada"

        model_line = f"\n- **Perfil afectado:** `{model_name}`" if model_name else ""
        modulo_izquierdo = (
            "### Cuota de Gemini Models Agotada\n\n"
            f"- **Ventana afectada:** {window_label}\n"
            f"- **Renovación exacta:** {when_ui}\n"
            "- **Estado de nube:** En enfriamiento temporal (HTTP 429)"
            f"{model_line}\n\n"
            "> **Comandos locales activos:** puedes seguir abriendo aplicaciones, "
            "controlando la iluminación, consultando fecha/hora o revisando la pestaña **Tokens** en la Consola."
        )

        return {
            "voz": voz,
            "texto_orbe": texto_orbe,
            "modulo_izquierdo": modulo_izquierdo,
            "espera_respuesta": False,
            "quota_exceeded": True,
            "snapshot": snapshot,
        }

    async def handle_quota_exhausted(
        self,
        error_text: str,
        current_model: str = "",
    ) -> Dict[str, Any]:
        """
        Maneja la intercepción de 429 / RESOURCE_EXHAUSTED:
        1) Parsea 'Resets in ...' como respaldo inmediato.
        2) Consulta /usage con timeout corto (8s) para fecha y ventana exactas.
        3) Activa cooldown y genera respuesta compuesta.
        """
        fallback_info = parse_resets_in_duration(error_text)
        snapshot = await self.get_usage(
            force=True,
            timeout=self.FAILSAFE_TIMEOUT_SECONDS,
            check_recovery=False,
        )

        now_local = datetime.now().astimezone()
        chosen_dt: Optional[datetime] = None
        window_id: Optional[str] = None
        window_label: str = "Gemini Models"
        reset_label: str = ""
        reset_label_ui: str = ""

        if snapshot.get("ok"):
            b5 = snapshot.get("five_hour")
            bw = snapshot.get("weekly")
            depleted_bucket: Optional[Dict[str, Any]] = None

            if isinstance(bw, dict) and float(bw.get("remaining_pct", 100.0)) <= 1.0 and not bw.get("is_idle_cycle"):
                depleted_bucket = bw
            elif isinstance(b5, dict) and float(b5.get("remaining_pct", 100.0)) <= 1.0 and not b5.get("is_idle_cycle"):
                depleted_bucket = b5

            if depleted_bucket is not None and depleted_bucket.get("reset_time"):
                try:
                    parsed = datetime.fromisoformat(str(depleted_bucket["reset_time"]).replace("Z", "+00:00"))
                    if parsed.tzinfo is None:
                        parsed = parsed.replace(tzinfo=timezone.utc)
                    candidate_dt = parsed.astimezone(now_local.tzinfo)
                    if candidate_dt > now_local:
                        chosen_dt = candidate_dt
                        window_id = depleted_bucket["id"]
                        window_label = (
                            "la ventana semanal"
                            if depleted_bucket["window"] == "weekly"
                            else "la ventana de 5 horas"
                        )
                        reset_label = depleted_bucket["reset_label"]
                        reset_label_ui = depleted_bucket["reset_label_ui"]
                except Exception:
                    chosen_dt = None

        if chosen_dt is None and fallback_info is not None:
            chosen_dt = fallback_info["blocked_until"]
            window_id = fallback_info["window_id"]
            window_label = fallback_info["window_label"]
            reset_label = fallback_info["reset_label"]
            reset_label_ui = fallback_info["reset_label_ui"]

        if chosen_dt is None and snapshot.get("ok"):
            # Último intento tomando el cubo activo con menor porcentaje disponible
            candidates = [
                b for b in (snapshot.get("five_hour"), snapshot.get("weekly"))
                if isinstance(b, dict) and not b.get("is_idle_cycle") and b.get("reset_epoch", 0) > int(now_local.timestamp())
            ]
            if candidates:
                best = min(candidates, key=lambda b: float(b.get("remaining_pct", 100.0)))
                chosen_dt = datetime.fromtimestamp(best["reset_epoch"], tz=now_local.tzinfo)
                window_id = best["id"]
                window_label = "la ventana semanal" if best["window"] == "weekly" else "la ventana de 5 horas"
                reset_label = best["reset_label"]
                reset_label_ui = best["reset_label_ui"]

        if chosen_dt is None:
            chosen_dt = now_local + timedelta(minutes=5)
            dt_info = format_reset_datetime_es(chosen_dt.isoformat(), now_local=now_local)
            window_id = None
            window_label = "la ventana de uso"
            reset_label = dt_info["reset_label"]
            reset_label_ui = dt_info["reset_label_ui"]

        self.activate_cooldown(
            blocked_until_dt=chosen_dt,
            window_id=window_id,
            window_label=window_label,
            model_name=current_model,
        )

        # Actualizar bandera de cooldown en el snapshot si existe
        if snapshot.get("ok"):
            snapshot["cooldown_active"] = True
            snapshot["cooldown_until_label"] = reset_label_ui
            with self._state_lock:
                self._last_snapshot = snapshot

        return self.build_quota_exhausted_payload(
            window_label=window_label,
            reset_label=reset_label,
            reset_label_ui=reset_label_ui,
            is_cooldown_active=False,
            model_name=current_model,
            snapshot=snapshot if snapshot.get("ok") else None,
        )
