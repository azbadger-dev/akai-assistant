# Tareas — Spec 029: Rediseño Estético Integral (*Flat Matte Dark Surface Elevation*), Orbe Rojo Puro y Animaciones GPU Cero-Parpadeo

- [x] **T1 — Spike Empírico Obligatorio (`SetWindowRgn` + DWM Win11 en WebView2):**
  Ejecutar un script temporal aislado (ubicado en `scratch/` y eliminado al terminar) sobre Windows 11 real con PyWebView/WebView2 (`DwmExtendFrameIntoClientArea(-1,-1,-1,-1)` + `DWMSBT_NONE`) usando un lienzo `514 × 580` y `SetWindowRgn` multi-rectángulo (`CreateRectRgn` + `CombineRgn(RGN_OR)`):
  1. Verificar visualmente que las esquinas redondeadas y bordes de la región conservan transparencia alpha limpia (sin bordes negros ni artefactos DWM).
  2. Verificar que los cuadrantes excluidos de la región dejan pasar clics al escritorio/ventanas subyacentes.
  3. Documentar resultado en `scratch/spike_note.txt` (temporal) o decidir la activación del **Plan de Contingencia** (redimensionamiento atómico único sin re-aplicar DWM) si aparece algún artefacto.

- [x] **T2 — Backend `src/backend/core.py` (Geometría `+17 px`, DWM One-Time y Zero-Flicker):**
  1. Actualizar `DOCK_BASE_HEIGHT = 356` (`DOCK_SETTINGS_EXTRA_HEIGHT = 224` -> `580 px` lógicos máx.) y docstrings geométricos.
  2. Refactorizar `configure_window_transparency(window)` con registro único `_dwm_initialized_hwnds` para aplicar atributos DWM y `DefaultBackgroundColor` una sola vez al crear/mostrar inicialmente la ventana, eliminando su re-invocación en toggles de geometría.
  3. Implementar la estrategia validada en **T1** (`Zero-Resize Constant-Canvas 514 × 580` + `update_dock_hit_region()` con `SetWindowRgn` y liberación segura de `HRGN`, o Plan de Contingencia atómico si T1 lo dictamina).
  4. Implementar el motor de transiciones con `_transition_epoch` anti-race (`CL-2`) para:
     - `toggle_settings_panel` / `set_settings_panel_open` (expandir región antes de animar, contraer al terminar cierre).
     - `setSplitView` / `clearSplitView` desde backend (región `BL` sincronizada).
     - `expand_to_large` y `collapse_to_dock` (coordinación GPU con `2 × rAF` y ocultación posterior al fade-out).
     - `minimize_to_mini` y `restore_from_mini` (coreografía estricta en 2 tiempos manteniendo memoria multi-monitor HF-007 y snap magnético).

- [x] **T3 — HTML y Tokens CSS del Dock (`src/frontend/index.html` y `src/frontend/styles.css`):**
  1. Definir el sistema unificado de tokens `:root` (*Flat Matte Dark Surface Elevation*, bordes *hairline*, reflejo superior sutil, regla del Rojo Puro y curvas `--ease-spring` / `--ease-cinematic`).
  2. Erradicar todo fondo borgoña/vino (`rgba(24, 10, 16, ...)`, `#020102`) y todo tono salmón/rosado (`#FFAAAA`, `#FF6666`, `#FF7777`, `#FF8888`, `#FF7A8A`, `#FF8A96`), asegurando reposo 100% monocromático en `WAITING`/`STANDBY`.
  3. Rediseñar `.dock-deep-focus` (`Neon High`): superficie `rgba(11, 11, 13, 0.94)`, borde *hairline* neutro, riel superior rojo puro `2px` vía `::before` con `overflow: hidden` y píldora `#status-neon-pill` (`NEON`) en `.status-header-row` dentro de `#status-module`.
  4. Recalcular geometría `+17 px` (`#status-module` `210 × 102 px` con soporte 3 líneas `-webkit-line-clamp: 3` sin cortes; `#preview-module` `260 × 324 px`; `#right-column` `210 × 324 / 548 px`), manteniendo `#visualizer-module` y `#status-module` libres de reflujo cuando abren `#preview-module` o `#settings-module`.
  5. Implementar las 6 transiciones GPU (`transform`, `opacity`), entradas escalonadas de tarjetas (`.card`), transición vertical del texto de estado y bloque completo `@media (prefers-reduced-motion: reduce)`.

