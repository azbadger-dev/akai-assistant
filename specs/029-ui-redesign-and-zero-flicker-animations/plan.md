# Plan de Arquitectura — Spec 029: Rediseño Estético Integral (*Flat Matte Dark Surface Elevation*), Orbe Rojo Puro y Animaciones GPU Cero-Parpadeo

Este plan traduce los requisitos funcionales (`RF-1` a `RF-6`) y no funcionales (`RNF-1` a `RNF-5`) de [spec.md](spec.md) en un diseño técnico verificable para Akai OS Assistant (`Python asyncio + PyWebView HTML/CSS/JS`), manteniendo **0 dependencias nuevas** (*Zero-Bloatware*).

---

## 1. Resumen de Arquitectura y Principios Rectores

1. **Cohesión Visual Transversal (*Flat Matte Dark Surface Elevation*):** Un único sistema de tokens CSS compartidos entre `src/frontend/styles.css` (Dock, Previsualizador, `⚙`, Mini-Widget) y `src/frontend/expanded.css` (Ventana Expandida: Contenido, Consola, Tokens). Se erradican por completo los tintes borgoña/vino (`rgba(24, 10, 16, ...)`, `#020102`) y los tonos salmón/rosados (`#FFAAAA`, `#FF6666`, `#FF7777`, `#FF8888`, `rgb(255,210,210)`, etc.), con la **única excepción aprobada** de `#FF7A8A` en severidad media (`warning`) de la pestaña **Tokens**.
2. **Regla del Rojo Puro:** En reposo (`WAITING` / `STANDBY`), la UI es estrictamente monocromática (grafito mate, grises neutros, blanco y platino). El rojo puro (`#D60B0B`, `#E11D2E`, `#9E0808`) se reserva exclusivamente para estados activos (`LISTENING`, `THINKING`, `SPEAKING`, `DEEP_FOCUS`, `FALLBACK`) y controles/estados activos interactivos.
3. **Arquitectura Cero-Parpadeo (*Zero-Resize Constant-Canvas* + Cambio Geométrico Atómico Invisible):**
   - **Causa raíz resuelta en `src/backend/core.py`:** Se elimina la cadena secuencial en `set_dock_geometry_mode()` (`form.Location` → `form.Size` → `form.browser.Size` → `SetWindowPos` → `configure_window_transparency()`) durante toggles de `#preview-module` y `#settings-module`.
   - En modo Dock normal (`not is_minimized`), `dock_window` conserva un **lienzo lógico constante de `514 × 580 px`** (acotado contra `rcWork.top`), evitando que WebView2 reasigne su *swap-chain* DXGI y manteniendo `#visualizer-module` y `#status-module` inmóviles a **0.0 px** de desplazamiento. El *click-through* de cuadrantes vacíos se gestiona mediante unión de rectángulos Win32 (`SetWindowRgn` + `CreateRectRgn` / `CombineRgn`).
   - La transición Dock ↔ Mini-Widget (`88×88 px`) ejecuta una **coreografía estricta en 2 tiempos** protegida por un *epoch* anti-race (`_transition_epoch`) para cancelar limpiamente transiciones interrumpidas (CL-2).
4. **Aceleración Exclusiva en GPU (`60–165 Hz`):** Todas las animaciones de interfaz operan únicamente sobre `transform` (`translate3d`, `scale`) y `opacity`, con ritmo pausado/cinemático (`~320–380 ms`) y física *spring* táctil sutil, respetando `prefers-reduced-motion: reduce`.

---

## 2. Sistema de Diseño Unificado (*Flat Matte Dark Surface Elevation*)

### 2.1. Tabla Oficial de Tokens CSS (`styles.css` y `expanded.css`)

Ambas hojas de estilo definirán exactamente el mismo bloque `:root` base:

