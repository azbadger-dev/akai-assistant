"""
Ciclo de vida de la 3.ª ventana PyWebView (OnboardingApi) y secuencia de primer arranque (Spec 035).

Desacoplado de `core.py` y compartido vía `onboarding_manager.py` para mantener
todos los módulos por debajo de 650 líneas.
"""

from __future__ import annotations

import asyncio
import base64
import ctypes
from ctypes import wintypes
import json
import logging
import os
import threading
import time
import webbrowser
from typing import Any, Callable, Dict, Optional, Tuple

from agy_auth_session import (
    cancel_login,
    install_agy_cli_windows,
    is_allowed_dynamic_url,
    poll_login_status,
    reinstall_agy_cli_windows,
    retry_login_verification,
    start_interactive_login,
    submit_login_code,
)
from bootstrap import load_config, resolve_repo_root
from fail_gracefully import log_technical_error, mask_secret_value
from model_resolver import (
    build_preset_summaries,
    get_models_catalog,
    refresh_models_catalog_now,
    validate_custom_selection,
)
from presets_manager import get_active_preset, get_custom_models
from ui_scaling import (
    compute_onboarding_geometry,
    load_requested_ui_scale,
    sanitize_ui_scale,
)
from user_profile import get_user_profile


_WINDOW_LOCK = threading.Lock()
_FIRST_RUN_LOCK = threading.Lock()
_DRAG_LOCK = threading.Lock()

_ALLOWED_EXTERNAL_URLS = (
    "https://antigravity.google",
    "https://github.com/google-antigravity/antigravity-cli",
)

_onboarding_window: Any = None
_first_run_in_progress: bool = False
_tts_watchdog_timer: Optional[threading.Timer] = None
_is_dragging: bool = False


def build_onboarding_payload() -> Dict[str, Any]:
    """Genera el guión determinista y tarjeta visual de bienvenida inicial (Spec 020)."""
    voz = (
        "Hola, soy Akai, tu asistente ultraligera para Windows. "
        "Puedo abrir aplicaciones, buscar archivos locales, resolver dudas rápidas o con razonamiento avanzado, "
        "recordar tus preferencias y automatizar tareas. "
        "Cuando me necesites, solo di: Oye Akai. "
        "Vamos a dejar tu entorno listo en un momento."
    )
    modulo_izquierdo = (
        "### ✨ Hola, soy Akai\n"
        "[1] **Control y Búsqueda**\n"
        "• Apps, archivos y métricas.\n"
        "[2] **Memoria e Inteligencia**\n"
        "• Recuerdos y análisis.\n"
        "[3] **Invocación por Voz**\n"
        "• Di **\"Oye Akai\"** para hablar."
    )
    return {
        "voz": voz,
        "texto_orbe": "¡Hola! Soy Akai",
        "modulo_izquierdo": modulo_izquierdo,
        "espera_respuesta": False,
    }


def build_post_onboarding_payload() -> Dict[str, Any]:
    """Guión determinista tras completar el Onboarding para personalizar memoria LTM y rutas."""
    voz = (
        "¡Listo! Ya estoy conectada y lista para ayudarte. "
        "Antes de empezar, cuéntame un poco sobre ti: ¿cómo prefieres que te llame, "
        "en qué carpetas sueles guardar tus proyectos o archivos para buscarlos más rápido, "
        "y qué aplicaciones o rutinas usas todos los días? Te escucho."
    )
    modulo_izquierdo = (
        "### ✨ ¡Conexión lista! Personalicemos tu entorno\n"
        "[1] **Tu nombre y trato**\n"
        "• Dime cómo llamarte para recordarlo siempre.\n"
        "[2] **Carpetas frecuentes**\n"
        "• Cuéntame tus rutas clave para búsquedas instantáneas.\n"
        "[3] **Rutinas y apps**\n"
        "• Indica tus hábitos o herramientas diarias."
    )
    return {
        "voz": voz,
        "texto_orbe": "¡Lista para empezar!",
        "modulo_izquierdo": modulo_izquierdo,
        "espera_respuesta": True,
    }


