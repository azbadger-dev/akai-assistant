import sys
import os

_bdir = os.path.dirname(os.path.abspath(__file__))
if _bdir not in sys.path:
    sys.path.insert(0, _bdir)

from single_instance import SingleInstanceManager

# CONTROL DE INSTANCIA ÚNICA INMEDIATO (LATENCIA < 30ms)
# Adquiere el Mutex Win32 antes de importar torch, webview o módulos pesados.
_early_sim = SingleInstanceManager()
if not _early_sim.acquire_mutex():
    # Proceso secundario detectado: si no es arranque silencioso, avisar a la instancia primaria y salir
    if "--startup" not in sys.argv and "--standby" not in sys.argv and "--test-greeting" not in sys.argv and "--deploy" not in sys.argv:
        _early_sim.send_wake_signal()
    sys.exit(0)

import argparse
from datetime import datetime
import urllib.request
import atexit
import asyncio
import base64
import ctypes
from ctypes import wintypes
import logging

try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("azbadger.akai.assistant.v1")
except Exception:
    pass
import collections
import html
import io
import json
import math
import os
import random
import re
import subprocess
import tempfile
import threading
import time
import sys
import unicodedata
from typing import Any, Dict, List, Set, Tuple, Optional
import uuid
import webview

# Asegurar que el directorio src/backend esté en sys.path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from antigravity_daemon import AntigravityDaemon
from audio_engine import AudioEngine
from search_engine import SearchEngine
from ltm_manager import LtmManager
from markdown_parser import parse_markdown_to_html as _parse_markdown_to_html
from instant_ack import (
    InstantAckSpeaker,
    sanitize_ack_orb_text,
    VOICE_CASCADE,
    PRIMARY_VOICE_MAX_ATTEMPTS,
    PRIMARY_VOICE_RETRY_DELAYS,
    ensure_edge_tts_patched,
    detect_speech_language,
)
from fast_path_router import (
    FastPathRouter,
    FastPathResult,
    TRUNCATED_CLARIFY_ACTIONS,
    normalize_text,
    get_current_time_natural,
    number_to_spanish_words,
)
from bootstrap import run_bootstrap, mark_onboarding_completed, load_config, update_config_atomic
from user_profile import get_user_profile, fetch_local_weather
from cached_acks import CachedAcksManager
from single_instance import SingleInstanceManager
from tray_manager import TrayManager
from quota_monitor import QuotaMonitor
from intent_filters import is_standby_command
from fail_gracefully import build_model_fallback_notice, format_runtime_dock_payload, log_technical_error
from onboarding_manager import (
    build_onboarding_payload, build_refreshed_env, cancel_onboarding_tts_watchdog,
    check_internet_fast, destroy_onboarding_window, open_onboarding_window,
    run_first_run_sequence, run_post_onboarding_welcome, schedule_open_onboarding_after_pause,
)
from presets_manager import (
    apply_consumption_preset, build_settings_model_fields, get_active_preset,
    get_preset_display_labels, init_model_catalog_on_startup, refresh_models_for_fallback,
)
from media_controller import (
    MediaController,
    DEFAULT_MEDIA_DUCK_VOLUME,
    sanitize_media_auto_pause_enabled,
    sanitize_media_duck_volume,
    sanitize_media_exclusions,
)
from onboarding_window import sync_onboarding_ui_scale
import ui_scaling as _uis
import visualizer_quality as _vq

_REPO_ROOT = os.path.abspath(os.path.join(backend_dir, "..", ".."))

# Configuración obligatoria para habilitar reproducción programática de audio en WebView2 sin interacción previa
os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = "--autoplay-policy=no-user-gesture-required"
# Fondo 100% transparente sin halo blanco en WebView2 (ARGB: 0x00000000 = alpha 0, RGB 0)
os.environ["WEBVIEW2_DEFAULT_BACKGROUND_COLOR"] = "0x00000000"

# Habilitar reconocimiento DPI por monitor v2 de inmediato para cálculo de coordenadas físicas 1:1
try:
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

# ==============================================================================
# ESTRUCTURAS Y CONSTANTES WIN32 NATIVAS
# ==============================================================================
SPI_GETWORKAREA = 0x0030
HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
SWP_HIDEWINDOW = 0x0080

class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]

class POINT(ctypes.Structure):
    _fields_ = [
        ("x", wintypes.LONG),
        ("y", wintypes.LONG)
    ]

user32 = ctypes.windll.user32
user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_uint
]
user32.SetWindowPos.restype = wintypes.BOOL

user32.GetWindowRect.argtypes = [
    wintypes.HWND,
    ctypes.POINTER(RECT)
]
user32.GetWindowRect.restype = wintypes.BOOL

user32.GetCursorPos.argtypes = [
    ctypes.POINTER(POINT)
]
user32.GetCursorPos.restype = wintypes.BOOL

class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", RECT),
        ("rcWork", RECT),
        ("dwFlags", wintypes.DWORD),
    ]

MONITOR_DEFAULTTONEAREST = 2

user32.MonitorFromPoint.argtypes = [POINT, wintypes.DWORD]
user32.MonitorFromPoint.restype = wintypes.HMONITOR

user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
user32.GetMonitorInfoW.restype = wintypes.BOOL

def get_work_area():
    """Calcula las coordenadas del área de trabajo del monitor (excluyendo la barra de tareas)."""
    rect = RECT()
    ctypes.windll.user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(rect), 0)
    return rect.left, rect.top, rect.right, rect.bottom

def get_monitor_geometry(x: int, y: int):
    """
    Obtiene los rectángulos físicos de rcWork y rcMonitor del monitor que contiene
    (o está más próximo a) las coordenadas físicas (x, y) (HF-007).
    Retorna (work_rect, monitor_rect, is_primary) como tuplas (left, top, right, bottom).
    """
    try:
        pt = POINT(int(x), int(y))
        hmon = user32.MonitorFromPoint(pt, MONITOR_DEFAULTTONEAREST)
        if hmon:
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                w = mi.rcWork
                m = mi.rcMonitor
                is_primary = bool(mi.dwFlags & 1)
                return (w.left, w.top, w.right, w.bottom), (m.left, m.top, m.right, m.bottom), is_primary
    except Exception:
        pass
    wl, wt, wr, wb = get_work_area()
    return (wl, wt, wr, wb), (wl, wt, wr, wb), True

def get_window_scale(window) -> float:
    """Obtiene el factor de escala DPI físico/lógico de una ventana pywebview (ej. 1.75 para 175%)."""
    try:
        if window and hasattr(window, 'native') and window.native:
            return float(window.native._scale)
    except Exception:
        pass
    try:
        hwnd = get_hwnd(window)
        if hwnd:
            dpi = ctypes.windll.user32.GetDpiForWindow(hwnd)
            if dpi > 0:
                return dpi / 96.0
    except Exception:
        pass
    return 1.0

def _get_window_monitor_info(window=None, fallback_coords: Optional[Tuple[int, int]] = None):
    """Retorna `(work_rect, monitor_rect, is_primary, dpi_scale)` para una ventana o punto."""
    if window is not None:
        dpi_scale = get_window_scale(window)
        hwnd = get_hwnd(window)
        if hwnd:
            rect = RECT()
            if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                work, mon, is_prim = get_monitor_geometry((rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2)
                return work, mon, is_prim, dpi_scale
    else:
        try:
            dpi_scale = ctypes.windll.user32.GetDpiForSystem() / 96.0
        except Exception:
            dpi_scale = 1.0
    fx, fy = fallback_coords if fallback_coords is not None else (0, 0)
    work, mon, is_prim = get_monitor_geometry(fx, fy)
    return work, mon, is_prim, dpi_scale


def get_dock_physical_geometry(has_left_module: bool = False, scale: float = 1.0, settings_open: bool = False):
    """Wrapper compatible hacia `ui_scaling.compute_dock_geometry` (siempre monitor principal)."""
    global current_effective_dock_scale
    work = get_work_area()
    res = _uis.compute_dock_geometry(work, scale, current_requested_ui_scale, has_left_module, settings_open, False)
    current_effective_dock_scale = res.effective_scale
    return res.x_phys, res.y_phys, res.w_phys, res.h_phys


def get_dock_constant_canvas_physical_geometry(scale: float = 1.0):
    """Retorna el lienzo físico constante de `dock_window` en modo Dock."""
    return get_dock_physical_geometry(has_left_module=True, scale=scale, settings_open=True)


def get_mini_physical_geometry(scale: float = 1.0):
    """Wrapper compatible hacia `ui_scaling.compute_mini_geometry` alineado al techo del Dock."""
    global current_effective_dock_scale, current_effective_mini_scale
    dock_work, _, _, dock_dpi = _get_window_monitor_info(None)
    dock_eff = _uis.resolve_dock_scale(current_requested_ui_scale, dock_work, dpi_scale=dock_dpi).effective_scale
    current_effective_dock_scale = dock_eff
    if session_mini_state.get("has_custom_position") and session_mini_state.get("x") is not None and session_mini_state.get("y") is not None:
        half = int(round(60 * scale * dock_eff))
        work, mon, is_prim = get_monitor_geometry(session_mini_state["x"] + half, session_mini_state["y"] + half)
    else:
        work, mon, is_prim = get_monitor_geometry(0, 0)
    res = _uis.compute_mini_geometry(work, mon, is_prim, scale, current_requested_ui_scale, session_mini_state, dock_effective_scale=dock_eff)
    current_effective_mini_scale = res.effective_scale
    return res.x_phys, res.y_phys, res.w_phys, res.h_phys


def get_default_expanded_physical_geometry(scale: float = 1.0):
    """Wrapper compatible hacia `ui_scaling.compute_expanded_geometry` (geometría por defecto)."""
    dock_work, _, _, _ = _get_window_monitor_info(None)
    exp_work, _, _, _ = _get_window_monitor_info(expanded_window)
    default_state = {"width": _uis.EXPANDED_DEFAULT_WIDTH, "height": _uis.EXPANDED_DEFAULT_HEIGHT, "has_custom_geometry": False}
    res = _uis.compute_expanded_geometry(exp_work, scale, current_requested_ui_scale, default_state, dock_work_right=dock_work[2])
    return res.x_phys, res.y_phys, res.w_phys, res.h_phys


def _system_dpi_scale() -> float:
    try:
        return ctypes.windll.user32.GetDpiForSystem() / 96.0
    except Exception:
        return 1.0


def get_dock_geometry(has_left_module: bool = False, settings_open: bool = False):
    """Calcula las coordenadas lógicas para create_window."""
    s = _system_dpi_scale()
    x, y, w, h = get_dock_physical_geometry(has_left_module, s, settings_open=settings_open)
    return int(x / s), int(y / s), int(w / s), int(h / s)


def get_default_expanded_geometry():
    """Calcula las coordenadas lógicas para create_window."""
    s = _system_dpi_scale()
    x, y, w, h = get_default_expanded_physical_geometry(s)
    return int(x / s), int(y / s), int(w / s), int(h / s)

def get_hwnd(window):
    """Obtiene de forma infalible el HWND Win32 de una ventana pywebview."""
    if not window:
        return 0
    try:
        if hasattr(window, 'native') and window.native:
            if hasattr(window.native, 'Handle'):
                handle = window.native.Handle
                return int(handle.ToInt32() if hasattr(handle, 'ToInt32') else handle)
    except Exception:
        pass
    try:
        hwnd = ctypes.windll.user32.FindWindowW(None, window.title)
        if hwnd:
            return hwnd
    except Exception:
        pass
    return 0

_dwm_initialized_hwnds = set()
_theme_handler_detached_hwnds = set()
_dwm_init_lock = threading.Lock()
_wndproc_callbacks = {}
_prev_wndprocs = {}
_wndproc_windows = {}
_post_resize_dwm_timers = []

_LRESULT_TYPE = ctypes.c_ssize_t
_WNDPROC_TYPE = ctypes.WINFUNCTYPE(_LRESULT_TYPE, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
try:
    _set_window_long_ptr = ctypes.windll.user32.SetWindowLongPtrW
    _set_window_long_ptr.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
    _set_window_long_ptr.restype = ctypes.c_void_p
    _call_window_proc = ctypes.windll.user32.CallWindowProcW
    _call_window_proc.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _call_window_proc.restype = _LRESULT_TYPE
except Exception:
    _set_window_long_ptr = None
    _call_window_proc = None


def _get_webview2_controller(webview_ctrl):
    """Obtiene _coreWebView2Controller de WebView2 WinForms de forma segura en hilo UI."""
    if not webview_ctrl:
        return None
    try:
        from System.Reflection import BindingFlags
        flags = BindingFlags.NonPublic | BindingFlags.Instance
        fi = webview_ctrl.GetType().GetField("_coreWebView2Controller", flags)
        if fi:
            return fi.GetValue(webview_ctrl)
    except Exception:
        pass
    return None


def _invoke_winforms_ui(window, fn) -> bool:
    """Ejecuta `fn(form)` en el hilo UI WinForms de `window` de forma silenciosa."""
    if not window or not hasattr(window, "native") or not window.native:
        return False
    try:
        from System import Action
        form = window.native
        if getattr(form, "InvokeRequired", False):
            form.Invoke(Action(lambda: fn(form)))
        else:
            fn(form)
        return True
    except Exception as exc:
        logging.warning(f"[WinForms] Error invocando en hilo UI: {exc}")
        return False


def _apply_winforms_bounds(window, x_phys: int, y_phys: int, w_phys: int, h_phys: int, hide_during_resize: bool = False) -> bool:
    """Aplica `SetBounds` al Form nativo y su control WebView2; retorna `was_visible`."""
    was_visible = False

    def _apply(form):
        nonlocal was_visible
        from System.Drawing import Size
        was_visible = bool(form.Visible)
        if hide_during_resize and was_visible:
            form.Hide()
        form.SuspendLayout()
        form.MinimumSize = Size(0, 0)
        form.SetBounds(x_phys, y_phys, w_phys, h_phys)
        if hasattr(form, "browser") and form.browser:
            form.browser.Size = Size(w_phys, h_phys)
            if hasattr(form.browser, "webview") and form.browser.webview:
                form.browser.webview.Size = Size(w_phys, h_phys)
        form.ResumeLayout(True)
        if hide_during_resize and was_visible:
            form.Show()
            form.TopMost = True

    _invoke_winforms_ui(window, _apply)
    return was_visible


def _apply_webview_zoom_factor(window, scale: float) -> bool:
    """Asigna `CoreWebView2Controller.ZoomFactor` en el hilo UI WinForms de forma silenciosa."""
    applied = False
    def _apply(form):
        nonlocal applied
        try:
            ctrl = _get_webview2_controller(getattr(getattr(form, "browser", None), "webview", None))
            if ctrl is not None:
                ctrl.ZoomFactor = float(scale)
                applied = True
        except Exception as zoom_err:
            logging.warning(f"[UiScaling] ZoomFactor no disponible: {zoom_err}")
    _invoke_winforms_ui(window, _apply)
    return applied


def _sync_all_windows_ui_scale(push_to_ui: bool = True) -> Dict[str, Any]:
    """Sincroniza escala efectiva, geometría Win32 y `ZoomFactor` en todas las ventanas vivas."""
    global current_effective_dock_scale, current_effective_expanded_scale
    with _ui_scale_lock:
        req_scale = _uis.sanitize_ui_scale(current_requested_ui_scale)
        dock_work, _, _, dock_dpi = _get_window_monitor_info(None)
        dock_res = _uis.resolve_dock_scale(req_scale, dock_work, dpi_scale=dock_dpi)
        current_effective_dock_scale = dock_res.effective_scale

        if dock_window:
            set_dock_geometry_mode(has_left_module=bool(current_left_module_html is not None and not is_expanded_open), update_region=not is_minimized)
            _apply_webview_zoom_factor(dock_window, current_effective_mini_scale if is_minimized else current_effective_dock_scale)

        if expanded_window:
            fb_xy = (session_expanded_state["x"], session_expanded_state["y"]) if session_expanded_state.get("has_custom_geometry") else None
            exp_work, _, _, exp_dpi = _get_window_monitor_info(expanded_window, fallback_coords=fb_xy)
            exp_geom = _uis.compute_expanded_geometry(exp_work, exp_dpi, req_scale, session_expanded_state, dock_work_right=dock_work[2])
            current_effective_expanded_scale = exp_geom.effective_scale
            _apply_winforms_bounds(expanded_window, exp_geom.x_phys, exp_geom.y_phys, exp_geom.w_phys, exp_geom.h_phys)
            exp_hwnd = get_hwnd(expanded_window)
            if exp_hwnd:
                ctypes.windll.user32.SetWindowPos(exp_hwnd, HWND_TOPMOST, exp_geom.x_phys, exp_geom.y_phys, exp_geom.w_phys, exp_geom.h_phys, SWP_NOACTIVATE | (SWP_SHOWWINDOW if is_expanded_open else SWP_HIDEWINDOW))
            _apply_webview_zoom_factor(expanded_window, exp_geom.effective_scale)

        try:
            sync_onboarding_ui_scale(req_scale)
        except Exception:
            pass

        payload = _uis.build_ui_scale_payload(dock_res)
        if push_to_ui and dock_window:
            try:
                dock_window.evaluate_js(f"if(typeof window.setUiScaleState === 'function') window.setUiScaleState({json.dumps(payload)});")
            except Exception:
                pass
        return payload


def reset_ui_scale_from_tray() -> Dict[str, Any]:
    """Restablece la escala global al 100% desde el System Tray (seguro en STANDBY)."""
    global current_requested_ui_scale
    current_requested_ui_scale, persisted = _uis.save_requested_ui_scale(_uis.DEFAULT_UI_SCALE, repo_root=_REPO_ROOT)
    payload = _sync_all_windows_ui_scale(push_to_ui=True)
    payload["persisted"] = persisted
    return payload


def _install_dwm_wndproc(hwnd: int, window) -> None:
    """
    Subclasifica WndProc en 64-bit para auto-curar transparencia ante cambios
    DWM/tema/pantalla (HF-019). Debe llamarse en hilo UI.
    """
    if not hwnd or not _set_window_long_ptr or not _call_window_proc:
        return
    with _dwm_init_lock:
        if hwnd in _wndproc_callbacks:
            _wndproc_windows[hwnd] = window
            return

    def _wndproc(h, msg, wparam, lparam):
        if msg in (0x031E, 0x031A, 0x007E):  # WM_DWMCOMPOSITIONCHANGED, WM_THEMECHANGED, WM_DISPLAYCHANGE
            win_ref = _wndproc_windows.get(h)
            if win_ref:
                def _reheal():
                    try:
                        configure_window_transparency(win_ref, force=True, recommit_webview=False)
                    except Exception:
                        pass
                t = threading.Timer(0.02, _reheal)
                t.daemon = True
                t.start()
        if msg == 0x0082:  # WM_NCDESTROY: restaurar WndProc original antes de destruir HWND
            with _dwm_init_lock:
                prev = _prev_wndprocs.pop(h, None)
                _wndproc_callbacks.pop(h, None)
                _wndproc_windows.pop(h, None)
            if prev:
                try:
                    _set_window_long_ptr(h, -4, prev)
                except Exception:
                    pass
                return _call_window_proc(prev, h, msg, wparam, lparam)
        prev = _prev_wndprocs.get(h)
        if prev:
            return _call_window_proc(prev, h, msg, wparam, lparam)
        return ctypes.windll.user32.DefWindowProcW(h, msg, wparam, lparam)

    try:
        cb = _WNDPROC_TYPE(_wndproc)
        ptr = ctypes.cast(cb, ctypes.c_void_p).value
        prev_proc = _set_window_long_ptr(hwnd, -4, ptr)
        if prev_proc:
            with _dwm_init_lock:
                _wndproc_callbacks[hwnd] = cb
                _prev_wndprocs[hwnd] = prev_proc
                _wndproc_windows[hwnd] = window
    except Exception as ex:
        logging.warning(f"[Win32] Error instalando WndProc anti-fondo en HWND {hwnd}: {ex}")


def configure_window_transparency(window, force: bool = False, recommit_webview: bool = False):
    """
    Configura transparencia limpia nativa y elimina el efecto Mica de Windows 11.
    Spec 029 / HF-019:
    - Desacopla SystemEvents.UserPreferenceChanged de BrowserForm e instala WndProc anti-WM_ERASEBKGND.
    - Si force=False y hwnd ya fue inicializado, valida que DWMWA_SYSTEMBACKDROP_TYPE siga en 1.
    - Con recommit_webview=True fuerza re-compromiso de transparencia en CoreWebView2Controller
      (útil tras resize Dock<->Mini o al emerger de Standby en WebView2 Runtime 154+).
    """
    if not window:
        return
    hwnd = get_hwnd(window)
    if not hwnd:
        return
    with _dwm_init_lock:
        already_initialized = hwnd in _dwm_initialized_hwnds
    if not force and not recommit_webview and already_initialized:
        try:
            attr38 = ctypes.c_int(0)
            hr = ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 38, ctypes.byref(attr38), 4)
            if hr == 0 and attr38.value == 1:
                return
        except Exception:
            return
    try:
        # Configurar colores del Form WinForms y WebView2 en el hilo UI
        if hasattr(window, 'native') and window.native:
            from System.Drawing import Color
            from System import Action
            form = window.native
            with _dwm_init_lock:
                should_detach_theme = hwnd not in _theme_handler_detached_hwnds
            def _apply_form_colors():
                try:
                    if should_detach_theme and hasattr(form, 'on_system_theme_changed'):
                        try:
                            from Microsoft.Win32 import SystemEvents
                            SystemEvents.UserPreferenceChanged -= form.on_system_theme_changed
                            with _dwm_init_lock:
                                _theme_handler_detached_hwnds.add(hwnd)
                        except Exception:
                            pass
                    _install_dwm_wndproc(hwnd, window)
                    form.BackColor = Color.Black
                    if hasattr(form, 'browser') and form.browser and hasattr(form.browser, 'webview'):
                        wv = form.browser.webview
                        wv.BackColor = Color.Black
                        transparent_black = Color.FromArgb(0, 0, 0, 0)
                        wv.DefaultBackgroundColor = transparent_black
                        ctrl = _get_webview2_controller(wv)
                        if ctrl:
                            try:
                                ctrl.NotifyParentWindowPositionChanged()
                                if recommit_webview:
                                    # Evitar no-op cacheado en WebView2 154+ tras SetBounds/Hide
                                    ctrl.DefaultBackgroundColor = Color.Black
                                ctrl.DefaultBackgroundColor = transparent_black
                            except Exception:
                                pass
                        if recommit_webview:
                            try:
                                wv.Invalidate(False)
                            except Exception:
                                pass
                except Exception:
                    pass
            _invoke_winforms_ui(window, lambda _f: _apply_form_colors())

        # 1. Desactivar Mica incondicionalmente (DWMWA_SYSTEMBACKDROP_TYPE = 38 -> DWMSBT_NONE = 1)
        val_none = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(val_none), 4)

        # 2. Desactivar redondeo Win32 de marco (DWMWA_WINDOW_CORNER_PREFERENCE = 33 -> DWMWCP_DONOTROUND = 1)
        val_corner = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(val_corner), 4)

        # 3. Extender marco DWM a toda el área (-1) para composición alfa per-pixel limpia
        class MARGINS(ctypes.Structure):
            _fields_ = [
                ("cxLeftWidth", ctypes.c_int),
                ("cxRightWidth", ctypes.c_int),
                ("cyTopHeight", ctypes.c_int),
                ("cyBottomHeight", ctypes.c_int),
            ]
        margins = MARGINS(-1, -1, -1, -1)
        ctypes.windll.dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
        with _dwm_init_lock:
            _dwm_initialized_hwnds.add(hwnd)
    except Exception as e:
        print(f"[Backend] Error configurando transparencia de ventana {hwnd}: {e}")
        logging.warning(f"[DWM] Error configurando transparencia de ventana {hwnd}: {e}")

def apply_win32_icon(hwnd: int, icon_path: str):
    """Aplica WM_SETICON al HWND para conmutador de tareas (Alt+Tab) y Administrador de Tareas."""
    if not hwnd or not os.path.exists(icon_path):
        return
    try:
        WM_SETICON = 0x0080
        ICON_SMALL = 0
        ICON_BIG = 1
        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x00000010
        LR_DEFAULTSIZE = 0x00000040
        h_icon = ctypes.windll.user32.LoadImageW(
            None, icon_path, IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE
        )
        if h_icon:
            ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, h_icon)
            ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, h_icon)
    except Exception as e:
        print(f"[Backend] Error aplicando icono Win32 en HWND {hwnd}: {e}")

ole32 = ctypes.oledll.ole32

class COM_GUID(ctypes.Structure):
    _fields_ = [
        ('Data1', wintypes.DWORD),
        ('Data2', wintypes.WORD),
        ('Data3', wintypes.WORD),
        ('Data4', ctypes.c_byte * 8)
    ]

class ITaskbarListVtbl(ctypes.Structure):
    _fields_ = [
        ('QueryInterface', ctypes.c_void_p),
        ('AddRef', ctypes.c_void_p),
        ('Release', ctypes.c_void_p),
        ('HrInit', ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)),
        ('AddTab', ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.HWND)),
        ('DeleteTab', ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.HWND)),
        ('ActivateTab', ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.HWND)),
        ('SetActiveAlt', ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.HWND)),
    ]

class ITaskbarList(ctypes.Structure):
    _fields_ = [('lpVtbl', ctypes.POINTER(ITaskbarListVtbl))]

_taskbar_list = None

def get_taskbar_list():
    global _taskbar_list
    if _taskbar_list is None:
        try:
            clsid = COM_GUID()
            iid = COM_GUID()
            ole32.CLSIDFromString('{56FDF344-FD6D-11d0-958A-006097C9A090}', ctypes.byref(clsid))
            ole32.IIDFromString('{56FDF342-FD6D-11d0-958A-006097C9A090}', ctypes.byref(iid))
            p = ctypes.POINTER(ITaskbarList)()
            ole32.CoInitialize(None)
            hr = ole32.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(p))
            if hr == 0 and p:
                _taskbar_list = p
        except Exception as e:
            print(f"[Backend] Error inicializando ITaskbarList: {e}")
    return _taskbar_list

