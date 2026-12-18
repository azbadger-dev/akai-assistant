import os
import sys
import threading
import time
from typing import Callable, Optional
import ctypes
from ctypes import wintypes
from PIL import Image
import pystray

def _setup_win32_dark_mode():
    """Configura las APIs no documentadas de UXTheme y DWM para forzar Dark Mode nativo en los menús Win32."""
    if sys.platform != "win32":
        return

    try:
        uxtheme = ctypes.windll.uxtheme
        # Ordinal 135: SetPreferredAppMode (2 = ForceDark, 1 = AllowDark)
        try:
            set_preferred_app_mode = uxtheme[135]
            set_preferred_app_mode.argtypes = [ctypes.c_int]
            set_preferred_app_mode.restype = ctypes.c_int
            set_preferred_app_mode(2)  # ForceDark
        except Exception:
            try:
                # Ordinal 135 fallback para Windows 10 1809: AllowDarkModeForApp(BOOL)
                allow_dark_app = uxtheme[135]
                allow_dark_app.argtypes = [ctypes.c_bool]
                allow_dark_app.restype = ctypes.c_bool
                allow_dark_app(True)
            except Exception:
                pass

        # Ordinal 136: FlushMenuThemes
        try:
            flush_menu_themes = uxtheme[136]
            flush_menu_themes.argtypes = []
            flush_menu_themes.restype = None
            flush_menu_themes()
        except Exception:
            pass
    except Exception as e:
        print(f"[TrayManager] No se pudo configurar tema oscuro Win32: {e}")

def _apply_dark_mode_to_hwnd(hwnd):
    """Aplica atributos de Dark Mode (UXTheme Ordinal 133, SetWindowTheme y DWM) a un HWND específico."""
    if not hwnd or sys.platform != "win32":
        return
    try:
        uxtheme = ctypes.windll.uxtheme
        # Ordinal 133: AllowDarkModeForWindow(HWND, BOOL)
        try:
            allow_dark_window = uxtheme[133]
            allow_dark_window.argtypes = [wintypes.HWND, wintypes.BOOL]
            allow_dark_window.restype = wintypes.BOOL
            allow_dark_window(hwnd, True)
        except Exception:
            pass

        # SetWindowTheme(hwnd, "DarkMode_Explorer", None)
        try:
            set_window_theme = uxtheme.SetWindowTheme
            set_window_theme.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
            set_window_theme.restype = wintypes.HRESULT
            set_window_theme(hwnd, "DarkMode_Explorer", None)
        except Exception:
            pass

        # DwmSetWindowAttribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, 1)
        try:
            dwmapi = ctypes.windll.dwmapi
            dark_flag = ctypes.c_int(1)
            dwmapi.DwmSetWindowAttribute(
                hwnd,
                20,  # DWMWA_USE_IMMERSIVE_DARK_MODE
                ctypes.byref(dark_flag),
                ctypes.sizeof(dark_flag)
            )
        except Exception:
            pass
    except Exception:
        pass

def _dismiss_tray_overflow(tray_hwnd):
    """
    Replica el comportamiento nativo de Windows en clic izquierdo sobre el System Tray:
    transfiere el foco desde el popup de Iconos Ocultos y repliega el flyout
    (`TopLevelWindowForOverflowXamlIsland` en Win11 / `NotifyIconOverflowWindow` en Win10)
    si permanece visible.
    """
    if sys.platform != "win32":
        return
    try:
        from pystray._util import win32
        user32 = ctypes.windll.user32

        if tray_hwnd:
            try:
                win32.SetForegroundWindow(tray_hwnd)
                win32.PostMessage(tray_hwnd, 0, 0, 0)
            except Exception:
                pass

        xaml_overflow = user32.FindWindowW("TopLevelWindowForOverflowXamlIsland", None)
        if xaml_overflow and user32.IsWindowVisible(xaml_overflow):
            user32.PostMessageW(xaml_overflow, 0x0010, 0, 0)  # WM_CLOSE

        legacy_overflow = user32.FindWindowW("NotifyIconOverflowWindow", None)
        if legacy_overflow and user32.IsWindowVisible(legacy_overflow):
            user32.ShowWindowAsync(legacy_overflow, 0)  # SW_HIDE
    except Exception:
        pass


