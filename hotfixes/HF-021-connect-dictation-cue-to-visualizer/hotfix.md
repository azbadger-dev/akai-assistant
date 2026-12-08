# Hotfix HF-021: Conexión reactiva del visualizador durante avisos de encadenamiento de dictado

- **Estado:** VERIFICADO
- **Fecha:** 2026-12-08
- **Archivos Afectados:** `src/frontend/app.js`, `src/backend/core.py`
- **Área:** Frontend / Backend IPC (Audio & Visualizer)

## 1. Síntoma o Requisito Express
Durante el dictado continuo por lotes (`Spec 026`), cuando el usuario supera el límite por segmento (`phrase_time_limit = 45s`), Akai reproduce el aviso vocal de encadenamiento (`dictation_pause`, ej. *"Un segundo, proceso esta parte para que sigas."*), pero la esfera 3D del visualizador no reacciona a la frecuencia de esa voz.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:** En `src/backend/audio_engine.py`, al alcanzar el límite del lote, se despacha `on_dictation_cue("dictation_pause", segment_idx, wait_for_finish=False, wait_previous_first=False)` —que inicia `playAkaiVoice(..., 'ack')` en modo `SPEAKING`— e inmediatamente después (< 2 ms) se invoca `on_dictation_state("processing", segment_idx)` para transcribir en paralelo. `window.setProcessing('PROCESANDO PARTE N...')` en `src/frontend/app.js` ejecutaba `applyVizState('THINKING')` sin verificar si `viz.isAckPlaying` seguía activo, sacando al visualizador de `SPEAKING` a `THINKING` (donde `visualizer.js::getAudioFrequencies()` retorna `{ bass: 0, mid: 0 }` y anula `noiseAmplitude`) y sobrescribiendo el texto del orbe antes de que el audio terminara. En paralelo, `on_dictation_state("processing", ...)` en `src/backend/core.py` sobrescribía `current_engine_status` y el icono del tray a `"THINKING"` mientras `_dictation_prompt_done_event` seguía pendiente.
- **Intervención:**
  1. En `src/frontend/app.js`: proteger el estado `SPEAKING` cuando `viz` tiene locución activa (`isAckPlaying || isFinalPlaying || duckingTimeout`) dentro de `setProcessing` y `setStreamingStatus`, encolando la actualización visual en `pendingThinkingUpdate` para aplicarla automáticamente en el callback `onFinished` al concluir el audio `ack`. Extraer `applyThinkingUI()` para eliminar duplicación y limpiar `pendingThinkingUpdate` en transiciones de ciclo (`setListening`, `setWaiting`, `setIdle`, `setTimeoutFeedback`, `stopAkaiVoice`, `collapseToTaskbar`, nuevo `playAkaiVoice`).
  2. En `src/backend/core.py`: en `on_dictation_state("processing", ...)`, preservar `current_engine_status = "SPEAKING"` y el estado del tray mientras `_dictation_prompt_done_event` no esté señalizado, sincronizando `tray_manager_instance.update_status(...)` al concluir el `ack` en `on_tts_finished("ack")`.

## 3. Tareas Atómicas
- [x] T1: Aplicar diferimiento no intrusivo de `THINKING` en `src/frontend/app.js` preservando `SPEAKING` durante locuciones activas `ack` / `dictation_pause`.
- [x] T2: Sincronizar `on_dictation_state("processing", ...)` y `on_tts_finished("ack")` en `src/backend/core.py` sin pisar `SPEAKING`.
- [x] T3: Auditoría técnica (`tools/qa_baseline.py --all --strict-tray --strict-reqs`) y verificación runtime de frecuencias/estado en WebView2 PyWebView.

## 4. Harness de Auditoría (QA Checklist)
- [x] `tools/qa_baseline.py --all --strict-tray --strict-reqs` = `PASS`.
- [x] Comprobación de que `dictation_pause` + `setProcessing('PROCESANDO PARTE 1...')` mantiene `viz.state === 'SPEAKING'` y reactividad `bass/mid > 0` durante todo el audio, transicionando a `THINKING` (`PROCESANDO PARTE 1...`) al finalizar el clip.
- [x] Cero excepciones o trazas de error en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`pythonw.exe`).
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (0% CPU en reposo).
- [x] Verificación de comando ejecutable en Git Bash.