def _focus_existing_window(win: Any) -> None:
    try:
        hwnd = getattr(getattr(win, "native", None), "Handle", None)
        hwnd_val = int(hwnd.ToInt64()) if hwnd is not None and hasattr(hwnd, "ToInt64") else int(hwnd or 0)
        if hwnd_val:
            ctypes.windll.user32.ShowWindow(hwnd_val, 9)
            ctypes.windll.user32.SetWindowPos(hwnd_val, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)
            ctypes.windll.user32.SetForegroundWindow(hwnd_val)
    except Exception:
        pass


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


_OB_USER32 = None
_OB_SHCORE: Any = None


def _get_ob_win32_dlls():
    """Instancias WinDLL aisladas para no colisionar con `argtypes` globales de `core.py`."""
    global _OB_USER32, _OB_SHCORE
    if _OB_USER32 is None:
        u32 = ctypes.WinDLL("user32", use_last_error=True)
        u32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
        u32.GetCursorPos.restype = wintypes.BOOL
        u32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        u32.MonitorFromPoint.restype = wintypes.HMONITOR
        u32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        u32.MonitorFromWindow.restype = wintypes.HMONITOR
        u32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MONITORINFO)]
        u32.GetMonitorInfoW.restype = wintypes.BOOL
        u32.GetDpiForWindow.argtypes = [wintypes.HWND]
        u32.GetDpiForWindow.restype = wintypes.UINT
        u32.GetDpiForSystem.argtypes = []
        u32.GetDpiForSystem.restype = wintypes.UINT
        u32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
        u32.SystemParametersInfoW.restype = wintypes.BOOL
        _OB_USER32 = u32
    if _OB_SHCORE is None:
        try:
            shc = ctypes.WinDLL("shcore", use_last_error=True)
            shc.GetDpiForMonitor.argtypes = [
                wintypes.HMONITOR, ctypes.c_int, ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint)
            ]
            shc.GetDpiForMonitor.restype = ctypes.c_long
            _OB_SHCORE = shc
        except Exception:
            _OB_SHCORE = False
    return _OB_USER32, (_OB_SHCORE if _OB_SHCORE else None)


def _get_monitor_work_and_dpi(hwnd: int = 0) -> Tuple[Tuple[int, int, int, int], float]:
    """Obtiene `(rcWork, dpi_scale)` del monitor del HWND dado o del monitor bajo el cursor/primario."""
    user32, shcore = _get_ob_win32_dlls()
    try:
        hmon = user32.MonitorFromWindow(wintypes.HWND(hwnd), 2) if hwnd else None
        if not hmon:
            pt = wintypes.POINT()
            if not user32.GetCursorPos(ctypes.byref(pt)):
                pt = wintypes.POINT(0, 0)
            hmon = user32.MonitorFromPoint(pt, 2)
        if hmon:
            mi = _MONITORINFO()
            mi.cbSize = ctypes.sizeof(_MONITORINFO)
            if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                w = mi.rcWork
                dpi_scale = 1.0
                try:
                    if hwnd:
                        dpi_win = user32.GetDpiForWindow(wintypes.HWND(hwnd))
                        if dpi_win > 0:
                            dpi_scale = dpi_win / 96.0
                    elif shcore is not None:
                        dpi_x = ctypes.c_uint(96)
                        dpi_y = ctypes.c_uint(96)
                        if shcore.GetDpiForMonitor(hmon, 0, ctypes.byref(dpi_x), ctypes.byref(dpi_y)) == 0 and dpi_x.value > 0:
                            dpi_scale = dpi_x.value / 96.0
                except Exception:
                    try:
                        dpi_sys = user32.GetDpiForSystem()
                        if dpi_sys > 0:
                            dpi_scale = dpi_sys / 96.0
                    except Exception:
                        pass
                return (int(w.left), int(w.top), int(w.right), int(w.bottom)), float(dpi_scale)
    except Exception:
        pass

    try:
        rect = wintypes.RECT()
        user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)
        return (int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)), 1.0
    except Exception:
        return (0, 0, 1920, 1080), 1.0


