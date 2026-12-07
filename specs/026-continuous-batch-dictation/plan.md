# Plan Técnico — Spec 026: Dictado Continuo Encadenado por Lotes (Sin Límite de 45s)

## 1. Resumen Arquitectónico
Se evoluciona el pipeline de captura vocal *Half-Duplex* dentro de su arquitectura secuencial actual (`1` único hilo de audio, `0` dependencias nuevas, `0 MB` VRAM) tocando exactamente **5 archivos** acotados (`blueprints/config.blueprint.json`, `src/backend/bootstrap.py`, `src/backend/cached_acks.py`, `src/backend/audio_engine.py`, `src/backend/core.py` y ajuste menor de etiqueta en `src/frontend/app.js`).

```text
[Wake Word / Auto-Mic] ─► _listen_loop() (stream OpenWakeWord pausado)
                             │
                             ▼
             _record_and_transcribe() [Bucle Lote N = 1..M]
               ├── Abre sr.Microphone() (calibración 0.3s solo en N=1)
               ├── r.listen(timeout=10, phrase_time_limit=45)
               ├── Mide duración PCM: len(frame_data) / (sample_rate * sample_width)
               │
               ├── ¿duration < 44.5s? (Silencio natural 4.0s)
               │     └─► STT (Google) ─► Anexa a dictation_segments ─► Consolida " ".join ─► on_command()
               │
               └── ¿duration >= 44.5s? (Tope de ventana 45s)
                     ├─► Si cap alcanzado (max_dictation_segments > 0): consolida y envía
                     ├─► Dispara Track A 'dictation_pause' (<20ms RAM) + "PROCESANDO PARTE N..."
                     ├─► Ejecuta STT en paralelo y libera bytes crudos AudioData
                     ├─► Espera fin de 'dictation_pause' (defensivo) -> dispara 'dictation_resume'
                     ├─► Espera fin de 'dictation_resume' via Event on_tts_finished('ack')
                     └─► Actualiza "ESCUCHANDO (PARTE N+1)..." y reabre sr.Microphone()
```

## 2. Diseño por Componente

### 2.1. Configuración y Blueprint (`blueprints/config.blueprint.json`, `src/backend/bootstrap.py`, `src/backend/core.py`)
- **`blueprints/config.blueprint.json` & `src/backend/bootstrap.py`:** Añadir `"max_dictation_segments": 15` junto a `"voice_volume": 1.0` para migración automática no destructiva en instalaciones nuevas o existentes.
- **`src/backend/core.py` (`sanitize_max_dictation_segments`):**
  - Validar valor leído de `config.json`: rechazar `bool`, `None`, negativos, strings no numéricos y no finitos, saneando a `15` con `logging.warning`.
  - Aceptar `0` (ilimitado) o entero positivo `>= 1`.

### 2.2. Banco Pre-Cacheado Catalina en RAM (`src/backend/cached_acks.py`)
- Extender `ACK_CATALOG` manteniendo intactas `"general"`, `"search"` y `"reasoning"`, e incorporando 3 categorías de dictado (`3` frases cada una = `9` MP3 adicionales, total `24` archivos en `assets/cached_acks/`):
  - `"dictation_pause"`:
    - `"Un segundo, proceso esta parte para que sigas."`
    - `"Dame un momento, guardo esto y continuamos."`
    - `"Pausa un instante, proceso este bloque y seguimos."`
  - `"dictation_resume"`:
    - `"Listo, continúa."`
    - `"Listo, sigue."`
    - `"Te escucho, continúa."`
  - `"dictation_retry"`:
    - `"No alcancé a captar esa parte, continúa."`
    - `"Disculpa, no entendí ese bloque, puedes repetirlo."`
    - `"Se cortó esa última parte, continúa por favor."`
- Calcular dinámicamente el total esperado en `CachedAcksManager.__init__` y `load_to_ram()` (`total_expected = sum(len(v) for v in ACK_CATALOG.values())`).
- Añadir `select_dictation_cue(cue_type: str) -> Tuple[str, str]` en `< 0.1 ms` con degradación segura `(fallback_phrase, "")` si aún no estuviera en disco.
- Mantener `select_ack()` estrictamente acotado a `"general" | "search" | "reasoning"`.

### 2.3. Motor de Audio Encadenado (`src/backend/audio_engine.py`)
- Extender `AudioEngine.__init__` con parámetros opcionales retrocompatibles:
  - `max_dictation_segments: int = 15`
  - `phrase_time_limit: float = 45.0`
  - `on_dictation_cue_callback=None` (`(cue_type: str, segment_idx: int, wait_for_finish: bool, wait_previous_first: bool) -> None`)
  - `on_dictation_state_callback=None` (`(phase: str, segment_idx: int) -> None`)
