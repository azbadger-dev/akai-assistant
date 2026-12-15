# Hotfix HF-027: Deduplicación por Grupo/PID y Restauración Resiliente en Audio Ducking

- **Estado:** VERIFICADO
- **Fecha:** 2026-12-14
- **Archivos Afectados:** `src/backend/media_controller.py`, `tests/test_media_controller_ducking.py`
- **Área:** Audio / Backend (Win32 Core Audio `eRender`)

## 1. Síntoma o Requisito Express
Al jugar un título DirectSound/XAudio2 (`ACBSP.exe`, Assassin's Creed Brotherhood) mientras Akai atenúa el audio multimedia al `15%`, tras finalizar la locución el volumen del juego no regresa al nivel original (o cae progresivamente hasta quedar casi inaudible y persiste al `15%` en el Mezclador de Windows / `PolicyStore` incluso tras cerrar Akai).

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:**
  1. **Cascada por múltiples sesiones / `GroupingParam` en un mismo PID (`_duck_core_audio_sessions`):** Juegos multi-sesión abren varias instancias `IAudioSessionControl2` con distinto `GetSessionInstanceIdentifier` que comparten grupo de volumen en Windows Core Audio. Al atenuar la sesión #1 a `0.15`, Windows baja inmediatamente la sesión #2 a `0.15`; en el mismo bucle, Akai lee `0.15` de la sesión #2 como nuevo `orig_vol` y vuelve a multiplicarlo por `0.15` (`0.0225`), rompiendo luego la guarda de cambio manual (`±0.04`) en el fade-in y dejando el juego atascado en `0.15`.
  2. **Pérdida de restauración si cambia el `GetSessionInstanceIdentifier` (`_apply_volume_updates_to_sessions`):** Si el juego recrea/cambia su instancia de sesión entre `acquire_hold` y `release_hold`, Windows hereda el `0.15` desde `PolicyStore` pero el restaurador solo buscaba coincidencia exacta por `instance_id` y dejaba `0` sesiones restauradas.
  3. **Abandono de fade-in en vuelo (`release_hold(immediate=True)` / `set_enabled(False)`):** Limpiaba `_in_flight_fade_targets` sin restaurar síncronamente al `100%` las sesiones que seguían a mitad de rampa de fade-in.
- **Intervención:**
  1. Extraer `_read_session_identity()` (`GetSessionInstanceIdentifier`, `GetSessionIdentifier` y `GetGroupingParam`) y rastrear metadatos `(dev_idx, pid, base_sid, group_guid)` en `_ducked_session_meta` e `_in_flight_fade_meta`.
  2. Deduplicar estrictamente por `(dev_idx, pid)` y `(dev_idx, group_guid)` en `_duck_core_audio_sessions()`, y recuperar `orig_vol` real desde `in_flight_targets` también por identidad de respaldo (`base_sid` / `group_guid` / `pid`).
  3. Añadir coincidencia de respaldo (`fallback_meta`) en `_apply_volume_updates_to_sessions()` si el `instance_id` original desapareció, y emitir `WARNING` explícito si alguna sesión no pudo restaurarse.
  4. Fusionar `_in_flight_fade_targets` pendientes cuando `release_hold(..., immediate=True)` o `set_enabled(False)` interrumpe un fade-in en curso para restaurar al instante al `100%`.

## 3. Tareas Atómicas
- [x] T1: Aplicar parche quirúrgico en `src/backend/media_controller.py` (`<= 1250` L).
- [x] T2: Añadir pruebas unitarias en `tests/test_media_controller_ducking.py` y ejecutar harness QA + prueba real Core Audio.

## 4. Harness de Auditoría (QA Checklist)
- [x] `tools/qa_baseline.py --all --strict-tray --strict-reqs` = `PASS`.
- [x] Deduplicación multi-sesión/grupo y restauración resiliente verificadas en `unittest` y Core Audio real (`1.0 -> 0.15 -> 1.0`).
- [x] Cero excepciones o trazas de error en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`pythonw.exe`).
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (`0%` CPU en reposo).
- [x] Verificación de comando ejecutable en Git Bash.
