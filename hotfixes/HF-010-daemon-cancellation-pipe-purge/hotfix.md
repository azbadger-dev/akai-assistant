# Hotfix HF-010: Purga Higiénica de Tuberías en Cancelación de Inferencia (Botón X y Standby)

- **Estado:** VERIFICADO
- **Fecha:** 2026-10-30
- **Archivos Afectados:** `src/backend/antigravity_daemon.py`, `src/backend/core.py`
- **Área:** Backend / Daemon IPC / Sincronización de Procesos / Standby

## 1. Síntoma o Requisito Express
Al cancelar una consulta o tarea a la mitad mediante el botón `✕` de la interfaz gráfica (o por comando verbal de reposo), en la siguiente interacción Akai responde de forma instantánea (en ~0 ms) con una respuesta descontextualizada o sin realizar las acciones solicitadas (Everything, scripts o MCP). Esto provoca que las respuestas queden desfasadas por un turno de forma permanente.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:**
  1. En `antigravity_daemon.py`, `send_instruction()` solo capturaba `except Exception as e:`. En Python 3.8+, `asyncio.CancelledError` hereda de `BaseException`, por lo que al cancelarse `current_command_task` desde `request_standby()`, la excepción no era capturada y el subproceso `agy.exe` permanecía vivo en Windows generando la respuesta previa en segundo plano y llenando el búfer de `stdout`.
  2. En el siguiente turno, `send_instruction()` leía inmediatamente los bytes residuales del búfer de la tarea anterior en 0 ms, descartando el acuse de voz (Track A) y emitiendo la respuesta desfasada.
  3. En `core.py`, `request_standby()` solo ejecutaba el reinicio del demonio si estaba en modo `HIGH`. En modo normal (`LOW`), no se garantizaba la purga de procesos en vuelo.
  4. En `is_standby_command()`, expresiones como *"no ciérrate"* no reconocían el prefijo *"no"* como muletilla o negación, enviando la orden a inferencia en lugar de activar reposo.
- **Intervención:**
  1. Capturar explícitamente `asyncio.CancelledError` en `send_instruction()` de `antigravity_daemon.py`, forzando la terminación del subproceso huérfano (`_stop_unlocked`) y reiniciando en caliente con `--continue` para garantizar que las tuberías stdin/stdout queden 100% limpias sin perder la memoria conversacional.
  2. Implementar `abort_in_flight()` / `ensure_clean_state()` en `AntigravityDaemon` y llamarlo en `request_standby()` de `core.py` cuando se cancela una tarea activa, tanto en modo `LOW` como `HIGH`.
  3. Añadir variantes de negación previa (*"no"*, *"no no"*) a la depuración de muletillas en `is_standby_command()` para que *"no ciérrate"* o *"no, descansa"* vayan inmediatamente a Standby.

## 3. Tareas Atómicas
- [x] T1: Manejo de `asyncio.CancelledError` y purga de tuberías en `src/backend/antigravity_daemon.py`.
- [x] T2: Integración de purga garantizada en `request_standby()` y calibración de *"no"* en `is_standby_command()` en `src/backend/core.py`.
- [x] T3: Auditoría técnica y verificación de no-regresión (harness de pruebas).

## 4. Harness de Auditoría (QA Checklist)
- [x] Cancelación a mitad de tarea con `✕` termina y purga `agy.exe` sin dejar bytes en stdout.
- [x] Siguiente comando tras cancelación ejecuta inferencia fresca sin respuestas viejas residuales.
- [x] *"no ciérrate"* es reconocido inmediatamente como comando de Standby.
- [x] Cero excepciones o trazas de error no controladas en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`pythonw.exe` / `agy.exe`).
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (0.00% CPU en reposo).
- [x] Verificación de comando ejecutable en Git Bash.
