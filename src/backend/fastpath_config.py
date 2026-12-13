"""
Gestor de Configuración Modular Externa para Fast-Path Router (Spec 032).

Módulo puro (0 imports de UI/PyWebView/Mutex Win32) que provee:
- Validación estricta de esquema (`validate_fastpath_config`, `validate_routine_steps`, `validate_trigger_phrase`).
- Recarga en caliente thread-safe por `(st_mtime_ns, st_size)` (< 5 ms CPU, ~0.1 ms sin cambios).
- Retención de la última configuración válida en RAM ante JSON corrupto o inválido en caliente.
- Fallback seguro en memoria al blueprint neutro si `fast_path_config.json` no existe.
- Escritura atómica (`.tmp` + `os.replace` + `.bak`) y conmutación modular (`toggle_module`).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime
import json
import logging
import os
import re
import shutil
import threading
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple
import unicodedata
from urllib.parse import urlparse


_DEFAULT_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_LOG_LOCK = threading.Lock()
_CONFIG_LOGGER = logging.getLogger("FastPathConfig")
_CONFIG_LOGGER.setLevel(logging.INFO)
_CONFIG_LOGGER.propagate = False


FASTPATH_MODULES: Tuple[str, ...] = (
    "apps",
    "datetime",
    "weather",
    "telemetry",
    "lighting",
    "routines",
)
ALLOWED_STEP_TYPES: Tuple[str, ...] = ("app", "file", "url", "scene", "wait")
ALLOWED_LAUNCH_TYPES: Tuple[str, ...] = ("path", "uwp", "start_menu", "uri")
MAX_ROUTINE_STEPS: int = 8
MIN_TRIGGER_LENGTH: int = 4
MIN_WAIT_MS: int = 100
MAX_WAIT_MS: int = 3000

GENERIC_TRIGGER_BLACKLIST: FrozenSet[str] = frozenset({
    "abre", "abrir", "abreme",
    "pon", "poner", "ponme",
    "inicia", "iniciar",
    "lanza", "lanzar",
    "ejecuta", "ejecutar",
    "enciende", "encender", "enciendeme",
    "prende", "prender",
    "apaga", "apagar", "apagame",
    "activa", "activar", "activame",
    "cambia", "cambiar",
    "trabajo", "trabajar",
    "ver", "haz", "hacer", "dime", "busca", "buscar",
    "modo", "luz", "luces", "rutina", "programa", "aplicacion", "archivo",
    "akai", "oye", "oye akai", "hola", "gracias", "muchas gracias",
    "por favor", "porfa", "algo", "cosa", "todo", "nada",
    "el", "la", "los", "las", "un", "una", "unos", "unas",
    "mi", "tu", "su", "de", "del", "en", "a", "al", "para", "con", "por",
})


def normalize_config_text(text: str) -> str:
    """Normaliza texto con Unicode NFKD, sin tildes, minúsculas forzadas y sin puntuación."""
    if not text or not isinstance(text, str):
        return ""
    cleaned = text.strip().lower()
    norm = unicodedata.normalize("NFKD", cleaned).encode("ASCII", "ignore").decode("utf-8")
    return " ".join(re.sub(r"[^\w\s]", "", norm).split())


def _has_control_chars(value: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in value)


def is_safe_cache_filename(filename: Optional[str]) -> bool:
    """Valida que el nombre de archivo de caché sea relativo simple sin path traversal."""
    if not filename or not isinstance(filename, str):
        return False
    stripped = filename.strip()
    if not stripped or stripped != filename:
        return False
    if "/" in stripped or "\\" in stripped or ".." in stripped:
        return False
    if _has_control_chars(stripped):
        return False
    if stripped in {".", ".."}:
        return False
    return stripped.lower().endswith(".mp3") and len(stripped) <= 128


def validate_trigger_phrase(raw_trigger: Any) -> Tuple[bool, str, str]:
    """Valida un trigger o alias contra longitud mínima (>= 4) y lista negra genérica."""
    if not isinstance(raw_trigger, str):
        return False, "", "El disparador debe ser texto."
    norm = normalize_config_text(raw_trigger)
    if len(norm) < MIN_TRIGGER_LENGTH:
        return (
            False,
            norm,
            f"El disparador '{raw_trigger}' es demasiado corto (mínimo {MIN_TRIGGER_LENGTH} caracteres).",
        )
    if norm in GENERIC_TRIGGER_BLACKLIST:
        return (
            False,
            norm,
            f"El disparador '{raw_trigger}' es demasiado genérico y está reservado.",
        )
    return True, norm, ""


def validate_routine_steps(steps: Any) -> Tuple[bool, List[str]]:
    """Valida la lista de pasos declarativos de una rutina contra la lista blanca cerrada."""
    errors: List[str] = []
    if not isinstance(steps, list) or len(steps) == 0:
        return False, ["'steps' debe ser una lista no vacía."]
    if len(steps) > MAX_ROUTINE_STEPS:
        return False, [f"La rutina excede el máximo de {MAX_ROUTINE_STEPS} pasos ({len(steps)})."]

    for idx, step in enumerate(steps):
        if not isinstance(step, dict):
            errors.append(f"Paso #{idx + 1} debe ser un objeto JSON.")
            continue
        step_type = step.get("type")
        if not isinstance(step_type, str) or step_type not in ALLOWED_STEP_TYPES:
            errors.append(f"Paso #{idx + 1}: tipo '{step_type}' fuera de lista blanca {ALLOWED_STEP_TYPES}.")
            continue

        if step_type in ("app", "file"):
            target = step.get("target")
            if not isinstance(target, str) or not target.strip():
                errors.append(f"Paso #{idx + 1} ({step_type}): 'target' debe ser texto no vacío.")
            elif len(target) > 512 or _has_control_chars(target):
                errors.append(f"Paso #{idx + 1} ({step_type}): 'target' excede longitud o contiene caracteres de control.")
        elif step_type == "url":
            target = step.get("target")
            if not isinstance(target, str) or not target.strip():
                errors.append(f"Paso #{idx + 1} (url): 'target' debe ser texto no vacío.")
            elif len(target) > 1024 or _has_control_chars(target):
                errors.append(f"Paso #{idx + 1} (url): URL demasiado larga o con caracteres de control.")
            else:
                parsed = urlparse(target.strip())
                if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc.strip():
                    errors.append(f"Paso #{idx + 1} (url): esquema inválido '{parsed.scheme}'; solo http:// o https://.")
        elif step_type == "scene":
            target = step.get("target")
            if not isinstance(target, str) or not target.strip():
                errors.append(f"Paso #{idx + 1} (scene): 'target' debe ser texto no vacío.")
            elif len(target) > 128 or _has_control_chars(target):
                errors.append(f"Paso #{idx + 1} (scene): 'target' excede 128 caracteres o contiene caracteres de control.")
        elif step_type == "wait":
            ms = step.get("ms")
            if isinstance(ms, bool) or not isinstance(ms, int):
                errors.append(f"Paso #{idx + 1} (wait): 'ms' debe ser entero.")
            elif ms < MIN_WAIT_MS or ms > MAX_WAIT_MS:
                errors.append(f"Paso #{idx + 1} (wait): 'ms' ({ms}) fuera de rango [{MIN_WAIT_MS}, {MAX_WAIT_MS}].")

    return len(errors) == 0, errors


def validate_fastpath_config(payload: Any) -> Tuple[bool, List[str]]:
    """Valida completamente el esquema JSON v1 de `fast_path_config.json`."""
    errors: List[str] = []
    if not isinstance(payload, dict):
        return False, ["La raíz del archivo debe ser un objeto JSON."]

    version = payload.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        errors.append("'version' debe ser un entero >= 1.")

    enabled_modules = payload.get("enabled_modules")
    if not isinstance(enabled_modules, dict):
        errors.append("'enabled_modules' debe ser un diccionario.")
    else:
        for mod in FASTPATH_MODULES:
            if mod not in enabled_modules:
                errors.append(f"Falta módulo obligatorio en 'enabled_modules': '{mod}'.")
            elif not isinstance(enabled_modules[mod], bool):
                errors.append(f"'enabled_modules.{mod}' debe ser booleano estricto.")

    apps = payload.get("apps")
    if not isinstance(apps, dict):
        errors.append("'apps' debe ser un diccionario.")
    else:
        for dict_key in ("homophones", "display_names", "voice_phrases", "native_system_apps", "custom_apps"):
            section = apps.get(dict_key)
            if not isinstance(section, dict):
                errors.append(f"'apps.{dict_key}' debe ser un diccionario.")
                continue
            if dict_key != "custom_apps":
                for k, v in section.items():
                    if not isinstance(k, str) or not isinstance(v, str):
                        errors.append(f"'apps.{dict_key}' debe mapear strings a strings (clave '{k}').")
            else:
                for app_name, app_def in section.items():
                    if not isinstance(app_name, str) or not app_name.strip():
                        errors.append("Nombre inválido en 'apps.custom_apps'.")
                        continue
                    if not isinstance(app_def, dict):
                        errors.append(f"'apps.custom_apps.{app_name}' debe ser un diccionario.")
                        continue
                    target = app_def.get("target")
                    if not isinstance(target, str) or not target.strip():
                        errors.append(f"'apps.custom_apps.{app_name}.target' debe ser texto no vacío.")
                    launch_type = app_def.get("launch_type")
                    if launch_type not in ALLOWED_LAUNCH_TYPES:
                        errors.append(
                            f"'apps.custom_apps.{app_name}.launch_type' inválido ('{launch_type}'); "
                            f"permitidos: {ALLOWED_LAUNCH_TYPES}."
                        )
                    voice_phrase = app_def.get("voice_phrase", "")
                    if not isinstance(voice_phrase, str):
                        errors.append(f"'apps.custom_apps.{app_name}.voice_phrase' debe ser texto.")
                    cached_audio = app_def.get("cached_audio")
                    if cached_audio is not None and not is_safe_cache_filename(cached_audio):
                        errors.append(f"'apps.custom_apps.{app_name}.cached_audio' inválido: '{cached_audio}'.")

    lighting = payload.get("lighting")
    if not isinstance(lighting, dict):
        errors.append("'lighting' debe ser un diccionario.")
    else:
        device_aliases = lighting.get("device_aliases")
        if not isinstance(device_aliases, dict):
            errors.append("'lighting.device_aliases' debe ser un diccionario.")
        else:
            for dev_key, aliases in device_aliases.items():
                if not isinstance(dev_key, str) or not isinstance(aliases, list) or not all(
                    isinstance(a, str) for a in aliases
                ):
                    errors.append(f"'lighting.device_aliases.{dev_key}' debe ser lista de strings.")

        scene_phrases = lighting.get("scene_voice_phrases")
        if not isinstance(scene_phrases, dict):
            errors.append("'lighting.scene_voice_phrases' debe ser un diccionario.")
        else:
            for s_key, phrase in scene_phrases.items():
                if not isinstance(s_key, str) or not isinstance(phrase, str):
                    errors.append(f"'lighting.scene_voice_phrases.{s_key}' debe ser string.")

        device_phrases = lighting.get("device_phrases")
        if device_phrases is not None:
            if not isinstance(device_phrases, dict):
                errors.append("'lighting.device_phrases' debe ser un diccionario.")
            else:
                for dev_key, p_val in device_phrases.items():
                    if not isinstance(dev_key, str) or not dev_key.strip():
                        errors.append("Clave inválida en 'lighting.device_phrases'.")
                        continue
                    if isinstance(p_val, str):
                        continue
                    if not isinstance(p_val, dict):
                        errors.append(f"'lighting.device_phrases.{dev_key}' debe ser string o diccionario.")
                        continue
                    for p_field in ("display_phrase", "prep", "on", "off", "missing"):
                        if p_field in p_val and not isinstance(p_val[p_field], str):
                            errors.append(f"'lighting.device_phrases.{dev_key}.{p_field}' debe ser string.")

    routines = payload.get("routines")
    if not isinstance(routines, dict):
        errors.append("'routines' debe ser un diccionario.")
    else:
        for r_id, r_def in routines.items():
            if not isinstance(r_id, str) or not r_id.strip():
                errors.append("ID de rutina inválido en 'routines'.")
                continue
            if not isinstance(r_def, dict):
                errors.append(f"'routines.{r_id}' debe ser un diccionario.")
                continue
            r_name = r_def.get("name")
            if not isinstance(r_name, str) or not r_name.strip():
                errors.append(f"'routines.{r_id}.name' debe ser texto no vacío.")
            r_enabled = r_def.get("enabled")
            if not isinstance(r_enabled, bool):
                errors.append(f"'routines.{r_id}.enabled' debe ser booleano estricto.")
            r_voice = r_def.get("voice_phrase", "")
            if not isinstance(r_voice, str):
                errors.append(f"'routines.{r_id}.voice_phrase' debe ser texto.")
            r_cached = r_def.get("cached_audio")
            if r_cached is not None and not is_safe_cache_filename(r_cached):
                errors.append(f"'routines.{r_id}.cached_audio' inválido: '{r_cached}'.")

            triggers = r_def.get("triggers")
            if not isinstance(triggers, list) or len(triggers) == 0:
                errors.append(f"'routines.{r_id}.triggers' debe ser una lista no vacía.")
            else:
                for trig in triggers:
                    ok_t, _, err_t = validate_trigger_phrase(trig)
                    if not ok_t:
                        errors.append(f"'routines.{r_id}': {err_t}")

            ok_steps, step_errors = validate_routine_steps(r_def.get("steps"))
            if not ok_steps:
                for se in step_errors:
                    errors.append(f"'routines.{r_id}': {se}")

    return len(errors) == 0, errors


def _default_empty_config() -> Dict[str, Any]:
    return {
        "version": 1,
        "enabled_modules": {mod: True for mod in FASTPATH_MODULES},
        "apps": {
            "homophones": {},
            "display_names": {},
            "voice_phrases": {},
            "native_system_apps": {},
            "custom_apps": {},
        },
        "lighting": {
            "device_aliases": {},
            "device_phrases": {},
            "scene_voice_phrases": {},
        },
        "routines": {},
    }


def _log_config_message(repo_root: str, level: str, message: str) -> None:
    resolved = os.path.abspath(repo_root) if repo_root else _DEFAULT_REPO_ROOT
    if resolved == _DEFAULT_REPO_ROOT:
        try:
            if not _CONFIG_LOGGER.handlers:
                with _LOG_LOCK:
                    if not _CONFIG_LOGGER.handlers:
                        logs_dir = os.path.join(_DEFAULT_REPO_ROOT, "logs")
                        os.makedirs(logs_dir, exist_ok=True)
                        handler = logging.FileHandler(os.path.join(logs_dir, "akai.log"), encoding="utf-8")
                        handler.setFormatter(logging.Formatter("[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s"))
                        _CONFIG_LOGGER.addHandler(handler)
            if level == "ERROR":
                _CONFIG_LOGGER.error(message)
            elif level == "WARNING":
                _CONFIG_LOGGER.warning(message)
            else:
                _CONFIG_LOGGER.info(message)
        except Exception:
            pass
        return

    try:
        logs_dir = os.path.join(resolved, "logs")
        os.makedirs(logs_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S,%f")[:-3]
        with _LOG_LOCK:
            with open(os.path.join(logs_dir, "akai.log"), "a", encoding="utf-8") as f:
                f.write(f"[{ts}] [FastPathConfig] [{level}] {message}\n")
    except Exception:
        pass


@dataclass(frozen=True)
class FastPathCompiledConfig:
    raw_config: Dict[str, Any]
    version: int
    enabled_modules: Dict[str, bool]
    homophones: Dict[str, str]
    display_names: Dict[str, str]
    voice_phrases: Dict[str, str]
    native_system_apps: Dict[str, str]
    custom_apps: Dict[str, Dict[str, Any]]
    device_aliases: Dict[str, List[str]]
    scene_voice_phrases: Dict[str, str]
    routines: Dict[str, Dict[str, Any]]
    routine_trigger_map: Dict[str, str] = field(default_factory=dict)
    device_phrases: Dict[str, Dict[str, str]] = field(default_factory=dict)


def compile_fastpath_config(payload: Dict[str, Any]) -> FastPathCompiledConfig:
    """Compila el diccionario validado en estructuras rápidas de búsqueda en RAM."""
    raw_copy = copy.deepcopy(payload)
    enabled_modules = {
        mod: bool(raw_copy.get("enabled_modules", {}).get(mod, True))
        for mod in FASTPATH_MODULES
    }

    apps_sec = raw_copy.get("apps", {})
    homophones: Dict[str, str] = {}
    for k, v in apps_sec.get("homophones", {}).items():
        norm_k = normalize_config_text(k)
        if norm_k:
            homophones[norm_k] = v

    display_names = dict(apps_sec.get("display_names", {}))
    voice_phrases = dict(apps_sec.get("voice_phrases", {}))
    native_system_apps = dict(apps_sec.get("native_system_apps", {}))
    custom_apps = copy.deepcopy(apps_sec.get("custom_apps", {}))

    # Asegurar que custom_apps tenga voz en tabla combinada si no se duplicó en voice_phrases
    for app_name, app_def in custom_apps.items():
        vp = str(app_def.get("voice_phrase", "") or "").strip()
        if vp and app_name not in voice_phrases:
            voice_phrases[app_name] = vp

    lighting_sec = raw_copy.get("lighting", {})
    device_aliases: Dict[str, List[str]] = {}
    for dev_key, aliases in lighting_sec.get("device_aliases", {}).items():
        norm_aliases: List[str] = []
        seen = set()
        for a in aliases:
            na = normalize_config_text(a)
            if na and na not in seen:
                seen.add(na)
                norm_aliases.append(na)
        device_aliases[dev_key] = norm_aliases

    scene_voice_phrases = dict(lighting_sec.get("scene_voice_phrases", {}))

    device_phrases: Dict[str, Dict[str, str]] = {}
    raw_dev_phrases = lighting_sec.get("device_phrases") or {}
    if isinstance(raw_dev_phrases, dict):
        for dev_key, p_val in raw_dev_phrases.items():
            if isinstance(p_val, str):
                cleaned = p_val.strip()
                if cleaned:
                    device_phrases[dev_key] = {"prep": cleaned}
            elif isinstance(p_val, dict):
                entry: Dict[str, str] = {}
                prep = str(p_val.get("prep") or p_val.get("display_phrase") or "").strip()
                if prep:
                    entry["prep"] = prep
                for k_field in ("on", "off", "missing"):
                    val_str = str(p_val.get(k_field) or "").strip()
                    if val_str:
                        entry[k_field] = val_str
                if entry:
                    device_phrases[dev_key] = entry

    routines = copy.deepcopy(raw_copy.get("routines", {}))
    routine_trigger_map: Dict[str, str] = {}
    for r_id, r_def in routines.items():
        if not r_def.get("enabled", True):
            continue
        for trig in r_def.get("triggers", []):
            nt = normalize_config_text(trig)
            if nt and nt not in routine_trigger_map:
                routine_trigger_map[nt] = r_id

    return FastPathCompiledConfig(
        raw_config=raw_copy,
        version=int(raw_copy.get("version", 1)),
        enabled_modules=enabled_modules,
        homophones=homophones,
        display_names=display_names,
        voice_phrases=voice_phrases,
        native_system_apps=native_system_apps,
        custom_apps=custom_apps,
        device_aliases=device_aliases,
        scene_voice_phrases=scene_voice_phrases,
        routines=routines,
        routine_trigger_map=routine_trigger_map,
        device_phrases=device_phrases,
    )


class FastPathConfigManager:
    """Administra la lectura, recarga por mtime/tamaño, validación y persistencia atómica de Fast-Path."""

    def __init__(self, repo_root: Optional[str] = None, config_path: Optional[str] = None):
        self.repo_root = os.path.abspath(repo_root) if repo_root else _DEFAULT_REPO_ROOT
        if config_path:
            self.config_path = os.path.abspath(config_path)
        else:
            self.config_path = os.path.join(self.repo_root, "src", "akai_brain", "fast_path_config.json")

        self._lock = threading.RLock()
        self._last_sig: Optional[Tuple[int, int]] = None
        self._failed_sig: Optional[Tuple[int, int]] = None
        self._compiled: Optional[FastPathCompiledConfig] = None
        self._using_blueprint_fallback: bool = False
        self._load_initial()

    def _resolve_blueprint_path(self) -> Optional[str]:
        candidates = [
            os.path.join(self.repo_root, "blueprints", "fast_path_config.blueprint.json"),
            os.path.join(_DEFAULT_REPO_ROOT, "blueprints", "fast_path_config.blueprint.json"),
        ]
        for cand in candidates:
            if os.path.isfile(cand):
                return cand
        return None

    def _load_blueprint_fallback_payload(self) -> Dict[str, Any]:
        bp_path = self._resolve_blueprint_path()
        if bp_path:
            try:
                with open(bp_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                ok, _ = validate_fastpath_config(data)
                if ok:
                    return data
            except Exception as exc:
                _log_config_message(self.repo_root, "WARNING", f"No se pudo cargar blueprint fallback: {exc}")
        return _default_empty_config()

    def _load_initial(self) -> None:
        with self._lock:
            if os.path.isfile(self.config_path):
                if self.reload_if_changed():
                    return
            # Fallback seguro en memoria sin escribir en disco
            self._compiled = compile_fastpath_config(self._load_blueprint_fallback_payload())
            self._using_blueprint_fallback = True
            self._last_sig = None

    def reload_if_changed(self) -> bool:
        """
        Verifica `(st_mtime_ns, st_size)` en disco bajo lock (~0.1 ms sin cambios).
        Retorna `True` solo si la configuración activa cambió y se recargó con éxito.
        """
        with self._lock:
            if not os.path.isfile(self.config_path):
                if not self._using_blueprint_fallback or self._compiled is None:
                    self._compiled = compile_fastpath_config(self._load_blueprint_fallback_payload())
                    self._using_blueprint_fallback = True
                    was_disk = self._last_sig is not None
                    self._last_sig = None
                    self._failed_sig = None
                    return was_disk
                return False

            try:
                st = os.stat(self.config_path)
            except OSError as exc:
                _log_config_message(self.repo_root, "WARNING", f"No se pudo inspeccionar {self.config_path}: {exc}")
                return False

            sig = (st.st_mtime_ns, st.st_size)
            if sig == self._last_sig and self._compiled is not None:
                return False
            if sig == self._failed_sig and self._compiled is not None:
                return False

            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    payload = json.load(f)
            except Exception as exc:
                self._failed_sig = sig
                _log_config_message(
                    self.repo_root,
                    "ERROR",
                    f"JSON corrupto en '{self.config_path}'; reteniendo última configuración válida en RAM: {exc}",
                )
                return False

            ok, errors = validate_fastpath_config(payload)
            if not ok:
                self._failed_sig = sig
                _log_config_message(
                    self.repo_root,
                    "ERROR",
                    f"Esquema inválido en '{self.config_path}'; reteniendo última configuración válida en RAM: {'; '.join(errors[:3])}",
                )
                return False

            self._compiled = compile_fastpath_config(payload)
            self._last_sig = sig
            self._failed_sig = None
            self._using_blueprint_fallback = False
            return True

    def get_snapshot(self) -> FastPathCompiledConfig:
        """Retorna la instantánea compilada vigente en RAM."""
        with self._lock:
            if self._compiled is None:
                self._load_initial()
            assert self._compiled is not None
            return self._compiled

    def get_ui_summary(self) -> Dict[str, Any]:
        """Retorna resumen listo para IPC/UI de módulos activos y rutinas registradas."""
        with self._lock:
            self.reload_if_changed()
            snap = self.get_snapshot()
            active_names: List[str] = []
            for r_id, r_def in snap.routines.items():
                if r_def.get("enabled", True):
                    active_names.append(str(r_def.get("name") or r_id))
            return {
                "enabled_modules": dict(snap.enabled_modules),
                "routines_total": len(snap.routines),
                "routines_active": len(active_names),
                "routine_names": active_names,
                "custom_apps_count": len(snap.custom_apps),
            }

    def save_config_atomic(self, payload: Dict[str, Any], create_backup: bool = True) -> None:
        """Valida esquema y persiste atómicamente (`.tmp` + `os.replace` + `.bak`) bajo lock."""
        ok, errors = validate_fastpath_config(payload)
        if not ok:
            raise ValueError("; ".join(errors))

        with self._lock:
            parent_dir = os.path.dirname(os.path.abspath(self.config_path))
            if parent_dir and not os.path.isdir(parent_dir):
                os.makedirs(parent_dir, exist_ok=True)

            if create_backup and os.path.isfile(self.config_path):
                bak_path = f"{self.config_path}.bak"
                try:
                    shutil.copy2(self.config_path, bak_path)
                except OSError as exc:
                    _log_config_message(self.repo_root, "WARNING", f"No se pudo crear respaldo '{bak_path}': {exc}")

            serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
            tmp_path = f"{self.config_path}.{os.getpid()}.{threading.get_ident()}.tmp"
            replaced = False
            try:
                with open(tmp_path, "w", encoding="utf-8") as f:
                    f.write(serialized)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp_path, self.config_path)
                replaced = True
            finally:
                if not replaced and os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass

            self._compiled = compile_fastpath_config(payload)
            self._using_blueprint_fallback = False
            self._failed_sig = None
            try:
                st = os.stat(self.config_path)
                self._last_sig = (st.st_mtime_ns, st.st_size)
            except OSError:
                self._last_sig = None

    def toggle_module(self, module_name: str, enabled: bool) -> Dict[str, Any]:
        """Conmuta un módulo en `enabled_modules`, persiste atómicamente y retorna `get_ui_summary()`."""
        if not isinstance(module_name, str) or module_name not in FASTPATH_MODULES:
            raise ValueError(f"Módulo Fast-Path desconocido: '{module_name}'")
        clean_enabled = bool(enabled)

        with self._lock:
            self.reload_if_changed()
            current_payload = copy.deepcopy(self.get_snapshot().raw_config)
            if "enabled_modules" not in current_payload or not isinstance(current_payload["enabled_modules"], dict):
                current_payload["enabled_modules"] = {m: True for m in FASTPATH_MODULES}
            current_payload["enabled_modules"][module_name] = clean_enabled
            self.save_config_atomic(current_payload, create_backup=True)
            return self.get_ui_summary()

    def get_routines_catalog(
        self,
        known_scenes: Optional[Set[str]] = None,
        audio_cache_dir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Retorna el catálogo completo de rutinas con estado y diagnóstico de salud de pasos."""
        with self._lock:
            self.reload_if_changed()
            snap = self.get_snapshot()

            items: List[Dict[str, Any]] = []
            active_count = 0
            warnings_count = 0

            for r_id, r_def in snap.routines.items():
                is_enabled = bool(r_def.get("enabled", True))
                if is_enabled:
                    active_count += 1

                cached_audio = r_def.get("cached_audio")
                has_cached_audio = False
                if (
                    isinstance(cached_audio, str)
                    and cached_audio.strip()
                    and audio_cache_dir
                    and os.path.basename(cached_audio) == cached_audio
                    and not os.path.isabs(cached_audio)
                ):
                    mp3_path = os.path.join(audio_cache_dir, cached_audio)
                    try:
                        has_cached_audio = os.path.isfile(mp3_path) and os.path.getsize(mp3_path) > 100
                    except OSError:
                        has_cached_audio = False

                enriched_steps: List[Dict[str, Any]] = []
                routine_issues: List[str] = []
                raw_steps = r_def.get("steps") or []
                for idx, step in enumerate(raw_steps, 1):
                    if not isinstance(step, dict):
                        continue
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
                    elif s_type != "app":
                        step_entry["status"] = "warning"
                        step_entry["issue"] = f"Tipo de paso desconocido: {s_type or '?'}"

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

    def toggle_routine(self, routine_id: str, enabled: bool) -> Dict[str, Any]:
        """Habilita o pausa una rutina individual, persiste atómicamente y retorna `get_ui_summary()`."""
        clean_id = str(routine_id or "").strip()
        if not clean_id:
            raise KeyError("El identificador de rutina no puede estar vacío")
        clean_enabled = bool(enabled)

        with self._lock:
            self.reload_if_changed()
            current_payload = copy.deepcopy(self.get_snapshot().raw_config)
            routines = current_payload.get("routines")
            if not isinstance(routines, dict) or clean_id not in routines:
                raise KeyError(f"Rutina desconocida: '{clean_id}'")
            routines[clean_id]["enabled"] = clean_enabled
            self.save_config_atomic(current_payload, create_backup=True)
            return self.get_ui_summary()

    def set_all_routines_enabled(self, enabled: bool) -> Dict[str, Any]:
        """Habilita o pausa todas las rutinas registradas en una escritura atómica única."""
        clean_enabled = bool(enabled)
        with self._lock:
            self.reload_if_changed()
            current_payload = copy.deepcopy(self.get_snapshot().raw_config)
            routines = current_payload.get("routines")
            if isinstance(routines, dict) and routines:
                for r_def in routines.values():
                    if isinstance(r_def, dict):
                        r_def["enabled"] = clean_enabled
                self.save_config_atomic(current_payload, create_backup=True)
            return self.get_ui_summary()
