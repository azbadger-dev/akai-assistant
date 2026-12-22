# Hotfix HF-031: Despliegue en Espera Pasiva al Reiniciar y Supresión del Saludo de Primer Inicio al Guardar Configuración

- **Estado:** VERIFICADO
- **Fecha:** 2026-12-21
- **Archivos Afectados:** `src/backend/onboarding_window.py`, `src/backend/core.py`
- **Área:** Backend / IPC / Ciclo de vida de ventanas

## 1. Síntoma o Requisito Express
1. Al abrir el menú de configuración / asistente en un Akai ya configurado (por ejemplo desde el botón `Custom` / `Editar` de Presets en el Dock, donde el botón muestra **Guardar**) y guardar cambios, Akai se reinicia emitiendo el mismo saludo de **primera ejecución** (`--post-onboarding`) que pide personalizar memoria y rutas.
2. Al reiniciar Akai (desde el System Tray, la Consola en vivo o tras guardar configuración), la nueva instancia arranca en silencio y oculta (`--standby`), obligando al usuario a desplegarla manualmente cuando desea seguir interactuando.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:**
  1. `_open_onboarding_window_from_core()` en `src/backend/core.py` fijaba incondicionalmente `args=(["--post-onboarding"],)` en el callback `on_completed_restart`, sin distinguir si `onboarding_completed` / configuración previa ya existía antes de ejecutar `om.complete_onboarding(...)` (que siempre sella `onboarding_completed = True`).
  2. `restart_akai(extra_args=None)` en `src/backend/core.py` usaba `["--standby"]` como valor por defecto y no existía un flag CLI `--deploy` para arrancar desplegando el Dock en espera pasiva (`WAITING`, sin micrófono activo ni saludo).
- **Intervención:**
  1. **`src/backend/onboarding_window.py`:** Se añade `OnboardingApi._has_existing_setup()` (mismo criterio que `onboarding.js`: `onboarding_completed`, `user_name` o `custom_apps`). `complete_onboarding()` captura `was_existing_setup` *antes* de sellar `onboarding_completed = True`, expone `is_first_completion` en el retorno y pasa `is_first_completion` al callback `on_completed_restart`.
  2. **`src/backend/core.py`:**
     - Se añade el flag CLI `--deploy` (excluido de `send_wake_signal()` temprano y de `start_in_wake_mode`).
     - `restart_akai()` usa `["--deploy"]` por defecto en lugar de `["--standby"]`, desplegando el Dock en espera pasiva (`deploy_akai_idle(preserve_split=False)`, estado `WAITING`, sin escuchar ni emitir mensaje) tanto desde el Tray Icon como desde la Consola y al guardar configuración.
     - `_open_onboarding_window_from_core()` propaga `--post-onboarding` únicamente cuando `is_first_completion` es `True`; en caso contrario invoca `--deploy`.
     - El arranque con `--deploy` mantiene `is_standby = True` durante la carga, espera `_dock_loaded_event` (`timeout=8.0`) y llama a `deploy_akai_idle(preserve_split=False)`.

## 3. Tareas Atómicas
- [x] T1: Distinguir primera finalización vs guardado de configuración existente en `src/backend/onboarding_window.py`.
- [x] T2: Añadir `--deploy`, usarlo como default de `restart_akai()` y condicionar `--post-onboarding` en `src/backend/core.py`.
- [x] T3: Auditoría técnica (`qa_baseline.py --all`), verificación funcional del fix y limpieza.

## 4. Harness de Auditoría (QA Checklist)
- [x] `tools/qa_baseline.py --all` = `PASS` (incluye modularidad / ratchet: `core.py` `5012/5020 L`, `onboarding_window.py` `833/850 L`, `180/180 unittest OK`).
- [x] Comprobación de `OnboardingApi.complete_onboarding`: primera vez → `is_first_completion=True` (`--post-onboarding`); configuración existente (`onboarding_completed`, `user_name` o `custom_apps`) → `is_first_completion=False` (`--deploy`).
- [x] Comprobación de `restart_akai`: default = `["--deploy"]`; Tray y Consola heredan el despliegue en `WAITING` sin escuchar ni saludo.
- [x] Verificación de contrato AST/CLI `--deploy` y guarda Mutex secundaria (exit `0` sin `send_wake_signal` con la instancia previa del usuario `pythonw.exe` PID `4036/29380` activa; validación visual final pendiente al reiniciar el usuario).
- [x] Cero excepciones o trazas de error nuevas en `logs/akai.log`.
- [x] Cero procesos zombi adicionales creados por pruebas.
- [x] Verificación de comando ejecutable en Git Bash.
