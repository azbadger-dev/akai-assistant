# Plan Técnico — Spec 024: Control Independiente de Volumen de Voz de Akai

## 1. Arquitectura General y Principios
La solución implementa el control de volumen exclusivamente sobre los canales Web Audio de voz de Akai en el Dock (`src/frontend/visualizer.js`) y lo conecta con un control compacto de una sola fila en `#settings-module` (`210 × 196 px`) respaldado por `config.json` vía `src/backend/bootstrap.py` y `src/backend/core.py`.

* **Zero-Bloatware & Cero Red:** `0` dependencias nuevas, `0` procesos externos, `0` tokens consumidos. La muestra auditiva al soltar el slider reutiliza el banco ya residente en RAM (`cached_acks_manager._ram_bank["general"]`).
* **Aislamiento Total del Mezclador de Windows:** La ganancia se controla íntegramente dentro del `AudioContext` de WebView2 (`masterVoiceGainNode`), sin invocar APIs Win32 de volumen del sistema ni alterar otras aplicaciones.
* **Preservación de Tray y Geometría:** `tray_manager.py` no se toca; `#settings-module` mantiene exactamente `210 × 196 px` reemplazando `#slot-voice-volume` (`26 px`) por una fila única `#voice-volume-control` (`26 px`).

---

## 2. Grafo Web Audio Pre-Fader (`src/frontend/visualizer.js`)

```
ackAudio   ──▶ ackSourceNode   ──▶ ackGainNode   ──┬──▶ analyser (Pre-Fader: Orbe 3D siempre reactivo)
                                                   └──▶ masterVoiceGainNode ──▶ audioCtx.destination
finalAudio ──▶ finalSourceNode ──▶ finalGainNode ──┬──▶ analyser
                                                   └──▶ masterVoiceGainNode
```

1. **Propiedades nuevas en `AkaiVisualizer`:**
   * `this.masterVoiceGainNode = null`
   * `this.voiceVolume = 1.0` (rango lineal `0.0`–`1.0`)
   * `this.isPreviewPlaying = false`
   * `this.previewReturnState = 'WAITING'`
2. **Curva Perceptual Anti-Clic:**
   * Helper `_linearToPerceptualGain(v)`: `clamped = Math.max(0, Math.min(1, Number(v) || 0))`, retorna `clamped * clamped` (`v²`).
   * En `initAudio()` (líneas ~263–308): crear `this.masterVoiceGainNode = this.audioCtx.createGain()`, inicializar con `this._linearToPerceptualGain(this.voiceVolume)`, conectar `masterVoiceGainNode.connect(this.audioCtx.destination)` y reconectar `ackGainNode` y `finalGainNode` hacia `masterVoiceGainNode` (en lugar de `destination`), conservando sus conexiones a `this.analyser`.
3. **Método `setVoiceVolume(volume)`:**
   * Normaliza `v` a `[0.0, 1.0]`, guarda `this.voiceVolume = v`, calcula `gain = this._linearToPerceptualGain(v)`.
   * Si `masterVoiceGainNode && audioCtx`: usa `setTargetAtTime(gain, audioCtx.currentTime, 0.015)` cuando `audioCtx.state === 'running'` (o `setValueAtTime` si suspendido) para eliminar chasquidos en vivo.
   * Si `v <= 0` y `this.isPreviewPlaying`: llama a `this.stopPreviewAudio()` para silenciar de inmediato (`CL-2`).
4. **Método `playVolumePreview(b64Audio)`:**
   * Guardas: si `!b64Audio || this.isAckPlaying || this.isFinalPlaying || this.duckingTimeout || this.voiceVolume <= 0`, no hace nada.
   * Detiene cualquier preview previo en `ackAudio` si `this.isPreviewPlaying` estaba activo (`CL-1`).
   * Guarda `this.previewReturnState = (this.state && this.state !== 'SPEAKING') ? this.state : 'WAITING'`.
   * Reproduce en `ackAudio` con `ackGainNode = 1.0` (sujeto a `masterVoiceGainNode`), marca `this.isPreviewPlaying = true`, anima el orbe (`setState('SPEAKING')`) y al terminar/error revoca `objectUrl`, limpia `isPreviewPlaying = false` y restaura `this.setState(this.previewReturnState)` sin tocar `nextStateAfterSpeaking` ni disparar eventos hacia el micrófono.
   * `stopVoice()` también limpia `isPreviewPlaying = false` si se invoca cancelación o standby.

---

## 3. Interfaz Modular Compacta (`src/frontend/index.html`, `styles.css`, `app.js`)

1. **HTML (`src/frontend/index.html`, líneas 79–82):**
   * Reemplazar `<div id="slot-voice-volume" ...>` por `<div id="voice-volume-control" class="settings-volume-row" title="Volumen de voz de Akai">`:
     * `<button id="btn-voice-mute" type="button" aria-label="Silenciar o reactivar voz" aria-pressed="false">` con icono SVG altavoz (volumen activo / silenciado con `X` vía clases CSS).
     * `<input id="voice-volume-slider" type="range" min="0" max="100" step="1" value="100" aria-label="Volumen de voz de Akai">`.
     * `<span id="voice-volume-percent" aria-live="polite">100%</span>`.
