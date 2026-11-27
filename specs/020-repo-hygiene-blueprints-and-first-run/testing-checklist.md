# Testing Checklist — Spec 020: Higiene del Repositorio, Sistema de Auto-Bootstrap por Blueprints, Desacoplamiento Total de Identidad y Experiencia de Primera Ejecución

**Estado:** Certificada por QA (25/25 PASA)  
**Especificación:** [specs/020-repo-hygiene-blueprints-and-first-run/spec.md](spec.md)  
**Plan Técnico:** [specs/020-repo-hygiene-blueprints-and-first-run/plan.md](plan.md)  
**Tareas:** [specs/020-repo-hygiene-blueprints-and-first-run/tasks.md](tasks.md)

---

## 1. Guía de Ejecución para el Tester (`sdd-qa`)

- **Objetivo:** Certificar E2E los 4 bloques de la Spec 020 (`CA-01` a `CA-13`) y las pruebas de estrés, casos límite y tolerancia a fallos (`PF-01` a `PF-12`), protegiendo en todo momento los datos reales en disco del desarrollador y ejecutando tanto simulaciones aisladas en directorio temporal como pruebas reales en PyWebView.
- **Entorno y Convenciones (`ENVIRONMENT.md`):**
  - Terminal obligatoria: **Git Bash** (prohibido PowerShell o CMD).
  - Intérprete Python: `./.venv/Scripts/python.exe`.
  - Antes de lanzar instancias de `core.py`, matar instancias previas por el Mutex Win32:
    ```bash
    taskkill //F //IM pythonw.exe 2>/dev/null || true; taskkill //F //IM python.exe 2>/dev/null || true
    ```
  - **Regla de Seguridad en Disco:** Nunca borrar ni sobrescribir directamente `.env`, `long_term_memory.json`, `last_session_context.json`, `lighting_devices.json`, `lighting_scenes.json` o `config.json` del repositorio real sin respaldo previo seguro; para pruebas destructivas (*Factory Reset*, corrupción JSON, clon limpio `0/3`), operar en un directorio aislado dentro de `scratch/` (ej. `scratch/qa_sandbox_020/`) o respaldar y restaurar íntegramente antes de concluir.
  - **Regla de Cierre QA:** Prohibido usar `pytest`/`unittest`, prohibido hacer `git commit`, obligatorio eliminar todo archivo/carpeta temporal en `scratch/` al finalizar y validar en vivo las ventanas PyWebView.

---

## 2. Checklist de Criterios de Aceptación Oficiales (`CA-01` a `CA-13`)

### 2.1. Bloque A — Higiene del Repositorio (`.gitignore`, `git rm --cached`, `.env.example`)

- [x] **CA-01: Auditoría de `.gitignore`, índice Git (`git rm --cached`) y preservación de copias locales (RF-1..RF-3, RNF-4)**
  - **Condición de prueba:** Ejecutar en Git Bash:
    ```bash
    git ls-files .env config.json src/akai_brain/last_session_context.json src/akai_brain/long_term_memory.json src/akai_brain/long_term_memory.json.bak src/akai_brain/lighting_devices.json src/akai_brain/lighting_scenes.json
    git check-ignore -v config.json .env src/akai_brain/last_session_context.json src/akai_brain/long_term_memory.json src/akai_brain/long_term_memory.json.bak src/akai_brain/lighting_devices.json src/akai_brain/lighting_scenes.json test.tmp scratch/tmp.txt test.corrupt.bak
    ```
    Y verificar existencia/contenido de los archivos reales en disco.
  - **Comportamiento esperado:**
    - `git ls-files` retorna **vacío** (0 archivos dinámicos/privados rastreados).
    - `git check-ignore -v` confirma que todos los archivos dinámicos, `.tmp`, `scratch/` y `.corrupt.bak` coinciden con reglas de `.gitignore`.
    - `.env`, `long_term_memory.json`, `last_session_context.json`, `lighting_devices.json` y `lighting_scenes.json` siguen presentes e íntegros en disco (incluyendo `modo_cine` y todos los recuerdos previos).
  - **Pasa / Falla:**
    - **PASA** si 0 archivos privados/dinámicos están en índice Git, todos son ignorados y el 100% de archivos locales reales está intacto.
    - **FALLA** si alguno sigue rastreado por Git, falta en `.gitignore` o sufrió pérdida/alteración de datos reales.

