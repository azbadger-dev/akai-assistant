"""
Módulo puro de Escala Proporcional Global de Interfaz (50%–175%) y Geometría Win32 (Spec 036).

Aísla toda la lógica determinista de:
- Validación y snap discreto de los 6 niveles (`ALLOWED_UI_SCALES`).
- Carga/persistencia atómica de `ui.scale` y `ui.spatial_memory` reutilizando `bootstrap.py`.
- Evaluación asimétrica por monitor (`rcWork` + DPI + margen superior >= 24 px).
- Cálculo físico para Dock (lienzo constante), rectángulos seguros `SetWindowRgn`,
  Mini-Widget + snap magnético con histéresis, Ventana Expandida (normalización base `1.0x`)
  y Onboarding.

No importa `webview`, `pythonnet` ni mantiene referencias activas a `HWND`s.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
import os
from typing import Any, Dict, List, Optional, Tuple

from akai_logger import log_akai_message
from bootstrap import load_config, resolve_repo_root, update_config_atomic


ALLOWED_UI_SCALES: Tuple[float, ...] = (0.50, 0.75, 1.0, 1.25, 1.50, 1.75)
DEFAULT_UI_SCALE: float = 1.0
TOP_BREATH_MARGIN_LOGICAL_PX: int = 24

# Dimensiones base lógicas (1.0x) — Dock Compacto
DOCK_BASE_WIDTH_RIGHT: int = 242
DOCK_BASE_WIDTH_SPLIT: int = 514
DOCK_BASE_HEIGHT: int = 356
DOCK_SETTINGS_PANEL_HEIGHT: int = 212
DOCK_SETTINGS_GAP: int = 12
DOCK_SETTINGS_EXTRA_HEIGHT: int = DOCK_SETTINGS_PANEL_HEIGHT + DOCK_SETTINGS_GAP  # 224
DOCK_MAX_HEIGHT: int = DOCK_BASE_HEIGHT + DOCK_SETTINGS_EXTRA_HEIGHT  # 580
DOCK_LEFT_MODULE_WIDTH: int = 260
DOCK_MARGIN_PX: int = 16

# Dimensiones base lógicas (1.0x) — Mini-Widget
MINI_CANVAS_SIZE: int = 120
MINI_BOX_SIZE: int = 88
MINI_PAD_SIZE: int = 16
MINI_MARGIN_X: int = 24
MINI_MARGIN_Y: int = 20
MINI_SNAP_RADIUS: int = 40
MINI_BREAK_DISTANCE: int = 22

# Dimensiones base lógicas (1.0x) — Ventana Expandida
EXPANDED_DEFAULT_WIDTH: int = 860
EXPANDED_DEFAULT_HEIGHT: int = 520
EXPANDED_MIN_WIDTH: int = 480
EXPANDED_MIN_HEIGHT: int = 320
EXPANDED_GAP_TO_DOCK: int = 24
EXPANDED_MARGIN: int = 16

# Dimensiones base lógicas (1.0x) — Onboarding
ONBOARDING_BASE_WIDTH: int = 760
ONBOARDING_BASE_HEIGHT: int = 620


@dataclass(frozen=True)
class ScaleResolution:
    requested_scale: float
    effective_scale: float
    is_clamped: bool
    max_allowed_scale: float
    top_margin_phys: int


@dataclass(frozen=True)
class DockGeometryResult:
    x_phys: int
    y_phys: int
    w_phys: int
    h_phys: int
    effective_scale: float
    is_clamped: bool
    max_allowed_scale: float


@dataclass(frozen=True)
class WindowGeometryResult:
    x_phys: int
    y_phys: int
    w_phys: int
    h_phys: int
    effective_scale: float
    is_clamped: bool
    clamped_to_work: bool = False


@dataclass(frozen=True)
class MiniSnapResult:
    new_x: int
    new_y: int
    active_snap_corner: Optional[str]
    snap_anchor_x: int
    snap_anchor_y: int
    suppressed_corner: Optional[str]


def _safe_dpi(dpi_scale: Any) -> float:
    try:
        if isinstance(dpi_scale, bool):
            return 1.0
        val = float(dpi_scale)
        if math.isfinite(val) and val > 0.0:
            return val
    except Exception:
        pass
    return 1.0


def _safe_int_or_none(raw_value: Any) -> Optional[int]:
    if raw_value is None or isinstance(raw_value, bool):
        return None
    try:
        val = float(raw_value)
        if not math.isfinite(val):
            return None
        return int(round(val))
    except Exception:
        return None


def _safe_positive_int(raw_value: Any, default_val: int, min_val: int) -> int:
    parsed = _safe_int_or_none(raw_value)
    if parsed is None:
        return max(min_val, default_val)
    return max(min_val, parsed)


def sanitize_ui_scale(raw_value: Any) -> float:
    """
    Normaliza cualquier valor de entrada hacia uno de los 6 niveles discretos
    `ALLOWED_UI_SCALES` (`0.50` .. `1.75`). Valores inválidos/no finitos -> `1.0`.
    """
    if raw_value is None or isinstance(raw_value, bool):
        return DEFAULT_UI_SCALE
    try:
        if isinstance(raw_value, str):
            stripped = raw_value.strip()
            if not stripped:
                return DEFAULT_UI_SCALE
            num = float(stripped)
        elif isinstance(raw_value, (int, float)):
            num = float(raw_value)
        else:
            return DEFAULT_UI_SCALE
    except Exception:
        return DEFAULT_UI_SCALE

    if not math.isfinite(num):
        return DEFAULT_UI_SCALE

    nearest = min(ALLOWED_UI_SCALES, key=lambda candidate: (abs(num - candidate), candidate))
    return float(nearest)


def _is_clean_scale_value(raw_value: Any, sanitized: float) -> bool:
    if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
        return False
    val = float(raw_value)
    return math.isfinite(val) and val == sanitized and sanitized in ALLOWED_UI_SCALES


def load_requested_ui_scale(repo_root: Optional[str] = None) -> Tuple[float, bool]:
    """
    Lee `ui.scale` desde `config.json` y retorna `(scale_sanitized, was_dirty_or_missing)`.
    Nunca sobrescribe `config.json` por sí sola.
    """
    resolved = resolve_repo_root(repo_root)
    cfg_path = os.path.join(resolved, "config.json")
    if not os.path.exists(cfg_path):
        return DEFAULT_UI_SCALE, True

    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return DEFAULT_UI_SCALE, True

    if not isinstance(data, dict):
        return DEFAULT_UI_SCALE, True

    ui_block = data.get("ui")
    if not isinstance(ui_block, dict) or "scale" not in ui_block:
        return DEFAULT_UI_SCALE, True

    raw_scale = ui_block.get("scale")
    sanitized = sanitize_ui_scale(raw_scale)
    is_clean = _is_clean_scale_value(raw_scale, sanitized)
    return sanitized, (not is_clean)


def save_requested_ui_scale(scale: Any, repo_root: Optional[str] = None) -> Tuple[float, bool]:
    """
    Normaliza `scale` y persiste `ui.scale` atómicamente en `config.json` sin alterar claves hermanas.
    Retorna `(scale_sanitized, persisted_ok)`.
    """
    sanitized = sanitize_ui_scale(scale)
    resolved = resolve_repo_root(repo_root)
    try:
        update_config_atomic({"ui": {"scale": sanitized}}, repo_root=resolved)
        return sanitized, True
    except Exception as exc:
        log_akai_message("UiScaling", "WARNING", f"No se pudo persistir ui.scale={sanitized}: {exc}", repo_root=resolved)
        return sanitized, False


def _sanitize_expanded_state(raw_exp: Any) -> Dict[str, Any]:
    exp = raw_exp if isinstance(raw_exp, dict) else {}
    x = _safe_int_or_none(exp.get("x"))
    y = _safe_int_or_none(exp.get("y"))
    width = _safe_positive_int(exp.get("width"), EXPANDED_DEFAULT_WIDTH, EXPANDED_MIN_WIDTH)
    height = _safe_positive_int(exp.get("height"), EXPANDED_DEFAULT_HEIGHT, EXPANDED_MIN_HEIGHT)
    raw_mon = exp.get("monitor")
    monitor = raw_mon.strip() if isinstance(raw_mon, str) and raw_mon.strip() else None
    has_custom = bool(exp.get("has_custom_geometry", False)) and (x is not None) and (y is not None)
    return {
        "x": x,
        "y": y,
        "width": width,
        "height": height,
        "monitor": monitor,
        "has_custom_geometry": has_custom,
    }


def _sanitize_mini_state(raw_mini: Any) -> Dict[str, Any]:
    mini = raw_mini if isinstance(raw_mini, dict) else {}
    x = _safe_int_or_none(mini.get("x"))
    y = _safe_int_or_none(mini.get("y"))
    raw_mon = mini.get("monitor")
    monitor = raw_mon.strip() if isinstance(raw_mon, str) and raw_mon.strip() else None
    has_custom = bool(mini.get("has_custom_position", False)) and (x is not None) and (y is not None)
    return {
        "x": x,
        "y": y,
        "monitor": monitor,
        "has_custom_position": has_custom,
    }


def load_spatial_memory(repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Carga y sanea `ui.spatial_memory` asegurando dimensiones lógicas `1.0x` válidas."""
    cfg = load_config(repo_root=repo_root)
    ui_block = cfg.get("ui") if isinstance(cfg, dict) else None
    spatial = ui_block.get("spatial_memory") if isinstance(ui_block, dict) else None
    spatial_dict = spatial if isinstance(spatial, dict) else {}
    return {
        "expanded_window": _sanitize_expanded_state(spatial_dict.get("expanded_window")),
        "mini_widget": _sanitize_mini_state(spatial_dict.get("mini_widget")),
    }