def remove_from_taskbar(hwnd: int):
    """Remueve la ventana de la barra de tareas de Windows a nivel Win32 (WS_EX_TOOLWINDOW + ITaskbarList::DeleteTab)."""
    if not hwnd:
        return
    try:
        GWL_EXSTYLE = -20
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_APPWINDOW = 0x00040000
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        new_style = (style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
        ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_style)

        SWP_NOMOVE = 0x0002
        SWP_NOSIZE = 0x0001
        SWP_NOZORDER = 0x0004
        SWP_FRAMECHANGED = 0x0020
        ctypes.windll.user32.SetWindowPos(
            hwnd, 0, 0, 0, 0, 0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED
        )

        tbl = get_taskbar_list()
        if tbl:
            tbl.contents.lpVtbl.contents.DeleteTab(tbl, hwnd)
    except Exception as e:
        print(f"[Backend] Error removiendo ventana {hwnd} de la barra de tareas: {e}")

def apply_window_branding_and_taskbar(window):
    """
    Suprime el botón en la barra de tareas a nivel Win32 (WS_EX_TOOLWINDOW) e inyecta el icono oficial
    assets/akai.ico a nivel de WinForms y Win32 (WM_SETICON) para eliminar
    el icono genérico de Python en Alt+Tab y Task Manager.
    """
    if not window:
        return
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    icon_path = os.path.join(repo_root, "assets", "akai.ico")

    if hasattr(window, 'native') and window.native:
        from System import Action
        from System.Drawing import Icon
        form = window.native
        def _apply_form():
            try:
                if os.path.exists(icon_path):
                    form.Icon = Icon(icon_path)
            except Exception as e:
                print(f"[Backend] Error configurando Form Icon: {e}")
        if form.InvokeRequired:
            form.Invoke(Action(_apply_form))
        else:
            _apply_form()

    hwnd = get_hwnd(window)
    if hwnd:
        remove_from_taskbar(hwnd)
        apply_win32_icon(hwnd, icon_path)

def set_window_visible(window, visible: bool):
    """Muestra u oculta una ventana transparente de forma segura en el hilo UI de WinForms."""
    if not window:
        return
    try:
        def _toggle(form):
            if visible:
                if form.Opacity != 1.0:
                    form.Opacity = 1.0
                form.Show()
                form.TopMost = True
            else:
                form.Hide()
                if form.Opacity != 1.0:
                    form.Opacity = 1.0
        if _invoke_winforms_ui(window, _toggle):
            hwnd = get_hwnd(window)
            if visible and hwnd:
                configure_window_transparency(window, force=True, recommit_webview=True)
                ctypes.windll.user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
                if window is dock_window and not is_minimized:
                    update_dock_hit_region(has_left_module=bool(current_left_module_html is not None and not is_expanded_open), settings_open=bool(is_settings_open))
                tbl = get_taskbar_list()
                if tbl:
                    tbl.contents.lpVtbl.contents.DeleteTab(tbl, hwnd)
            return
    except Exception:
        pass
    try:
        window.show() if visible else window.hide()
    except Exception:
        pass


def update_dock_hit_region(has_left_module: bool, settings_open: bool):
    """Actualiza la región Win32 click-through de `dock_window` delegando a `ui_scaling.compute_dock_hit_rectangles`."""
    global current_effective_dock_scale
    if not dock_window:
        return
    hwnd = get_hwnd(dock_window)
    if not hwnd:
        return
    gdi32 = ctypes.windll.gdi32
    RGN_OR = 2
    created_rgns = []
    try:
        if is_minimized:
            ctypes.windll.user32.SetWindowRgn(hwnd, 0, True)
            return

        work, _, _, dpi = _get_window_monitor_info(None)
        eff_scale = _uis.resolve_dock_scale(current_requested_ui_scale, work, dpi_scale=dpi).effective_scale
        current_effective_dock_scale = eff_scale
        phys_scale = dpi * eff_scale

        rect = RECT()
        if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            w_phys, h_phys = max(1, rect.right - rect.left), max(1, rect.bottom - rect.top)
        else:
            _, _, w_phys, h_phys = get_dock_constant_canvas_physical_geometry(dpi)

        rects = _uis.compute_dock_hit_rectangles(w_phys, h_phys, phys_scale, has_left_module, settings_open)
        h_final = None
        for l_r, t_r, r_r, b_r in rects:
            rgn = gdi32.CreateRectRgn(l_r, t_r, r_r, b_r)
            if not rgn:
                continue
            created_rgns.append(rgn)
            if h_final is None:
                h_final = rgn
                continue
            rgn_comb = gdi32.CreateRectRgn(0, 0, 0, 0)
            if rgn_comb:
                gdi32.CombineRgn(rgn_comb, h_final, rgn, RGN_OR)
                h_final = rgn_comb
                created_rgns.append(rgn_comb)

        if not h_final:
            return
        for rgn in created_rgns:
            if rgn != h_final:
                gdi32.DeleteObject(rgn)
        created_rgns = [h_final]
        if ctypes.windll.user32.SetWindowRgn(hwnd, h_final, True) == 0:
            gdi32.DeleteObject(h_final)
            logging.warning(f"[Win32] SetWindowRgn retornó 0 en HWND {hwnd}")
        else:
            created_rgns.clear()
    except Exception as e:
        logging.warning(f"[Win32] Error en update_dock_hit_region({has_left_module}, {settings_open}): {e}")
        for rgn in created_rgns:
            try:
                gdi32.DeleteObject(rgn)
            except Exception:
                pass


def set_dock_geometry_mode(has_left_module: bool, update_region: bool = True):
    """
    Gestiona la geometría física de dock_window sin parpadeo (Spec 029):
    - Modo Dock (not is_minimized): mantiene lienzo constante 514x580 px (Zero-Resize)
      y actualiza el hit-testing multi-rectángulo vía SetWindowRgn.
    - Modo Mini (is_minimized): limpia SetWindowRgn y aplica SetBounds atómico de 120x120 px
      sin re-invocar configure_window_transparency().
    """
    if not dock_window:
        return
    with _dock_geometry_lock:
        try:
            hwnd = get_hwnd(dock_window)
            if is_minimized:
                scale = get_window_scale(dock_window)
                x_phys, y_phys, w_phys, h_phys = get_mini_physical_geometry(scale)
                if hwnd:
                    try:
                        ctypes.windll.user32.SetWindowRgn(hwnd, 0, True)
                    except Exception as ex_rgn:
                        logging.warning(f"[Win32] Error limpiando SetWindowRgn en mini: {ex_rgn}")
            else:
                _, _, _, scale = _get_window_monitor_info(None)
                x_phys, y_phys, w_phys, h_phys = get_dock_constant_canvas_physical_geometry(scale)

            needs_bounds_update = True
            if hwnd and not is_minimized:
                cur_rect = RECT()
                if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(cur_rect)):
                    cur_w = cur_rect.right - cur_rect.left
                    cur_h = cur_rect.bottom - cur_rect.top
                    if (
                        cur_rect.left == x_phys
                        and cur_rect.top == y_phys
                        and cur_w == w_phys
                        and cur_h == h_phys
                    ):
                        needs_bounds_update = False

            if needs_bounds_update:
                was_visible = _apply_winforms_bounds(dock_window, x_phys, y_phys, w_phys, h_phys, hide_during_resize=True)

                if hwnd:
                    SWP_FRAMECHANGED = 0x0020
                    swp_vis = SWP_SHOWWINDOW if was_visible else SWP_HIDEWINDOW
                    ctypes.windll.user32.SetWindowPos(
                        hwnd, HWND_TOPMOST,
                        x_phys, y_phys, w_phys, h_phys,
                        SWP_NOACTIVATE | swp_vis | SWP_FRAMECHANGED
                    )
                    if was_visible:
                        tbl = get_taskbar_list()
                        if tbl:
                            tbl.contents.lpVtbl.contents.DeleteTab(tbl, hwnd)
                configure_window_transparency(dock_window, force=True, recommit_webview=True)
                _schedule_post_resize_dwm_sync(dock_window)

            if not is_minimized and update_region:
                settings_active = bool(is_settings_open)
                update_dock_hit_region(has_left_module=has_left_module, settings_open=settings_active)
        except Exception as e:
            logging.warning(f"[Backend] Error ajustando geometría del dock: {e}")


def _schedule_post_resize_dwm_sync(window) -> None:
    """
    Re-sincroniza posición del controlador WebView2 y marco DWM tras el redimensionamiento
    asíncrono de swap-chain Chromium (60-220 ms post SetBounds en Dock <-> Mini).
    """
    if not window:
        return
    epoch_snapshot = _current_transition_epoch()
    for t_old in list(_post_resize_dwm_timers):
        try:
            t_old.cancel()
        except Exception:
            pass
    _post_resize_dwm_timers.clear()

    for delay in (0.08, 0.22):
        def _sync_step():
            if _akai_shutting_down or _current_transition_epoch() != epoch_snapshot:
                return
            configure_window_transparency(window, force=True, recommit_webview=False)
            if window is dock_window and not is_minimized and not is_standby:
                has_left = bool(current_left_module_html is not None and not is_expanded_open)
                update_dock_hit_region(has_left_module=has_left, settings_open=bool(is_settings_open))

        t = threading.Timer(delay, _sync_step)
        t.daemon = True
        _post_resize_dwm_timers.append(t)
        t.start()


def set_dock_hit_region(has_left_module: bool, update_region: bool = True):
    """Alias para set_dock_geometry_mode para mantener compatibilidad."""
    set_dock_geometry_mode(has_left_module, update_region=update_region)

# ==============================================================================
# BUCLE ASÍNCRONO DEL BACKEND
# ==============================================================================
class BackendAsyncLoop:
    def __init__(self):
        self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run, daemon=True, name="AkaiAsyncLoop")

    def _run(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def start(self):
        self._thread.start()

    def submit(self, coro):
        if not self.loop.is_running():
            return None
        return asyncio.run_coroutine_threadsafe(coro, self.loop)

    def run_sync(self, coro, timeout=5.0):
        future = self.submit(coro)
        if future:
            try:
                return future.result(timeout=timeout)
            except Exception as e:
                print(f"[BackendAsyncLoop] Error esperando resultado: {e}")
        return None

    def stop(self):
        if self.loop.is_running():
            self.loop.call_soon_threadsafe(self.loop.stop)

# ==============================================================================
# ESTADO GLOBAL DE SESIÓN Y GESTIÓN DE VENTANAS
# ==============================================================================
# Configuración de registro centralizado en logs/akai.log
_log_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "logs"))
os.makedirs(_log_dir, exist_ok=True)
_core_log_path = os.path.join(_log_dir, "akai.log")
logging.basicConfig(
    filename=_core_log_path,
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] [Core] %(message)s",
    encoding="utf-8"
)


class LiveConsoleBuffer:
    """Búfer circular en RAM para diagnóstico en vivo con coalescing por lotes (Spec 022)."""

    def __init__(self, maxlen: int = 400, max_line_chars: int = 1500) -> None:
        self.maxlen = maxlen
        self.max_line_chars = max_line_chars
        self._entries: collections.deque = collections.deque(maxlen=maxlen)
        self._pending_ui: collections.deque = collections.deque(maxlen=maxlen)
        self._lock = threading.Lock()
        self._ui_active: bool = False
        self._flush_timer: Optional[threading.Timer] = None
        self._emit_state = threading.local()
        self._next_id: int = 1
        self._last_key: Optional[Tuple[str, str]] = None
        self._last_ts: float = 0.0

    def is_in_emit(self) -> bool:
        return bool(getattr(self._emit_state, "in_emit", False))

    def record(self, level: str, text: str) -> None:
        if self.is_in_emit():
            return
        try:
            text_str = str(text).rstrip("\r\n")
            if not text_str.strip():
                return
            if len(text_str) > self.max_line_chars:
                text_str = text_str[:self.max_line_chars - 3] + "..."

            norm_level = level if level in ("INFO", "WARNING", "ERROR") else "INFO"
            now_mono = time.monotonic()
            dedup_key = (norm_level, text_str)

            with self._lock:
                if self._last_key == dedup_key and (now_mono - self._last_ts) <= 0.08:
                    return
                self._last_key = dedup_key
                self._last_ts = now_mono

                entry = {
                    "id": self._next_id,
                    "ts": datetime.now().strftime("%H:%M:%S"),
                    "level": norm_level,
                    "text": text_str,
                }
                self._next_id += 1
                self._entries.append(entry)

                if self._ui_active:
                    self._pending_ui.append(entry)
                    if self._flush_timer is None:
                        timer = threading.Timer(0.05, self._flush_pending_to_ui)
                        timer.daemon = True
                        self._flush_timer = timer
                        timer.start()
        except Exception:
            pass

    def get_entries(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._entries)

    def activate_and_get_entries(self) -> List[Dict[str, Any]]:
        with self._lock:
            self._ui_active = True
            self._pending_ui.clear()
            if self._flush_timer is not None:
                try:
                    self._flush_timer.cancel()
                except Exception:
                    pass
                self._flush_timer = None
            return list(self._entries)

    def set_ui_active(self, active: bool) -> None:
        with self._lock:
            self._ui_active = bool(active)
            if not self._ui_active:
                self._pending_ui.clear()
                if self._flush_timer is not None:
                    try:
                        self._flush_timer.cancel()
                    except Exception:
                        pass
                    self._flush_timer = None

    def _flush_pending_to_ui(self) -> None:
        with self._lock:
            self._flush_timer = None
            if not self._ui_active or not self._pending_ui:
                self._pending_ui.clear()
                return
            batch = list(self._pending_ui)
            self._pending_ui.clear()

        if not expanded_window or not is_expanded_open or expanded_window_mode != "console":
            return

        self._emit_state.in_emit = True
        try:
            payload = json.dumps(batch)
            expanded_window.evaluate_js(
                f"if(typeof window.appendConsoleEntries === 'function') window.appendConsoleEntries({payload});"
            )
        except Exception:
            pass
        finally:
            self._emit_state.in_emit = False


class _StreamTee:
    """Interceptor no destructivo de stdout/stderr seguro cuando son None bajo pythonw.exe."""

    _WARN_RE = re.compile(r"\[WARNING\]|\bWARN(?:ING)?\b", re.IGNORECASE)

    def __init__(self, original_stream: Any, console_buffer: LiveConsoleBuffer, default_level: str = "INFO") -> None:
        self._orig = original_stream
        self._buffer = console_buffer
        self._default_level = default_level
        self._lock = threading.Lock()
        self._line_buf = ""
        self.encoding = getattr(original_stream, "encoding", None) or "utf-8"
        self.errors = getattr(original_stream, "errors", None) or "replace"

    def _classify_level(self, line: str) -> str:
        upper = line.upper()
        if self._default_level == "ERROR" or "[ERROR]" in upper or "[CRITICAL]" in upper or "TRACEBACK" in upper:
            return "ERROR"
        if self._WARN_RE.search(line):
            return "WARNING"
        return "INFO"

    def write(self, data: Any) -> int:
        if data is None:
            return 0
        text = data if isinstance(data, str) else str(data)
        if self._orig is not None:
            try:
                self._orig.write(text)
            except Exception:
                pass

        if not text or self._buffer.is_in_emit():
            return len(text)

        lines_to_emit: List[str] = []
        with self._lock:
            self._line_buf += text.replace("\r\n", "\n").replace("\r", "\n")
            while "\n" in self._line_buf:
                line, rest = self._line_buf.split("\n", 1)
                self._line_buf = rest
                if line.strip():
                    lines_to_emit.append(line)
            if len(self._line_buf) > self._buffer.max_line_chars:
                lines_to_emit.append(self._line_buf[:self._buffer.max_line_chars])
                self._line_buf = ""

        for line in lines_to_emit:
            self._buffer.record(self._classify_level(line), line)
        return len(text)

    def writelines(self, lines: Any) -> None:
        for line in lines:
            self.write(line)

    def flush(self) -> None:
        if self._orig is not None:
            try:
                self._orig.flush()
            except Exception:
                pass

    def isatty(self) -> bool:
        if self._orig is not None:
            try:
                return bool(self._orig.isatty())
            except Exception:
                return False
        return False

    def writable(self) -> bool:
        return True

    def readable(self) -> bool:
        return False

    def fileno(self) -> int:
        if self._orig is not None:
            return self._orig.fileno()
        raise io.UnsupportedOperation("fileno")

    def __getattr__(self, name: str) -> Any:
        if self._orig is not None:
            return getattr(self._orig, name)
        raise AttributeError(name)


class _ConsoleLogHandler(logging.Handler):
    """Handler paralelo de logging en RAM que preserva intacto el FileHandler de logs/akai.log."""

    def __init__(self, console_buffer: LiveConsoleBuffer) -> None:
        super().__init__(level=logging.INFO)
        self._buffer = console_buffer
        self.setFormatter(logging.Formatter("[%(levelname)s] [%(name)s] %(message)s"))

    def emit(self, record: logging.LogRecord) -> None:
        if self._buffer.is_in_emit():
            return
        try:
            if record.levelno >= logging.ERROR:
                level = "ERROR"
            elif record.levelno >= logging.WARNING:
                level = "WARNING"
            else:
                level = "INFO"
            msg = self.format(record)
            self._buffer.record(level, msg)
        except Exception:
            pass


live_console_buffer = LiveConsoleBuffer(maxlen=400, max_line_chars=1500)
_console_log_handler = _ConsoleLogHandler(live_console_buffer)
logging.getLogger().addHandler(_console_log_handler)
if not isinstance(sys.stdout, _StreamTee):
    sys.stdout = _StreamTee(sys.stdout, live_console_buffer, default_level="INFO")
if not isinstance(sys.stderr, _StreamTee):
    sys.stderr = _StreamTee(sys.stderr, live_console_buffer, default_level="ERROR")

global_interaction_id = 0
current_command_task = None
daemon_instance: AntigravityDaemon = None
audio_engine_instance: AudioEngine = None
search_engine_instance: SearchEngine = None
instant_ack_speaker: InstantAckSpeaker = None
fast_path_router: FastPathRouter = None
cached_acks_manager: CachedAcksManager = None
quota_monitor: QuotaMonitor = QuotaMonitor()
backend_async_loop = BackendAsyncLoop()

dock_window: webview.Window = None
expanded_window: webview.Window = None
tray_manager_instance: TrayManager = None
single_instance_manager: SingleInstanceManager = None

is_standby = True
is_minimized = False
is_expanded_open = False
expanded_window_mode: str = "content"
console_active_tab: str = "all"
is_settings_open: bool = False
current_engine_status: str = "STANDBY"
current_voice_volume: float = 1.0
is_replay_playing: bool = False
current_mic_lock_enabled: bool = True
current_mic_lock_exclusions: List[str] = []
is_mic_in_use_locked: bool = False
mic_lock_app_name: str = ""
media_controller_instance: Optional[MediaController] = None
current_media_lock_enabled: bool = True
current_media_duck_volume: float = DEFAULT_MEDIA_DUCK_VOLUME
current_media_exclusions: List[str] = []
is_media_locked: bool = False
media_lock_mode: str = "none"
media_lock_app_name: str = ""
_akai_shutting_down: bool = False
_voice_volume_lock = threading.Lock()
_mic_lock_config_lock = threading.Lock()
_media_lock_config_lock = threading.Lock()
_dock_geometry_lock = threading.Lock()
_ui_scale_lock = threading.Lock()
current_requested_ui_scale: float = _uis.DEFAULT_UI_SCALE
current_effective_dock_scale: float = _uis.DEFAULT_UI_SCALE
current_effective_mini_scale: float = _uis.DEFAULT_UI_SCALE
current_effective_expanded_scale: float = _uis.DEFAULT_UI_SCALE
_transition_lock = threading.Lock()
_transition_epoch: int = 0
_committed_mini_epoch: int = 0
_committed_restore_epoch: int = 0
_region_contract_timer: Optional[threading.Timer] = None
current_left_module_html = None
last_espera_respuesta = False


def _next_transition_epoch() -> int:
    global _transition_epoch
    with _transition_lock:
        _transition_epoch += 1
        return _transition_epoch


def _current_transition_epoch() -> int:
    with _transition_lock:
        return _transition_epoch


def _schedule_dock_hit_region_sync(delay_sec: float = 0.34) -> None:
    """Contrae o resincroniza la región Win32 tras concluir una animación CSS de cierre."""
    global _region_contract_timer
    epoch_snapshot = _current_transition_epoch()
    with _transition_lock:
        if _region_contract_timer is not None:
            try:
                _region_contract_timer.cancel()
            except Exception:
                pass
            _region_contract_timer = None

        def _run_sync():
            if _current_transition_epoch() != epoch_snapshot:
                return
            if is_minimized or is_standby:
                return
            has_left = bool(current_left_module_html is not None and not is_expanded_open)
            update_dock_hit_region(has_left_module=has_left, settings_open=bool(is_settings_open))

        timer = threading.Timer(delay_sec, _run_sync)
        timer.daemon = True
        _region_contract_timer = timer
        timer.start()


def _format_engine_status_label(
    status: str,
    fallback_active: bool = False,
    mic_locked: bool = False,
    mic_app: str = "",
) -> str:
    """Traduce el estado operativo del núcleo a una etiqueta compacta legible en el panel modular."""
    norm = (status or "STANDBY").upper()
    if mic_locked and norm in ("STANDBY", "WAITING", "FALLBACK"):
        clean_app = (mic_app or "").strip()
        if clean_app:
            if len(clean_app) > 18:
                clean_app = clean_app[:17].rstrip() + "…"
            return f"Pausado · {clean_app}"
        return "Pausado (micrófono en uso)"
    if fallback_active and norm in ("STANDBY", "WAITING", "FALLBACK"):
        return "Modo contingencia [Alexa]"
    labels = {
        "STANDBY": "En espera (reposo)",
        "WAITING": "En espera",
        "LISTENING": "Escuchando...",
        "THINKING": "Procesando...",
        "SPEAKING": "Hablando...",
        "REASONING_HIGH": "Razonamiento avanzado",
        "FALLBACK": "Modo contingencia [Alexa]",
    }
    return labels.get(norm, "En espera")


def sanitize_mic_in_use_lock_enabled(raw_value: Any) -> bool:
    """Valida mic_in_use_lock_enabled como booleano estricto (default True)."""
    if isinstance(raw_value, bool):
        return raw_value
    logging.warning(f"[MicLock] Valor inválido para mic_in_use_lock_enabled ({raw_value!r}); usando True por defecto.")
    return True


def sanitize_mic_in_use_lock_exclusions(raw_value: Any) -> List[str]:
    """Valida mic_in_use_lock_exclusions como lista de cadenas limpias sin duplicados."""
    if not isinstance(raw_value, list):
        if raw_value is not None:
            logging.warning(f"[MicLock] Valor inválido para mic_in_use_lock_exclusions ({raw_value!r}); usando [] por defecto.")
        return []
    cleaned: List[str] = []
    seen: Set[str] = set()
    for item in raw_value:
        if isinstance(item, str):
            trimmed = item.strip()
            if trimmed and trimmed.lower() not in seen:
                seen.add(trimmed.lower())
                cleaned.append(trimmed)
    return cleaned


def _push_mic_lock_state_to_ui() -> None:
    """Sincroniza el estado visual de Mic-In-Use Lock con el Dock PyWebView."""
    if not dock_window:
        return
    try:
        js = (
            "if(typeof window.setMicInUseLockState === 'function') "
            f"window.setMicInUseLockState({json.dumps(bool(current_mic_lock_enabled))}, "
            f"{json.dumps(bool(is_mic_in_use_locked))}, "
            f"{json.dumps(str(mic_lock_app_name or ''))});"
        )
        dock_window.evaluate_js(js)
    except Exception as exc:
        logging.debug(f"[MicLock] Error sincronizando UI del Dock: {exc}")


def _sync_idle_tray_and_mic_lock_status() -> None:
    """Actualiza el tooltip del System Tray cuando Akai está en reposo/espera, respetando el candado de micrófono."""
    if not tray_manager_instance:
        return
    if current_engine_status not in ("STANDBY", "WAITING", "FALLBACK"):
        return
    if is_mic_in_use_locked:
        tray_manager_instance.update_status("Pausado (micrófono en uso)")
    elif is_minimized and not is_standby:
        tray_manager_instance.update_status("MINI_MODE")
    else:
        tray_manager_instance.update_status("STANDBY" if is_standby else "LISTENING")


def on_mic_in_use_lock_changed(locked: bool, app_name: str) -> None:
    """Callback invocado por AudioEngine cuando el micrófono entra o sale de pausa automática."""
    global is_mic_in_use_locked, mic_lock_app_name
    clean_locked = bool(locked)
    clean_app = (app_name or "").strip() if clean_locked else ""
    changed = (is_mic_in_use_locked != clean_locked) or (mic_lock_app_name != clean_app)
    is_mic_in_use_locked = clean_locked
    mic_lock_app_name = clean_app
    if changed:
        if clean_locked:
            msg = f"[MicLock] Escucha pasiva pausada (micrófono en uso por '{clean_app or 'otra aplicación'}')."
        else:
            msg = "[MicLock] Micrófono libre; escucha pasiva reanudada."
        print(msg)
        logging.info(msg)
    _sync_idle_tray_and_mic_lock_status()
    _push_mic_lock_state_to_ui()


def _push_media_lock_state_to_ui() -> None:
    """Sincroniza el estado visual de Auto-pausa media con el Dock PyWebView."""
    if _akai_shutting_down or not dock_window:
        return
    try:
        js = (
            "if(typeof window.setMediaLockState === 'function') "
            f"window.setMediaLockState({json.dumps(bool(current_media_lock_enabled))}, "
            f"{json.dumps(bool(is_media_locked))}, "
            f"{json.dumps(str(media_lock_mode or 'none'))}, "
            f"{json.dumps(str(media_lock_app_name or ''))});"
        )
        dock_window.evaluate_js(js)
    except Exception as exc:
        logging.debug(f"[MediaLock] Error sincronizando UI del Dock: {exc}")