- [x] **CA-02: Validación de `.env.example` y `git status` limpio tras operar Akai (RF-4, RF-5, RNF-4)**
  - **Condición de prueba:**
    1. Inspeccionar `.env.example` y comprobar con `git ls-files .env.example blueprints/ src/akai_brain/AGENTS.md` que permanecen versionables.
    2. Arrancar Akai en el entorno real, realizar una conversación que actualice `last_session_context.json`, consultar/añadir y eliminar un recuerdo LTM (generando `.bak`) y listar/activar una escena; luego ejecutar `git status --short`.
  - **Comportamiento esperado:**
    - `.env.example` declara `GROQ_API_KEY`, `WAKE_WORD_MODEL_PATH` y `PICOVOICE_ACCESS_KEY` sin ninguna clave real.
    - Tras mutar `last_session_context.json`, `long_term_memory.json`, `.bak` y `config.json`, `git status` no muestra ninguno de estos archivos como `modified` o `untracked`.
  - **Pasa / Falla:**
    - **PASA** si `.env.example` no contiene secretos y ningún archivo dinámico/log/bak ensucia `git status`.
    - **FALLA** si `.env.example` expone credenciales, está ignorado o algún archivo runtime aparece en `git status`.

---

### 2.2. Bloque B — Carpeta `blueprints/`, Auto-Bootstrap y Migración No Destructiva

- [x] **CA-03: Auditoría de `blueprints/` y manifiesto único `BLUEPRINT_MANIFEST` (RF-6, RNF-4)**
  - **Condición de prueba:** Inspeccionar los 5 archivos en `blueprints/` y `BLUEPRINT_MANIFEST` en `src/backend/bootstrap.py`.
  - **Comportamiento esperado:**
    - Existen exactamente los 5 blueprints esperados:
      1. `config.blueprint.json`: `schema_version: 1`, `onboarding_completed: false`, `voice_volume: 1.0`, bloque `ui.spatial_memory` (`expanded_window`, `mini_widget`).
      2. `last_session_context.blueprint.json`: `{"session_turns": []}`.
      3. `long_term_memory.blueprint.json`: `{"next_id": 1, "contexto_general": [], "reglas": [], "contexto_usuario": []}`.
      4. `lighting_devices.blueprint.json`: `{"devices": {}}` sin IPs/MACs.
      5. `lighting_scenes.blueprint.json`: `"default_scene": "modo_normal"` y exclusivamente `modo_normal`, `modo_akai`, `modo_calido`, `modo_2022` (sin `modo_cine`).
    - Todos mapeados en `BLUEPRINT_MANIFEST`.
  - **Pasa / Falla:**
    - **PASA** si los 5 blueprints cumplen el esquema limpio exacto y están centralizados en `BLUEPRINT_MANIFEST`.
    - **FALLA** si falta algún blueprint, contiene datos personales/escenas extra (`modo_cine`) o no está en el manifiesto.

- [x] **CA-04: Bootstrap temprano en entorno virgen (`< 20 ms`) previo a instanciar servicios (RF-7, RNF-1)**
  - **Condición de prueba:** Copiar `blueprints/` a un directorio temporal en `scratch/` (sin ninguno de los 5 archivos destino), invocar `run_bootstrap(repo_root=tmp_dir)` midiendo tiempo de pared (`time.perf_counter()`) y verificar en `src/backend/core.py` que `run_bootstrap()` se invoca en `main()` antes de instanciar `LtmManager`, `AntigravityDaemon`, `FastPathRouter`, `InstantAckSpeaker`, `SearchEngine` y `CachedAcksManager`.
  - **Comportamiento esperado:**
    - Los 5 archivos destino se crean atómicamente (`created_files` contiene los 5), sin archivos `.tmp` residuales.
    - `result.elapsed_ms < 20.0`.
    - En `core.py`, `run_bootstrap(...)` precede a la creación de todos los servicios dependientes.
  - **Pasa / Falla:**
    - **PASA** si crea los 5 archivos atómicamente en `< 20 ms`, sin `.tmp` residual y antes de los servicios en `core.py`.
    - **FALLA** si `elapsed_ms >= 20.0`, falta algún archivo, quedan `.tmp` o algún servicio se instancia antes del bootstrap.

