# Tareas — Spec 026: Dictado Continuo Encadenado por Lotes (Sin Límite de 45s)

## Tareas de Implementación

- [x] **T1. Configuración y Blueprint (`max_dictation_segments`)**
  - **Archivos:** `blueprints/config.blueprint.json`, `src/backend/bootstrap.py`, `src/backend/core.py`
  - **Detalle:** Agregar `"max_dictation_segments": 15` en `blueprints/config.blueprint.json` y en el diccionario de respaldo de `load_config()` en `src/backend/bootstrap.py` (~líneas 600–606). Añadir `sanitize_max_dictation_segments()` en `src/backend/core.py` (validando `bool`, `None`, negativos, strings inválidos y aceptando `0` como ilimitado) y leerlo en el arranque antes de instanciar `AudioEngine`.
  - **Criterio de aceptación:** `ensure_bootstrapped()` migra `config.json` con `"max_dictation_segments": 15` sin perder datos existentes; valores corruptos en `config.json` se sanean a `15` con advertencia en log y `0` se preserva como ilimitado.

- [x] **T2. Banco Pre-Cacheado en RAM de Avisos de Dictado con Catalina (`src/backend/cached_acks.py`)**
  - **Archivos:** `src/backend/cached_acks.py`, `assets/cached_acks/`
  - **Detalle:** Extender `ACK_CATALOG` con `"dictation_pause"` (3 frases), `"dictation_resume"` (3 frases) y `"dictation_retry"` (3 frases) manteniendo `es-CL-CatalinaNeural` y `xml:lang='es-ES'`. Actualizar `CachedAcksManager.__init__` y `load_to_ram()` para calcular dinámicamente el total esperado (`24`), añadir `select_dictation_cue(cue_type: str)` en `< 0.1 ms`, y verificar que `select_ack()` siga usando exclusivamente `"general" | "search" | "reasoning"`. Pre-sintetizar en disco los `9` nuevos MP3 en `assets/cached_acks/` (total `24/24`).
  - **Criterio de aceptación:** `CachedAcksManager.ensure_catalog_synthesized()` + `load_to_ram()` cargan `24/24` acuses en RAM con huella acotada y `select_dictation_cue()` retorna Base64 válido en `< 20 ms`.

- [x] **T3. Bucle de Dictado Continuo Encadenado por Lotes en `AudioEngine` (`src/backend/audio_engine.py`)**
  - **Archivos:** `src/backend/audio_engine.py`
  - **Detalle:** Incorporar `max_dictation_segments`, `phrase_time_limit`, `on_dictation_cue_callback` y `on_dictation_state_callback` en `AudioEngine.__init__`. Implementar `_compute_audio_duration()` desde PCM, dividir `_record_and_transcribe()` con `_capture_and_transcribe_batch()` cerrando `sr.Microphone()` entre lotes y calibrando ambiente solo una vez por turno. Implementar bucle encadenado por tope (`duration >= phrase_time_limit - 0.5`), consolidación en silencio/timeout/límite máximo, `1` único reintento ante fallo STT con segmentos previos, purga inmediata en `abort_recording()`, y log estructurado para dictados de `>= 2` lotes.
  - **Criterio de aceptación:** Lote corto (`< 44.5s`) sigue idéntico sin avisos; cortes a `45s` encadenan lotes en RAM en un único hilo secuencial; aborto purga `dictation_segments`; `Timeout` y `stt_fallback` conservan los lotes previos.

- [x] **T4. Orquestación Sincronizada y Estados Visuales de Lote (`src/backend/core.py`, `src/frontend/app.js`)**
  - **Archivos:** `src/backend/core.py`, `src/frontend/app.js`
  - **Detalle:** Añadir `_dictation_prompt_done_event` en `core.py`, activarlo en `AkaiApi.on_tts_finished("ack")`, implementar `on_dictation_cue` (Track A `'ack'` con espera defensiva abortable `<= 4.5s`) y `on_dictation_state`, conectar ambos al instanciar `AudioEngine` junto a `max_dictation_segments`, y asegurar que `window.setListening(segmentIndex = 1, isRetry = false)` en `app.js` muestre `ESCUCHANDO (PARTE N)...` / `ESCUCHANDO (REINTENTO N)...` manteniendo intacta la geometría y la exclusión de Track A en Replay.
  - **Criterio de aceptación:** Los avisos suenan en Web Audio como Track A sin pisar `lastSpokenAudioB64`, el micrófono nunca reabre mientras Akai habla el aviso, la UI refleja `PROCESANDO PARTE N...` y `ESCUCHANDO (PARTE N+1)...`, y `qa_baseline.py --check-compile` pasa sin errores.
