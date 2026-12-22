# Plan de Arquitectura — Spec 035: Onboarding Portable, Presets de Consumo y *Fail Gracefully*

**Spec:** [spec.md](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger%E2%80%99s%20Kernel%20Automated%20Intelligence)/specs/035-onboarding-presets-fail-gracefully/spec.md)  
**Constitución:** [docs/constitution.md](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger%E2%80%99s%20Kernel%20Automated%20Intelligence)/docs/constitution.md)  
**Entorno:** [ENVIRONMENT.md](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger%E2%80%99s%20Kernel%20Automated%20Intelligence)/ENVIRONMENT.md)  
**Principios rectores:** *Flat Matte Dark Surface Elevation*, *Zero-Bloatware* (`0` dependencias nuevas), Modularidad estricta (`<= 850`L por módulo regular / `<= 120`L por función) y Tolerancia a Fallos Silenciosa.

---

## 1. Visión General y Mapa de Módulos

Para respetar estrictamente los techos de `tools/qa_baseline.py --check-modularity` (en especial `src/backend/core.py` en `5006 / 5020`L, `src/backend/antigravity_daemon.py` en `948 / 1020`L, `src/backend/quota_monitor.py` en `776 / 850`L, `src/frontend/app.js` en `2139 / 2220`L y `src/frontend/styles.css` en `1813 / 1900`L), toda la lógica nueva se aísla en **3 módulos backend puros** y **5 archivos frontend nativos**, reduciendo incluso la huella de `core.py` al extraer la orquestación de presentación inicial.

### 1.1. Módulos Nuevos a Crear

| Ruta | Responsabilidad | Techo Diseño |
| :--- | :--- | :--- |
| `src/backend/fail_gracefully.py` | Catálogo tipificado de errores en español (sin tracebacks), clasificadores puros (`agy`, Groq, red, cuota, modelo no permitido), enmascaramiento de secretos, constructores de tarjetas para Onboarding y Dock, y logging silencioso vía `akai_logger.py`. | `<= 450` L (funciones `<= 80` L) |
| `src/backend/presets_manager.py` | Gestión de `consumption_preset` (`"efficient"` \| `"maximum"`), resolución dinámica de `REASONING_PROFILES`, renderizado atómico de `src/akai_brain/AGENTS.md` y `src/akai_brain/mcp_config.json` desde `blueprints/` con preservación estricta de LTM y sesión previa. | `<= 480` L (funciones `<= 90` L) |
| `src/backend/onboarding_manager.py` | Auditoría de entorno, flujo `agy login` / `agy -p "/usage"` (`0` tokens, `CREATE_NO_WINDOW`, `stdin=DEVNULL`), validación en vivo de `GROQ_API_KEY`, escritura atómica de `.env`, personalización opcional (LTM + `fast_path_config.json`), ciclo de vida de la 3.ª ventana PyWebView (`OnboardingApi`), sellado de `onboarding_completed` y secuencia de primer arranque. | `<= 650` L (funciones `<= 95` L) |
| `blueprints/AGENTS.blueprint.md` | Plantilla parametrizada de `src/akai_brain/AGENTS.md` con marcadores para sección de iluminación MCP y etiquetas de modelos según preset. | `<= 180` L |
| `blueprints/mcp_config.blueprint.json` | Plantilla base de `src/akai_brain/mcp_config.json` (servidor `magichome-lighting` habilitable según preset). | `<= 40` L |
| `src/frontend/onboarding.html` | Estructura semántica en 2 partes del Asistente de Primer Inicio (estética *Flat Matte Dark*). | `<= 350` L |
| `src/frontend/onboarding.css` | Estilos nativos *Flat Matte Dark Surface Elevation* (grafito/obsidiana mate, bordes *hairline* `1px`, rojo puro `#D60B0B`/`#E11D2E` solo en activos/errores, cero halos ni tintes borgoña). | `<= 550` L |
| `src/frontend/onboarding.js` | Controlador nativo de pasos (Parte 1 / Parte 2), invocaciones IPC `pywebview.api`, renderizado de tarjetas *Fail Gracefully*, selector de presets, chips de apps y cierre limpio (`X` vs *"Configurar después"*). | `<= 600` L |
| `src/frontend/settings_presets.js` | Controlador hermano para Página 2 (`data-page="1"`) de `#settings-module`: selector de preset, diálogo inline *"Reiniciar ahora"* / *"Aplicar después"* y botón *"Abrir"* Onboarding. | `<= 200` L |
| `src/frontend/settings_presets.css` | Estilos nativos para las 2 filas nuevas de Página 2 y el overlay compacto de confirmación de reinicio dentro de `#settings-module`. | `<= 180` L |
| `tests/test_spec035_onboarding_presets_fail_gracefully.py` | Suite `unittest` determinista (`0` deps externas) para lógica pura de los 3 módulos nuevos + `quota_monitor.py` free-tier. | `<= 650` L |