- [x] **CA-05: Migración no destructiva conservando datos de usuario y `modo_cine` (RF-7, RNF-4)**
  - **Condición de prueba:** En un sandbox temporal en `scratch/`, poblar `config.json` (eliminando `voice_volume` y `ui.spatial_memory.mini_widget`, pero fijando `onboarding_completed: true` y `expanded_window.x: 320`), `long_term_memory.json` (con recuerdos), `last_session_context.json` (con turnos) y `lighting_scenes.json` (con `modo_cine` y sin `default_scene` ni `modo_2022`). Ejecutar `run_bootstrap(repo_root=tmp_dir)` dos veces consecutivas.
  - **Comportamiento esperado:**
    - Primera ejecución: `migrated_files` incluye `config.json` y `lighting_scenes.json`; inyecta `voice_volume: 1.0`, `mini_widget`, `default_scene: "modo_normal"` y `modo_2022`.
    - Conserva intactos `onboarding_completed: true`, `expanded_window.x == 320`, todos los recuerdos, los turnos y la escena personalizada `modo_cine`.
    - Segunda ejecución (sin cambios): `migrated_files == []` y el `mtime` de los archivos completos no cambia (sin reescrituras innecesarias).
  - **Pasa / Falla:**
    - **PASA** si inyecta solo las claves faltantes, preserva datos previos/`modo_cine` y no reescribe si está completo.
    - **FALLA** si sobrescribe valores existentes, borra `modo_cine` o reescribe archivos completos sin cambios.

- [x] **CA-06: Recuperación silenciosa ante JSON corrupto con `.corrupt.bak` y log (RF-8, RNF-3)**
  - **Condición de prueba:** En el sandbox temporal, corromper `lighting_devices.json` con `"{invalido"` y `last_session_context.json` con `"[]"` (tipo raíz incompatible). Ejecutar `run_bootstrap(repo_root=tmp_dir)`.
  - **Comportamiento esperado:**
    - No lanza excepciones ni popups del sistema operativo.
    - Crea `lighting_devices.json.corrupt.bak` (conteniendo `"{invalido"`) y `last_session_context.json.corrupt.bak` (conteniendo `"[]"`).
    - Regenera ambos archivos limpiamente desde sus blueprints (`recovered_files` los reporta) y registra advertencias `[WARNING]` en `<tmp_dir>/logs/akai.log`.
  - **Pasa / Falla:**
    - **PASA** si respalda el contenido dañado en `.corrupt.bak`, loguea en `logs/akai.log` y regenera sin errores.
    - **FALLA** si lanza excepción, pierde el contenido dañado, no loguea o bloquea el arranque.

---

### 2.3. Bloque C — Desacoplamiento Total de Identidad y Paridad Funcional

- [x] **CA-07: Auditoría estática de desacoplamiento total en código, prompts, `AGENTS.md`, `SKILL.md` y MCP (RF-9..RF-14, RNF-4)**
  - **Condición de prueba:** Buscar en todo archivo versionado (`src/`, `blueprints/`, `.env.example`, excluido `specs/`, `hotfixes/`, `docs/`, `MEMORY.md`, `ENVIRONMENT.md`, `USER.md`) ocurrencias de: `"Fabricio"`, `"San Francisco, Ciudad de Panamá"`, `"8.9897"`, `"-79.5028"`, `"192.168.x.2"`, `"192.168.x.6"`, `"<MAC_MONITOR>"`, `"<MAC_CAMA>"` y `"panama"` hardcodeado en lógica de router/clima. Verificar además `SetCurrentProcessExplicitAppUserModelID("azbadger.akai.assistant.v1")` en `src/backend/core.py`.
  - **Comportamiento esperado:**
    - **0** coincidencias de cualquiera de esos literales en `src/backend/*.py`, `src/frontend/*`, `src/akai_brain/AGENTS.md`, `src/akai_brain/.agents/skills/**`, `src/akai_brain/magichome_mcp/*.py`, `blueprints/*.blueprint.json` y `.env.example`.
    - `AppUserModelID` `"azbadger.akai.assistant.v1"` permanece intacto en `src/backend/core.py`.
  - **Pasa / Falla:**
    - **PASA** si hay 0 referencias personales/IP/MAC en todos los artefactos de producto y `AppUserModelID` intacto.
    - **FALLA** si persiste cualquier literal personal o coordenada/IP/MAC hardcodeada.

