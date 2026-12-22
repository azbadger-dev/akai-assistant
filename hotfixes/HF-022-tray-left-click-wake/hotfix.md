# Hotfix HF-022: Activar despertar directo en clic izquierdo del System Tray

- **Estado:** VERIFICADO
- **Fecha:** 2026-12-08
- **Archivos Afectados:** `src/backend/tray_manager.py`
- **Área:** Win32 / System Tray

## 1. Síntoma o Requisito Express
Al hacer **clic izquierdo** sobre el icono de Akai en la bandeja del sistema (`Hidden Icons` de la taskbar de Windows), se desplegaba el mismo menú contextual (`Despertar Akai`, `Reiniciar Akai`, `Salir de Akai`) que con el **clic derecho**, en lugar de despertar directamente a Akai.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:** En `src/backend/tray_manager.py`, el parche Win32 `_patch_pystray_win32()` interceptaba `custom_on_notify` con `if self._menu_handle and lparam in (win32.WM_LBUTTONUP, win32.WM_RBUTTONUP):`, forzando el menú `TrackPopupMenuEx` también en clic izquierdo y dejando inalcanzable la rama `elif lparam == win32.WM_LBUTTONUP: self()` que invoca el `MenuItem(..., default=True)` (`"Despertar Akai"`).
- **Intervención:**
  1. En `_patch_pystray_win32() -> custom_on_notify`, priorizar `if lparam == win32.WM_LBUTTONUP:` para replegar automáticamente el popup de Hidden Icons (`_dismiss_tray_overflow(self._hwnd)`: `SetForegroundWindow` + `PostMessage` + cierre/ocultación de `TopLevelWindowForOverflowXamlIsland` / `NotifyIconOverflowWindow` si está visible, dado que `dock_window` emerge con `SWP_NOACTIVATE`) e invocar directamente `self()` (`"Despertar Akai"`) bajo `try/except` silencioso, restringiendo el menú contextual Dark Mode (`TrackPopupMenuEx`) exclusivamente a `WM_RBUTTONUP`.
  2. Añadir un debounce seguro (`0.5s` con `threading.Lock` y `time.monotonic()`) en `TrayManager._handle_wake` para evitar doble disparo si el usuario realiza doble clic izquierdo sobre el icono del tray.

## 3. Tareas Atómicas
- [x] T1: Aplicar cambio quirúrgico en `src/backend/tray_manager.py` y actualizar docstrings del flujo Win32.
- [x] T2: Auditoría técnica (`tools/qa_baseline.py --all --strict-reqs`) y verificación Win32/Pytest-free del despacho `WM_LBUTTONUP` vs `WM_RBUTTONUP`.

## 4. Harness de Auditoría (QA Checklist)
- [x] `tools/qa_baseline.py --all --strict-reqs` = `PASS`.
- [x] Comprobación funcional: `WM_LBUTTONUP` dispara `on_wake_cb` sin abrir menú y con debounce ante doble clic; `WM_RBUTTONUP` despliega menú contextual Dark Mode (`Despertar Akai`, `Reiniciar Akai`, `Salir de Akai`).
- [x] Cero excepciones o trazas de error en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`pythonw.exe`).
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (0% CPU en reposo).
- [x] Verificación de comando ejecutable en Git Bash.
