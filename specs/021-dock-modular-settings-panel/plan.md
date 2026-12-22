# Plan Técnico — Spec 021: Panel de Configuración Modular en el Dock Compacto

**Especificación:** [spec.md](spec.md)  
**Alcance:** 4 archivos modificados (`src/backend/core.py`, `src/frontend/index.html`, `src/frontend/styles.css`, `src/frontend/app.js`), 0 dependencias nuevas, `src/backend/tray_manager.py` y `requirements.txt` 100% intactos.

---

## 1. Arquitectura de Archivos y Responsabilidades

| Archivo | Responsabilidades en Spec 021 | RF / RNF cubiertos |
| :--- | :--- | :--- |
| `src/backend/core.py` | Constantes geométricas, estado `is_settings_open` y `current_engine_status`, serialización con `_dock_geometry_lock`, expansión vertical hacia arriba con clamping `rcWork`, métodos IPC en `AkaiApi` (`toggle_settings_panel`, `set_settings_panel_open`, `get_settings_panel_state`, `open_logs_folder`, `open_config_folder`), cierre automático en Modo Mini / Standby y apertura no bloqueante de Explorador de Windows. | RF-2, RF-3, RF-4, RF-5, RF-6, RF-7, RF-9, RF-10, RF-11, RNF-1, RNF-3, RNF-5, CL-1..CL-4 |
| `src/frontend/index.html` | Botón `#btn-settings-dock` (`⚙`, SVG inline, `aria-expanded`) en `#visualizer-module` y contenedor modular `#settings-module.smoked-glass` dentro de `#right-column` inmediatamente encima de `#visualizer-module`, con bloques `#settings-status-slot`, `#settings-actions-slot` (`Logs`, `Config`) y `#settings-future-slots` (3 ranuras `Próximamente`). | RF-1, RF-3, RF-5, RF-6, RF-7, RF-8 |
| `src/frontend/styles.css` | Anclaje inferior de `html, body` (`align-items: flex-end`), estilos de `#btn-settings-dock` (incluyendo `.is-active` y ocultamiento en `mini-mode`), estilos de `#settings-module.smoked-glass` (`196 px` alto fijo, animación `180ms` en GPU), bloques internos *Smoked-Glass*, fila dual `Logs`/`Config`, tarjetas no interactivas `Próximamente` y compatibilidad `.dock-deep-focus`. | RF-1, RF-2, RF-4, RF-5, RF-8, RF-9, RNF-2, RNF-4 |
| `src/frontend/app.js` | Alternancia de `#btn-settings-dock` con secuencia anti-parpadeo, hidratación y actualización dirigida por eventos (cero `setInterval`) de estado/perfil, listeners de `#btn-open-logs` / `#btn-open-config`, cierre en `collapseToTaskbar` y `enterMiniMode`, y cierre prioritario con tecla `Escape`. | RF-3, RF-6, RF-7, RF-9, RF-10, RF-12, RNF-1, RNF-2, CL-1, CL-5 |

---

## 2. Dirección Visual (`frontend-design` — Nativo Smoked-Glass)

1. **Botón Disparador (`#btn-settings-dock`):**
   - Ubicado dentro de `#visualizer-module`, clase compartida `.btn-dock-action` (`28×28 px`, `border-radius: 8px`, `top: 10px; left: 10px; right: auto;`, `z-index: 20`), simétrico respecto a `#btn-minimize-dock` y `#btn-close-dock`.
   - SVG inline minimalista de engranaje (`14×14`, `stroke="currentColor"`, `stroke-width="2"`), con rotación sutil `transform: rotate(45deg)` y realce carmesí `#D60B0B` cuando tenga la clase `.is-active` (`aria-expanded="true"`).
   - Oculto automáticamente bajo `#dock-container.mini-mode #btn-settings-dock { display: none !important; }`.

