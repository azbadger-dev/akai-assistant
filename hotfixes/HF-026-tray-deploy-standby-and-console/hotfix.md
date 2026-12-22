# Hotfix HF-026: Botón "Desplegar Akai" (Sin Escucha) y Acceso Directo "Abrir consola" en Tray Icon

- **Estado:** VERIFICADO
- **Fecha:** 2026-12-14
- **Archivos Afectados:** `src/backend/tray_manager.py`, `src/backend/core.py`
- **Área:** Backend / System Tray / Win32

## 1. Síntoma o Requisito Express
El menú contextual del System Tray (`TrayManager`) mostraba `"Despertar Akai"`, duplicando el comportamiento del clic izquierdo (ambos desplegaban a Akai escuchando en modo `LISTENING`) y carecía de un acceso directo a la **Consola en vivo**. Cuando el usuario quería abrir la UI para revisar configuraciones o mostrar contenido previo en pantalla sin hablar con Akai, tenía que esperar ~10 s a que expirara la escucha.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:** `TrayManager` conectaba tanto el clic izquierdo (`WM_LBUTTONUP` vía `self()`) como el primer ítem `"Despertar Akai"` a `wake_up_to_listening()` (que dispara `audio_engine_instance.trigger_auto_mic()` y entra en `LISTENING`), y no exponía callback para desplegar `expanded_window` en modo Consola.
- **Intervención:**
  - En `src/backend/tray_manager.py`: añadido soporte de callback dedicado para clic izquierdo (`_akai_left_click_cb -> _handle_wake`, manteniendo despertar con micrófono al dar clic izquierdo), reemplazado el primer ítem del menú contextual por **`"Desplegar Akai"`** (`on_deploy_cb`) y añadido **`"Abrir consola"`** (`on_open_console_cb`) con bloqueo anti-rebote (`0.5 s`) y Dark Mode Win32 intacto.
  - En `src/backend/core.py`: extraído `_open_console_internal_sync()` compartido por `AkaiApi._open_console_internal()` y el Tray Icon; implementados `deploy_akai_idle()` (saca a Akai de `STANDBY`/`MINI_MODE` a Dock normal en estado pasivo `WAITING` sin activar micrófono ni pausar multimedia) y `open_console_from_tray()` (asegura salida limpia de `STANDBY`/`MINI_MODE` en reposo y abre `expanded_window` en modo Consola).

## 3. Tareas Atómicas
- [x] T1: Actualizar `src/backend/tray_manager.py` (`"Desplegar Akai"`, `"Abrir consola"`, preservación de clic izquierdo -> `_handle_wake`).
- [x] T2: Implementar `deploy_akai_idle()`, `open_console_from_tray()` y conectarlos en `TrayManager(...)` dentro de `src/backend/core.py`.
- [x] T3: Auditoría técnica (`qa_baseline.py --all --strict-reqs`), comprobación en vivo del Dock/Consola/Tray y limpieza de temporales.

## 4. Harness de Auditoría (QA Checklist)
- [x] `tools/qa_baseline.py --all --strict-reqs` = `PASS`.
- [x] Verificación de flujo: clic izquierdo mantiene `LISTENING`; `"Desplegar Akai"` emerge sin activar micrófono (`WAITING`); `"Abrir consola"` abre `expanded_window` en Consola incluso desde `STANDBY` o `MINI_MODE`.
- [x] Cero excepciones o trazas de error en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`pythonw.exe`).
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (0% CPU en reposo).
- [x] Verificación de comando ejecutable en Git Bash.
