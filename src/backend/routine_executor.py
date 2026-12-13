"""
Motor Seguro de Ejecución de Rutinas Declarativas Multi-Paso (Spec 032).

Módulo puro (0 imports de UI/PyWebView/Mutex Win32):
- Ejecuta rutinas únicamente sobre la lista blanca cerrada `{app, file, url, scene, wait}`.
- Prohibición estricta de `shell=True`, `eval`, `exec`, esquemas de URL peligrosos o pausas
  fuera de `[100, 3000]` ms.
- Ejecuta pasos inmediatos previos al primer `wait` sin bloquear y despacha `wait` + cola
  restante en un hilo daemon dedicado.
- Tolerancia a fallos parciales: un fallo individual registra en `logs/akai.log` y continúa
  el resto de la cadena sin emitir popups del sistema operativo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import inspect
import logging
import os
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
import webbrowser

from fastpath_config import (
    MAX_WAIT_MS,
    MIN_WAIT_MS,
    normalize_config_text,
    validate_routine_steps,
)


_DEFAULT_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_LOG_LOCK = threading.Lock()
_ROUTINE_LOGGER = logging.getLogger("RoutineExecutor")
_ROUTINE_LOGGER.setLevel(logging.INFO)
_ROUTINE_LOGGER.propagate = False


def _log_routine_message(repo_root: str, level: str, message: str) -> None:
    resolved = os.path.abspath(repo_root) if repo_root else _DEFAULT_REPO_ROOT
    if resolved == _DEFAULT_REPO_ROOT:
        try:
            if not _ROUTINE_LOGGER.handlers:
                with _LOG_LOCK:
                    if not _ROUTINE_LOGGER.handlers:
                        logs_dir = os.path.join(_DEFAULT_REPO_ROOT, "logs")
                        os.makedirs(logs_dir, exist_ok=True)
                        handler = logging.FileHandler(os.path.join(logs_dir, "akai.log"), encoding="utf-8")
                        handler.setFormatter(logging.Formatter("[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s"))
                        _ROUTINE_LOGGER.addHandler(handler)
            if level == "ERROR":
                _ROUTINE_LOGGER.error(message)
            elif level == "WARNING":
                _ROUTINE_LOGGER.warning(message)
            else:
                _ROUTINE_LOGGER.info(message)
        except Exception:
            pass
        return

    try:
        logs_dir = os.path.join(resolved, "logs")
        os.makedirs(logs_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S,%f")[:-3]
        with _LOG_LOCK:
            with open(os.path.join(logs_dir, "akai.log"), "a", encoding="utf-8") as f:
                f.write(f"[{ts}] [RoutineExecutor] [{level}] {message}\n")
    except Exception:
        pass


@dataclass
class RoutineExecutionSummary:
    routine_id: str
    name: str
    total_steps: int
    immediate_ok: int
    immediate_failed: int
    failed_reasons: List[str] = field(default_factory=list)
    has_async_tail: bool = False


class RoutineExecutor:
    """Ejecutor determinista y aislado de rutinas multi-paso sobre lista blanca cerrada."""

    def __init__(self, repo_root: Optional[str] = None):
        self.repo_root = os.path.abspath(repo_root) if repo_root else _DEFAULT_REPO_ROOT
        self._last_tail_thread: Optional[threading.Thread] = None

    @staticmethod
    def validate_routine_steps(steps: Any) -> Tuple[bool, List[str]]:
        return validate_routine_steps(steps)

    def _find_app_target(
        self,
        raw_target: str,
        app_indexer: Any,
        config_snapshot: Any,
    ) -> Optional[str]:
        if app_indexer is None:
            return None

        norm_q = normalize_config_text(raw_target)
        canonical = raw_target.strip()
        if config_snapshot is not None:
            homophones = getattr(config_snapshot, "homophones", {}) or {}
            if norm_q in homophones:
                canonical = homophones[norm_q]

        find_fn = getattr(app_indexer, "find_target_for_canonical", None)
        if callable(find_fn):
            try:
                sig = inspect.signature(find_fn)
                if "config_snapshot" in sig.parameters:
                    found = find_fn(canonical, config_snapshot=config_snapshot)
                else:
                    found = find_fn(canonical)
                if found:
                    return str(found)
            except Exception:
                pass

        # Intentar coincidencia directa en shortcuts del StartMenuAppIndexer
        get_shortcuts = getattr(app_indexer, "get_shortcuts", None)
        if callable(get_shortcuts):
            try:
                shortcuts = get_shortcuts() or {}
                if norm_q in shortcuts:
                    return str(shortcuts[norm_q])
                for s_name, s_path in shortcuts.items():
                    if norm_q and (norm_q in s_name or s_name in norm_q):
                        return str(s_path)
            except Exception:
                pass

        expanded = os.path.expandvars(raw_target.strip())
        if expanded.startswith("shell:AppsFolder"):
            return expanded
        if os.path.exists(expanded):
            return expanded
        return None

    def _execute_single_step(
        self,
        routine_id: str,
        step: Dict[str, Any],
        app_indexer: Any,
        scene_manager: Any,
        device_manager: Any,
        config_snapshot: Any,
    ) -> Tuple[bool, Optional[str]]:
        step_type = step.get("type")

        if step_type == "app":
            raw_target = str(step.get("target", "")).strip()
            resolved = self._find_app_target(raw_target, app_indexer, config_snapshot)
            if not resolved:
                reason = f"Aplicación no encontrada: '{raw_target}'"
                _log_routine_message(self.repo_root, "WARNING", f"[{routine_id}] {reason}")
                return False, reason
            try:
                launched = bool(app_indexer.launch_app(resolved))
                if not launched:
                    reason = f"No se pudo lanzar la aplicación '{raw_target}'"
                    _log_routine_message(self.repo_root, "WARNING", f"[{routine_id}] {reason}")
                    return False, reason
                return True, None
            except Exception as exc:
                reason = f"Error lanzando '{raw_target}': {exc}"
                _log_routine_message(self.repo_root, "WARNING", f"[{routine_id}] {reason}")
                return False, reason

        if step_type == "file":
            raw_target = os.path.expandvars(str(step.get("target", "")).strip())
            norm_path = os.path.normpath(raw_target)
            if not norm_path or not os.path.exists(norm_path):
                reason = f"Archivo o carpeta inexistente: '{raw_target}'"
                _log_routine_message(self.repo_root, "WARNING", f"[{routine_id}] {reason}")
                return False, reason
            try:
                os.startfile(norm_path)
                return True, None
            except Exception as exc:
                reason = f"Error abriendo archivo '{raw_target}': {exc}"
                _log_routine_message(self.repo_root, "WARNING", f"[{routine_id}] {reason}")
                return False, reason

        if step_type == "url":
            raw_url = str(step.get("target", "")).strip()
            parsed = urlparse(raw_url)
            if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc.strip():
                reason = f"URL bloqueada por esquema inválido: '{raw_url}'"
                _log_routine_message(self.repo_root, "WARNING", f"[{routine_id}] {reason}")
                return False, reason
            try:
                opened = webbrowser.open(raw_url)
                if opened is False:
                    reason = f"El navegador rechazó la URL '{raw_url}'"
                    _log_routine_message(self.repo_root, "WARNING", f"[{routine_id}] {reason}")
                    return False, reason
                return True, None
            except Exception as exc:
                reason = f"Error abriendo URL '{raw_url}': {exc}"
                _log_routine_message(self.repo_root, "WARNING", f"[{routine_id}] {reason}")
                return False, reason

        if step_type == "scene":
            raw_scene = str(step.get("target", "")).strip()
            if scene_manager is None or device_manager is None:
                reason = f"Gestor de escenas/dispositivos no disponible para '{raw_scene}'"
                _log_routine_message(self.repo_root, "WARNING", f"[{routine_id}] {reason}")
                return False, reason
            try:
                scenes = scene_manager.get_scenes() or {}
                resolved_key: Optional[str] = None
                if raw_scene in scenes:
                    resolved_key = raw_scene
                else:
                    norm_target = normalize_config_text(raw_scene)
                    for s_key, s_data in scenes.items():
                        s_name = normalize_config_text(str((s_data or {}).get("name", s_key)))
                        s_key_norm = normalize_config_text(str(s_key).replace("_", " "))
                        if norm_target in (s_key_norm, s_name, normalize_config_text(str(s_key))):
                            resolved_key = s_key
                            break
                if not resolved_key:
                    reason = f"Escena de luz no encontrada: '{raw_scene}'"
                    _log_routine_message(self.repo_root, "WARNING", f"[{routine_id}] {reason}")
                    return False, reason
                applied = bool(scene_manager.apply_scene_async(resolved_key, device_manager=device_manager))
                if not applied:
                    reason = f"No se pudo aplicar la escena '{resolved_key}' (luces sin configurar)"
                    _log_routine_message(self.repo_root, "WARNING", f"[{routine_id}] {reason}")
                    return False, reason
                return True, None
            except Exception as exc:
                reason = f"Error aplicando escena '{raw_scene}': {exc}"
                _log_routine_message(self.repo_root, "WARNING", f"[{routine_id}] {reason}")
                return False, reason

        reason = f"Tipo de paso no permitido: '{step_type}'"
        _log_routine_message(self.repo_root, "WARNING", f"[{routine_id}] {reason}")
        return False, reason

    def execute_routine(
        self,
        routine_id: str,
        routine_def: Dict[str, Any],
        app_indexer: Any,
        scene_manager: Any,
        device_manager: Any,
        config_snapshot: Any,
    ) -> RoutineExecutionSummary:
        """
        Ejecuta pasos inmediatos previos al primer `wait` y despacha la cola restante
        en un hilo daemon sin bloquear ni interrumpir ante fallos parciales.
        """
        name = str(routine_def.get("name") or routine_id)
        steps = routine_def.get("steps", [])
        ok_valid, val_errors = validate_routine_steps(steps)
        if not ok_valid:
            _log_routine_message(
                self.repo_root,
                "WARNING",
                f"[{routine_id}] Rutina rechazada por validación: {'; '.join(val_errors)}",
            )
            return RoutineExecutionSummary(
                routine_id=routine_id,
                name=name,
                total_steps=len(steps) if isinstance(steps, list) else 0,
                immediate_ok=0,
                immediate_failed=len(steps) if isinstance(steps, list) and steps else 1,
                failed_reasons=val_errors,
                has_async_tail=False,
            )

        first_wait_idx: Optional[int] = None
        for idx, step in enumerate(steps):
            if step.get("type") == "wait":
                first_wait_idx = idx
                break

        if first_wait_idx is None:
            immediate_steps = list(steps)
            async_tail_steps: List[Dict[str, Any]] = []
        else:
            immediate_steps = list(steps[:first_wait_idx])
            async_tail_steps = list(steps[first_wait_idx:])

        immediate_ok = 0
        immediate_failed = 0
        failed_reasons: List[str] = []

        for step in immediate_steps:
            step_ok, reason = self._execute_single_step(
                routine_id=routine_id,
                step=step,
                app_indexer=app_indexer,
                scene_manager=scene_manager,
                device_manager=device_manager,
                config_snapshot=config_snapshot,
            )
            if step_ok:
                immediate_ok += 1
            else:
                immediate_failed += 1
                if reason:
                    failed_reasons.append(reason)

        has_async_tail = len(async_tail_steps) > 0
        if has_async_tail:
            def _tail_worker() -> None:
                for tail_step in async_tail_steps:
                    try:
                        if tail_step.get("type") == "wait":
                            raw_ms = int(tail_step.get("ms", MIN_WAIT_MS))
                            clamped_ms = max(MIN_WAIT_MS, min(MAX_WAIT_MS, raw_ms))
                            time.sleep(clamped_ms / 1000.0)
                        else:
                            self._execute_single_step(
                                routine_id=routine_id,
                                step=tail_step,
                                app_indexer=app_indexer,
                                scene_manager=scene_manager,
                                device_manager=device_manager,
                                config_snapshot=config_snapshot,
                            )
                    except Exception as tail_exc:
                        _log_routine_message(
                            self.repo_root,
                            "WARNING",
                            f"[{routine_id}] Error en paso diferido de rutina: {tail_exc}",
                        )

            tail_thread = threading.Thread(
                target=_tail_worker,
                name=f"AkaiRoutine-{routine_id[:24]}",
                daemon=True,
            )
            self._last_tail_thread = tail_thread
            tail_thread.start()

        return RoutineExecutionSummary(
            routine_id=routine_id,
            name=name,
            total_steps=len(steps),
            immediate_ok=immediate_ok,
            immediate_failed=immediate_failed,
            failed_reasons=failed_reasons,
            has_async_tail=has_async_tail,
        )
