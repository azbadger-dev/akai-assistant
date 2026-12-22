# Testing Checklist — Spec 028 (`Media Auto-Pause & Ducking`)

> **Veredicto QA:** **PASS (8/8 — 100%)**  
> **Métricas observadas:** `warmup()` WinRT `~708–856 ms` | `acquire_hold` ruta caliente `21.0–22.4 ms` (ducking) / `50.7–53.6 ms` (híbrido GSMTC + ducking) | Core Audio `eRender` `1.0 -> 0.15 -> 0.433 -> 1.0` (~300 ms fade-in, árbol PID excluido, cambio manual `0.62` respetado) | PyWebView real `#settings-module` `210 × 212 px`, `#right-column` `531 px`, `#auto-pause-control` `26 px`, switches `19 × 19 px`, `0 px` recorte inferior.

## Paso 1 Obligatorio — Baseline Zero-Bloatware y Reglas Protegidas
- [x] **QA-01 (Baseline & Archivos Protegidos):** Ejecutar `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs` y validar que retorna `PASS` (exit code `0`) con `src/backend/tray_manager.py` y `requirements.txt` intactos (`git diff` vacío).

## Pruebas Funcionales Backend (GSMTC + Core Audio Ducking)
- [x] **QA-02 (Pausa y Reanudación GSMTC selectiva):** Con reproductor GSMTC activo (`PlaybackStatus == Playing`, ej. Spotify o Edge/Chrome YouTube), verificar que `acquire_hold("listening")` pasa la sesión a `Paused`, y `release_hold("turn_complete")` la devuelve a `Playing`.
- [x] **QA-03 (Memoria estricta con sesión ya pausada y cambio manual):**
  - Si GSMTC estaba `Paused` antes de `acquire_hold`, `release_hold` **no** debe darle Play.
  - Si el usuario reanuda manualmente durante el hold, `release_hold` no debe generar error ni revertir.
- [x] **QA-04 (Audio Ducking Core Audio `eRender`, `0.15` y Fade-In ~300 ms):** Con sesión de audio no-GSMTC activa (`AudioSessionStateActive == 1`, `peak > 0.0002`, fuera del árbol PID de Akai), verificar que `acquire_hold` atenúa el `ISimpleAudioVolume` a `orig_vol * 0.15` (sin atenuar `msedgewebview2.exe` hijo de Akai ni `FxSound`) y `release_hold` restaura suavemente al volumen original (`~300 ms`), respetando si el usuario movió el volumen manualmente en el mezclador.

## Pruebas de Máquina de Estados del Ciclo de Voz
- [x] **QA-05 (Ciclo completo con Deep Brain Thinking):** Verificar en runtime/logs de `core.py` la secuencia exacta:
  1. Wake Word / `wake_up_to_listening` -> `acquire_hold("listening")`
  2. `ack` TTS suena con media retenida -> `on_tts_finished("ack")` -> `release_hold("thinking")` (música vuelve a sonar mientras Deep Brain procesa)
  3. Despacho de respuesta final -> `acquire_hold("speaking_final")`
  4. `on_tts_finished("final")` con `espera_respuesta=False` -> `release_hold("turn_complete")`.
- [x] **QA-06 (Conversación encadenada `espera_respuesta=True`, sin-ACK, Replay, Startup y Cortes):**
  - Si `last_espera_respuesta == True` tras locución final -> retención sigue activa hasta la respuesta del usuario y su posterior `ack -> release("thinking")`.
  - Si un turno va a Deep Brain sin `ack` -> libera en `thinking_no_ack` antes de `send_instruction`.
  - En `set_replay_state(True/False)`, `startup`, `onboarding`, `on_timeout()`, `request_standby()` y `standby_completed()` -> pausa al hablar y libera limpiamente sin quedar atascada.

## Pruebas Visuales en PyWebView y Persistencia
- [x] **QA-07 (Panel Ajustes Página 2 Unificado en PyWebView real):** Abrir `#dock-container` + panel `⚙`, navegar a Página 2 (`210 × 212 px` / `#right-column` `531 px`, `0 px` de recorte inferior), comprobar que `#auto-pause-control` (`26 px`) muestra a la izquierda `[⏸]` + **`Auto-pausa`** (misma alineación que Página 1) y a la derecha los **2 botones cuadrados** (**micrófono** `#btn-mic-lock-toggle` y **altavoz** `#btn-media-lock-toggle`); además verificar visualmente:
  - Con 2 activos o 1 activo -> la fila permanece encendida y solo se atenúa el switch apagado (`.is-disabled`).
  - Con ambos apagados -> toda la fila pasa a atenuada (`.is-all-disabled`).
- [x] **QA-08 (Conmutación en caliente y persistencia en `config.json`):** Pulsar los switches `#btn-media-lock-toggle` y `#btn-mic-lock-toggle` en Página 2 mientras hay retención activa -> `#btn-media-lock-toggle` libera el audio de inmediato, cambia `aria-pressed`, escribe `"media_auto_pause_enabled": false` en `config.json` y `"mic_in_use_lock_enabled"` respectivamente, persiste tras recarga/reinicio (restaurando ambos a `true` al final) y mantiene limpio `scratch/`.
