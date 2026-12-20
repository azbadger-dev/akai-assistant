"""
Módulo puro de Calidad GPU del Visualizador 3D (Spec 039).

Gestiona:
- Sanitización de modos (`auto`, `high`, `low`) con fallback silencioso a `auto`.
- Lectura y persistencia atómica de `ui.visualizer_quality` en `config.json`
  preservando claves hermanas (`ui.scale`, `ui.spatial_memory`).
- Construcción del payload IPC determinista.
- Clasificación determinista de renderizadores WebGL (`classify_gpu_renderer`)
  alineada con la heurística de `src/frontend/visualizer_quality.js`.

No importa `webview`, `pythonnet` ni paquetes externos.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, Optional, Tuple

from akai_logger import log_akai_message
from bootstrap import resolve_repo_root, update_config_atomic


DEFAULT_VISUALIZER_QUALITY: str = "auto"
VALID_VISUALIZER_QUALITIES: Tuple[str, ...] = ("auto", "high", "low")

_SOFTWARE_TOKENS: Tuple[str, ...] = (
    "swiftshader", "llvmpipe", "microsoft basic render",
    "vmware", "virtualbox", "mesa offscreen",
)
_WARP_RE = re.compile(r"\bwarp\b")
_DEDICATED_RE = re.compile(
    r"(nvidia|geforce|\brtx\b|\bgtx\b|quadro|radeon\s+rx\b|radeon\s+pro\b"
    r"|intel(?:\(r\))?\s+arc(?:\(tm\))?\s+[ab](?:\d|\b))"
)
_INTEGRATED_RE = re.compile(
    r"(intel(?:\(r\))?\s+(?:uhd|hd|iris|graphics\b)"
    r"|radeon(?:\(tm\))?\s+(?:vega|graphics\b|(?:610|660|680|740|760|780|860|880|890)m\b)"
    r"|\badreno\b|\bmali\b)"
)


def sanitize_visualizer_quality(value: Any) -> Tuple[str, bool]:
    """
    Normaliza `value` hacia `('auto' | 'high' | 'low', used_fallback)`.

    - Valores válidos (case-insensitive, con trim) retornan `(mode, False)`.
    - Valores ausentes o inválidos retornan `("auto", True)`.
    """
    if not isinstance(value, str):
        return DEFAULT_VISUALIZER_QUALITY, True
    normalized = value.strip().lower()
    if normalized in VALID_VISUALIZER_QUALITIES:
        return normalized, False
    return DEFAULT_VISUALIZER_QUALITY, True


def load_visualizer_quality(repo_root: Optional[str] = None) -> Tuple[str, bool]:
    """
    Lee `ui.visualizer_quality` desde `config.json` con tolerancia a fallos silenciosa.
    Retorna `(mode_sanitized, used_fallback_or_missing)`.
    """
    resolved = resolve_repo_root(repo_root)
    cfg_path = os.path.join(resolved, "config.json")
    if not os.path.exists(cfg_path):
        return DEFAULT_VISUALIZER_QUALITY, True

    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        log_akai_message("VisualizerQuality", "WARNING", f"No se pudo leer config.json para ui.visualizer_quality: {exc}", repo_root=resolved)
        return DEFAULT_VISUALIZER_QUALITY, True

    if not isinstance(data, dict):
        return DEFAULT_VISUALIZER_QUALITY, True

    ui_block = data.get("ui")
    if not isinstance(ui_block, dict) or "visualizer_quality" not in ui_block:
        return DEFAULT_VISUALIZER_QUALITY, True

    raw_mode = ui_block.get("visualizer_quality")
    mode, used_fallback = sanitize_visualizer_quality(raw_mode)
    if used_fallback:
        log_akai_message(
            "VisualizerQuality",
            "WARNING",
            f"Valor inválido en ui.visualizer_quality ({raw_mode!r}); normalizando a 'auto'.",
            repo_root=resolved,
        )
    return mode, used_fallback


def save_visualizer_quality(mode: Any, repo_root: Optional[str] = None) -> Tuple[str, bool]:
    """
    Sanitiza `mode` y persiste atómicamente `ui.visualizer_quality` en `config.json`,
    preservando todas las demás claves (`ui.scale`, `ui.spatial_memory`, etc.).
    Retorna `(mode_sanitized, persisted_ok)`.
    """
    sanitized, _ = sanitize_visualizer_quality(mode)
    resolved = resolve_repo_root(repo_root)
    try:
        update_config_atomic({"ui": {"visualizer_quality": sanitized}}, repo_root=resolved)
        return sanitized, True
    except Exception as exc:
        log_akai_message(
            "VisualizerQuality",
            "WARNING",
            f"No se pudo persistir ui.visualizer_quality={sanitized!r}: {exc}",
            repo_root=resolved,
        )
        return sanitized, False


def build_visualizer_quality_payload(mode: str, persisted: bool = True) -> Dict[str, Any]:
    """Construye el payload IPC estándar para el control de calidad del visualizador."""
    sanitized, _ = sanitize_visualizer_quality(mode)
    return {
        "ok": True,
        "mode": sanitized,
        "persisted": bool(persisted),
    }


def classify_gpu_renderer(
    renderer_str: Optional[str],
    vendor_str: Optional[str] = None,
) -> Dict[str, str]:
    """
    Clasifica de forma determinista el renderizador WebGL en `low` o `high`.

    Espeja exactamente la heurística de `src/frontend/visualizer_quality.js`:
    1. Renderizado por software/virtualizado -> `low` (`gpu_software`).
    2. GPU dedicada -> `high` (`gpu_dedicated`).
    3. GPU integrada -> `low` (`gpu_integrated`).
    4. Vacío o desconocido -> `high` (`gpu_unknown`).
    """
    text = f"{vendor_str or ''} {renderer_str or ''}".strip().lower()
    if not text:
        return {"profile": "high", "reason": "gpu_unknown"}

    if any(token in text for token in _SOFTWARE_TOKENS) or _WARP_RE.search(text):
        return {"profile": "low", "reason": "gpu_software"}

    if _DEDICATED_RE.search(text):
        return {"profile": "high", "reason": "gpu_dedicated"}

    if _INTEGRATED_RE.search(text):
        return {"profile": "low", "reason": "gpu_integrated"}

    return {"profile": "high", "reason": "gpu_unknown"}
