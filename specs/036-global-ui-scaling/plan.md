# Plan de Arquitectura Técnica — Spec 036: Escala Proporcional Global de Interfaz

**Spec origen:** `specs/036-global-ui-scaling/spec.md`  
**Flujo SDD:** `/sdd-team` (multi-subsistema, *Zero-Bloatware*, modularidad estricta con techo *Ratchet*)  
**Dependencias nuevas en `requirements.txt`:** `0`

---

## 1. Visión Arquitectónica General

El sistema introduce un escalado proporcional unificado en 6 niveles discretos (`0.50`, `0.75`, `1.0`, `1.25`, `1.50`, `1.75`) para todo el ecosistema de ventanas PyWebView/WebView2 de A.K.A.I.:

1. **Motor Híbrido WebView2 + Win32:**
   - El contenido HTML/CSS/JS (Dock, Previsualizador, `#settings-module`, Mini-Widget, Ventana Expandida / Consola / Markdown / KaTeX / Tokens y Ventana de Onboarding) escala nativamente mediante `CoreWebView2Controller.ZoomFactor = effective_scale`.
   - La geometría Win32 de cada ventana (`SetBounds`, `SetWindowPos`, `Location`, `Size` y regiones `SetWindowRgn`) se calcula en píxeles físicos usando el factor combinado:
     $$\text{physical\_scale} = \text{dpi\_scale} \times \text{effective\_scale}$$
2. **Evaluación Multi-Monitor Asimétrica (`rcWork`):**
   - Cada ventana consulta el área útil (`rcWork`) y DPI del monitor donde reside o va a abrirse, reservando un margen superior mínimo de respiro `>= 24 px` (`top_margin_phys = max(24, ceil(24 * dpi_scale))`).
   - El Dock evalúa siempre su peor caso desplegado (`514 × 580` con `#preview-module` y `#settings-module` abiertos) para no cambiar de escala al desplegar paneles; el badge de Página 4 (`<n>% · máx` e `is_clamped`) refleja el estado del Dock sobre su monitor activo.
   - Ventana Expandida, Mini-Widget y Onboarding evalúan independientemente el `rcWork` de **su propio monitor** sin superar la escala solicitada (`ui.scale`) y sin sobrescribir la preferencia persistida en `config.json`.