- [x] **CA-08: Comportamiento 100% neutro en entorno limpio (`LTM` vacía y `devices: {}`) (RF-9..RF-14, RF-24)**
  - **Condición de prueba:** Con `long_term_memory.json` vacío y `lighting_devices.json` con `{"devices": {}}` (sandbox/mock controlado de rutas o instancia aislada):
    1. Generar saludo de inicio (`_run_startup_greeting`) y despedida de apagado.
    2. Consultar `FastPathRouter.evaluate_and_execute` para: `"¿cómo está el clima?"`, `"abre"`, `"pon el modo"`, `"enciende"`, `"apaga"`, `"enciende las luces"`, `"activa modo akai"`.
    3. Consultar `AntigravityDaemon.send_instruction("")` e `InstantAckSpeaker._build_system_prompt()` / `REASONING_ACK_PROMPT` / `LIGHTING_ACK_PROMPT`.
    4. Consultar `MagicHomeController` (`set_power("all", True)`, `get_status()`).
  - **Comportamiento esperado:**
    - Saludo, despedida, acuses, fallback vacío y las 6 frases de `clarify_*`/aborted no contienen ningún nombre propio; el saludo de inicio omite el parte meteorológico.
    - Clima responde amablemente que no hay ubicación configurada y pregunta en qué ciudad se encuentra (`espera_respuesta: true`, sin mencionar `"Panamá"` ni llamar a Open-Meteo).
    - Luces (`FastPathRouter` y `MagicHomeController`) no abren ningún socket TCP (`0` conexiones intentadas) y responden cortésmente respetando el contrato JSON de 4 campos (`texto_orbe <= 60`, `espera_respuesta: false`).
  - **Pasa / Falla:**
    - **PASA** si todas las respuestas son neutras, corteses, cumplen contrato de 4 campos y no intentan conexiones TCP a IPs ajenas ni inventan ciudad.
    - **FALLA** si aparece `"Fabricio"`, `"Panamá"`, algún socket TCP saliente o error no capturado.

- [x] **CA-09: Paridad funcional transparente en el equipo actual del desarrollador (RF-9..RF-15)**
  - **Condición de prueba:** En el repositorio real con `src/akai_brain/long_term_memory.json` (incluyendo entrada RF-15 de pronombres masculinos y trato cercano/técnico) y `src/akai_brain/lighting_devices.json` poblados:
    1. Ejecutar `./.venv/Scripts/python.exe src/backend/core.py --test-greeting`.
    2. Probar en vivo o vía consola interactiva consultas de clima (*"¿cómo está el clima?"*), comando truncado (*"abre"*), comando de luz real (*"enciende el monitor"* / *"activa modo cine"*) y consulta a Deep Brain.
  - **Comportamiento esperado:**
    - `_run_startup_greeting` saluda por `"Fabricio"`, con la hora actual y el clima real resuelto dinámicamente para `"Ciudad de Panamá"` (`weather_location_cache` poblado en `config.json`).
    - Clima, re-preguntas (`clarify_*`), `InstantAckSpeaker`, despedida y Deep Brain conservan el trato cercano con `"Fabricio"` y pronombres masculinos.
    - Control Fast-Path y MCP operan las luces físicas reales leyendo desde `lighting_devices.json` sin errores.
  - **Pasa / Falla:**
    - **PASA** si la experiencia en el equipo actual es indistinguible a la anterior a la Spec 020.
    - **FALLA** si pierde el nombre, falla la geocodificación de `"San Francisco, Ciudad de Panamá, Panamá"`, pierde los pronombres o dejan de responder las luces.

---

### 2.4. Bloque D — Sondeo Pre-Bootstrap, Presentación de Bienvenida y Modos CLI

- [x] **CA-10: Matriz completa de Sondeo Pre-Bootstrap `is_first_run` (RF-16)**
  - **Condición de prueba:** Ejecutar `run_bootstrap(repo_root=tmp)` en 4 sandboxes aislados:
    1. `0/3` indicadores existen (`config.json`, `long_term_memory.json`, `last_session_context.json` ausentes).
    2. `>= 1/3` existen (`long_term_memory.json` o `last_session_context.json` presente) y `config.json` ausente.
    3. `config.json` existe con `"onboarding_completed": false`.
    4. `config.json` existe con `"onboarding_completed": true`.
  - **Comportamiento esperado:**
    - Caso 1: `is_first_run == True` y crea `config.json` con `"onboarding_completed": false`.
    - Caso 2: `is_first_run == False` y crea `config.json` con `"onboarding_completed": true` (cero falso disparo en PC existente).
    - Caso 3: `is_first_run == True` y preserva `"onboarding_completed": false`.
    - Caso 4: `is_first_run == False` y preserva `"onboarding_completed": true`.
  - **Pasa / Falla:**
    - **PASA** si los 4 escenarios retornan el booleano exacto y persisten el valor correcto en `config.json`.
    - **FALLA** si alguno clasifica erróneamente `is_first_run` o altera `onboarding_completed`.