def save_expanded_spatial_memory(state: Dict[str, Any], repo_root: Optional[str] = None) -> bool:
    """Persiste atómicamente `ui.spatial_memory.expanded_window` en dimensiones base `1.0x`."""
    resolved = resolve_repo_root(repo_root)
    sanitized = _sanitize_expanded_state(state)
    try:
        update_config_atomic(
            {"ui": {"spatial_memory": {"expanded_window": sanitized}}},
            repo_root=resolved,
        )
        return True
    except Exception as exc:
        log_akai_message("UiScaling", "WARNING", f"No se pudo persistir expanded_window: {exc}", repo_root=resolved)
        return False


def save_mini_spatial_memory(state: Dict[str, Any], repo_root: Optional[str] = None) -> bool:
    """Persiste atómicamente `ui.spatial_memory.mini_widget`."""
    resolved = resolve_repo_root(repo_root)
    sanitized = _sanitize_mini_state(state)
    try:
        update_config_atomic(
            {"ui": {"spatial_memory": {"mini_widget": sanitized}}},
            repo_root=resolved,
        )
        return True
    except Exception as exc:
        log_akai_message("UiScaling", "WARNING", f"No se pudo persistir mini_widget: {exc}", repo_root=resolved)
        return False


def compute_top_breath_margin_phys(
    dpi_scale: float = 1.0,
    top_margin_logical: int = TOP_BREATH_MARGIN_LOGICAL_PX,
) -> int:
    """Calcula la reserva superior mínima (>= 24 px físicos y lógicos) respecto a `rcWork.top`."""
    dpi = _safe_dpi(dpi_scale)
    logical = max(0, int(top_margin_logical))
    if logical == 0:
        return 0
    return max(logical, math.ceil(logical * dpi))