- [x] **T4 — Controlador JS del Dock (`src/frontend/app.js`):**
  1. Ampliar `truncateOrbText` (~110 caracteres) e implementar `updateStatusOrbText(text, animate)` para disparar suavemente la transición vertical ascendente en cambios de texto de `#status-orb-text` sin cortes en 3 líneas.
  2. Asignar `--card-i` (0..7) en tarjetas renderizadas dentro de `#preview-content` para entrada escalonada (`35ms`).
  3. Implementar la máquina de estados cliente con `transitionEpoch`, `2 × requestAnimationFrame`, `startMinimizeTransition`, `startRestoreTransition`, sincronización de cierre de `#preview-module` / `#settings-module` con backend y respaldo anti-bloqueo (CL-2).
  4. Sincronizar `#status-neon-pill` y estado visual Deep Focus (`setDeepFocus`, `applySettingsStateSnapshot`).

- [x] **T5 — Refinación Cromática del Orbe 3D (`src/frontend/visualizer.js`):**
  1. Actualizar colores: `WAITING` a blanco/platino puro (`#FFFFFF` / `#E5E4E2`), y estados activos (`LISTENING`, `THINKING`, `SPEAKING`, `DEEP_FOCUS`) a espectro rojo puro saturado (`#F01E2C`, `#E11D2E`, `#D60B0B`, `#9E0808`, `#820505`), erradicando cualquier tinte salmón/rosado en vértices y partículas.
  2. Cambiar `coreMaterial.color` de `0x0a0305` a `0x0c0c0e` (obsidiana neutra mate).
  3. Verificar intactos el shader alpha de `UnrealBloomPass`, interpolación *Lerp* y dinámica/escala del Mini-Widget (`88×88 px`).

- [x] **T6 — Ventana Expandida (`src/frontend/expanded.html`, `src/frontend/expanded.css`, `src/frontend/expanded.js`):**
  1. Unificar tokens `:root` con `styles.css` (*Flat Matte Dark Surface Elevation*), erradicando borgoña/salmón en pestañas **Contenido**, **Consola** y **Tokens**, manteniendo **únicamente** `#FF7A8A` en severidad media (`warning`) de **Tokens**.
  2. Añadir píldora `#expanded-neon-pill` (`NEON`) en `.top-bar-controls` y rediseñar `#expanded-window.dock-deep-focus` (`rgba(11, 11, 13, 0.94)`, borde *hairline* neutro, riel superior `2px` rojo puro vía `::before`, cero halos `0 0 24px`).
  3. Implementar transiciones GPU suaves de entrada/cierre (`emergeFromTaskbar` / `collapseToTaskbar` con `scale 0.96 -> 1.0`, `opacity 0 -> 1`, `340ms`) y entrada escalonada de tarjetas en Contenido, respetando `prefers-reduced-motion: reduce`.

- [x] **T7 — Alineación Documental (`docs/constitution.md` y `.agents/skills/web-ui-bridge/SKILL.md`):**
  1. Actualizar `docs/constitution.md` (§4 *Sistema de Diseño UI/UX*) con el sistema oficial *Flat Matte Dark Surface Elevation*, Regla del Rojo Puro, `Neon High` y reglas de animación cero-parpadeo.
  2. Actualizar `.agents/skills/web-ui-bridge/SKILL.md` con las mismas directivas de diseño y contrato GPU IPC.

- [x] **T8 — Auditoría QA Completa, Capturas Visuales Autónomas y Limpieza:**
  1. Verificar `git diff src/backend/tray_manager.py requirements.txt` vacío.
  2. Ejecutar `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs` al 100%.
  3. Ejecutar la matriz completa de [testing-checklist.md](testing-checklist.md), incluyendo capturas temporales en PyWebView real (`scratch/` o `%TEMP%`) cubriendo todos los estados y vistas, realizar auto-crítica visual, corregir cualquier detalle detectado y **eliminar obligatoriamente todas las capturas y scripts temporales de `scratch/`** antes de dar por cerrada la spec.
