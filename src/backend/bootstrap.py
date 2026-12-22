"""
Sistema de Auto-Bootstrap por Blueprints y Migración No Destructiva (Spec 020).

Ejecuta el Sondeo Pre-Bootstrap, la materialización atómica de archivos dinámicos
desde `blueprints/`, la migración no destructiva de claves faltantes, la recuperación
silenciosa ante archivos JSON corruptos (`.corrupt.bak`) y el chequeo no intrusivo de `.env`
en menos de 20 ms antes de instanciar los servicios del backend.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import copy
from dataclasses import dataclass
from datetime import datetime
import json
import logging
import os
import shutil
import threading
import time
from typing import Any, Dict, List, Optional, Tuple


_DEFAULT_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_CONFIG_LOCK = threading.Lock()
_LOG_LOCK = threading.Lock()
_BP_CACHE_LOCK = threading.Lock()
_BP_CACHE: Dict[str, Tuple[Tuple[int, int], str]] = {}

_BOOTSTRAP_LOGGER = logging.getLogger("Bootstrap")
_BOOTSTRAP_LOGGER.setLevel(logging.INFO)
_BOOTSTRAP_LOGGER.propagate = False


@dataclass(frozen=True)
class BlueprintEntry:
    key: str
    blueprint_rel: str
    target_rel: str
    is_state_indicator: bool = False
    required_dict_keys: Tuple[str, ...] = ()
    required_list_keys: Tuple[str, ...] = ()


@dataclass(frozen=True)
class BootstrapResult:
    is_first_run: bool
    created_files: List[str]
    migrated_files: List[str]
    recovered_files: List[str]
    elapsed_ms: float
    onboarding_completed: bool
    indicator_count_before: int


BLUEPRINT_MANIFEST: Tuple[BlueprintEntry, ...] = (
    BlueprintEntry(
        key="config",
        blueprint_rel="blueprints/config.blueprint.json",
        target_rel="config.json",
        is_state_indicator=True,
    ),
    BlueprintEntry(
        key="last_session_context",
        blueprint_rel="blueprints/last_session_context.blueprint.json",
        target_rel="src/akai_brain/last_session_context.json",
        is_state_indicator=True,
        required_list_keys=("session_turns",),
    ),
    BlueprintEntry(
        key="long_term_memory",
        blueprint_rel="blueprints/long_term_memory.blueprint.json",
        target_rel="src/akai_brain/long_term_memory.json",
        is_state_indicator=True,
        required_list_keys=("contexto_general", "reglas", "contexto_usuario"),
    ),
    BlueprintEntry(
        key="lighting_devices",
        blueprint_rel="blueprints/lighting_devices.blueprint.json",
        target_rel="src/akai_brain/lighting_devices.json",
        is_state_indicator=False,
        required_dict_keys=("devices",),
    ),
    BlueprintEntry(
        key="lighting_scenes",
        blueprint_rel="blueprints/lighting_scenes.blueprint.json",
        target_rel="src/akai_brain/lighting_scenes.json",
        is_state_indicator=False,
        required_dict_keys=("scenes",),
    ),
    BlueprintEntry(
        key="fast_path_config",
        blueprint_rel="blueprints/fast_path_config.blueprint.json",
        target_rel="src/akai_brain/fast_path_config.json",
        is_state_indicator=False,
        required_dict_keys=("enabled_modules", "apps", "lighting", "routines"),
    ),
)

_MANIFEST_BY_KEY: Dict[str, BlueprintEntry] = {entry.key: entry for entry in BLUEPRINT_MANIFEST}


def resolve_repo_root(repo_root: Optional[str] = None) -> str:
    """Resuelve la ruta absoluta de la raíz del repositorio."""
    if repo_root:
        return os.path.abspath(repo_root)
    return _DEFAULT_REPO_ROOT


def _ensure_default_logger_handler() -> None:
    """Configura el FileHandler sobre `<repo_root>/logs/akai.log` solo para el repo principal."""
    if _BOOTSTRAP_LOGGER.handlers:
        return
    with _LOG_LOCK:
        if _BOOTSTRAP_LOGGER.handlers:
            return
        logs_dir = os.path.join(_DEFAULT_REPO_ROOT, "logs")
        os.makedirs(logs_dir, exist_ok=True)
        log_path = os.path.join(logs_dir, "akai.log")
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s"))
        _BOOTSTRAP_LOGGER.addHandler(handler)


def _log_repo_message(repo_root: str, level: str, message: str) -> None:
    """
    Registra mensajes de Bootstrap respetando aislamiento en `repo_root` temporal
    sin mantener FileHandlers abiertos sobre directorios temporales de prueba.
    """
    resolved_root = resolve_repo_root(repo_root)
    if resolved_root == _DEFAULT_REPO_ROOT:
        try:
            _ensure_default_logger_handler()
            if level == "ERROR":
                _BOOTSTRAP_LOGGER.error(message)
            elif level == "WARNING":
                _BOOTSTRAP_LOGGER.warning(message)
            else:
                _BOOTSTRAP_LOGGER.info(message)
        except Exception:
            pass
        return

    try:
        logs_dir = os.path.join(resolved_root, "logs")
        os.makedirs(logs_dir, exist_ok=True)
        log_path = os.path.join(logs_dir, "akai.log")
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S,%f")[:-3]
        line = f"[{ts}] [Bootstrap] [{level}] {message}\n"
        with _LOG_LOCK:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(line)
    except Exception:
        pass


def _load_blueprint_raw_and_dict(
    key: str,
    repo_root: Optional[str] = None,
    need_dict: bool = True,
) -> Tuple[str, Optional[Dict[str, Any]]]:
    """
    Carga y valida el blueprint indicado aprovechando la caché en RAM.
    Si `need_dict` es `False` y el blueprint ya está cacheado/validado, retorna `(raw_text, None)`
    evitando deserializaciones redundantes.
    """
    entry = _MANIFEST_BY_KEY.get(key)
    if entry is None:
        raise KeyError(f"Blueprint desconocido: '{key}'")
    resolved_root = resolve_repo_root(repo_root)
    bp_path = os.path.join(resolved_root, *entry.blueprint_rel.split("/"))
    if resolved_root != _DEFAULT_REPO_ROOT and not os.path.exists(bp_path):
        fallback_bp = os.path.join(_DEFAULT_REPO_ROOT, *entry.blueprint_rel.split("/"))
        if os.path.exists(fallback_bp):
            bp_path = fallback_bp

    st = os.stat(bp_path)
    sig = (st.st_mtime_ns, st.st_size)
    with _BP_CACHE_LOCK:
        cached = _BP_CACHE.get(bp_path)
        if cached is not None and cached[0] == sig:
            raw_cached = cached[1]
            return raw_cached, (json.loads(raw_cached) if need_dict else None)

    with open(bp_path, "r", encoding="utf-8") as f:
        raw_text = f.read()
    data = json.loads(raw_text)
    if not isinstance(data, dict):
        raise ValueError(f"Blueprint '{entry.blueprint_rel}' debe tener un objeto JSON raíz.")

    with _BP_CACHE_LOCK:
        _BP_CACHE[bp_path] = (sig, raw_text)
    return raw_text, (data if need_dict else None)


def load_blueprint(key: str, repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Carga el contenido JSON del blueprint indicado por su clave en `BLUEPRINT_MANIFEST`."""
    _, data = _load_blueprint_raw_and_dict(key, repo_root=repo_root, need_dict=True)
    assert data is not None
    return data


