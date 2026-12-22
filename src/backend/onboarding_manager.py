"""
Gestor de Onboarding Portable, Auditoría de Entorno, CLI agy y .env (Spec 035).

Módulo puro desacoplado de core.py que administra:
- Auditoría del entorno, flujo `agy login` y verificación `agy -p "/usage"` (0 tokens).
- Validación en vivo de `GROQ_API_KEY` y escritura atómica segura de `.env`.
- Personalización opcional no destructiva en LTM y `fast_path_config.json`.
- Sellado estricto de `onboarding_completed` (`complete` / `defer` vs cierre `X`).
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from agy_auth_session import (
    build_refreshed_env,
    cancel_login,
    install_agy_cli_windows,
    is_allowed_dynamic_url,
    poll_login_status,
    resolve_agy_bin_live,
    retry_login_verification,
    start_interactive_login,
    submit_login_code,
)
from akai_logger import log_akai_message
from bootstrap import load_config, mark_onboarding_completed, resolve_repo_root, update_config_atomic
from fail_gracefully import (
    build_error_card,
    classify_agy_error,
    classify_groq_error,
    log_technical_error,
    mask_secret_value,
)
from fastpath_config import FASTPATH_MODULES, validate_fastpath_config
from onboarding_window import (
    OnboardingApi,
    build_onboarding_payload,
    build_post_onboarding_payload,
    cancel_onboarding_tts_watchdog,
    destroy_onboarding_window,
    open_onboarding_window,
    run_first_run_sequence,
    run_post_onboarding_welcome,
    schedule_open_onboarding_after_pause,
)
from presets_manager import (
    ALLOWED_PRESETS,
    DEFAULT_PRESET,
    apply_consumption_preset,
    ensure_brain_artifacts_for_preset,
    get_active_preset,
    normalize_preset,
)
from quota_monitor import QuotaMonitor

CREATE_NO_WINDOW: int = 0x08000000
_GROQ_MODELS_URL: str = "https://api.groq.com/openai/v1/models"

_ENV_LOCK = threading.Lock()
_LTM_LOCK = threading.Lock()
_FP_LOCK = threading.Lock()

__all__ = [
    "CREATE_NO_WINDOW",
    "OnboardingApi",
    "build_onboarding_payload",
    "build_post_onboarding_payload",
    "build_refreshed_env",
    "cancel_login",
    "cancel_onboarding_tts_watchdog",
    "check_internet_fast",
    "complete_onboarding",
    "defer_onboarding",
    "destroy_onboarding_window",
    "detect_windows_apps",
    "install_agy_cli_windows",
    "is_allowed_dynamic_url",
    "open_onboarding_window",
    "poll_login_status",
    "read_env_vars",
    "resolve_agy_bin_live",
    "retry_login_verification",
    "run_environment_audit",
    "run_first_run_sequence",
    "run_post_onboarding_welcome",
    "save_fastpath_preferences",
    "save_user_name_to_ltm",
    "schedule_open_onboarding_after_pause",
    "start_agy_login",
    "start_interactive_login",
    "submit_login_code",
    "validate_and_save_groq_key",
    "verify_agy_connection",
    "write_env_atomic",
]


def check_internet_fast(timeout_seconds: float = 1.5) -> bool:
    """Comprueba conectividad básica TCP sin bloquear más de `timeout_seconds`."""
    deadline = time.monotonic() + max(0.3, timeout_seconds)
    targets = (("1.1.1.1", 53), ("8.8.8.8", 53), ("www.google.com", 80))
    while time.monotonic() < deadline:
        for host, port in targets:
            try:
                sock = socket.create_connection((host, port), timeout=0.35)
                sock.close()
                return True
            except OSError:
                pass
        time.sleep(0.15)
    return False


def _resolve_agy_bin() -> Optional[str]:
    return resolve_agy_bin_live()


def _write_json_atomic(target_path: str, payload: Dict[str, Any], indent: int = 2) -> None:
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    tmp_path = f"{target_path}.{os.getpid()}.tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8", newline="\r\n") as f:
            json.dump(payload, f, indent=indent, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, target_path)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def read_env_vars(repo_root: Optional[str] = None) -> Dict[str, str]:
    """Lee pares KEY=VALUE del archivo `.env` sin lanzar excepciones."""
    resolved = resolve_repo_root(repo_root)
    env_path = os.path.join(resolved, ".env")
    result: Dict[str, str] = {}
    if not os.path.exists(env_path):
        return result
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                result[k.strip()] = v.strip().strip("\"'")
    except Exception:
        pass
    return result


def write_env_atomic(
    updates: Dict[str, str],
    repo_root: Optional[str] = None,
) -> Tuple[bool, Optional[str]]:
    """Actualiza o agrega claves en `.env` de forma atómica preservando comentarios y otras claves."""
    resolved = resolve_repo_root(repo_root)
    env_path = os.path.join(resolved, ".env")
    tmp_path = f"{env_path}.{os.getpid()}.tmp"
    clean_updates = {str(k).strip(): str(v).strip() for k, v in updates.items() if str(k).strip()}

    with _ENV_LOCK:
        try:
            existing_lines: List[str] = []
            if os.path.exists(env_path):
                with open(env_path, "r", encoding="utf-8") as f:
                    existing_lines = f.read().splitlines()

            seen_keys = set()
            new_lines: List[str] = []
            for line in existing_lines:
                stripped = line.strip()
                if stripped and not stripped.startswith("#") and "=" in line:
                    raw_key, _ = line.split("=", 1)
                    key_name = raw_key.strip()
                    if key_name in clean_updates:
                        new_lines.append(f"{key_name}={clean_updates[key_name]}")
                        seen_keys.add(key_name)
                        continue
                new_lines.append(line)

            for key_name, val in clean_updates.items():
                if key_name not in seen_keys:
                    new_lines.append(f"{key_name}={val}")

            payload = "\n".join(new_lines).rstrip("\n") + "\n"
            with open(tmp_path, "w", encoding="utf-8", newline="\r\n") as f:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, env_path)
            return True, None
        except Exception as exc:
            log_technical_error("OnboardingManager", "ENV_WRITE_ERROR", str(exc), repo_root=resolved)
            return False, "ENV_WRITE_ERROR"
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass


def run_environment_audit(repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Audita prerrequisitos reales: agy en PATH, sesión Google, red, GROQ_API_KEY y stack de voz."""
    resolved = resolve_repo_root(repo_root)
    checks: List[Dict[str, Any]] = []

    agy_bin = _resolve_agy_bin()
    checks.append({
        "id": "agy_cli",
        "label": "Google Antigravity CLI (agy)",
        "status": "ready" if agy_bin else "pending",
        "detail": f"Detectado en {os.path.basename(agy_bin)}." if agy_bin else "No encontrado en PATH.",
        "error": None if agy_bin else build_error_card("AGY_NOT_FOUND"),
    })

    if not agy_bin:
        auth_ok, auth_err = False, build_error_card("AGY_NOT_FOUND")
    else:
        auth_ok, auth_err = _check_agy_auth_status(agy_bin, resolved)
    checks.append({
        "id": "google_auth",
        "label": "Sesión de Google en Antigravity",
        "status": "ready" if auth_ok else "pending",
        "detail": "Sesión verificada." if auth_ok else "Pendiente de iniciar sesión.",
        "error": None if auth_ok else auth_err,
    })

    net_ok = check_internet_fast(timeout_seconds=1.2)
    checks.append({
        "id": "network",
        "label": "Conectividad a internet",
        "status": "ready" if net_ok else "pending",
        "detail": "Conexión activa." if net_ok else "Sin acceso a internet.",
        "error": None if net_ok else build_error_card("NETWORK_OFFLINE"),
    })

    wake_ok = os.path.exists(os.path.join(resolved, "models", "oye_akai.onnx"))
    checks.append({
        "id": "voice_stack",
        "label": "Motor de voz local (OpenWakeWord + Edge-TTS)",
        "status": "ready" if wake_ok else "optional",
        "detail": "Modelo 'Oye Akai' listo." if wake_ok else "Modelo 'oye_akai.onnx' ausente (usará contingencia Alexa).",
        "error": None,
    })

    all_ready = all(c["status"] == "ready" for c in checks if c["id"] in ("agy_cli", "google_auth", "network"))
    return {"ok": True, "checks": checks, "all_required_ready": all_ready}


