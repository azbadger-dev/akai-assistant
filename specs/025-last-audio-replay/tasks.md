# Tareas Atómicas — Spec 025: Repetición Instantánea del Último Audio de Akai (Botón Replay)

> **Alcance:** 5 archivos (`src/backend/core.py`, `src/frontend/visualizer.js`, `src/frontend/index.html`, `src/frontend/styles.css`, `src/frontend/app.js`). `src/backend/tray_manager.py` **no** debe modificarse.

- [x] **T1 — Backend Replay Lock & Estado Operativo (`src/backend/core.py`)**
  - Declarar `is_replay_playing: bool = False` junto a las variables de estado global (~línea 900).
  - Exponer `"replay_active": bool(is_replay_playing)` dentro de `AkaiApi.get_settings_panel_state()` (~línea 1707).
  - Implementar `AkaiApi.set_replay_state(self, active: bool) -> Dict[str, Any]` (cerca de `set_voice_volume` / `get_volume_preview_audio`, ~línea 1751):
    - Al activar (`True`): validar que no esté ocupado (`LISTENING`, `THINKING`, `REASONING_HIGH`, `STANDBY`, ni `SPEAKING` ajeno), activar `is_replay_playing = True`, `current_engine_status = "SPEAKING"`, `audio_engine_instance.is_processing_locked = True` y `tray_manager_instance.update_status("SPEAKING")`.
    - Al desactivar (`False`): limpiar `is_replay_playing = False`, liberar `is_processing_locked = False` sin activar `trigger_auto_mic()`, y restaurar `current_engine_status` (`STANDBY` / `FALLBACK` / `WAITING`) y bandeja si venía de replay.
  - Limpiar `is_replay_playing = False` de forma defensiva en `on_wake_word_detected()`, `on_command_detected()`, `request_standby()`, `standby_completed()` y `on_tts_finished()`.
  - Validar sintaxis con `./.venv/Scripts/python.exe tools/qa_baseline.py --check-compile`.

- [x] **T2 — Canal Web Audio Replay en Visualizador 3D (`src/frontend/visualizer.js`)**
  - Extraer un método auxiliar `_b64ToObjectUrl(b64Audio)` para eliminar duplicación entre `_playAckAudio`, `_playFinalAudio`, `playVolumePreview` y `playReplayAudio`.
  - Añadir estado `this.isReplayPlaying = false`, `this._replayCleanup = null` y `this.replayReturnState = 'WAITING'` en el `constructor`.
  - Actualizar `playBase64Audio(...)` para detener cualquier replay activo (`stopReplayAudio(false)`) antes de reproducir `ack` o `final`, y actualizar `stopVoice()` para llamar también a `stopReplayAudio(false)`.
  - Implementar `playReplayAudio(b64Audio, onFinished)` y `stopReplayAudio(restoreState = true)` enrutando por `this.finalAudio -> this.finalGainNode -> this.analyser -> this.masterVoiceGainNode -> destination` (respetando el volumen y manteniendo el orbe 3D pre-fader reactivo), deteniendo antes cualquier `isPreviewPlaying` y devolviendo el estado a `replayReturnState` (`WAITING`) sin activar `LISTENING`.
  - Verificar sintaxis JS con `node --check src/frontend/visualizer.js` (si `node` está disponible) o parser PyWebView.

- [x] **T3 — Botón Simétrico `#btn-voice-replay` y Estilos *Smoked-Glass* (`src/frontend/index.html`, `src/frontend/styles.css`)**
  - En `src/frontend/index.html` (líneas 95–98): reemplazar `<div id="slot-voice-replay" ...>` por `<button id="btn-voice-replay" class="settings-slot-btn settings-replay-btn is-empty" type="button" disabled aria-pressed="false" title="Sin locución reciente para repetir">` con doble icono SVG (`icon-replay` `↺` + `icon-replay-stop`), `<span class="settings-slot-title">Repetir audio</span>` y `<span id="voice-replay-badge" class="settings-slot-action">Sin audio</span>`.
  - En `src/frontend/styles.css` (junto a `.settings-slot-btn` / `.settings-volume-row`, ~líneas 650–710): estilizar `.settings-replay-btn` y sus 4 estados (`.is-empty`, `.is-ready`, `.is-playing`, `.is-busy`) conservando `height: 26px; min-height: 26px; max-height: 26px;` y preservando `#settings-module` en `210 × 196 px` sin desplazar el Dock.

- [x] **T4 — Ranura Única `lastSpokenAudioB64`, Auto-Unmute y Controlador Replay (`src/frontend/app.js`)**
  - Declarar `lastSpokenAudioB64 = null`, `isReplayPlaying = false` y `replaySessionToken = 0` (~línea 24).
  - En `window.playAkaiVoice(...)` (~línea 634): almacenar `lastSpokenAudioB64 = b64Audio` únicamente cuando `b64Audio` no sea vacío y `audioType` sea `'final'`, `'startup'` u `'onboarding'` (excluyendo `'ack'`). Si `isReplayPlaying` estaba activo, cerrarlo limpiamente antes.
  - Implementar `isAkaiBusyForReplay()`, `refreshReplayButtonUI()`, `stopReplayPlayback(options)` y `startReplayPlayback()`:
    - Hookear `refreshReplayButtonUI()` dentro de `syncSettingsStatusIndicator()`, `applyVizState()`, `playAkaiVoice()`, `stopAkaiVoice()` y `DOMContentLoaded`.
    - Al pulsar `#btn-voice-replay`: toggle Stop si ya está reproduciendo; si está Mute (`currentVoiceVolume <= 0`), restaurar automáticamente al último volumen audible (o `0.20`) llamando `await commitVoiceVolume(restoreVol, false)` y actualizar UI + `config.json` antes de reproducir; iniciar `viz.playReplayAudio(...)` junto a `window.pywebview.api.set_replay_state(true)` con protección anti-doble-clic y rollback seguro ante error o estado ocupado.
    - Al detener por `stopAkaiVoice()` (Standby, Wake Word, cierre de emergencia) o al finalizar naturalmente el audio: limpiar `isReplayPlaying = false`, restaurar estado visual (`WAITING` / `FALLBACK`) sin modificar `#status-orb-text` ni el módulo izquierdo, notificar `set_replay_state(false)` y refrescar `#btn-voice-replay`.

- [x] **T5 — Verificación Integral Pre-QA (`tools/qa_baseline.py`)**
  - Ejecutar `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray` y verificar sintaxis JS/HTML/CSS y cero archivos residuales antes de entregar a revisión (`Fase 4`).