def resolve_effective_scale(
    requested_scale: float,
    base_w: int,
    base_h: int,
    work_rect: Tuple[int, int, int, int],
    dpi_scale: float = 1.0,
    extra_w: int = 0,
    extra_h: int = 0,
    top_margin_logical: int = TOP_BREATH_MARGIN_LOGICAL_PX,
) -> ScaleResolution:
    """
    Evalúa la mayor escala en `ALLOWED_UI_SCALES` <= `requested_scale` que cabe en `work_rect`
    reservando el margen superior mínimo (`>= 24 px`), descendiendo hasta `0.50` como suelo mínimo.
    """
    req = sanitize_ui_scale(requested_scale)
    dpi = _safe_dpi(dpi_scale)
    wl, wt, wr, wb = (int(work_rect[0]), int(work_rect[1]), int(work_rect[2]), int(work_rect[3]))
    work_w = max(1, wr - wl)
    work_h = max(1, wb - wt)
    top_margin_phys = compute_top_breath_margin_phys(dpi, top_margin_logical)

    clean_base_w = max(1, int(base_w))
    clean_base_h = max(1, int(base_h))
    clean_extra_w = max(0, int(extra_w))
    clean_extra_h = max(0, int(extra_h))

    def _fits(scale_candidate: float) -> bool:
        phys = dpi * scale_candidate
        req_w = int(round(clean_base_w * phys)) + int(round(clean_extra_w * phys))
        req_h = int(round(clean_base_h * phys)) + int(round(clean_extra_h * phys)) + top_margin_phys
        return req_w <= work_w and req_h <= work_h

    max_allowed = ALLOWED_UI_SCALES[0]
    for candidate in reversed(ALLOWED_UI_SCALES):
        if _fits(candidate):
            max_allowed = candidate
            break

    effective = ALLOWED_UI_SCALES[0]
    for candidate in reversed(ALLOWED_UI_SCALES):
        if candidate <= req and _fits(candidate):
            effective = candidate
            break

    return ScaleResolution(
        requested_scale=req,
        effective_scale=float(effective),
        is_clamped=bool(effective < req),
        max_allowed_scale=float(max_allowed),
        top_margin_phys=int(top_margin_phys),
    )


