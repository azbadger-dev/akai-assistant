"""
Constructor puro del catálogo y diagnóstico de salud de rutinas (Spec 032).

Módulo desacoplado (0 imports de UI/PyWebView/Mutex Win32) que transforma un
snapshot compilado de `fast_path_config.json` en el payload listo para la UI
de Consola (`Rutinas`), auditando existencia de rutas, escenas, URLs y caché MP3.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Set


def _has_valid_cached_audio(cached_audio: Any, audio_cache_dir: Optional[str]) -> bool:
    """Verifica de forma segura si existe un archivo MP3 cacheado válido (> 100 bytes)."""
    if (
        not isinstance(cached_audio, str)
        or not cached_audio.strip()
        or not audio_cache_dir
        or os.path.basename(cached_audio) != cached_audio
        or os.path.isabs(cached_audio)
    ):
        return False

    mp3_path = os.path.join(audio_cache_dir, cached_audio)
    try:
        return os.path.isfile(mp3_path) and os.path.getsize(mp3_path) > 100
    except OSError:
        return False


def _evaluate_step_health(
    idx: int,
    step: Dict[str, Any],
    known_scenes: Optional[Set[str]],
) -> Dict[str, Any]:
    """Construye la entrada enriquecida de un paso y su diagnóstico de salud."""
    s_type = str(step.get("type") or "").strip().lower()
    s_target = str(step.get("target") or "").strip()
    step_entry: Dict[str, Any] = {
        "index": idx,
        "type": s_type,
        "target": s_target,
        "status": "ok",
        "issue": None,
    }

    if s_type == "file":
        if not s_target or not os.path.exists(s_target):
            step_entry["status"] = "warning"
            step_entry["issue"] = "Archivo o carpeta no encontrado"
    elif s_type == "scene":
        if known_scenes is not None and s_target not in known_scenes:
            step_entry["status"] = "warning"
            step_entry["issue"] = "Escena no encontrada en lighting_scenes.json"
    elif s_type == "url":
        if not s_target.lower().startswith(("http://", "https://")):
            step_entry["status"] = "warning"
            step_entry["issue"] = "URL con esquema no permitido"
    elif s_type == "wait":
        raw_ms = step.get("ms")
        ms_val = raw_ms if isinstance(raw_ms, int) and not isinstance(raw_ms, bool) else 0
        step_entry["ms"] = ms_val
        step_entry["target"] = f"{ms_val} ms"
        if ms_val < 100 or ms_val > 3000:
            step_entry["status"] = "warning"
            step_entry["issue"] = "Pausa fuera de rango (100-3000 ms)"
    elif s_type == "display":
        d_action = str(step.get("action") or "").strip().lower()
        raw_mon = step.get("monitor")
        mon_str = str(raw_mon or "all").strip() or "all"
        mon_lower = mon_str.lower()
        mon_label = "todos" if mon_lower == "all" else ("principal" if mon_lower == "primary" else f"Mon {mon_str}")
        if raw_mon is not None and (
            not isinstance(raw_mon, str)
            or (mon_lower not in ("all", "primary") and (not mon_str.isdigit() or int(mon_str) < 1))
        ):
            step_entry["status"] = "warning"
            step_entry["issue"] = f"Monitor inválido en paso display: {raw_mon}"
        if d_action == "set":
            val = step.get("value")
            if isinstance(val, int) and not isinstance(val, bool) and 0 <= val <= 100:
                step_entry["target"] = f"Brillo {val}% ({mon_label})"
            else:
                step_entry["target"] = f"Brillo ?% ({mon_label})"
                step_entry["status"] = "warning"
                step_entry["issue"] = "Valor de brillo inválido (0-100)"
        elif d_action == "adjust":
            delta = step.get("delta")
            if isinstance(delta, int) and not isinstance(delta, bool) and -100 <= delta <= 100 and delta != 0:
                sign = "+" if delta > 0 else ""
                step_entry["target"] = f"Brillo {sign}{delta}% ({mon_label})"
            else:
                step_entry["target"] = f"Ajuste brillo ? ({mon_label})"
                step_entry["status"] = "warning"
                step_entry["issue"] = "Delta de brillo inválido (-100..100, distinto de 0)"
        elif d_action == "power-off":
            delay = step.get("delay", 1.5)
            step_entry["target"] = "Apagar pantallas"
            if isinstance(delay, bool) or not isinstance(delay, (int, float)) or float(delay) < 0.0 or float(delay) > 10.0:
                step_entry["status"] = "warning"
                step_entry["issue"] = "Retardo de apagado inválido (0.0-10.0 s)"
        else:
            step_entry["target"] = f"Pantalla ({d_action or '?'})"
            step_entry["status"] = "warning"
            step_entry["issue"] = f"Acción de pantalla inválida: {d_action or '?'}"
    elif s_type != "app":
        step_entry["status"] = "warning"
        step_entry["issue"] = f"Tipo de paso desconocido: {s_type or '?'}"

    return step_entry


def build_routines_catalog(
    snap: Any,
    known_scenes: Optional[Set[str]] = None,
    audio_cache_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Construye el catálogo completo de rutinas con estado y diagnóstico de salud de pasos."""
    items: List[Dict[str, Any]] = []
    active_count = 0
    warnings_count = 0

    for r_id, r_def in snap.routines.items():
        is_enabled = bool(r_def.get("enabled", True))
        if is_enabled:
            active_count += 1

        cached_audio = r_def.get("cached_audio")
        has_cached_audio = _has_valid_cached_audio(cached_audio, audio_cache_dir)

        enriched_steps: List[Dict[str, Any]] = []
        routine_issues: List[str] = []
        raw_steps = r_def.get("steps") or []
        for idx, step in enumerate(raw_steps, 1):
            if not isinstance(step, dict):
                continue
            step_entry = _evaluate_step_health(idx, step, known_scenes)
            if step_entry["issue"]:
                routine_issues.append(str(step_entry["issue"]))
            enriched_steps.append(step_entry)

        health = "warning" if routine_issues else "ok"
        if health == "warning":
            warnings_count += 1

        items.append(
            {
                "id": str(r_id),
                "name": str(r_def.get("name") or r_id),
                "enabled": is_enabled,
                "triggers": [str(t) for t in (r_def.get("triggers") or []) if str(t).strip()],
                "voice_phrase": str(r_def.get("voice_phrase") or ""),
                "cached_audio": cached_audio if isinstance(cached_audio, str) else None,
                "has_cached_audio": has_cached_audio,
                "steps": enriched_steps,
                "health": health,
                "issues": routine_issues,
            }
        )

    return {
        "module_enabled": bool(snap.enabled_modules.get("routines", True)),
        "routines_total": len(items),
        "routines_active": active_count,
        "routines_warnings": warnings_count,
        "routines": items,
    }