def _looks_unauthenticated(text: str) -> bool:
    low = (text or "").lower()
    return any(tok in low for tok in ("not logged in", "logged out", "no active", "unauthenticated", "sign in"))


def _check_agy_auth_status(agy_bin: str, repo_root: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
    try:
        proc = subprocess.run(
            [agy_bin, "login", "--status"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8.0,
            creationflags=CREATE_NO_WINDOW,
        )
        combined = "\n".join(p for p in (proc.stdout, proc.stderr) if p).strip()
        if proc.returncode == 0 and not _looks_unauthenticated(combined):
            return True, None
        code = classify_agy_error(combined, returncode=proc.returncode)
        return False, build_error_card("GOOGLE_AUTH_REQUIRED" if code == "AGY_OUTPUT_INVALID" else code, combined)
    except subprocess.TimeoutExpired:
        return False, build_error_card("NETWORK_OFFLINE", "agy login --status timeout")
    except FileNotFoundError:
        return False, build_error_card("AGY_NOT_FOUND")
    except Exception as exc:
        log_technical_error("OnboardingManager", "GOOGLE_AUTH_REQUIRED", str(exc), repo_root=repo_root)
        return False, build_error_card("GOOGLE_AUTH_REQUIRED")


def start_agy_login(no_browser: bool = False, repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Ejecuta `agy login` sin consola negra visible."""
    resolved = resolve_repo_root(repo_root)
    agy_bin = _resolve_agy_bin()
    if not agy_bin:
        return {"ok": False, "authenticated": False, "error": build_error_card("AGY_NOT_FOUND")}

    cmd = [agy_bin, "login"] + (["--no-browser"] if no_browser else [])
    try:
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120.0,
            creationflags=CREATE_NO_WINDOW,
        )
        combined = "\n".join(p for p in (proc.stdout, proc.stderr) if p).strip()
        if proc.returncode == 0 and not _looks_unauthenticated(combined):
            return {"ok": True, "authenticated": True, "error": None}
        code = classify_agy_error(combined, returncode=proc.returncode)
        code = "GOOGLE_AUTH_REQUIRED" if code == "AGY_OUTPUT_INVALID" else code
        log_technical_error("OnboardingManager", code, combined, repo_root=resolved)
        return {"ok": False, "authenticated": False, "error": build_error_card(code, combined)}
    except subprocess.TimeoutExpired:
        log_technical_error("OnboardingManager", "NETWORK_OFFLINE", "agy login timeout 120s", repo_root=resolved)
        return {"ok": False, "authenticated": False, "error": build_error_card("NETWORK_OFFLINE")}
    except FileNotFoundError:
        return {"ok": False, "authenticated": False, "error": build_error_card("AGY_NOT_FOUND")}
    except Exception as exc:
        log_technical_error("OnboardingManager", "GOOGLE_AUTH_REQUIRED", str(exc), repo_root=resolved)
        return {"ok": False, "authenticated": False, "error": build_error_card("GOOGLE_AUTH_REQUIRED")}


def _usage_error(code: str, detail: Optional[str] = None) -> Dict[str, Any]:
    return {
        "ok": False,
        "authenticated": False,
        "total_tokens": 0,
        "weekly_remaining_pct": None,
        "five_hour_remaining_pct": None,
        "error": build_error_card(code, detail),
    }


def verify_agy_connection(repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Verifica conexión y cuota real con 0 tokens mediante `agy -p \"/usage\" --output-format json`."""
    resolved = resolve_repo_root(repo_root)
    agy_bin = _resolve_agy_bin()
    if not agy_bin:
        return _usage_error("AGY_NOT_FOUND")

    cmd = [agy_bin, "-p", "/usage", "--output-format", "json", "--print-timeout", "15s"]
    try:
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15.0,
            creationflags=CREATE_NO_WINDOW,
        )
    except subprocess.TimeoutExpired:
        log_technical_error("OnboardingManager", "NETWORK_OFFLINE", "agy /usage timeout 15s", repo_root=resolved)
        return _usage_error("NETWORK_OFFLINE")
    except FileNotFoundError:
        return _usage_error("AGY_NOT_FOUND")
    except Exception as exc:
        log_technical_error("OnboardingManager", "AGY_OUTPUT_INVALID", str(exc), repo_root=resolved)
        return _usage_error("AGY_OUTPUT_INVALID")

    combined = "\n".join(p for p in (proc.stdout, proc.stderr) if p).strip()
    if proc.returncode != 0:
        code = classify_agy_error(combined, returncode=proc.returncode)
        log_technical_error("OnboardingManager", code, combined, repo_root=resolved)
        return _usage_error(code, combined)

    snap = QuotaMonitor()._parse_usage_json(proc.stdout or "")
    if not snap.get("ok"):
        code = classify_agy_error(combined or str(snap.get("error_message") or ""))
        log_technical_error("OnboardingManager", code, combined or str(snap.get("error_message")), repo_root=resolved)
        return _usage_error(code, snap.get("error_message"))

    weekly = snap.get("weekly") or {}
    five_h = snap.get("five_hour") or {}
    return {
        "ok": True,
        "authenticated": True,
        "total_tokens": int(snap.get("total_tokens", 0) or 0),
        "weekly_remaining_pct": weekly.get("remaining_pct") if isinstance(weekly, dict) else None,
        "five_hour_remaining_pct": five_h.get("remaining_pct") if isinstance(five_h, dict) else None,
        "is_weekly_only": bool(snap.get("is_weekly_only", False)),
        "error": None,
    }


def validate_and_save_groq_key(
    api_key: Optional[str],
    repo_root: Optional[str] = None,
) -> Dict[str, Any]:
    """Valida en vivo `GROQ_API_KEY` (o maneja omisión) y persiste atómicamente en `.env`."""
    resolved = resolve_repo_root(repo_root)
    trimmed = (api_key or "").strip()
    if not trimmed:
        card = build_error_card("GROQ_KEY_MISSING")
        return {"ok": True, "skipped": True, "saved": False, "masked": "", "warning": card["cause"], "error": card}

    req = urllib.request.Request(
        _GROQ_MODELS_URL,
        headers={"Authorization": f"Bearer {trimmed}", "Accept": "application/json", "User-Agent": "AkaiAssistant/1.0"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            status = getattr(resp, "status", 200)
            if status != 200:
                code = classify_groq_error(status_code=status)
                return {"ok": False, "skipped": False, "saved": False, "masked": "", "warning": None, "error": build_error_card(code)}
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        code = classify_groq_error(status_code=exc.code, raw_error=body)
        log_technical_error("OnboardingManager", code, f"HTTP {exc.code}: {body[:200]}", repo_root=resolved)
        return {"ok": False, "skipped": False, "saved": False, "masked": "", "warning": None, "error": build_error_card(code)}
    except Exception as exc:
        code = classify_groq_error(status_code=None, raw_error=str(exc))
        log_technical_error("OnboardingManager", code, str(exc), repo_root=resolved)
        return {"ok": False, "skipped": False, "saved": False, "masked": "", "warning": None, "error": build_error_card(code)}

    ok_write, write_err = write_env_atomic({"GROQ_API_KEY": trimmed}, repo_root=resolved)
    if not ok_write:
        return {"ok": False, "skipped": False, "saved": False, "masked": "", "warning": None, "error": build_error_card(write_err or "ENV_WRITE_ERROR")}

    return {"ok": True, "skipped": False, "saved": True, "masked": mask_secret_value(trimmed), "warning": None, "error": None}


def save_user_name_to_ltm(user_name: Optional[str], repo_root: Optional[str] = None) -> bool:
    """Guarda o actualiza únicamente el nombre del usuario en LTM preservando todos los demás recuerdos."""
    clean_name = (user_name or "").strip()
    if not clean_name:
        return True

    resolved = resolve_repo_root(repo_root)
    ltm_path = os.path.join(resolved, "src", "akai_brain", "long_term_memory.json")
    with _LTM_LOCK:
        data: Dict[str, Any] = {"next_id": 1, "contexto_general": [], "reglas": [], "contexto_usuario": []}
        if os.path.exists(ltm_path):
            try:
                with open(ltm_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    for key in ("contexto_general", "reglas", "contexto_usuario"):
                        if isinstance(loaded.get(key), list):
                            data[key] = loaded[key]
                    if isinstance(loaded.get("next_id"), int) and loaded["next_id"] >= 1:
                        data["next_id"] = loaded["next_id"]
            except Exception:
                pass

        user_entries = data["contexto_usuario"]
        updated = False
        for item in user_entries:
            if isinstance(item, dict) and str(item.get("title", "")).strip().lower() == "nombre del usuario":
                item["content"] = f"El usuario se llama {clean_name}."
                updated = True
                break
        if not updated:
            next_id = int(data.get("next_id", 1) or 1)
            user_entries.append({"id": next_id, "title": "Nombre del usuario", "content": f"El usuario se llama {clean_name}."})
            data["next_id"] = next_id + 1

        try:
            _write_json_atomic(ltm_path, data, indent=4)
            return True
        except Exception as exc:
            log_technical_error("OnboardingManager", "ENV_WRITE_ERROR", f"LTM save: {exc}", repo_root=resolved)
            return False


def detect_windows_apps() -> List[Dict[str, Any]]:
    """Detección rápida (<20 ms) de aplicaciones comunes en Windows sin recursión pesada."""
    local_app = os.environ.get("LOCALAPPDATA", "")
    prog_files = os.environ.get("ProgramFiles", r"C:\Program Files")
    prog_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    catalog = [
        ("chrome", "Chrome", "path", [os.path.join(prog_files, "Google", "Chrome", "Application", "chrome.exe"), os.path.join(prog_x86, "Google", "Chrome", "Application", "chrome.exe")], "chrome.exe"),
        ("code", "Code", "path", [os.path.join(local_app, "Programs", "Microsoft VS Code", "Code.exe"), os.path.join(prog_files, "Microsoft VS Code", "Code.exe")], "code"),
        ("spotify", "Spotify", "path", [os.path.join(os.environ.get("APPDATA", ""), "Spotify", "Spotify.exe")], "spotify"),
        ("discord", "Discord", "path", [os.path.join(local_app, "Discord", "Update.exe")], "discord"),
        ("warp", "Warp", "path", [os.path.join(local_app, "Programs", "Warp", "warp.exe")], "warp"),
        ("notepad", "Notepad", "path", [], "notepad.exe"),
        ("calculator", "Calculator", "path", [], "calc.exe"),
    ]
    suggestions: List[Dict[str, Any]] = []
    for app_id, label, launch_type, paths, which_cmd in catalog:
        found = next((p for p in paths if p and os.path.exists(p)), "") or (shutil.which(which_cmd) or "")
        suggestions.append({"id": app_id, "label": label, "exe_or_path": found or which_cmd, "launch_type": launch_type, "detected": bool(found), "selected": False})
    return suggestions


def save_fastpath_preferences(
    enabled_modules: Optional[Dict[str, Any]] = None,
    selected_apps: Optional[List[Dict[str, Any]]] = None,
    repo_root: Optional[str] = None,
) -> bool:
    """Actualiza módulos y apps en `fast_path_config.json` sin borrar rutinas ni apps previas."""
    if enabled_modules is None and not selected_apps:
        return True

    resolved = resolve_repo_root(repo_root)
    fp_path = os.path.join(resolved, "src", "akai_brain", "fast_path_config.json")
    bp_path = os.path.join(resolved, "blueprints", "fast_path_config.blueprint.json")

    with _FP_LOCK:
        payload: Dict[str, Any] = {}
        for candidate in (fp_path, bp_path):
            if os.path.exists(candidate):
                try:
                    with open(candidate, "r", encoding="utf-8") as f:
                        loaded = json.load(f)
                    if isinstance(loaded, dict):
                        payload = loaded
                        break
                except Exception:
                    pass
        if not payload:
            return False

        mods = payload.setdefault("enabled_modules", {})
        if isinstance(enabled_modules, dict) and isinstance(mods, dict):
            for key, val in enabled_modules.items():
                if key in FASTPATH_MODULES and isinstance(val, bool):
                    mods[key] = val

        apps = payload.setdefault("apps", {})
        if isinstance(selected_apps, list) and isinstance(apps, dict):
            custom = apps.setdefault("custom_apps", {})
            display = apps.setdefault("display_names", {})
            phrases = apps.setdefault("voice_phrases", {})
            homophones = apps.setdefault("homophones", {})
            native_apps = apps.get("native_system_apps", {})
            for entry in selected_apps:
                if not isinstance(entry, dict):
                    continue
                label = str(entry.get("label") or "").strip()
                target = str(entry.get("exe_or_path") or "").strip()
                ltype = str(entry.get("launch_type") or "path").strip()
                if not label or not target or ltype not in ("path", "uwp", "start_menu", "uri"):
                    continue
                if label not in native_apps and label not in custom and label not in display:
                    custom[label] = {"target": target, "launch_type": ltype, "voice_phrase": f"Listo, abriendo {label}."}
                    display[label] = label
                    phrases[label] = f"Listo, abriendo {label}."
                homophones.setdefault(label.lower(), label)

        ok_valid, errs = validate_fastpath_config(payload)
        if not ok_valid:
            log_akai_message("OnboardingManager", "WARNING", f"FastPath config omitido: {errs}", repo_root=resolved)
            return False
        try:
            _write_json_atomic(fp_path, payload, indent=2)
            return True
        except Exception as exc:
            log_technical_error("OnboardingManager", "ENV_WRITE_ERROR", f"FastPath save: {exc}", repo_root=resolved)
            return False


def complete_onboarding(
    payload: Optional[Dict[str, Any]] = None,
    repo_root: Optional[str] = None,
    require_agy_auth: bool = True,
) -> Dict[str, Any]:
    """Aplica configuración final del asistente y sella `onboarding_completed = True`."""
    resolved = resolve_repo_root(repo_root)
    data = payload if isinstance(payload, dict) else {}

    preset = normalize_preset(data.get("preset") or get_active_preset(resolved))
    if require_agy_auth:
        agy_bin = _resolve_agy_bin()
        if not agy_bin:
            return {"ok": False, "onboarding_completed": False, "preset": preset, "error": build_error_card("AGY_NOT_FOUND")}
        auth_ok, auth_err = _check_agy_auth_status(agy_bin, resolved)
        if not auth_ok:
            return {
                "ok": False,
                "onboarding_completed": False,
                "preset": preset,
                "error": auth_err or build_error_card("GOOGLE_AUTH_REQUIRED"),
            }

    custom_models = data.get("custom_models") if preset == "custom" else None
    preset_res = apply_consumption_preset(
        preset, repo_root=resolved, persist_config=True, custom_models=custom_models
    )
    if not preset_res.get("ok"):
        err_card = (
            {
                "code": "MODEL_VALIDATION_ERROR",
                "title": "Selección de modelos inválida",
                "cause": preset_res.get("error") or "Revisa la combinación Base / Avanzado.",
                "steps": [
                    "Asegúrate de elegir modelos disponibles en el catálogo actual.",
                    "El modelo Avanzado debe ser igual o superior al modelo Base.",
                ],
                "actions": ["retry"],
                "orb_text": "Revisa los modelos",
            }
            if preset_res.get("validation")
            else build_error_card("ENV_WRITE_ERROR", preset_res.get("error"))
        )
        return {"ok": False, "onboarding_completed": False, "preset": preset, "error": err_card}

    raw_groq = data.get("groq_key")
    if isinstance(raw_groq, str) and raw_groq.strip():
        groq_res = validate_and_save_groq_key(raw_groq, repo_root=resolved)
        if not groq_res.get("ok"):
            return {"ok": False, "onboarding_completed": False, "preset": preset, "error": groq_res.get("error")}

    save_user_name_to_ltm(data.get("user_name"), repo_root=resolved)
    save_fastpath_preferences(enabled_modules=data.get("enabled_modules"), selected_apps=data.get("selected_apps"), repo_root=resolved)
    sealed = mark_onboarding_completed(repo_root=resolved)
    return {
        "ok": sealed,
        "onboarding_completed": sealed,
        "preset": preset,
        "custom_models": preset_res.get("custom_models"),
        "labels": preset_res.get("labels"),
        "error": None if sealed else build_error_card("ENV_WRITE_ERROR"),
    }


def defer_onboarding(repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Omite explícitamente el asistente: asegura preset 'efficient' si faltaba y sella `True`."""
    resolved = resolve_repo_root(repo_root)
    cfg = load_config(repo_root=resolved)
    raw_preset = str(cfg.get("consumption_preset") or "").strip().lower()
    if raw_preset in ALLOWED_PRESETS:
        chosen_preset = raw_preset
    else:
        chosen_preset = DEFAULT_PRESET
        update_config_atomic({"consumption_preset": chosen_preset}, repo_root=resolved)
    ensure_brain_artifacts_for_preset(repo_root=resolved, preset=chosen_preset)
    sealed = mark_onboarding_completed(repo_root=resolved)
    return {"ok": sealed, "onboarding_completed": sealed, "preset": chosen_preset}