- [x] **CA-11: Primer arranque virgen en PyWebView real — Modos Normal/`--wake` y `--startup` (RF-17..RF-21, RF-24, RNF-1, RNF-5)**
  - **Condición de prueba:** Preparar estado virgen controlado (respaldo temporal seguro de archivos reales o clon temporal en `scratch/` y prueba en vivo en `core.py`), arrancar primero sin flags / `--wake` y luego repetir en estado virgen limpio con `--startup`.
  - **Comportamiento esperado:**
    - `build_onboarding_payload()` genera el guión en `< 1 ms` (`0` tokens LLM) y síntesis Vivienne completa en `< 1.5s` (sujeto a latencia de red Edge-TTS).
    - El Dock se expande limpiamente a **`514×339` px** lógicos sobre el reloj de Windows (sin recorte ni flash vacío).
    - `#preview-module` muestra la tarjeta de bienvenida con `[1]`, `[2]`, `[3]` y viñetas `•` sin tablas GFM ni LaTeX crudo; `#status-orb-text` muestra texto `<= 60` chars.
    - Vivienne comunica identidad, capacidades, invocación (*"Oye Akai"*) e invitación abierta a conocerse.
    - Al finalizar la locución (`on_tts_finished('onboarding')`), el Dock **no** colapsa a Standby, pasa a estado visual `ESCUCHANDO...` y abre automáticamente el micrófono (`LISTENING`).
    - `config.json` queda sellado atómicamente con `"onboarding_completed": true`, y un segundo arranque posterior (`--wake` o `--startup`) ya no repite la presentación.
  - **Pasa / Falla:**
    - **PASA** si en ambos modos (`--wake`/normal y `--startup`) se cumplen voz, tarjeta, geometría 514px, apertura de micrófono y sellado único de `onboarding_completed: true`.
    - **FALLA** si entra directo a escucha muda, colapsa tras hablar como `'startup'`, muestra tablas/LaTeX rotos o no sella `config.json`.

- [x] **CA-12: Primer arranque virgen sin internet (Anti-Glitch) y con `--standby` diferido (RF-21, RF-22, RNF-3)**
  - **Condición de prueba:**
    1. Simular estado virgen (`onboarding_completed: false`) sin conexión a internet (o falla controlada de red/TTS) al iniciar en `--wake` / `--startup`.
    2. Simular estado virgen (`0/3`) arrancando con `--standby`. Luego activar interactivamente (clic `"Despertar Akai"` en System Tray o Wake Word / `--wake` secundario).
  - **Comportamiento esperado:**
    1. Sin internet: aplica regla Anti-Glitch — permanece invisible en `STANDBY` sin levantar dock vacío, registra incidencia en `logs/akai.log` y conserva `"onboarding_completed": false`. Al reiniciar posteriormente con internet, ejecuta la bienvenida.
    2. Con `--standby`: realiza el Auto-Bootstrap en `< 20 ms`, permanece silenciosamente oculto en `STANDBY` con `"onboarding_completed": false`; al ocurrir la primera activación interactiva, ejecuta la Presentación de Bienvenida completa antes del flujo normal y entonces sella `"onboarding_completed": true`.
  - **Pasa / Falla:**
    - **PASA** si sin red no levanta dock vacío y conserva `false`, y con `--standby` respeta reposo inicial ejecutando bienvenida en el primer despertar.
    - **FALLA** si levanta dock en blanco sin red, sella `true` sin hablar o rompe el silencio de `--standby`.

---

### 2.5. Bloque Transversal

- [x] **CA-13: Integridad de `tray_manager.py`, Zero-Bloatware y Tolerancia Silenciosa (RF-23, RNF-2, RNF-3)**
  - **Condición de prueba:**
    1. Ejecutar `git diff src/backend/tray_manager.py` y `git diff requirements.txt`.
    2. Medir CPU del proceso en reposo (`STANDBY`), uso de VRAM dedicada en RTX 2060 (vía `nvidia-smi`) y revisar `logs/akai.log`.
  - **Comportamiento esperado:**
    - `git diff src/backend/tray_manager.py` y `git diff requirements.txt` están 100% vacíos.
    - CPU en `STANDBY` es `~0.00%`; VRAM adicional en RTX 2060 es `0 MB`; `0` ventanas emergentes de error del SO.
  - **Pasa / Falla:**
    - **PASA** si `tray_manager.py` y `requirements.txt` no tuvieron cambios y las métricas cumplen Zero-Bloatware.
    - **FALLA** si `tray_manager.py` fue modificado, se añadieron dependencias o hay consumo anómalo/popups.