def _patch_pystray_win32():
    """
    Parchea pystray._win32.Icon para:
    1. Activar directamente la acción predeterminada (Despertar Akai) con clic izquierdo (WM_LBUTTONUP).
    2. Desplegar el menú emergente en Modo Oscuro únicamente con clic derecho (WM_RBUTTONUP).
    3. Aplicar estilos Dark Mode a las ventanas HWND del tray y de menús.
    4. Refrescar el tema de menú (FlushMenuThemes) antes de TrackPopupMenuEx.
    """
    if sys.platform != "win32":
        return

    try:
        import pystray._win32
        from pystray._util import win32

        orig_create_window = pystray._win32.Icon._create_window

        def custom_create_window(self, atom):
            hwnd = orig_create_window(self, atom)
            _apply_dark_mode_to_hwnd(hwnd)
            return hwnd

        pystray._win32.Icon._create_window = custom_create_window

        def custom_on_notify(self, wparam, lparam):
            # Clic izquierdo: repliega Hidden Icons y despierta a Akai directamente sin abrir menú
            if lparam == win32.WM_LBUTTONUP:
                _dismiss_tray_overflow(self._hwnd)
                try:
                    left_cb = getattr(self, "_akai_left_click_cb", None)
                    if callable(left_cb):
                        left_cb()
                    else:
                        self()
                except Exception as e:
                    print(f"[TrayManager] Error ejecutando acción de clic izquierdo: {e}")
            # Clic derecho: despliega menú contextual nativo en Modo Oscuro
            elif self._menu_handle and lparam == win32.WM_RBUTTONUP:
                try:
                    uxtheme = ctypes.windll.uxtheme
                    flush = uxtheme[136]
                    flush.argtypes = []
                    flush.restype = None
                    flush()
                except Exception:
                    pass

                _apply_dark_mode_to_hwnd(self._hwnd)
                _apply_dark_mode_to_hwnd(self._menu_hwnd)

                try:
                    win32.SetForegroundWindow(self._hwnd)

                    point = wintypes.POINT()
                    win32.GetCursorPos(ctypes.byref(point))

                    hmenu, descriptors = self._menu_handle
                    index = win32.TrackPopupMenuEx(
                        hmenu,
                        win32.TPM_RIGHTALIGN | win32.TPM_BOTTOMALIGN | win32.TPM_RETURNCMD,
                        point.x,
                        point.y,
                        self._menu_hwnd,
                        None
                    )
                    try:
                        win32.PostMessage(self._hwnd, 0, 0, 0)
                    except Exception:
                        pass

                    if index > 0:
                        descriptors[index - 1](self)
                except Exception as e:
                    print(f"[TrayManager] Error desplegando menú contextual Win32: {e}")

        pystray._win32.Icon._on_notify = custom_on_notify
    except Exception as e:
        print(f"[TrayManager] Error al inicializar soporte Dark Mode en pystray: {e}")

# Inicializar Dark Mode y parches a nivel de módulo
_setup_win32_dark_mode()
_patch_pystray_win32()