- Añadir método utilitario `_compute_audio_duration(audio_data) -> float` leyendo `len(audio_data.frame_data) / float(audio_data.sample_rate * audio_data.sample_width)` (con guardas `<= 0`).
- Refactorizar `_record_and_transcribe()` con helper interno `_capture_and_transcribe_batch(...)`:
  - Calibración acústica (`adjust_for_ambient_noise(..., duration=0.3)` + piso `max(600.0, thr * 1.35)`) ejecutada **solo en el primer intento** del turno y reutilizada en lotes `2..N` para evitar comer la primera sílaba tras *"Listo, continúa."*.
  - Cierra `sr.Microphone()` al terminar cada `r.listen()` y **antes** de transcribir o reproducir avisos de transición (evita overflows y auto-captura de voz de Akai).
  - Si `duration >= self.phrase_time_limit - 0.5` y el tope permite continuar:
    - Invoca `on_dictation_cue_callback("dictation_pause", segment_idx, wait_for_finish=False, wait_previous_first=False)` antes de `r.recognize_google()`.
    - Invoca `on_dictation_state_callback("processing", segment_idx)`.
  - Si el lote concluye con texto válido:
    - Silencio (`duration < self.phrase_time_limit - 0.5`): anexa a `dictation_segments` y consolida.
    - Tope (`duration >= self.phrase_time_limit - 0.5`): anexa a `dictation_segments`; si `max_dictation_segments > 0` y `len >= max`, consolida con motivo `max_limit`; de lo contrario espera cierre limpio del aviso de pausa, dispara `dictation_resume` con `wait_for_finish=True`, notifica estado `"listening"` para `segment_idx + 1` y continúa bucle.
  - Si `WaitTimeoutError`:
    - Si `dictation_segments` no está vacío -> consolida `1..N` (`close_reason="timeout"`).
    - Si está vacío (`segment_idx == 1`) -> `self.on_timeout()` estándar.
  - Si `UnknownValueError` / error STT transitorio:
    - Si `dictation_segments` no está vacío y `retry_used_for_current == False`: marca `retry_used_for_current = True`, reproduce `"dictation_retry"` (`wait_for_finish=True`), notifica `"listening_retry"` y reintenta ese mismo `segment_idx` `1` sola vez.
    - Si ya usó su `1` reintento -> conserva `1..N-1` y consolida (`close_reason="stt_fallback"`).
    - Si está vacío (`segment_idx == 1`) -> `self.on_timeout()` estándar.
  - Si `self._abort_listen.is_set()`: purga `dictation_segments.clear()` de inmediato y retorna `None`.
  - Para `seg_count >= 2`: registra métrica en `logger.info(...)` (`seg_count`, `len(consolidated)`, `close_reason`).

### 2.4. Orquestación Backend & Feedback UI (`src/backend/core.py`, `src/frontend/app.js`)
- En `src/backend/core.py`:
  - Añadir `_dictation_prompt_done_event = threading.Event()` (inicialmente `.set()`).
  - En `AkaiApi.on_tts_finished(audio_type)`: si `audio_type == "ack"`, invocar `_dictation_prompt_done_event.set()`.
  - Añadir `_wait_dictation_prompt_or_abort(timeout_sec: float = 4.5)` que espera en slices de `0.05 s` verificando `_dictation_prompt_done_event.is_set()` o `audio_engine_instance._abort_listen.is_set()`.
  - Implementar `on_dictation_cue(cue_type, segment_idx, wait_for_finish=False, wait_previous_first=False)` enviando `window.playAkaiVoice(b64, orb_text, null, false, 'ack')` (Track A seguro, nunca sobrescribe *Replay*, funciona también con volumen `0%`).
  - Implementar `on_dictation_state(phase, segment_idx)` actualizando `current_engine_status`, `tray_manager_instance.update_status(...)` y `window.setListening(segment_idx, is_retry)` / `window.setProcessing(...)`.
  - Mantener `is_processing_locked = True` desde `on_wake_word_detected` / `trigger_auto_mic` durante todo el ciclo multi-lote, liberándolo limpiamente en `abort_recording` / `on_timeout` / `on_tts_finished('final')`.
- En `src/frontend/app.js`:
  - Actualizar `window.setListening = function(segmentIndex = 1, isRetry = false)` de forma retrocompatible:
    - `segmentIndex <= 1`: `'ESCUCHANDO...'` / `'Escuchando...'`.
    - `segmentIndex >= 2`: `'ESCUCHANDO (PARTE N)...'` o `'ESCUCHANDO (REINTENTO N)...'` y estado en panel `'Escuchando parte N...'` / `'Reintentando parte N...'`.

## 3. Riesgos y Mitigaciones
- **Riesgo 1: Bloqueo del hilo de audio si PyWebView no confirma `on_tts_finished('ack')`.**
  - *Mitigación:* Timeout defensivo acotado (`4.5 s` en `resume`/`retry`, `3.5 s` para pausa previa) con chequeo de `_abort_listen` cada `50 ms`.
- **Riesgo 2: Sobrescritura accidental del botón *Replay* (Spec 025) por avisos de dictado.**
  - *Mitigación:* Todos los avisos usan `audioType='ack'`, que `app.js` excluye explícitamente de `lastSpokenAudioB64`.
- **Riesgo 3: Regresión en comandos cortos normales (`< 44.5 s`).**
  - *Mitigación:* En `segment_idx == 1` con `duration < phrase_time_limit - 0.5`, cero avisos de transición y flujo idéntico al previo (`on_processing()` + retorno directo).