### 1.2. Módulos Existentes a Modificar (Cambios Mínimos y Controlados)

| Ruta | Cambio Exacto | Impacto en Líneas |
| :--- | :--- | :--- |
| `blueprints/config.blueprint.json` | Añadir `"consumption_preset": "efficient"` por defecto. | `+1` L (`31` L) |
| `src/backend/bootstrap.py` | Incluir `"consumption_preset": "efficient"` en el diccionario de fallback de `load_config` (línea 638). *(No añadir `AGENTS.md`/`mcp_config.json` a `BLUEPRINT_MANIFEST` para no sobreescribir personalizaciones en cada arranque; los materializa `presets_manager` cuando falta o cambia preset).* | `+1` L (`678` L) |
| `src/backend/antigravity_daemon.py` | Leer `REASONING_PROFILES` dinámicamente desde `presets_manager` al instanciar/iniciar/conmutar; actualizar `_format_reasoning_mode_banner()` para mostrar `Hydrogen Low`/`Hydrogen High` vs `Hydrogen High`/`Neon High`; detectar errores de modelo no permitido (`MODEL_NOT_ALLOWED`), autenticación (`GOOGLE_AUTH_REQUIRED`), binario ausente (`AGY_NOT_FOUND`) y red (`NETWORK_OFFLINE`) en `send_instruction()` / `_start_unlocked()`. | `+35` L (`~983 / 1020` L) |
| `src/backend/quota_monitor.py` | Soportar respuestas `/usage` de cuentas gratuitas sin bucket de 5h (`five_hour=None`, `weekly!=None`): parseo resiliente de variantes de fracción/ventana, recuperación automática de cooldown en `clear_cooldown_if_recovered()` cuando `five_hour` es `None`, y bandera informativa `is_weekly_only` sin lanzar excepciones ni falsos avisos. | `+22` L (`~798 / 850` L) |
| `src/backend/core.py` | Extraer el cuerpo de `build_onboarding_payload()` y `_run_onboarding_presentation()` hacia `onboarding_manager.py` (liberando ~110L en `core.py`); añadir bandera CLI `--onboarding`; conectar métodos delegados mínimos en `AkaiApi` (`open_onboarding`, `get_consumption_preset`, `set_consumption_preset`, más campo `consumption_preset` en `get_settings_panel_state`); inyectar hook de *Fail Gracefully* y fallback automático `Neon -> Hydrogen` en `execute_action()`; garantizar que `on_tts_finished("onboarding")` despliegue la ventana visual de Onboarding sin sellar prematuramente `onboarding_completed`. | Net `-55` L (`~4951 / 5020` L) |
| `src/frontend/index.html` | En Página 2 (`data-page="1"`, líneas 113-140) añadir Fila 2 (`#preset-control`) y Fila 3 (`#btn-open-onboarding`), más el overlay compacto `#preset-restart-prompt` dentro de `#settings-module` y los tags `<link href="settings_presets.css">` / `<script src="settings_presets.js">`. | `+42` L (`~350` L) |
| `src/backend/tray_manager.py` | **Sin modificaciones** (RNF-01). | `0` L |

---

## 2. Flujo de Datos Asíncrono y Ciclo de Vida

### 2.1. Secuencia de Arranque y Primer Inicio (RF-01, RF-02, RF-03, RF-04)