class TrayManager:
    """
    Gestor de la bandeja del sistema (System Tray / Área de notificación de Windows)
    para Akai OS Assistant utilizando pystray.
    Proporciona icono discreto en los iconos ocultos, despertar directo con clic izquierdo,
    menú contextual rápido en Modo Oscuro con clic derecho y tooltip reactivo de estado.
    """
    STATUS_MAP = {
        "STANDBY": "Akai OS Assistant — En reposo",
        "LISTENING": "Akai — Escuchando",
        "THINKING": "Akai — Procesando",
        "SPEAKING": "Akai — Hablando",
        "MINI_MODE": "Akai — Modo Mini",
        "REASONING_HIGH": "Akai — Razonamiento Avanzado (Pensando a fondo)"
    }

    def __init__(
        self,
        icon_path: str,
        on_wake_cb: Optional[Callable[[], None]] = None,
        on_deploy_cb: Optional[Callable[[], None]] = None,
        on_open_console_cb: Optional[Callable[[], None]] = None,
        on_reset_ui_scale_cb: Optional[Callable[[], None]] = None,
        on_restart_cb: Optional[Callable[[], None]] = None,
        on_exit_cb: Optional[Callable[[], None]] = None
    ):
        self.icon_path = icon_path
        self.on_wake_cb = on_wake_cb
        self.on_deploy_cb = on_deploy_cb
        self.on_open_console_cb = on_open_console_cb
        self.on_reset_ui_scale_cb = on_reset_ui_scale_cb
        self.on_restart_cb = on_restart_cb
        self.on_exit_cb = on_exit_cb
        self.icon: Optional[pystray.Icon] = None
        self._is_running = False
        self._wake_lock = threading.Lock()
        self._last_action_ts: dict[str, float] = {}

    def _load_icon_image(self) -> Image.Image:
        """Carga el icono desde disco o genera un fallback monocromático en memoria si faltase."""
        if os.path.exists(self.icon_path):
            try:
                return Image.open(self.icon_path)
            except Exception as e:
                print(f"[TrayManager] Error cargando {self.icon_path}: {e}")

        # Fallback en memoria: imagen RGBA 32x32 carmesí (#D60B0B)
        img = Image.new("RGBA", (32, 32), (214, 11, 11, 255))
        return img

    def _can_trigger_action(self, action_key: str) -> bool:
        with self._wake_lock:
            now = time.monotonic()
            last_ts = self._last_action_ts.get(action_key, 0.0)
            if (now - last_ts) < 0.5:
                return False
            self._last_action_ts[action_key] = now
            return True

    def _handle_wake(self, icon=None, item=None):
        if not self._can_trigger_action("wake"):
            return
        if self.on_wake_cb:
            threading.Thread(target=self.on_wake_cb, daemon=True).start()

    def _handle_deploy(self, icon=None, item=None):
        if not self._can_trigger_action("deploy"):
            return
        cb = self.on_deploy_cb or self.on_wake_cb
        if cb:
            threading.Thread(target=cb, daemon=True).start()

    def _handle_open_console(self, icon=None, item=None):
        if not self._can_trigger_action("open_console"):
            return
        if self.on_open_console_cb:
            threading.Thread(target=self.on_open_console_cb, daemon=True).start()

    def _handle_reset_ui_scale(self, icon=None, item=None):
        if not self._can_trigger_action("reset_ui_scale"):
            return
        if self.on_reset_ui_scale_cb:
            threading.Thread(target=self.on_reset_ui_scale_cb, daemon=True).start()

    def _handle_restart(self, icon=None, item=None):
        if self.on_restart_cb:
            threading.Thread(target=self.on_restart_cb, daemon=True).start()

    def _handle_exit(self, icon=None, item=None):
        if self.on_exit_cb:
            threading.Thread(target=self.on_exit_cb, daemon=True).start()

    def start(self):
        """Inicia el icono en la bandeja del sistema en un hilo desacoplado no bloqueante."""
        if self._is_running:
            return

        _setup_win32_dark_mode()
        image = self._load_icon_image()

        menu = pystray.Menu(
            pystray.MenuItem("Desplegar Akai", self._handle_deploy, default=True),
            pystray.MenuItem("Abrir consola", self._handle_open_console),
            pystray.MenuItem("Restablecer escala (100%)", self._handle_reset_ui_scale),
            pystray.MenuItem("Reiniciar Akai", self._handle_restart),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Salir de Akai", self._handle_exit)
        )

        self.icon = pystray.Icon(
            name="Akai",
            icon=image,
            title="Akai OS Assistant — En reposo",
            menu=menu
        )
        self.icon._akai_left_click_cb = self._handle_wake

        try:
            self.icon.run_detached()
            self._is_running = True
            print("[TrayManager] Icono residente inicializado en System Tray con éxito (Dark Mode activado).")
        except Exception as e:
            print(f"[TrayManager] Error iniciando icono del tray: {e}")

    def update_status(self, state: str):
        """Actualiza el texto informativo flotante (tooltip) según el estado actual."""
        if not self.icon:
            return

        title = self.STATUS_MAP.get(state, f"Akai — {state}")
        try:
            self.icon.title = title
        except Exception:
            pass

    def stop(self):
        """Retira limpiamente el icono de la bandeja del sistema."""
        if self.icon and self._is_running:
            try:
                self.icon.stop()
            except Exception:
                pass
            self._is_running = False
