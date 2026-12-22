# Plan Técnico — Spec 025: Repetición Instantánea del Último Audio de Akai (Botón Replay)

## 1. Visión General de Arquitectura
La solución reemplaza la tarjeta placeholder `#slot-voice-replay` en `#settings-module` por el botón interactivo `#btn-voice-replay` (`26 px`), respaldado por una **ranura única sobrescribible en RAM** (`lastSpokenAudioB64` en `app.js`, alimentada únicamente por locuciones sustantivas emitidas en `window.playAkaiVoice`) y un canal de reproducción en `AkaiVisualizer` (`visualizer.js`) que reutiliza el grafo Web Audio existente (`finalAudio -> finalGainNode -> analyser -> masterVoiceGainNode -> destination`) sin red, sin Edge-TTS y sin consumir tokens.

### Alcance de Archivos (5 archivos en 1 subsistema Audio/Dock UI — SDD Lite)
1. `src/frontend/index.html` (líneas 95–98): sustitución de `#slot-voice-replay` por `<button id="btn-voice-replay" ...>`.
2. `src/frontend/styles.css` (después de `.settings-volume-row` / bloque `#settings-future-slots`): estilos *smoked-glass* para los 4 estados (`empty`, `ready`, `playing`, `busy`) conservando `26 px` exactos.
3. `src/frontend/visualizer.js` (constructor + `playBase64Audio` + nuevos `playReplayAudio`/`stopReplayAudio` + `stopVoice` + helper compartido `_b64ToObjectUrl`): reproducción/parada aislada del *Replay* con pre-fader 3D orb + respeto a `masterVoiceGainNode`, interrumpiendo `isPreviewPlaying` si estuviera activo y cediendo prioridad ante una locución real.
4. `src/frontend/app.js` (estado `lastSpokenAudioB64` / `isReplayPlaying`, `refreshReplayButtonUI()`, captura selectiva en `playAkaiVoice`, toggle inteligente + auto-unmute en click, `stopAkaiVoice`, sincronización con `syncSettingsStatusIndicator` y backend IPC).
5. `src/backend/core.py` (estado global `is_replay_playing`, `AkaiApi.set_replay_state(active)` para candado Wake Word `is_processing_locked` y estado de bandeja, limpieza defensiva en `on_wake_word_detected`, `on_command_detected`, `request_standby`, `standby_completed`, `on_tts_finished`).

> **Invariante estricto:** `src/backend/tray_manager.py` NO se modifica en absoluto (`--strict-tray`).

---

## 2. Diseño Detallado por Capa

### 2.1. Ranura Única en RAM (`Single-Slot Overwrite`) y Filtro de Locuciones (`src/frontend/app.js`)
- En `app.js`:
  - `let lastSpokenAudioB64 = null;`
  - `let isReplayPlaying = false;`
  - `let replaySessionToken = 0;` (prevención de carreras entre doble clic rápido o parada/reemplazo).
- Dentro de `window.playAkaiVoice(b64Audio, textoOrbe, moduloIzquierdo, esperaRespuesta, audioType)`:
  - Solo cuando `typeof b64Audio === 'string' && b64Audio.length > 0` y `audioType === 'final' || audioType === 'startup' || audioType === 'onboarding'`:
    - `lastSpokenAudioB64 = b64Audio;` (sobrescribe y libera la referencia previa al instante; cero arrays, cero disco).
  - Si `audioType === 'ack'` (Track A en RAM), `lastSpokenAudioB64` NO se toca.
  - Si `isReplayPlaying` estaba activo al llegar un `playAkaiVoice` real, se limpia `isReplayPlaying = false` antes de reproducir la nueva locución.
- `viz.playVolumePreview(...)` tampoco llama a `playAkaiVoice`, por lo que las muestras de calibración del slider jamás sobrescriben `lastSpokenAudioB64`.

### 2.2. Botón `#btn-voice-replay` y Máquina de 4 Estados (`src/frontend/index.html`, `styles.css`, `app.js`)
- Estructura HTML (`26 px`, simétrica a `#btn-open-live-console`):
  - `<button id="btn-voice-replay" class="settings-slot-btn settings-replay-btn is-empty" type="button" disabled aria-pressed="false" title="Sin locución reciente para repetir">`
  - Contenedor izquierdo `.settings-slot-left` con doble icono SVG (`icon-replay` estilo `↺` + `icon-replay-stop` cuadrado compacto visible solo en `.is-playing`) + `<span class="settings-slot-title">Repetir audio</span>`.
  - Chip derecho `<span id="voice-replay-badge" class="settings-slot-action">Sin audio</span>`.