```text
core.main()
  ├─ parse CLI (--startup, --standby, --wake, --test-greeting, --onboarding)
  ├─ run_bootstrap(repo_root) -> bootstrap_result.is_first_run
  ├─ resolver consumption_preset = get_active_preset(repo_root)
  │    └─ si falta AGENTS.md o mcp_config.json en src/akai_brain/, materializar según preset (preservando LTM)
  ├─ iniciar TrayManager, AudioEngine, dock_window, expanded_window, webview.start()
  │
  ├─ SI cli_args.onboarding:
  │    └─ abrir ventana independiente de Onboarding inmediatamente (sin importar onboarding_completed)
  │
  ├─ SI NO cli_args.onboarding Y bootstrap_result.is_first_run:
  │    └─ hilo daemon -> onboarding_manager.run_first_run_sequence(...)
  │         ├─ ¿Red + Edge-TTS disponibles?
  │         │    ├─ SÍ: emerge Dock + playAkaiVoice(spec020_audio, ..., audio_type="onboarding")
  │         │    │     (SIN sellar onboarding_completed aún)
  │         │    │     └─ al terminar locución (on_tts_finished("onboarding") o watchdog 18s):
  │         │    │          colapsar Dock a STANDBY y abrir Onboarding window
  │         │    └─ NO (offline o falla TTS):
  │         │          NO mostrar Dock vacío (Anti-Glitch) -> abrir Onboarding window directamente
  │
  └─ Cierre de ventana Onboarding:
       ├─ Botón "Finalizar y comenzar" -> complete_onboarding() -> sella onboarding_completed=True -> destroy()
       ├─ Botón "Configurar después" -> defer_onboarding() -> preset="efficient" (si no existía) + sella onboarding_completed=True -> destroy()
       └─ Botón "X" / Alt+F4 / OS close -> NO sella onboarding_completed -> destroy()
```

### 2.2. Subprocesos y Red No Bloqueantes en Onboarding (RF-05..RF-08, RNF-02)

1. La ventana de Onboarding expone su propio objeto `OnboardingApi` (`src/backend/onboarding_manager.py`).
2. Operaciones de I/O (`audit_environment`, `start_agy_login`, `verify_agy_connection`, `validate_and_save_groq_key`, `complete_onboarding`) se ejecutan en `ThreadPoolExecutor` / hilos daemon o en `backend_async_loop` sin bloquear el hilo de interfaz WinForms/WebView2.
3. Toda invocación a `agy.exe` pasa obligatoriamente:
   - `stdin=subprocess.DEVNULL` (evita cuelgue esperando EOF en Windows),
   - `creationflags=0x08000000` (`CREATE_NO_WINDOW`),
   - timeout explícito (`8s` para `--status`, `15s` para `/usage`, `120s` para login interactivo cancelable).

### 2.3. Manejo Silencioso en Runtime Diario y Fallback `Neon -> Hydrogen` (RF-13, RF-15)

1. `AntigravityDaemon.send_instruction()` captura fallos de inicio (`FileNotFoundError` -> `AGY_NOT_FOUND`), rechazo de cuenta/modelo (`MODEL_NOT_ALLOWED`), sesión expirada (`GOOGLE_AUTH_REQUIRED`), red caída (`NETWORK_OFFLINE`) y cuota (`429` -> `quota_exceeded=True`).
2. En `core.py` (`execute_action()`):
   - **Si `error_code == "MODEL_NOT_ALLOWED"` y el modelo fallido contenía `"neon"`:**
     1. Registra detalle técnico completo (sanitizado) en `logs/akai.log` vía `fail_gracefully.log_technical_error`.
     2. Revierte estado UI (`current_reasoning_mode = "LOW"`, `set_deep_focus_ui(False)`) y ejecuta `await daemon.switch_reasoning_mode("LOW")` (`Hydrogen`).
     3. Reintenta `await daemon.send_instruction(texto, on_stream_callback=...)` una sola vez bajo `Hydrogen`.
     4. Añade aviso breve al inicio de `voz` y callout discreto en `modulo_izquierdo` indicando la degradación segura a `Hydrogen`.
   - **Si `error_code` es otro fallo catalogado (`AGY_NOT_FOUND`, `GOOGLE_AUTH_REQUIRED`, `NETWORK_OFFLINE`, etc.):**
     1. Registra detalle técnico completo (sanitizado) en `logs/akai.log`.
     2. Construye respuesta en español sin *tracebacks* mediante `fail_gracefully.format_runtime_dock_payload(error_code)` y la renderiza en el Dock / módulo izquierdo (`espera_respuesta=False`).
     3. Si no hay TTS (por ejemplo `NETWORK_OFFLINE`), despacha igualmente `modulo_izquierdo` + `texto_orbe` en el Dock ya activo y vuelve a `WAITING`/`STANDBY` sin ventanas de error del SO.

