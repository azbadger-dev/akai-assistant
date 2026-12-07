# Tareas de Implementación — Spec 024: Control Independiente de Volumen de Voz de Akai

> **Regla de Oro SDD:** Ejecutar las tareas en orden, respetar el alcance de 5 archivos (`index.html`, `styles.css`, `visualizer.js`, `app.js`, `core.py`), no tocar `tray_manager.py`, y ejecutar compilación limpia al finalizar sin crear `git commit`.

## Tareas

- [x] **T1 — Backend: Sanitización, arranque mínimo audible (`0.20`), carga en UI y API IPC en `src/backend/core.py`**
  * **Rangos objetivo:** líneas `77`, `884–905`, `1666–1715`, `3358–3395`, `3465–3479`.
  * Importar `update_config_atomic` desde `bootstrap`.
  * Implementar `sanitize_voice_volume(raw_value, apply_startup_floor=False) -> float` (validando `NaN`/`Inf`/tipos inválidos con `logging.warning`, acotando `[0.0, 1.0]` a 2 decimales, y aplicando suelo `0.20` si `apply_startup_floor=True` y valor `<= 0.0`).
  * Al arrancar tras `run_bootstrap()`, cargar `config.json` con `load_config()`, calcular `current_voice_volume` con `apply_startup_floor=True` y sincronizar `config.json` con `update_config_atomic` si cambió (ej. si estaba en `0.0` o inválido).
  * En `on_dock_loaded()`, despachar `window.setVoiceVolumeState(<float>)` a `dock_window`.
  * Exponer en `Api`: `get_voice_volume()`, `set_voice_volume(volume)` (sin suelo de arranque, permitiendo `0.0` en sesión y persistiendo vía `update_config_atomic`), `get_volume_preview_audio()` (desde `cached_acks_manager` en RAM, `0` tokens y `0` red) e incluir `"voice_volume"` en `get_settings_panel_state()`.

- [x] **T2 — Web Audio Pre-Fader y Preview RAM en `src/frontend/visualizer.js`**
  * **Rangos objetivo:** líneas `57–75`, `263–308`, `530–635`, `690–722`.
  * Agregar `masterVoiceGainNode`, `voiceVolume = 1.0`, `isPreviewPlaying = false` y `previewReturnState = 'WAITING'`.
  * En `initAudio()`, crear `masterVoiceGainNode` conectado a `audioCtx.destination`, y enrutar `ackGainNode` y `finalGainNode` hacia `masterVoiceGainNode` manteniendo sus conexiones pre-fader hacia `this.analyser`.
  * Implementar `_linearToPerceptualGain(v)` (`v²`) y `setVoiceVolume(volume)` usando `setTargetAtTime(..., 0.015)` anti-clic y corte inmediato de preview si `volume <= 0`.
  * Implementar `playVolumePreview(b64Audio)` y `stopPreviewAudio()` usando `ackAudio` con guardas contra `isAckPlaying`, `isFinalPlaying` y `duckingTimeout`, animando `SPEAKING` durante la prueba y restaurando `previewReturnState` (`WAITING`) al finalizar sin emitir `on_tts_finished`.
  * Asegurar en `stopVoice()` la limpieza de `isPreviewPlaying`.

- [x] **T3 — UI Compacta de 1 Fila en Panel Modular (`src/frontend/index.html` y `src/frontend/styles.css`)**
  * **Rangos objetivo:** `src/frontend/index.html` líneas `79–82`; `src/frontend/styles.css` líneas `532–655` y bloque `.dock-deep-focus` (~`870–890`).
  * Reemplazar `#slot-voice-volume` en `index.html` por `#voice-volume-control.settings-volume-row` con botón `#btn-voice-mute` (SVG altavoz activo/silenciado), `<input id="voice-volume-slider" type="range" min="0" max="100" step="1" value="100">` y `<span id="voice-volume-percent">100%</span>`.
  * Estilizar en CSS nativo manteniendo altura exacta de `26 px` para conservar `210 × 196 px` en `#settings-module` sin desbordes ni scrollbars, pista con relleno carmesí `#D60B0B` vía `--volume-pct`, estado `.is-muted`, foco accesible (`focus-visible`) y compatibilidad `.dock-deep-focus`.

- [x] **T4 — Sincronización Frontend, Mute/Unmute y Muestra Auditiva al Soltar (`src/frontend/app.js`)**
  * **Rangos objetivo:** líneas `10–35`, `105–135`, `205–215`, `677–720`.
  * Implementar `window.setVoiceVolumeState(vol)` y `renderVoiceVolumeUI(vol)` sincronizando slider, porcentaje, estado `.is-muted` y `viz.setVoiceVolume(vol)`.
  * En `DOMContentLoaded` y `onVisualizerReady`, sincronizar con `get_voice_volume()` / estado actual para evitar desfases al cargar WebView2.
  * Conectar evento `input` del slider (modulación en vivo `< 5 ms`, actualización de `lastAudibleVoiceVolume` si `> 0`, silencio inmediato en `0%`).
  * Conectar evento `change` del slider (persistencia vía `set_voice_volume(vol)` y reproducción de muestra RAM vía `get_volume_preview_audio()` solo si `vol > 0` y Akai no está en `SPEAKING`/`LISTENING`/`THINKING`).
  * Conectar clic en `#btn-voice-mute` para alternar entre `0%` y `lastAudibleVoiceVolume` (fallback `20%`), deteniendo cualquier preview en curso al silenciar y persistiendo en `config.json`.

- [x] **T5 — Verificación de Compilación Limpia y Cero Regresiones Base**
  * Ejecutar `./.venv/Scripts/python.exe tools/qa_baseline.py --check-compile --check-static --check-git --strict-tray` para confirmar sintaxis Python limpia, cero archivos prohibidos y `tray_manager.py` intacto.