def _parse_ipc_bool(value: Any) -> bool:
    """Convierte valores booleanos/texto/numéricos provenientes de JS IPC de forma segura."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() not in ("false", "0", "no", "off", "")
    return bool(value)


def _build_routines_catalog_payload() -> Dict[str, Any]:
    """Construye el payload en vivo del catálogo de rutinas y salud de sus pasos (0 tokens)."""
    if not fast_path_router:
        return {
            "ok": False,
            "module_enabled": True,
            "routines_total": 0,
            "routines_active": 0,
            "routines_warnings": 0,
            "routines": [],
        }
    try:
        fast_path_router.scene_manager.reload_if_changed()
        known_scenes = set(fast_path_router.scene_manager.get_scenes().keys())
        audio_cache_dir = fast_path_router.audio_cache.cache_dir
        catalog = fast_path_router.config_manager.get_routines_catalog(
            known_scenes=known_scenes,
            audio_cache_dir=audio_cache_dir,
        )
        return {"ok": True, **catalog}
    except Exception as exc:
        logging.warning(f"[FastPath] Error construyendo catálogo de rutinas: {exc}")
        return {
            "ok": False,
            "module_enabled": True,
            "routines_total": 0,
            "routines_active": 0,
            "routines_warnings": 0,
            "routines": [],
        }


def _push_routines_catalog_to_expanded() -> None:
    """Sincroniza el catálogo de rutinas en expanded_window si la Consola está abierta."""
    if _akai_shutting_down or not expanded_window or not is_expanded_open or expanded_window_mode != "console":
        return
    try:
        payload = _build_routines_catalog_payload()
        js = (
            "if(typeof window.setRoutinesCatalog === 'function') "
            f"window.setRoutinesCatalog({json.dumps(payload, ensure_ascii=False)});"
        )
        expanded_window.evaluate_js(js)
    except Exception as exc:
        logging.debug(f"[FastPath] Error sincronizando catálogo de rutinas en UI expandida: {exc}")


def _push_fastpath_state_to_ui() -> None:
    """Sincroniza el estado de módulos Fast-Path y rutinas con Dock y Ventana Expandida."""
    if _akai_shutting_down or not fast_path_router:
        return
    if dock_window:
        try:
            fast_path_router.config_manager.reload_if_changed()
            summary = fast_path_router.config_manager.get_ui_summary()
            payload = {"ok": True, **summary}
            js = (
                "if(typeof window.setFastPathState === 'function') "
                f"window.setFastPathState({json.dumps(payload, ensure_ascii=False)});"
            )
            dock_window.evaluate_js(js)
        except Exception as exc:
            logging.debug(f"[FastPath] Error sincronizando UI del Dock: {exc}")
    _push_routines_catalog_to_expanded()


def _on_media_hold_changed(enabled: bool, active: bool, mode: str, app_name: str) -> None:
    """Callback invocado por MediaController cuando cambia el estado de retención multimedia."""
    global current_media_lock_enabled, is_media_locked, media_lock_mode, media_lock_app_name
    current_media_lock_enabled = bool(enabled)
    is_media_locked = bool(enabled and active)
    media_lock_mode = str(mode or "none") if is_media_locked else "none"
    media_lock_app_name = (app_name or "").strip() if is_media_locked else ""
    _push_media_lock_state_to_ui()


def acquire_media_hold(reason: str = "") -> None:
    """Pausa o atenúa sesiones multimedia externas durante escucha o locución de Akai."""
    if not media_controller_instance:
        return
    try:
        media_controller_instance.acquire_hold(reason)
    except Exception as exc:
        logging.debug(f"[MediaLock] Error en acquire_media_hold({reason}): {exc}")


def release_media_hold(reason: str = "", immediate: bool = False) -> None:
    """Restaura sesiones multimedia pausadas/atenuadas por Akai de forma idempotente."""
    if not media_controller_instance:
        return
    try:
        media_controller_instance.release_hold(reason, immediate=immediate)
    except Exception as exc:
        logging.debug(f"[MediaLock] Error en release_media_hold({reason}): {exc}")


def sanitize_voice_volume(raw_value: Any, apply_startup_floor: bool = False) -> float:
    """Valida y acota el volumen de voz al rango [0.0, 1.0] (2 decimales), con suelo audible opcional de 0.20."""
    val = 1.0
    if isinstance(raw_value, bool) or raw_value is None:
        logging.warning(f"[AudioVolume] Valor inválido para voice_volume ({raw_value!r}); usando 1.0 por defecto.")
        val = 1.0
    else:
        try:
            parsed = float(raw_value)
            if not math.isfinite(parsed):
                logging.warning(f"[AudioVolume] Valor no finito para voice_volume ({raw_value!r}); usando 1.0 por defecto.")
                val = 1.0
            else:
                if parsed < 0.0 or parsed > 1.0:
                    logging.warning(f"[AudioVolume] voice_volume fuera de rango ({parsed}); acotando a [0.0, 1.0].")
                val = max(0.0, min(1.0, parsed))
        except (TypeError, ValueError):
            logging.warning(f"[AudioVolume] Tipo/valor corrupto para voice_volume ({raw_value!r}); usando 1.0 por defecto.")
            val = 1.0

    val = round(val, 2)
    if val == 0.0:
        val = 0.0
    if apply_startup_floor and val <= 0.0:
        return 0.20
    return val

DEFAULT_MAX_DICTATION_SEGMENTS = 15

def sanitize_max_dictation_segments(raw_value: Any) -> int:
    """Valida max_dictation_segments (0 = ilimitado, entero >= 1 = límite). Sanea valores corruptos a 15."""
    if isinstance(raw_value, bool) or raw_value is None:
        logging.warning(
            f"[Dictation] Valor inválido para max_dictation_segments ({raw_value!r}); "
            f"usando {DEFAULT_MAX_DICTATION_SEGMENTS} por defecto."
        )
        return DEFAULT_MAX_DICTATION_SEGMENTS

    if isinstance(raw_value, int):
        parsed_int = raw_value
    elif isinstance(raw_value, float):
        if not math.isfinite(raw_value) or not raw_value.is_integer():
            logging.warning(
                f"[Dictation] Valor float inválido para max_dictation_segments ({raw_value!r}); "
                f"usando {DEFAULT_MAX_DICTATION_SEGMENTS} por defecto."
            )
            return DEFAULT_MAX_DICTATION_SEGMENTS
        parsed_int = int(raw_value)
    elif isinstance(raw_value, str):
        stripped = raw_value.strip()
        if not stripped:
            logging.warning(
                f"[Dictation] Valor vacío para max_dictation_segments ({raw_value!r}); "
                f"usando {DEFAULT_MAX_DICTATION_SEGMENTS} por defecto."
            )
            return DEFAULT_MAX_DICTATION_SEGMENTS
        try:
            parsed_int = int(stripped)
        except ValueError:
            logging.warning(
                f"[Dictation] Valor no numérico para max_dictation_segments ({raw_value!r}); "
                f"usando {DEFAULT_MAX_DICTATION_SEGMENTS} por defecto."
            )
            return DEFAULT_MAX_DICTATION_SEGMENTS
    else:
        logging.warning(
            f"[Dictation] Tipo inválido para max_dictation_segments ({raw_value!r}); "
            f"usando {DEFAULT_MAX_DICTATION_SEGMENTS} por defecto."
        )
        return DEFAULT_MAX_DICTATION_SEGMENTS

    if parsed_int < 0:
        logging.warning(
            f"[Dictation] max_dictation_segments negativo ({parsed_int}); "
            f"usando {DEFAULT_MAX_DICTATION_SEGMENTS} por defecto."
        )
        return DEFAULT_MAX_DICTATION_SEGMENTS

    return parsed_int

# Estado de Onboarding / Primera Ejecución (Spec 020)
onboarding_pending: bool = False
_onboarding_in_progress: bool = False
_onboarding_lock = threading.Lock()
_dock_loaded_event = threading.Event()

# Memoria de sesión del Mini-Visualizador (RF-21)
session_mini_state = {
    "x": None,
    "y": None,
    "has_custom_position": False
}
_is_dragging_mini = False
_last_drag_mini_time = 0.0

# Control de Audio Dual y Secuenciador Anti-Colisión (Spec 009)
ack_audio_playing = False
ack_finished_event: asyncio.Event = None
_pending_ack_release_id: int = 0
_dictation_prompt_done_event = threading.Event()
_dictation_prompt_done_event.set()

def sanitize_orb_text(text: str, max_chars: int = 60) -> str:
    """Truncamiento defensivo para el orbe de estado (≤ 60 caracteres) con elipsis (RF-5, RNF-5)."""
    if not text:
        return ""
    clean = re.sub(r'[\r\n\t]+', ' ', str(text)).strip()
    clean = clean.strip('"\'`')
    if len(clean) > max_chars:
        return clean[:max_chars - 3].rstrip() + "..."
    return clean

# ==============================================================================
# MODO DE RAZONAMIENTO EXTENDIDO (Spec 014 - Extended Reasoning)
# ==============================================================================
current_reasoning_mode = "LOW"
awaiting_reasoning_confirmation = False
pending_reasoning_instruction: Optional[str] = None
awaiting_shutdown_confirmation = False
pending_fast_path_intent: Optional[str] = None

REASONING_PATTERNS = [
    # 1. Razonamiento / Pensamiento avanzado, extendido o profundo
    r'\b(razonamiento|pensamiento)\s+(avanzad[ao]|extendid[ao]|profund[ao])\b',
    r'\bcon\s+(razonamiento|pensamiento)\s+(avanzad[ao]|extendid[ao]|profund[ao])\b',
    r'\bactiva\s+(el\s+)?(razonamiento|pensamiento)\s+(avanzad[ao]|extendid[ao]|profund[ao])\b',
    r'\b(usa|utiliza|activa|ponte\s+en)\s+(el\s+)?(razonamiento|pensamiento)\s+(avanzad[ao]|extendid[ao]|profund[ao])\b',

    # 2. Modo razonamiento / inteligencia / avanzado / extendido / profundo / high / deep focus
    r'\bmodo\s+(de\s+)?(razonamiento|pensamiento)(\s+(avanzad[ao]|extendid[ao]|profund[ao]|high))?\b',
    r'\bmodo\s+(de\s+)?inteligencia(\s+(avanzad[ao]|extendid[ao]|profund[ao]|high))?\b',
    r'\bmodo\s+(avanzad[ao]|extendid[ao]|profund[ao]|high)\b',
    r'\b(modo\s+)?deep\s+focus\b',

    # 3. Inteligencia avanzada / extendida / profunda
    r'\binteligencia\s+(avanzad[ao]|extendid[ao]|profund[ao])\b',

    # 4. Modelos y alias técnicos (Gemini Flash High, Gemini 3.8 Flash High, Flash High, Gemini High)
    r'\b(modo\s+)?(gemini\s+)?(flash\s+)?(3\.8\s+)?high\b',
    r'\b(modo\s+)?(gemini\s+)?(3\.8\s+)?(flash\s+)?high\b',
    r'\b(modo\s+)?flash\s+(3\.8\s+)?high\b',

    # 5. Máximo nivel / al máximo / elevación cognitiva
    r'\b(mayor|maxim[ao])\s+(nivel\s+de\s+)?(inteligencia|razonamiento|pensamiento)\b',
    r'\b(inteligencia|razonamiento|pensamiento)\s+al\s+maxim[ao]\b',
    r'\beleva\s+(el\s+|tu\s+)?(razonamiento|pensamiento|nivel)\b',

    # 6. Verbos analíticos profundos (con o sin pronombres enclíticos)
    r'\banaliza(lo|la)?(\s+\w+)?\s+a\s+fondo\b',
    r'\bpiensa(lo|la)?(\s+\w+)?\s+(muy\s+bien|a\s+fondo)\b',
    r'\brazona(lo|la)?(\s+\w+)?\s+a\s+fondo\b'
]
_COMPILED_REASONING_RE = [re.compile(p, re.IGNORECASE) for p in REASONING_PATTERNS]

def detect_reasoning_intent(texto: str) -> bool:
    """
    Pre-filtro léxico síncrono determinista (< 2 ms) para clasificar intenciones
    de elevación a razonamiento avanzado/extendido (RF-1, RF-2, RNF-3).
    """
    if not texto:
        return False
    clean = unicodedata.normalize('NFKD', texto).encode('ASCII', 'ignore').decode('utf-8').lower()
    return any(rx.search(clean) for rx in _COMPILED_REASONING_RE)

AFFIRMATIVE_KEYWORDS = [
    'si', 'claro', 'por favor', 'porfa', 'continua', 'continualo',
    'dale', 'adelante', 'procede', 'hazlo', 'seguro', 'obvio',
    'correcto', 'siguiente paso'
]
AFFIRMATIVE_REGEX = re.compile(
    r'^\s*(?:' + '|'.join(re.escape(w) for w in AFFIRMATIVE_KEYWORDS) + r')(?:\b|\s*[,;.-]?\s*)',
    re.IGNORECASE
)
NEGATIVE_KEYWORDS = {'no', 'dejalo', 'dejalo ahi', 'para', 'asi esta bien', 'cancela', 'cerrar', 'cierrate'}

def is_affirmative_confirmation(texto: str) -> Tuple[bool, Optional[str]]:
    """
    Clasifica si la respuesta del usuario ante una pregunta multi-paso confirma
    continuar en razonamiento avanzado y extrae órdenes secundarias compuestas (RF-11, RF-12).
    Retorna (is_affirmative, secondary_instruction_or_none).
    """
    if not texto:
        return False, None
    clean = unicodedata.normalize('NFKD', texto).encode('ASCII', 'ignore').decode('utf-8').strip()
    match = AFFIRMATIVE_REGEX.search(clean)
    if not match:
        return False, None

    remainder = clean[match.end():].strip()
    if remainder and len(remainder.split()) >= 1:
        remainder = re.sub(r'^(?:,\s*|;\s*|\s*y\s+|\s*entonces\s+)', '', remainder, flags=re.IGNORECASE).strip()
        if remainder:
            return True, remainder
    return True, None

def set_deep_focus_ui(enabled: bool):
    """Sincroniza la clase .dock-deep-focus en Dock y Ventana Grande (RF-13, RF-14)."""
    js_call = f"if(typeof window.setDeepFocus === 'function') window.setDeepFocus({str(enabled).lower()});"
    try:
        if dock_window:
            dock_window.evaluate_js(js_call)
        if expanded_window:
            expanded_window.evaluate_js(js_call)
    except Exception as e:
        print(f"[Backend] Error sincronizando Deep Focus en UI: {e}")

# Memoria espacial de sesión (RF-17, RF-18)
session_expanded_state = {
    "x": None,
    "y": None,
    "width": 860,
    "height": 520,
    "has_custom_geometry": False
}

# Control de arrastre y redimensionamiento Win32
_is_dragging = False
_is_resizing = False
_drag_cancelled = False

# ==============================================================================
# PARSER DE MARKDOWN ENRIQUECIDO (Delegado a markdown_parser.py - Spec 030)
# ==============================================================================
def parse_markdown_to_html(md_text: str) -> str:
    """Convierte Markdown enriquecido y LaTeX a HTML seguro para PyWebView."""
    return _parse_markdown_to_html(md_text)

# ==============================================================================
# HILOS DE CONTROL WIN32 PARA ARRASTRE Y REDIMENSIONAMIENTO (RF-15, RF-16)
# ==============================================================================
def _drag_expanded_thread():
    global _is_dragging, _drag_cancelled
    if _is_dragging or not expanded_window:
        return
    _is_dragging = True
    _drag_cancelled = False

    hwnd = get_hwnd(expanded_window)
    if not hwnd:
        _is_dragging = False
        return

    pt_start = POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt_start))

    rect = RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
    win_start_x = rect.left
    win_start_y = rect.top
    win_w = rect.right - rect.left
    win_h = rect.bottom - rect.top

    current_x = win_start_x
    current_y = win_start_y

    while (ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000) and not _drag_cancelled:
        pt_curr = POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt_curr))
        dx = pt_curr.x - pt_start.x
        dy = pt_curr.y - pt_start.y
        new_x = win_start_x + dx
        new_y = win_start_y + dy

        if new_x != current_x or new_y != current_y:
            current_x = new_x
            current_y = new_y
            ctypes.windll.user32.SetWindowPos(hwnd, HWND_TOPMOST, new_x, new_y, win_w, win_h, SWP_NOACTIVATE)
        time.sleep(0.008)  # ~120 FPS

    session_expanded_state["x"] = current_x
    session_expanded_state["y"] = current_y
    session_expanded_state["has_custom_geometry"] = True
    _uis.save_expanded_spatial_memory(session_expanded_state, repo_root=_REPO_ROOT)
    _is_dragging = False

def _resize_expanded_thread(direction: str):
    global _is_resizing, _drag_cancelled
    if _is_resizing or not expanded_window:
        return
    _is_resizing = True
    _drag_cancelled = False

    hwnd = get_hwnd(expanded_window)
    if not hwnd:
        _is_resizing = False
        return

    pt_start = POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt_start))

    rect = RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
    start_x = rect.left
    start_y = rect.top
    start_w = rect.right - rect.left
    start_h = rect.bottom - rect.top

    dpi_scale = get_window_scale(expanded_window)
    eff_scale = current_effective_expanded_scale
    phys_scale = dpi_scale * eff_scale
    min_w = max(1, int(round(480 * phys_scale)))
    min_h = max(1, int(round(320 * phys_scale)))

    current_x, current_y, current_w, current_h = start_x, start_y, start_w, start_h

    while (ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000) and not _drag_cancelled:
        pt_curr = POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt_curr))
        dx = pt_curr.x - pt_start.x
        dy = pt_curr.y - pt_start.y

        new_x = start_x
        new_y = start_y
        new_w = start_w
        new_h = start_h

        if "e" in direction:
            new_w = max(min_w, start_w + dx)
        elif "w" in direction:
            proposed_w = start_w - dx
            if proposed_w >= min_w:
                new_w = proposed_w
                new_x = start_x + dx
            else:
                new_w = min_w
                new_x = start_x + (start_w - min_w)

        if "s" in direction:
            new_h = max(min_h, start_h + dy)
        elif "n" in direction:
            proposed_h = start_h - dy
            if proposed_h >= min_h:
                new_h = proposed_h
                new_y = start_y + dy
            else:
                new_h = min_h
                new_y = start_y + (start_h - min_h)

        if (new_x != current_x or new_y != current_y or 
            new_w != current_w or new_h != current_h):
            current_x, current_y, current_w, current_h = new_x, new_y, new_w, new_h
            ctypes.windll.user32.SetWindowPos(hwnd, HWND_TOPMOST, new_x, new_y, new_w, new_h, SWP_NOACTIVATE)

        time.sleep(0.008)

    base_w, base_h = _uis.normalize_expanded_logical_size(current_w, current_h, dpi_scale, eff_scale)
    session_expanded_state["x"] = current_x
    session_expanded_state["y"] = current_y
    session_expanded_state["width"] = base_w
    session_expanded_state["height"] = base_h
    session_expanded_state["has_custom_geometry"] = True
    _uis.save_expanded_spatial_memory(session_expanded_state, repo_root=_REPO_ROOT)
    _is_resizing = False

def _drag_mini_thread():
    """Hilo ligero a ~120 Hz para arrastre suave del Mini-Visualizador con Snap Magnético e histéresis multi-monitor (HF-007)."""
    global _is_dragging_mini, _drag_cancelled
    if _is_dragging_mini or not dock_window:
        return
    _is_dragging_mini = True
    _drag_cancelled = False

    hwnd = get_hwnd(dock_window)
    if not hwnd:
        _is_dragging_mini = False
        return

    pt_start = POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt_start))

    rect = RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
    win_start_x = rect.left
    win_start_y = rect.top
    win_w = rect.right - rect.left
    win_h = rect.bottom - rect.top

    current_x = win_start_x
    current_y = win_start_y

    SM_XVIRTUALSCREEN = 76
    SM_YVIRTUALSCREEN = 77
    SM_CXVIRTUALSCREEN = 78
    SM_CYVIRTUALSCREEN = 79
    v_left = ctypes.windll.user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    v_top = ctypes.windll.user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    v_width = ctypes.windll.user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
    v_height = ctypes.windll.user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
    v_right = v_left + v_width
    v_bottom = v_top + v_height

    min_x = v_left
    max_x = v_right - win_w
    min_y = v_top
    max_y = v_bottom - win_h

    phys_scale = get_window_scale(dock_window) * (current_effective_mini_scale or current_effective_dock_scale)
    active_snap_corner = None
    snap_anchor_x = 0
    snap_anchor_y = 0
    suppressed_corner = None

    while (ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000) and not _drag_cancelled:
        pt_curr = POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt_curr))
        raw_x = max(min_x, min(max_x, win_start_x + (pt_curr.x - pt_start.x)))
        raw_y = max(min_y, min(max_y, win_start_y + (pt_curr.y - pt_start.y)))
        work, _, _ = get_monitor_geometry(raw_x + win_w // 2, raw_y + win_h // 2)
        snap_res = _uis.compute_mini_snap_position(
            raw_x, raw_y, pt_curr.x, pt_curr.y, work, phys_scale,
            active_snap_corner, snap_anchor_x, snap_anchor_y, suppressed_corner,
        )
        new_x, new_y = snap_res.new_x, snap_res.new_y
        active_snap_corner = snap_res.active_snap_corner
        snap_anchor_x, snap_anchor_y = snap_res.snap_anchor_x, snap_res.snap_anchor_y
        suppressed_corner = snap_res.suppressed_corner

        if new_x != current_x or new_y != current_y:
            current_x, current_y = new_x, new_y
            ctypes.windll.user32.SetWindowPos(
                hwnd, HWND_TOPMOST, new_x, new_y, win_w, win_h,
                SWP_NOACTIVATE | SWP_SHOWWINDOW
            )
        time.sleep(0.008)

    session_mini_state["x"] = current_x
    session_mini_state["y"] = current_y
    session_mini_state["has_custom_position"] = True
    _uis.save_mini_spatial_memory(session_mini_state, repo_root=_REPO_ROOT)
    _is_dragging_mini = False
    _last_drag_mini_time = time.time()

    def _sync_loc(form):
        try:
            from System.Drawing import Point as _SysPt, Size as _SysSz
            form.MinimumSize = _SysSz(0, 0)
            form.Location = _SysPt(current_x, current_y)
            ctrl = _get_webview2_controller(getattr(getattr(form, "browser", None), "webview", None))
            if ctrl:
                ctrl.NotifyParentWindowPositionChanged()
        except Exception:
            pass
    _invoke_winforms_ui(dock_window, _sync_loc)

_CLIPBOARD_KERNEL32 = None
_CLIPBOARD_USER32 = None


def _get_clipboard_dlls():
    global _CLIPBOARD_KERNEL32, _CLIPBOARD_USER32
    if _CLIPBOARD_KERNEL32 is None or _CLIPBOARD_USER32 is None:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        u32 = ctypes.WinDLL("user32", use_last_error=True)

        u32.OpenClipboard.argtypes = [wintypes.HWND]
        u32.OpenClipboard.restype = wintypes.BOOL
        u32.EmptyClipboard.argtypes = []
        u32.EmptyClipboard.restype = wintypes.BOOL
        u32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        u32.SetClipboardData.restype = wintypes.HANDLE
        u32.CloseClipboard.argtypes = []
        u32.CloseClipboard.restype = wintypes.BOOL

        k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        k32.GlobalAlloc.restype = wintypes.HGLOBAL
        k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        k32.GlobalLock.restype = wintypes.LPVOID
        k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        k32.GlobalUnlock.restype = wintypes.BOOL
        k32.GlobalFree.argtypes = [wintypes.HGLOBAL]
        k32.GlobalFree.restype = wintypes.HGLOBAL

        _CLIPBOARD_KERNEL32 = k32
        _CLIPBOARD_USER32 = u32
    return _CLIPBOARD_KERNEL32, _CLIPBOARD_USER32


def _copy_unicode_to_win32_clipboard(text: str) -> bool:
    """Copia texto Unicode (UTF-16LE, CF_UNICODETEXT) al portapapeles Win32 de forma silenciosa."""
    try:
        CF_UNICODETEXT = 13
        GMEM_MOVEABLE = 0x0002
        kernel32, user32 = _get_clipboard_dlls()

        raw_text = "" if text is None else str(text)
        data = (raw_text + "\0").encode("utf-16-le")
        size_bytes = len(data)

        opened = False
        for _ in range(3):
            if user32.OpenClipboard(None):
                opened = True
                break
            time.sleep(0.01)
        if not opened:
            return False

        try:
            if not user32.EmptyClipboard():
                return False
            h_mem = kernel32.GlobalAlloc(GMEM_MOVEABLE, size_bytes)
            if not h_mem:
                return False
            ptr = kernel32.GlobalLock(h_mem)
            if not ptr:
                kernel32.GlobalFree(h_mem)
                return False
            try:
                ctypes.memmove(ptr, data, size_bytes)
            finally:
                kernel32.GlobalUnlock(h_mem)

            if not user32.SetClipboardData(CF_UNICODETEXT, h_mem):
                kernel32.GlobalFree(h_mem)
                return False
            return True
        finally:
            user32.CloseClipboard()
    except Exception:
        return False


def _show_expanded_window() -> None:
    """Muestra expanded_window restaurando su geometría base 1.0x y despejando el split del Dock."""
    global current_effective_expanded_scale
    if dock_window:
        dock_window.evaluate_js("if(typeof window.clearSplitView === 'function') window.clearSplitView();")
    _schedule_dock_hit_region_sync(0.33)

    exp_hwnd = get_hwnd(expanded_window)
    dock_work, _, _, _ = _get_window_monitor_info(None)
    fb_xy = (
        (session_expanded_state["x"], session_expanded_state["y"])
        if session_expanded_state.get("has_custom_geometry")
        and session_expanded_state.get("x") is not None
        and session_expanded_state.get("y") is not None
        else None
    )
    exp_work, _, _, exp_dpi = _get_window_monitor_info(expanded_window, fallback_coords=fb_xy)
    geom = _uis.compute_expanded_geometry(
        exp_work, exp_dpi, current_requested_ui_scale, session_expanded_state, dock_work_right=dock_work[2]
    )
    current_effective_expanded_scale = geom.effective_scale
    exp_x, exp_y, exp_w, exp_h = geom.x_phys, geom.y_phys, geom.w_phys, geom.h_phys
    if not session_expanded_state.get("has_custom_geometry"):
        session_expanded_state["x"] = exp_x
        session_expanded_state["y"] = exp_y

    if expanded_window:
        try:
            expanded_window.evaluate_js("if(typeof window.prepareEmerge === 'function') window.prepareEmerge();")
        except Exception:
            pass

    _apply_winforms_bounds(expanded_window, exp_x, exp_y, exp_w, exp_h)
    _apply_webview_zoom_factor(expanded_window, current_effective_expanded_scale)
    if exp_hwnd:
        ctypes.windll.user32.SetWindowPos(
            exp_hwnd, HWND_TOPMOST, exp_x, exp_y, exp_w, exp_h,
            SWP_NOACTIVATE | SWP_SHOWWINDOW
        )

    set_window_visible(expanded_window, True)
    if expanded_window:
        expanded_window.evaluate_js("if(typeof window.emergeFromTaskbar === 'function') window.emergeFromTaskbar();")


def _pause_expanded_tokens_timer() -> None:
    """Detiene el temporizador JS de cuenta regresiva en Tokens cuando la vista no está visible (Spec 023)."""
    if expanded_window:
        try:
            expanded_window.evaluate_js(
                "if(typeof window.pauseTokensTimer === 'function') window.pauseTokensTimer();"
            )
        except Exception:
            pass


def _push_tokens_snapshot_to_ui(snapshot: Dict[str, Any]) -> None:
    """Empuja instantánea de cuota actualizada si Tokens está visible en Consola (Spec 023)."""
    if (
        expanded_window
        and is_expanded_open
        and expanded_window_mode == "console"
        and console_active_tab == "tokens"
        and isinstance(snapshot, dict)
    ):
        try:
            expanded_window.evaluate_js(
                f"if(typeof window.updateTokensSnapshot === 'function') window.updateTokensSnapshot({json.dumps(snapshot)});"
            )
        except Exception:
            pass


# ==============================================================================
# API PYWEBVIEW COMPARTIDA
# ==============================================================================
def _open_console_internal_sync(target_tab: Optional[str] = None) -> bool:
    """Abre la Consola reutilizando expanded_window, con sub-pestaña opcional."""
    global is_expanded_open, is_settings_open, expanded_window_mode, console_active_tab
    if is_minimized or is_standby or not expanded_window:
        return False

    if target_tab in ("all", "warn", "tokens", "routines"):
        console_active_tab = target_tab

    was_open = is_expanded_open
    is_settings_open = False
    if dock_window:
        dock_window.evaluate_js("if(typeof window.setSettingsPanelOpen === 'function') window.setSettingsPanelOpen(false);")
        if was_open:
            dock_window.evaluate_js("if(typeof window.clearSplitView === 'function') window.clearSplitView();")
    if was_open:
        _schedule_dock_hit_region_sync(0.33)

    is_expanded_open = True
    expanded_window_mode = "console"
    entries = live_console_buffer.activate_and_get_entries()
    has_content = bool(current_left_module_html)

    try:
        expanded_window.evaluate_js(
            f"if(typeof window.enterConsoleMode === 'function') window.enterConsoleMode({json.dumps(entries)}, {json.dumps(has_content)}, {json.dumps(console_active_tab)});"
        )
        if console_active_tab == "routines":
            _push_routines_catalog_to_expanded()
    except Exception:
        pass

    if not was_open:
        _show_expanded_window()
    return True


class AkaiApi:
    def close_all(self):
        """Cierre de emergencia inmediato de todos los procesos y ventanas (RF-31)."""
        print("[Backend] Cierre de emergencia invocado (Escape). Finalizando Akai...")
        global _drag_cancelled, pending_fast_path_intent, awaiting_shutdown_confirmation, _akai_shutting_down
        _akai_shutting_down = True
        _drag_cancelled = True
        pending_fast_path_intent = None
        awaiting_shutdown_confirmation = False
        release_media_hold("close_all", immediate=True)
        try:
            if audio_engine_instance:
                audio_engine_instance.stop()
        except Exception:
            pass

        try:
            if daemon_instance and backend_async_loop.loop.is_running():
                backend_async_loop.run_sync(daemon_instance.stop(), timeout=1.5)
        except Exception:
            pass
        os._exit(0)

    def close_window(self):
        self.close_all()

    def open_file_or_url(self, target_path: str) -> bool:
        """Abre un archivo, carpeta o URL en la aplicación predeterminada de Windows (RF-OS)."""
        if not target_path:
            return False
        print(f"[Backend] Solicitud para abrir archivo/URL: {target_path}")
        logging.info(f"Solicitud para abrir archivo/URL: {target_path}")
        try:
            clean_path = target_path.strip()
            if clean_path.startswith("file:///"):
                clean_path = clean_path[8:]
            elif clean_path.startswith("file://"):
                clean_path = clean_path[7:]
            clean_path = urllib.parse.unquote(clean_path)
            clean_path = os.path.normpath(clean_path)

            if os.path.exists(clean_path):
                os.startfile(clean_path)
                return True
            elif target_path.startswith("http://") or target_path.startswith("https://"):
                import webbrowser
                webbrowser.open(target_path)
                return True
            else:
                os.startfile(clean_path)
                return True
        except Exception as e:
            print(f"[Backend] Error abriendo '{target_path}': {e}")
            logging.error(f"Error abriendo '{target_path}': {e}")
            return False

    def toggle_settings_panel(self) -> Dict[str, Any]:
        """Alterna el despliegue del panel modular superior en el Dock Compacto (Spec 021/029)."""
        global is_settings_open
        if is_minimized or is_standby:
            is_settings_open = False
            return self.get_settings_panel_state()
        is_settings_open = not is_settings_open
        has_left = bool(current_left_module_html is not None and not is_expanded_open)
        if is_settings_open:
            set_dock_geometry_mode(has_left_module=has_left, update_region=True)
        else:
            _schedule_dock_hit_region_sync(0.33)
        return self.get_settings_panel_state()

    def set_settings_panel_open(self, open_state: bool) -> Dict[str, Any]:
        """Setter idempotente del estado abierto/cerrado del panel modular superior (Spec 021/029)."""
        global is_settings_open
        if is_minimized or is_standby:
            is_settings_open = False
            return self.get_settings_panel_state()
        target = bool(open_state)
        if is_settings_open != target:
            is_settings_open = target
            has_left = bool(current_left_module_html is not None and not is_expanded_open)
            if is_settings_open:
                set_dock_geometry_mode(has_left_module=has_left, update_region=True)
            else:
                _schedule_dock_hit_region_sync(0.33)
        return self.get_settings_panel_state()

    def sync_dock_hit_region(self) -> bool:
        """Resincroniza manualmente la región SetWindowRgn tras animaciones de cierre CSS."""
        if is_minimized or is_standby:
            return False
        has_left = bool(current_left_module_html is not None and not is_expanded_open)
        update_dock_hit_region(has_left_module=has_left, settings_open=bool(is_settings_open))
        return True

    def get_settings_panel_state(self) -> Dict[str, Any]:
        """Retorna la instantánea de estado operativo y perfil cognitivo para el panel modular."""
        media_snapshot = (
            media_controller_instance.get_state_snapshot()
            if media_controller_instance
            else {
                "enabled": bool(current_media_lock_enabled),
                "active": bool(is_media_locked),
                "mode": str(media_lock_mode or "none"),
                "app": str(media_lock_app_name or ""),
            }
        )
        return {
            "open": bool(is_settings_open and not is_minimized and not is_standby),
            "reasoning_mode": current_reasoning_mode,
            "engine_status": current_engine_status,
            "status_label": _format_engine_status_label(
                current_engine_status, is_audio_fallback, is_mic_in_use_locked, mic_lock_app_name,
            ),
            "is_fallback": bool(is_audio_fallback),
            "fallback_reason": audio_fallback_reason or "",
            "voice_volume": current_voice_volume,
            "replay_active": bool(is_replay_playing),
            "mic_lock_enabled": bool(current_mic_lock_enabled),
            "mic_lock_active": bool(is_mic_in_use_locked),
            "mic_lock_app": str(mic_lock_app_name or ""),
            "media_lock_enabled": bool(media_snapshot["enabled"]),
            "media_lock_active": bool(media_snapshot["active"]),
            "media_lock_mode": str(media_snapshot["mode"]),
            "media_lock_app": str(media_snapshot["app"]),
            "fastpath": self.get_fastpath_state(),
            **build_settings_model_fields(current_reasoning_mode, _REPO_ROOT),
        }

    def get_fastpath_state(self) -> Dict[str, Any]:
        """Retorna el estado actual de los módulos Fast-Path y resumen de rutinas activas."""
        if not fast_path_router:
            return {
                "ok": False,
                "enabled_modules": {
                    "apps": True,
                    "datetime": True,
                    "weather": True,
                    "telemetry": True,
                    "lighting": True,
                    "display": True,
                    "routines": True,
                },
                "routines_total": 0,
                "routines_active": 0,
                "routine_names": [],
                "custom_apps_count": 0,
            }
        try:
            fast_path_router.config_manager.reload_if_changed()
            summary = fast_path_router.config_manager.get_ui_summary()
            return {"ok": True, **summary}
        except Exception as exc:
            logging.warning(f"[FastPath] Error obteniendo estado modular: {exc}")
            return {
                "ok": False,
                "enabled_modules": {
                    "apps": True,
                    "datetime": True,
                    "weather": True,
                    "telemetry": True,
                    "lighting": True,
                    "display": True,
                    "routines": True,
                },
                "routines_total": 0,
                "routines_active": 0,
                "routine_names": [],
                "custom_apps_count": 0,
            }

    def toggle_fastpath_module(self, module_name: str, enabled: Any) -> Dict[str, Any]:
        """Conmuta en caliente un módulo Fast-Path y persiste atómicamente en fast_path_config.json."""
        sanitized = _parse_ipc_bool(enabled)
        clean_name = str(module_name or "").strip().lower()
        if not fast_path_router:
            return {
                "ok": False,
                "error": "Fast-Path Router no inicializado",
                "fastpath": self.get_fastpath_state(),
            }

        try:
            summary = fast_path_router.config_manager.toggle_module(clean_name, sanitized)
            _push_fastpath_state_to_ui()
            logging.info(f"[FastPath] Módulo '{clean_name}' {'activado' if sanitized else 'desactivado'} desde UI.")
            snapshot = self.get_settings_panel_state()
            snapshot["ok"] = True
            snapshot["persisted"] = True
            snapshot["fastpath"] = {"ok": True, **summary}
            return snapshot
        except ValueError:
            logging.warning(f"[FastPath] Intento de conmutar módulo desconocido: '{module_name}'")
            return {
                "ok": False,
                "error": "Módulo desconocido",
                "fastpath": self.get_fastpath_state(),
            }
        except Exception as exc:
            logging.warning(f"[FastPath] Error conmutando módulo '{clean_name}': {exc}")
            return {
                "ok": False,
                "error": str(exc),
                "fastpath": self.get_fastpath_state(),
            }

    def get_routines_catalog(self) -> Dict[str, Any]:
        """Retorna el catálogo en vivo de rutinas locales y diagnóstico de salud (0 tokens)."""
        return _build_routines_catalog_payload()

    def toggle_routine_enabled(self, routine_id: str, enabled: Any) -> Dict[str, Any]:
        """Habilita o pausa una rutina individual, persiste atómicamente y sincroniza UI."""
        clean_id = str(routine_id or "").strip()
        sanitized = _parse_ipc_bool(enabled)
        if not fast_path_router:
            return {
                "ok": False,
                "error": "Fast-Path Router no inicializado",
                "catalog": _build_routines_catalog_payload(),
                "fastpath": self.get_fastpath_state(),
            }
        try:
            summary = fast_path_router.config_manager.toggle_routine(clean_id, sanitized)
            _push_fastpath_state_to_ui()
            logging.info(f"[FastPath] Rutina '{clean_id}' {'activada' if sanitized else 'pausada'} desde UI.")
            return {
                "ok": True,
                "persisted": True,
                "catalog": _build_routines_catalog_payload(),
                "fastpath": {"ok": True, **summary},
            }
        except KeyError:
            logging.warning(f"[FastPath] Intento de conmutar rutina inexistente: '{routine_id}'")
            return {
                "ok": False,
                "error": "Rutina no encontrada",
                "catalog": _build_routines_catalog_payload(),
                "fastpath": self.get_fastpath_state(),
            }
        except Exception as exc:
            logging.warning(f"[FastPath] Error conmutando rutina '{clean_id}': {exc}")
            return {
                "ok": False,
                "error": str(exc),
                "catalog": _build_routines_catalog_payload(),
                "fastpath": self.get_fastpath_state(),
            }

    def set_all_routines_enabled(self, enabled: Any) -> Dict[str, Any]:
        """Habilita o pausa todas las rutinas registradas en una operación atómica."""
        sanitized = _parse_ipc_bool(enabled)
        if not fast_path_router:
            return {
                "ok": False,
                "error": "Fast-Path Router no inicializado",
                "catalog": _build_routines_catalog_payload(),
                "fastpath": self.get_fastpath_state(),
            }
        try:
            summary = fast_path_router.config_manager.set_all_routines_enabled(sanitized)
            _push_fastpath_state_to_ui()
            logging.info(f"[FastPath] Todas las rutinas {'activadas' if sanitized else 'pausadas'} desde UI.")
            return {
                "ok": True,
                "persisted": True,
                "catalog": _build_routines_catalog_payload(),
                "fastpath": {"ok": True, **summary},
            }
        except Exception as exc:
            logging.warning(f"[FastPath] Error en operación masiva de rutinas: {exc}")
            return {
                "ok": False,
                "error": str(exc),
                "catalog": _build_routines_catalog_payload(),
                "fastpath": self.get_fastpath_state(),
            }

    def set_mic_in_use_lock_enabled(self, enabled: Any) -> Dict[str, Any]:
        """Activa o desactiva en caliente la auto-pausa del micrófono y persiste atómicamente en config.json."""
        global current_mic_lock_enabled, is_mic_in_use_locked, mic_lock_app_name
        if isinstance(enabled, bool):
            sanitized = enabled
        elif isinstance(enabled, (int, float)) and not isinstance(enabled, bool):
            sanitized = bool(enabled)
        elif isinstance(enabled, str):
            low = enabled.strip().lower()
            sanitized = low not in ("false", "0", "no", "off", "")
        else:
            sanitized = bool(enabled)

        repo_root = os.path.normpath(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
        persisted = False
        with _mic_lock_config_lock:
            current_mic_lock_enabled = sanitized
            try:
                update_config_atomic({"mic_in_use_lock_enabled": sanitized}, repo_root=repo_root)
                persisted = True
            except Exception as exc:
                logging.warning(f"[MicLock] Error persistiendo mic_in_use_lock_enabled={sanitized} en config.json: {exc}")

        if audio_engine_instance:
            audio_engine_instance.set_mic_in_use_lock_enabled(sanitized)
        if not sanitized and is_mic_in_use_locked:
            is_mic_in_use_locked = False
            mic_lock_app_name = ""

        _sync_idle_tray_and_mic_lock_status()
        _push_mic_lock_state_to_ui()
        logging.info(f"[MicLock] Auto-pausa de micrófono {'activada' if sanitized else 'desactivada'} (persisted={persisted}).")
        snapshot = self.get_settings_panel_state()
        snapshot["ok"] = True
        snapshot["persisted"] = persisted
        return snapshot

    def set_media_auto_pause_enabled(self, enabled: Any) -> Dict[str, Any]:
        """Activa o desactiva en caliente la auto-pausa/atenuación multimedia y persiste en config.json."""
        global current_media_lock_enabled, is_media_locked, media_lock_mode, media_lock_app_name
        if isinstance(enabled, bool):
            sanitized = enabled
        elif isinstance(enabled, (int, float)) and not isinstance(enabled, bool):
            sanitized = bool(enabled)
        elif isinstance(enabled, str):
            low = enabled.strip().lower()
            sanitized = low not in ("false", "0", "no", "off", "")
        else:
            sanitized = bool(enabled)

        repo_root = os.path.normpath(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
        persisted = False
        with _media_lock_config_lock:
            current_media_lock_enabled = sanitized
            try:
                update_config_atomic({"media_auto_pause_enabled": sanitized}, repo_root=repo_root)
                persisted = True
            except Exception as exc:
                logging.warning(f"[MediaLock] Error persistiendo media_auto_pause_enabled={sanitized} en config.json: {exc}")

        if media_controller_instance:
            media_controller_instance.set_enabled(sanitized)
        elif not sanitized:
            is_media_locked = False
            media_lock_mode = "none"
            media_lock_app_name = ""

        _push_media_lock_state_to_ui()
        logging.info(f"[MediaLock] Auto-pausa multimedia {'activada' if sanitized else 'desactivada'} (persisted={persisted}).")
        snapshot = self.get_settings_panel_state()
        snapshot["ok"] = True
        snapshot["persisted"] = persisted
        return snapshot

    def get_voice_volume(self) -> float:
        """Retorna el nivel de volumen actual de la voz de Akai en el rango [0.0, 1.0]."""
        return current_voice_volume

    def set_voice_volume(self, volume: Any) -> Dict[str, Any]:
        """Actualiza el volumen de voz de Akai en sesión (permite 0.0) y persiste atómicamente en config.json."""
        global current_voice_volume
        sanitized = sanitize_voice_volume(volume, apply_startup_floor=False)
        repo_root = os.path.normpath(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
        persisted = False
        with _voice_volume_lock:
            current_voice_volume = sanitized
            try:
                update_config_atomic({"voice_volume": sanitized}, repo_root=repo_root)
                persisted = True
            except Exception as exc:
                logging.warning(f"[AudioVolume] Error persistiendo voice_volume={sanitized} en config.json: {exc}")
        return {
            "ok": True,
            "voice_volume": sanitized,
            "persisted": persisted,
        }

    def get_volume_preview_audio(self) -> Dict[str, Any]:
        """Retorna una muestra breve en RAM desde cached_acks_manager sin red ni Edge-TTS (0 tokens)."""
        if not cached_acks_manager:
            return {"ok": False, "audio": "", "text": ""}
        try:
            bank = getattr(cached_acks_manager, "_ram_bank", {}) or {}
            general_items = bank.get("general", []) or []
            valid_items = [(phrase, b64) for phrase, b64 in general_items if b64]
            if not valid_items:
                for cat_items in bank.values():
                    valid_items = [(phrase, b64) for phrase, b64 in (cat_items or []) if b64]
                    if valid_items:
                        break
            if valid_items:
                phrase, b64_audio = min(valid_items, key=lambda item: len(item[1]))
                return {"ok": True, "audio": b64_audio, "text": phrase}
        except Exception as exc:
            logging.warning(f"[AudioVolume] Error obteniendo muestra de volumen en RAM: {exc}")
        return {"ok": False, "audio": "", "text": ""}

    def set_replay_state(self, active: bool) -> Dict[str, Any]:
        """Coordina el candado Wake Word, estado operativo y bandeja durante el Replay local (Spec 025)."""
        global is_replay_playing, current_engine_status
        target_active = bool(active)
        if target_active:
            if (
                is_standby
                or ack_audio_playing
                or current_engine_status in ("LISTENING", "THINKING", "REASONING_HIGH")
                or (current_engine_status == "SPEAKING" and not is_replay_playing)
            ):
                return {"ok": False, "reason": "busy", "replay_active": bool(is_replay_playing)}
            is_replay_playing = True
            current_engine_status = "SPEAKING"
            if audio_engine_instance:
                audio_engine_instance.is_processing_locked = True
            if tray_manager_instance:
                tray_manager_instance.update_status("SPEAKING")
            acquire_media_hold("replay")
            return {"ok": True, "replay_active": True}

        was_replay = is_replay_playing
        is_replay_playing = False
        if was_replay:
            if audio_engine_instance:
                audio_engine_instance.is_processing_locked = False
            if current_engine_status == "SPEAKING":
                current_engine_status = (
                    "STANDBY"
                    if is_standby
                    else ("FALLBACK" if is_audio_fallback else "WAITING")
                )
            _sync_idle_tray_and_mic_lock_status()
            _push_mic_lock_state_to_ui()
            release_media_hold("replay_complete")
        return {"ok": True, "replay_active": False}

    def open_logs_folder(self) -> bool:
        """Abre la carpeta de registros (logs/) en el Explorador de Windows de forma silenciosa."""
        try:
            os.makedirs(_log_dir, exist_ok=True)
            subprocess.Popen(["explorer.exe", os.path.normpath(_log_dir)], creationflags=0x08000000)
            return True
        except Exception as e:
            logging.error(f"[Settings] Error abriendo carpeta de logs '{_log_dir}': {e}")
            return False

    def open_config_folder(self) -> bool:
        """Abre la carpeta de configuración en el Explorador seleccionando config.json si existe."""
        repo_root = os.path.normpath(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
        config_path = os.path.normpath(os.path.join(repo_root, "config.json"))
        try:
            if os.path.exists(config_path):
                try:
                    subprocess.Popen(
                        f'explorer.exe /select,"{config_path}"',
                        creationflags=0x08000000,
                    )
                    return True
                except Exception as exp_err:
                    logging.warning(f"[Settings] Fallback a explorer.exe carpeta raíz al seleccionar config.json: {exp_err}")
            subprocess.Popen(["explorer.exe", repo_root], creationflags=0x08000000)
            return True
        except Exception as e:
            logging.error(f"[Settings] Error abriendo carpeta de configuración '{repo_root}': {e}")
            return False

    def _open_console_internal(self, target_tab: Optional[str] = None) -> bool:
        """Abre la Consola reutilizando expanded_window, con sub-pestaña opcional."""
        return _open_console_internal_sync(target_tab=target_tab)

    def open_live_console(self) -> bool:
        """Abre la Consola en vivo reutilizando expanded_window sin crear ventanas extra (Spec 022)."""
        return self._open_console_internal()

    def open_routines_console(self) -> bool:
        """Abre expanded_window en modo Consola directamente en la sub-pestaña 'routines' (Spec 032)."""
        return self._open_console_internal(target_tab="routines")

    def switch_expanded_mode(self, mode: str) -> bool:
        """Alterna expanded_window entre modo 'console' y modo 'content' (Spec 022 RF-9)."""
        global expanded_window_mode
        if not expanded_window or not is_expanded_open:
            return False
        target = str(mode or "").strip().lower()
        if target == "content":
            if not current_left_module_html:
                return False
            _pause_expanded_tokens_timer()
            live_console_buffer.set_ui_active(False)
            expanded_window_mode = "content"
            try:
                expanded_window.evaluate_js(
                    f"if(typeof window.enterContentMode === 'function') window.enterContentMode({json.dumps(current_left_module_html)}, true);"
                )
            except Exception:
                return False
            return True
        if target == "console":
            expanded_window_mode = "console"
            entries = live_console_buffer.activate_and_get_entries()
            try:
                expanded_window.evaluate_js(
                    f"if(typeof window.enterConsoleMode === 'function') window.enterConsoleMode({json.dumps(entries)}, {json.dumps(bool(current_left_module_html))}, {json.dumps(console_active_tab)});"
                )
            except Exception:
                return False
            return True
        return False

    def set_console_tab(self, tab: str) -> bool:
        """Recuerda en sesión la sub-pestaña activa de la Consola ('all' | 'warn' | 'tokens' | 'routines')."""
        global console_active_tab
        norm = str(tab or "all").strip().lower()
        if norm not in ("all", "warn", "tokens", "routines"):
            return False
        console_active_tab = norm
        return True

    def get_usage_quota(self, force: bool = False) -> Dict[str, Any]:
        """Consulta uso real de Gemini Models (0 tokens) vía agy -p '/usage' (Spec 023)."""
        try:
            if backend_async_loop and backend_async_loop.loop.is_running():
                res = backend_async_loop.run_sync(
                    quota_monitor.get_usage(force=bool(force), timeout=15.0),
                    timeout=17.0,
                )
                if isinstance(res, dict):
                    return res
            return quota_monitor.get_usage_sync(force=bool(force), timeout=15.0)
        except Exception as e:
            logging.error(f"[QuotaMonitor] Error en get_usage_quota: {e}")
            return quota_monitor.build_error_snapshot("exec_error", str(e))

    def get_console_logs(self) -> List[Dict[str, Any]]:
        """Retorna una instantánea de las entradas acumuladas en RAM (Spec 022)."""
        return live_console_buffer.get_entries()

    def copy_text_to_clipboard(self, text: str) -> bool:
        """Copia texto plano Unicode al portapapeles de Windows vía Win32 CF_UNICODETEXT (Spec 022)."""
        return _copy_unicode_to_win32_clipboard(text)

    def restart_akai_from_ui(self) -> bool:
        """Reinicia Akai en caliente de forma no bloqueante desde la Consola en vivo (Spec 022)."""
        try:
            _pause_expanded_tokens_timer()
            live_console_buffer.set_ui_active(False)
            threading.Thread(target=restart_akai, daemon=True).start()
            return True
        except Exception:
            return False

    def open_onboarding(self, focus_section: Optional[str] = None, open_custom: bool = False) -> Dict[str, Any]:
        """Abre o enfoca la ventana independiente del Asistente Inicial (Spec 035 / Spec 040)."""
        return _open_onboarding_window_from_core(focus_section=focus_section, open_custom=open_custom)

    def get_consumption_preset(self) -> Dict[str, Any]:
        """Retorna el preset de consumo activo ('efficient' | 'maximum' | 'custom') y sus etiquetas."""
        active = get_active_preset(_REPO_ROOT)
        return {"ok": True, "preset": active, "labels": get_preset_display_labels(active, repo_root=_REPO_ROOT)}

    def set_consumption_preset(self, preset: str, custom_models: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Guarda el preset en config.json y materializa AGENTS.md + mcp_config.json."""
        res = apply_consumption_preset(preset, repo_root=_REPO_ROOT, persist_config=True, custom_models=custom_models)
        if res.get("ok"):
            _push_preset_to_dock(res["preset"])
        return res

    def get_ui_scale_state(self) -> Dict[str, Any]:
        """Retorna el estado actual de escala global y tope efectivo sobre el monitor del Dock."""
        dock_work, _, _, dock_dpi = _get_window_monitor_info(None)
        return _uis.build_ui_scale_payload(_uis.resolve_dock_scale(current_requested_ui_scale, dock_work, dpi_scale=dock_dpi))

    def set_ui_scale(self, scale: float) -> Dict[str, Any]:
        """Normaliza, persiste `ui.scale` y sincroniza ventanas vivas en tiempo real."""
        global current_requested_ui_scale
        sanitized, persisted = _uis.save_requested_ui_scale(scale, repo_root=_REPO_ROOT)
        current_requested_ui_scale = sanitized
        payload = _sync_all_windows_ui_scale(push_to_ui=True)
        payload["persisted"] = persisted
        return payload

    def reset_ui_scale(self) -> Dict[str, Any]:
        """Restablece la escala deseada al 100% (`1.0`)."""
        return self.set_ui_scale(_uis.DEFAULT_UI_SCALE)
    def get_visualizer_quality_state(self) -> Dict[str, Any]:
        mode, _ = _vq.load_visualizer_quality(repo_root=_REPO_ROOT)
        return _vq.build_visualizer_quality_payload(mode, persisted=True)
    def set_visualizer_quality(self, mode: str) -> Dict[str, Any]:
        sanitized, persisted = _vq.save_visualizer_quality(mode, repo_root=_REPO_ROOT)
        return _vq.build_visualizer_quality_payload(sanitized, persisted=persisted)

    def expand_to_large(self):
        """Transición de Previsualizador Compacto a Ventana Grande (RF-12, Spec 029)."""
        global is_expanded_open, expanded_window_mode
        _next_transition_epoch()
        _pause_expanded_tokens_timer()
        is_expanded_open = True
        expanded_window_mode = "content"
        live_console_buffer.set_ui_active(False)
        print("[Backend] Expandiendo a Ventana Grande Desplegada...")

        if expanded_window:
            html_safe = json.dumps(current_left_module_html or "")
            has_content_safe = json.dumps(bool(current_left_module_html))
            expanded_window.evaluate_js(
                f"if(typeof window.enterContentMode === 'function') window.enterContentMode({html_safe}, {has_content_safe});"
            )

        _show_expanded_window()

    def collapse_to_dock(self):
        """Retorno de Ventana Grande a Previsualizador Compacto en el Dock (RF-17, Spec 029)."""
        global is_expanded_open, expanded_window_mode
        epoch = _next_transition_epoch()
        _pause_expanded_tokens_timer()
        is_expanded_open = False
        expanded_window_mode = "content"
        live_console_buffer.set_ui_active(False)
        print("[Backend] Colapsando Ventana Grande a Dock Compacto...")

        # 1. Guardar coordenadas físicas y tamaño lógico base 1.0x sin deriva acumulativa (CL-07)
        exp_hwnd = get_hwnd(expanded_window)
        if exp_hwnd:
            rect = RECT()
            if ctypes.windll.user32.GetWindowRect(exp_hwnd, ctypes.byref(rect)):
                dpi = get_window_scale(expanded_window)
                base_w, base_h = _uis.preserve_or_normalize_expanded_size(
                    rect.right - rect.left,
                    rect.bottom - rect.top,
                    session_expanded_state.get("width", _uis.EXPANDED_DEFAULT_WIDTH),
                    session_expanded_state.get("height", _uis.EXPANDED_DEFAULT_HEIGHT),
                    dpi,
                    current_effective_expanded_scale,
                )
                session_expanded_state["x"] = rect.left
                session_expanded_state["y"] = rect.top
                session_expanded_state["width"] = base_w
                session_expanded_state["height"] = base_h
                session_expanded_state["has_custom_geometry"] = True
                _uis.save_expanded_spatial_memory(session_expanded_state, repo_root=_REPO_ROOT)

        if expanded_window:
            try:
                expanded_window.evaluate_js(
                    f"if(typeof window.collapseToTaskbar === 'function') window.collapseToTaskbar({epoch});"
                )
            except Exception:
                set_window_visible(expanded_window, False)
        else:
            set_window_visible(expanded_window, False)

        # Watchdog para ocultar expanded_window si el callback JS no dispara a tiempo
        def _watchdog_hide_expanded():
            if _current_transition_epoch() == epoch and not is_expanded_open:
                set_window_visible(expanded_window, False)

        t_exp = threading.Timer(0.34, _watchdog_hide_expanded)
        t_exp.daemon = True
        t_exp.start()

        # 2. Restaurar Previsualizador Izquierdo en dock_window si hay contenido activo
        if current_left_module_html and not is_minimized and not is_standby:
            set_dock_hit_region(has_left_module=True)
            html_safe = json.dumps(current_left_module_html)
            dock_window.evaluate_js(f"if(typeof window.setSplitView === 'function') window.setSplitView({html_safe});")
        elif not is_minimized and not is_standby:
            set_dock_hit_region(has_left_module=False)

    def on_expanded_collapsed(self, epoch: int = 0) -> bool:
        """Oculta expanded_window inmediatamente tras finalizar su fade-out GPU (Spec 029)."""
        if epoch and epoch != _current_transition_epoch():
            return False
        _push_preset_to_dock(get_active_preset(repo_root))
        if not is_expanded_open:
            set_window_visible(expanded_window, False)
        return True

    def start_drag_expanded(self):
        """Inicia el hilo ligero de arrastre Win32 para la Ventana Grande (RF-15)."""
        threading.Thread(target=_drag_expanded_thread, daemon=True).start()

    def start_resize_expanded(self, direction: str):
        """Inicia el hilo ligero de redimensionamiento Win32 para la Ventana Grande (RF-16)."""
        threading.Thread(target=lambda: _resize_expanded_thread(direction), daemon=True).start()

    def on_tts_finished(self, audio_type: str = "final"):
        """Notificación de fin de locución emitida por el frontend (RF-8, RF-9, RF-10, RNF-4)."""
        global last_espera_respuesta, ack_audio_playing, ack_finished_event, _pending_ack_release_id
        global current_reasoning_mode, awaiting_reasoning_confirmation, current_engine_status, is_replay_playing, is_standby
        is_replay_playing = False
        print(f"[Backend] Locución TTS culminada. Tipo: '{audio_type}'. Espera respuesta: {last_espera_respuesta} | Modo: {current_reasoning_mode}")
        if audio_type == "ack":
            ack_audio_playing = False
            should_release_for_thinking = (
                _pending_ack_release_id != 0
                and _pending_ack_release_id == global_interaction_id
                and not is_standby
                and not bool(getattr(audio_engine_instance, "_is_recording", False))
            )
            if _pending_ack_release_id == global_interaction_id:
                _pending_ack_release_id = 0
            _dictation_prompt_done_event.set()
            if current_engine_status == "SPEAKING":
                current_engine_status = "REASONING_HIGH" if current_reasoning_mode == "HIGH" else "THINKING"
                if (
                    tray_manager_instance
                    and not is_standby
                    and not bool(getattr(audio_engine_instance, "_is_recording", False))
                ):
                    tray_manager_instance.update_status(current_engine_status)
            if ack_finished_event and backend_async_loop.loop.is_running():
                backend_async_loop.loop.call_soon_threadsafe(ack_finished_event.set)
            if should_release_for_thinking:
                release_media_hold("thinking")
        elif audio_type == "final":
            if audio_engine_instance:
                audio_engine_instance.is_processing_locked = False
            if current_reasoning_mode == "HIGH":
                if last_espera_respuesta:
                    awaiting_reasoning_confirmation = True
                    current_engine_status = "LISTENING"
                    print("[Backend] Modo High: espera respuesta activa. Activando awaiting_reasoning_confirmation...")
                    if tray_manager_instance:
                        tray_manager_instance.update_status("LISTENING")
                    if audio_engine_instance:
                        audio_engine_instance.trigger_auto_mic()
                else:
                    print("[Backend] Modo High: tarea de paso único finalizada. Revirtiendo a LOW en segundo plano con --continue (Bias a Base)...")
                    current_reasoning_mode = "LOW"
                    awaiting_reasoning_confirmation = False
                    current_engine_status = "STANDBY" if is_standby else ("FALLBACK" if is_audio_fallback else "WAITING")
                    set_deep_focus_ui(False)
                    if daemon_instance and backend_async_loop.loop.is_running():
                        backend_async_loop.submit(daemon_instance.switch_reasoning_mode("LOW"))
                    _sync_idle_tray_and_mic_lock_status()
                    _push_mic_lock_state_to_ui()
                    release_media_hold("turn_complete")
            else:
                if last_espera_respuesta and audio_engine_instance:
                    current_engine_status = "LISTENING"
                    if tray_manager_instance:
                        tray_manager_instance.update_status("LISTENING")
                    audio_engine_instance.trigger_auto_mic()
                else:
                    current_engine_status = "STANDBY" if is_standby else ("FALLBACK" if is_audio_fallback else "WAITING")
                    _sync_idle_tray_and_mic_lock_status()
                    _push_mic_lock_state_to_ui()
                    release_media_hold("turn_complete")
        elif audio_type == "startup":
            release_media_hold("startup_complete")
            def _auto_standby_after_greeting():
                time.sleep(1.0)
                print("[Backend] Saludo de inicio culminado. Ocultando Dock y pasando a Standby...")
                if dock_window:
                    dock_window.evaluate_js("if(typeof window.collapseToTaskbar === 'function') window.collapseToTaskbar();")
            threading.Thread(target=_auto_standby_after_greeting, daemon=True).start()
        elif audio_type == "onboarding":
            cancel_onboarding_tts_watchdog()
            if audio_engine_instance:
                audio_engine_instance.is_processing_locked = False
            is_standby = True
            current_engine_status = "STANDBY"
            last_espera_respuesta = False
            _sync_idle_tray_and_mic_lock_status()
            release_media_hold("onboarding_complete")
            if dock_window:
                dock_window.evaluate_js("if(typeof window.collapseToTaskbar === 'function') window.collapseToTaskbar();")
            schedule_open_onboarding_after_pause(
                _open_onboarding_window_from_core,
                delay_seconds=1.5,
                is_shutting_down_fn=lambda: _akai_shutting_down,
            )
            return

    def minimize_to_mini(self):
        """Contrae el Dock a Modo Mini-Visualizador (88 × 88 px) con coreografía en 2 tiempos (Spec 029)."""
        global is_minimized, is_expanded_open, is_settings_open, expanded_window_mode
        print("[Backend] Minimizando a Modo Mini-Visualizador (88x88)...")
        epoch = _next_transition_epoch()
        _pause_expanded_tokens_timer()
        is_settings_open = False
        is_minimized = True
        _sync_idle_tray_and_mic_lock_status()
        expanded_window_mode = "content"
        live_console_buffer.set_ui_active(False)
        if is_expanded_open:
            is_expanded_open = False
            set_window_visible(expanded_window, False)

        if dock_window:
            try:
                dock_window.evaluate_js(
                    f"if(typeof window.startMinimizeTransition === 'function') window.startMinimizeTransition({epoch});"
                    f" else if(window.pywebview && window.pywebview.api && window.pywebview.api.commit_minimize_geometry) window.pywebview.api.commit_minimize_geometry({epoch});"
                )
            except Exception as ex:
                logging.warning(f"[Transition] Error iniciando minimize_to_mini: {ex}")
                self.commit_minimize_geometry(epoch)

            def _watchdog_mini():
                if _current_transition_epoch() == epoch and is_minimized and _committed_mini_epoch != epoch:
                    self.commit_minimize_geometry(epoch)

            t_mini = threading.Timer(0.28, _watchdog_mini)
            t_mini.daemon = True
            t_mini.start()

    def commit_minimize_geometry(self, epoch: int = 0) -> bool:
        """Tiempo intermedio invisible: muta geometría a 120x120 y dispara spring-in del Mini-Widget."""
        global _committed_mini_epoch
        with _transition_lock:
            if epoch and epoch != _transition_epoch:
                return False
            if not is_minimized or is_standby:
                return False
            if epoch and _committed_mini_epoch == epoch:
                return True
            if epoch:
                _committed_mini_epoch = epoch

        if dock_window:
            try:
                dock_window.evaluate_js("if(typeof window.enterMiniMode === 'function') window.enterMiniMode(true);")
            except Exception as ex:
                logging.warning(f"[Transition] Error en enterMiniMode: {ex}")
        set_dock_geometry_mode(has_left_module=False, update_region=False)
        _apply_webview_zoom_factor(dock_window, current_effective_mini_scale)
        if dock_window:
            try:
                dock_window.evaluate_js(
                    f"if(typeof window.finishMiniSpringIn === 'function') window.finishMiniSpringIn({epoch});"
                )
            except Exception as ex:
                logging.warning(f"[Transition] Error en finishMiniSpringIn: {ex}")
        return True

    def start_drag_mini(self):
        """Inicia el hilo Win32 a 120Hz para arrastre fluido del Mini-Visualizador (RF-20)."""
        threading.Thread(target=_drag_mini_thread, daemon=True).start()

    def restore_from_mini(self):
        """Restaura el Dock Normal en Posición Oficial con coreografía en 2 tiempos (Spec 029)."""
        global is_minimized, is_settings_open, _is_dragging_mini, _last_drag_mini_time
        if _is_dragging_mini or (time.time() - _last_drag_mini_time < 0.35):
            print("[Backend] Ignorando restore_from_mini accidental durante o inmediatamente tras arrastre.")
            return
        print("[Backend] Restaurando de Modo Mini a Dock Normal en Posición Oficial...")
        epoch = _next_transition_epoch()
        is_minimized = False
        is_settings_open = False
        if dock_window:
            try:
                dock_window.evaluate_js(
                    f"if(typeof window.startRestoreTransition === 'function') window.startRestoreTransition({epoch});"
                    f" else if(window.pywebview && window.pywebview.api && window.pywebview.api.commit_restore_geometry) window.pywebview.api.commit_restore_geometry({epoch});"
                )
            except Exception as ex:
                logging.warning(f"[Transition] Error iniciando restore_from_mini: {ex}")
                self.commit_restore_geometry(epoch)

            def _watchdog_restore():
                if _current_transition_epoch() == epoch and not is_minimized and _committed_restore_epoch != epoch:
                    self.commit_restore_geometry(epoch)

            t_res = threading.Timer(0.26, _watchdog_restore)
            t_res.daemon = True
            t_res.start()

    def commit_restore_geometry(self, epoch: int = 0) -> bool:
        """Tiempo intermedio invisible: restaura lienzo 514x580 + SetWindowRgn y dispara spring-in del Dock."""
        global _committed_restore_epoch
        with _transition_lock:
            if epoch and epoch != _transition_epoch:
                return False
            if is_minimized or is_standby:
                return False
            if epoch and _committed_restore_epoch == epoch:
                return True
            if epoch:
                _committed_restore_epoch = epoch

        has_left = bool(current_left_module_html)
        if dock_window:
            try:
                dock_window.evaluate_js("if(typeof window.setSettingsPanelOpen === 'function') window.setSettingsPanelOpen(false, true);")
                dock_window.evaluate_js("if(typeof window.exitMiniMode === 'function') window.exitMiniMode(true);")
                if has_left:
                    html_safe = json.dumps(current_left_module_html)
                    dock_window.evaluate_js(f"if(typeof window.setSplitView === 'function') window.setSplitView({html_safe}, true);")
            except Exception as ex:
                logging.warning(f"[Transition] Error preparando exitMiniMode: {ex}")

        set_dock_geometry_mode(has_left_module=has_left, update_region=True)
        _apply_webview_zoom_factor(dock_window, current_effective_dock_scale)
        if dock_window:
            try:
                dock_window.evaluate_js(
                    f"if(typeof window.finishDockSpringIn === 'function') window.finishDockSpringIn({epoch});"
                )
            except Exception as ex:
                logging.warning(f"[Transition] Error en finishDockSpringIn: {ex}")
        _sync_idle_tray_and_mic_lock_status()
        _push_mic_lock_state_to_ui()
        return True

    def request_standby(self):
        """Solicita el paso inmediato a Standby desde la UI (ej. botón de cierre 'X')."""
        global _drag_cancelled, is_minimized, is_standby, is_settings_open, expanded_window_mode, current_engine_status
        global global_interaction_id, ack_audio_playing, is_replay_playing, _pending_ack_release_id
        print("[Backend] Solicitud de Standby manual recibida desde UI.")
        logging.info("Solicitud de Standby manual recibida desde UI.")

        was_settings_open = is_settings_open
        was_minimized = is_minimized

        # Invalidar inmediatamente cualquier procesamiento en curso (Groq, Gemini, TTS)
        _next_transition_epoch()
        global_interaction_id += 1
        _pending_ack_release_id = 0
        is_standby = True
        is_settings_open = False
        expanded_window_mode = "content"
        _pause_expanded_tokens_timer()
        live_console_buffer.set_ui_active(False)
        current_engine_status = "STANDBY"
        ack_audio_playing = False
        is_replay_playing = False
        release_media_hold("standby")

        global current_reasoning_mode, awaiting_reasoning_confirmation, awaiting_shutdown_confirmation, pending_fast_path_intent
        current_reasoning_mode = "LOW"
        awaiting_reasoning_confirmation = False
        awaiting_shutdown_confirmation = False
        pending_fast_path_intent = None
        set_deep_focus_ui(False)

        if audio_engine_instance:
            audio_engine_instance.is_processing_locked = False

        # Cancelar inmediatamente cualquier tarea activa en vuelo (HF-010)
        if current_command_task and not current_command_task.done():
            try:
                current_command_task.cancel()
            except Exception:
                pass

        if daemon_instance and backend_async_loop.loop.is_running():
            if daemon_instance.current_reasoning_mode != "LOW":
                backend_async_loop.submit(daemon_instance.switch_reasoning_mode("LOW"))

        if dock_window:
            dock_window.evaluate_js("if(typeof window.stopAkaiVoice === 'function') window.stopAkaiVoice();")
        if expanded_window:
            expanded_window.evaluate_js("if(typeof window.stopAkaiVoice === 'function') window.stopAkaiVoice();")

        _dictation_prompt_done_event.set()
        if audio_engine_instance:
            audio_engine_instance.abort_recording()
        _sync_idle_tray_and_mic_lock_status()
        _push_mic_lock_state_to_ui()

        is_minimized = False
        _drag_cancelled = True
        if dock_window:
            dock_window.evaluate_js("if(typeof window.setSettingsPanelOpen === 'function') window.setSettingsPanelOpen(false, true);")
            if was_settings_open and not was_minimized:
                _schedule_dock_hit_region_sync(0.33)
            elif was_minimized:
                set_dock_geometry_mode(has_left_module=(current_left_module_html is not None and not is_expanded_open))
            dock_window.evaluate_js("if(typeof window.collapseToTaskbar === 'function') window.collapseToTaskbar();")
        if is_expanded_open and expanded_window:
            expanded_window.evaluate_js("if(typeof window.collapseToTaskbar === 'function') window.collapseToTaskbar();")

    def standby_completed(self):
        """Notificación de que la animación de colapso a la barra de tareas concluyó."""
        global is_standby, is_expanded_open, is_settings_open, expanded_window_mode, current_engine_status
        global global_interaction_id, ack_audio_playing, is_replay_playing, _pending_ack_release_id
        global pending_fast_path_intent, awaiting_shutdown_confirmation
        print("[Backend] Dock contraído a la barra de tareas. Pasando a Standby.")
        logging.info("Dock contraído a la barra de tareas. Pasando a Standby.")

        was_settings_open = is_settings_open
        global_interaction_id += 1
        _pending_ack_release_id = 0
        is_standby = True
        is_expanded_open = False
        is_settings_open = False
        expanded_window_mode = "content"
        _pause_expanded_tokens_timer()
        live_console_buffer.set_ui_active(False)
        current_engine_status = "STANDBY"
        ack_audio_playing = False
        is_replay_playing = False
        pending_fast_path_intent = None
        awaiting_shutdown_confirmation = False
        release_media_hold("standby_completed")

        if current_command_task and not current_command_task.done():
            try:
                current_command_task.cancel()
            except Exception:
                pass

        _dictation_prompt_done_event.set()
        if audio_engine_instance:
            audio_engine_instance.abort_recording()
        _sync_idle_tray_and_mic_lock_status()
        _push_mic_lock_state_to_ui()
        # PRESERVACIÓN DE CONTENIDO: current_left_module_html NO se borra en Standby.
        # Permanece en memoria para que reemerja intacto cuando el usuario vuelva a llamar a Akai.
        try:
            if dock_window:
                dock_window.evaluate_js("if(typeof window.setSettingsPanelOpen === 'function') window.setSettingsPanelOpen(false, true);")
                if was_settings_open and not is_minimized:
                    set_dock_geometry_mode(has_left_module=(current_left_module_html is not None and not is_expanded_open))
                set_window_visible(dock_window, False)
            if expanded_window:
                set_window_visible(expanded_window, False)
                expanded_window.evaluate_js("if(typeof window.prepareEmerge === 'function') window.prepareEmerge();")
        except Exception as e:
            print(f"[Backend] Error ocultando ventanas en standby: {e}")