---

## 3. Bloque Obligatorio 1: Contrato Exacto de Entrada/Salida de Datos

### 3.1. API IPC PyWebView — `OnboardingApi` (Ventana de Onboarding)

| Método IPC | Entrada | Salida JSON (`dict`) |
| :--- | :--- | :--- |
| `get_initial_state()` | *(ninguna)* | `{"ok": bool, "audit": AuditReport, "preset": "efficient"\|"maximum", "groq_configured": bool, "groq_masked": str, "profile": {"name": str\|None, "enabled_modules": dict, "apps": list, "suggested_apps": list}}` |
| `run_environment_audit()` | *(ninguna)* | `{"ok": true, "checks": [{"id": str, "label": str, "status": "ready"\|"pending"\|"optional", "detail": str, "error": ErrorCard\|None}], "all_required_ready": bool}` |
| `start_agy_login()` | `{"no_browser": bool}` (opcional, default `false`) | `{"ok": bool, "authenticated": bool, "error": ErrorCard\|None}` |
| `verify_agy_connection()` | *(ninguna)* | `{"ok": bool, "authenticated": bool, "total_tokens": 0, "weekly_remaining_pct": float\|None, "five_hour_remaining_pct": float\|None, "error": ErrorCard\|None}` |
| `validate_and_save_groq_key(api_key)` | `api_key: str` | `{"ok": bool, "skipped": bool, "saved": bool, "masked": str, "warning": str\|None, "error": ErrorCard\|None}` |
| `detect_windows_apps()` | *(ninguna)* | `{"ok": true, "suggestions": [{"id": str, "label": str, "exe_or_path": str, "detected": bool, "selected": bool}]}` |
| `complete_onboarding(payload)` | `{"preset": "efficient"\|"maximum", "groq_key": str\|None, "user_name": str\|None, "enabled_modules": dict\|None, "selected_apps": list\|None}` | `{"ok": bool, "onboarding_completed": bool, "preset": str, "error": ErrorCard\|None}` |
| `defer_onboarding()` | *(ninguna)* | `{"ok": bool, "onboarding_completed": bool, "preset": "efficient"\|"maximum"}` |
| `close_abrupt()` | *(ninguna)* | `{"ok": true, "onboarding_completed": false}` *(cierra sin sellar)* |
| `start_drag_onboarding()` | *(ninguna)* | `bool` *(arrastre Win32 suave del encabezado frameless)* |

### 3.2. API IPC PyWebView — `AkaiApi` (`core.py`, Delegado Mínimo)

| Método IPC | Entrada | Salida JSON (`dict` / `bool`) |
| :--- | :--- | :--- |
| `open_onboarding()` | *(ninguna)* | `{"ok": bool, "focused_existing": bool}` |
| `get_consumption_preset()` | *(ninguna)* | `{"ok": true, "preset": "efficient"\|"maximum"}` |
| `set_consumption_preset(preset)` | `preset: str` | `{"ok": bool, "preset": "efficient"\|"maximum", "restart_required": true, "ltm_preserved": true, "error": str\|None}` |
| `get_settings_panel_state()` | *(existente, ampliado)* | Añade `"consumption_preset": "efficient"\|"maximum"` al snapshot existente. |
| `restart_akai_from_ui()` | *(existente)* | `bool` *(invocado por botón **"Reiniciar ahora"** del diálogo de preset)*. |

### 3.3. Esquemas de Persistencia en Disco

1. **`config.json`** (migración no destructiva vía `update_config_atomic`):
   - `"onboarding_completed": bool` (`false` por defecto; `true` solo tras `complete_onboarding` o `defer_onboarding`).
   - `"consumption_preset": "efficient" | "maximum"` (por defecto `"efficient"`).