def resolve_dock_scale(
    requested_scale: float,
    work_rect: Tuple[int, int, int, int],
    dpi_scale: float = 1.0,
) -> ScaleResolution:
    """Resuelve la escala efectiva del Dock sobre `work_rect` usando su peor caso desplegado."""
    return resolve_effective_scale(
        requested_scale=requested_scale,
        base_w=DOCK_BASE_WIDTH_SPLIT,
        base_h=DOCK_MAX_HEIGHT,
        work_rect=work_rect,
        dpi_scale=dpi_scale,
        extra_w=DOCK_MARGIN_PX,
        extra_h=DOCK_MARGIN_PX,
        top_margin_logical=TOP_BREATH_MARGIN_LOGICAL_PX,
    )


def compute_dock_geometry(
    work_rect: Tuple[int, int, int, int],
    dpi_scale: float,
    requested_scale: float,
    has_left_module: bool,
    settings_open: bool,
    constant_canvas: bool = True,
) -> DockGeometryResult:
    """
    Calcula la geometría física del Dock Compacto evaluando siempre su peor caso desplegado
    (`514 × 580` con Previsualizador y `#settings-module` abiertos) sobre `work_rect`.
    """
    dpi = _safe_dpi(dpi_scale)
    resolution = resolve_effective_scale(
        requested_scale=requested_scale,
        base_w=DOCK_BASE_WIDTH_SPLIT,
        base_h=DOCK_MAX_HEIGHT,
        work_rect=work_rect,
        dpi_scale=dpi,
        extra_w=DOCK_MARGIN_PX,
        extra_h=DOCK_MARGIN_PX,
        top_margin_logical=TOP_BREATH_MARGIN_LOGICAL_PX,
    )
    phys_scale = dpi * resolution.effective_scale
    wl, wt, wr, wb = (int(work_rect[0]), int(work_rect[1]), int(work_rect[2]), int(work_rect[3]))

    margin_phys = int(round(DOCK_MARGIN_PX * phys_scale))
    use_split = bool(constant_canvas or has_left_module)
    use_settings = bool(constant_canvas or settings_open)
    desired_w = int(round((DOCK_BASE_WIDTH_SPLIT if use_split else DOCK_BASE_WIDTH_RIGHT) * phys_scale))
    base_h_phys = int(round(DOCK_BASE_HEIGHT * phys_scale))
    extra_h_phys = int(round(DOCK_SETTINGS_EXTRA_HEIGHT * phys_scale)) if use_settings else 0
    desired_h = base_h_phys + extra_h_phys

    bottom_anchor = wb - margin_phys
    top_floor = wt + resolution.top_margin_phys
    if bottom_anchor > top_floor:
        available_h = bottom_anchor - top_floor
    else:
        available_h = max(1, (wb - wt) - margin_phys)
        bottom_anchor = max(wt + 1, bottom_anchor)

    available_w = max(1, (wr - wl) - margin_phys)
    w_phys = max(1, min(desired_w, available_w))
    h_phys = max(1, min(desired_h, available_h))
    x_phys = max(wl, wr - w_phys - margin_phys)
    y_phys = bottom_anchor - h_phys

    return DockGeometryResult(
        x_phys=int(x_phys),
        y_phys=int(y_phys),
        w_phys=int(w_phys),
        h_phys=int(h_phys),
        effective_scale=resolution.effective_scale,
        is_clamped=resolution.is_clamped,
        max_allowed_scale=resolution.max_allowed_scale,
    )