- Estados CSS y UI calculados por `refreshReplayButtonUI()`:
  1. **`.is-empty` (`!lastSpokenAudioB64` y no está reproduciendo):** `disabled = true`, aspecto atenuado punteado/sutil, chip `"Sin audio"`.
  2. **`.is-playing` (`isReplayPlaying === true`):** `disabled = false`, `aria-pressed="true"`, fondo/borde carmesí `#D60B0B` destacado + pulso suave no invasivo, icono stop, chip `"Detener"`.
  3. **`.is-busy` (Akai en `LISTENING`, `THINKING`, `REASONING_HIGH`, o `SPEAKING` real no-preview/no-replay):** `disabled = true`, opacidad reducida coherente, chip `"Ocupado"`.
  4. **`.is-ready` (`lastSpokenAudioB64` presente, idle/WAITING/FALLBACK o solo preview):** `disabled = false`, aspecto `.settings-slot-btn` estándar, chip `"Listo"`.
- Dimensiones: `height: 26px; min-height: 26px; max-height: 26px;` garantizando que `#settings-module` permanezca en `210 × 196 px` sin desplazar el Dock (`0 px`).

### 2.3. Auto-Reactivación desde Mute (`RF-8`) y Toggle Replay (`RF-5`, `RF-6`, `RF-7`)
- Al hacer clic en `#btn-voice-replay`:
  - `e.stopPropagation();`
  - Guard de doble pulsación rápida (`< 80 ms` o durante transición): no lanza `play()` concurrente.
  - **Si `isReplayPlaying === true`:** llama `stopReplayPlayback()` -> detiene `viz.stopReplayAudio(true)`, limpia `isReplayPlaying = false`, restaura estado visual (`WAITING` / `FALLBACK` sin borrar `#status-orb-text` ni tocar el panel izquierdo), notifica `window.pywebview.api.set_replay_state(false)`, y actualiza `refreshReplayButtonUI()`.
  - **Si `isReplayPlaying === false`:**
    - Verifica `!lastSpokenAudioB64 || isAkaiBusyForReplay()` → retorna sin hacer nada.
    - **Auto-Unmute (`RF-8`):** Si `currentVoiceVolume <= 0`:
      - Determina `restoreVol = (hasAudibleVoiceHistory && lastAudibleVoiceVolume > 0) ? lastAudibleVoiceVolume : 0.20;`
      - Marca `hasUserAdjustedVolume = true;` y llama `await commitVoiceVolume(restoreVol, false)` (sin disparar la muestra breve de calibración del slider para no competir con el *Replay*).
    - Marca `isReplayPlaying = true`, asigna `const token = ++replaySessionToken`, actualiza UI (`syncSettingsStatusIndicator('SPEAKING', 'Hablando...')`, **sin** sobreescribir `#status-orb-text` ni llamar `setSplitView`/`clearSplitView`), solicita `set_replay_state(true)` al backend para activar el candado Wake Word (`is_processing_locked = True`), e invoca `viz.playReplayAudio(lastSpokenAudioB64, onReplayEnded)`.
    - Al concluir (`onReplayEnded`), solo si `token === replaySessionToken` y `isReplayPlaying`: marca `isReplayPlaying = false`, restaura `desiredVizState = 'WAITING'`, `syncSettingsStatusIndicator('WAITING', 'En espera')`, notifica `set_replay_state(false)` al backend, y refresca el botón (`Listo`) sin abrir el micrófono (`espera_respuesta = false`).