def _apply_onboarding_zoom_and_bounds(win: Any, requested_scale: float) -> bool:
    """Aplica `SetBounds` físico centrado en `rcWork` y `ZoomFactor` en el hilo UI de WinForms."""
    if win is None:
        return False
    try:
        form = getattr(win, "native", None)
        if form is None:
            return False
        from System import Action
        from System.Drawing import Size
        from System.Reflection import BindingFlags

        applied = False

        def _apply() -> None:
            nonlocal applied
            try:
                handle = getattr(form, "Handle", None)
                hwnd = int(handle.ToInt64()) if handle is not None and hasattr(handle, "ToInt64") else int(handle or 0)
                work_rect, dpi_scale = _get_monitor_work_and_dpi(hwnd)
                try:
                    native_scale = float(getattr(form, "_scale", 0.0) or 0.0)
                    if native_scale > 0.0:
                        dpi_scale = native_scale
                except Exception:
                    pass
                geom = compute_onboarding_geometry(work_rect, dpi_scale, sanitize_ui_scale(requested_scale))
                form.SuspendLayout()
                form.MinimumSize = Size(0, 0)
                form.SetBounds(geom.x_phys, geom.y_phys, geom.w_phys, geom.h_phys)
                if hasattr(form, "browser") and form.browser:
                    form.browser.Size = Size(geom.w_phys, geom.h_phys)
                    if hasattr(form.browser, "webview") and form.browser.webview:
                        form.browser.webview.Size = Size(geom.w_phys, geom.h_phys)
                        try:
                            flags = BindingFlags.NonPublic | BindingFlags.Instance
                            fi = form.browser.webview.GetType().GetField("_coreWebView2Controller", flags)
                            ctrl = fi.GetValue(form.browser.webview) if fi else None
                            if ctrl is not None:
                                ctrl.ZoomFactor = float(geom.effective_scale)
                        except Exception as zoom_err:
                            logging.warning(f"[Onboarding] ZoomFactor no disponible aún: {zoom_err}")
                form.ResumeLayout(True)
                applied = True
            except Exception as ui_err:
                logging.warning(f"[Onboarding] Error aplicando escala/geometría: {ui_err}")

        if getattr(form, "InvokeRequired", False):
            form.Invoke(Action(_apply))
        else:
            _apply()
        return applied
    except Exception:
        return False


def sync_onboarding_ui_scale(requested_scale: float) -> bool:
    """Sincroniza en vivo geometría y `ZoomFactor` de Onboarding si está abierto."""
    with _WINDOW_LOCK:
        win = _onboarding_window
    if win is None:
        return False
    return _apply_onboarding_zoom_and_bounds(win, requested_scale)


def destroy_onboarding_window() -> None:
    """Destruye de forma segura la 3.ª ventana PyWebView evitando errores COM RCW."""
    global _onboarding_window
    cancel_login()
    with _WINDOW_LOCK:
        win = _onboarding_window
        _onboarding_window = None
    if win is not None:
        try:
            win.destroy()
        except Exception:
            pass


def _schedule_destroy_onboarding_window(delay: float = 0.08) -> None:
    t = threading.Timer(delay, destroy_onboarding_window)
    t.daemon = True
    t.start()


