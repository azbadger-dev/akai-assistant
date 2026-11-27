# Hotfix HF-001: Menú Contextual del Tray Icon en Modo Oscuro Win32 y Activación por Clic Izquierdo

- **Estado:** VERIFICADO
- **Fecha:** 2026-10-21
- **Archivos Afectados:** `src/backend/tray_manager.py`
- **Área:** Win32 Desktop / System Tray

## 1. Síntoma o Requisito Express
El menú contextual del icono de Akai en la bandeja del sistema (System Tray) se renderizaba con el tema clásico blanco/claro de Windows, contrastando con el tema oscuro del sistema operativo y de aplicaciones como Discord. Además, al hacer clic izquierdo sobre el icono residente solo se activaba la acción por defecto ("Despertar Akai") sin desplegar las opciones ("Reiniciar Akai", "Salir de Akai").

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:** Los menús emergentes Win32 (`TrackPopupMenuEx`) en Windows 11 requieren la invocación explícita de APIs no documentadas de `uxtheme.dll` (`SetPreferredAppMode` con ordinal 135 y `FlushMenuThemes` con ordinal 136) para que el gestor de temas aplique los estilos oscuros nativos. En `pystray._win32.Icon._on_notify`, el mensaje `WM_LBUTTONUP` invocaba directamente `self()` en lugar de abrir el menú contextual.
- **Intervención Quirúrgica:**
  1. En `src/backend/tray_manager.py`, se implementaron `_setup_win32_dark_mode()` y `_apply_dark_mode_to_hwnd(hwnd)` usando `ctypes`:
     - `uxtheme.dll[135](2)` (`SetPreferredAppMode(ForceDark)`).
     - `uxtheme.dll[136]()` (`FlushMenuThemes()`).
     - `uxtheme.dll[133](hwnd, True)` (`AllowDarkModeForWindow`).
     - `uxtheme.SetWindowTheme(hwnd, "DarkMode_Explorer", None)`.
     - `dwmapi.DwmSetWindowAttribute(hwnd, 20, byref(c_int(1)), 4)` (`DWMWA_USE_IMMERSIVE_DARK_MODE`).
  2. Se parcheó `pystray._win32.Icon._on_notify` para que tanto `WM_LBUTTONUP` (clic izquierdo) como `WM_RBUTTONUP` (clic derecho) refresquen el tema con `FlushMenuThemes()` y desplieguen `TrackPopupMenuEx`.
  3. Se añadió un separador nativo (`pystray.Menu.SEPARATOR`) previo a la opción "Salir de Akai".

## 3. Tareas Atómicas
- [x] T1: Implementar funciones ctypes para inicialización de Dark Mode Win32 (`_setup_win32_dark_mode`, `_apply_dark_mode_to_hwnd`) en `src/backend/tray_manager.py`.
- [x] T2: Parchear `pystray._win32.Icon` para desplegar menú con clic izquierdo y aplicar estilos oscuros antes de `TrackPopupMenuEx`.
- [x] T3: Añadir `Menu.SEPARATOR` antes de "Salir de Akai" en `TrayManager.start()`.
- [x] T4: Auditoría técnica y verificación de no-regresión.

## 4. Harness de Auditoría (QA Checklist)
- [x] Comprobación del menú oscuro: fondo gris carbón (`#202020`), bordes redondeados y tipografía blanca idéntica a Discord en Windows 11.
- [x] Clic izquierdo (`WM_LBUTTONUP`) y clic derecho (`WM_RBUTTONUP`) despliegan el menú contextual correctamente.
- [x] Cero excepciones o trazas de error en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`taskkill //F //IM pythonw.exe` previo verificado).
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (0.00% CPU en reposo).
- [x] Comando de prueba funcional en Git Bash:
  `taskkill //F //IM pythonw.exe 2>/dev/null || true; ./.venv/Scripts/python.exe src/backend/core.py --wake`