2. **`.env`** (escritura atómica `.tmp` + `os.replace`):
   - Actualiza/agrega `GROQ_API_KEY=<valor_trimmed>` preservando exactamente comentarios, líneas en blanco, orden y todas las demás variables (`WAKE_WORD_MODEL_PATH`, `PICOVOICE_ACCESS_KEY`, claves personalizadas).
3. **`src/akai_brain/AGENTS.md` y `src/akai_brain/mcp_config.json`**:
   - **`"efficient"`:** `AGENTS.md` sin la sección `## Herramientas de Iluminación Local (Magic Home / FluxLED MCP)` y con textos `Hydrogen Low` / `Hydrogen High`; `mcp_config.json` con `{"mcpServers": {}}` (excluyendo `magichome-lighting`).
   - **`"maximum"`:** `AGENTS.md` completo con sección de Iluminación MCP y textos `Hydrogen High` / `Neon High`; `mcp_config.json` con `{"mcpServers": {"magichome-lighting": {...}}}`.
   - **Invariante estricto:** `src/akai_brain/long_term_memory.json` y `src/akai_brain/last_session_context.json` **jamás** se sobrescriben ni truncan al aplicar o cambiar presets.
4. **`src/akai_brain/long_term_memory.json`** (RF-08 opcional):
   - Si el usuario provee `user_name` no vacío en Onboarding, solo añade/actualiza la entrada `"Nombre del usuario"` dentro de `"contexto_usuario"` manteniendo `100%` intactos `contexto_general`, `reglas` y demás entradas previas.
5. **`src/akai_brain/fast_path_config.json`** (RF-08 opcional + CL-06):
   - Actualiza `enabled_modules` y fusiona `apps.custom_apps` / `apps.display_names` / `apps.voice_phrases` / `apps.homophones` sin borrar rutinas (`routines`), escenas (`lighting`) ni apps personalizadas previas.

### 3.4. Estructura del Catálogo *Fail Gracefully* (`src/backend/fail_gracefully.py`)

```python
ErrorCatalogEntry = {
    "code": str,          # "AGY_NOT_FOUND" | "GOOGLE_AUTH_REQUIRED" | "GROQ_KEY_INVALID" | "GROQ_KEY_MISSING" | "NETWORK_OFFLINE" | "QUOTA_EXHAUSTED" | "MODEL_NOT_ALLOWED" | "AGY_OUTPUT_INVALID" | "ENV_WRITE_ERROR"
    "title": str,         # Título breve en español (sin tecnicismos ni stacktraces)
    "cause": str,         # Explicación clara de la causa exacta
    "steps": list[str],   # Pasos concretos accionables para el usuario
    "actions": list[str], # Acciones UI disponibles: ["retry", "login_google", "show_guide", "skip"]
    "orb_text": str,      # <= 60 chars para status-orb-text en Dock
    "voice_text": str,    # Narración TTS limpia sin markdown
}
```

---

## 4. Bloque Obligatorio 2: Modos de Fallo y Fallbacks Cubiertos