### 2.4. Pipeline Web Audio en `src/frontend/visualizer.js`
- Extraer helper `_b64ToObjectUrl(b64Audio)` para reutilizar la conversión Base64 → `Blob('audio/mp3')` → `ObjectURL` (usado en `_playAckAudio`, `_playFinalAudio`, `playVolumePreview` y `playReplayAudio`).
- En `constructor`: inicializar `this.isReplayPlaying = false;`, `this._replayCleanup = null;`, `this.replayReturnState = 'WAITING';`.
- `playBase64Audio(...)`: si `this.isReplayPlaying || this._replayCleanup`, llamar `this.stopReplayAudio(false)` antes de reproducir `ack` o `final`.
- `playReplayAudio(b64Audio, onFinished)`:
  - `this.initAudio()`, resume `audioCtx` si `suspended`.
  - Si `this.isPreviewPlaying || this._previewCleanup`, llamar `this.stopPreviewAudio(false)`.
  - Si ya había `this._replayCleanup`, limpiarlo con `false`.
  - Guard si `this.isAckPlaying || this.isFinalPlaying || this.duckingTimeout`: no pisa locución real, llama `onFinished()` y retorna.
  - Captura `this.replayReturnState = (this.state && this.state !== 'SPEAKING') ? this.state : 'WAITING'`.
  - Configura `targetAudio = this.finalAudio || this.audioElement`, `this.finalGainNode.gain` en `1.0`, `this.isReplayPlaying = true`, listeners `ended`/`error` idempotentes, `this.setState('SPEAKING', { espera_respuesta: false })`, `targetAudio.play()`.
- `stopReplayAudio(restoreState = true)`: detiene y rebobina `targetAudio`, limpia listeners, revoca `ObjectURL`, restablece `this.isReplayPlaying = false`, y si `restoreState` y no hay `ack`/`final`/`ducking` activos, restaura `replayReturnState`.
- `stopVoice()`: llama también `this.stopReplayAudio(false)` antes de parar `finalAudio`.

### 2.5. Coordinación Wake Word Lock & Ciclo de Vida (`src/backend/core.py`)
- Variables globales junto a `current_voice_volume`: `is_replay_playing: bool = False`.
- Nuevo método en `AkaiApi`:
  ```python
  def set_replay_state(self, active: bool) -> Dict[str, Any]:
  ```
  - Si `active` es `True`:
    - Si `is_standby` o `current_engine_status in ("LISTENING", "THINKING", "REASONING_HIGH")` o (`current_engine_status == "SPEAKING"` and not `is_replay_playing`): rechaza con `{"ok": False, "reason": "busy"}` sin alterar estado.
    - Marca `is_replay_playing = True`, `current_engine_status = "SPEAKING"`.
    - Bloquea Wake Word mientras suena (`if audio_engine_instance: audio_engine_instance.is_processing_locked = True`).
    - Actualiza icono de bandeja vía `tray_manager_instance.update_status("SPEAKING")` (sin tocar `tray_manager.py`).
    - Retorna `{"ok": True, "replay_active": True}`.
  - Si `active` es `False`:
    - Solo si estaba en `is_replay_playing` (o como liberación idempotente cuando no hay locución real):
      - `was_replay = is_replay_playing`
      - `is_replay_playing = False`
      - Si `was_replay`:
        - Libera candado Wake Word (`if audio_engine_instance: audio_engine_instance.is_processing_locked = False`) — **sin** llamar `trigger_auto_mic()`.
        - Si `current_engine_status == "SPEAKING"`: restaura `current_engine_status = "STANDBY" if is_standby else ("FALLBACK" if is_audio_fallback else "WAITING")`.
        - Si `tray_manager_instance`: `tray_manager_instance.update_status("STANDBY" if is_standby else "LISTENING")`.
    - Retorna `{"ok": True, "replay_active": False}`.
- Limpieza defensiva `is_replay_playing = False` en `on_wake_word_detected()`, `on_command_detected()`, `request_standby()`, `standby_completed()` y `on_tts_finished()`.
- Incluir `"replay_active": bool(is_replay_playing)` en `get_settings_panel_state()`.

---

## 3. Verificación y Criterios QA
1. Baseline obligatorio: `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray` -> `VEREDICTO: PASS`.
2. Geometría: `#settings-module` en `210 × 196 px`, `#btn-voice-replay` en `26 px` de alto, desplazamiento Dock = `0 px`.
3. Validación funcional E2E en PyWebView: ranura vacía al arranque (`Sin audio`), captura en `'startup'` / `'final'` / `'onboarding'`, no sobrescritura con `'ack'` ni `playVolumePreview`, reproducción `< 20 ms` con orb 3D reactivo y texto/panel intactos, toggle Stop en vivo, auto-unmute desde `0%` a último volumen / `20%` persistido en `config.json`, `is_processing_locked = True` durante Replay y `False` al terminar sin abrir micrófono.