def _validate_payload_structure(data: Any, entry: BlueprintEntry) -> bool:
    """Verifica que el JSON cargado tenga raíz `dict` y tipos compatibles en sus claves requeridas."""
    if not isinstance(data, dict):
        return False
    for key in entry.required_dict_keys:
        if key in data and not isinstance(data[key], dict):
            return False
    for key in entry.required_list_keys:
        if key in data and not isinstance(data[key], list):
            return False
    if entry.key == "config" and "ui" in data and not isinstance(data["ui"], dict):
        return False
    if entry.key == "fast_path_config":
        version = data.get("version")
        if isinstance(version, bool) or not isinstance(version, int) or version < 1:
            return False
        if not any(k in data for k in ("enabled_modules", "apps", "lighting", "routines")):
            return False
    return True


def _write_raw_atomic(target_path: str, raw_text: str) -> None:
    """Escribe texto UTF-8 de forma atómica usando `.tmp` + `os.replace` con reintento ante contención Win32."""
    tmp_path = f"{target_path}.{os.getpid()}.{threading.get_ident()}.tmp"
    replaced = False
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(raw_text)
        max_attempts = 6
        for attempt in range(max_attempts):
            try:
                os.replace(tmp_path, target_path)
                replaced = True
                break
            except OSError as exc:
                is_transient = isinstance(exc, PermissionError) or getattr(exc, "winerror", None) in (5, 32)
                if not is_transient or attempt >= (max_attempts - 1):
                    raise
                time.sleep(0.02 * (attempt + 1))
    finally:
        if not replaced and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _write_json_atomic(target_path: str, payload: Dict[str, Any]) -> None:
    """Escribe un diccionario JSON de forma atómica usando `.tmp` + `os.replace`."""
    parent_dir = os.path.dirname(os.path.abspath(target_path))
    if parent_dir and not os.path.isdir(parent_dir):
        os.makedirs(parent_dir, exist_ok=True)
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    _write_raw_atomic(target_path, serialized)


