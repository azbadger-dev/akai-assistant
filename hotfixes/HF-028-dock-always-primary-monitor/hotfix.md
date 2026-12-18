# Hotfix HF-028: Anclaje Permanente del Dock al Monitor Principal al Desplegar desde Mini-Widget

- **Estado:** VERIFICADO
- **Fecha:** 2026-12-18
- **Archivos Afectados:** `src/backend/core.py`, `tests/test_ui_scaling.py`
- **Área:** Backend / Win32

## 1. Síntoma o Requisito Express
Tras la **Spec 036**, al mover el Mini-Widget minimizado a un monitor secundario (p. ej. el monitor superior) y volver a desplegar Akai, el Dock se quedaba desplegado en ese monitor secundario en lugar de regresar al **monitor principal** sobre la barra de tareas y el reloj del sistema. Al volver a minimizar, el Mini-Widget sí debe conservar su posición en el monitor secundario donde el usuario lo dejó.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:** En Spec 036 (`ec88893`), `get_dock_physical_geometry()`, `set_dock_geometry_mode()` y los helpers asociados de `src/backend/core.py` pasaron de consultar `get_work_area()` (`SystemParametersInfoW(SPI_GETWORKAREA)` del monitor principal) a consultar `_get_window_monitor_info(dock_window)`. Como `dock_window` y el Mini-Widget comparten el mismo HWND Win32, al restaurar desde un monitor secundario `GetWindowRect(hwnd)` devolvía ese monitor secundario y fijaba allí la geometría desplegada del Dock.
- **Intervención:**
  - En `src/backend/core.py`, anclar todas las consultas de monitor/DPI del Dock desplegado al monitor principal (`get_work_area()` en `get_dock_physical_geometry()`, `_get_window_monitor_info(None)` en `get_mini_physical_geometry`, `get_default_expanded_physical_geometry`, `_sync_all_windows_ui_scale`, `update_dock_hit_region`, `_show_expanded_window`, `AkaiApi.get_ui_scale_state` y `on_expanded_before_show`, y `_, _, _, scale = _get_window_monitor_info(None)` en la rama Dock de `set_dock_geometry_mode()`).
  - Preservar intacta la rama `if is_minimized:` en `set_dock_geometry_mode()` y la memoria multi-monitor de `session_mini_state` / `get_monitor_geometry(x+half, y+half)` para que al volver a minimizar el Mini-Widget reaparezca en el monitor secundario donde estaba.
  - Añadir prueba unitaria de no-regresión en `tests/test_ui_scaling.py` (incluyendo verificación AST de que los métodos del Dock en `core.py` no pasen `dock_window` a `_get_window_monitor_info`).

## 3. Tareas Atómicas
- [x] T1: Aplicar parche quirúrgico en `src/backend/core.py` manteniendo techo *Ratchet* (`<= 5020` líneas).
- [x] T2: Añadir prueba unitaria determinista de no-regresión en `tests/test_ui_scaling.py`.
- [x] T3: Auditoría técnica, verificación de logs/recursos y actualización de memoria en 2 niveles (`MEMORY.md` + `docs/history.md`).

## 4. Harness de Auditoría (QA Checklist)
- [x] `tools/qa_baseline.py --all --strict-tray --strict-reqs` = `PASS`.
- [x] Comprobación de que el Dock se despliega en el monitor principal mientras el Mini-Widget conserva su monitor secundario al minimizar (`tests/test_ui_scaling.py`: `24/24` + verificación AST y coordenadas reales multi-monitor de `AzDesktop`).
- [x] Cero excepciones o trazas de error en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`pythonw.exe`).
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (0% CPU en reposo).
- [x] Verificación de comando ejecutable en Git Bash.