| Token CSS | Valor Oficial | Rol Semántico |
| :--- | :--- | :--- |
| `--surface-base` | `rgba(18, 18, 21, 0.88)` | Superficie mate primaria de paneles (`#visualizer-module`, `#status-module`, `#preview-module`, `#settings-module`, `#expanded-window`) |
| `--surface-elevated` | `rgba(27, 27, 32, 0.90)` | Controles elevados, botones de acción, tarjetas `.card`, grupos segmentados |
| `--surface-recessed` | `rgba(12, 12, 14, 0.92)` | Ranuras hundidas, bloques `.code-block`, `#settings-status-slot`, `.tokens-stage`, pista de slider |
| `--surface-hover` | `rgba(38, 38, 45, 0.92)` | Hover neutro sobre superficies elevadas en reposo |
| `--surface-deep-focus` | `rgba(11, 11, 13, 0.94)` | Superficie obsidiana mate neutra en modo Deep Focus (`Neon High`) |
| `--border-subtle` | `rgba(255, 255, 255, 0.08)` | Divisores internos, `.settings-divider`, bordes de tarjetas hundidas |
| `--border-default` | `rgba(255, 255, 255, 0.12)` | Borde *hairline* estándar `1px` de contenedores y controles |
| `--border-hover` | `rgba(255, 255, 255, 0.24)` | Borde *hairline* en hover neutro o foco suave |
| `--surface-specular` | `inset 0 1px 0 rgba(255, 255, 255, 0.06)` | Reflejo superior sutil de elevación mate (cero halo cromático) |
| `--shadow-matte` | `0 8px 24px rgba(0, 0, 0, 0.48)` | Sombra neutra limpia sin tinte rojo ni borgoña |
| `--text-white` | `#FFFFFF` | Títulos, porcentajes óptimos, estados activos resaltados |
| `--text-platinum` | `#E5E4E2` | Cuerpo de texto, iconografía base, etiquetas primarias |
| `--text-secondary` | `rgba(229, 228, 226, 0.72)` | Metadatos y subtítulos |
| `--text-muted` | `rgba(229, 228, 226, 0.56)` | Etiquetas secundarias, placeholders, texto en reposo |
| `--accent-crimson` | `#D60B0B` | Rojo puro primario (estados activos, relleno slider, `NEON`, fallback) |
| `--accent-crimson-bright` | `#E11D2E` | Rojo puro brillante (hover activo, texto/indicador de estado activo, `LISTENING`/`THINKING`) |
| `--accent-crimson-deep` | `#9E0808` | Rojo puro profundo (degradado badge `.card-index`, estado crítico profundo) |
| `--accent-crimson-tint` | `rgba(214, 11, 11, 0.16)` | Relleno translúcido para estados/controles activos (`is-active`, `is-playing`, `is-holding`) |
| `--accent-crimson-border` | `rgba(214, 11, 11, 0.55)` | Borde activo en rojo puro |
| `--token-warning-pink` | `#FF7A8A` | **Excepción única:** severidad media en pestaña **Tokens** (`expanded.css`) |
| `--ease-spring` | `cubic-bezier(0.22, 1.12, 0.36, 1)` | Curva *spring* táctil sutil para entradas/despliegues mayores |
| `--ease-cinematic` | `cubic-bezier(0.16, 1, 0.3, 1)` | Curva cinemática suave para salidas y micro-interacciones |
| `--duration-major` | `350ms` | Duración estándar de las transiciones mayores (`320–380 ms`) |
| `--duration-exit` | `300ms` | Duración de cierre/ocultación coordinada |
| `--duration-micro` | `160ms` | Duración de micro-interacciones (`140–200 ms`) |

### 2.2. Reglas de Purgado Cromático y Contraste

- **En reposo (`WAITING` / `STANDBY`):**
  - Los botones (`.btn-dock-action`, `.btn-expand`, `.control-btn`, `.drag-handle`, `.mini-drag-handle`, `.settings-action-btn`, `.settings-slot-btn`, `.toolbar-btn`, `.segmented-group`) usan `--surface-elevated` y `--border-default`.
  - Hover en reposo sobre controles neutros (`Logs`, `Config`, `Consola en vivo`, `Copiar`, `Expandir`, `Colapsar`, `Minimizar`): transiciona a `--surface-hover` + `--border-hover` + `#FFFFFF`.
  - Botones de acción destructiva o estado activo explícito (`#btn-close-dock:hover`, `#btn-console-restart:hover/.is-confirming`, `#btn-settings-dock.is-active`, `#voice-volume-slider` track activo, `.auto-pause-switch.is-active`, `.settings-replay-btn.is-playing`, `.settings-auto-pause-row.is-holding`, `.segmented-btn.is-active`): aplican `--accent-crimson-tint` / `--accent-crimson` / `--accent-crimson-border`.