2. **Panel Modular Superior (`#settings-module.smoked-glass`):**
   - Posicionado dentro de `#right-column` **antes** de `#visualizer-module`.
   - Dimensiones lógicas deterministas: `width: 210px; height: 196px; min-height: 196px; max-height: 196px; border-radius: 18px; padding: 10px 12px; overflow: hidden; display: none; flex-direction: column; gap: 7px;`.
   - Visible únicamente cuando `#dock-container.settings-open #settings-module { display: flex; }`, con micro-revelación GPU `180ms cubic-bezier(0.16, 1, 0.3, 1)` (`opacity: 0 -> 1`, `translateY(8px -> 0)`).
   - Hereda `.smoked-glass` y el override `#dock-container.dock-deep-focus #settings-module` (`#020102`, borde `rgba(255, 30, 30, 0.65)`).

3. **Estructura Interna en 3 Ranuras Modulares (Tipografía limpia en *sentence case*):**
   - **Bloque 1 — Estado y Perfil (`#settings-status-slot`, ~40 px):**
     - Indicador LED (`#settings-status-dot`, `6×6 px` circular) con clases semánticas: `dot-waiting`, `dot-listening`, `dot-thinking`, `dot-speaking`, `dot-deep-focus`, `dot-fallback`.
     - Etiqueta de estado operativo (`#settings-status-label`, `Segoe UI`, `0.76rem`, blanco/platino) y etiqueta compacta de perfil cognitivo (`#settings-profile-label`, `JetBrains Mono`/`Consolas`, `0.66rem`, ej. `Base · Hydrogen` o `Avanzado · Neon`).
   - **Bloque 2 — Accesos Rápidos (`#settings-actions-slot`, ~30 px):**
     - Grilla de 2 columnas iguales (`display: grid; grid-template-columns: 1fr 1fr; gap: 6px;`).
     - `#btn-open-logs`: icono SVG de documento/log + texto `Logs`.
     - `#btn-open-config`: icono SVG de carpeta/ajustes + texto `Config`.
   - **Separador (`1px solid rgba(255, 60, 60, 0.16)`) + Bloque 3 — Ranuras Modulares Futuras (`#settings-future-slots`):**
     - 3 tarjetas compactas (`height: 26px`, `gap: 5px`, fondo translúcido tenue, borde discontinuo `1px dashed rgba(255, 255, 255, 0.14)`, `aria-disabled="true"`, `cursor: default`, sin `:hover` ni `:active` interactivos):
       1. `#slot-live-console`: `Consola en vivo` + badge `Próximamente`
       2. `#slot-voice-volume`: `Volumen de voz` + badge `Próximamente`
       3. `#slot-voice-replay`: `Repetir audio` + badge `Próximamente`

---

## 3. Geometría Win32 / PyWebView y Expansión Vertical Hacia Arriba

### 3.1. Cálculo Matemático Determinista (`src/backend/core.py`)
- Constantes explícitas:
  - `DOCK_BASE_WIDTH_RIGHT = 242`
  - `DOCK_BASE_WIDTH_SPLIT = 514`
  - `DOCK_BASE_HEIGHT = 339`
  - `DOCK_SETTINGS_PANEL_HEIGHT = 196`
  - `DOCK_SETTINGS_GAP = 12`
  - `DOCK_SETTINGS_EXTRA_HEIGHT = DOCK_SETTINGS_PANEL_HEIGHT + DOCK_SETTINGS_GAP` (`208`)
- Estado global en `core.py`:
  - `is_settings_open: bool = False`
  - `current_engine_status: str = "STANDBY"`
  - `_dock_geometry_lock = threading.Lock()`
- En `get_dock_physical_geometry(has_left_module: bool = False, scale: float = 1.0, settings_open: bool = False)`:
  - `left, top, right, bottom = get_work_area()`
  - `margin_phys = int(16 * scale)`
  - `w_phys = int(DOCK_BASE_WIDTH_SPLIT * scale) if has_left_module else int(DOCK_BASE_WIDTH_RIGHT * scale)`
  - `base_h_phys = int(DOCK_BASE_HEIGHT * scale)`
  - `extra_h_phys = int(DOCK_SETTINGS_EXTRA_HEIGHT * scale) if settings_open else 0`
  - `bottom_anchor = bottom - margin_phys`
  - `max_h_phys = max(base_h_phys, bottom_anchor - top)`
  - `h_phys = min(base_h_phys + extra_h_phys, max_h_phys)`
  - `x_phys = right - w_phys - margin_phys`
  - `y_phys = bottom_anchor - h_phys`
  - **Invariante:** `y_phys + h_phys == bottom - margin_phys` en todo factor DPI (`1.0`, `1.25`, `1.5`, `1.75`), garantizando **0 px de desplazamiento** del borde inferior sobre la barra de tareas y respeto estricto de `rcWork.top` (RF-4, RNF-3, CL-4).