3. **Desacoplamiento Modular y Techo *Ratchet* de `core.py`:**
   - Toda lógica pura de validación/*snap*, persistencia atómica de `ui.scale` y `spatial_memory`, matemática de `rcWork`, cálculo geométrico por ventana, rectángulos `SetWindowRgn`, *snap* magnético del Mini-Widget y normalización lógica base de `expanded_window` se aísla en **`src/backend/ui_scaling.py` (`<= 850` líneas)**.
   - `src/backend/core.py` (actualmente `5014` líneas, límite *Ratchet* `5020`) extrae y delega la geometría hacia `ui_scaling.py`, proyectando quedar alrededor de **`~4956` líneas (`<= 4980`, margen holgado de ~40–64 líneas bajo el techo `5020`)**.

---

## 2. Inventario de Archivos a Crear y Modificar

| Archivo | Acción | Rol en Spec 036 | Proyección de Líneas / Techo |
| :--- | :--- | :--- | :--- |
| `blueprints/config.blueprint.json` | Modificar | Añadir `"scale": 1.0` dentro de `"ui"` | ~32 L (sin cap) |
| `src/backend/ui_scaling.py` | **Crear** | Módulo puro de escala, `rcWork`, geometría Win32, `SetWindowRgn`, *snap* magnético, persistencia | `~440–520 L` (`<= 850 L`) |
| `src/backend/core.py` | Modificar | Delegar geometría a `ui_scaling.py`, aplicar `ZoomFactor`, sincronizar ventanas vivas, normalizar `spatial_memory`, exponer IPC en `AkaiApi` | `~4956 L` (`<= 5020 L` *Ratchet*) |
| `src/backend/tray_manager.py` | Modificar | Añadir `"Restablecer escala (100%)"` en menú `pystray` y callback `on_reset_ui_scale_cb` | `~345 L` (`<= 850 L`) |
| `src/backend/onboarding_window.py` | Modificar | Geometría inicial `760×620` escalada/centrada en `rcWork`, `ZoomFactor` y `sync_onboarding_ui_scale()` | `~625 L` (`<= 850 L`) |
| `src/frontend/index.html` | Modificar | Cargar `ui_scale.css`/`ui_scale.js`, añadir Página 4 (`data-page="3"`) y actualizar dots a `4` páginas | `~375 L` (sin cap) |
| `src/frontend/ui_scale.css` | **Crear** | Estilos *Flat Matte Dark* + Regla del Rojo Puro para fila `26 px` de Página 4 | `~145 L` (`<= 850 L`) |
| `src/frontend/ui_scale.js` | **Crear** | Slider discreto, salvaguarda anti-salto (`pointerdown`/`input`/`change`/teclado/abandono), botón reset `100%`, sync `setUiScaleState` | `~210 L` (`<= 850 L`) |
| `tests/test_ui_scaling.py` | **Crear** | Pruebas unitarias deterministas `unittest` stdlib sobre lógica pura de `ui_scaling.py` | `~320 L` (`<= 850 L`) |

> **Nota sobre `app.js` y `styles.css`:** No requieren cambios. `setSettingsPage()` en `src/frontend/app.js` ya detecta dinámicamente el total de `.settings-slots-page` y `.settings-page-dot` en el DOM, y `ui_scale.js` detendrá la propagación de eventos `wheel` sobre `#ui-scale-slider` para no interferir con el paginador por rueda.

---

## 3. Diseño Detallado por Subsistemas

### 3.1. Módulo Puro `src/backend/ui_scaling.py`

Reutiliza `log_akai_message` (`src/backend/akai_logger.py`) y `load_config` / `update_config_atomic` (`src/backend/bootstrap.py`). No importa `webview`, `pythonnet` ni mantiene referencias a `HWND`s activos, facilitando pruebas unitarias 100% deterministas sin mocks ciegos.

#### Constantes Base
- `ALLOWED_UI_SCALES: Tuple[float, ...] = (0.50, 0.75, 1.0, 1.25, 1.50, 1.75)`
- `DEFAULT_UI_SCALE: float = 1.0`
- `TOP_BREATH_MARGIN_LOGICAL_PX: int = 24`
- Constantes Dock: `DOCK_BASE_WIDTH_RIGHT = 242`, `DOCK_BASE_WIDTH_SPLIT = 514`, `DOCK_BASE_HEIGHT = 356`, `DOCK_SETTINGS_PANEL_HEIGHT = 212`, `DOCK_SETTINGS_GAP = 12`, `DOCK_SETTINGS_EXTRA_HEIGHT = 224`, `DOCK_MAX_HEIGHT = 580`, `DOCK_LEFT_MODULE_WIDTH = 260`, `DOCK_MARGIN_PX = 16`.
- Constantes Mini-Widget: `MINI_CANVAS_SIZE = 120`, `MINI_BOX_SIZE = 88`, `MINI_PAD_SIZE = 16`, `MINI_MARGIN_X = 24`, `MINI_MARGIN_Y = 20`, `MINI_SNAP_RADIUS = 40`, `MINI_BREAK_DISTANCE = 22`.
- Constantes Ventana Expandida: `EXPANDED_DEFAULT_WIDTH = 860`, `EXPANDED_DEFAULT_HEIGHT = 520`, `EXPANDED_MIN_WIDTH = 480`, `EXPANDED_MIN_HEIGHT = 320`, `EXPANDED_GAP_TO_DOCK = 24`, `EXPANDED_MARGIN = 16`.
- Constantes Onboarding: `ONBOARDING_BASE_WIDTH = 760`, `ONBOARDING_BASE_HEIGHT = 620`.

#### Reglas Geométricas Clave
1. **Margen de respiro superior (`>= 24 px`):**
   $$\text{top\_margin\_phys}(\text{dpi\_scale}) = \max(24, \lceil 24 \times \text{dpi\_scale} \rceil)$$
   Garantiza al menos `24` píxeles físicos y `24` DIP lógicos de separación contra `rcWork.top`.
2. **Evaluación de cabida en `rcWork` (`resolve_effective_scale`):**
   Dada `requested_scale` (ya normalizada), dimensiones base `(base_w, base_h)`, márgenes horizontales/verticales y `(work_rect, dpi_scale)`:
   - Recorre `ALLOWED_UI_SCALES` en orden descendente para todos los `s <= requested_scale`.
   - Para cada candidato `s`: `phys = dpi_scale * s`. Verifica que el ancho requerido quepa en `work_w` y la altura requerida (incluyendo margen inferior si aplica y `top_margin_phys`) quepa en `work_h`.
   - Retorna el mayor `s` que quepa; si ni `0.50` cabe (pantalla extremadamente diminuta, `CL-02`), retorna `0.50` como mínimo seguro sin bucle infinito y marca `is_clamped = (effective_scale < requested_scale)`.
3. **Regiones `SetWindowRgn` (`compute_dock_hit_rectangles` — `RF-05`, `CL-03`):**
   - Usa `phys = dpi_scale * effective_scale`.
   - Aplica redondeo conservador hacia el margen transparente interno de `16 px` (`math.floor` - 1 px para `left`/`top` y `math.ceil` + 1 px para `right`/`bottom`, acotado estrictamente dentro de `[0, w_phys] × [0, h_phys]`).
   - Esto absorbe diferencias de ±1–2 px de subpixelado en Chromium bajo escalas fraccionarias (`0.75`, `1.25`, `1.50`, `1.75`) y DPIs fraccionarios (`125%`, `150%`), sin invadir el área vacía *click-through*.
4. **Normalización `spatial_memory.expanded_window` (`RF-11`, `CL-07`):**
   - `width` y `height` almacenados en `config.json` y en `session_expanded_state` representan **siempre dimensiones lógicas base a `1.0x`** (`>= 480 × 320`).
   - Al concluir un redimensionado manual (`_resize_expanded_thread`), la dimensión física `(phys_w, phys_h)` se divide entre `dpi_scale * effective_scale` mediante `normalize_expanded_logical_size()` antes de guardar en `session_expanded_state` y en `config.json`.
   - Al arrastrar sin redimensionar (`_drag_expanded_thread`), solo se actualizan `(x, y)` preservando intactas las dimensiones lógicas base `(width, height)`.
   - Al colapsar (`collapse_to_dock`), si el tamaño físico actual coincide dentro de `±2 px` con `round(base * phys_scale)`, se conserva el valor base exacto para evitar deriva de redondeo.

### 3.2. Cableado en `src/backend/core.py` (Reducción neta bajo techo Ratchet)

1. **Extracción desde `core.py` (ahorro ~148 líneas):**
   - Reemplazar las implementaciones locales de `DOCK_BASE_*`, `get_dock_physical_geometry`, `get_dock_constant_canvas_physical_geometry`, `get_mini_physical_geometry`, `get_default_expanded_physical_geometry`, `get_dock_geometry` y `get_default_expanded_geometry` por wrappers delgados hacia `ui_scaling.py` (conservando firma pública por compatibilidad).
   - Delegar el cálculo de rectángulos en `update_dock_hit_region()` a `compute_dock_hit_rectangles()`.
   - Delegar el cálculo de esquinas y *snap* magnético en `_drag_mini_thread()` a `compute_mini_snap_position()`.
2. **Adiciones en `core.py` (~90 líneas):**
   - Estado global: `current_requested_ui_scale: float = 1.0`, `current_effective_dock_scale: float = 1.0`, `current_effective_expanded_scale: float = 1.0`, `_ui_scale_lock = threading.Lock()`.
   - `_apply_webview_zoom_factor(window, scale: float) -> bool`: invoca en el hilo UI de WinForms (`form.Invoke`) la obtención de `_get_webview2_controller(form.browser.webview)` y asigna `ctrl.ZoomFactor = float(scale)` con manejo silencioso.
   - `_sync_all_windows_ui_scale(push_to_ui: bool = True) -> Dict[str, Any]`:
     - Resuelve `effective_dock` sobre el monitor actual del Dock (`_get_dock_monitor_info()`).
     - Si `dock_window` existe: aplica `_apply_webview_zoom_factor(dock_window, effective_dock)`, re-aplica `set_dock_geometry_mode(...)` (lo cual actualiza `SetBounds`, `SetWindowPos`, `SetWindowRgn` o geometría Mini según `is_minimized`).
     - Si `expanded_window` existe: resuelve su monitor propio (`_get_expanded_monitor_info()`), calcula su `effective_expanded` y su rectángulo físico acotado a `rcWork`, aplica `SetBounds`/`SetWindowPos` y `_apply_webview_zoom_factor(expanded_window, effective_expanded)`.
     - Invoca `sync_onboarding_ui_scale(current_requested_ui_scale)` de `onboarding_window.py` si Onboarding está abierto.
     - Si `push_to_ui` y `dock_window`: ejecuta `window.setUiScaleState(payload)`.
   - Carga inicial en `main()`: lee `ui.scale` y `ui.spatial_memory` de `cfg`, normaliza y auto-repara `config.json` si `ui.scale` venía corrupto o ausente.
   - Hooks `on_dock_loaded` y `on_expanded_loaded`: aplican `ZoomFactor` inicial y empujan `window.setUiScaleState(state)` al Dock.
   - `AkaiApi`: expone `get_ui_scale_state()`, `set_ui_scale(scale)` y `reset_ui_scale()`.

### 3.3. System Tray (`src/backend/tray_manager.py`) y Onboarding (`src/backend/onboarding_window.py`)

- **`tray_manager.py`:**
  - `TrayManager.__init__` agrega `on_reset_ui_scale_cb: Optional[Callable[[], None]] = None`.
  - Nuevo método `_handle_reset_ui_scale` con debounce de `0.5s` vía `_can_trigger_action("reset_ui_scale")` (`CL-06`) que ejecuta `on_reset_ui_scale_cb` en hilo daemon sin bloquear `pystray`.
  - Nuevo ítem en `pystray.Menu`: `pystray.MenuItem("Restablecer escala (100%)", self._handle_reset_ui_scale)` entre `"Abrir consola"` y `"Reiniciar Akai"`, preservando intactos todos los ítems previos y el separador.
- **`onboarding_window.py`:**
  - `open_onboarding_window` consulta `ui.scale`, calcula `(x_phys, y_phys, w_phys, h_phys, effective_scale)` centrado dentro de `rcWork` del monitor objetivo con margen superior `>= 24 px`, crea la ventana en coordenadas lógicas OS correspondientes y en `_on_loaded` aplica `ZoomFactor = effective_scale` + `SetBounds` físico exacto en hilo UI.
  - Expone `sync_onboarding_ui_scale(requested_scale: float) -> bool` protegido por `_WINDOW_LOCK` para reescalar y recentrar en vivo si Onboarding está abierto (`RF-12`, `RF-13`).

### 3.4. Frontend Modular (`index.html`, `ui_scale.css`, `ui_scale.js`)

- **`index.html`:**
  - Incluye `<link rel="stylesheet" href="ui_scale.css">` y `<script src="ui_scale.js"></script>`.
  - Actualiza los 3 dots existentes a `Página N de 4`, agrega `<button class="settings-page-dot" data-page="3" aria-label="Página 4 de 4" ...>` y la 4.ª página `<div class="settings-slots-page" data-page="3" aria-hidden="true">` con `#ui-scale-control`:
    - `#btn-ui-scale-reset` (icono SVG limpio de escala/proporción, clic rápido a `100%`).
    - `#ui-scale-slider` (`<input type="range" min="50" max="175" step="25" value="100">`).
    - `#ui-scale-badge` (`100%` o `<n>% · máx`).
- **`ui_scale.css`:**
  - Usa variables existentes de `styles.css` (`--surface-elevated`, `--border-default`, `--text-platinum`, `--text-white`, `--accent-crimson`, `--accent-crimson-bright`, `--font-mono`).
  - Fila exacta de `26 px` (`height: 26px; min-height: 26px; max-height: 26px`), monocromática en reposo; rojo puro `#D60B0B`/`#E11D2E` únicamente en estado activo/arrastre (`.is-dragging`) o `:focus-visible`, cero halos difusos (`RNF-02`).
- **`ui_scale.js`:**
  - Flujo anti-salto (`RF-15`, `CL-05`):
    - `pointerdown`/`mousedown` activa `isDragging = true` + clase `.is-dragging`.
    - `input` durante `isDragging` solo actualiza `--scale-pct` y texto de preview en `#ui-scale-badge` (`<pct>%`).
    - `change` (o `pointerup` en `window` si cambió valor) finaliza arrastre y llama `set_ui_scale(pct / 100)`.
    - `input` con `isDragging === false` (teclado: flechas / Home / End) confirma de inmediato si el nivel cambió (guard contra doble disparo con `change`).
    - `pointercancel`, `blur`, `visibilitychange` o cierre de `#settings-module` abortan arrastre pendiente restaurando el último estado real (`CL-05`).
    - Rueda del ratón (`wheel`) sobre el slider detiene propagación (`stopPropagation`) y aplica pasos discretos debounced (`180 ms`) sin cambiar la página del paginador.

---

## 4. BLOQUE OBLIGATORIO (1): Contrato Exacto de Entrada / Salida de Datos

### 4.1. Persistencia en `config.json` y `blueprints/config.blueprint.json`

```json
{
  "ui": {
    "scale": 1.0,
    "spatial_memory": {
      "expanded_window": {
        "x": null,
        "y": null,
        "width": 860,
        "height": 520,
        "monitor": null,
        "has_custom_geometry": false
      },
      "mini_widget": {
        "x": null,
        "y": null,
        "monitor": null,
        "has_custom_position": false
      }
    }
  }
}
```
- `ui.scale`: `float` estricto en `{0.50, 0.75, 1.0, 1.25, 1.50, 1.75}`. Almacena siempre la **escala deseada por el usuario**, nunca la acotada por `rcWork`.
- `ui.spatial_memory.expanded_window.width` / `.height`: `int` en píxeles lógicos base `1.0x` (`>= 480` y `>= 320`), por defecto `860` y `520`.

### 4.2. API Pública de `src/backend/ui_scaling.py`

| Función | Entrada Exacta | Salida Exacta |
| :--- | :--- | :--- |
| `sanitize_ui_scale(raw_value: Any) -> float` | Cualquier valor (`float`, `int`, `str`, `None`, `NaN`, `inf`) | `float` ∈ `ALLOWED_UI_SCALES` (valores `> 1.75` o `< 0.50` hacen *snap* a extremo; inválidos/no finitos -> `1.0`; el contrato oficial usa factor decimal `0.50..1.75`, acotando `> 1.75 -> 1.75` y `< 0.50 -> 0.50`) |
| `load_requested_ui_scale(repo_root: Optional[str] = None) -> Tuple[float, bool]` | `repo_root` | `(scale_sanitized, was_dirty_or_missing)` |
| `save_requested_ui_scale(scale: Any, repo_root: Optional[str] = None) -> Tuple[float, bool]` | `scale`, `repo_root` | `(scale_sanitized, persisted_ok)` |
| `load_spatial_memory(repo_root: Optional[str] = None) -> Dict[str, Any]` | `repo_root` | Dict sanitizado con claves `expanded_window` (`width >= 480`, `height >= 320` base `1.0x`) y `mini_widget` |
| `save_expanded_spatial_memory(state: Dict[str, Any], repo_root: Optional[str] = None) -> bool` | Estado con `x, y, width, height, monitor, has_custom_geometry` | `bool` (escritura atómica) |
| `save_mini_spatial_memory(state: Dict[str, Any], repo_root: Optional[str] = None) -> bool` | Estado con `x, y, monitor, has_custom_position` | `bool` (escritura atómica) |
| `resolve_effective_scale(requested_scale: float, base_w: int, base_h: int, work_rect: Tuple[int,int,int,int], dpi_scale: float = 1.0, extra_w: int = 0, extra_h: int = 0, top_margin_logical: int = 24) -> ScaleResolution` | Parámetros geométricos | Dataclass/TypedDict `{requested_scale, effective_scale, is_clamped, max_allowed_scale, top_margin_phys}` |
| `compute_dock_geometry(work_rect, dpi_scale, requested_scale, has_left_module: bool, settings_open: bool, constant_canvas: bool = True) -> DockGeometryResult` | Geometría de monitor + estado | `{x_phys, y_phys, w_phys, h_phys, effective_scale, is_clamped, max_allowed_scale}` |
| `compute_dock_hit_rectangles(w_phys: int, h_phys: int, physical_scale: float, has_left_module: bool, settings_open: bool) -> List[Tuple[int,int,int,int]]` | Dimensiones físicas + escala combinada | Lista ordenada `[br_rect, ...]` de tuplas `(left, top, right, bottom)` dentro de `[0..w_phys, 0..h_phys]` |
| `compute_mini_geometry(work_rect, monitor_rect, is_primary: bool, dpi_scale: float, requested_scale: float, mini_state: Dict[str, Any]) -> WindowGeometryResult` | Monitor + estado Mini | `{x_phys, y_phys, w_phys, h_phys, effective_scale, is_clamped}` |
| `compute_mini_snap_position(raw_x: int, raw_y: int, cursor_x: int, cursor_y: int, work_rect, physical_scale: float, active_snap_corner, snap_anchor_x, snap_anchor_y, suppressed_corner) -> MiniSnapResult` | Coordenadas físicas + estado histéresis | `{new_x, new_y, active_snap_corner, snap_anchor_x, snap_anchor_y, suppressed_corner}` |
| `compute_expanded_geometry(work_rect, dpi_scale: float, requested_scale: float, expanded_state: Dict[str, Any], dock_work_right: Optional[int] = None) -> WindowGeometryResult` | Monitor propio de Expandida + base lógica | `{x_phys, y_phys, w_phys, h_phys, effective_scale, is_clamped, clamped_to_work}` |
| `normalize_expanded_logical_size(phys_w: int, phys_h: int, dpi_scale: float, effective_scale: float) -> Tuple[int, int]` | Tamaño físico post-resize + escalas | `(base_w >= 480, base_h >= 320)` en unidades lógicas `1.0x` |
| `compute_onboarding_geometry(work_rect, dpi_scale: float, requested_scale: float) -> WindowGeometryResult` | Monitor objetivo + escala deseada | `{x_phys, y_phys, w_phys, h_phys, effective_scale, is_clamped}` centrado en `work_rect` |
| `build_ui_scale_payload(resolution: ScaleResolution, persisted: Optional[bool] = None) -> Dict[str, Any]` | `ScaleResolution` | Payload exacto IPC |

### 4.3. Contrato IPC (`pywebview.api`) y Eventos UI

1. `window.pywebview.api.get_ui_scale_state() -> dict`
2. `window.pywebview.api.set_ui_scale(scale: float) -> dict`
3. `window.pywebview.api.reset_ui_scale() -> dict`

**Payload estándar de salida (los 3 métodos):**
```json
{
  "ok": true,
  "requested_scale": 1.5,
  "effective_scale": 1.25,
  "is_clamped": true,
  "max_allowed_scale": 1.25,
  "allowed_scales": [0.5, 0.75, 1.0, 1.25, 1.5, 1.75]
}
```
*(En `set_ui_scale` y `reset_ui_scale` se incluye además `"persisted": true|false`.)*

**Notificación Backend -> Frontend (Dock):**
```javascript
if (typeof window.setUiScaleState === 'function') window.setUiScaleState(payload);
```

---

## 5. BLOQUE OBLIGATORIO (2): Modos de Fallo y Fallbacks Cubiertos

| Modo de Fallo | Comportamiento Esperado y Fallback Silencioso |
| :--- | :--- |
| **Fallo de `GetMonitorInfoW` / `MonitorFromPoint` / `SystemParametersInfoW`** | `get_monitor_geometry` y `get_work_area` capturan la excepción y retornan fallback a área segura del sistema o `(0, 0, 1920, 1080)`; se registra en `logs/akai.log` vía `log_akai_message` sin diálogos del SO (`RNF-04`). |
| **`_coreWebView2Controller` es `None` o `ZoomFactor` lanza excepción COM/Reflection** | `_apply_webview_zoom_factor` captura la excepción en hilo UI, registra `WARNING` silencioso en `logs/akai.log` y continúa aplicando `SetBounds`/`SetWindowRgn` sin crashear; en la siguiente transición (`deploy_akai_idle`, `_show_expanded_window`, `commit_restore_geometry`) reintenta sincronizar `ZoomFactor`. |
| **Ventana secundaria cerrada, oculta o destruida durante sincronización en vivo** | Si `expanded_window` está oculta o `_onboarding_window` es `None`/destruida durante `set_ui_scale` o `reset_ui_scale`, el sistema omite la ventana cerrada de forma silenciosa (`try/except`) y aplica la escala nueva cuando vuelva a mostrarse (`_show_expanded_window` / `open_onboarding_window`). |
| **`ui.scale` corrupto, nulo, booleano, string no numérico, `NaN` o `±inf` en `config.json` o IPC** | `sanitize_ui_scale()` rechaza tipos inválidos/no finitos devolviendo `1.0`; valores numéricos finitos fuera de conjunto hacen *snap* al más cercano en `[0.50, 1.75]`. Al arranque, si el valor en disco estaba corrupto o ausente, se auto-repara atómicamente en `config.json`. |
| **Monitor ultra-pequeño donde ni `0.75` cabe con margen superior `>= 24 px`** | El bucle descendente termina en `0.50` como suelo mínimo garantizado (sin bucle infinito), posiciona la ventana acotada dentro de `rcWork`, marca `is_clamped = True` y mantiene intacto `ui.scale` en `config.json` (`CL-02`, `RF-08`). |
| **Arrastre interrumpido (`CL-05`)** | Si el usuario empieza a arrastrar `#ui-scale-slider` y suelta fuera de la ventana, pierde foco (`blur`) o cierra `#settings-module` (`Escape`/clic en `⚙`), `ui_scale.js` cancela `isDragging` y revierte slider + badge al último estado confirmado por backend. |
| **Clics rápidos repetidos en Tray `"Restablecer escala (100%)"` (`CL-06`)** | `TrayManager._can_trigger_action("reset_ui_scale")` aplica cooldown de `0.5s` bajo `_wake_lock` y despacha en hilo daemon con `_ui_scale_lock` en backend; operación idempotente que no bloquea el loop Win32 de `pystray` ni emite errores si las ventanas están en `STANDBY`. |
| **Deformación acumulativa en `spatial_memory.expanded_window` (`CL-07`)** | Todas las dimensiones persistidas en `config.json` son base lógica `1.0x`. Si el usuario solo arrastra (`_drag_expanded_thread`), `width`/`height` no se recalcularán desde píxeles físicos; si redimensiona (`_resize_expanded_thread`), se dividen entre `dpi_scale * effective_scale` antes de guardar. |

---

## 6. BLOQUE OBLIGATORIO (3): Pruebas Deterministas Reproducibles

### 6.1. Suite Unitaria Estándar (`tests/test_ui_scaling.py` con `unittest`)
Cubre `100%` de la lógica pura en `src/backend/ui_scaling.py` sin mocks ciegos ni dependencias externas:
1. **Validación y *snap* (`RF-01`, `RF-02`, `CL-01`):** los 6 niveles exactos (con suelo `0.50`), *snap* de valores intermedios (`1.37 -> 1.25`, `1.38 -> 1.50`, `0.1 -> 0.50`, `0.25 -> 0.50`, `3.0 -> 1.75`), rechazo seguro de `None`, `True/False`, `"abc"`, `float("nan")`, `float("inf")`, `float("-inf")` -> `1.0`.
2. **Persistencia atómica (`RF-03`, `RF-08`):** directorio temporal `tempfile.TemporaryDirectory()`, escritura/lectura de `ui.scale` sin perder claves hermanas, reparación de `config.json` corrupto/faltante y verificación de que `resolve_effective_scale` acotado no modifica `ui.scale` en disco.
3. **Auto-ajuste `rcWork` y margen `>= 24 px` (`RF-06`, `RF-07`, `CL-02`):**
   - Monitor `1366×768` @ `125%` DPI con `requested=1.0` -> desciende a `0.75` con `top_gap >= ceil(24 * 1.25)` e `is_clamped=True`.
   - Monitor `1920×1080` @ `150%` DPI con `requested=1.75` -> acota a `1.0` con `is_clamped=True`.
   - Monitor `2560×1440` @ `125%` DPI con `requested=1.75` -> admite `1.75` sin clamp (`is_clamped=False`).
   - Transición multi-monitor simulada (`1366×768` -> `2560×1440`): recupera automáticamente `1.75` porque `requested_scale` seguía intacto.
   - Monitor ultra-pequeño (`640×480` @ `150%` DPI): converge limpiamente a `0.50` sin excepción.
4. **Regiones `SetWindowRgn` (`RF-05`, `CL-03`):** verifica en todos los 7 niveles × DPIs `(1.0, 1.25, 1.5)` con combinaciones `(has_left, settings_open)` que todos los rectángulos caen dentro de `[0, w_phys] × [0, h_phys]`, tienen área positiva, cubren el margen necesario sin recortes y mantienen el cuadrante superior izquierdo libre cuando `has_left=False`.
5. **Geometría de Mini-Widget, *Snap* Magnético, Ventana Expandida y Onboarding (`RF-09`–`RF-12`, `CL-04`, `CL-07`):**
   - *Snap* magnético a las 4 esquinas escalado proporcionalmente en `0.50x`, `1.0x`, `1.75x`.
   - Ventana Expandida en monitor secundario pequeño: acota sin desbordar y sin alterar `base_w/base_h`.
   - Ciclo `normalize_expanded_logical_size` ida y vuelta (`1.0x -> 1.5x -> 0.75x -> 1.0x`) con `0` deformación acumulativa (`860×520` se mantiene exacto).
   - Onboarding `760×620` centrado dentro de `rcWork` respetando margen superior `>= 24 px`.
6. **Blueprint (`RF-03`):** valida que `blueprints/config.blueprint.json` declara `ui.scale == 1.0`.

### 6.2. Validación Real en PyWebView y QA Baseline
1. Ejecución obligatoria de `./.venv/Scripts/python.exe tools/qa_baseline.py --all` (incluye compilación, privacidad, higiene Git, presupuesto de gobernanza, modularidad `--check-modularity` con techo `core.py <= 5020` y `ui_scaling.py <= 850`, y suite `unittest`).
2. Pruebas interactivas reales en PyWebView lanzando Akai (`./.venv/Scripts/python.exe src/backend/core.py --wake`) verificando visualmente Dock, Previsualizador, Página 4 de `#settings-module` (arrastre anti-salto, teclado, reset icono), Mini-Widget (*snap* magnético), Ventana Expandida / Consola / KaTeX, Onboarding y System Tray `"Restablecer escala (100%)"`.