- **Reemplazo de tintes salmón/rosados eliminados:**
  - `styles.css`: `#preview-content code` (`#FFAAAA` → `#FFFFFF` sobre fondo `rgba(255, 255, 255, 0.08)` + `--border-subtle`); `#preview-content .card-index` (`#FF6666` → `#E5E4E2` en reposo o `#E11D2E`); `.settings-status-dot` (`dot-listening` `#FF3B3B` → `#E11D2E`, `dot-thinking` `#FF7B7B` → `#D60B0B`, `dot-mic-paused` `#FF7A8A` → `#D60B0B`); `#settings-profile-label` en Deep Focus (`#FF8888` → `#E11D2E`); `.settings-page-dot:hover` (`rgba(255, 122, 138, 0.72)` → `rgba(255, 255, 255, 0.55)`); `.settings-auto-pause-row.is-holding` y `.auto-pause-switch.is-paused` (`#FF7A8A` → `#E11D2E` / `#FFFFFF`); `.settings-volume-mute-btn.is-muted` y `#voice-volume-percent` (`#FF7A8A` → `#E11D2E`); `.settings-replay-btn.is-playing .icon-replay-stop` (`#FF8A96` → `#E11D2E`); `#status-title.status-listening` / `.status-thinking` (`#FF5555`/`#FF7777` → `#E11D2E` / `#D60B0B`).
  - `expanded.css`: `.inline-code` (`#FFAAAA` → `#FFFFFF` + `--border-subtle`); `.akai-link` (`#FF5555` → `#FFFFFF` con subrayado `--accent-crimson`); `.console-entry.level-error` y `.console-badge` (`#FF6B6B`/`#FF8A8A` → `#E11D2E` sobre `--accent-crimson-tint` + `--accent-crimson-border`); `#btn-console-jump-bottom` (`rgba(20, 8, 12, 0.92)` → `--surface-elevated` + `--border-hover`, hover `--accent-crimson`); `.tokens-loading-dot` (`#FF7A8A` → `#FFFFFF`); `.tokens-error-text` (`#FFD6DC` → `#FFFFFF`); `.tokens-bay.severity-critical .tokens-pct-value` y `.tokens-countdown` (`#FF7A8A` → `#E11D2E`). Se conserva `#FF7A8A` **únicamente** en `.tokens-status-pill[data-severity="warning"]`, `.tokens-bay.severity-warning`, `.tokens-bay.severity-warning .tokens-ring-arc` y `.tokens-bay.severity-warning .tokens-countdown`.

### 2.3. Rediseño del Modo Deep Focus (`.dock-deep-focus`, `Neon High`)

Se elimina por completo `background: #020102`, `0 0 24px rgba(220, 15, 15, 0.28)` y los bordes gruesos rojos:

1. **Superficie y Borde Perimetral:**
   - Todos los paneles (`.flat-matte` / `.smoked-glass` en `#dock-container.dock-deep-focus`, `#dock-container.mini-mode.dock-deep-focus #visualizer-module`, y `#expanded-window.dock-deep-focus`) cambian a:
     - `background: var(--surface-deep-focus);` (`rgba(11, 11, 13, 0.94)`)
     - `border: 1px solid rgba(255, 255, 255, 0.14);` (*hairline* neutro limpio)
     - `box-shadow: var(--surface-specular), var(--shadow-matte);` (sin resplandor exterior rojo).
2. **Riel Superior Fino en Rojo Puro (`2px`):**
   - Cada panel contenedor con `overflow: hidden` (`#visualizer-module`, `#status-module`, `#preview-module`, `#settings-module`, `#expanded-window`) define un pseudo-elemento `::before` posicionado arriba (`position: absolute; top: 0; left: 0; right: 0; height: 2px; pointer-events: none; z-index: 45; opacity: 0; transition: opacity 320ms var(--ease-cinematic);`) con `background: linear-gradient(90deg, var(--accent-crimson) 0%, var(--accent-crimson-bright) 50%, var(--accent-crimson) 100%);`.
   - Cuando `.dock-deep-focus` está activo, `::before { opacity: 1; }`, recortado limpiamente por las esquinas redondeadas (`overflow: hidden`) del contenedor.
3. **Píldora Discreta `NEON`:**
   - En `src/frontend/index.html` dentro de `#status-module` (cabecera `.status-header-row`): `<span id="status-neon-pill" class="neon-pill" aria-hidden="true">NEON</span>`.
   - En `src/frontend/expanded.html` dentro de `.top-bar-controls` (junto al conmutador de modo): `<span id="expanded-neon-pill" class="neon-pill" aria-hidden="true">NEON</span>`.
   - Estilo `.neon-pill`: `display: none` en estado base; `display: inline-flex` cuando `.dock-deep-focus` está activo; altura `15px`, `padding: 0 5px`, `border-radius: 4px`, `font-family: var(--font-mono)`, `font-size: 0.56rem`, `font-weight: 700`, `letter-spacing: 0.8px`, `color: #FFFFFF`, `background: var(--accent-crimson-tint)`, `border: 1px solid var(--accent-crimson-border)`.