def _deep_merge_missing(target: Dict[str, Any], blueprint: Dict[str, Any]) -> bool:
    """
    Inyecta únicamente claves y sub-claves faltantes desde `blueprint` hacia `target`.
    Preserva escalares existentes, listas de usuario y claves extra personalizadas (ej. `modo_cine`).
    """
    changed = False
    for key, bp_value in blueprint.items():
        if key not in target:
            target[key] = copy.deepcopy(bp_value)
            changed = True
        elif isinstance(bp_value, dict) and isinstance(target[key], dict):
            if _deep_merge_missing(target[key], bp_value):
                changed = True
    return changed


def _merge_fastpath_config_missing(target: Dict[str, Any], blueprint: Dict[str, Any]) -> bool:
    """
    Migración estructural no destructiva exclusiva para `fast_path_config.json` (Spec 032):
    Inyecta claves estructurales de 1er/2do nivel y nuevas claves de `enabled_modules`,
    sin re-inyectar aplicaciones estándar que el usuario haya eliminado de `apps`.
    """
    changed = False
    for key, bp_value in blueprint.items():
        if key not in target:
            target[key] = copy.deepcopy(bp_value)
            changed = True
            continue
        if key == "enabled_modules" and isinstance(bp_value, dict) and isinstance(target[key], dict):
            for mod_key, mod_default in bp_value.items():
                if mod_key not in target[key]:
                    target[key][mod_key] = copy.deepcopy(mod_default)
                    changed = True
        elif key in ("apps", "lighting") and isinstance(bp_value, dict) and isinstance(target[key], dict):
            for sub_key, sub_default in bp_value.items():
                if sub_key not in target[key]:
                    target[key][sub_key] = copy.deepcopy(sub_default)
                    changed = True
    return changed


def _deep_apply_patch(target: Dict[str, Any], patch: Dict[str, Any]) -> Dict[str, Any]:
    """Aplica `patch` sobre `target` recursivamente para dicts y reemplaza valores hoja."""
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            _deep_apply_patch(target[key], value)
        else:
            target[key] = copy.deepcopy(value)
    return target


def _target_abs_path(resolved_root: str, target_rel: str) -> str:
    return os.path.join(resolved_root, *target_rel.split("/"))