def compute_dock_hit_rectangles(
    w_phys: int,
    h_phys: int,
    physical_scale: float,
    has_left_module: bool,
    settings_open: bool,
) -> List[Tuple[int, int, int, int]]:
    """
    Calcula los rectángulos seguros `(left, top, right, bottom)` para `SetWindowRgn` sobre el
    lienzo constante del Dock, con redondeo conservador hacia el margen transparente interno (`16 px`)
    para evitar recortes de ±1–2 px en escalas y DPI fraccionarios.
    """
    canvas_w = max(1, int(w_phys))
    canvas_h = max(1, int(h_phys))
    phys = _safe_dpi(physical_scale)

    br_left = max(0, min(canvas_w - 1, math.floor(canvas_w - (DOCK_BASE_WIDTH_RIGHT * phys)) - 1))
    br_top = max(0, min(canvas_h - 1, math.floor(canvas_h - (DOCK_BASE_HEIGHT * phys)) - 1))
    gap_phys = max(1, math.ceil(DOCK_SETTINGS_GAP * phys) + 1)
    left_w = min(canvas_w, max(1, math.ceil((DOCK_LEFT_MODULE_WIDTH + 2 * DOCK_MARGIN_PX) * phys) + 1))

    rects: List[Tuple[int, int, int, int]] = [(br_left, br_top, canvas_w, canvas_h)]

    if settings_open and br_top > 0:
        tr_bottom = min(canvas_h, max(1, br_top + gap_phys))
        rects.append((br_left, 0, canvas_w, tr_bottom))

    if has_left_module:
        rects.append((0, br_top, left_w, canvas_h))

    return rects


def compute_mini_geometry(
    work_rect: Tuple[int, int, int, int],
    monitor_rect: Tuple[int, int, int, int],
    is_primary: bool,
    dpi_scale: float,
    requested_scale: float,
    mini_state: Optional[Dict[str, Any]],
    dock_effective_scale: Optional[float] = None,
) -> WindowGeometryResult:
    """Calcula la geometría física del Mini-Visualizador respetando memoria espacial, `dock_effective_scale` y `work_rect`."""
    dpi = _safe_dpi(dpi_scale)
    req = sanitize_ui_scale(requested_scale)
    cap_scale = min(req, sanitize_ui_scale(dock_effective_scale)) if dock_effective_scale is not None else req
    resolution = resolve_effective_scale(
        requested_scale=cap_scale,
        base_w=MINI_CANVAS_SIZE,
        base_h=MINI_CANVAS_SIZE,
        work_rect=work_rect,
        dpi_scale=dpi,
        extra_w=MINI_MARGIN_X,
        extra_h=MINI_MARGIN_Y,
        top_margin_logical=TOP_BREATH_MARGIN_LOGICAL_PX,
    )
    is_clamped = bool(resolution.effective_scale < req)
    phys_scale = dpi * resolution.effective_scale

    w_phys = max(1, int(round(MINI_CANVAS_SIZE * phys_scale)))
    h_phys = max(1, int(round(MINI_CANVAS_SIZE * phys_scale)))
    pad_phys = int(round(MINI_PAD_SIZE * phys_scale))
    box_phys = int(round(MINI_BOX_SIZE * phys_scale))
    margin_x_box = int(round(MINI_MARGIN_X * phys_scale))
    margin_y_box = int(round(MINI_MARGIN_Y * phys_scale))

    wl, wt, wr, wb = (int(work_rect[0]), int(work_rect[1]), int(work_rect[2]), int(work_rect[3]))
    ml, mt, mr, mb = (int(monitor_rect[0]), int(monitor_rect[1]), int(monitor_rect[2]), int(monitor_rect[3]))

    state = mini_state if isinstance(mini_state, dict) else {}
    has_custom = bool(state.get("has_custom_position")) and state.get("x") is not None and state.get("y") is not None

    if has_custom:
        raw_x = int(state["x"])
        raw_y = int(state["y"])
        bound_bottom = mb if is_primary else wb
        edge_inset = min(10, max(2, pad_phys))
        min_x = ml - pad_phys + edge_inset
        max_x = max(min_x, mr - w_phys + pad_phys - edge_inset)
        min_y = mt - pad_phys + edge_inset
        max_y = max(min_y, bound_bottom - h_phys + pad_phys - edge_inset)
        x_phys = max(min_x, min(max_x, raw_x))
        y_phys = max(min_y, min(max_y, raw_y))
        clamped_to_work = (x_phys != raw_x) or (y_phys != raw_y)
    else:
        x_phys = wr - box_phys - margin_x_box - pad_phys
        y_phys = wb - box_phys - margin_y_box - pad_phys
        min_x = wl - pad_phys
        max_x = max(min_x, wr - w_phys + pad_phys)
        min_y = wt - pad_phys
        max_y = max(min_y, wb - h_phys + pad_phys)
        x_clamped = max(min_x, min(max_x, x_phys))
        y_clamped = max(min_y, min(max_y, y_phys))
        clamped_to_work = (x_clamped != x_phys) or (y_clamped != y_phys)
        x_phys, y_phys = x_clamped, y_clamped

    return WindowGeometryResult(
        x_phys=int(x_phys),
        y_phys=int(y_phys),
        w_phys=int(w_phys),
        h_phys=int(h_phys),
        effective_scale=resolution.effective_scale,
        is_clamped=is_clamped,
        clamped_to_work=clamped_to_work,
    )