---

## 3. Recálculo Geométrico Exacto (`+17 px`) y Soporte 3 Líneas

### 3.1. Tabla de Dimensiones Lógicas

| Elemento / Constante | Antes (Spec 028) | Nuevo (Spec 029) | Delta |
| :--- | :--- | :--- | :--- |
| `#status-module` | `210 × 85 px` | `210 × 102 px` | `+17 px` |
| `#visualizer-module` | `210 × 210 px` | `210 × 210 px` | `0 px` |
| `#settings-module` | `210 × 212 px` | `210 × 212 px` | `0 px` |
| `#preview-module` | `260 × 307 px` | `260 × 324 px` | `+17 px` |
| `#right-column` (base) | `210 × 307 px` | `210 × 324 px` | `+17 px` |
| `#right-column` (`settings-open`) | `210 × 531 px` | `210 × 548 px` | `+17 px` |
| `DOCK_BASE_HEIGHT` (`core.py`) | `339 px` | `356 px` | `+17 px` |
| `DOCK_SETTINGS_EXTRA_HEIGHT` | `224 px` | `224 px` | `0 px` |
| Altura lógica máx. Dock (`core.py`) | `563 px` | `580 px` | `+17 px` |
| Ancho lógico Dock (`SPLIT` / `RIGHT`) | `514 / 242 px` | `514 / 242 px` | `0 px` |

### 3.2. Layout Interno de `#status-module` (`210 × 102 px`)

- Contenedor `#status-module`: `padding: 10px 14px; display: flex; flex-direction: column; justify-content: flex-start; gap: 5px; overflow: hidden;`
- Cabecera `.status-header-row`: `height: 15px; display: flex; align-items: center; justify-content: space-between; gap: 6px; flex-shrink: 0;` con `#status-title` (flex `1`, `min-width: 0`, `text-overflow: ellipsis`) y `#status-neon-pill`.
- Área textual `#status-orb-text`:
  - `font-size: 0.79rem; line-height: 1.32; color: var(--text-white);`
  - `display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; text-overflow: ellipsis; word-break: break-word; overflow-wrap: anywhere;`
  - Presupuesto vertical: `20px` padding + `15px` cabecera + `5px` gap + `3 × 16.7px (~50.1px)` = `90.1px <= 102px` (`~11.9px` de holgura para descendentes).
- En `src/frontend/app.js`:
  - Se introduce el helper `updateStatusOrbText(text, animate = true)` usado por `setTimeoutFeedback()`, `playAkaiVoice()`, `setListening()`, etc.
  - `truncateOrbText(text)` se amplía de `60` a `110` caracteres para permitir llenar 3 líneas completas sin cortar prematuramente la línea 1, delegando el recorte visual final a `-webkit-line-clamp: 3`.
  - Cuando `text` cambia respecto al valor anterior y `animate` es `true`, se reinicia la clase `.is-text-updating` sobre `#status-orb-text` para reproducir la transición vertical ascendente (`statusTextReveal`, `180ms`).

---

## 4. Arquitectura Cero-Parpadeo y Coreografía GPU en `core.py` + `app.js` + `expanded.js`

### 4.1. Diagnóstico de Causa Raíz en `src/backend/core.py`

En `src/backend/core.py` (líneas `510–605`), `set_dock_geometry_mode()` y `set_window_visible()` ejecutan secuencialmente mutaciones de WinForms (`form.Location`, `form.Size`, `form.browser.Size`) seguidas de `SetWindowPos` y una re-invocación completa de `configure_window_transparency(dock_window)` (`DwmSetWindowAttribute(38)`, `DwmSetWindowAttribute(33)`, `DwmExtendFrameIntoClientArea(-1,-1,-1,-1)`). Cada cambio de tamaño fuerza al controlador WebView2 a reconstruir su *swap-chain* DXGI mientras DWM recompone la ventana, provocando parpadeos y saltos de `#visualizer-module` hacia la barra de tareas.

### 4.2. Estrategia Principal: Lienzo Constante (*Zero-Resize Constant-Canvas*) + `SetWindowRgn`