### 3.2. Serialización y Convivencia Multi-Estado (`set_dock_geometry_mode`)
- `set_dock_geometry_mode(has_left_module: bool)` adquiere `_dock_geometry_lock` para serializar pulsaciones rápidas o transiciones concurrentes (CL-1).
- Calcula `settings_active = bool(is_settings_open and not is_minimized)` y llama a `get_dock_physical_geometry(has_left_module, scale, settings_open=settings_active)`.
- Cualquier cambio de columna izquierda (`set_dock_hit_region` al llegar `#preview-module`, `expand_to_large`, `collapse_to_dock`) preserva automáticamente la altura extendida cuando `is_settings_open` está activo (CL-2, CL-3).

### 3.3. CSS de Anclaje en Viewport (`src/frontend/styles.css`)
- Cambiar `html, body` de `align-items: center;` a `align-items: flex-end;` (`body.mini-mode-active` mantiene `align-items: center !important;` intacto).
- `#dock-container` ya usa `align-items: flex-end;`, por lo que `#preview-module` (`307px` fijos) y `#status-module` permanecen anclados abajo.
- Al añadir `.settings-open` a `#dock-container`, `#right-column` pasa de `307px` a `515px` (`196 + 12 + 210 + 12 + 85 = 515px`, que sumados a `32px` de padding equivalen exactamente a `547px = 339 + 208`).

---

## 4. Contrato IPC Python ↔ PyWebView (`AkaiApi` en `src/backend/core.py`)

Todos los métodos usan `pywebview.api`:
1. `toggle_settings_panel(self) -> dict`:
   - Si `is_minimized` o `is_standby`, fuerza `is_settings_open = False` y retorna `self.get_settings_panel_state()`.
   - Alterna `is_settings_open = not is_settings_open`, llama `set_dock_geometry_mode(has_left_module=(current_left_module_html is not None and not is_expanded_open))` y retorna el snapshot actualizado.
2. `set_settings_panel_open(self, open_state: bool) -> dict`:
   - Setter idempotente: si `is_minimized` o `is_standby`, fuerza `False`; en otro caso asigna `bool(open_state)`, aplica `set_dock_geometry_mode(...)` y retorna `self.get_settings_panel_state()`.
3. `get_settings_panel_state(self) -> dict`:
   - Retorna:
     ```python
     {
         "open": bool(is_settings_open and not is_minimized and not is_standby),
         "reasoning_mode": current_reasoning_mode,
         "profile_label": "Avanzado · Neon" if current_reasoning_mode == "HIGH" else "Base · Hydrogen",
         "engine_status": current_engine_status,
         "status_label": _format_engine_status_label(current_engine_status, is_audio_fallback),
         "is_fallback": bool(is_audio_fallback),
         "fallback_reason": audio_fallback_reason or "",
     }
     ```
4. `open_logs_folder(self) -> bool`:
   - Resuelve `_log_dir` (`<repo_root>/logs`), ejecuta `os.makedirs(logs_dir, exist_ok=True)` y abre con `os.startfile(logs_dir)` dentro de `try/except`, registrando fallos en `logging.error` sin popups.
5. `open_config_folder(self) -> bool`:
   - Resuelve `<repo_root>/config.json` y `<repo_root>`. Si `config.json` existe, ejecuta `subprocess.Popen(["explorer.exe", f"/select,{config_path}"], creationflags=0x08000000)` sin bloquear; si falla o `config.json` no existe, usa `os.startfile(repo_root)`. Todo protegido con `try/except` silencioso.

---

## 5. Sincronización de Eventos, Cierre Automático y Cero Consumo en Reposo

