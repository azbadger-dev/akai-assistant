"""
Utilidad compartida de logging silencioso en disco para módulos de Akai OS Assistant.

Centraliza la escritura segura en `logs/akai.log` (tolerancia a fallos silenciosa,
thread-safe y sin dependencias externas ni ventanas del sistema operativo).
"""

from __future__ import annotations

from datetime import datetime
import logging
import os
import threading
from typing import Dict, Optional


_DEFAULT_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_LOG_LOCK = threading.Lock()
_LOGGERS: Dict[str, logging.Logger] = {}


def _get_default_logger(logger_name: str) -> logging.Logger:
    """Obtiene o inicializa un FileHandler compartido sobre el `logs/akai.log` principal."""
    logger = _LOGGERS.get(logger_name)
    if logger is not None and logger.handlers:
        return logger

    with _LOG_LOCK:
        logger = _LOGGERS.get(logger_name)
        if logger is None:
            logger = logging.getLogger(logger_name)
            logger.setLevel(logging.INFO)
            logger.propagate = False
            _LOGGERS[logger_name] = logger
        if not logger.handlers:
            logs_dir = os.path.join(_DEFAULT_REPO_ROOT, "logs")
            os.makedirs(logs_dir, exist_ok=True)
            handler = logging.FileHandler(os.path.join(logs_dir, "akai.log"), encoding="utf-8")
            handler.setFormatter(logging.Formatter("[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s"))
            logger.addHandler(handler)
        return logger


def log_akai_message(
    logger_name: str,
    level: str,
    message: str,
    repo_root: Optional[str] = None,
) -> None:
    """Registra una entrada en `<repo_root>/logs/akai.log` de forma silenciosa y thread-safe."""
    clean_name = str(logger_name or "Akai").strip() or "Akai"
    clean_level = str(level or "INFO").strip().upper() or "INFO"
    clean_msg = str(message)
    resolved = os.path.abspath(repo_root) if repo_root else _DEFAULT_REPO_ROOT

    if resolved == _DEFAULT_REPO_ROOT:
        try:
            logger = _get_default_logger(clean_name)
            if clean_level == "ERROR":
                logger.error(clean_msg)
            elif clean_level == "WARNING":
                logger.warning(clean_msg)
            else:
                logger.info(clean_msg)
        except Exception:
            pass
        return

    try:
        logs_dir = os.path.join(resolved, "logs")
        os.makedirs(logs_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S,%f")[:-3]
        with _LOG_LOCK:
            with open(os.path.join(logs_dir, "akai.log"), "a", encoding="utf-8") as f:
                f.write(f"[{ts}] [{clean_name}] [{clean_level}] {clean_msg}\n")
    except Exception:
        pass