1. **Inicialización única de DWM (`_dwm_initialized_hwnds`):**
   - `configure_window_transparency(window)` registra el `hwnd` en un `set` `_dwm_initialized_hwnds` (con parámetro opcional `force: bool = False`) para aplicar `BackColor`, `DefaultBackgroundColor = Color.FromArgb(0,0,0,0)`, `DWMSBT_NONE`, `DWMWCP_DONOTROUND` y `DwmExtendFrameIntoClientArea(-1,-1,-1,-1)` **una sola vez** al crear/mostrar por primera vez la ventana, nunca en toggles de UI ni al cambiar de tamaño.
2. **Lienzo constante `514 × 580 px` en modo Dock (`not is_minimized`):**
   - Cuando el Dock no está minimizado, `dock_window` se mantiene en tamaño lógico constante `514 × 580` (`w_phys = int(514 * scale)`, `h_phys = min(int(580 * scale), available_h_phys)`), posicionado en `(right - w_phys - margin_phys, bottom_anchor - h_phys)`.
   - Al abrir o cerrar `#preview-module` o `#settings-module`, **NO se cambia el tamaño de `Form` ni de `WebView2`**.
3. **Layout CSS independiente de reflujo en `index.html` / `styles.css`:**
   - `#dock-container` ocupa `width: 100vw; height: 100vh; padding: 16px; display: flex; align-items: flex-end; justify-content: flex-end; gap: 12px; position: relative;`.
   - `#right-column` tiene altura fija `548px` (`position: relative; display: flex; flex-direction: column; justify-content: flex-end; gap: 12px; z-index: 2;`).
   - `#settings-module` se posiciona con `position: absolute; top: 0; left: 0; width: 210px; height: 212px; z-index: 1;` (exactamente `12px` por encima de `#visualizer-module`), permaneciendo montado con `visibility: hidden; pointer-events: none; opacity: 0` cuando está cerrado.
   - `#preview-module` permanece montado en la izquierda con `z-index: 1` y `visibility: hidden; pointer-events: none; opacity: 0` cuando no está activo.
   - **Resultado matemático:** Al abrir/cerrar `⚙` o `#preview-module`, `#visualizer-module` y `#status-module` sufren **0 reflujo** y **0 px de desplazamiento**.
4. **Click-Through de Cuadrantes Inactivos vía `SetWindowRgn` (Win32 `gdi32` + `user32`):**
   - Nueva función `update_dock_hit_region(has_left_module: bool, settings_open: bool)` en `core.py`:
     - Si `is_minimized`: limpia región (`SetWindowRgn(hwnd, 0, True)`), porque la ventana mide exactamente `120 × 120 px`.
     - En modo Dock (`514 × 580 px` lógicos): calcula rectángulos físicos relativos a `(0, 0)` del `hwnd` incluyendo el margen visual de `16px` (`pad_phys = int(16 * scale)`):
       - **Rectángulo Base Columna Derecha (`BR`):** `[split_w - right_col_w - 2*pad, canvas_h - base_h, split_w, canvas_h]` (cubre `#visualizer-module` + `#status-module` + margen perimetral).
       - **Rectángulo `⚙` (`TR`):** si `settings_open`, `[split_w - right_col_w - 2*pad, 0, split_w, canvas_h - base_h + gap_phys]` (unido con `RGN_OR`).
       - **Rectángulo `#preview-module` (`BL`):** si `has_left_module`, `[0, canvas_h - base_h, left_w + 2*pad, canvas_h]` (unido con `RGN_OR`).
     - Aplica `ctypes.windll.user32.SetWindowRgn(hwnd, h_rgn_combined, True)`. Si `CombineRgn`/`SetWindowRgn` falla, registra en `logs/akai.log` y libera los objetos GDI (`DeleteObject`) sin bloquear la UI.
   - **Sincronización estricta de región vs. animación:**
     - **Apertura (`#preview-module` o `⚙`):** `update_dock_hit_region` expande la región **ANTES** de añadir la clase CSS de apertura (`has-preview` / `settings-open`).
     - **Cierre:** se añade la clase de salida (`preview-closing` / `settings-closing`) durante `~320 ms`, y únicamente al terminar (si un `_rgn_contract_epoch` no fue invalidado por una reapertura rápida) se oculta visibilidad y se contrae `SetWindowRgn`.

### 4.3. Plan de Contingencia Explícito (si el Spike Empírico detecta artefactos DWM con `SetWindowRgn` en Win11)

