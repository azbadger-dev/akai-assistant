#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
manage_fastpath.py — CLI determinista cerrado para la Skill 'akai-fastpath-manager' (Spec 032).

Acciones permitidas:
  validate | list_entries | toggle_module | add_app | add_routine | remove_entry

Toda salida operativa se emite exclusivamente como JSON válido por stdout.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple


def _resolve_repo_root() -> str:
    # scripts -> akai-fastpath-manager -> skills -> .agents -> akai_brain -> src -> repo_root
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "..", ".."))


_REPO_ROOT = _resolve_repo_root()
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from fast_path_router import StartMenuAppIndexer  # noqa: E402
from fastpath_audio_cache import FastPathAudioCache, build_cache_filename  # noqa: E402
from fastpath_config import (  # noqa: E402
    ALLOWED_LAUNCH_TYPES,
    FASTPATH_MODULES,
    FastPathConfigManager,
    normalize_config_text,
    validate_fastpath_config,
    validate_routine_steps,
    validate_trigger_phrase,
)


CREATE_NO_WINDOW = 0x08000000


def _emit_json(payload: Dict[str, Any], exit_code: int = 0) -> int:
    print(json.dumps(payload, ensure_ascii=False))
    return exit_code


def _parse_bool_flag(raw: Any) -> Optional[bool]:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        low = raw.strip().lower()
        if low in ("true", "1", "yes", "si", "sí", "on"):
            return True
        if low in ("false", "0", "no", "off"):
            return False
    return None


def discover_uwp_apps() -> List[Tuple[str, str]]:
    """Consulta Get-StartApps en PowerShell silencioso para descubrir AppIDs UWP."""
    apps: List[Tuple[str, str]] = []
    try:
        res = subprocess.run(
            ["powershell", "-NonInteractive", "-NoProfile", "-Command", "Get-StartApps | ConvertTo-Json -Compress"],
            capture_output=True,
            text=True,
            timeout=4.0,
            creationflags=CREATE_NO_WINDOW,
        )
        if res.returncode == 0 and res.stdout.strip():
            data = json.loads(res.stdout)
            if isinstance(data, dict):
                data = [data]
            if isinstance(data, list):
                for item in data:
                    name = str(item.get("Name", "") or "").strip()
                    app_id = str(item.get("AppID", "") or "").strip()
                    if name and app_id:
                        apps.append((name, f"shell:AppsFolder\\{app_id}"))
    except Exception:
        pass
    return apps


def _discover_app_target(
    app_name: str,
    payload: Dict[str, Any],
) -> Tuple[Optional[str], Optional[str]]:
    """Auto-descubre el objetivo de una app vía config nativa, StartMenuAppIndexer o UWP."""
    native_apps = payload.get("apps", {}).get("native_system_apps", {})
    if app_name in native_apps:
        return str(native_apps[app_name]), "path"

    indexer = StartMenuAppIndexer()
    found = indexer.find_target_for_canonical(app_name)
    if found:
        if found.startswith("shell:AppsFolder"):
            return found, "uwp"
        if found.endswith(":") or "://" in found:
            return found, "uri"
        if found.lower().endswith((".lnk", ".url")):
            return found, "start_menu"
        return found, "path"

    norm_target = normalize_config_text(app_name)
    shortcuts = indexer.get_shortcuts()
    if norm_target in shortcuts:
        return shortcuts[norm_target], "start_menu"
    for s_name, s_path in shortcuts.items():
        if norm_target and (norm_target in s_name or s_name in norm_target):
            return s_path, "start_menu"

    uwp_apps = discover_uwp_apps()
    for u_name, u_target in uwp_apps:
        if normalize_config_text(u_name) == norm_target:
            return u_target, "uwp"
    for u_name, u_target in uwp_apps:
        nu = normalize_config_text(u_name)
        if norm_target and (norm_target in nu or nu in norm_target):
            return u_target, "uwp"

    return None, None