# ==============================================================================
# MANEJADORES DE CICLO DE VIDA Y EVENTOS DE VOZ
# ==============================================================================
def on_wake_word_detected() -> bool:
    global global_interaction_id, is_standby, is_settings_open, current_engine_status, ack_audio_playing, ack_finished_event, is_replay_playing, _pending_ack_release_id
    if onboarding_pending or _onboarding_in_progress:
        print("[Backend] Wake Word interceptado con onboarding pendiente -> Iniciando presentación de bienvenida...")
        if not _onboarding_in_progress:
            threading.Thread(target=_run_onboarding_presentation, daemon=True).start()
        return True

    _next_transition_epoch()
    global_interaction_id += 1
    _pending_ack_release_id = 0
    ack_audio_playing = False
    is_replay_playing = False
    _dictation_prompt_done_event.set()
    if audio_engine_instance:
        audio_engine_instance.is_processing_locked = True
    current_engine_status = "LISTENING"
    acquire_media_hold("listening")
    if ack_finished_event and backend_async_loop.loop.is_running():
        backend_async_loop.loop.call_soon_threadsafe(ack_finished_event.set)

    print("[Backend] ¡Wake Word detectado! Despertando UI...")
    if instant_ack_speaker and backend_async_loop.loop.is_running():
        backend_async_loop.submit(instant_ack_speaker.warmup())
    if tray_manager_instance:
        tray_manager_instance.update_status("LISTENING")

    # Detener audio de Akai si estaba en reproducción (Barge-in, TC-31)
    if dock_window:
        dock_window.evaluate_js("if(typeof window.stopAkaiVoice === 'function') window.stopAkaiVoice();")

    # Si estaba en Standby, emerger desde la barra de tareas preservando el estado minimizado o módulo izquierdo
    if is_standby:
        is_standby = False
        is_settings_open = False
        if dock_window:
            dock_window.evaluate_js("if(typeof window.setSettingsPanelOpen === 'function') window.setSettingsPanelOpen(false, true);")
        if is_minimized:
            # RF-15b: Despertar directamente en Modo Mini-Visualizador en su posición de sesión
            if dock_window:
                dock_window.evaluate_js("if(typeof window.enterMiniMode === 'function') window.enterMiniMode(false);")
            set_dock_geometry_mode(has_left_module=False, update_region=False)
            _apply_webview_zoom_factor(dock_window, current_effective_mini_scale)
            set_window_visible(dock_window, True)
            if dock_window:
                dock_window.evaluate_js("if(typeof window.emergeFromTaskbar === 'function') window.emergeFromTaskbar();")
        else:
            has_left = (current_left_module_html is not None and not is_expanded_open)
            if has_left:
                html_safe = json.dumps(current_left_module_html)
                dock_window.evaluate_js(f"if(typeof window.setSplitView === 'function') window.setSplitView({html_safe});")
            else:
                dock_window.evaluate_js("if(typeof window.clearSplitView === 'function') window.clearSplitView(true);")
            set_dock_hit_region(has_left_module=has_left)
            _apply_webview_zoom_factor(dock_window, current_effective_dock_scale)
            set_window_visible(dock_window, True)
            dock_window.evaluate_js("if(typeof window.emergeFromTaskbar === 'function') window.emergeFromTaskbar();")

    # Pasar al estado de escucha activa (RF-22)
    if dock_window:
        dock_window.evaluate_js("if(typeof window.setListening === 'function') window.setListening();")
    return False