def compute_mini_snap_position(
    raw_x: int,
    raw_y: int,
    cursor_x: int,
    cursor_y: int,
    work_rect: Tuple[int, int, int, int],
    physical_scale: float,
    active_snap_corner: Optional[str],
    snap_anchor_x: int,
    snap_anchor_y: int,
    suppressed_corner: Optional[str],
) -> MiniSnapResult:
    """
    Calcula la posición con snap magnético e histéresis en las 4 esquinas de `work_rect`,
    escalando radio de atracción, márgenes y distancia de desacoplamiento por `physical_scale`.
    """
    phys = _safe_dpi(physical_scale)
    wl, wt, wr, wb = (int(work_rect[0]), int(work_rect[1]), int(work_rect[2]), int(work_rect[3]))

    pad_phys = int(round(MINI_PAD_SIZE * phys))
    box_phys = int(round(MINI_BOX_SIZE * phys))
    margin_x_box = int(round(MINI_MARGIN_X * phys))
    margin_y_box = int(round(MINI_MARGIN_Y * phys))
    snap_radius = max(8, int(round(MINI_SNAP_RADIUS * phys)))
    break_distance = max(4, int(round(MINI_BREAK_DISTANCE * phys)))
    rearm_margin = max(4, int(round(15 * phys)))

    corners: Dict[str, Tuple[int, int]] = {
        "br": (wr - box_phys - margin_x_box - pad_phys, wb - box_phys - margin_y_box - pad_phys),
        "bl": (wl + margin_x_box - pad_phys, wb - box_phys - margin_y_box - pad_phys),
        "tr": (wr - box_phys - margin_x_box - pad_phys, wt + margin_y_box - pad_phys),
        "tl": (wl + margin_x_box - pad_phys, wt + margin_y_box - pad_phys),
    }

    next_active = active_snap_corner if active_snap_corner in corners else None
    next_anchor_x = int(snap_anchor_x)
    next_anchor_y = int(snap_anchor_y)
    next_suppressed = suppressed_corner if suppressed_corner in corners else None

    if next_active is not None:
        cursor_dist = math.hypot(cursor_x - next_anchor_x, cursor_y - next_anchor_y)
        if cursor_dist > break_distance:
            next_suppressed = next_active
            next_active = None
            new_x, new_y = int(raw_x), int(raw_y)
        else:
            new_x, new_y = corners[next_active]
    else:
        closest_corner: Optional[Tuple[str, int, int]] = None
        min_dist = float("inf")
        for c_name, (cx, cy) in corners.items():
            dist = math.hypot(raw_x - cx, raw_y - cy)
            if dist < min_dist:
                min_dist = dist
                closest_corner = (c_name, cx, cy)

        if closest_corner is not None and min_dist <= snap_radius:
            c_name, cx, cy = closest_corner
            if c_name != next_suppressed:
                next_active = c_name
                next_anchor_x = int(cursor_x)
                next_anchor_y = int(cursor_y)
                new_x, new_y = cx, cy
            else:
                new_x, new_y = int(raw_x), int(raw_y)
        else:
            if next_suppressed is not None and min_dist > (snap_radius + rearm_margin):
                next_suppressed = None
            new_x, new_y = int(raw_x), int(raw_y)

    return MiniSnapResult(
        new_x=int(new_x),
        new_y=int(new_y),
        active_snap_corner=next_active,
        snap_anchor_x=next_anchor_x,
        snap_anchor_y=next_anchor_y,
        suppressed_corner=next_suppressed,
    )