| Modo de Fallo | Causa / Escenario | Fallback / Mitigación Determinista |
| :--- | :--- | :--- |
| **3.ª Ventana PyWebView / COM RCW** | Cierre rápido de `onboarding_window`, doble clic en `⚙ -> Abrir`, o cierre de Akai con Onboarding abierto. | Lock `_onboarding_window_lock` garantiza instancia única (si existe, enfoca con `SetWindowPos` en lugar de duplicar); `closing` intercepta limpieza, desacopla referencia y destruye con `destroy()` en el hilo UI respetando `Application.SetUnhandledExceptionMode(CatchException)` sin errores COM RCW; al salir de Akai (`exit_akai`/`restart_akai`) se destruye antes de `os._exit(0)`. |
| **Primer Arranque Offline / Sin TTS** | Sin internet o Edge-TTS falla/timeout (`25s`) durante primer inicio (`is_first_run=True`). | `run_first_run_sequence()` detecta ausencia de red/TTS **antes** de mostrar el Dock (preservando la Regla Anti-Glitch de no emerger en blanco) y abre directamente `onboarding_window`, donde las pruebas de red/Groq muestran tarjetas `NETWORK_OFFLINE` sin bloquear el asistente. |
| **Cierre Abrupto (`X`) vs Omisión Explícita** | Usuario cierra la ventana con `X` o cierra Windows antes de terminar vs pulsa *"Configurar después"*. | Solo `complete_onboarding()` y `defer_onboarding()` invocan `mark_onboarding_completed()`. El cierre con `X` invoca `close_abrupt()`, destruye la ventana y deja `onboarding_completed = false` (o su valor previo al reabrir desde `⚙`), garantizando que vuelva a aparecer en el próximo arranque si nunca se completó. `defer_onboarding()` fija `consumption_preset = "efficient"` solo si no había preset previo. |
| **`agy` Ausente, Timeout o Salida No-JSON** | `agy.exe` no está en `PATH`, `agy -p "/usage"` devuelve texto corrupto/vacío, o agota `15s`. | `shutil.which` + `FileNotFoundError` mapean a `AGY_NOT_FOUND` con guía de instalación/PATH; salida vacía/corrupta o `TimeoutExpired` mapean a `AGY_OUTPUT_INVALID` o `NETWORK_OFFLINE` sin excepción no capturada; siempre `stdin=subprocess.DEVNULL` y `CREATE_NO_WINDOW`. |
| **Cuenta Gratuita sin Bucket de 5h** | `agy -p "/usage"` retorna `Gemini Models` únicamente con bucket semanal (`five_hour` ausente). | `quota_monitor.py` parsea `weekly` con `five_hour=None`, `overall_severity` derivado del bucket presente, `0` logs de error, `0` falsos avisos de agotamiento, y `clear_cooldown_if_recovered()` evalúa recuperación contra `weekly` cuando `five_hour` es `None`. |
| **Cuenta sin Permiso para `Neon` en Runtime** | Usuario con `"maximum"` ejecuta una consulta profunda y la cuenta rechaza `gemini-4-neon-high`. | `antigravity_daemon` clasifica el error como `MODEL_NOT_ALLOWED`; `core.py` registra el detalle técnico en `logs/akai.log`, conmuta el daemon automáticamente a `LOW` (`Hydrogen`) con `switch_reasoning_mode("LOW")`, reintenta la consulta sin perder el turno y avisa limpiamente la degradación segura. |
| **`GROQ_API_KEY` Omitida, Inválida o `.env` Protegido** | Campo vacío, espacios accidentales, HTTP `401`/`403`, sin red o `.env` solo lectura. | Trim automático; vacío muestra aviso de capacidades limitadas y permite continuar; `401`/`403` muestra `GROQ_KEY_INVALID`; falta de red muestra `NETWORK_OFFLINE`; error de escritura muestra `ENV_WRITE_ERROR` sin corromper el `.env` original (el archivo `.tmp` se limpia en `finally`). |
| **Preservación de Memoria y Config Previas** | Cambio de preset en `⚙` o reapertura vía `--onboarding` cuando ya hay LTM, historial y rutinas. | `presets_manager` jamás escribe `long_term_memory.json` ni `last_session_context.json`; `onboarding_manager` preserva otras claves de `.env`, rutinas/escenas de `fast_path_config.json` y recuerdos previos de LTM. |

---

## 5. Bloque Obligatorio 3: Pruebas Deterministas Reproducibles

### 5.1. Pruebas Unitarias Estándar (`unittest`, `0` Dependencias Externas)

Archivo: `tests/test_spec035_onboarding_presets_fail_gracefully.py` (ejecutable con `./.venv/Scripts/python.exe -m unittest tests/test_spec035_onboarding_presets_fail_gracefully.py -v` y cubierto automáticamente por `tools/qa_baseline.py --all`):

1. **Catálogo *Fail Gracefully* (`fail_gracefully.py`):**
   - Verifica cobertura completa de los 6 escenarios mínimos + sub-casos (`AGY_NOT_FOUND`, `GOOGLE_AUTH_REQUIRED`, `GROQ_KEY_INVALID`, `GROQ_KEY_MISSING`, `NETWORK_OFFLINE`, `QUOTA_EXHAUSTED`, `MODEL_NOT_ALLOWED`, `AGY_OUTPUT_INVALID`).
   - Verifica que ninguna salida UI contenga `"Traceback"`, rutas internas crudas ni claves reales (`gsk_...` sanitizadas).
   - Verifica clasificadores deterministas para stderr/stdout de `agy` y códigos HTTP de Groq.