def _dispatch_fast_path_result(
    fp_result: FastPathResult,
    user_display_text: str,
    current_id: int,
    audio: Optional[AudioEngine],
) -> None:
    """Despacha localmente (< 150 ms) una respuesta FastPathResult vía Catalina sin tocar la nube."""
    global last_espera_respuesta, current_command_task, pending_fast_path_intent, current_engine_status
    print(
        f"[Backend] Fast-Path Router resolvió localmente (< 150 ms): "
        f"voz='{fp_result.voz}' | orbe='{fp_result.texto_orbe}' | action='{fp_result.action}'"
    )
    current_engine_status = "THINKING"
    if tray_manager_instance:
        tray_manager_instance.update_status("SPEAKING")
    if dock_window:
        texto_safe = json.dumps(user_display_text)
        dock_window.evaluate_js(f"if(typeof window.setProcessing === 'function') window.setProcessing({texto_safe});")

    last_espera_respuesta = fp_result.espera_respuesta
    espera_str = "true" if fp_result.espera_respuesta else "false"
    orbe_safe = json.dumps(sanitize_orb_text(fp_result.texto_orbe))

    async def execute_fast_path() -> None:
        global pending_fast_path_intent, current_engine_status
        try:
            # Priorizar MP3 pre-cacheado local (~0 ms síntesis, actualizando LRU) con fallback transparente TTS
            audio_bytes: Optional[bytes] = None
            cached_path = getattr(fp_result, "cached_audio_path", None)
            if cached_path and os.path.isfile(cached_path) and os.path.getsize(cached_path) > 100:
                try:
                    with open(cached_path, "rb") as f_mp3:
                        raw_mp3 = f_mp3.read()
                    if len(raw_mp3) > 100:
                        audio_bytes = raw_mp3
                        if fast_path_router and hasattr(fast_path_router, "audio_cache"):
                            fast_path_router.audio_cache.touch_cached_audio(cached_path)
                except Exception as cache_err:
                    logging.warning(f"[FastPath] Error leyendo audio cacheado '{cached_path}': {cache_err}")
                    audio_bytes = None

            if not audio_bytes:
                audio_bytes = await synthesize_speech_bytes(fp_result.voz, rate="+0%")
            b64_audio = base64.b64encode(audio_bytes).decode("utf-8") if audio_bytes else ""

            if global_interaction_id != current_id:
                if fp_result.action in TRUNCATED_CLARIFY_ACTIONS:
                    pending_fast_path_intent = None
                return

            # Liberar candado al iniciar locución final si no espera respuesta (RF-25)
            if audio:
                audio.is_processing_locked = False

            b64_safe = json.dumps(b64_audio)

            if dock_window:
                acquire_media_hold("speaking_final")
                current_engine_status = "SPEAKING"
                dock_window.evaluate_js(
                    f"if(typeof window.playAkaiVoice === 'function') window.playAkaiVoice({b64_safe}, {orbe_safe}, null, {espera_str}, 'final');"
                )
            else:
                if fp_result.action in TRUNCATED_CLARIFY_ACTIONS:
                    pending_fast_path_intent = None
                if global_interaction_id == current_id:
                    release_media_hold("fast_path_no_dock")
        except Exception as ex:
            print(f"[Backend] Error en despacho Fast-Path: {ex}")
            logging.error(f"[FastPath] Error en despacho local: {ex}")
            if fp_result.action in TRUNCATED_CLARIFY_ACTIONS:
                pending_fast_path_intent = None
            if global_interaction_id == current_id:
                release_media_hold("fast_path_error")
        finally:
            if audio:
                audio.is_processing_locked = False

    current_command_task = backend_async_loop.submit(execute_fast_path())