def compute_expanded_geometry(
    work_rect: Tuple[int, int, int, int],
    dpi_scale: float,
    requested_scale: float,
    expanded_state: Optional[Dict[str, Any]],
    dock_work_right: Optional[int] = None,
) -> WindowGeometryResult:
    """
    Calcula posición y tamaño físicos de `expanded_window` sobre su monitor propio (`work_rect`),
    escalando sus dimensiones lógicas base `1.0x` sin alterarlas y acotando dentro de `work_rect`.
    """
    dpi = _safe_dpi(dpi_scale)
    sanitized_exp = _sanitize_expanded_state(expanded_state)
    base_w = sanitized_exp["width"]
    base_h = sanitized_exp["height"]

    resolution = resolve_effective_scale(
        requested_scale=requested_scale,
        base_w=base_w,
        base_h=base_h,
        work_rect=work_rect,
        dpi_scale=dpi,
        extra_w=2 * EXPANDED_MARGIN,
        extra_h=EXPANDED_MARGIN,
        top_margin_logical=TOP_BREATH_MARGIN_LOGICAL_PX,
    )
    phys_scale = dpi * resolution.effective_scale
    wl, wt, wr, wb = (int(work_rect[0]), int(work_rect[1]), int(work_rect[2]), int(work_rect[3]))

    margin_phys = int(round(EXPANDED_MARGIN * phys_scale))
    dock_col_w_phys = int(round(DOCK_BASE_WIDTH_RIGHT * phys_scale))
    gap_phys = int(round(EXPANDED_GAP_TO_DOCK * phys_scale))

    desired_w = max(1, int(round(base_w * phys_scale)))
    desired_h = max(1, int(round(base_h * phys_scale)))

    work_w = max(1, wr - wl)
    work_h = max(1, wb - wt)
    top_floor = wt + resolution.top_margin_phys

    max_w = (work_w - 2 * margin_phys) if work_w > 2 * margin_phys else work_w
    max_h = ((wb - margin_phys) - top_floor) if (wb - margin_phys) > top_floor else work_h
    max_w = max(1, max_w)
    max_h = max(1, max_h)

    w_phys = min(desired_w, max_w)
    h_phys = min(desired_h, max_h)
    clamped_to_work = (w_phys < desired_w) or (h_phys < desired_h)

    y_min = min(top_floor, max(wt, wb - h_phys))
    y_max = max(y_min, wb - h_phys)

    if sanitized_exp["has_custom_geometry"]:
        raw_x = int(sanitized_exp["x"])
        raw_y = int(sanitized_exp["y"])
        x_phys = max(wl, min(max(wl, wr - w_phys), raw_x))
        y_phys = max(y_min, min(y_max, raw_y))
        if x_phys != raw_x or y_phys != raw_y:
            clamped_to_work = True
    else:
        right_edge = int(dock_work_right) if dock_work_right is not None else wr
        x_candidate = right_edge - dock_col_w_phys - margin_phys - gap_phys - w_phys
        x_min = wl + margin_phys if work_w > 2 * margin_phys else wl
        x_max = max(x_min, wr - w_phys - (margin_phys if work_w > 2 * margin_phys else 0))
        x_phys = max(x_min, min(x_max, x_candidate))
        y_candidate = wb - h_phys - margin_phys
        y_phys = max(y_min, min(y_max, y_candidate))

    return WindowGeometryResult(
        x_phys=int(x_phys),
        y_phys=int(y_phys),
        w_phys=int(w_phys),
        h_phys=int(h_phys),
        effective_scale=resolution.effective_scale,
        is_clamped=resolution.is_clamped,
        clamped_to_work=clamped_to_work,
    )


def normalize_expanded_logical_size(
    phys_w: int,
    phys_h: int,
    dpi_scale: float,
    effective_scale: float,
) -> Tuple[int, int]:
    """
    Convierte dimensiones físicas de `expanded_window` de vuelta a unidades lógicas base `1.0x`,
    garantizando mínimos `480 × 320`.
    """
    dpi = _safe_dpi(dpi_scale)
    eff = sanitize_ui_scale(effective_scale) if effective_scale else DEFAULT_UI_SCALE
    phys_scale = dpi * eff
    if not math.isfinite(phys_scale) or phys_scale <= 0.0:
        phys_scale = 1.0
    base_w = max(EXPANDED_MIN_WIDTH, int(round(max(1, int(phys_w)) / phys_scale)))
    base_h = max(EXPANDED_MIN_HEIGHT, int(round(max(1, int(phys_h)) / phys_scale)))
    return int(base_w), int(base_h)


