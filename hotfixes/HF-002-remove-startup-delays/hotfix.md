# Hotfix HF-002: Eliminación de Delays Artificiales en Arranque (Startup Greeting)

- **Estado:** VERIFICADO
- **Fecha:** 2026-10-22
- **Archivos Afectados:** `src/backend/core.py`
- **Área:** Backend / Startup & Lifecycle

## 1. Síntoma o Requisito Express
El inicio de sesión y el saludo de bienvenida en `--startup` acumulaban retrasos artificiales innecesarios (6 segundos de espera fija `delay_seconds` más hasta 15 segundos en el sondeo de adaptador de red en `_wait_for_internet_connection`), lo que dilataba innecesariamente la respuesta inicial de Akai al encender la computadora. Dado que el equipo inicia casi siempre con conexión a red activa, el usuario solicita remover estas esperas artificiales para que el proceso arranque de inmediato a la máxima velocidad posible.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:**
  1. `cli_args.startup` pasaba `args=(6.0,)` forzando un `time.sleep(6.0)` en `_run_startup_greeting`.
  2. `_run_startup_greeting(delay_seconds=6.0)` tenía valor predeterminado de 6 segundos.
  3. `_wait_for_internet_connection` tenía un timeout de 15.0 segundos con esperas secuenciales.
- **Intervención Quirúrgica:**
  1. En `src/backend/core.py`:
     - Modificado `delay_seconds: float = 0.0` por defecto en `_run_startup_greeting`.
     - Actualizada la invocación de `cli_args.startup` y `cli_args.test_greeting` para pasar `args=(0.0,)`, eliminando por completo cualquier `time.sleep` artificial de arranque.
     - Optimizado `_wait_for_internet_connection` a timeout de 2.0s y sondeo inicial ultrarrápido (<130ms verificado en logs).
     - Añadida guarda no bloqueante que confirma la disponibilidad de `dock_window` antes de emitir los eventos JS de `emergeFromTaskbar` y `playAkaiVoice`.

## 3. Tareas Atómicas
- [x] T1: Modificar `delay_seconds` a 0.0s en `_run_startup_greeting` y llamadas de arranque en `src/backend/core.py`.
- [x] T2: Calibrar `_wait_for_internet_connection` para verificación rápida de red sin bloqueos prolongados.
- [x] T3: Auditoría técnica y verificación de no-regresión (tiempo de respuesta y logs limpios).

## 4. Harness de Auditoría (QA Checklist)
- [x] El saludo de inicio arranca de inmediato sin esperar 6 segundos iniciales (inicio de preparación a las 11:08:33.653).
- [x] Conexión a internet verificada en 125 ms (`Estado de conexión a internet para inicio: True` a las 11:08:33.778).
- [x] Consulta meteorológica y despacho a LLM en ~1.1s tras el arranque.
- [x] Cero excepciones o trazas de error en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`pythonw.exe`).
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (0.00% CPU en reposo).
- [x] Verificación de comando ejecutable en Git Bash:
  `taskkill //F //IM pythonw.exe 2>/dev/null || true; ./.venv/Scripts/python.exe src/backend/core.py --test-greeting`