def _dispatch_final_ui_response(
    b64_audio: str,
    texto_orbe: str,
    html_rendered: Optional[str],
    espera: bool,
) -> None:
    """Coordina la respuesta visual y sonora final en Mini, Ventana Grande o Dock Normal."""
    acquire_media_hold("speaking_final")
    espera_str = str(bool(espera)).lower()
    b64_safe = json.dumps(b64_audio or "")
    orbe_safe = json.dumps(texto_orbe or "")

    if is_minimized:
        if current_left_module_html and dock_window:
            html_safe = json.dumps(current_left_module_html)
            dock_window.evaluate_js(f"if(typeof window.setSplitView === 'function') window.setSplitView({html_safe});")
        if dock_window:
            dock_window.evaluate_js(
                f"if(typeof window.playAkaiVoice === 'function') window.playAkaiVoice({b64_safe}, {orbe_safe}, null, {espera_str}, 'final');"
            )
    elif is_expanded_open:
        if html_rendered and expanded_window:
            if expanded_window_mode == "console":
                expanded_window.evaluate_js(
                    "if(typeof window.setHasContentAvailable === 'function') window.setHasContentAvailable(true);"
                )
            else:
                expanded_window.evaluate_js(
                    f"if(typeof window.updateExpandedContent === 'function') window.updateExpandedContent({json.dumps(html_rendered)});"
                )
        set_dock_hit_region(has_left_module=False)
        if dock_window:
            dock_window.evaluate_js(
                f"if(typeof window.playAkaiVoice === 'function') window.playAkaiVoice({b64_safe}, {orbe_safe}, null, {espera_str}, 'final');"
            )
    else:
        if current_left_module_html:
            set_dock_hit_region(has_left_module=True)
            if dock_window:
                html_safe = json.dumps(current_left_module_html)
                dock_window.evaluate_js(
                    f"if(typeof window.playAkaiVoice === 'function') window.playAkaiVoice({b64_safe}, {orbe_safe}, {html_safe}, {espera_str}, 'final');"
                )
        else:
            set_dock_hit_region(has_left_module=False)
            if dock_window:
                dock_window.evaluate_js("if(typeof window.clearSplitView === 'function') window.clearSplitView();")
                dock_window.evaluate_js(
                    f"if(typeof window.playAkaiVoice === 'function') window.playAkaiVoice({b64_safe}, {orbe_safe}, null, {espera_str}, 'final');"
                )


def _dispatch_quota_cooldown_response(
    cooldown_info: Dict[str, Any],
    user_display_text: str,
    current_id: int,
    audio: Optional[AudioEngine],
) -> None:
    """Despacha localmente (< 150 ms) recordatorio de cuota 429 sin tocar agy.exe ni acuses RAM (Spec 023 RF-7)."""
    global last_espera_respuesta, current_command_task, current_left_module_html
    global current_engine_status, current_reasoning_mode, awaiting_reasoning_confirmation

    if current_reasoning_mode == "HIGH":
        current_reasoning_mode = "LOW"
        awaiting_reasoning_confirmation = False
        set_deep_focus_ui(False)

    payload = quota_monitor.build_quota_exhausted_payload(
        window_label=cooldown_info.get("window_label", "Gemini Models"),
        reset_label=cooldown_info.get("reset_label", ""),
        reset_label_ui=cooldown_info.get("reset_label_ui", ""),
        is_cooldown_active=True,
        model_name=cooldown_info.get("model_name", ""),
    )

    voz = payload["voz"]
    texto_orbe = sanitize_orb_text(payload["texto_orbe"])
    html_rendered = parse_markdown_to_html(payload["modulo_izquierdo"])
    current_left_module_html = html_rendered
    last_espera_respuesta = False

    print(
        f"[Backend] Cooldown 429 activo (#{current_id}): despacho local < 150 ms | "
        f"orbe='{texto_orbe}' | hasta='{cooldown_info.get('reset_label', '')}'"
    )
    current_engine_status = "SPEAKING"
    if tray_manager_instance:
        tray_manager_instance.update_status("SPEAKING")
    if dock_window:
        texto_safe = json.dumps(user_display_text)
        dock_window.evaluate_js(f"if(typeof window.setProcessing === 'function') window.setProcessing({texto_safe});")

    async def execute_cooldown_reply() -> None:
        try:
            audio_bytes = await synthesize_speech_bytes(voz, rate="+0%")
            b64_audio = base64.b64encode(audio_bytes).decode("utf-8") if audio_bytes else ""

            if global_interaction_id != current_id:
                return

            if audio:
                audio.is_processing_locked = False

            _dispatch_final_ui_response(
                b64_audio=b64_audio,
                texto_orbe=texto_orbe,
                html_rendered=html_rendered,
                espera=False,
            )
            if not dock_window and global_interaction_id == current_id:
                release_media_hold("quota_no_dock")
        except Exception as ex:
            print(f"[Backend] Error en despacho local de cooldown 429: {ex}")
            logging.error(f"[QuotaCooldown] Error en despacho local: {ex}")
            if global_interaction_id == current_id:
                release_media_hold("quota_cooldown_error")
        finally:
            if audio:
                audio.is_processing_locked = False

    if backend_async_loop and backend_async_loop.loop.is_running():
        current_command_task = backend_async_loop.submit(execute_cooldown_reply())
    else:
        if audio:
            audio.is_processing_locked = False
        release_media_hold("quota_loop_stopped")


def on_command_detected(texto: str, daemon: AntigravityDaemon, audio: AudioEngine):
    global global_interaction_id, current_left_module_html, last_espera_respuesta, _drag_cancelled
    global ack_audio_playing, ack_finished_event, instant_ack_speaker, is_replay_playing, _pending_ack_release_id
    global current_reasoning_mode, awaiting_reasoning_confirmation, awaiting_shutdown_confirmation, current_command_task
    global fast_path_router, cached_acks_manager, pending_fast_path_intent, is_settings_open, expanded_window_mode, current_engine_status

    # Candado de inmunidad de Wake Word activo inmediatamente (RF-23, RF-24)
    if audio:
        audio.is_processing_locked = True

    global_interaction_id += 1
    current_id = global_interaction_id
    _pending_ack_release_id = 0
    ack_audio_playing = False
    is_replay_playing = False

    print(f"[Backend] Comando recibido (#{current_id}): '{texto}'")

    # Cancelación verbal explícita durante aclaración Fast-Path pendiente (prioritaria sobre Standby parcial como 'cancela')
    if pending_fast_path_intent and fast_path_router and fast_path_router.is_clarification_cancellation(texto):
        print(f"[Backend] Cancelación verbal de aclaración pendiente ({pending_fast_path_intent}): '{texto.strip()}'")
        pending_fast_path_intent = None
        cancel_result = fast_path_router.build_cancellation_result()
        _dispatch_fast_path_result(cancel_result, texto, current_id, audio)
        return

    if is_standby_command(texto):
        print(f"[Backend] Comando verbal de Standby detectado: '{texto.strip()}'")
        if audio:
            audio.is_processing_locked = False
        was_settings_open = is_settings_open
        is_settings_open = False
        expanded_window_mode = "content"
        _pause_expanded_tokens_timer()
        live_console_buffer.set_ui_active(False)
        current_engine_status = "STANDBY"
        current_reasoning_mode = "LOW"
        awaiting_reasoning_confirmation = False
        awaiting_shutdown_confirmation = False
        pending_fast_path_intent = None
        set_deep_focus_ui(False)
        if current_command_task and not current_command_task.done():
            try:
                current_command_task.cancel()
            except Exception:
                pass
        if daemon and backend_async_loop.loop.is_running():
            if daemon.current_reasoning_mode != "LOW":
                backend_async_loop.submit(daemon.switch_reasoning_mode("LOW"))
        if dock_window:
            dock_window.evaluate_js("if(typeof window.stopAkaiVoice === 'function') window.stopAkaiVoice();")
        if is_expanded_open and expanded_window:
            expanded_window.evaluate_js("if(typeof window.stopAkaiVoice === 'function') window.stopAkaiVoice();")
        _dictation_prompt_done_event.set()
        if audio_engine_instance:
            audio_engine_instance.abort_recording()
        release_media_hold("standby_verbal")
        _sync_idle_tray_and_mic_lock_status()
        _push_mic_lock_state_to_ui()
        _drag_cancelled = True
        if dock_window:
            dock_window.evaluate_js("if(typeof window.setSettingsPanelOpen === 'function') window.setSettingsPanelOpen(false, true);")
            if was_settings_open and not is_minimized:
                _schedule_dock_hit_region_sync(0.33)
            dock_window.evaluate_js("if(typeof window.collapseToTaskbar === 'function') window.collapseToTaskbar();")
        if is_expanded_open and expanded_window:
            expanded_window.evaluate_js("if(typeof window.collapseToTaskbar === 'function') window.collapseToTaskbar();")
        return

    # Caso 0: Confirmación verbal de apagado de equipo
    if awaiting_shutdown_confirmation:
        awaiting_shutdown_confirmation = False
        pending_fast_path_intent = None
        clean_ans = normalize_text(texto)
        print(f"[Backend] Respuesta recibida ante confirmación de apagado: '{texto}' (clean='{clean_ans}')")

        # Verificar intención afirmativa
        is_aff = any(w in clean_ans for w in [
            "si", "apaga", "apagala", "apagar", "apagarla", "confirmo", "confirmar",
            "dale", "hazlo", "adelante", "procede", "seguro", "claro", "por favor"
        ]) and not any(w in clean_ans for w in ["no", "cancela", "cancelar", "dejalo", "espera", "detente"])

        if is_aff:
            print("[Backend] Confirmación de apagado AFIRMATIVA. Programando apagado de Windows y cierre autónomo de Akai...")
            profile = get_user_profile()
            name_suffix = f", {profile.name}" if profile.name else ""
            voz_despedida = f"Entendido, apagando el equipo. Hasta luego{name_suffix}."
            texto_orbe_despedida = "Apagando equipo"
            current_engine_status = "SPEAKING"
            if tray_manager_instance:
                tray_manager_instance.update_status("SPEAKING")
            if dock_window:
                dock_window.evaluate_js(f"if(typeof window.setProcessing === 'function') window.setProcessing({json.dumps(texto)});")

            async def execute_shutdown_sequence():
                nonlocal current_id
                try:
                    # 1. Programar apagado nativo de Windows para dentro de 10 segundos
                    subprocess.run(
                        ["shutdown.exe", "/s", "/t", "10"],
                        capture_output=True,
                        creationflags=0x08000000
                    )
                    # 2. Sintetizar y reproducir locución final de despedida
                    audio_bytes = await synthesize_speech_bytes(voz_despedida, rate="+0%")
                    b64_audio = base64.b64encode(audio_bytes).decode('utf-8') if audio_bytes else ""
                    if dock_window:
                        acquire_media_hold("speaking_final")
                        dock_window.evaluate_js(
                            f"if(typeof window.playAkaiVoice === 'function') window.playAkaiVoice({json.dumps(b64_audio)}, {json.dumps(texto_orbe_despedida)}, null, false, 'final');"
                        )
                    # 3. Esperar 4.5 segundos para que concluya la locución
                    await asyncio.sleep(4.5)
                    # 4. Cierre autónomo y limpio de Akai antes del apagado de Windows
                    print("[Backend] Cerrando Akai ordenadamente antes de que Windows finalice sesión...")
                    global _akai_shutting_down
                    _akai_shutting_down = True
                    release_media_hold("shutdown", immediate=True)
                    if daemon and daemon.process:
                        daemon.stop()
                    if dock_window:
                        dock_window.destroy()
                    os._exit(0)
                except Exception as ex:
                    print(f"[Backend] Error en secuencia de apagado: {ex}")
                    logging.error(f"[Backend] Error en secuencia de apagado: {ex}")
                    release_media_hold("shutdown_error", immediate=True)
                    os._exit(0)

            current_command_task = backend_async_loop.submit(execute_shutdown_sequence())
            return
        else:
            print("[Backend] Confirmación de apagado NEGATIVA o cancelada. Cancelando acción...")
            voz_cancela = "De acuerdo, cancelando el apagado."
            texto_orbe_cancela = "Apagado cancelado"
            current_engine_status = "SPEAKING"
            if tray_manager_instance:
                tray_manager_instance.update_status("SPEAKING")

            async def execute_cancel_shutdown():
                nonlocal current_id
                try:
                    audio_bytes = await synthesize_speech_bytes(voz_cancela, rate="+0%")
                    b64_audio = base64.b64encode(audio_bytes).decode('utf-8') if audio_bytes else ""
                    if dock_window:
                        acquire_media_hold("speaking_final")
                        dock_window.evaluate_js(
                            f"if(typeof window.playAkaiVoice === 'function') window.playAkaiVoice({json.dumps(b64_audio)}, {json.dumps(texto_orbe_cancela)}, null, false, 'final');"
                        )
                    elif global_interaction_id == current_id:
                        release_media_hold("cancel_shutdown_no_dock")
                except Exception as ex:
                    print(f"[Backend] Error en cancelación de apagado: {ex}")
                    if global_interaction_id == current_id:
                        release_media_hold("cancel_shutdown_error")
                finally:
                    if audio:
                        audio.is_processing_locked = False

            current_command_task = backend_async_loop.submit(execute_cancel_shutdown())
            return

    # Caso A: Turno multi-paso esperando confirmación de razonamiento avanzado (RF-11, RF-12)
    if awaiting_reasoning_confirmation:
        pending_fast_path_intent = None
        is_aff, sub_cmd = is_affirmative_confirmation(texto)
        if is_aff:
            print(f"[Backend] Confirmación afirmativa de razonamiento recibida: sub_cmd='{sub_cmd}'")
            awaiting_reasoning_confirmation = False
            current_reasoning_mode = "HIGH"
            current_engine_status = "REASONING_HIGH"
            texto = sub_cmd if sub_cmd else "Continúa con el siguiente paso de la tarea con razonamiento avanzado."
        else:
            print("[Backend] Respuesta no afirmativa o negativa ante confirmación. Revirtiendo a modo LOW (Bias a Base)...")
            awaiting_reasoning_confirmation = False
            current_reasoning_mode = "LOW"
            set_deep_focus_ui(False)
            if daemon and backend_async_loop.loop.is_running():
                backend_async_loop.submit(daemon.switch_reasoning_mode("LOW"))

            clean_t = unicodedata.normalize('NFKD', texto).encode('ASCII', 'ignore').decode('utf-8').strip().lower()
            if clean_t in NEGATIVE_KEYWORDS or any(neg in clean_t for neg in ['no', 'dejalo ahi', 'asi esta bien', 'para']):
                print("[Backend] Usuario declinó continuar razonamiento avanzado. Pasando a Standby.")
                was_settings_open = is_settings_open
                is_settings_open = False
                expanded_window_mode = "content"
                _pause_expanded_tokens_timer()
                live_console_buffer.set_ui_active(False)
                current_engine_status = "STANDBY"
                if audio:
                    audio.is_processing_locked = False
                if audio_engine_instance:
                    audio_engine_instance.abort_recording()
                release_media_hold("standby_declined")
                if tray_manager_instance:
                    tray_manager_instance.update_status("STANDBY")
                if dock_window:
                    dock_window.evaluate_js("if(typeof window.setSettingsPanelOpen === 'function') window.setSettingsPanelOpen(false);")
                    if was_settings_open and not is_minimized:
                        set_dock_geometry_mode(has_left_module=(current_left_module_html is not None and not is_expanded_open))
                    dock_window.evaluate_js("if(typeof window.collapseToTaskbar === 'function') window.collapseToTaskbar();")
                if is_expanded_open and expanded_window:
                    expanded_window.evaluate_js("if(typeof window.collapseToTaskbar === 'function') window.collapseToTaskbar();")
                return
            # Si era otra orden diferente (ej. "abre la calculadora"), continúa hacia el despacho en LOW

    # --------------------------------------------------------------------------
    # FAST-PATH ROUTER LOCAL DETERMINISTA (< 150 ms) Y ACLARACIÓN EFÍMERA (Spec 018 / 019)
    # --------------------------------------------------------------------------
    if fast_path_router:
        if pending_fast_path_intent:
            active_pending = pending_fast_path_intent
            # Garantía estricta de 1 solo reintento mecánico (RF-17): limpiar de inmediato antes de resolver
            pending_fast_path_intent = None
            fp_result, escalated_text = fast_path_router.resolve_clarification(active_pending, texto)
            if fp_result is not None:
                if fp_result.action == "prompt_shutdown":
                    awaiting_shutdown_confirmation = True
                _dispatch_fast_path_result(fp_result, texto, current_id, audio)
                return
            if escalated_text:
                print(f"[Backend] Aclaración ({active_pending}) escalada a Deep Brain con contexto: '{escalated_text}'")
                texto = escalated_text
        else:
            fp_result = fast_path_router.evaluate_and_execute(texto, allow_truncated=True)
            if fp_result is not None:
                if fp_result.action in TRUNCATED_CLARIFY_ACTIONS:
                    pending_fast_path_intent = fp_result.action
                elif fp_result.action == "prompt_shutdown":
                    awaiting_shutdown_confirmation = True
                _dispatch_fast_path_result(fp_result, texto, current_id, audio)
                return

    # --------------------------------------------------------------------------
    # COOLDOWN DE CUOTA 429 ACTIVO (< 150 ms tras Fast-Path Router) (Spec 023 RF-7)
    # --------------------------------------------------------------------------
    active_quota_cooldown = quota_monitor.get_active_cooldown() if quota_monitor else None
    if active_quota_cooldown is not None:
        _dispatch_quota_cooldown_response(active_quota_cooldown, texto, current_id, audio)
        return

    # Caso B: Turno normal - evaluar si solicita elevar a razonamiento avanzado (RF-1, RF-2)
    if detect_reasoning_intent(texto):
        print(f"[Backend] Intención de Razonamiento Avanzado detectada: '{texto}'")
        current_reasoning_mode = "HIGH"
        current_engine_status = "REASONING_HIGH"
        set_deep_focus_ui(True)
        if tray_manager_instance:
            tray_manager_instance.update_status("REASONING_HIGH")

    # Actualizar estado a Pensando / Procesando en UI (RF-3)
    if tray_manager_instance and current_reasoning_mode != "HIGH":
        tray_manager_instance.update_status("THINKING")
    if current_reasoning_mode != "HIGH":
        current_engine_status = "THINKING"
    if dock_window:
        texto_safe = json.dumps(texto)
        dock_window.evaluate_js(f"if(typeof window.setProcessing === 'function') window.setProcessing({texto_safe});")

    async def execute_action():
        nonlocal current_id
        global current_left_module_html, last_espera_respuesta, ack_audio_playing, ack_finished_event, _pending_ack_release_id
        global current_reasoning_mode, awaiting_reasoning_confirmation, current_engine_status

        is_reasoning_run = (current_reasoning_mode == "HIGH")
        reasoning_fallback_occurred = False
        ack_dispatched = False
        final_dispatched = False

        # ----------------------------------------------------------------------
        # TRACK A: Banco de Instant ACKs en RAM (< 20 ms) (RF-16, RF-17, RF-19)
        # ----------------------------------------------------------------------
        if cached_acks_manager:
            ack_text, ack_b64 = cached_acks_manager.select_ack(texto, is_reasoning_high=is_reasoning_run)
            if ack_b64 and dock_window and global_interaction_id == current_id:
                print(f"[Backend] Despachando Instant ACK de RAM en < 20 ms (#{current_id}): '{ack_text}'")
                ack_audio_playing = True
                _pending_ack_release_id = current_id
                current_engine_status = "REASONING_HIGH" if is_reasoning_run else "SPEAKING"
                b64_safe = json.dumps(ack_b64)
                ack_orb_label = "[Razonamiento Avanzado]" if is_reasoning_run else ack_text
                ack_text_safe = json.dumps(ack_orb_label)
                try:
                    dock_window.evaluate_js(
                        f"if(typeof window.playAkaiVoice === 'function') window.playAkaiVoice({b64_safe}, {ack_text_safe}, null, false, 'ack');"
                    )
                    ack_dispatched = True
                    if tray_manager_instance:
                        tray_manager_instance.update_status("REASONING_HIGH" if is_reasoning_run else "SPEAKING")
                except Exception:
                    ack_audio_playing = False
                    if _pending_ack_release_id == current_id:
                        _pending_ack_release_id = 0

        if not ack_dispatched and global_interaction_id == current_id:
            if _pending_ack_release_id == current_id:
                _pending_ack_release_id = 0
            release_media_hold("thinking_no_ack")

        async def generate_tts(text_to_speak: str):
            return await synthesize_speech_bytes(text_to_speak, rate="+0%")

        # ----------------------------------------------------------------------
        # TRACK B: Vía Analítica - Deep Brain (Gemini en agy.exe)
        # ----------------------------------------------------------------------
        try:
            # Si se activó razonamiento avanzado y el demonio aún no está en HIGH, conmutar concurrentemente
            if is_reasoning_run and daemon.current_reasoning_mode != "HIGH":
                print(f"[Backend] Conmutando demonio a HIGH concurrentemente...")
                switched = await daemon.switch_reasoning_mode("HIGH")
                if not switched:
                    print("[Backend] Conmutación a HIGH abortada por watchdog/error. Sincronizando UI y estado a modo base LOW...")
                    reasoning_fallback_occurred = True
                    current_reasoning_mode = "LOW"
                    is_reasoning_run = False
                    current_engine_status = "SPEAKING" if ack_audio_playing else "THINKING"
                    set_deep_focus_ui(False)
                    if tray_manager_instance:
                        tray_manager_instance.update_status("SPEAKING" if ack_audio_playing else "THINKING")

            def stream_callback(status_label: str):
                global current_engine_status
                if dock_window and global_interaction_id == current_id:
                    current_engine_status = "REASONING_HIGH" if is_reasoning_run else "THINKING"
                    status_safe = json.dumps(status_label)
                    dock_window.evaluate_js(f"if(typeof window.setStreamingStatus === 'function') window.setStreamingStatus({status_safe});")

            # Inferencia profunda y uso de herramientas (PowerShell nativo, MCP, LTM, skills)
            response = await daemon.send_instruction(texto, on_stream_callback=stream_callback)

            if global_interaction_id != current_id:
                print(f"[Backend] Interacción #{current_id} descartada por nueva orden durante Deep Brain.")
                return

            model_fallback_pair: Optional[Tuple[str, str]] = None
            if response.get("error_code"):
                err_code = str(response["error_code"])
                log_technical_error("Core", err_code, response.get("error_detail") or response.get("voz") or err_code, repo_root=_REPO_ROOT)
                if err_code == "MODEL_NOT_ALLOWED" and (response.get("failed_model") or current_reasoning_mode == "HIGH"):
                    failed_lbl, base_lbl = refresh_models_for_fallback(_REPO_ROOT, response.get("failed_model"))
                    _push_preset_to_dock(get_active_preset(_REPO_ROOT))
                    current_reasoning_mode, is_reasoning_run, awaiting_reasoning_confirmation = "LOW", False, False
                    set_deep_focus_ui(False)
                    if tray_manager_instance:
                        tray_manager_instance.update_status("THINKING")
                    await daemon.switch_reasoning_mode("LOW")
                    retry_resp = await daemon.send_instruction(texto, on_stream_callback=stream_callback)
                    if global_interaction_id != current_id:
                        return
                    if not retry_resp.get("error_code") and not retry_resp.get("quota_exceeded"):
                        model_fallback_pair, response = (failed_lbl, base_lbl), retry_resp
                    elif retry_resp.get("quota_exceeded"):
                        response = retry_resp
                    else:
                        response = format_runtime_dock_payload(str(retry_resp.get("error_code") or "AGY_OUTPUT_INVALID"))
                else:
                    response = format_runtime_dock_payload(err_code)

            is_quota_exceeded_turn = bool(response.get("quota_exceeded"))
            if is_quota_exceeded_turn and quota_monitor:
                quota_payload = await quota_monitor.handle_quota_exhausted(
                    response.get("quota_error_text", ""),
                    current_model=getattr(daemon, "current_model", ""),
                )
                if global_interaction_id != current_id:
                    print(f"[Backend] Interacción #{current_id} descartada tras manejo de cuota 429.")
                    return

                if current_reasoning_mode == "HIGH" or is_reasoning_run:
                    print("[Backend] Cuota 429 alcanzada en modo HIGH. Revirtiendo estado visual y daemon a LOW...")
                    current_reasoning_mode = "LOW"
                    awaiting_reasoning_confirmation = False
                    is_reasoning_run = False
                    set_deep_focus_ui(False)
                    if daemon and daemon.current_reasoning_mode != "LOW" and backend_async_loop.loop.is_running():
                        backend_async_loop.submit(daemon.switch_reasoning_mode("LOW"))

                if quota_payload.get("snapshot"):
                    _push_tokens_snapshot_to_ui(quota_payload["snapshot"])

                response = quota_payload

            voz = response.get("voz", "")
            if reasoning_fallback_occurred and not is_quota_exceeded_turn and voz:
                voz = f"El modo avanzado no respondió a tiempo, así que lo resolví con el modelo base. {voz}"
            texto_orbe = sanitize_orb_text(response.get("texto_orbe", "").strip())
            modulo_izquierdo = response.get("modulo_izquierdo")
            if model_fallback_pair and not is_quota_exceeded_turn:
                voz, modulo_izquierdo = build_model_fallback_notice(voz, modulo_izquierdo, *model_fallback_pair)
            espera = response.get("espera_respuesta", False)
            recovered = response.get("recovered", False)
            last_espera_respuesta = espera

            print(f"[Backend] Deep Brain Response (#{current_id}): voz='{voz[:60]}...' | orbe='{texto_orbe}' | split={bool(modulo_izquierdo)} | espera={espera}")

            if recovered and dock_window:
                dock_window.evaluate_js("if(typeof window.setRecoveryStatus === 'function') window.setRecoveryStatus('[Restableciendo núcleo...]');")

            html_rendered = None
            if modulo_izquierdo:
                html_rendered = parse_markdown_to_html(modulo_izquierdo)
                current_left_module_html = html_rendered

            # Síntesis TTS en memoria de la respuesta definitiva
            audio_bytes = await generate_tts(voz)
            b64_audio = ""
            if audio_bytes:
                b64_audio = base64.b64encode(audio_bytes).decode('utf-8')

            if global_interaction_id != current_id:
                print(f"[Backend] Interacción #{current_id} descartada antes de reproducir audio final.")
                return

            # Liberar candado de Wake Word al iniciar locución final de Gemini (RF-25)
            if audio:
                audio.is_processing_locked = False
            if _pending_ack_release_id == current_id:
                _pending_ack_release_id = 0

            print(f"[Backend] Despachando locución final de Gemini (#{current_id}): '{texto_orbe}'")
            current_engine_status = "REASONING_HIGH" if is_reasoning_run else "SPEAKING"
            if tray_manager_instance:
                if is_reasoning_run:
                    tray_manager_instance.update_status("REASONING_HIGH")
                else:
                    tray_manager_instance.update_status("SPEAKING")

            # Coordinación visual según estado (Mini-Visualizador, Ventana Grande o Dock Normal)
            # visualizer.js ejecuta el ducking de 120 ms automáticamente sobre el acuse de RAM si aún suena
            acquire_media_hold("speaking_final")
            final_dispatched = True
            _dispatch_final_ui_response(
                b64_audio=b64_audio,
                texto_orbe=texto_orbe,
                html_rendered=html_rendered,
                espera=espera,
            )
            if not dock_window and global_interaction_id == current_id:
                release_media_hold("final_no_dock")

            # Sincronización en caliente de Fast-Path si el cerebro mutó fast_path_config.json durante el turno
            if fast_path_router and hasattr(fast_path_router, "config_manager"):
                try:
                    if fast_path_router.config_manager.reload_if_changed():
                        _push_fastpath_state_to_ui()
                except Exception as fp_sync_err:
                    logging.debug(f"[FastPath] Error en recarga post-turno: {fp_sync_err}")

            # Refresco post-turno condicional (0 tokens extra en reposo) solo si Tokens es visible (Spec 023 RF-2)
            if (
                not is_quota_exceeded_turn
                and quota_monitor
                and is_expanded_open
                and expanded_window_mode == "console"
                and console_active_tab == "tokens"
            ):
                async def _refresh_tokens_post_turn() -> None:
                    try:
                        snap = await quota_monitor.get_usage(force=False, timeout=15.0)
                        _push_tokens_snapshot_to_ui(snap)
                    except Exception:
                        pass

                asyncio.create_task(_refresh_tokens_post_turn())

        except Exception as ex:
            print(f"[Backend] Excepción en Deep Brain: {ex}")
            logging.error(f"[DeepBrain] Excepción en ejecución: {ex}")
            if _pending_ack_release_id == current_id:
                _pending_ack_release_id = 0
            if global_interaction_id == current_id and not final_dispatched:
                release_media_hold("turn_aborted")
        finally:
            if audio:
                audio.is_processing_locked = False

    current_command_task = backend_async_loop.submit(execute_action())