2. **CSS (`src/frontend/styles.css`, alrededor de líneas 539–653):**
   * `.settings-volume-row`: `height: 26px; min-height: 26px; max-height: 26px; padding: 0 7px; border-radius: 8px;` con estética `.smoked-glass` oscura (`background: rgba(22, 10, 14, 0.72); border: 1px solid rgba(255, 60, 60, 0.28);`), `display: flex; align-items: center; gap: 6px;`.
   * `#btn-voice-mute`: botón `18×18 px`, sin fondo por defecto, color platino (`#E5E4E2`), estado `.is-muted` en rojo carmesí claro (`#FF7A8A` / `#D60B0B`).
   * `#voice-volume-slider`: `-webkit-appearance: none; flex: 1; min-width: 0; height: 4px; border-radius: 999px;`, pista con `background: linear-gradient(to right, #D60B0B var(--volume-pct, 100%), rgba(255, 255, 255, 0.16) var(--volume-pct, 100%));` y thumb circular de `11×11 px` blanco/platino con halo carmesí al hacer hover/focus. Estado `.is-muted` atenúa el relleno visual a gris/pista vacía.
   * `#voice-volume-percent`: `font-size: 0.64rem; font-variant-numeric: tabular-nums; min-width: 28px; text-align: right; color: var(--text-platinum);`.
   * Mantener coherencia en `#dock-container.dock-deep-focus` sin alterar `height: 196px` de `#settings-module`.
3. **Lógica JS (`src/frontend/app.js`):**
   * Estado en módulo: `currentVoiceVolume = 1.0`, `lastAudibleVoiceVolume = 1.0`, `cachedPreviewAudioB64 = null`, `volumeSyncPending = false`.
   * `window.setVoiceVolumeState(vol)`: normaliza `[0.0, 1.0]`, actualiza UI (`slider.value`, `--volume-pct`, `#voice-volume-percent`, icono mute) y aplica `viz.setVoiceVolume(vol)`.
   * Al recibir `input` en `#voice-volume-slider`: cálculo instantáneo `vol = Number(slider.value) / 100`, aplica `viz.setVoiceVolume(vol)` (`< 5 ms`), actualiza UI y `lastAudibleVoiceVolume` si `vol > 0`.
   * Al recibir `change` en `#voice-volume-slider`: persiste llamando `pywebview.api.set_voice_volume(vol)`; si `vol > 0` y Akai no está en `SPEAKING`, `LISTENING` ni `THINKING` (ni `viz.isAckPlaying` / `viz.isFinalPlaying`), obtiene/reutiliza la muestra RAM (`pywebview.api.get_volume_preview_audio()`) y ejecuta `viz.playVolumePreview(b64)`.
   * Al hacer clic en `#btn-voice-mute`: si `currentVoiceVolume > 0`, guarda `lastAudibleVoiceVolume = currentVoiceVolume`, aplica `0.0` (silenciando preview si sonaba) y persiste `0.0`; si `currentVoiceVolume <= 0`, restaura `lastAudibleVoiceVolume >= 0.20 ? lastAudibleVoiceVolume : 0.20`, actualiza UI/ganancia y persiste.
   * Sincronización inicial en `DOMContentLoaded`, `onVisualizerReady` (aplicando `currentVoiceVolume` apenas existe `viz`) y vía `on_dock_loaded` desde Python.

---

## 4. Backend, Sanitización y Persistencia (`src/backend/core.py`)

1. **Importación en `core.py` (línea 77):**
   * `from bootstrap import run_bootstrap, mark_onboarding_completed, load_config, update_config_atomic`
2. **Helper de saneamiento `sanitize_voice_volume(raw_value, apply_startup_floor=False)`:**
   * Convierte de forma segura (`float(raw_value)`); ante `TypeError`, `ValueError`, `NaN` o `Inf` registra `logging.warning` y usa `1.0`.
   * Acota a `[0.0, 1.0]` con redondeo `round(val, 2)`.
   * Si `apply_startup_floor` es `True` y el valor saneado es `<= 0.0`, retorna `0.20`.
3. **Carga e inicialización al arranque (`main()`, tras `run_bootstrap` en línea ~3360):**
   * Lee `cfg = load_config(repo_root=repo_root)`.
   * Calcula `current_voice_volume = sanitize_voice_volume(cfg.get("voice_volume", 1.0), apply_startup_floor=True)`.
   * Si el valor crudo en `cfg` difiere de `current_voice_volume` (por ej. era `0.0`, negativo, `> 1.0` o corrupto), invoca `update_config_atomic({"voice_volume": current_voice_volume}, repo_root=repo_root)` para sincronizar `config.json` desde el arranque.
   * En `on_dock_loaded()` (línea ~3465), inyecta `window.setVoiceVolumeState({current_voice_volume})` antes de cualquier locución inicial.
4. **Métodos IPC en `Api` (junto a `get_settings_panel_state`, líneas ~1666–1710):**
   * `get_settings_panel_state()`: añadir `"voice_volume": current_voice_volume`.
   * `get_voice_volume() -> float`: retorna `current_voice_volume`.
   * `set_voice_volume(volume: float) -> Dict[str, Any]`: sanea con `apply_startup_floor=False` (permite `0.0` en sesión), actualiza `current_voice_volume` y persiste con `update_config_atomic({"voice_volume": current_voice_volume}, repo_root=repo_root)`.
   * `get_volume_preview_audio() -> Dict[str, Any]`: toma una muestra fija/corta de `cached_acks_manager._ram_bank.get("general", [])` (o `select_ack("listo")` si existe) y retorna `{"ok": True, "audio": b64, "text": phrase}` sin red ni Edge-TTS.