Si la **Tarea 1 (Spike Empírico)** demuestra que `SetWindowRgn` produce bordes negros, recorte alfa defectuoso o parpadeo al combinarse con `DwmExtendFrameIntoClientArea(-1,-1,-1,-1)` en WebView2 sobre Windows 11:

1. **Activación del Plan B (Redimensionamiento Atómico Único sin Re-aplicar DWM):**
   - Se mantiene el descarte definitivo de re-invocar `configure_window_transparency()` en toggles (`_dwm_initialized_hwnds`).
   - Se mantiene `DOCK_BASE_HEIGHT = 356` (`580` con `⚙`).
   - En lugar de lienzo constante `514 × 580`, `set_dock_geometry_mode()` ejecuta una **única llamada atómica** `form.SetBounds(x_phys, y_phys, w_phys, h_phys)` (en hilo UI WinForms, actualizando `form.browser.Size` en el mismo bloque `SuspendLayout`/`ResumeLayout`) o un único `SetWindowPos` sin tocar atributos DWM.
   - Para evitar salto hacia la barra de tareas al abrir `⚙` o `#preview-module`, el cambio de bounds ocurre con anclaje explícito al borde inferior derecho (`bottom_anchor`) y la animación CSS ejecuta el *fade/slide* dentro del nuevo marco ya expandido (para abrir) o antes de contraer el marco (para cerrar).

### 4.4. Coreografía de las 6 Transiciones GPU + Control Anti-Race (CL-2)

Todas las transiciones usan un gestor de estado con token incremental (`_transition_epoch` en Python y `transitionEpoch` en JS) y `requestAnimationFrame` doble tras mutaciones geométricas invisibles:

1. **Transición 1 — Wake / Standby (`~350 ms`):**
   - `dockEmerge`: `0% { opacity: 0; transform: translate3d(0, 26px, 0) scale(0.94); }` → `100% { opacity: 1; transform: translate3d(0, 0, 0) scale(1); }` (`350ms var(--ease-spring)`).
   - `dockCollapse`: `0% { opacity: 1; transform: translate3d(0, 0, 0) scale(1); }` → `100% { opacity: 0; transform: translate3d(0, 22px, 0) scale(0.95); }` (`320ms var(--ease-cinematic)`). Al finalizar (o tras watchdog `380ms`), llama a `standby_completed()`.
2. **Transición 2 — `#preview-module` Izquierdo (`~340 ms`):**
   - Apertura: `SetWindowRgn` expande `BL` → `setSplitView` quita `preview-closing`, activa `has-preview` → `@keyframes previewSlideIn`: `translate3d(32px, 0, 0) scale(0.96); opacity: 0` → `translate3d(0, 0, 0) scale(1); opacity: 1` (`340ms var(--ease-spring)`). Como `#right-column` tiene `z-index: 2` y `#preview-module` `z-index: 1`, emerge desde detrás de la columna derecha con `0 px` de movimiento en `#visualizer-module`.
   - Cierre: `preview-closing` anima `translate3d(26px, 0, 0) scale(0.96); opacity: 0` (`300ms var(--ease-cinematic)`); al concluir, limpia DOM y contrae `SetWindowRgn`.
3. **Transición 3 — Expandir / Colapsar (`#preview-module` ↔ `expanded_window`, `~340 ms`):**
   - En `expanded.css`: `#expanded-window` inicia en `opacity: 0; transform: scale(0.96) translate3d(0, 10px, 0);`.
   - Expandir (`expand_to_large`): `core.py` prepara el contenido de `expanded_window`, lo muestra con `set_window_visible(expanded_window, True)` mientras `#expanded-window` está aún en `opacity: 0`, y `emergeFromTaskbar()` dispara `.window-emerging` tras `2 × requestAnimationFrame` (`scale(0.96) -> 1.0`, `opacity: 0 -> 1`, `340ms var(--ease-spring)`). Simultáneamente el Dock cierra `#preview-module` sin parpadeo.
   - Colapsar (`collapse_to_dock`): `core.py` invoca `collapseToTaskbar()` en `expanded_window` (`scale(0.96) translate3d(0, 10px, 0); opacity: 0` en `280ms`); al completarse (vía callback IPC `on_expanded_collapsed` o timer de respaldo `310ms` con epoch), oculta `expanded_window` con `set_window_visible(expanded_window, False)` y restaura `#preview-module` en el Dock.