is_audio_fallback: bool = False
audio_fallback_reason: str = ""
fallback_voice_announced: bool = False

def announce_fallback_voice():
    """Sintetiza y emite anuncio auditivo explícito comunicando el estado de contingencia al usuario (Spec 010)."""
    global fallback_voice_announced, is_standby, current_engine_status
    if fallback_voice_announced:
        return
    fallback_voice_announced = True

    async def _speak():
        global is_standby, current_engine_status
        try:
            text = "Atención: Modo de contingencia activo. El archivo de palabra clave no fue encontrado. Respondiendo a la palabra clave Alexa."
            buffer = await synthesize_speech_bytes(text)
            if buffer and dock_window:
                b64 = base64.b64encode(buffer).decode('utf-8')
                is_standby = False
                current_engine_status = "SPEAKING"
                acquire_media_hold("speaking_final")
                set_window_visible(dock_window, True)
                dock_window.evaluate_js("if(typeof window.emergeFromTaskbar === 'function') window.emergeFromTaskbar();")
                dock_window.evaluate_js(
                    f"if(typeof window.playAkaiVoice === 'function') window.playAkaiVoice({json.dumps(b64)}, 'Modo contingencia [Alexa]', null, false, 'final');"
                )
        except Exception as e:
            logging.error(f"[Core] Error emitiendo locución de contingencia: {e}")

    if backend_async_loop and backend_async_loop.loop.is_running():
        backend_async_loop.submit(_speak())

def on_audio_fallback(is_fallback: bool, reason: str):
    global is_audio_fallback, audio_fallback_reason, current_engine_status
    is_audio_fallback = is_fallback
    audio_fallback_reason = reason
    if is_fallback:
        print(f"[Backend] Estado de contingencia Wake Word activo: {reason}")
        if current_engine_status in ("STANDBY", "WAITING"):
            current_engine_status = "FALLBACK"
    elif current_engine_status == "FALLBACK":
        current_engine_status = "STANDBY" if is_standby else "WAITING"
    if dock_window:
        js = f"if(typeof window.setFallbackStatus === 'function') window.setFallbackStatus({json.dumps(is_fallback)}, {json.dumps(reason)});"
        dock_window.evaluate_js(js)
        if is_fallback:
            announce_fallback_voice()

def on_timeout():
    global current_reasoning_mode, awaiting_reasoning_confirmation, awaiting_shutdown_confirmation, pending_fast_path_intent, current_engine_status, _pending_ack_release_id
    print("[Backend] Timeout de micrófono detectado.")
    _pending_ack_release_id = 0
    pending_fast_path_intent = None
    awaiting_shutdown_confirmation = False
    _dictation_prompt_done_event.set()
    release_media_hold("timeout")
    if audio_engine_instance:
        audio_engine_instance.is_processing_locked = False
    if current_reasoning_mode == "HIGH" or awaiting_reasoning_confirmation:
        print("[Backend] Timeout en modo razonamiento extendido. Revirtiendo a modo base LOW (Bias a Base)...")
        current_reasoning_mode = "LOW"
        awaiting_reasoning_confirmation = False
        current_engine_status = "STANDBY" if is_standby else ("FALLBACK" if is_audio_fallback else "WAITING")
        set_deep_focus_ui(False)
        if daemon_instance and backend_async_loop.loop.is_running():
            backend_async_loop.submit(daemon_instance.switch_reasoning_mode("LOW"))
        _sync_idle_tray_and_mic_lock_status()
    else:
        current_engine_status = "STANDBY" if is_standby else ("FALLBACK" if is_audio_fallback else "WAITING")
        _sync_idle_tray_and_mic_lock_status()
    if dock_window:
        dock_window.evaluate_js("if(typeof window.setTimeoutFeedback === 'function') window.setTimeoutFeedback();")
        _push_mic_lock_state_to_ui()

def on_audio_processing():
    global current_engine_status
    print("[Backend] Transcripción de audio en curso...")
    current_engine_status = "THINKING"
    if tray_manager_instance:
        tray_manager_instance.update_status("THINKING")
    if dock_window:
        dock_window.evaluate_js("if(typeof window.setProcessing === 'function') window.setProcessing('PROCESANDO AUDIO...');")

def _wait_dictation_prompt_or_abort(timeout_sec: float = 4.5) -> bool:
    """Espera sincronizada del fin de reproducción del aviso de dictado o aborto inmediato (slices 50 ms)."""
    deadline = time.monotonic() + max(0.05, float(timeout_sec))
    while time.monotonic() < deadline:
        if _dictation_prompt_done_event.is_set():
            return True
        if audio_engine_instance and audio_engine_instance._abort_listen.is_set():
            return False
        if is_standby:
            return False
        _dictation_prompt_done_event.wait(timeout=0.05)

    if _dictation_prompt_done_event.is_set():
        return True
    if audio_engine_instance and audio_engine_instance._abort_listen.is_set():
        return False
    logging.warning(f"[Dictation] Timeout defensivo ({timeout_sec:.1f}s) esperando fin de aviso vocal; reabriendo ciclo.")
    _dictation_prompt_done_event.set()
    return False

def on_dictation_cue(
    cue_type: str,
    segment_idx: int,
    wait_for_finish: bool = False,
    wait_previous_first: bool = False,
) -> None:
    """Reproduce avisos vocales de transición/reintento pre-cacheados en RAM como Track A ('ack')."""
    global current_engine_status
    if audio_engine_instance and audio_engine_instance._abort_listen.is_set():
        return

    if wait_previous_first:
        _wait_dictation_prompt_or_abort(timeout_sec=3.5)
        if audio_engine_instance and audio_engine_instance._abort_listen.is_set():
            return

    if not cached_acks_manager:
        return

    cue_text, cue_b64 = cached_acks_manager.select_dictation_cue(cue_type)
    if not cue_b64 or not dock_window:
        _dictation_prompt_done_event.set()
        return

    _dictation_prompt_done_event.clear()
    current_engine_status = "SPEAKING"
    if tray_manager_instance:
        tray_manager_instance.update_status("SPEAKING")

    b64_safe = json.dumps(cue_b64)
    text_safe = json.dumps(sanitize_orb_text(cue_text))
    try:
        dispatched = dock_window.evaluate_js(
            f"(function(){{ if(typeof window.playAkaiVoice === 'function'){{ window.playAkaiVoice({b64_safe}, {text_safe}, null, false, 'ack'); return true; }} return false; }})()"
        )
        if not dispatched:
            _dictation_prompt_done_event.set()
            return
    except Exception as exc:
        logging.warning(f"[Dictation] Error invocando playAkaiVoice para '{cue_type}': {exc}")
        _dictation_prompt_done_event.set()
        return

    if wait_for_finish:
        _wait_dictation_prompt_or_abort(timeout_sec=4.5)

def on_dictation_state(phase: str, segment_idx: int) -> None:
    """Actualiza estado visual y de bandeja durante transiciones de dictado continuo por lotes."""
    global current_engine_status
    if audio_engine_instance and audio_engine_instance._abort_listen.is_set():
        return

    seg_num = max(1, int(segment_idx))
    if phase == "processing":
        if _dictation_prompt_done_event.is_set():
            current_engine_status = "THINKING"
            if tray_manager_instance:
                tray_manager_instance.update_status("THINKING")
        if dock_window:
            label_safe = json.dumps(f"PROCESANDO PARTE {seg_num}...")
            dock_window.evaluate_js(
                f"if(typeof window.setProcessing === 'function') window.setProcessing({label_safe});"
            )
    elif phase in ("listening", "listening_retry"):
        is_retry = (phase == "listening_retry")
        current_engine_status = "LISTENING"
        if tray_manager_instance:
            tray_manager_instance.update_status("LISTENING")
        if dock_window:
            retry_js = "true" if is_retry else "false"
            dock_window.evaluate_js(
                f"if(typeof window.setListening === 'function') window.setListening({seg_num}, {retry_js});"
            )

# ==============================================================================
# CONTROL DE CICLO DE VIDA, SYSTEM TRAY Y ARRANQUE NATIVO
# ==============================================================================
async def synthesize_speech_bytes(text_to_speak: str, rate: str = "+0%") -> bytes | None:
    """Sintetiza locución TTS en memoria con la jerarquía de contingencia oficial: Catalina -> Dalia."""
    if not text_to_speak:
        return None
    import edge_tts
    ensure_edge_tts_patched()
    for idx, (voice_id, voice_label) in enumerate(VOICE_CASCADE):
        max_attempts = PRIMARY_VOICE_MAX_ATTEMPTS if idx == 0 else 1
        for attempt in range(1, max_attempts + 1):
            try:
                communicate = edge_tts.Communicate(
                    text_to_speak,
                    voice=voice_id,
                    pitch="+0Hz",
                    rate=rate,
                    volume="+0%",
                    connect_timeout=8,
                    receive_timeout=20,
                )
                b = bytearray()
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        b.extend(chunk["data"])
                if len(b) == 0:
                    raise RuntimeError("Empty audio buffer received from Edge-TTS")

                if idx == 0 and attempt > 1:
                    logging.info(
                        f"[Core] TTS recuperado con {voice_label} ({voice_id}) "
                        f"en intento {attempt}/{max_attempts}."
                    )
                elif idx > 0:
                    logging.warning(
                        f"[Core] TTS sintetizado con éxito usando voz de contingencia: {voice_label} ({voice_id})"
                    )
                return bytes(b)
            except Exception as e:
                if attempt < max_attempts:
                    delay = PRIMARY_VOICE_RETRY_DELAYS[
                        min(attempt - 1, len(PRIMARY_VOICE_RETRY_DELAYS) - 1)
                    ]
                    logging.warning(
                        f"[Core] Fallo transitorio TTS con {voice_label} ({voice_id}) "
                        f"[intento {attempt}/{max_attempts}]: {e}. Reintentando en {delay:.2f}s..."
                    )
                    await asyncio.sleep(delay)
                else:
                    logging.warning(
                        f"[Core] Error en síntesis TTS con {voice_label} ({voice_id}) "
                        f"tras {max_attempts} intento(s): {e}. Probando siguiente voz en cascada..."
                    )
                    await asyncio.sleep(0.15)

    logging.error("[Core] Error crítico: Todas las voces en la cadena de contingencia fallaron para la locución.")
    return None

def _wait_for_internet_connection(timeout_seconds: float = 2.0) -> bool:
    """Verifica rápidamente la conexión a Internet delegando en onboarding_manager."""
    return check_internet_fast(timeout_seconds=timeout_seconds)

def _push_preset_to_dock(preset: str) -> None:
    labels_js = json.dumps(get_preset_display_labels(preset, repo_root=_REPO_ROOT))
    preset_js = json.dumps(preset)
    try:
        if dock_window:
            dock_window.evaluate_js(
                f"if(typeof window.setModelLabelsState === 'function') window.setModelLabelsState({labels_js});"
                f"if(typeof window.setConsumptionPresetState === 'function') window.setConsumptionPresetState({preset_js}, {labels_js});"
            )
        if expanded_window:
            expanded_window.evaluate_js(f"if(typeof window.setModelLabelsState === 'function') window.setModelLabelsState({labels_js});")
    except Exception:
        pass

def _open_onboarding_window_from_core(focus_section: Optional[str] = None, open_custom: bool = False) -> Dict[str, Any]:
    """Abre o enfoca la 3.ª ventana de Onboarding delegando en onboarding_manager."""
    return open_onboarding_window(
        repo_root=_REPO_ROOT, icon_path=os.path.join(_REPO_ROOT, "assets", "akai.ico"),
        on_preset_changed=_push_preset_to_dock, focus_section=focus_section, open_custom=open_custom,
        on_completed_restart=lambda is_first=True: threading.Thread(target=restart_akai, args=(["--post-onboarding"] if is_first else ["--deploy"],), daemon=True).start(),
    )

def _set_onboarding_ui_state(speaking: bool, html_rendered: Optional[str] = None, espera_respuesta: bool = False) -> None:
    global onboarding_pending, is_standby, is_minimized, is_settings_open
    global current_engine_status, current_left_module_html, last_espera_respuesta
    onboarding_pending = False
    last_espera_respuesta = bool(speaking and espera_respuesta)
    if speaking:
        is_standby = is_minimized = is_settings_open = False
        current_engine_status = "SPEAKING"
        current_left_module_html = html_rendered
    else:
        is_standby = True
        current_engine_status = "STANDBY"
        if audio_engine_instance:
            audio_engine_instance.is_processing_locked = False
        _sync_idle_tray_and_mic_lock_status()
        if dock_window:
            try:
                dock_window.evaluate_js("if(typeof window.collapseToTaskbar === 'function') window.collapseToTaskbar();")
            except Exception:
                pass

def _onboarding_dock_hooks(espera_respuesta: bool = False) -> Dict[str, Any]:
    return {
        "synthesize_tts_fn": synthesize_speech_bytes, "backend_loop": backend_async_loop,
        "dock_loaded_event": _dock_loaded_event, "dock_window": dock_window,
        "audio_engine": audio_engine_instance, "tray_manager": tray_manager_instance,
        "acquire_media_hold_fn": acquire_media_hold,
        "set_dock_hit_region_fn": lambda has_left: set_dock_hit_region(has_left_module=has_left),
        "set_window_visible_fn": set_window_visible, "parse_markdown_fn": parse_markdown_to_html,
        "sanitize_orb_fn": sanitize_orb_text,
        "on_speaking_started_fn": lambda html_r: _set_onboarding_ui_state(True, html_r, espera_respuesta),
    }

def _run_onboarding_presentation() -> None:
    """Delega la secuencia de primer arranque a onboarding_manager sin sellar prematuramente."""
    global _onboarding_in_progress
    with _onboarding_lock:
        if not onboarding_pending or _onboarding_in_progress:
            return
        _onboarding_in_progress = True
    try:
        run_first_run_sequence(
            repo_root=os.path.abspath(os.path.join(backend_dir, "..", "..")),
            release_media_hold_fn=release_media_hold,
            on_fallback_standby_fn=lambda: _set_onboarding_ui_state(False),
            open_window_fn=_open_onboarding_window_from_core,
            **_onboarding_dock_hooks(False),
        )
    finally:
        _onboarding_in_progress = False


def _run_startup_greeting(delay_seconds: float = 0.0):
    """Ejecuta el saludo orgánico dinámico de inicio de sistema en segundo plano."""
    try:
        # Arranque instantáneo (sin espera artificial si delay_seconds es 0)
        if delay_seconds > 0:
            time.sleep(delay_seconds)
        print("[Backend] Preparando saludo de inicio con Windows...")
        logging.info("[Core] Preparando saludo de inicio de sesión con Windows...")

        # Sondeo rápido de conexión a Internet (inmediato si ya está conectado)
        has_internet = _wait_for_internet_connection(timeout_seconds=2.0)
        logging.info(f"[Core] Estado de conexión a internet para inicio: {has_internet}")

        now = datetime.now()
        hour = now.hour

        # Calibración de franjas horarias solicitadas por el usuario:
        # 5:00 a 11:59 -> buenos días
        # 12:00 a 18:59 -> buenas tardes
        # 19:00 a 4:59 -> buenas noches
        if 5 <= hour < 12:
            saludo_horario = "buenos días"
        elif 12 <= hour < 19:
            saludo_horario = "buenas tardes"
        else:
            saludo_horario = "buenas noches"

        dias_es = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
        dia_sem = dias_es[now.weekday()]
        hora_str = now.strftime("%I:%M %p").lstrip('0')

        repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        profile = get_user_profile(repo_root=repo_root)
        nombre_usuario = profile.name
        name_suffix = f", {nombre_usuario}" if nombre_usuario else ""
        saludo_cap = saludo_horario.capitalize()

        text_to_speak = None
        texto_orbe = f"{saludo_cap}{name_suffix}"

        # 1. Contingencia REAL sin red en el arranque (solo si el sondeo arrojó false)
        if not has_internet:
            logging.warning("[Core] Sin conexión a internet confirmada tras 15s de sondeo. Activando contingencia de red pendiente.")
            if nombre_usuario:
                text_to_speak = (
                    f"Sistema activado, {nombre_usuario}, pero la conexión a internet sigue pendiente. "
                    "Permaneceré en reposo hasta que haya conexión."
                )
            else:
                text_to_speak = (
                    "Sistema activado, pero la conexión a internet sigue pendiente. "
                    "Permaneceré en reposo hasta que haya conexión."
                )
            texto_orbe = "Conexión pendiente"
        else:
            # 2. Conexión confirmada: Saludo rápido determinista (< 100 ms) con hora y clima dinámico (Spec 020)
            try:
                tiempo_natural = get_current_time_natural()
                hora_locucion = tiempo_natural.voz
                weather_info = (
                    fetch_local_weather(profile.location_text, repo_root=repo_root)
                    if profile.location_text
                    else None
                )

                if weather_info is not None:
                    temp, clima_desc, display_city = weather_info
                    temp_int = int(round(temp))
                    temp_words = number_to_spanish_words(temp_int)
                    greetings_pool = [
                        f"{saludo_cap}{name_suffix}. {hora_locucion} En {display_city} tenemos {temp_words} grados con {clima_desc}. Que tengas una excelente jornada, ya estoy lista para lo que necesites.",
                        f"{saludo_cap}{name_suffix}. Hoy es {dia_sem}, {hora_locucion.lower()} Tenemos {temp_words} grados y {clima_desc} en {display_city}. Lista para acompañarte hoy.",
                        f"{saludo_cap}{name_suffix}. {hora_locucion} El clima actual en {display_city} es de {temp_words} grados con {clima_desc}. Deseo que tengas una sesión muy productiva, aquí estoy para lo que me pidas.",
                        f"{saludo_cap}{name_suffix}. Ya son {hora_locucion.replace('Son ', '').replace('Es ', '').rstrip('.')} en {display_city}, con {temp_words} grados y {clima_desc}. Todo el sistema está listo y a tu disposición.",
                        f"{saludo_cap}{name_suffix}. {hora_locucion} En {display_city} tenemos {temp_words} grados con {clima_desc}. Espero que tengas un gran día, dime en qué te colaboro.",
                    ]
                    text_to_speak = random.choice(greetings_pool)
                else:
                    greetings_no_weather = [
                        f"{saludo_cap}{name_suffix}. {hora_locucion} Ya estoy lista para lo que necesites.",
                        f"{saludo_cap}{name_suffix}. Hoy es {dia_sem}, {hora_locucion.lower()} Lista para acompañarte hoy.",
                        f"{saludo_cap}{name_suffix}. {hora_locucion} Todo el sistema está listo y a tu disposición.",
                    ]
                    text_to_speak = random.choice(greetings_no_weather)

                texto_orbe = sanitize_ack_orb_text(f"{saludo_cap}{name_suffix}")
                logging.info(f"[Core] Saludo de inicio rápido generado localmente (< 100 ms): '{text_to_speak}'")
            except Exception as e_greet:
                logging.warning(f"[Core] Error generando saludo local: {e_greet}")
                text_to_speak = f"{saludo_cap}{name_suffix}. Hoy es {dia_sem}, {hora_str}. Lista para lo que necesites."
                texto_orbe = sanitize_ack_orb_text(f"{saludo_cap}{name_suffix}")

        b64_audio = None
        if backend_async_loop.loop.is_running():
            try:
                logging.info(f"[Core] Sintetizando locución de saludo ('{text_to_speak[:50]}...') vía TTS...")
                future_tts = asyncio.run_coroutine_threadsafe(synthesize_speech_bytes(text_to_speak), backend_async_loop.loop)
                # Timeout generoso de 25.0s para Edge-TTS durante el arranque de Windows
                audio_bytes = future_tts.result(timeout=25.0)
                if audio_bytes:
                    b64_audio = base64.b64encode(audio_bytes).decode('utf-8')
                    logging.info(f"[Core] Audio TTS de saludo sintetizado con éxito ({len(audio_bytes)} bytes)")
                else:
                    logging.warning("[Core] synthesize_speech_bytes retornó None")
            except Exception as e_tts:
                print(f"[Backend] Error en síntesis de saludo de inicio: {e_tts}")
                logging.error(f"[Core] Error en síntesis de saludo de inicio ({type(e_tts).__name__}): {e_tts}")

        # REGLA ZERO-BLOATWARE / ANTI-GLITCH: Si no hay audio sintetizado, permanecer silenciosamente en Standby
        if not b64_audio:
            logging.warning("[Core] Saludo de inicio no tiene audio sintetizado. Permaneciendo en Standby para no mostrar dock vacío.")
            return

        global is_standby, current_engine_status

        # Asegurar que dock_window y DOM (incluyendo voice_volume) estén cargados antes del saludo
        wait_dock_loops = 0
        while not dock_window and wait_dock_loops < 40:
            time.sleep(0.1)
            wait_dock_loops += 1

        if not _dock_loaded_event.wait(timeout=8.0) or not dock_window:
            logging.warning("[Core] dock_window no disponible tras espera; cancelando saludo.")
            return

        is_standby = False
        current_engine_status = "SPEAKING"

        set_window_visible(dock_window, True)
        if tray_manager_instance:
            tray_manager_instance.update_status("SPEAKING")

        dock_window.evaluate_js("if(typeof window.emergeFromTaskbar === 'function') window.emergeFromTaskbar();")
        acquire_media_hold("startup")
        dock_window.evaluate_js(
            f"if(typeof window.playAkaiVoice === 'function') window.playAkaiVoice({json.dumps(b64_audio)}, {json.dumps(texto_orbe)}, null, false, 'startup');"
        )
    except Exception as e:
        print(f"[Backend] Error en saludo de inicio (retornando a Standby): {e}")
        release_media_hold("startup_error")
        if dock_window:
            dock_window.evaluate_js("if(typeof window.collapseToTaskbar === 'function') window.collapseToTaskbar();")