def _probe_previous_state(
    resolved_root: str,
    manifest: Tuple[BlueprintEntry, ...],
) -> Tuple[bool, bool, int, Dict[str, Tuple[bool, Optional[Dict[str, Any]]]]]:
    """
    Sondeo Pre-Bootstrap (RF-16) ejecutado antes de escribir ningún archivo en disco.
    Retorna `(is_first_run, config_seed_onboarding, indicator_count_before, preloaded_indicators)`.
    """
    indicator_count_before = 0
    config_exists = False
    config_valid = False
    config_data: Dict[str, Any] = {}
    other_valid_exists = False
    preloaded: Dict[str, Tuple[bool, Optional[Dict[str, Any]]]] = {}

    for entry in manifest:
        if not entry.is_state_indicator:
            continue
        target_path = _target_abs_path(resolved_root, entry.target_rel)
        exists = os.path.exists(target_path)
        if exists:
            indicator_count_before += 1
        if entry.key == "config":
            config_exists = exists

        if not exists:
            continue

        try:
            with open(target_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if _validate_payload_structure(loaded, entry):
                preloaded[entry.key] = (True, loaded)
                if entry.key == "config":
                    config_valid = True
                    config_data = loaded
                else:
                    other_valid_exists = True
            else:
                preloaded[entry.key] = (False, None)
        except Exception:
            preloaded[entry.key] = (False, None)

    if config_valid:
        onboarding_completed = bool(config_data.get("onboarding_completed", False))
        return (not onboarding_completed), onboarding_completed, indicator_count_before, preloaded

    if (not config_exists or not config_valid) and other_valid_exists:
        return False, True, indicator_count_before, preloaded

    return True, False, indicator_count_before, preloaded


def _recover_corrupt_json(
    target_path: str,
    target_rel: str,
    blueprint_payload: Dict[str, Any],
    resolved_root: str,
) -> None:
    """Respalda un archivo JSON corrupto bajo `.corrupt.bak`, registra advertencia y regenera."""
    corrupt_bak_path = f"{target_path}.corrupt.bak"
    try:
        os.replace(target_path, corrupt_bak_path)
    except OSError:
        try:
            shutil.copy2(target_path, corrupt_bak_path)
        except OSError as copy_err:
            _log_repo_message(
                resolved_root,
                "WARNING",
                f"No se pudo respaldar archivo corrupto '{target_rel}': {copy_err}",
            )

    _log_repo_message(
        resolved_root,
        "WARNING",
        f"Archivo JSON corrupto o incompatible detectado en '{target_rel}'. "
        f"Respaldado en '{os.path.basename(corrupt_bak_path)}' y regenerado desde blueprint.",
    )
    _write_json_atomic(target_path, blueprint_payload)


def _check_env_silently(resolved_root: str) -> None:
    """Verifica silenciosamente la presencia de `.env` y `GROQ_API_KEY` sin bloquear ni emitir popups."""
    try:
        env_path = os.path.join(resolved_root, ".env")
        if not os.path.exists(env_path):
            _log_repo_message(
                resolved_root,
                "WARNING",
                "Archivo '.env' no encontrado en la raíz. Copia '.env.example' a '.env' para habilitar claves de API.",
            )
            return

        groq_val = ""
        found_groq = False
        with open(env_path, "r", encoding="utf-8", errors="ignore") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, _, v = line.partition("=")
                if k.strip() == "GROQ_API_KEY":
                    found_groq = True
                    groq_val = v.strip().strip('"').strip("'")
                    break

        if not found_groq or not groq_val:
            _log_repo_message(
                resolved_root,
                "WARNING",
                "GROQ_API_KEY ausente o vacía en '.env'; los acuses rápidos por Groq quedarán desactivados.",
            )
    except Exception as exc:
        _log_repo_message(resolved_root, "WARNING", f"Error verificando '.env': {exc}")


def _process_bootstrap_entry(
    entry: BlueprintEntry,
    resolved_root: str,
    config_seed_onboarding: bool,
    preloaded: Dict[str, Tuple[bool, Optional[Dict[str, Any]]]],
    target_exists_hint: Optional[bool] = None,
) -> Tuple[Optional[str], str]:
    """
    Procesa una entrada individual del manifiesto (creación cruda/atómica, migración o recuperación).
    Retorna `(categoria, target_rel)` donde `categoria` es `'created' | 'migrated' | 'recovered' | None`.
    """
    target_path = _target_abs_path(resolved_root, entry.target_rel)
    pre = preloaded.get(entry.key)
    exists_now = (pre is not None) or (
        target_exists_hint if target_exists_hint is not None else os.path.exists(target_path)
    )

    if not exists_now:
        needs_mutation = entry.key == "config" and config_seed_onboarding
        try:
            raw_text, blueprint_payload = _load_blueprint_raw_and_dict(
                entry.key, repo_root=resolved_root, need_dict=needs_mutation
            )
        except Exception as bp_err:
            _log_repo_message(
                resolved_root,
                "ERROR",
                f"No se pudo cargar blueprint '{entry.blueprint_rel}': {bp_err}",
            )
            return None, entry.target_rel

        try:
            if needs_mutation and blueprint_payload is not None:
                blueprint_payload["onboarding_completed"] = True
                _write_json_atomic(target_path, blueprint_payload)
            else:
                _write_raw_atomic(target_path, raw_text)
            return "created", entry.target_rel
        except Exception as write_err:
            _log_repo_message(
                resolved_root,
                "ERROR",
                f"Error creando '{entry.target_rel}' desde blueprint: {write_err}",
            )
            return None, entry.target_rel

    try:
        _, blueprint_payload = _load_blueprint_raw_and_dict(
            entry.key, repo_root=resolved_root, need_dict=True
        )
        assert blueprint_payload is not None
    except Exception as bp_err:
        _log_repo_message(
            resolved_root,
            "ERROR",
            f"No se pudo cargar blueprint '{entry.blueprint_rel}': {bp_err}",
        )
        return None, entry.target_rel

    if entry.key == "config":
        blueprint_payload["onboarding_completed"] = config_seed_onboarding

    if pre is not None:
        is_valid, existing_data = pre
        if not is_valid or existing_data is None:
            try:
                _recover_corrupt_json(target_path, entry.target_rel, blueprint_payload, resolved_root)
                return "recovered", entry.target_rel
            except Exception as rec_err:
                _log_repo_message(
                    resolved_root,
                    "ERROR",
                    f"Fallo recuperando archivo corrupto '{entry.target_rel}': {rec_err}",
                )
            return None, entry.target_rel
    else:
        try:
            with open(target_path, "r", encoding="utf-8") as f:
                existing_data = json.load(f)
            if not _validate_payload_structure(existing_data, entry):
                raise ValueError("Estructura JSON raíz incompatible con el blueprint.")
        except Exception:
            try:
                _recover_corrupt_json(target_path, entry.target_rel, blueprint_payload, resolved_root)
                return "recovered", entry.target_rel
            except Exception as rec_err:
                _log_repo_message(
                    resolved_root,
                    "ERROR",
                    f"Fallo recuperando archivo corrupto '{entry.target_rel}': {rec_err}",
                )
            return None, entry.target_rel

    merge_fn = _merge_fastpath_config_missing if entry.key == "fast_path_config" else _deep_merge_missing
    if merge_fn(existing_data, blueprint_payload):
        try:
            _write_json_atomic(target_path, existing_data)
            return "migrated", entry.target_rel
        except Exception as mig_err:
            _log_repo_message(
                resolved_root,
                "ERROR",
                f"Error guardando migración de '{entry.target_rel}': {mig_err}",
            )
    return None, entry.target_rel


def run_bootstrap(repo_root: Optional[str] = None) -> BootstrapResult:
    """
    Ejecuta el ciclo completo de Sondeo Pre-Bootstrap, creación atómica, migración no destructiva,
    recuperación `.corrupt.bak` y chequeo silencioso de `.env`.
    """
    t0 = time.perf_counter()
    resolved_root = resolve_repo_root(repo_root)

    is_first_run, config_seed_onboarding, indicator_count_before, preloaded = _probe_previous_state(
        resolved_root, BLUEPRINT_MANIFEST
    )

    exists_hints: Dict[str, bool] = {}
    pending_work_count = 0
    needed_dirs = set()
    for entry in BLUEPRINT_MANIFEST:
        target_path = _target_abs_path(resolved_root, entry.target_rel)
        parent_dir = os.path.dirname(target_path)
        if entry.key in preloaded:
            exists = True
            if not preloaded[entry.key][0]:
                pending_work_count += 1
        else:
            exists = os.path.exists(target_path)
            if not exists:
                pending_work_count += 1
                if parent_dir:
                    needed_dirs.add(parent_dir)
        exists_hints[entry.key] = exists

    env_exists = os.path.exists(os.path.join(resolved_root, ".env"))
    if not env_exists:
        needed_dirs.add(os.path.join(resolved_root, "logs"))

    for parent_dir in needed_dirs:
        if not os.path.isdir(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)

    created_files: List[str] = []
    migrated_files: List[str] = []
    recovered_files: List[str] = []

    outcomes: List[Tuple[Optional[str], str]]
    if pending_work_count >= 2:
        with ThreadPoolExecutor(max_workers=6) as executor:
            entry_futures = [
                executor.submit(
                    _process_bootstrap_entry,
                    entry,
                    resolved_root,
                    config_seed_onboarding,
                    preloaded,
                    exists_hints.get(entry.key),
                )
                for entry in BLUEPRINT_MANIFEST
            ]
            env_future = executor.submit(_check_env_silently, resolved_root)
            outcomes = [fut.result() for fut in entry_futures]
            env_future.result()
    else:
        outcomes = [
            _process_bootstrap_entry(
                entry,
                resolved_root,
                config_seed_onboarding,
                preloaded,
                exists_hints.get(entry.key),
            )
            for entry in BLUEPRINT_MANIFEST
        ]
        _check_env_silently(resolved_root)

    for status_kind, target_rel in outcomes:
        if status_kind == "created":
            created_files.append(target_rel)
        elif status_kind == "migrated":
            migrated_files.append(target_rel)
        elif status_kind == "recovered":
            recovered_files.append(target_rel)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return BootstrapResult(
        is_first_run=is_first_run,
        created_files=created_files,
        migrated_files=migrated_files,
        recovered_files=recovered_files,
        elapsed_ms=elapsed_ms,
        onboarding_completed=not is_first_run,
        indicator_count_before=indicator_count_before,
    )


def load_config(repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Carga `config.json` de forma segura; si no existe o falla, retorna copia del blueprint."""
    resolved_root = resolve_repo_root(repo_root)
    cfg_path = os.path.join(resolved_root, "config.json")
    try:
        if os.path.exists(cfg_path):
            with open(cfg_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
    except Exception as exc:
        _log_repo_message(resolved_root, "WARNING", f"No se pudo leer config.json ({exc}); usando defaults.")

    try:
        return load_blueprint("config", repo_root=resolved_root)
    except Exception:
        return {
            "schema_version": 1,
            "onboarding_completed": False,
            "consumption_preset": "efficient",
            "voice_volume": 1.0,
            "max_dictation_segments": 15,
            "ui": {"spatial_memory": {"expanded_window": {}, "mini_widget": {}}},
            "weather_location_cache": None,
        }


def update_config_atomic(patch: Dict[str, Any], repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Actualiza atómicamente `config.json` aplicando `patch` sobre el estado actual bajo lock."""
    resolved_root = resolve_repo_root(repo_root)
    cfg_path = os.path.join(resolved_root, "config.json")
    with _CONFIG_LOCK:
        current: Dict[str, Any]
        try:
            if os.path.exists(cfg_path):
                with open(cfg_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                current = loaded if isinstance(loaded, dict) else load_blueprint("config", repo_root=resolved_root)
            else:
                current = load_blueprint("config", repo_root=resolved_root)
        except Exception:
            current = load_blueprint("config", repo_root=resolved_root)

        merged = _deep_apply_patch(current, patch)
        _write_json_atomic(cfg_path, merged)
        return merged


def mark_onboarding_completed(repo_root: Optional[str] = None) -> bool:
    """Sella `onboarding_completed = True` en `config.json` de forma atómica."""
    resolved_root = resolve_repo_root(repo_root)
    try:
        update_config_atomic({"onboarding_completed": True}, repo_root=resolved_root)
        return True
    except Exception as exc:
        _log_repo_message(resolved_root, "WARNING", f"No se pudo sellar onboarding_completed en config.json: {exc}")
        return False
