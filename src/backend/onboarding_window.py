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
from typing import Any, Callable, Dict, Optional

from bootstrap import resolve_repo_root
from fail_gracefully import log_technical_error, mask_secret_value
from presets_manager import get_active_preset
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


def destroy_onboarding_window() -> None:
    """Destruye de forma segura la 3.ª ventana PyWebView evitando errores COM RCW."""
    global _onboarding_window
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

    def __init__(self, repo_root: Optional[str] = None, on_preset_changed: Optional[Callable[[str], None]] = None):
        self.repo_root = resolve_repo_root(repo_root)
        self._on_preset_changed = on_preset_changed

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

        return {
            "ok": True,
            "audit": audit,
            "preset": preset,
            "groq_configured": bool(groq_val),
            "groq_masked": mask_secret_value(groq_val),
            "profile": {
                "name": user_name,
                "enabled_modules": enabled_modules,
                "apps": registered_apps,
                "suggested_apps": suggested_apps,
            },
        }

    def run_environment_audit(self) -> Dict[str, Any]:
        import onboarding_manager as om
        return om.run_environment_audit(self.repo_root)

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

    def complete_onboarding(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        import onboarding_manager as om
        res = om.complete_onboarding(payload, repo_root=self.repo_root)
        if res.get("ok"):
            if self._on_preset_changed:
                try:
                    self._on_preset_changed(res["preset"])
                except Exception:
                    pass
            _schedule_destroy_onboarding_window()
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
        """Abre exclusivamente URLs oficiales en el navegador predeterminado."""
        clean = str(url or "").strip()
        if not any(clean == base or clean.startswith(base + "/") for base in _ALLOWED_EXTERNAL_URLS):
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
) -> Dict[str, Any]:
    """Abre o enfoca la ventana singleton independiente de Onboarding en PyWebView."""
    global _onboarding_window
    resolved = resolve_repo_root(repo_root)
    with _WINDOW_LOCK:
        if _onboarding_window is not None:
            _focus_existing_window(_onboarding_window)
            return {"ok": True, "focused_existing": True}

        import webview

        html_path = os.path.join(resolved, "src", "frontend", "onboarding.html")
        api = OnboardingApi(repo_root=resolved, on_preset_changed=on_preset_changed)
        win = webview.create_window(
            title="Akai OS Assistant - Asistente Inicial",
            url=html_path,
            js_api=api,
            width=760,
            height=620,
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

        def _on_closing() -> None:
            global _onboarding_window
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
        b64_audio: Optional[str] = None
        payload = build_onboarding_payload()
        if has_internet:
            for _ in range(20):
                if backend_loop.loop.is_running():
                    break
                time.sleep(0.05)
            if backend_loop.loop.is_running():
                try:
                    fut = asyncio.run_coroutine_threadsafe(synthesize_tts_fn(payload["voz"]), backend_loop.loop)
                    audio_bytes = fut.result(timeout=25.0)
                    if audio_bytes:
                        b64_audio = base64.b64encode(audio_bytes).decode("utf-8")
                except Exception as exc:
                    logging.warning(f"[Onboarding] Fallo TTS en primer arranque: {exc}")

        if not has_internet or not b64_audio:
            logging.info("[Onboarding] Sin red o TTS disponible; abriendo asistente directo (sin Dock vacío).")
            dock_loaded_event.wait(timeout=3.0)
            on_fallback_standby_fn()
            open_window_fn()
            return

        if not dock_loaded_event.wait(timeout=8.0) or not dock_window:
            on_fallback_standby_fn()
            open_window_fn()
            return

        html_rendered = parse_markdown_fn(payload["modulo_izquierdo"])
        texto_orbe = sanitize_orb_fn(payload["texto_orbe"])
        if audio_engine:
            audio_engine.is_processing_locked = True
        on_speaking_started_fn(html_rendered)
        set_dock_hit_region_fn(True)
        set_window_visible_fn(dock_window, True)
        if tray_manager:
            tray_manager.update_status("SPEAKING")

        dock_window.evaluate_js("if(typeof window.setSettingsPanelOpen === 'function') window.setSettingsPanelOpen(false);")
        dock_window.evaluate_js("if(typeof window.emergeFromTaskbar === 'function') window.emergeFromTaskbar();")
        acquire_media_hold_fn("onboarding")
        dock_window.evaluate_js(
            f"if(typeof window.playAkaiVoice === 'function') window.playAkaiVoice("
            f"{json.dumps(b64_audio)}, {json.dumps(texto_orbe)}, {json.dumps(html_rendered)}, false, 'onboarding');"
        )

        def _watchdog() -> None:
            logging.info("[Onboarding] Watchdog TTS expirado; abriendo ventana de Onboarding.")
            release_media_hold_fn("onboarding_watchdog")
            on_fallback_standby_fn()
            open_window_fn()

        cancel_onboarding_tts_watchdog()
        _tts_watchdog_timer = threading.Timer(18.0, _watchdog)
        _tts_watchdog_timer.daemon = True
        _tts_watchdog_timer.start()
    except Exception as exc:
        log_technical_error("OnboardingWindow", "NETWORK_OFFLINE", f"First run sequence: {exc}", repo_root=repo_root)
        on_fallback_standby_fn()
        open_window_fn()
    finally:
        _first_run_in_progress = False