def deploy_akai_idle(preserve_split: bool = True) -> bool:
    """Despliega el Dock normal de Akai en espera pasiva (WAITING) sin activar el micrófono."""
    global is_standby, is_minimized, is_settings_open, current_engine_status
    if not _dock_loaded_event.wait(timeout=5.0) or not dock_window:
        return False

    try:
        _next_transition_epoch()
        was_standby = is_standby
        was_minimized = is_minimized
        is_standby = False
        is_minimized = False
        is_settings_open = False

        if current_engine_status == "STANDBY" or was_standby or was_minimized:
            current_engine_status = "FALLBACK" if is_audio_fallback else "WAITING"
        _sync_idle_tray_and_mic_lock_status()
        _push_mic_lock_state_to_ui()

        dock_window.evaluate_js("if(typeof window.setSettingsPanelOpen === 'function') window.setSettingsPanelOpen(false, true);")
        if was_minimized:
            dock_window.evaluate_js("if(typeof window.exitMiniMode === 'function') window.exitMiniMode(true);")

        has_left = bool(preserve_split and current_left_module_html and not is_expanded_open)
        if has_left:
            html_safe = json.dumps(current_left_module_html)
            dock_window.evaluate_js(f"if(typeof window.setSplitView === 'function') window.setSplitView({html_safe}, true);")
        else:
            dock_window.evaluate_js("if(typeof window.clearSplitView === 'function') window.clearSplitView(true);")

        set_dock_geometry_mode(has_left_module=has_left, update_region=False)
        set_dock_hit_region(has_left_module=has_left)
        _apply_webview_zoom_factor(dock_window, current_effective_dock_scale)
        set_window_visible(dock_window, True)
        if was_standby or was_minimized:
            dock_window.evaluate_js("if(typeof window.emergeFromTaskbar === 'function') window.emergeFromTaskbar();")
        if current_engine_status in ("WAITING", "FALLBACK", "STANDBY"):
            dock_window.evaluate_js("if(typeof window.setWaiting === 'function') window.setWaiting();")
        if is_expanded_open and expanded_window:
            set_window_visible(expanded_window, True)
        print("[Backend] Akai desplegado en espera pasiva (sin escucha) vía Tray.")
        return True
    except Exception as exc:
        logging.warning(f"[Tray] Error desplegando Akai en espera pasiva: {exc}")
        return False


def open_console_from_tray() -> bool:
    """Despliega a Akai sin activar el micrófono y abre la Consola en vivo directamente."""
    if not deploy_akai_idle(preserve_split=False):
        return False
    try:
        return _open_console_internal_sync()
    except Exception as exc:
        logging.warning(f"[Tray] Error abriendo Consola desde Tray: {exc}")
        return False


def wake_up_to_listening():
    """Despierta a Akai inmediatamente a modo LISTENING desplegando el Dock y activando el micrófono."""
    global current_engine_status
    if onboarding_pending or _onboarding_in_progress:
        print("[Backend] Primera activación detectada con onboarding pendiente -> Iniciando presentación de bienvenida...")
        if not _onboarding_in_progress:
            threading.Thread(target=_run_onboarding_presentation, daemon=True).start()
        return

    print("[Backend] Despertar a LISTENING solicitado (vía Tray/IPC/CLI)...")
    current_engine_status = "LISTENING"
    acquire_media_hold("listening")
    if tray_manager_instance:
        tray_manager_instance.update_status("LISTENING")

    if audio_engine_instance:
        audio_engine_instance.trigger_auto_mic()
    else:
        on_wake_word_detected()

def restart_akai(extra_args: Optional[List[str]] = None):
    """Ejecuta un reinicio completo en caliente de Akai."""
    global _akai_shutting_down
    _akai_shutting_down = True
    print("[Backend] Reiniciando Akai en caliente...")
    release_media_hold("restart", immediate=True)
    if tray_manager_instance:
        tray_manager_instance.update_status("STANDBY")

    # 1. Detener servicios existentes
    try:
        if daemon_instance and backend_async_loop.loop.is_running():
            backend_async_loop.run_sync(daemon_instance.stop(), timeout=1.5)
        backend_async_loop.stop()
    except Exception:
        pass
    for svc, method in ((audio_engine_instance, "stop"), (tray_manager_instance, "stop"), (single_instance_manager, "release")):
        if svc:
            try:
                getattr(svc, method)()
            except Exception:
                pass

    # 2. Lanzar nueva instancia desacoplada
    try:
        core_path = os.path.abspath(__file__)
        repo_root = os.path.dirname(os.path.dirname(os.path.dirname(core_path)))
        python_dir = os.path.dirname(sys.executable)
        pythonw_cand = os.path.join(python_dir, "pythonw.exe")
        target_py = pythonw_cand if os.path.exists(pythonw_cand) else sys.executable
        CREATE_NO_WINDOW = 0x08000000

        subprocess.Popen(
            [target_py, core_path, *(extra_args or ["--deploy"])],
            cwd=repo_root,
            env=build_refreshed_env(),
            creationflags=CREATE_NO_WINDOW,
        )
    except Exception as e:
        print(f"[Backend] Error lanzando nuevo proceso en reinicio: {e}")

    # 3. Salir del proceso actual
    _close_windows_and_exit()

def exit_akai():
    """Ejecuta el apagado ordenado y completo de Akai."""
    global _akai_shutting_down
    _akai_shutting_down = True
    print("[Backend] Apagando Akai limpiamente...")
    release_media_hold("exit", immediate=True)
    try:
        if audio_engine_instance:
            audio_engine_instance.stop()
    except Exception:
        pass

    try:
        if daemon_instance and backend_async_loop.loop.is_running():
            backend_async_loop.run_sync(daemon_instance.stop(), timeout=1.5)
        backend_async_loop.stop()
    except Exception:
        pass
    try:
        if tray_manager_instance:
            tray_manager_instance.stop()
    except Exception:
        pass
    try:
        if single_instance_manager:
            single_instance_manager.release()
    except Exception:
        pass

    _close_windows_and_exit()

def _close_windows_and_exit():
    try:
        destroy_onboarding_window()
    except Exception:
        pass
    try:
        if dock_window:
            dock_window.destroy()
    except Exception:
        pass
    try:
        if expanded_window:
            expanded_window.destroy()
    except Exception:
        pass
    import os
    os._exit(0)

# ==============================================================================
# ENTRADA PRINCIPAL (MAIN)
# ==============================================================================
def main():
    global daemon_instance, audio_engine_instance, search_engine_instance, instant_ack_speaker
    global dock_window, expanded_window, tray_manager_instance, single_instance_manager
    global is_standby, fast_path_router, cached_acks_manager, onboarding_pending, current_voice_volume
    global current_mic_lock_enabled, current_mic_lock_exclusions
    global media_controller_instance, current_media_lock_enabled, current_media_duck_volume, current_media_exclusions
    global current_requested_ui_scale, current_effective_dock_scale, current_effective_mini_scale, current_effective_expanded_scale

    parser = argparse.ArgumentParser(description="Akai OS Assistant")
    parser.add_argument("--startup", action="store_true", help="Inicia Akai silenciosamente en reposo (STANDBY)")
    parser.add_argument("--standby", action="store_true", help="Inicia Akai en reposo (STANDBY)")
    parser.add_argument("--wake", action="store_true", help="Despierta Akai inmediatamente en modo LISTENING")
    parser.add_argument("--test-greeting", action="store_true", help="Prueba inmediata del saludo de inicio con logs en vivo")
    parser.add_argument("--onboarding", action="store_true", help="Abre el Asistente Inicial de Onboarding")
    parser.add_argument("--post-onboarding", action="store_true", help="Despliega Akai tras completar Onboarding")
    parser.add_argument("--deploy", action="store_true", help="Despliega Akai en espera pasiva (WAITING) sin escuchar")
    cli_args, _ = parser.parse_known_args()

    start_in_wake_mode = cli_args.wake or (
        not cli_args.startup and not cli_args.standby and not cli_args.test_greeting
        and not cli_args.onboarding and not cli_args.post_onboarding and not cli_args.deploy
    )

    # 1. Instancia Única principal (Mutex ya adquirido tempranamente con latencia cero)
    single_instance_manager = _early_sim
    single_instance_manager.start_listener(on_wake_callback=wake_up_to_listening)

    current_dir = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.abspath(os.path.join(current_dir, '..', '..'))

    # Auto-Bootstrap temprano y Sondeo Pre-Bootstrap (< 20 ms) antes de instanciar servicios (Spec 020)
    bootstrap_result = run_bootstrap(repo_root=repo_root)
    init_model_catalog_on_startup(repo_root=repo_root, on_updated=_push_preset_to_dock)
    onboarding_pending = bootstrap_result.is_first_run
    _dock_loaded_event.clear()
    logging.info(
        f"[Bootstrap] Completado en {bootstrap_result.elapsed_ms:.2f} ms | "
        f"is_first_run={bootstrap_result.is_first_run} | created={bootstrap_result.created_files} | "
        f"migrated={bootstrap_result.migrated_files} | recovered={bootstrap_result.recovered_files}"
    )

    cfg = load_config(repo_root=repo_root)
    current_requested_ui_scale, ui_scale_dirty = _uis.load_requested_ui_scale(repo_root=repo_root)
    if ui_scale_dirty:
        _uis.save_requested_ui_scale(current_requested_ui_scale, repo_root=repo_root)
    spatial_mem = _uis.load_spatial_memory(repo_root=repo_root)
    session_expanded_state.update(spatial_mem["expanded_window"])
    session_mini_state.update(spatial_mem["mini_widget"])
    logging.info(f"[UiScaling] Escala inicial solicitada: {int(round(current_requested_ui_scale * 100))}% ({current_requested_ui_scale:.2f}).")
    has_raw_vol = "voice_volume" in cfg
    raw_cfg_vol = cfg.get("voice_volume", 1.0)
    current_voice_volume = sanitize_voice_volume(raw_cfg_vol, apply_startup_floor=True)
    raw_vol_is_clean = (
        has_raw_vol
        and isinstance(raw_cfg_vol, (int, float))
        and not isinstance(raw_cfg_vol, bool)
        and math.isfinite(float(raw_cfg_vol))
        and float(raw_cfg_vol) == current_voice_volume
    )
    if not raw_vol_is_clean:
        try:
            update_config_atomic({"voice_volume": current_voice_volume}, repo_root=repo_root)
        except Exception as cfg_vol_err:
            logging.warning(f"[AudioVolume] Error sincronizando voice_volume inicial en config.json: {cfg_vol_err}")
    logging.info(f"[AudioVolume] Volumen inicial de voz configurado en {int(round(current_voice_volume * 100))}% ({current_voice_volume:.2f}).")

    has_raw_max_seg = "max_dictation_segments" in cfg
    raw_max_seg = cfg.get("max_dictation_segments", DEFAULT_MAX_DICTATION_SEGMENTS)
    current_max_dictation_segments = sanitize_max_dictation_segments(raw_max_seg)
    raw_max_seg_is_clean = (
        has_raw_max_seg
        and isinstance(raw_max_seg, int)
        and not isinstance(raw_max_seg, bool)
        and raw_max_seg == current_max_dictation_segments
    )
    if not raw_max_seg_is_clean:
        try:
            update_config_atomic({"max_dictation_segments": current_max_dictation_segments}, repo_root=repo_root)
        except Exception as cfg_seg_err:
            logging.warning(f"[Dictation] Error sincronizando max_dictation_segments inicial en config.json: {cfg_seg_err}")
    logging.info(
        f"[Dictation] max_dictation_segments configurado en {current_max_dictation_segments} "
        f"({'ilimitado' if current_max_dictation_segments == 0 else 'lotes'})."
    )

    has_raw_mic_lock = "mic_in_use_lock_enabled" in cfg
    raw_mic_lock = cfg.get("mic_in_use_lock_enabled", True)
    current_mic_lock_enabled = sanitize_mic_in_use_lock_enabled(raw_mic_lock)
    raw_mic_lock_is_clean = has_raw_mic_lock and isinstance(raw_mic_lock, bool)

    has_raw_mic_excl = "mic_in_use_lock_exclusions" in cfg
    raw_mic_excl = cfg.get("mic_in_use_lock_exclusions", [])
    current_mic_lock_exclusions = sanitize_mic_in_use_lock_exclusions(raw_mic_excl)
    raw_mic_excl_is_clean = (
        has_raw_mic_excl
        and isinstance(raw_mic_excl, list)
        and raw_mic_excl == current_mic_lock_exclusions
    )

    if not raw_mic_lock_is_clean or not raw_mic_excl_is_clean:
        try:
            update_config_atomic(
                {
                    "mic_in_use_lock_enabled": current_mic_lock_enabled,
                    "mic_in_use_lock_exclusions": current_mic_lock_exclusions,
                },
                repo_root=repo_root,
            )
        except Exception as cfg_mic_err:
            logging.warning(f"[MicLock] Error sincronizando configuración inicial en config.json: {cfg_mic_err}")
    logging.info(
        f"[MicLock] Auto-pausa de micrófono={'activada' if current_mic_lock_enabled else 'desactivada'} | "
        f"exclusiones={len(current_mic_lock_exclusions)}."
    )

    has_raw_media_lock = "media_auto_pause_enabled" in cfg
    raw_media_lock = cfg.get("media_auto_pause_enabled", True)
    current_media_lock_enabled = sanitize_media_auto_pause_enabled(raw_media_lock)
    raw_media_lock_is_clean = has_raw_media_lock and isinstance(raw_media_lock, bool)

    has_raw_duck_vol = "media_duck_volume" in cfg
    raw_duck_vol = cfg.get("media_duck_volume", DEFAULT_MEDIA_DUCK_VOLUME)
    current_media_duck_volume = sanitize_media_duck_volume(raw_duck_vol)
    raw_duck_vol_is_clean = (
        has_raw_duck_vol
        and isinstance(raw_duck_vol, (int, float))
        and not isinstance(raw_duck_vol, bool)
        and math.isfinite(float(raw_duck_vol))
        and round(float(raw_duck_vol), 2) == current_media_duck_volume
        and 0.05 <= float(raw_duck_vol) <= 0.90
    )

    has_raw_media_excl = "media_exclusions" in cfg
    raw_media_excl = cfg.get("media_exclusions", [])
    current_media_exclusions = sanitize_media_exclusions(raw_media_excl)
    raw_media_excl_is_clean = (
        has_raw_media_excl
        and isinstance(raw_media_excl, list)
        and raw_media_excl == current_media_exclusions
    )

    if not raw_media_lock_is_clean or not raw_duck_vol_is_clean or not raw_media_excl_is_clean:
        try:
            update_config_atomic(
                {
                    "media_auto_pause_enabled": current_media_lock_enabled,
                    "media_duck_volume": current_media_duck_volume,
                    "media_exclusions": current_media_exclusions,
                },
                repo_root=repo_root,
            )
        except Exception as cfg_media_err:
            logging.warning(f"[MediaLock] Error sincronizando configuración inicial en config.json: {cfg_media_err}")

    media_controller_instance = MediaController(
        enabled=current_media_lock_enabled,
        duck_volume=current_media_duck_volume,
        exclusions=current_media_exclusions,
        on_state_changed=_on_media_hold_changed,
    )
    def _deferred_media_warmup():
        _dock_loaded_event.wait(timeout=8.0)
        if not _akai_shutting_down and media_controller_instance:
            media_controller_instance.warmup()

    threading.Thread(target=_deferred_media_warmup, daemon=True).start()
    logging.info(
        f"[MediaLock] Auto-pausa multimedia={'activada' if current_media_lock_enabled else 'desactivada'} | "
        f"duck_volume={current_media_duck_volume:.2f} | exclusiones={len(current_media_exclusions)}."
    )

    icon_path = os.path.join(repo_root, 'assets', 'akai.ico')
    frontend_dir = os.path.join(current_dir, '..', 'frontend')
    dock_html_path = os.path.join(frontend_dir, 'index.html')
    expanded_html_path = os.path.join(frontend_dir, 'expanded.html')

    # 2. Inicializar e Iniciar System Tray
    tray_manager_instance = TrayManager(
        icon_path=icon_path,
        on_wake_cb=wake_up_to_listening,
        on_deploy_cb=deploy_akai_idle,
        on_open_console_cb=open_console_from_tray,
        on_reset_ui_scale_cb=reset_ui_scale_from_tray,
        on_restart_cb=restart_akai,
        on_exit_cb=exit_akai
    )
    tray_manager_instance.start()

    api = AkaiApi()
    se = SearchEngine()
    search_engine_instance = se
    ltm = LtmManager()
    daemon = AntigravityDaemon()
    daemon_instance = daemon
    instant_ack_speaker = InstantAckSpeaker()
    fast_path_router = FastPathRouter()
    cached_acks_manager = CachedAcksManager()
    cached_acks_manager.load_to_ram()

    # Iniciar bucle asíncrono y demonio Antigravity
    backend_async_loop.start()
    backend_async_loop.submit(daemon.start())
    backend_async_loop.submit(cached_acks_manager.ensure_catalog_synthesized())

    # Geometría inicial (en píxeles lógicos 96-DPI; lienzo constante 514x580 para Zero-Resize)
    dock_x, dock_y, dock_w, dock_h = get_dock_geometry(has_left_module=True, settings_open=True)
    exp_x, exp_y, exp_w, exp_h = get_default_expanded_geometry()

    # Ventana 1: Dock Compacto (Esquina inferior derecha sobre reloj de Windows)
    dock_window = webview.create_window(
        title='Akai OS Assistant - Dock',
        url=dock_html_path,
        js_api=api,
        x=dock_x,
        y=dock_y,
        width=dock_w,
        height=dock_h,
        frameless=True,
        on_top=True,
        transparent=True,
        easy_drag=False,
        background_color='#000000',
        min_size=(10, 10),
        hidden=False  # Opacity=0.0 en before_show evita que edgechromium.on_navigation_start la muestre en Standby
    )

    # Ventana 2: Ventana Grande Desplegada (Flotante desacoplada con memoria espacial)
    expanded_window = webview.create_window(
        title='Akai OS Assistant - Expanded',
        url=expanded_html_path,
        js_api=api,
        x=exp_x,
        y=exp_y,
        width=exp_w,
        height=exp_h,
        frameless=True,
        on_top=True,
        transparent=True,
        easy_drag=False,
        background_color='#000000',
        hidden=False
    )

    def _init_before_show(win, x_phys: int, y_phys: int, w_phys: int, h_phys: int):
        from System.Drawing import Size, Point, Color, Icon
        win.native.MinimumSize = Size(0, 0)
        win.native.Opacity = 0.0
        win.native.BackColor = Color.Black
        if hasattr(win.native, 'browser') and win.native.browser and hasattr(win.native.browser, 'webview'):
            win.native.browser.webview.BackColor = Color.Black
            win.native.browser.webview.DefaultBackgroundColor = Color.FromArgb(0, 0, 0, 0)
        win.native.Size = Size(w_phys, h_phys)
        win.native.Location = Point(x_phys, y_phys)
        if os.path.exists(icon_path):
            try:
                win.native.Icon = Icon(icon_path)
            except Exception:
                pass

    # Garantizar arranque 100% invisible en Standby, supresión de barra de tareas e inyección de icono oficial
    def on_dock_before_show():
        try:
            from System.Windows.Forms import Application, UnhandledExceptionMode
            from System.Threading import ThreadExceptionEventHandler
            try:
                Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException)
                Application.ThreadException += ThreadExceptionEventHandler(lambda s, e: None)
            except Exception:
                pass
            scale = float(dock_window.native._scale)
            x_phys, y_phys, w_phys, h_phys = get_dock_constant_canvas_physical_geometry(scale)
            _init_before_show(dock_window, x_phys, y_phys, w_phys, h_phys)
        except Exception as e:
            print(f"[Backend] Error en on_dock_before_show: {e}")

    def on_dock_loaded():
        try:
            hwnd = get_hwnd(dock_window)
            configure_window_transparency(dock_window)
            remove_from_taskbar(hwnd)
            apply_win32_icon(hwnd, icon_path)
            update_dock_hit_region(has_left_module=False, settings_open=False)
            _apply_webview_zoom_factor(dock_window, current_effective_dock_scale)
            if dock_window:
                dock_window.evaluate_js(f"if(typeof window.setVoiceVolumeState === 'function') window.setVoiceVolumeState({json.dumps(current_voice_volume)});")
                _push_mic_lock_state_to_ui()
                _push_media_lock_state_to_ui()
                _push_fastpath_state_to_ui()
                _push_preset_to_dock(get_active_preset(repo_root))
                dock_window.evaluate_js(f"if(typeof window.setUiScaleState === 'function') window.setUiScaleState({json.dumps(api.get_ui_scale_state())});")
                dock_window.evaluate_js(f"if(typeof window.setVisualizerQualityState === 'function') window.setVisualizerQualityState({json.dumps(api.get_visualizer_quality_state())});")
            if is_standby:
                set_window_visible(dock_window, False)
            if is_audio_fallback and dock_window:
                dock_window.evaluate_js(f"if(typeof window.setFallbackStatus === 'function') window.setFallbackStatus({json.dumps(is_audio_fallback)}, {json.dumps(audio_fallback_reason)});")
                announce_fallback_voice()
        finally:
            _dock_loaded_event.set()

    def on_expanded_before_show():
        global current_effective_expanded_scale
        try:
            scale = float(expanded_window.native._scale)
            dock_work, _, _, _ = _get_window_monitor_info(None)
            exp_work, _, _, _ = _get_window_monitor_info(expanded_window)
            geom = _uis.compute_expanded_geometry(exp_work, scale, current_requested_ui_scale, session_expanded_state, dock_work_right=dock_work[2])
            current_effective_expanded_scale = geom.effective_scale
            _init_before_show(expanded_window, geom.x_phys, geom.y_phys, geom.w_phys, geom.h_phys)
        except Exception as e:
            print(f"[Backend] Error en on_expanded_before_show: {e}")

    def on_expanded_loaded():
        hwnd = get_hwnd(expanded_window)
        configure_window_transparency(expanded_window)
        remove_from_taskbar(hwnd)
        apply_win32_icon(hwnd, icon_path)
        _apply_webview_zoom_factor(expanded_window, current_effective_expanded_scale)
        _push_preset_to_dock(get_active_preset(repo_root))
        if not is_expanded_open:
            set_window_visible(expanded_window, False)

    def on_closing():
        print("[Backend] Ventanas cerrándose. Limpieza ordenada...")
        try:
            if daemon_instance and backend_async_loop.loop.is_running():
                backend_async_loop.run_sync(daemon.stop(), timeout=2.0)
        except Exception:
            pass

    dock_window.events.before_show += on_dock_before_show
    dock_window.events.loaded += on_dock_loaded
    dock_window.events.closing += on_closing

    expanded_window.events.before_show += on_expanded_before_show
    expanded_window.events.loaded += on_expanded_loaded
    expanded_window.events.closing += on_closing

    # Motor de reconocimiento de voz y Wake Word
    audio = AudioEngine(
        on_wake_word_callback=on_wake_word_detected,
        on_command_callback=lambda txt: on_command_detected(txt, daemon, audio),
        on_timeout_callback=on_timeout,
        on_processing_callback=on_audio_processing,
        on_fallback_status=on_audio_fallback,
        max_dictation_segments=current_max_dictation_segments,
        on_dictation_cue_callback=on_dictation_cue,
        on_dictation_state_callback=on_dictation_state,
        mic_in_use_lock_enabled=current_mic_lock_enabled,
        mic_in_use_lock_exclusions=current_mic_lock_exclusions,
        on_mic_lock_change_callback=on_mic_in_use_lock_changed,
    )
    audio_engine_instance = audio
    audio.start()

    # Despacho inicial según modo CLI y estado de primera ejecución (Spec 020 / Spec 035)
    if cli_args.onboarding:
        is_standby = True
        _sync_idle_tray_and_mic_lock_status()
        threading.Thread(target=lambda: (_dock_loaded_event.wait(timeout=3.0), _open_onboarding_window_from_core()), daemon=True).start()
    elif cli_args.post_onboarding:
        is_standby = True
        _sync_idle_tray_and_mic_lock_status()
        threading.Thread(
            target=lambda: run_post_onboarding_welcome(on_fallback_wake_fn=wake_up_to_listening, **_onboarding_dock_hooks(True)),
            daemon=True,
        ).start()
    elif cli_args.deploy:
        is_standby = True
        _sync_idle_tray_and_mic_lock_status()
        threading.Thread(target=lambda: (_dock_loaded_event.wait(timeout=8.0), deploy_akai_idle(preserve_split=False)), daemon=True).start()
    elif start_in_wake_mode:
        if onboarding_pending:
            is_standby = True
            _sync_idle_tray_and_mic_lock_status()
            threading.Thread(target=_run_onboarding_presentation, daemon=True).start()
        else:
            def _deferred_wake():
                time.sleep(1.0)
                wake_up_to_listening()
            threading.Thread(target=_deferred_wake, daemon=True).start()
    else:
        is_standby = True
        _sync_idle_tray_and_mic_lock_status()
        if cli_args.startup or cli_args.test_greeting:
            if onboarding_pending:
                threading.Thread(target=_run_onboarding_presentation, daemon=True).start()
            else:
                threading.Thread(target=_run_startup_greeting, args=(0.0,), daemon=True).start()

    print(f"[Backend] Iniciando Akai (Arquitectura Modular Doble Ventana PyWebView)...")
    print(f"[Backend] Dock fijado en ({dock_x}, {dock_y}, {dock_w}x{dock_h}) sobre reloj de Windows.")
    print(f"[Backend] Ventana Grande lista en ({exp_x}, {exp_y}, {exp_w}x{exp_h}).")
    
    webview.start(debug=False)

    # Limpieza final al salir
    global _akai_shutting_down
    _akai_shutting_down = True
    print("[Backend] Finalizando servicios de Akai...")
    release_media_hold("shutdown", immediate=True)
    try:
        audio.stop()
    except Exception:
        pass

    try:
        if tray_manager_instance:
            tray_manager_instance.stop()
    except Exception:
        pass
    try:
        if single_instance_manager:
            single_instance_manager.release()
    except Exception:
        pass
    try:
        if daemon_instance and backend_async_loop.loop.is_running():
            backend_async_loop.run_sync(daemon.stop(), timeout=2.0)
        backend_async_loop.stop()
    except Exception:
        pass
    print("[Backend] Akai cerrado completamente.")

def _atexit_cleanup():
    global _akai_shutting_down
    _akai_shutting_down = True
    release_media_hold("atexit", immediate=True)
    try:
        if tray_manager_instance:
            tray_manager_instance.stop()
    except Exception:
        pass
    try:
        if single_instance_manager:
            single_instance_manager.release()
    except Exception:
        pass
    try:
        if daemon_instance and backend_async_loop.loop.is_running():
            backend_async_loop.run_sync(daemon_instance.stop(), timeout=1.5)
    except Exception:
        pass

if __name__ == '__main__':
    atexit.register(_atexit_cleanup)
    main()