---

## 3. Pruebas de Estrés, Casos Límite y Puntos de Fallo (`PF-01` a `PF-12`)

- [x] **PF-01: Red caída durante bienvenida + recuperación en arranque posterior**
  - **Paso:** En sandbox/estado virgen con red bloqueada en `_wait_for_internet_connection`, arrancar `--startup` o `--wake`. Verificar `is_standby == True`, `dock_window` oculto, `onboarding_completed == False` y log en `logs/akai.log`. Restablecer red y reiniciar: verificar ejecución normal de bienvenida y sellado `true`.
  - **Criterio:** **PASA** si no hay dock vacío ni excepción no manejada y recupera al volver red; **FALLA** si sella `true` en offline o deja ventana colgada.

- [x] **PF-02: Fallo total de cascada Edge-TTS (`Vivienne -> Catalina -> Dalia` retornando `None`)**
  - **Paso:** Con internet activo pero `synthesize_speech_bytes` retornando `None` (simulando caída de endpoint Microsoft TTS), disparar `_run_onboarding_presentation()`.
  - **Criterio:** **PASA** si activa Regla Anti-Glitch (Dock permanece oculto en `STANDBY`, `onboarding_completed == False`, log registrado); **FALLA** si muestra el dock mudo o marca `onboarding_completed = True`.

- [x] **PF-03: Corrupción simultánea de `config.json` (con y sin otro indicador válido)**
  - **Paso:**
    1. Corromper `config.json` (`"{corrupto"`) manteniendo `long_term_memory.json` válido $\rightarrow$ `run_bootstrap()`.
    2. Corromper `config.json`, `long_term_memory.json` y `last_session_context.json` a la vez $\rightarrow$ `run_bootstrap()`.
  - **Criterio:** **PASA** si (1) respalda `config.json.corrupt.bak`, loguea y regenera con `onboarding_completed: true` (`is_first_run=False`); y (2) respalda los 3 `.corrupt.bak`, loguea y regenera `config.json` con `onboarding_completed: false` (`is_first_run=True`); **FALLA** si clasifica al revés o pierde el respaldo.

- [x] **PF-04: Primer arranque sin archivo `.env` y con `GROQ_API_KEY` vacía**
  - **Paso:** Ejecutar `run_bootstrap(repo_root=tmp)` sin `.env`, y luego con `.env` conteniendo `GROQ_API_KEY=`. Instanciar también `InstantAckSpeaker(api_key="")`.
  - **Criterio:** **PASA** si bootstrap finaliza en `< 20 ms`, registra `[WARNING]` silencioso en `logs/akai.log`, no muestra popups y `_run_onboarding_presentation()` funciona normalmente (`0` llamadas a Groq/LLM); **FALLA** si lanza excepción o bloquea el arranque.

- [x] **PF-05: Despertar desde `--standby` con `onboarding_pending=True` por los 3 canales + protección ante doble disparo rápido**
  - **Paso:** Arrancar con `--standby` en estado virgen (`onboarding_completed: false`) y probar activación por: (a) clic `"Despertar Akai"` en Tray, (b) segunda instancia `core.py --wake`, y (c) Wake Word *"Oye Akai"* (verificando que `AudioEngine._listen_loop` recibe `intercepted=True` y **no** abre el micrófono encima de Vivienne mientras habla), además de pulsar 2 veces seguidas `"Despertar Akai"`.
  - **Criterio:** **PASA** si lanza exactamente 1 presentación de bienvenida, no graba sobre la voz de Vivienne y abre el micrófono solo al concluir `on_tts_finished('onboarding')`; **FALLA** si duplica la locución o abre grabación simultánea.

- [x] **PF-06: Cancelación o Barge-In (`✕` / `Escape`) antes y durante la presentación de bienvenida**
  - **Paso:** (a) Simular cierre/excepción en `evaluate_js` antes de despachar `playAkaiVoice` $\rightarrow$ verificar `onboarding_completed == False`; (b) Iniciar presentación real en PyWebView y pulsar `✕` a mitad de locución (`request_standby()`).
  - **Criterio:** **PASA** si en (a) permanece `false`; y en (b) el audio se detiene limpiamente, pasa a `STANDBY` y `on_tts_finished('onboarding')` no reabre el micrófono tras el colapso (`if is_standby: return`); **FALLA** si el micrófono se reabre después de pulsar `✕` o sella `true` sin haber despachado.