- **Cero Timers (RNF-1):** No se crea ningún `setInterval` ni hilo de sondeo.
- **Actualización Dirigida por Eventos (RF-6, RF-9):**
  - En `core.py`, `current_engine_status` se actualiza en las transiciones existentes (`STANDBY`, `WAITING`, `LISTENING`, `THINKING`, `SPEAKING`, `REASONING_HIGH`, `FALLBACK`).
  - En `app.js`, todas las funciones de estado (`setIdle`, `setWaiting`, `setListening`, `setStreamingStatus`, `setProcessing`, `setTimeoutFeedback`, `playAkaiVoice`, `setDeepFocus`, `setFallbackStatus`) invocan un helper ligero `syncSettingsStatusIndicator(statusKey, labelText)` que actualiza el DOM de `#settings-module`.
- **Secuencia Anti-Parpadeo (RNF-2, CL-1):**
  - Lock ligero `settingsToggleInFlight` en `app.js` que ignora re-entradas simultáneas o sincroniza con el resultado devuelto por Python.
  - Al abrir: primero `await window.pywebview.api.toggle_settings_panel()` (expande la ventana Win32 hacia arriba) y luego aplica `.settings-open`, `.is-active` e hidrata estado desde la respuesta.
  - Al cerrar: remueve `.settings-open` y `.is-active` de inmediato y llama `pywebview.api.set_settings_panel_open(false)` / `toggle_settings_panel()`.
- **Cierre Automático Obligatorio (RF-2, RF-10):**
  - `minimize_to_mini()` -> `is_settings_open = False` y `dock_window.evaluate_js("window.setSettingsPanelOpen(false)")`.
  - `request_standby()`, `standby_completed()`, standby verbal en `on_command_detected()`, y standby al declinar razonamiento -> `is_settings_open = False` + `window.setSettingsPanelOpen(false)`.
  - `on_wake_word_detected()` al salir de `is_standby` -> garantiza `is_settings_open = False` y sincroniza frontend antes de calcular `set_dock_hit_region`.
  - `app.js`: `collapseToTaskbar()` y `enterMiniMode()` limpian `.settings-open` e `isSettingsOpen = false`.
- **Prioridad de `Escape` (RF-12):**
  - En el listener `keydown` de `app.js`, si `e.key === 'Escape'` y `isSettingsOpen` es `true`, llama `closeSettingsPanel()` y hace `return` inmediato sin invocar `close_all()`. Si `isSettingsOpen` es `false`, conserva `window.pywebview.api.close_all()`.

---

## 6. Decisiones Justificadas y Alternativas Descartadas

| Decisión adoptada | Alternativa descartada | Justificación |
| :--- | :--- | :--- |
| Expandir verticalmente la ventana `dock_window` existente | Crear una tercera ventana `webview.create_window` para `#settings-module` | Una 3.ª ventana WebView2 añadiría ~60 MB RAM en segundo plano y desalinearía sombras/bordes; expandir hacia arriba mantiene `0 MB` extra (Zero-Bloatware). |
| Altura lógica determinista `196 px` (`+208 px` total) | Medir altura del DOM vía JS tras renderizar y luego redimensionar Win32 | Medir post-render genera 1–2 frames de parpadeo o recorte; la altura fija sincroniza Win32 y WebView2 en un único paso limpio. |
| `explorer.exe /select,config.json` con `CREATE_NO_WINDOW` y fallback a `os.startfile` | Abrir `config.json` directamente en editor de texto | La spec pide abrir la carpeta en el Explorador; `/select` abre la carpeta y resalta `config.json` sin bloqueo ni ventanas CMD. |
| Actualización por eventos desde funciones de estado existentes | Bucle `setInterval` cada 500 ms consultando `get_settings_panel_state()` | Un timer periódico violaría RNF-1 (`0% CPU` en reposo). |

---

## 7. Estrategia de Validación Manual (Zero-Bloatware)

1. **Paso 1 obligatorio:** `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs`.
2. **Validación en vivo en PyWebView:**
   - Levantar la app en entorno real (`core.py`), despertar el Dock, pulsar `⚙`, medir rectángulos Win32 (`GetWindowRect`) antes/después para certificar **0 px** de desplazamiento del borde inferior.
   - Probar convivencia con `#preview-module` activo, expansión a `expanded_window`, estado `Deep Focus`, botones `Logs` y `Config`, clics en ranuras `Próximamente`, `Escape` con panel abierto vs. cerrado, cierre automático en Modo Mini / Standby, y verificar `0` procesos zombi y `0 MB` VRAM en RTX 2060.