4. **Transición 4 — Panel `#settings-module` (`⚙`, `~340 ms`):**
   - Apertura: `SetWindowRgn` expande `TR` → `#dock-container` añade `.settings-open` → `@keyframes settingsEmerge`: `translate3d(0, 26px, 0) scale(0.97); opacity: 0` → `translate3d(0, 0, 0) scale(1); opacity: 1` (`340ms var(--ease-spring)`). `#visualizer-module` queda intacto a `0 px`.
   - Cierre: añade `.settings-closing` (`translate3d(0, 20px, 0) scale(0.97); opacity: 0`, `300ms var(--ease-cinematic)`); al finalizar, retira clases y contrae `SetWindowRgn`.
5. **Transición 5 — Minimizar a Mini-Widget (`88×88 px`) y Maximizar al Dock Oficial (Coreografía 2 Tiempos):**
   - **Minimizar (`minimize_to_mini`):**
     - *Tiempo 1 (Salida origen, `220ms`):* Incrementa `_transition_epoch`. JS aplica `.dock-minimizing` (`transform: scale(0.84) translate3d(0, 10px, 0); opacity: 0`, `220ms var(--ease-cinematic)`).
     - *Cambio Geométrico Atómico Invisible:* Al terminar `220ms` (verificando `epoch`), con el contenido invisible (`opacity: 0`), `enterMiniMode()` activa `.mini-mode` (ocultando contenido hasta la fase siguiente), `core.py` limpia `SetWindowRgn` y reposiciona/redimensiona `dock_window` a `get_mini_physical_geometry(scale)` (`120×120` en cualquiera de los 3 monitores preservando HF-007).
     - *Tiempo 2 (Spring-in destino, `340ms`):* Espera `2 × requestAnimationFrame` en WebView2 y aplica `.mini-spring-in` (`scale(0.80) -> scale(1.0); opacity: 0 -> 1`, `340ms var(--ease-spring)`).
   - **Restaurar (`restore_from_mini`):**
     - *Tiempo 1 (`200ms`):* Incrementa `_transition_epoch`. JS aplica `.mini-exiting` (`scale(0.80); opacity: 0`, `200ms`).
     - *Cambio Geométrico Atómico Invisible:* Con opacidad `0`, `core.py` cambia `is_minimized = False`, restaura `514 × 580` en posición oficial Dock + `update_dock_hit_region()`, llama `exitMiniMode()`, espera `2 × requestAnimationFrame`.
     - *Tiempo 2 (`340ms`):* Aplica `.dock-spring-in` (`scale(0.92) translate3d(0, 12px, 0) -> scale(1) translate3d(0, 0, 0); opacity: 0 -> 1`, `340ms var(--ease-spring)`).
   - **Protección Anti-Race (CL-2):** Cualquier llamada a `request_standby`, `wake`, `minimize_to_mini`, `restore_from_mini`, `toggle_settings_panel` o `setSplitView` durante una transición en curso invalida el `_transition_epoch` anterior, limpia clases residuales de ocultamiento y garantiza mediante watchdog (`650ms`) que ninguna ventana quede atascada en `opacity: 0`.
6. **Transición 6 — Micro-interacciones Internas (`140–200 ms`):**
   - Botones y controles interactivos: `transform` (`scale(1.06)` / `scale(0.96)`), `background`, `border-color` en `150ms var(--ease-cinematic)`.
   - Paginación `⚙`: transición lateral sutil + fade (`160ms`).
   - Actualización de `#status-orb-text`: slide vertical ascendente (`translate3d(0, 5px, 0) -> 0`, `opacity: 0 -> 1`, `180ms`).
   - Entrada escalonada (*staggered entrance*) de `.cards-container .card`: `--card-i` asignado por JS (`0..7` máx.), `animation: cardStaggerIn 240ms var(--ease-cinematic) both`, `animation-delay: calc(var(--card-i, 0) * 35ms)`.
7. **`prefers-reduced-motion: reduce`:** En `styles.css` y `expanded.css`, suprime todas las transformaciones espaciales (`translate3d`, `scale`, `rotate`), `animation-delay` de tarjetas y animaciones continuas, manteniendo únicamente fundidos limpios de `opacity` (`120ms`).

---

## 5. Orbe 3D (`src/frontend/visualizer.js`)

Refactorización cromática estricta preservando `UnrealBloomPass`, interpolación *Lerp*, audio-reactividad y geometría del Mini-Widget (`88×88 px`):