- [x] **PF-07: Casos límite en parser de `user_profile.py` (falsos positivos `"Soy una..."`, apodos, LTM parcial y caché `mtime`)**
  - **Paso:** Probar `get_user_profile()` con:
    1. LTM real (contiene `"Mi nombre es Fabricio Moreno..."`, `"Soy una persona altamente interesada..."`, `"ser llamado A.Z.Badger en lugar de Fabricio"`).
    2. LTM solo con nombre (`"Me llamo Sofía"`), sin ubicación.
    3. LTM solo con ubicación (`"Ubicación: Medellín, Colombia"`), sin nombre.
    4. Medir tiempo promedio de 100 llamadas consecutivas en caliente (`< 0.1 ms` por llamada) y verificar invalidación inmediata tras editar `long_term_memory.json`.
  - **Criterio:** **PASA** si (1) extrae `name="Fabricio"` (nunca `"una"` ni `"A.Z.Badger"`), (2) `name="Sofía", location_text=None`, (3) `name=None, location_text="Medellín, Colombia"`, y (4) latencia en caliente `< 0.1 ms` con actualización inmediata tras cambio en disco; **FALLA** ante cualquier falso positivo o caché obsoleto.

- [x] **PF-08: Geocodificación dinámica multi-segmento, invalidación de caché y fallo de red Open-Meteo**
  - **Paso:**
    1. Limpiar `weather_location_cache` y llamar `fetch_local_weather("San Francisco, Ciudad de Panamá, Panamá", repo_root=tmp)` verificando resolución a `"Ciudad de Panamá"` (no San Francisco, California) y escritura atómica en `config.json`.
    2. Segunda llamada con la misma cadena verificando reutilización de caché (`0` llamadas a geocoding-api).
    3. Cambiar LTM a `"Vivo en Madrid, España"` y verificar re-geocodificación automática a `"Madrid"`.
    4. Simular timeout/error en `urllib.request.urlopen` verificando retorno `None` y log silencioso sin crash.
  - **Criterio:** **PASA** si resuelve ciudades correctamente, cachea, invalida al cambiar texto y retorna `None` silenciosamente en fallo de red; **FALLA** si resuelve a California, usa caché obsoleto o lanza excepción.

- [x] **PF-09: Protección TCP y contratos en `lighting_devices.json` vacío o dispositivo ausente**
  - **Paso:** Con `lighting_devices.json` = `{"devices": {}}`, interceptar/auditar `send_raw_magic_home_packet` / `socket.socket` y ejecutar `"enciende las luces"`, `"apaga la luz del monitor"`, `"pon el modo akai"`, `"apaga"` $\rightarrow$ `"todas"`, y `MagicHomeController().set_power("all", True)`.
  - **Criterio:** **PASA** si hay `0` sockets TCP creados/conectados, todas las respuestas cumplen el contrato de 4 campos con cortesía (`espera_respuesta=False`) y `MagicHomeController` retorna `success=False` sin excepciones; **FALLA** si intenta conectar a `192.168.x.2`/`6` o lanza error.

- [x] **PF-10: Idempotencia en migración de `lighting_scenes.json` y restauración selectiva de escena base**
  - **Paso:** En sandbox con `lighting_scenes.json` conteniendo `modo_normal`, `modo_akai`, `modo_calido`, `modo_cine` (sin `modo_2022`), ejecutar `run_bootstrap(repo_root=tmp)`. Verificar que `modo_2022` se inyecta y `modo_cine` permanece idéntico; volver a ejecutar y verificar que no reescribe el archivo.
  - **Criterio:** **PASA** si restaura `modo_2022`, preserva `modo_cine` intacto y evita I/O en la segunda pasada; **FALLA** si borra `modo_cine` o reescribe innecesariamente.

- [x] **PF-11: Validación visual y de parser Markdown en `#preview-module` (`514×339` px)**
  - **Paso:** Inspeccionar visualmente el Dock durante `_run_onboarding_presentation()` en PyWebView real y verificar el HTML generado por `parse_markdown_to_html(payload["modulo_izquierdo"])`.
  - **Criterio:** **PASA** si contiene `.cards-container` con 3 `.card` (`[1]`, `[2]`, `[3]`) y `<ul><li>`, sin `<table>` ni sintaxis LaTeX cruda, legible sin solapamientos dentro del panel `#preview-module`, y `len(texto_orbe) <= 60`; **FALLA** si hay recortes graves, texto > 60 chars o markdown incompatible.

