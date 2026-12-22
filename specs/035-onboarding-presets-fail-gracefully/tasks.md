# Tareas Atómicas — Spec 035: Onboarding Portable, Presets de Consumo y *Fail Gracefully*

**Plan:** [plan.md](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger%E2%80%99s%20Kernel%20Automated%20Intelligence)/specs/035-onboarding-presets-fail-gracefully/plan.md)  
**Spec:** [spec.md](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger%E2%80%99s%20Kernel%20Automated%20Intelligence)/specs/035-onboarding-presets-fail-gracefully/spec.md)

---

## Fase 1 — Backend Puro: Catálogo *Fail Gracefully*, Presets/Blueprints y Cuota Gratuita

- [x] **T1 (Catálogo *Fail Gracefully*):** Crear `src/backend/fail_gracefully.py` (`<= 450` L, funciones `<= 80` L) con el catálogo tipificado en español (`AGY_NOT_FOUND`, `GOOGLE_AUTH_REQUIRED`, `GROQ_KEY_INVALID`, `GROQ_KEY_MISSING`, `NETWORK_OFFLINE`, `QUOTA_EXHAUSTED`, `MODEL_NOT_ALLOWED`, `AGY_OUTPUT_INVALID`, `ENV_WRITE_ERROR`), sanitizador de secretos (`sanitize_secret_leaks`), clasificadores deterministas para `agy`/Groq/red, formatters para tarjetas de Onboarding y payloads del Dock (`0` tracebacks), y logging silencioso reutilizando `src/backend/akai_logger.py`.
- [x] **T2 (Blueprints y Gestor de Presets):** Crear `blueprints/AGENTS.blueprint.md` y `blueprints/mcp_config.blueprint.json`, añadir `"consumption_preset": "efficient"` en `blueprints/config.blueprint.json` y en el fallback de `load_config` en `src/backend/bootstrap.py`. Implementar `src/backend/presets_manager.py` (`<= 480` L) con resolución dinámica de `REASONING_PROFILES` (`"efficient"` vs `"maximum"`), materialización atómica de `src/akai_brain/AGENTS.md` y `src/akai_brain/mcp_config.json`, y preservación estricta bit a bit de `long_term_memory.json` y `last_session_context.json`.
- [x] **T3 (Soporte de Cuentas Gratuitas en `quota_monitor.py`):** Actualizar `src/backend/quota_monitor.py` (`<= 850` L) para interpretar respuestas `/usage` que solo contengan bucket semanal (`five_hour = None`), manejar variantes de porcentaje/ventana sin errores de parseo ni falsos avisos de agotamiento, y asegurar recuperación de cooldown en `clear_cooldown_if_recovered()` / `handle_quota_exhausted()` sin `5h`.
- [x] **T4 (Parametrización Dinámica y Clasificación en `antigravity_daemon.py`):** Actualizar `src/backend/antigravity_daemon.py` (`<= 1020` L) para resolver `REASONING_PROFILES` dinámicamente vía `presets_manager`, adaptar `_format_reasoning_mode_banner()` al preset activo, y clasificar errores de modelo no permitido (`MODEL_NOT_ALLOWED`), sesión no autenticada, binario ausente y red en `send_instruction()` / `_start_unlocked()`.

## Fase 2 — Backend Puro: Orquestación de Onboarding, Auditoría, CLI `agy`, `.env` y `core.py`

- [x] **T5 (Gestor de Onboarding y `OnboardingApi`):** Crear `src/backend/onboarding_manager.py` (`<= 650` L, funciones `<= 95` L) con:
  - Auditoría de entorno (`agy` en `PATH`, `agy login --status`, red, `.env` / `GROQ_API_KEY`, stack de voz).
  - Flujo `start_agy_login()` (`agy login` / `--no-browser`) y `verify_agy_connection()` (`agy -p "/usage" --output-format json --print-timeout 15s`, `0` tokens) usando `stdin=subprocess.DEVNULL` y `creationflags=0x08000000`.
  - Validación en vivo de `GROQ_API_KEY` (con manejo de omisión) y `write_env_atomic()` preservando otras claves/comentarios de `.env`.
  - Personalización opcional ligera (nombre en `long_term_memory.json` sin borrar recuerdos previos, módulos `enabled_modules` y detección rápida de apps Windows para `fast_path_config.json` sin borrar rutinas).
  - Sellado estricto de `onboarding_completed`: solo `complete_onboarding()` y `defer_onboarding()` (con `"efficient"` por defecto) sellan `true`; cierre `X` (`close_abrupt`) no sella.
  - Gestor singleton de la 3.ª ventana PyWebView (`open_onboarding_window`, `focus_existing`, cierre/destrucción limpia sin errores COM RCW) y clase `OnboardingApi`.