def _infer_launch_type(target: str, explicit_type: Optional[str]) -> str:
    if explicit_type in ALLOWED_LAUNCH_TYPES:
        return explicit_type
    low = target.strip().lower()
    if low.startswith("shell:appsfolder"):
        return "uwp"
    if low.startswith(("http://", "https://")) or (":" in low and low[1:3] not in (":\\", ":/") and not low.startswith("\\")):
        return "uri"
    if low.endswith((".lnk", ".url")):
        return "start_menu"
    return "path"


def _load_mutable_payload(cfg_mgr: FastPathConfigManager) -> Dict[str, Any]:
    if os.path.isfile(cfg_mgr.config_path):
        with open(cfg_mgr.config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        ok, errs = validate_fastpath_config(data)
        if not ok:
            raise ValueError("; ".join(errs))
        return data
    return copy.deepcopy(cfg_mgr.get_snapshot().raw_config)


def _find_trigger_conflicts(
    triggers: List[str],
    payload: Dict[str, Any],
    ignore_app_name: Optional[str] = None,
    ignore_routine_id: Optional[str] = None,
) -> List[str]:
    conflicts: List[str] = []
    homophones = payload.get("apps", {}).get("homophones", {})
    routines = payload.get("routines", {})

    for trig in triggers:
        nt = normalize_config_text(trig)
        if nt in homophones:
            owner = homophones[nt]
            if ignore_app_name is None or owner != ignore_app_name:
                conflicts.append(f"'{nt}' colisiona con app '{owner}'")
        for r_id, r_def in routines.items():
            if ignore_routine_id is not None and r_id == ignore_routine_id:
                continue
            for existing_t in r_def.get("triggers", []):
                if normalize_config_text(existing_t) == nt:
                    conflicts.append(f"'{nt}' colisiona con rutina '{r_id}'")
    return conflicts


def _handle_validate(cfg_mgr: FastPathConfigManager) -> int:
    if not os.path.isfile(cfg_mgr.config_path):
        return _emit_json(
            {
                "status": "error",
                "valid": False,
                "errors": [f"No existe el archivo de configuración: {cfg_mgr.config_path}"],
                "warnings": [],
            },
            exit_code=1,
        )
    try:
        with open(cfg_mgr.config_path, "r", encoding="utf-8") as f:
            payload = json.load(f)
    except Exception as exc:
        return _emit_json(
            {"status": "error", "valid": False, "errors": [f"JSON inválido: {exc}"], "warnings": []},
            exit_code=1,
        )

    ok, errors = validate_fastpath_config(payload)
    warnings: List[str] = []
    if ok:
        seen_triggers: Dict[str, str] = {}
        for h_key, app_name in payload.get("apps", {}).get("homophones", {}).items():
            nh = normalize_config_text(h_key)
            if nh:
                seen_triggers[nh] = f"app:{app_name}"
        for r_id, r_def in payload.get("routines", {}).items():
            for t in r_def.get("triggers", []):
                nt = normalize_config_text(t)
                if nt in seen_triggers:
                    warnings.append(f"Colisión de disparador '{nt}' entre rutina '{r_id}' y {seen_triggers[nt]}")
                else:
                    seen_triggers[nt] = f"routine:{r_id}"

    return _emit_json(
        {
            "status": "ok" if ok else "error",
            "valid": ok,
            "errors": errors,
            "warnings": warnings,
        },
        exit_code=0 if ok else 1,
    )


def _handle_list_entries(cfg_mgr: FastPathConfigManager, kind: str) -> int:
    cfg_mgr.reload_if_changed()
    snap = cfg_mgr.get_snapshot()
    active_routines = sum(1 for r in snap.routines.values() if r.get("enabled", True))
    out: Dict[str, Any] = {
        "status": "ok",
        "counts": {
            "custom_apps": len(snap.custom_apps),
            "homophones": len(snap.homophones),
            "routines_total": len(snap.routines),
            "routines_active": active_routines,
        },
    }
    if kind in ("modules", "all"):
        out["enabled_modules"] = dict(snap.enabled_modules)
    if kind in ("apps", "all"):
        out["apps"] = {
            "homophones": dict(snap.homophones),
            "display_names": dict(snap.display_names),
            "native_system_apps": dict(snap.native_system_apps),
            "custom_apps": copy.deepcopy(snap.custom_apps),
        }
    if kind in ("routines", "all"):
        out["routines"] = copy.deepcopy(snap.routines)
    return _emit_json(out, exit_code=0)


def _handle_toggle_module(cfg_mgr: FastPathConfigManager, module_name: Optional[str], raw_enabled: Optional[str]) -> int:
    if not module_name or module_name not in FASTPATH_MODULES:
        return _emit_json(
            {
                "status": "error",
                "code": "invalid_module",
                "message": f"Módulo inválido '{module_name}'. Permitidos: {list(FASTPATH_MODULES)}",
            },
            exit_code=1,
        )
    parsed = _parse_bool_flag(raw_enabled)
    if parsed is None:
        return _emit_json(
            {"status": "error", "code": "invalid_argument", "message": "Usa --enabled true|false."},
            exit_code=1,
        )
    try:
        summary = cfg_mgr.toggle_module(module_name, parsed)
        return _emit_json(
            {
                "status": "ok",
                "module": module_name,
                "enabled": parsed,
                "enabled_modules": summary["enabled_modules"],
            },
            exit_code=0,
        )
    except Exception as exc:
        return _emit_json({"status": "error", "code": "persist_error", "message": str(exc)}, exit_code=1)


def _handle_add_app(
    cfg_mgr: FastPathConfigManager,
    audio_cache: FastPathAudioCache,
    args: argparse.Namespace,
) -> int:
    app_name = (args.name or "").strip()
    if not app_name:
        return _emit_json(
            {"status": "error", "code": "schema_error", "message": "El parámetro --name es obligatorio.", "conflicts": []},
            exit_code=1,
        )

    raw_aliases = [a.strip() for a in (args.aliases or "").split(",") if a.strip()]
    if not raw_aliases:
        raw_aliases = [app_name]

    norm_aliases: List[str] = []
    seen_a = set()
    for alias in raw_aliases:
        ok_t, norm_t, err_t = validate_trigger_phrase(alias)
        if not ok_t:
            return _emit_json(
                {"status": "error", "code": "invalid_trigger", "message": err_t, "conflicts": []},
                exit_code=1,
            )
        if norm_t not in seen_a:
            seen_a.add(norm_t)
            norm_aliases.append(norm_t)

    try:
        payload = _load_mutable_payload(cfg_mgr)
    except Exception as exc:
        return _emit_json(
            {"status": "error", "code": "schema_error", "message": f"Configuración corrupta: {exc}", "conflicts": []},
            exit_code=1,
        )

    conflicts = _find_trigger_conflicts(norm_aliases, payload, ignore_app_name=app_name if args.force else None)
    if app_name in payload.get("apps", {}).get("custom_apps", {}) and not args.force:
        conflicts.append(f"La app '{app_name}' ya existe en custom_apps")
    if conflicts and not args.force:
        return _emit_json(
            {
                "status": "error",
                "code": "collision",
                "message": "Se detectaron colisiones de alias o aplicación existente (usa --force para sobrescribir).",
                "conflicts": conflicts,
            },
            exit_code=1,
        )

    target = (args.target or "").strip()
    if target:
        launch_type = _infer_launch_type(target, args.launch_type)
    else:
        discovered_target, discovered_type = _discover_app_target(app_name, payload)
        if not discovered_target or not discovered_type:
            return _emit_json(
                {
                    "status": "error",
                    "code": "target_not_found",
                    "message": f"No se encontró ejecutable ni acceso directo para '{app_name}'.",
                    "conflicts": [],
                },
                exit_code=1,
            )
        target = discovered_target
        launch_type = args.launch_type if args.launch_type in ALLOWED_LAUNCH_TYPES else discovered_type

    voice_phrase = (args.voice or "").strip() or f"Listo, abriendo {app_name} para ti."

    cached_audio: Optional[str] = None
    if not args.no_tts:
        target_mp3 = build_cache_filename("app", app_name)
        cached_audio = audio_cache.synthesize_and_cache(voice_phrase, target_mp3)

    apps_sec = payload.setdefault("apps", {})
    homophones = apps_sec.setdefault("homophones", {})
    display_names = apps_sec.setdefault("display_names", {})
    voice_phrases = apps_sec.setdefault("voice_phrases", {})
    custom_apps = apps_sec.setdefault("custom_apps", {})

    if args.force:
        # Limpiar alias antiguos pertenecientes a esta app antes de registrar los nuevos
        stale = [k for k, v in homophones.items() if v == app_name and k not in seen_a]
        for sk in stale:
            homophones.pop(sk, None)

    for alias in norm_aliases:
        homophones[alias] = app_name

    display_names[app_name] = app_name
    voice_phrases[app_name] = voice_phrase
    custom_apps[app_name] = {
        "target": target,
        "launch_type": launch_type,
        "voice_phrase": voice_phrase,
        "cached_audio": cached_audio,
    }

    existed_before = os.path.isfile(cfg_mgr.config_path)
    try:
        cfg_mgr.save_config_atomic(payload, create_backup=True)
    except Exception as exc:
        return _emit_json(
            {"status": "error", "code": "schema_error", "message": str(exc), "conflicts": []},
            exit_code=1,
        )

    return _emit_json(
        {
            "status": "ok",
            "action": "add_app",
            "app": app_name,
            "target": target,
            "launch_type": launch_type,
            "aliases_added": norm_aliases,
            "voice_phrase": voice_phrase,
            "cached_audio": cached_audio,
            "backup_created": existed_before and os.path.isfile(f"{cfg_mgr.config_path}.bak"),
        },
        exit_code=0,
    )


def _handle_add_routine(
    cfg_mgr: FastPathConfigManager,
    audio_cache: FastPathAudioCache,
    args: argparse.Namespace,
) -> int:
    raw_id = (args.id or "").strip()
    name = (args.name or "").strip()
    if not raw_id and name:
        raw_id = re.sub(r"[^a-z0-9]+", "_", normalize_config_text(name)).strip("_")
    routine_id = re.sub(r"[^a-z0-9_-]+", "_", raw_id.lower()).strip("_")

    if not routine_id or not name:
        return _emit_json(
            {"status": "error", "code": "schema_error", "message": "Los parámetros --id y --name son obligatorios."},
            exit_code=1,
        )

    raw_triggers = [t.strip() for t in (args.triggers or "").split(",") if t.strip()]
    if not raw_triggers:
        return _emit_json(
            {"status": "error", "code": "invalid_trigger", "message": "Debe especificarse al menos un disparador en --triggers."},
            exit_code=1,
        )

    norm_triggers: List[str] = []
    seen_t = set()
    for trig in raw_triggers:
        ok_t, norm_t, err_t = validate_trigger_phrase(trig)
        if not ok_t:
            return _emit_json({"status": "error", "code": "invalid_trigger", "message": err_t}, exit_code=1)
        if norm_t not in seen_t:
            seen_t.add(norm_t)
            norm_triggers.append(norm_t)

    try:
        steps = json.loads(args.steps or "[]")
    except Exception as exc:
        return _emit_json(
            {"status": "error", "code": "schema_error", "message": f"JSON inválido en --steps: {exc}"},
            exit_code=1,
        )

    ok_steps, step_errors = validate_routine_steps(steps)
    if not ok_steps:
        return _emit_json(
            {"status": "error", "code": "schema_error", "message": "; ".join(step_errors)},
            exit_code=1,
        )

    enabled_flag = _parse_bool_flag(args.enabled) if args.enabled is not None else True
    if enabled_flag is None:
        return _emit_json(
            {"status": "error", "code": "schema_error", "message": "Valor inválido en --enabled (usa true|false)."},
            exit_code=1,
        )

    try:
        payload = _load_mutable_payload(cfg_mgr)
    except Exception as exc:
        return _emit_json(
            {"status": "error", "code": "schema_error", "message": f"Configuración corrupta: {exc}"},
            exit_code=1,
        )

    conflicts = _find_trigger_conflicts(
        norm_triggers,
        payload,
        ignore_routine_id=routine_id if args.force else None,
    )
    if routine_id in payload.get("routines", {}) and not args.force:
        conflicts.append(f"La rutina '{routine_id}' ya existe")
    if conflicts and not args.force:
        return _emit_json(
            {
                "status": "error",
                "code": "collision",
                "message": "Se detectaron colisiones con rutinas o alias existentes (usa --force para sobrescribir).",
                "conflicts": conflicts,
            },
            exit_code=1,
        )

    voice_phrase = (args.voice or "").strip() or f"Listo, ejecutando {name}."
    cached_audio: Optional[str] = None
    if not args.no_tts:
        target_mp3 = build_cache_filename("routine", routine_id)
        cached_audio = audio_cache.synthesize_and_cache(voice_phrase, target_mp3)

    routines_sec = payload.setdefault("routines", {})
    routines_sec[routine_id] = {
        "name": name,
        "triggers": norm_triggers,
        "enabled": enabled_flag,
        "voice_phrase": voice_phrase,
        "cached_audio": cached_audio,
        "steps": steps,
    }

    existed_before = os.path.isfile(cfg_mgr.config_path)
    try:
        cfg_mgr.save_config_atomic(payload, create_backup=True)
    except Exception as exc:
        return _emit_json({"status": "error", "code": "schema_error", "message": str(exc)}, exit_code=1)

    return _emit_json(
        {
            "status": "ok",
            "action": "add_routine",
            "routine_id": routine_id,
            "name": name,
            "triggers": norm_triggers,
            "steps_count": len(steps),
            "voice_phrase": voice_phrase,
            "cached_audio": cached_audio,
            "backup_created": existed_before and os.path.isfile(f"{cfg_mgr.config_path}.bak"),
        },
        exit_code=0,
    )


def _handle_remove_entry(
    cfg_mgr: FastPathConfigManager,
    audio_cache: FastPathAudioCache,
    kind: Optional[str],
    key: Optional[str],
) -> int:
    clean_key = (key or "").strip()
    if kind not in ("app", "routine") or not clean_key:
        return _emit_json(
            {
                "status": "error",
                "code": "invalid_argument",
                "message": "Usa --kind <app|routine> --key '<nombre_o_id>'.",
            },
            exit_code=1,
        )

    try:
        payload = _load_mutable_payload(cfg_mgr)
    except Exception as exc:
        return _emit_json({"status": "error", "code": "schema_error", "message": str(exc)}, exit_code=1)

    removed_audio: Optional[str] = None
    resolved_key: Optional[str] = None

    if kind == "routine":
        routines = payload.get("routines", {})
        if clean_key in routines:
            resolved_key = clean_key
        else:
            norm_k = normalize_config_text(clean_key)
            for r_id in routines.keys():
                if normalize_config_text(r_id) == norm_k:
                    resolved_key = r_id
                    break
        if not resolved_key:
            return _emit_json(
                {"status": "error", "code": "not_found", "message": f"Rutina '{clean_key}' no encontrada."},
                exit_code=1,
            )
        removed_def = routines.pop(resolved_key)
        cached_name = removed_def.get("cached_audio") if isinstance(removed_def, dict) else None
        if cached_name and audio_cache.remove_cached_audio(cached_name):
            removed_audio = cached_name
    else:
        apps_sec = payload.get("apps", {})
        custom_apps = apps_sec.get("custom_apps", {})
        homophones = apps_sec.get("homophones", {})
        display_names = apps_sec.get("display_names", {})
        voice_phrases = apps_sec.get("voice_phrases", {})
        native_apps = apps_sec.get("native_system_apps", {})

        if clean_key in custom_apps:
            resolved_key = clean_key
        else:
            norm_k = normalize_config_text(clean_key)
            for app_k in custom_apps.keys():
                if normalize_config_text(app_k) == norm_k:
                    resolved_key = app_k
                    break

        if not resolved_key:
            return _emit_json(
                {
                    "status": "error",
                    "code": "not_found",
                    "message": f"Aplicación personalizada '{clean_key}' no encontrada.",
                },
                exit_code=1,
            )

        removed_def = custom_apps.pop(resolved_key)
        cached_name = removed_def.get("cached_audio") if isinstance(removed_def, dict) else None
        if cached_name and audio_cache.remove_cached_audio(cached_name):
            removed_audio = cached_name

        stale_homophones = [hk for hk, hv in homophones.items() if hv == resolved_key]
        for hk in stale_homophones:
            homophones.pop(hk, None)
        if resolved_key not in native_apps:
            display_names.pop(resolved_key, None)
            voice_phrases.pop(resolved_key, None)

    try:
        cfg_mgr.save_config_atomic(payload, create_backup=True)
    except Exception as exc:
        return _emit_json({"status": "error", "code": "persist_error", "message": str(exc)}, exit_code=1)

    return _emit_json(
        {
            "status": "ok",
            "action": "remove_entry",
            "kind": kind,
            "key": resolved_key,
            "removed_audio": removed_audio,
        },
        exit_code=0,
    )


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="CLI determinista para administrar fast_path_config.json y rutinas Fast-Path."
    )
    parser.add_argument(
        "--action",
        required=True,
        choices=["validate", "list_entries", "toggle_module", "add_app", "add_routine", "remove_entry"],
        help="Acción cerrada a ejecutar.",
    )
    parser.add_argument("--config", help="Ruta explícita a fast_path_config.json (opcional).")
    parser.add_argument("--cache-dir", help="Ruta explícita al directorio de caché MP3 (opcional).")
    parser.add_argument("--kind", choices=["apps", "routines", "modules", "all", "app", "routine"])
    parser.add_argument("--module", help="Nombre de módulo Fast-Path para toggle_module.")
    parser.add_argument("--enabled", help="Estado booleano (true|false).")
    parser.add_argument("--name", help="Nombre legible de la app o rutina.")
    parser.add_argument("--aliases", help="Alias separados por coma para add_app.")
    parser.add_argument("--target", help="Ruta o AppID opcional para add_app.")
    parser.add_argument("--launch-type", choices=list(ALLOWED_LAUNCH_TYPES))
    parser.add_argument("--voice", help="Frase de confirmación TTS.")
    parser.add_argument("--id", help="Slug identificador de la rutina.")
    parser.add_argument("--triggers", help="Disparadores separados por coma para add_routine.")
    parser.add_argument("--steps", help="Array JSON de pasos para add_routine.")
    parser.add_argument("--key", help="Clave o nombre de entrada a eliminar.")
    parser.add_argument("--force", action="store_true", help="Permite sobrescribir colisiones o entradas previas.")
    parser.add_argument("--no-tts", action="store_true", help="Omite pre-síntesis MP3.")

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    cfg_mgr = FastPathConfigManager(repo_root=_REPO_ROOT, config_path=args.config)
    audio_cache = FastPathAudioCache(cache_dir=args.cache_dir, repo_root=_REPO_ROOT)

    if args.action == "validate":
        return _handle_validate(cfg_mgr)
    if args.action == "list_entries":
        kind = args.kind if args.kind in ("apps", "routines", "modules", "all") else "all"
        return _handle_list_entries(cfg_mgr, kind)
    if args.action == "toggle_module":
        return _handle_toggle_module(cfg_mgr, args.module, args.enabled)
    if args.action == "add_app":
        return _handle_add_app(cfg_mgr, audio_cache, args)
    if args.action == "add_routine":
        return _handle_add_routine(cfg_mgr, audio_cache, args)
    if args.action == "remove_entry":
        return _handle_remove_entry(cfg_mgr, audio_cache, args.kind, args.key)

    return _emit_json({"status": "error", "code": "unknown_action", "message": "Acción desconocida."}, exit_code=1)


if __name__ == "__main__":
    sys.exit(main())