class OnboardingApi:
    """API IPC exclusiva para la ventana independiente de Onboarding."""

    def __init__(
        self,
        repo_root: Optional[str] = None,
        on_preset_changed: Optional[Callable[[str], None]] = None,
        on_completed_restart: Optional[Callable[[bool], None]] = None,
        focus_section: Optional[str] = None,
        open_custom: bool = False,
    ):
        self.repo_root = resolve_repo_root(repo_root)
        self._on_preset_changed = on_preset_changed
        self._on_completed_restart = on_completed_restart
        self._initial_focus: Optional[str] = str(focus_section).strip().lower() if focus_section else None
        self._open_custom: bool = bool(open_custom)

    def get_initial_state(self) -> Dict[str, Any]:
        import onboarding_manager as om

        audit = om.run_environment_audit(self.repo_root)
        preset = get_active_preset(self.repo_root)
        env_vars = om.read_env_vars(self.repo_root)
        groq_val = env_vars.get("GROQ_API_KEY", "").strip()
        fp_path = os.path.join(self.repo_root, "src", "akai_brain", "fast_path_config.json")
        ltm_path = os.path.join(self.repo_root, "src", "akai_brain", "long_term_memory.json")
        user_name = get_user_profile(ltm_path=ltm_path).name
        enabled_modules: Dict[str, bool] = {}
        registered_apps: list[Dict[str, Any]] = []
        custom_names_lower: set[str] = set()
        try:
            if os.path.exists(fp_path):
                with open(fp_path, "r", encoding="utf-8") as f:
                    fp_data = json.load(f)
                if isinstance(fp_data.get("enabled_modules"), dict):
                    enabled_modules = fp_data["enabled_modules"]
                custom_apps = (fp_data.get("apps") or {}).get("custom_apps") or {}
                if isinstance(custom_apps, dict):
                    for app_name, app_def in custom_apps.items():
                        if not isinstance(app_def, dict):
                            continue
                        custom_names_lower.add(str(app_name).strip().lower())
                        registered_apps.append({
                            "id": f"reg_{str(app_name).strip().lower().replace(' ', '_')}",
                            "label": str(app_name).strip(),
                            "exe_or_path": str(app_def.get("target") or ""),
                            "launch_type": str(app_def.get("launch_type") or "path"),
                            "detected": True,
                            "selected": True,
                        })
        except Exception:
            pass

        suggested_apps = om.detect_windows_apps()
        for app_item in suggested_apps:
            if str(app_item.get("label") or "").strip().lower() in custom_names_lower:
                app_item["selected"] = True

        cfg = load_config(self.repo_root)
        onboarding_completed = bool(cfg.get("onboarding_completed", False)) if isinstance(cfg, dict) else False
        has_saved_config = bool(onboarding_completed or bool(user_name) or bool(registered_apps))
        catalog = get_models_catalog(self.repo_root)
        custom_models = get_custom_models(self.repo_root)
        preset_summary = build_preset_summaries(catalog, custom_models, repo_root=self.repo_root)
        initial_focus, open_custom = self._initial_focus, self._open_custom
        self._initial_focus = None
        self._open_custom = False

        return {
            "ok": True,
            "audit": audit,
            "preset": preset,
            "models_catalog": catalog,
            "custom_models": custom_models,
            "preset_summary": preset_summary,
            "initial_focus": initial_focus,
            "open_custom": open_custom,
            "onboarding_completed": onboarding_completed,
            "has_saved_config": has_saved_config,
            "groq_configured": bool(groq_val),
            "groq_masked": mask_secret_value(groq_val),
            "profile": {
                "name": user_name,
                "enabled_modules": enabled_modules,
                "apps": registered_apps,
                "suggested_apps": suggested_apps,
            },
        }

    def refresh_models_catalog(self) -> Dict[str, Any]:
        """Refresca el catálogo desde `agy models` y devuelve resúmenes actualizados."""
        res = refresh_models_catalog_now(self.repo_root)
        catalog = res.get("catalog") or get_models_catalog(self.repo_root)
        custom_models = get_custom_models(self.repo_root)
        return {
            "ok": bool(res.get("ok")),
            "updated": bool(res.get("updated")),
            "source": res.get("source"),
            "catalog": catalog,
            "custom_models": custom_models,
            "preset_summary": build_preset_summaries(catalog, custom_models, repo_root=self.repo_root),
            "error": res.get("error"),
        }

    def validate_custom_models(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Valida jerarquía `Avanzado >= Base` para la selección inline de Custom."""
        data = payload if isinstance(payload, dict) else {}
        catalog = get_models_catalog(self.repo_root)
        return validate_custom_selection(
            catalog,
            str(data.get("base_model") or "").strip(),
            str(data.get("advanced_model") or "").strip(),
        )

    def run_environment_audit(self) -> Dict[str, Any]:
        import onboarding_manager as om
        return om.run_environment_audit(self.repo_root)

    def install_agy_cli(self) -> Dict[str, Any]:
        return install_agy_cli_windows(repo_root=self.repo_root)

    def reinstall_agy_cli(self) -> Dict[str, Any]:
        return reinstall_agy_cli_windows(repo_root=self.repo_root)

    def start_agy_login_interactive(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        no_browser = bool((params or {}).get("no_browser", False)) if isinstance(params, dict) else False
        return start_interactive_login(no_browser=no_browser, repo_root=self.repo_root)

    def poll_agy_login_status(self) -> Dict[str, Any]:
        return poll_login_status()

    def submit_agy_login_code(self, code: str = "") -> Dict[str, Any]:
        return submit_login_code(code)

    def retry_agy_login_verification(self) -> Dict[str, Any]:
        return retry_login_verification()

    def cancel_agy_login(self) -> Dict[str, Any]:
        cancel_login()
        return {"ok": True}

    def start_agy_login(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        import onboarding_manager as om
        no_browser = bool((params or {}).get("no_browser", False)) if isinstance(params, dict) else False
        return om.start_agy_login(no_browser=no_browser, repo_root=self.repo_root)

    def verify_agy_connection(self) -> Dict[str, Any]:
        import onboarding_manager as om
        return om.verify_agy_connection(repo_root=self.repo_root)

    def validate_and_save_groq_key(self, api_key: str = "") -> Dict[str, Any]:
        import onboarding_manager as om
        return om.validate_and_save_groq_key(api_key, repo_root=self.repo_root)

    def detect_windows_apps(self) -> Dict[str, Any]:
        import onboarding_manager as om
        return {"ok": True, "suggestions": om.detect_windows_apps()}

    def _has_existing_setup(self) -> bool:
        """Indica si Akai ya tenía onboarding sellado o datos guardados antes de este guardado."""
        cfg = load_config(self.repo_root)
        if isinstance(cfg, dict) and bool(cfg.get("onboarding_completed", False)):
            return True
        try:
            ltm_path = os.path.join(self.repo_root, "src", "akai_brain", "long_term_memory.json")
            if get_user_profile(ltm_path=ltm_path).name:
                return True
            fp_path = os.path.join(self.repo_root, "src", "akai_brain", "fast_path_config.json")
            if os.path.exists(fp_path):
                with open(fp_path, "r", encoding="utf-8") as f:
                    custom_apps = ((json.load(f).get("apps") or {}).get("custom_apps") or {})
                if isinstance(custom_apps, dict) and bool(custom_apps):
                    return True
        except Exception:
            pass
        return False

    def complete_onboarding(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        import onboarding_manager as om
        was_existing_setup = self._has_existing_setup()
        res = om.complete_onboarding(payload, repo_root=self.repo_root)
        if res.get("ok"):
            is_first_completion = not was_existing_setup
            res["is_first_completion"] = is_first_completion
            if self._on_preset_changed:
                try:
                    self._on_preset_changed(res["preset"])
                except Exception:
                    pass
            _schedule_destroy_onboarding_window()
            if self._on_completed_restart:
                res["restarting"] = True
                t = threading.Timer(0.22, self._on_completed_restart, args=(is_first_completion,))
                t.daemon = True
                t.start()
        return res

    def defer_onboarding(self) -> Dict[str, Any]:
        import onboarding_manager as om
        res = om.defer_onboarding(repo_root=self.repo_root)
        if res.get("ok"):
            _schedule_destroy_onboarding_window()
        return res

    def close_abrupt(self) -> Dict[str, Any]:
        _schedule_destroy_onboarding_window(0.03)
        return {"ok": True, "onboarding_completed": False}

    def start_drag_onboarding(self) -> bool:
        """Arrastre fluido Win32 a ~120 FPS para la ventana frameless de Onboarding."""
        global _is_dragging
        with _WINDOW_LOCK:
            win = _onboarding_window
        if win is None:
            return False

        def _drag() -> None:
            global _is_dragging
            with _DRAG_LOCK:
                if _is_dragging:
                    return
                _is_dragging = True
            try:
                hwnd_obj = getattr(getattr(win, "native", None), "Handle", None)
                hwnd = int(hwnd_obj.ToInt64()) if hwnd_obj is not None and hasattr(hwnd_obj, "ToInt64") else int(hwnd_obj or 0)
                if not hwnd:
                    return
                user32 = ctypes.WinDLL("user32", use_last_error=True)
                pt_start = wintypes.POINT()
                rect = wintypes.RECT()
                if not user32.GetCursorPos(ctypes.byref(pt_start)) or not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    return
                win_x, win_y = rect.left, rect.top
                cur_x, cur_y = win_x, win_y
                pt_curr = wintypes.POINT()
                while user32.GetAsyncKeyState(0x01) & 0x8000:
                    if not user32.GetCursorPos(ctypes.byref(pt_curr)):
                        break
                    nx = win_x + (pt_curr.x - pt_start.x)
                    ny = win_y + (pt_curr.y - pt_start.y)
                    if nx != cur_x or ny != cur_y:
                        cur_x, cur_y = nx, ny
                        user32.SetWindowPos(hwnd, 0, nx, ny, 0, 0, 0x0001 | 0x0004 | 0x0010)
                    time.sleep(0.008)
            except Exception:
                pass
            finally:
                with _DRAG_LOCK:
                    _is_dragging = False

        threading.Thread(target=_drag, daemon=True).start()
        return True

    def open_external_url(self, url: str = "") -> Dict[str, Any]:
        """Abre exclusivamente URLs oficiales o enlaces dinámicos de login Google autorizados."""
        clean = str(url or "").strip()
        is_static_ok = any(clean == base or clean.startswith(base + "/") for base in _ALLOWED_EXTERNAL_URLS)
        if not is_static_ok and not is_allowed_dynamic_url(clean):
            return {"ok": False, "error": "URL externa no permitida."}
        try:
            webbrowser.open(clean)
            return {"ok": True, "url": clean}
        except Exception as exc:
            log_technical_error("OnboardingWindow", "NETWORK_OFFLINE", f"open_external_url: {exc}", repo_root=self.repo_root)
            return {"ok": False, "error": "No se pudo abrir el navegador."}


def open_onboarding_window(
    repo_root: Optional[str] = None,
    icon_path: Optional[str] = None,
    on_preset_changed: Optional[Callable[[str], None]] = None,
    on_completed_restart: Optional[Callable[[bool], None]] = None,
    focus_section: Optional[str] = None,
    open_custom: bool = False,
) -> Dict[str, Any]:
    """Abre o enfoca la ventana singleton independiente de Onboarding en PyWebView."""
    global _onboarding_window
    resolved = resolve_repo_root(repo_root)
    with _WINDOW_LOCK:
        if _onboarding_window is not None:
            _focus_existing_window(_onboarding_window)
            if focus_section or open_custom:
                try:
                    _onboarding_window.evaluate_js(
                        f"if(typeof window.focusOnboardingSection === 'function') "
                        f"window.focusOnboardingSection({json.dumps(focus_section)}, {str(bool(open_custom)).lower()});"
                    )
                except Exception:
                    pass
            return {"ok": True, "focused_existing": True}

        import webview

        html_path = os.path.join(resolved, "src", "frontend", "onboarding.html")
        api = OnboardingApi(
            repo_root=resolved,
            on_preset_changed=on_preset_changed,
            on_completed_restart=on_completed_restart,
            focus_section=focus_section,
            open_custom=open_custom,
        )
        requested_scale, _ = load_requested_ui_scale(resolved)
        init_work, init_dpi = _get_monitor_work_and_dpi(0)
        init_geom = compute_onboarding_geometry(init_work, init_dpi, requested_scale)
        init_x = int(round(init_geom.x_phys / init_dpi))
        init_y = int(round(init_geom.y_phys / init_dpi))
        init_w = max(1, int(round(init_geom.w_phys / init_dpi)))
        init_h = max(1, int(round(init_geom.h_phys / init_dpi)))

        win = webview.create_window(
            title="Akai OS Assistant - Asistente Inicial",
            url=html_path,
            js_api=api,
            x=init_x,
            y=init_y,
            width=init_w,
            height=init_h,
            frameless=True,
            on_top=False,
            transparent=False,
            easy_drag=False,
            background_color="#121215",
            resizable=False,
            hidden=False,
        )
        _onboarding_window = win

        def _on_loaded() -> None:
            if icon_path and os.path.exists(icon_path):
                try:
                    from System.Drawing import Icon
                    win.native.Icon = Icon(icon_path)
                except Exception:
                    pass
            latest_scale, _ = load_requested_ui_scale(resolved)
            _apply_onboarding_zoom_and_bounds(win, latest_scale)

        def _on_closing() -> None:
            global _onboarding_window
            cancel_login()
            with _WINDOW_LOCK:
                if _onboarding_window is win:
                    _onboarding_window = None

        win.events.loaded += _on_loaded
        win.events.closing += _on_closing
        return {"ok": True, "focused_existing": False}


def schedule_open_onboarding_after_pause(
    open_window_fn: Callable[[], Any],
    delay_seconds: float = 1.5,
    is_shutting_down_fn: Optional[Callable[[], bool]] = None,
) -> None:
    """Espera una breve pausa tras la despedida vocal antes de desplegar el Onboarding."""
    def _delayed() -> None:
        time.sleep(max(0.0, float(delay_seconds)))
        if is_shutting_down_fn and is_shutting_down_fn():
            return
        open_window_fn()

    threading.Thread(target=_delayed, daemon=True).start()


def cancel_onboarding_tts_watchdog() -> None:
    """Cancela el watchdog pendiente tras completar locución de bienvenida."""
    global _tts_watchdog_timer
    if _tts_watchdog_timer is not None:
        try:
            _tts_watchdog_timer.cancel()
        except Exception:
            pass
        _tts_watchdog_timer = None


def _compute_tts_watchdog_timeout(b64_audio: Optional[str]) -> float:
    """Calcula un timeout holgado para el watchdog TTS según la duración estimada del MP3 (~48 kbps)."""
    if not b64_audio:
        return 35.0
    approx_bytes = (len(b64_audio) * 3.0) / 4.0
    estimated_seconds = approx_bytes / 3500.0
    return max(35.0, round(estimated_seconds + 15.0, 1))


def _synthesize_dock_payload_audio(
    payload: Dict[str, Any],
    synthesize_tts_fn: Callable[[str], Any],
    backend_loop: Any,
) -> Optional[str]:
    for _ in range(20):
        if backend_loop.loop.is_running():
            break
        time.sleep(0.05)
    if not backend_loop.loop.is_running():
        return None
    try:
        fut = asyncio.run_coroutine_threadsafe(synthesize_tts_fn(payload["voz"]), backend_loop.loop)
        audio_bytes = fut.result(timeout=25.0)
        return base64.b64encode(audio_bytes).decode("utf-8") if audio_bytes else None
    except Exception as exc:
        logging.warning(f"[Onboarding] Fallo TTS en secuencia visual: {exc}")
        return None


def _dispatch_dock_tts_card(
    payload: Dict[str, Any],
    b64_audio: str,
    audio_type: str,
    dock_window: Any,
    audio_engine: Any,
    tray_manager: Any,
    acquire_media_hold_fn: Callable[[str], None],
    set_dock_hit_region_fn: Callable[[bool], None],
    set_window_visible_fn: Callable[[Any, bool], None],
    parse_markdown_fn: Callable[[str], str],
    sanitize_orb_fn: Callable[[str], str],
    on_speaking_started_fn: Callable[[Optional[str]], None],
) -> None:
    html_rendered = parse_markdown_fn(payload["modulo_izquierdo"])
    texto_orbe = sanitize_orb_fn(payload["texto_orbe"])
    espera = bool(payload.get("espera_respuesta", False))
    if audio_engine:
        audio_engine.is_processing_locked = True
    on_speaking_started_fn(html_rendered)
    set_dock_hit_region_fn(True)
    set_window_visible_fn(dock_window, True)
    if tray_manager:
        tray_manager.update_status("SPEAKING")
    dock_window.evaluate_js("if(typeof window.setSettingsPanelOpen === 'function') window.setSettingsPanelOpen(false);")
    dock_window.evaluate_js("if(typeof window.emergeFromTaskbar === 'function') window.emergeFromTaskbar();")
    acquire_media_hold_fn(audio_type)
    dock_window.evaluate_js(
        f"if(typeof window.playAkaiVoice === 'function') window.playAkaiVoice("
        f"{json.dumps(b64_audio)}, {json.dumps(texto_orbe)}, {json.dumps(html_rendered)}, "
        f"{'true' if espera else 'false'}, {json.dumps(audio_type)});"
    )


def run_post_onboarding_welcome(
    synthesize_tts_fn: Callable[[str], Any],
    backend_loop: Any,
    dock_loaded_event: threading.Event,
    dock_window: Any,
    audio_engine: Any,
    tray_manager: Any,
    acquire_media_hold_fn: Callable[[str], None],
    set_dock_hit_region_fn: Callable[[bool], None],
    set_window_visible_fn: Callable[[Any, bool], None],
    parse_markdown_fn: Callable[[str], str],
    sanitize_orb_fn: Callable[[str], str],
    on_speaking_started_fn: Callable[[Optional[str]], None],
    on_fallback_wake_fn: Callable[[], None],
) -> None:
    """Tras reiniciar post-onboarding, emerge Akai invitando a personalizar memoria y rutas."""
    payload = build_post_onboarding_payload()
    if not dock_loaded_event.wait(timeout=8.0) or not dock_window:
        on_fallback_wake_fn()
        return
    b64_audio = _synthesize_dock_payload_audio(payload, synthesize_tts_fn, backend_loop)
    if not b64_audio:
        on_fallback_wake_fn()
        return
    _dispatch_dock_tts_card(
        payload, b64_audio, "final", dock_window, audio_engine, tray_manager,
        acquire_media_hold_fn, set_dock_hit_region_fn, set_window_visible_fn,
        parse_markdown_fn, sanitize_orb_fn, on_speaking_started_fn,
    )


def run_first_run_sequence(
    repo_root: str,
    synthesize_tts_fn: Callable[[str], Any],
    backend_loop: Any,
    dock_loaded_event: threading.Event,
    dock_window: Any,
    audio_engine: Any,
    tray_manager: Any,
    acquire_media_hold_fn: Callable[[str], None],
    release_media_hold_fn: Callable[[str], None],
    set_dock_hit_region_fn: Callable[[bool], None],
    set_window_visible_fn: Callable[[Any, bool], None],
    parse_markdown_fn: Callable[[str], str],
    sanitize_orb_fn: Callable[[str], str],
    on_speaking_started_fn: Callable[[Optional[str]], None],
    on_fallback_standby_fn: Callable[[], None],
    open_window_fn: Callable[[], None],
) -> None:
    """Secuencia primer inicio: Spec 020 si hay red+TTS (sin sellar); si offline, abre Onboarding directo."""
    global _first_run_in_progress, _tts_watchdog_timer
    import onboarding_manager as om

    with _FIRST_RUN_LOCK:
        if _first_run_in_progress:
            return
        _first_run_in_progress = True

    try:
        has_internet = om.check_internet_fast(timeout_seconds=2.0)
        payload = build_onboarding_payload()
        b64_audio = _synthesize_dock_payload_audio(payload, synthesize_tts_fn, backend_loop) if has_internet else None

        if not has_internet or not b64_audio or not dock_loaded_event.wait(timeout=8.0) or not dock_window:
            logging.info("[Onboarding] Sin red/TTS o Dock; abriendo asistente directo (sin Dock vacío).")
            dock_loaded_event.wait(timeout=3.0)
            on_fallback_standby_fn()
            open_window_fn()
            return

        _dispatch_dock_tts_card(
            payload, b64_audio, "onboarding", dock_window, audio_engine, tray_manager,
            acquire_media_hold_fn, set_dock_hit_region_fn, set_window_visible_fn,
            parse_markdown_fn, sanitize_orb_fn, on_speaking_started_fn,
        )

        def _watchdog() -> None:
            logging.info("[Onboarding] Watchdog TTS expirado; abriendo ventana de Onboarding.")
            release_media_hold_fn("onboarding_watchdog")
            on_fallback_standby_fn()
            open_window_fn()

        cancel_onboarding_tts_watchdog()
        watchdog_timeout = _compute_tts_watchdog_timeout(b64_audio)
        _tts_watchdog_timer = threading.Timer(watchdog_timeout, _watchdog)
        _tts_watchdog_timer.daemon = True
        _tts_watchdog_timer.start()
    except Exception as exc:
        log_technical_error("OnboardingWindow", "NETWORK_OFFLINE", f"First run sequence: {exc}", repo_root=repo_root)
        on_fallback_standby_fn()
        open_window_fn()
    finally:
        _first_run_in_progress = False
