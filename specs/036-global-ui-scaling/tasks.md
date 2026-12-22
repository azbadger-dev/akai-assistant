# Tareas Atómicas — Spec 036: Escala Proporcional Global de Interfaz

**Plan de referencia:** `specs/036-global-ui-scaling/plan.md`  
**Objetivo Ratchet:** `src/backend/core.py <= 5020` líneas (proyectado `~4956`) · `src/backend/ui_scaling.py <= 850` líneas.

---

- [x] **T1: Blueprint y esquema inicial de `ui.scale`**
  - Actualizar `blueprints/config.blueprint.json` agregando `"scale": 1.0` dentro de `"ui"`.
  - Verificar que `load_config` / `update_config_atomic` de `src/backend/bootstrap.py` hidratan y preservan `ui.scale` y `ui.spatial_memory` sin afectar configuraciones previas.

- [x] **T2: Crear módulo puro `src/backend/ui_scaling.py` (`<= 850` líneas)**
  - Definir constantes de los 6 niveles (`ALLOWED_UI_SCALES`, `DEFAULT_UI_SCALE`, `TOP_BREATH_MARGIN_LOGICAL_PX = 24`) y dimensiones base de Dock, Mini-Widget, Ventana Expandida y Onboarding.
  - Implementar `sanitize_ui_scale`, `load_requested_ui_scale`, `save_requested_ui_scale`, `load_spatial_memory`, `save_expanded_spatial_memory`, `save_mini_spatial_memory` usando `bootstrap.py` y `akai_logger.py`.
  - Implementar `resolve_effective_scale` con cálculo sobre `rcWork`, reserva superior `>= 24 px`, descenso discreto hasta `0.50` y preservación de preferencia deseada.
  - Implementar funciones puras de geometría física: `compute_dock_geometry`, `compute_dock_hit_rectangles` (redondeo seguro anti-recorte para `SetWindowRgn`), `compute_mini_geometry`, `compute_mini_snap_position`, `compute_expanded_geometry`, `normalize_expanded_logical_size`, `compute_onboarding_geometry` y `build_ui_scale_payload`.

- [x] **T3: Delegar geometría e integrar IPC/ZoomFactor en `src/backend/core.py`**
  - Extraer las implementaciones puras de geometría Dock/Mini/Expanded (`L223–335`), cálculo de rectángulos en `update_dock_hit_region` y matemática de *snap* en `_drag_mini_thread` delegando a `ui_scaling.py` (reduciendo el conteo total de líneas de `core.py` por debajo de `5020`).
  - Implementar `_apply_webview_zoom_factor(window, scale)` en hilo UI WinForms con manejo silencioso si `_coreWebView2Controller` no está disponible.
  - Implementar `_sync_all_windows_ui_scale(push_to_ui=True)` evaluando asimétricamente el `rcWork` propio del monitor del Dock, de `expanded_window` y de Onboarding.
  - Normalizar `session_expanded_state` a dimensiones lógicas base `1.0x` en `_drag_expanded_thread`, `_resize_expanded_thread` y `collapse_to_dock`, persistiendo `spatial_memory` de forma atómica sin deformación acumulativa (`CL-07`).
  - Cargar y auto-reparar `ui.scale` y `ui.spatial_memory` en `main()`, aplicar `ZoomFactor` y empujar `setUiScaleState` en `on_dock_loaded` / `on_expanded_loaded`.
  - Exponer `get_ui_scale_state`, `set_ui_scale` y `reset_ui_scale` en `AkaiApi`.

- [x] **T4: Rescate rápido en System Tray (`src/backend/tray_manager.py`)**
  - Añadir parámetro opcional `on_reset_ui_scale_cb` en `TrayManager.__init__` y callback `_handle_reset_ui_scale` con debounce `0.5s` (`_can_trigger_action`).
  - Insertar `pystray.MenuItem("Restablecer escala (100%)", self._handle_reset_ui_scale)` en el menú contextual manteniendo intactos los ítems y separador existentes.
  - Conectar en `core.py` (`TrayManager(..., on_reset_ui_scale_cb=reset_ui_scale_from_tray)`) de forma segura aunque Dock/Expandida/Onboarding estén ocultos o en `STANDBY` (`CL-06`).

- [x] **T5: Escala proporcional y sincronización en vivo en `src/backend/onboarding_window.py`**
  - Al abrir Onboarding (`open_onboarding_window`), consultar `ui.scale` y evaluar `rcWork` del monitor objetivo con margen `>= 24 px` para calcular tamaño físico y centrado exacto + aplicar `ZoomFactor` en `_on_loaded`.
  - Implementar `sync_onboarding_ui_scale(requested_scale)` bajo `_WINDOW_LOCK` para actualizar geometría y `ZoomFactor` en vivo si Onboarding está abierto (`RF-12`, `RF-13`), con tolerancia silenciosa si fue cerrado.

- [x] **T6: Frontend modular Página 4 (`index.html`, `ui_scale.css`, `ui_scale.js`)**
  - En `src/frontend/index.html`: cargar `ui_scale.css` y `ui_scale.js`, actualizar indicadores a `4` páginas (`Página N de 4`) y añadir `<div class="settings-slots-page" data-page="3">` con `#ui-scale-control` (`#btn-ui-scale-reset`, `#ui-scale-slider`, `#ui-scale-badge`).
  - En `src/frontend/ui_scale.css`: implementar estilos de la fila estándar de `26 px` respetando *Flat Matte Dark Surface Elevation* y Regla del Rojo Puro (monocromático en reposo, rojo puro `#D60B0B`/`#E11D2E` solo en interacción activa/arrastre/foco, cero halos, badge `· máx` legible sin desbordar).
  - En `src/frontend/ui_scale.js`: implementar sincronización con `get_ui_scale_state` / `set_ui_scale` / `reset_ui_scale` / `window.setUiScaleState`, salvaguarda anti-salto en arrastre (`pointerdown` + `input` preview -> `change` / `pointerup` commit), soporte discreto por teclado, cancelación segura ante pérdida de foco/cierre (`CL-05`) y `wheel` aislado con `stopPropagation`.

- [x] **T7: Crear suite de pruebas unitarias deterministas (`tests/test_ui_scaling.py`)**
  - Cubrir los 6 niveles discretos, normalización/*snap* de valores corruptos (`CL-01`), persistencia atómica sin degradación de `ui.scale`, auto-ajuste `rcWork` con margen `>= 24 px` y fallback a `0.50` (`CL-02`), transición multi-monitor (`CU-03`), rectángulos seguros `SetWindowRgn` (`CL-03`), *snap* magnético Mini-Widget, normalización `1.0x` sin deriva en Ventana Expandida (`CL-07`), Onboarding y esquema de `blueprints/config.blueprint.json`.

- [x] **T8: Auditoría QA Baseline + Pruebas E2E reales en PyWebView**
  - Ejecutar `./.venv/Scripts/python.exe tools/qa_baseline.py --all` y confirmar `VEREDICTO: PASS` (incluyendo `--check-unit` y `--check-modularity`).
  - Completar todas las verificaciones de `specs/036-global-ui-scaling/testing-checklist.md` en PyWebView real y limpiar cualquier archivo temporal/residual.