- [x] **PF-12: Limpieza final del área de trabajo y comprobación post-QA**
  - **Paso:** Restaurar cualquier respaldo temporal si se probó en entorno aislado, verificar integridad de los archivos reales de `src/akai_brain/` y `.env`, eliminar toda carpeta/script temporal en `scratch/`, y ejecutar:
    ```bash
    git status --short
    ```
  - **Criterio:** **PASA** si `scratch/` está limpio, los datos locales del desarrollador están 100% intactos y `git status` muestra únicamente los archivos versionados previstos de Spec 020 (ningún archivo dinámico ni temporal); **FALLA** si quedan residuos temporales o archivos dinámicos sucios en Git.

---

## 4. Resumen Ejecutivo de Certificación QA (`25/25 PASA`)

- **Resultado Global:** **25/25 ítems certificados (`CA-01`..`CA-13` y `PF-01`..`PF-12`)** tras 2 rondas de auditoría E2E (sanitización Git, pruebas unitarias/estrés en sandbox aislado y ejecución real en ventanas PyWebView/WebView2 de escritorio).
- **Métricas Reales Medidas (Post-Fix):**
  - **Latencia de Auto-Bootstrap (`run_bootstrap`):**
    - Arranque real `core.py` PyWebView: **`5.25 ms`** (entorno virgen `0/3`, creando los 5 archivos) y **`12.37 ms`** (entorno real creando `config.json`).
    - Benchmark 10 corridas vírgenes con `.env`: `min=6.55 ms`, `max=9.378 ms`, **`avg=7.657 ms`** (`< 20.0 ms`).
    - Benchmark 10 corridas vírgenes sin `.env`: `min=6.803 ms`, `max=8.310 ms`, **`avg=7.372 ms`**; 5 subprocesos fríos sin `.env`: **`7.533–8.565 ms`** (`< 20.0 ms` en el 100%).
    - Migración no destructiva (`CA-05` / `PF-10`): **`18.451 ms`** en pasada 1; 0 reescrituras (`mtime_ns` idéntico) en pasada 2.
  - **Bienvenida y Síntesis Vocal (Vivienne `Edge-TTS`):**
    - Generación determinista `build_onboarding_payload()`: **`0.0482 ms`** (`0` tokens LLM).
    - Síntesis Vivienne (`119,952 bytes` MP3): **`1.097 s`** y **`1.020 s`** (`< 1.5 s`).
  - **Renderizado Visual WebView2 (`#preview-module`, `514×339` px lógicos / `899×593` px físicos a `175%` DPI):**
    - `pcScrollH = 306 <= pcClientH = 306` (`0` px de overflow), `0` solapamientos, `3` `.card` (`[1]`, `[2]`, `[3]`) + `3` `<ul><li>` nítidos sin atenuación, `len(texto_orbe) = 15 <= 60`, `0` tablas ni LaTeX.
  - **Zero-Bloatware, Caché y Hardware:**
    - Consumo de CPU en reposo (`STANDBY`): **`0.0%`**.
    - VRAM dedicada en **NVIDIA GeForce RTX 2060**: **`0 MB`** (`nvidia-smi --query-compute-apps` sin procesos de Akai/Python).
    - Caché RAM `user_profile.py` (`get_user_profile`): **`0.06168 ms`** por llamada en caliente (`< 0.1 ms`).
    - `git diff src/backend/tray_manager.py` y `git diff requirements.txt`: **vacíos** (`0` dependencias nuevas, System Tray 100% intacto).
  - **Higiene, Privacidad y Limpieza:**
    - **`0` literales personales / IPs / MACs / `panama`** fuera de datos locales (`AppUserModelID = "azbadger.akai.assistant.v1"` preservado).
    - **`0` procesos zombi** (`python.exe`, `pythonw.exe`, `agy.exe` hijos).
    - **6/6 archivos locales reales** (`.env`, `long_term_memory.json`, `.bak`, `last_session_context.json`, `lighting_devices.json`, `lighting_scenes.json`) verificados con **coincidencia SHA256 exacta**; `scratch/` y temporales en `%TEMP%` eliminados por completo.
