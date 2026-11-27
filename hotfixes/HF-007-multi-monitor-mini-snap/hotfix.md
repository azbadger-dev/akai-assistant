# Hotfix HF-007: Calibración Multi-Monitor, Márgenes Perimetrales y Snap Magnético en Modo Minimizado

- **Estado:** VERIFICADO
- **Fecha:** 2026-11-15
- **Archivos Afectados:** `src/backend/core.py`, `src/frontend/app.js`
- **Área:** Backend / Frontend / Win32 / Geometría Multi-Monitor

## 1. Síntoma o Requisito Express
1. **Pérdida de Posición en Monitores Secundarios:** Al arrastrar el Mini-Widget (`88×88 px`) a un monitor secundario (superior o inferior), expandir a Dock Compacto y volver a minimizar (`—`), Akai olvidaba dónde lo dejó el usuario y reaparecía forzosamente en el monitor principal.
2. **Ausencia de Magnetismo en Esquinas:** Mover el mini-widget requería precisión milimétrica manual para alinearlo en las esquinas de los monitores.
3. **Restricción Rígida sobre la Taskbar:** En el monitor principal, el clamping impedía que el usuario pudiera posar el mini-widget sobre la barra de tareas si así lo deseaba tras desacoplarlo voluntariamente.
4. **Despliegue Involuntario al Soltar Arrastre:** Al arrastrar hacia esquinas superiores o al imantarse, el cursor quedaba sobre el cuerpo del widget; al soltar el clic (`mouseup`), el navegador interpretaba un clic sobre el visualizador y expandía el dock inmediatamente.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:**
  1. `get_work_area()` en `src/backend/core.py` utilizaba `SystemParametersInfoW(SPI_GETWORKAREA, ...)`, llamada Win32 que retorna exclusivamente las coordenadas del **monitor primario** (`0, 0, right, bottom`). En un setup multi-monitor vertical donde los monitores tienen coordenadas negativas (ej. monitor superior `y: -617 a 0` o `y: -1080 a 0`) o superiores (ej. `y: 823 a 1166`), el clamping defensivo de `get_mini_physical_geometry` forzaba las coordenadas dentro del monitor primario.
  2. En `_drag_mini_thread()`, el arrastre operaba con los límites globales del escritorio virtual (`SM_CXVIRTUALSCREEN`) sin lógica de detección del monitor activo ni atracción magnética perimetral.
  3. El evento `click` en `#visualizer-module` (`app.js`) no discriminaba si el `mousedown` inicial provino del tirador de arrastre ni si el usuario acababa de soltar un arrastre.
- **Intervención:**
  1. Integrar estructuras Win32 `MONITORINFO` y funciones nativas `MonitorFromPoint` y `GetMonitorInfoW` en `src/backend/core.py`.
  2. Implementar `get_monitor_info_at(x, y)` (`get_monitor_geometry`) para resolver dinámicamente el monitor activo y obtener su `rcWork` y `rcMonitor`.
  3. Actualizar `get_mini_physical_geometry()` para validar la memoria de sesión (`session_mini_state["x"]`, `session_mini_state["y"]`) contra el monitor específico donde se ubicó, preservando las coordenadas en monitores secundarios y terciarios sin saltar al primario.
  4. Implementar **Magnetic Corner Snapping con Histéresis** en `_drag_mini_thread()`:
     - 4 esquinas de atracción por monitor calculadas con base en `rcWork` (respetando automáticamente la barra de tareas en el monitor principal y borde físico en monitores secundarios).
     - Radio de atracción: ~40 px físicos.
     - Ruptura por histéresis: si el usuario continúa arrastrando más de ~22 px desde el punto de imantación, el imán se desacopla para permitir micro-ajustes libres.
     - Permisividad sobre Taskbar: el clamping de arrastre en el monitor primario permite posar el widget libremente sobre la barra de tareas tras desacoplarse.
  5. **Doble Cerrojo Anti-Despliegue Accidental (Frontend + Backend):**
     - En `app.js`: se exige que `mousedown` haya iniciado dentro del cuerpo del módulo (y no en el tirador), se bloquea cualquier clic si `isDraggingMini` está activo o si han transcurrido menos de 350 ms desde que se soltó el arrastre (`dragMiniEndTime`).
     - En `core.py`: `restore_from_mini()` descarta llamadas si `_is_dragging_mini` o si `time.time() - _last_drag_mini_time < 0.35`.

## 3. Tareas Atómicas
- [x] T1: Inspeccionar topología multi-monitor Win32 real en AzDesktop y verificar coordenadas (`rcMonitor` / `rcWork`).
- [x] T2: Implementar `get_monitor_geometry(x, y)` y actualizar `get_mini_physical_geometry()` en `src/backend/core.py`.
- [x] T3: Implementar algoritmo de Snap Magnético con histéresis y clamping multi-monitor en `_drag_mini_thread()`.
- [x] T4: Implementar doble cerrojo anti-despliegue accidental tras arrastre en `app.js` y `core.py`.
- [x] T5: Auditoría técnica y verificación del harness de no-regresión (0% CPU en reposo, 0 MB VRAM, logs limpios).

## 4. Harness de Auditoría (QA Checklist)
- [x] Persistencia de posición: al arrastrar a monitores secundarios (coordenadas negativas o superiores), expandir y minimizar, el widget reaparece en el monitor secundario.
- [x] Snap magnético funcional en las 4 esquinas de cada monitor.
- [x] Desacople por histéresis funcional para micro-ajustes sin efecto "pegajoso".
- [x] Snap inferior en monitor principal respeta la taskbar, y permite arrastre libre sobre ella al desacoplarse.
- [x] Cerrojo anti-despliegue: soltar el arrastre en esquinas superiores NO abre el dock grande; se exige un clic completo (presionar y soltar en el cuerpo sin arrastrar) para restaurar.
- [x] Cero excepciones en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`pythonw.exe`).
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (0% CPU en reposo).
- [x] Verificación de comando ejecutable en Git Bash.