2. **Presets y Blueprints (`presets_manager.py`):**
   - Verifica mapeo exacto de `REASONING_PROFILES` para `"efficient"` (`gemini-4-hydrogen-low` / `gemini-4-hydrogen-high`) y `"maximum"` (`gemini-4-hydrogen-high` / `gemini-4-neon-high`).
   - Verifica materialización de `AGENTS.md` y `mcp_config.json` en `tempfile.TemporaryDirectory()` para ambos presets (omisión de sección Iluminación y de `magichome-lighting` en `"efficient"`, inclusión completa en `"maximum"`).
   - Verifica **preservación bit a bit (SHA-256)** de `long_term_memory.json` y `last_session_context.json` antes y después de aplicar/alternar presets.
3. **Onboarding y Escritura Atómica (`onboarding_manager.py`):**
   - Verifica `write_env_atomic` preservando comentarios, claves previas (`WAKE_WORD_MODEL_PATH`, `PICOVOICE_ACCESS_KEY`, custom vars) y limpieza ante fallo de escritura.
   - Verifica `save_user_name_to_ltm` sin borrar recuerdos existentes en `contexto_general`, `reglas` o `contexto_usuario`.
   - Verifica `save_fastpath_preferences` sin destruir `routines` ni `custom_apps` existentes.
   - Verifica máquina de sellado `onboarding_completed`: `complete_onboarding()` y `defer_onboarding()` sellan `True` (`defer` asigna `"efficient"` si no había preset); `close_abrupt()` mantiene `False`.
   - Verifica `verify_agy_connection` y `start_agy_login` usando `unittest.mock.patch` sobre `subprocess.run`, validando `stdin=subprocess.DEVNULL` y `creationflags=0x08000000`.
4. **Cuentas Gratuitas en `quota_monitor.py`:**
   - Verifica `_parse_usage_json` con JSON real simulado de cuenta gratuita que solo contiene `gemini-weekly` (sin `gemini-5h`): `ok=True`, `five_hour is None`, `weekly` correcto, `0` excepciones, `0` falsos avisos.
   - Verifica `clear_cooldown_if_recovered()` y `handle_quota_exhausted()` cuando `five_hour` es `None`.
5. **Fallback `Neon -> Hydrogen` (`antigravity_daemon.py` / `fail_gracefully.py`):**
   - Verifica que al simular rechazo de `gemini-4-neon-high` (`MODEL_NOT_ALLOWED`), el flujo ejecuta cambio a `LOW` (`Hydrogen`) y resuelve la respuesta con notificación limpia de degradación.

### 5.2. Validación Real en PyWebView (E2E en Escritorio Windows 11)

1. **Primer arranque simulado (con `repo_root` o `config.json` con `onboarding_completed: false`):** comprobar bienvenida vocal + apertura automática de la 3.ª ventana `onboarding.html`; repetir bloqueando red para validar apertura directa sin bloqueo en `STANDBY`.
2. **Cierre `X` vs *"Configurar después"* vs Finalizar:** confirmar en `config.json` que `X` conserva `onboarding_completed: false`, mientras *"Configurar después"* y *"Finalizar"* sellan `true`.
3. **Panel `⚙` Página 2 (`data-page="1"`):** verificar visualmente las 3 filas exactas (Auto-pausa, Preset `Eficiente`/`Máximo`, Asistente inicial `Abrir`), confirmar diálogo *"Reiniciar ahora"* vs *"Aplicar después"* al cambiar preset, y probar reapertura con `--onboarding` y desde `⚙`.
4. **Inspección Visual y Cero Consola/RCW:** verificar estética *Flat Matte Dark* (sin tintes borgoña ni halos), ausencia de ventanas CMD negras (`CREATE_NO_WINDOW`), ausencia de errores COM RCW al cerrar Onboarding o Akai, y `0` procesos zombi al finalizar.