- [x] **T6 (Cableado Mínimo y Fallback en `core.py`):** Modificar `src/backend/core.py` (manteniendo `< 5020` L):
  - Extraer `build_onboarding_payload` y `_run_onboarding_presentation` a `onboarding_manager.py` (dejando re-export/delegación mínima) y conectar `run_first_run_sequence` (Spec 020 si hay red+TTS -> luego Onboarding; apertura directa de Onboarding si offline/sin TTS; sin sellado prematuro en `on_tts_finished("onboarding")`).
  - Añadir bandera CLI `--onboarding` en `main()` y materialización inicial de `AGENTS.md`/`mcp_config.json` si faltan.
  - Exponer delegados mínimos en `AkaiApi`: `open_onboarding()`, `get_consumption_preset()`, `set_consumption_preset(preset)` y campo `consumption_preset` en `get_settings_panel_state()`.
  - Conectar en `execute_action()` el *Fail Gracefully* en runtime diario y el **fallback automático `Neon -> Hydrogen`** ante `MODEL_NOT_ALLOWED`, con registro técnico silencioso en `logs/akai.log`.

## Fase 3 — Frontend Nativo: Asistente de Primer Inicio y Panel Modular `⚙`

- [x] **T7 (Ventana Independiente de Onboarding):** Crear `src/frontend/onboarding.html`, `src/frontend/onboarding.css` y `src/frontend/onboarding.js` (HTML/CSS/JS nativo, estética *Flat Matte Dark Surface Elevation*, cero halos ni tintes borgoña, rojo puro `#D60B0B`/`#E11D2E` solo en activos/errores):
  - Barra superior arrastrable (`start_drag_onboarding`) y botón `X` (cierre abrupto sin sellar).
  - **Parte 1:** Guía secuencial de requisitos + tarjetas de auditoría en vivo + *Re-auditar*.
  - **Parte 2:** Conexión Antigravity (*"Iniciar sesión con Google"*, *"Verificar conexión"* `0` tokens, tarjetas *Fail Gracefully*), campo opcional `GROQ_API_KEY` (mostrar/ocultar + validar/guardar + aviso si se omite), selector de Preset de Consumo (`Eficiente` vs `Máximo` sin etiquetas comerciales), bloque opcional colapsable (nombre, módulos Fast-Path, chips de apps Windows + app personalizada), y botones *"Configurar después"* / *"Finalizar y comenzar"*.
- [x] **T8 (Panel `⚙` Página 2 y Confirmación de Reinicio):** Modificar `src/frontend/index.html` (solo Página 2 `data-page="1"` añadiendo Fila 2 selector de Preset `#preset-control` y Fila 3 botón *"Asistente inicial"* -> *"Abrir"*, más `#preset-restart-prompt` y scripts hermanos) y crear `src/frontend/settings_presets.js` + `src/frontend/settings_presets.css` (sin inflar `app.js` ni `styles.css`), implementando el aviso breve *"Reiniciar ahora"* (`restart_akai_from_ui()`) vs *"Aplicar después"* al cambiar preset.

## Fase 4 — Verificación Determinista (`unittest` + QA Baseline + PyWebView E2E)

- [x] **T9 (Suite Unitaria `unittest`):** Crear `tests/test_spec035_onboarding_presets_fail_gracefully.py` cubriendo catálogo *Fail Gracefully* (6 escenarios mínimos, sanitización de secretos, cero tracebacks), escritura atómica `.env`, sellado `onboarding_completed` (`complete` vs `defer` vs `X`), parametrización de presets y preservación bit a bit (SHA-256) de LTM/sesión, parseo `quota_monitor` sin bucket 5h, mocks `agy` con `DEVNULL` + `CREATE_NO_WINDOW`, y fallback `Neon -> Hydrogen`.
- [x] **T10 (QA Baseline, Pruebas E2E PyWebView y Limpieza):** Ejecutar `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs`, verificar `PASS` con `0` advertencias de modularidad, ejecutar validación real en PyWebView (primer arranque online/offline, `--onboarding`, cierre `X` vs *"Configurar después"*, cambio de preset en `⚙` con diálogo de reinicio, liberación de ventana/CPU y `0` procesos zombi) y limpiar cualquier residuo temporal en el workspace o `scratch/`.