def preserve_or_normalize_expanded_size(
    phys_w: int,
    phys_h: int,
    prev_base_w: int,
    prev_base_h: int,
    dpi_scale: float,
    effective_scale: float,
) -> Tuple[int, int]:
    """
    Preserva `(prev_base_w, prev_base_h)` si el tamaño físico coincide dentro de `±2 px`
    con la proyección actual, evitando deriva acumulativa al colapsar sin redimensionar.
    """
    dpi = _safe_dpi(dpi_scale)
    eff = sanitize_ui_scale(effective_scale) if effective_scale else DEFAULT_UI_SCALE
    phys_scale = dpi * eff
    expected_w = int(round(max(EXPANDED_MIN_WIDTH, int(prev_base_w)) * phys_scale))
    expected_h = int(round(max(EXPANDED_MIN_HEIGHT, int(prev_base_h)) * phys_scale))
    if abs(int(phys_w) - expected_w) <= 2 and abs(int(phys_h) - expected_h) <= 2:
        return max(EXPANDED_MIN_WIDTH, int(prev_base_w)), max(EXPANDED_MIN_HEIGHT, int(prev_base_h))
    return normalize_expanded_logical_size(phys_w, phys_h, dpi, eff)


def compute_onboarding_geometry(
    work_rect: Tuple[int, int, int, int],
    dpi_scale: float,
    requested_scale: float,
) -> WindowGeometryResult:
    """
    Calcula tamaño físico y centrado exacto para Onboarding (`760 × 620` base `1.0x`)
    dentro de `work_rect` reservando margen superior `>= 24 px`.
    """
    dpi = _safe_dpi(dpi_scale)
    resolution = resolve_effective_scale(
        requested_scale=requested_scale,
        base_w=ONBOARDING_BASE_WIDTH,
        base_h=ONBOARDING_BASE_HEIGHT,
        work_rect=work_rect,
        dpi_scale=dpi,
        extra_w=2 * EXPANDED_MARGIN,
        extra_h=EXPANDED_MARGIN,
        top_margin_logical=TOP_BREATH_MARGIN_LOGICAL_PX,
    )
    phys_scale = dpi * resolution.effective_scale
    wl, wt, wr, wb = (int(work_rect[0]), int(work_rect[1]), int(work_rect[2]), int(work_rect[3]))

    margin_phys = int(round(EXPANDED_MARGIN * phys_scale))
    work_w = max(1, wr - wl)
    work_h = max(1, wb - wt)
    top_floor = wt + resolution.top_margin_phys

    max_w = (work_w - 2 * margin_phys) if work_w > 2 * margin_phys else work_w
    max_h = ((wb - margin_phys) - top_floor) if (wb - margin_phys) > top_floor else work_h
    max_w = max(1, max_w)
    max_h = max(1, max_h)

    desired_w = max(1, int(round(ONBOARDING_BASE_WIDTH * phys_scale)))
    desired_h = max(1, int(round(ONBOARDING_BASE_HEIGHT * phys_scale)))
    w_phys = min(desired_w, max_w)
    h_phys = min(desired_h, max_h)

    x_phys = wl + (work_w - w_phys) // 2
    y_min = min(top_floor, max(wt, wb - h_phys))
    y_max = max(y_min, wb - h_phys)
    y_centered = wt + (work_h - h_phys) // 2
    y_phys = max(y_min, min(y_max, y_centered))

    return WindowGeometryResult(
        x_phys=int(x_phys),
        y_phys=int(y_phys),
        w_phys=int(w_phys),
        h_phys=int(h_phys),
        effective_scale=resolution.effective_scale,
        is_clamped=resolution.is_clamped,
        clamped_to_work=(w_phys < desired_w) or (h_phys < desired_h),
    )


def build_ui_scale_payload(
    resolution: ScaleResolution,
    persisted: Optional[bool] = None,
) -> Dict[str, Any]:
    """Construye el payload estándar IPC para `get_ui_scale_state`, `set_ui_scale` y `reset_ui_scale`."""
    payload: Dict[str, Any] = {
        "ok": True,
        "requested_scale": float(resolution.requested_scale),
        "effective_scale": float(resolution.effective_scale),
        "is_clamped": bool(resolution.is_clamped),
        "max_allowed_scale": float(resolution.max_allowed_scale),
        "allowed_scales": list(ALLOWED_UI_SCALES),
    }
    if persisted is not None:
        payload["persisted"] = bool(persisted)
    return payload