| Propiedad en `AkaiVisualizer` | Antes (Salmón/Borgoña) | Nuevo Spec 029 (Platino / Rojo Puro) |
| :--- | :--- | :--- |
| `colorWaitingTop` | `#FFFFFF` (`1.0, 1.0, 1.0`) | `#FFFFFF` (`1.0, 1.0, 1.0`) |
| `colorWaitingBottom` | `rgb(235, 220, 225)` (tinte rosado) | `#E5E4E2` (`229/255, 228/255, 226/255`) platino neutro |
| `colorListeningTop` | `rgb(255, 210, 210)` (salmón claro) | `#F01E2C` (`240/255, 30/255, 44/255`) |
| `colorListeningBottom` | `rgb(225, 20, 20)` | `#9E0808` (`158/255, 8/255, 8/255`) |
| `colorThinkingTop` | `rgb(255, 140, 140)` (salmón) | `#E11D2E` (`225/255, 29/255, 46/255`) |
| `colorThinkingBottom` | `rgb(255, 0, 0)` | `#820505` (`130/255, 5/255, 5/255`) |
| `colorSpeakingTop` | `rgb(255, 180, 180)` (salmón) | `#F01E2C` (`240/255, 30/255, 44/255`) |
| `colorSpeakingBottom` | `rgb(240, 0, 0)` | `#820505` (`130/255, 5/255, 5/255`) |
| `colorDeepFocusTop` | `#FF2020` | `#E11D2E` (`225/255, 29/255, 46/255`) |
| `colorDeepFocusBottom` | `#DD0F0E` | `#820505` (`130/255, 5/255, 5/255`) |
| `coreMaterial.color` | `0x0a0305` (borgoña) | `0x0c0c0e` (obsidiana neutra mate) |

Durante la implementación se auditará el resto de `visualizer.js` (partículas y gradientes en `setState` / `animate` / `setDeepFocusMode` / `setMiniMode`) para asegurar que ningún halo o partícula emita tonos salmón/rosados.

---

## 6. Alineación Documental

1. **`docs/constitution.md` (Sección 4 — *Sistema de Diseño (UI/UX)*):**
   - Actualizar *Estilo*, *Fondos*, *Tonos Base*, *Acentos*, *Deep Focus (`Neon High`)* y *Animaciones*:
     - Estilo oficial: **Flat Matte Dark Surface Elevation** (CSS nativo sin frameworks externos, cero tintes borgoña/salmón).
     - Superficies mate neutras: grafito oscuro (`~86–90%` opacidad estándar; `94%` obsidiana mate en Deep Focus).
     - Bordes: *hairline* neutros `1px` y reflejo superior sutil (`inset 0 1px 0 rgba(255,255,255,0.06)`).
     - Regla del Rojo Puro: reposo monocromático (grafito, blanco, platino `#E5E4E2`); acentos `#D60B0B` / `#E11D2E` / `#9E0808` exclusivamente en estados activos, Orbe 3D activo y controles interactivos activos (excepción única: `#FF7A8A` en severidad media de pestaña **Tokens**).
     - Deep Focus (`Neon High`): obsidiana mate `94%` + riel superior rojo puro `2px` + píldora `NEON` (sin halos difusos).
     - Animaciones GPU cero-parpadeo: `transform` y `opacity` (`~320–380 ms`, *spring* sutil) con lienzo constante / cambio geométrico atómico invisible.
2. **`.agents/skills/web-ui-bridge/SKILL.md`:**
   - Actualizar la directiva de diseño visual para exigir **Flat Matte Dark Surface Elevation**, Regla del Rojo Puro, tratamiento `Neon High` (riel superior `2px` + píldora `NEON`), prohibición de tintes borgoña/salmón y cumplimiento del contrato de transiciones GPU cero-parpadeo (`SetWindowRgn`/lienzo constante, `2 × rAF`, epoch anti-race y `prefers-reduced-motion`).

---

## 7. Tolerancia a Fallos Silenciosa y Archivos Protegidos

- **Tolerancia a fallos:** Todo fallo al crear/combinar/aplicar `SetWindowRgn`, `SetWindowPos` o `evaluate_js` durante las transiciones se captura silenciosamente, libera handles GDI creados, registra advertencia en `logs/akai.log` y garantiza que la ventana permanezca visible (`Opacity = 1.0` / sin clase oculta atascada) e interactuable, sin diálogos de error del SO.
- **Archivos intocables (`git diff` vacío obligatorio):** `src/backend/tray_manager.py` y `requirements.txt`.
