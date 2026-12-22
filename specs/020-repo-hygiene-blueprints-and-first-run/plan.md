# Plan de Arquitectura Técnica — Spec 020: Higiene del Repositorio, Sistema de Auto-Bootstrap por Blueprints, Desacoplamiento Total de Identidad y Experiencia de Primera Ejecución

**Estado:** Aprobado para Implementación  
**Área:** Higiene Git (`.gitignore`, `git rm --cached`, `.env.example`) / Auto-Bootstrap & Migración (`blueprints/`, `src/backend/bootstrap.py`) / Perfil Dinámico (`src/backend/user_profile.py`) / Desacoplamiento Personal (`core.py`, `fast_path_router.py`, `antigravity_daemon.py`, `instant_ack.py`, `magichome_mcp/controller.py`, `AGENTS.md`, `SKILL.md`) / Onboarding de Primera Ejecución  
**Alcance del Roadmap:** Sección 3 de [docs/roadmap.md](../../docs/roadmap.md) + Desacoplamiento Portable + Experiencia de Instalación Virgen / *Factory Reset*  
**Especificación:** [specs/020-repo-hygiene-blueprints-and-first-run/spec.md](spec.md)  
**Fecha:** Noviembre 2026  
**Autor:** SDD Software Architect

---

## 1. Visión General y Objetivos Técnicos

La **Spec 020** consolida la portabilidad *out-of-the-box*, la higiene del repositorio y el desacoplamiento total de identidad de Akai OS Assistant manteniendo intacta la experiencia del entorno actual del desarrollador (**paridad funcional transparente**) y cero regresión sobre el rendimiento:

1. **Bloque A — Higiene del Repositorio y Regla Zero Data Loss:**
   - Reforzar [.gitignore](../../.gitignore) para excluir `config.json`, `.env`, los 4 archivos JSON dinámicos de `src/akai_brain/` (más `.bak`), `*.tmp`, `scratch/`, `*.corrupt.bak`, `logs/` y `*.log`.
   - Publicar `.env.example` versionado con `PICOVOICE_ACCESS_KEY`, `WAKE_WORD_MODEL_PATH` y `GROQ_API_KEY` sin secretos reales.
   - Desvincular del índice de Git con `git rm --cached` los archivos dinámicos/privados actualmente rastreados sin eliminar ni alterar las copias reales en disco.

2. **Bloque B — Carpeta `blueprints/` y Motor `src/backend/bootstrap.py`:**
   - Centralizar los 5 blueprints canónicos versionados en `blueprints/` en la raíz del repositorio bajo el manifiesto único `BLUEPRINT_MANIFEST`.
   - Ejecutar `run_bootstrap(repo_root=...)` al comienzo de `main()` en [src/backend/core.py](../../src/backend/core.py), **antes** de instanciar `LtmManager`, `AntigravityDaemon`, `FastPathRouter`, `InstantAckSpeaker`, `SearchEngine` o `CachedAcksManager`, en **< 20 ms**.
   - Proveer creación atómica (`.tmp` + `os.replace`), migración no destructiva mediante *deep merge* de claves faltantes (preservando colecciones, ajustes y escenas personalizadas como `modo_cine`), recuperación silenciosa de JSON corruptos (`.corrupt.bak` + `logs/akai.log`), verificación silenciosa de `.env`, y helpers atómicos para `config.json`.

3. **Bloque C — Perfil Dinámico (`src/backend/user_profile.py`) y Desacoplamiento Total:**
   - Eliminar el 100% de referencias personales hardcodeadas (`"Fabricio"`, `"San Francisco, Ciudad de Panamá"`, `8.9897`, `-79.5028`, `"panama"`, `192.168.x.2`, `192.168.x.6`, `<MAC_MONITOR>`, `<MAC_CAMA>`) del código fuente, prompts dinámicos, `AGENTS.md`, `SKILL.md` y `magichome_mcp/controller.py` (manteniendo intacto `AppUserModelID = "azbadger.akai.assistant.v1"`).
   - Leer nombre, ubicación y pronombres dinámicamente desde `src/akai_brain/long_term_memory.json` con caché en RAM por `(st_mtime_ns, st_size)` (`< 0.1 ms`), resolver clima local dinámicamente vía Open-Meteo Geocoding + Forecast API con caché en `config.json` (`weather_location_cache`), y operar dispositivos domóticos exclusivamente desde `src/akai_brain/lighting_devices.json` vía `DeviceManager`.
   - Preservar **paridad funcional transparente** en el equipo local del desarrollador integrando en su `src/akai_brain/long_term_memory.json` local la preferencia de trato cercano, técnico y con pronombres masculinos que antes solo vivía en `AGENTS.md`.

4. **Bloque D — Detección de Primera Ejecución (`is_first_run`) y Presentación de Bienvenida:**
   - Ejecutar un **Sondeo Pre-Bootstrap** antes de crear archivos en disco evaluando los 3 indicadores de estado (`config.json`, `long_term_memory.json`, `last_session_context.json`), evitando falsos disparos en máquinas preexistentes y manejando corrupción de `config.json`.
   - En `is_first_run == True`, ejecutar `_run_onboarding_presentation()`: guión determinista local (`0` tokens LLM) con Vivienne TTS (`< 1.5s`), expansión previa del Dock (`has_left_module=True`, `514×339` px), tarjeta visual en `#preview-module` (tarjetas `[1]`, `[2]`, `[3]` + `•`, 0 tablas ni LaTeX), `audioType = 'onboarding'` para abrir micrófono automáticamente al finalizar sin colapso `'startup'`, regla Anti-Glitch ante falta de red/TTS y sellado atómico exclusivo de `"onboarding_completed": true` tras confirmar el despacho exitoso a `dock_window`.
   - Soportar los 4 modos CLI (`normal`/`--wake`, `--startup`, `--standby` diferido a primera activación interactiva, y `--test-greeting`).

### Principios Arquitectónicos Innegociables
- **Zero-Bloatware & Cero Dependencias Nuevas:** `0.00%` CPU en `STANDBY`, `0 MB` VRAM en RTX 2060, **0** paquetes nuevos en [requirements.txt](../../requirements.txt) (solo librería estándar Python) y **0** frameworks de testing (`pytest`/`unittest`).
- **System Tray 100% Intacto:** [src/backend/tray_manager.py](../../src/backend/tray_manager.py) permanece sin ninguna modificación (`git diff` vacío).
- **Hilo UI PyWebView No Bloqueante:** Geocoding, Forecast API, Edge-TTS y sockets TCP `5577` se ejecutan en `BackendAsyncLoop` o hilos demonio; nunca bloquean el hilo WinForms/WebView2.
- **Tolerancia a Fallos Silenciosa:** Cero ventanas emergentes de error de Windows; toda anomalía (JSON corrupto, `.env` faltante, sin red, fallo TTS, clima no configurado, luces vacías) se registra limpiamente en `logs/akai.log` y retorna a estado seguro.
- **Contrato Estricto de 4 Campos JSON & Cascada Vocal:** `{voz, texto_orbe (<= 60 chars), modulo_izquierdo, espera_respuesta}` y `VOICE_CASCADE` (`Vivienne -> Catalina -> Dalia`, `xml:lang='es-ES'`).

---

## 2. Diagramas de Arquitectura y Flujos de Datos

### 2.1. Sondeo Pre-Bootstrap, Auto-Bootstrap y Recuperación (`src/backend/bootstrap.py`)

```mermaid
flowchart TD
    BootStart["main() en core.py (antes de instanciar servicios)"] --> Probe["Sondeo Pre-Bootstrap sobre 3 indicadores: config.json, long_term_memory.json, last_session_context.json"]
    Probe --> HasValidCfg{"config.json existe y es dict JSON valido?"}

    HasValidCfg -- "Si" --> ReadFlag["is_first_run = not bool(config.get('onboarding_completed', False))"]
    HasValidCfg -- "No (falta o corrupto)" --> CheckSiblings{"Existe al menos otro indicador valido (LTM o session_context)?"}
    CheckSiblings -- "Si (equipo existente)" --> SeedTrue["seed onboarding_completed = True, is_first_run = False"]
    CheckSiblings -- "No (0/3 o todos corruptos)" --> SeedFalse["seed onboarding_completed = False, is_first_run = True"]

    ReadFlag --> ManifestLoop
    SeedTrue --> ManifestLoop
    SeedFalse --> ManifestLoop

    ManifestLoop["Iterar BLUEPRINT_MANIFEST (5 entradas) < 20 ms"] --> FileExists{"Archivo destino existe?"}
    FileExists -- "No" --> CreateAtomic["Crear padre + escribir blueprint atomico (.tmp + os.replace)"]
    FileExists -- "Si" --> ValidSchema{"JSON valido y estructura compatible?"}
    ValidSchema -- "No" --> BackupCorrupt["Mover a .corrupt.bak + logging.warning en logs/akai.log + regenerar desde blueprint"]
    ValidSchema -- "Si" --> DeepMerge["Deep-merge no destructivo de claves faltantes"]
    DeepMerge --> Changed{"Hubo claves inyectadas?"}
    Changed -- "Si" --> WriteAtomic["Escribir atomico (.tmp + os.replace)"]
    Changed -- "No" --> SkipWrite["No reescribir en disco (0 I/O extra)"]

    CreateAtomic --> EnvCheck["Verificacion silenciosa de .env (logging.warning si falta .env o GROQ_API_KEY)"]
    BackupCorrupt --> EnvCheck
    WriteAtomic --> EnvCheck
    SkipWrite --> EnvCheck
    EnvCheck --> ReturnRes["Retornar BootstrapResult(is_first_run, created, migrated, recovered, elapsed_ms)"]
```

### 2.2. Flujo de Primera Ejecución por Modos CLI y Sellado Anti-Glitch (`src/backend/core.py`)

```mermaid
flowchart TD
    BootDone["BootstrapResult + onboarding_pending = is_first_run"] --> CliMode{"Modo de arranque CLI"}

    CliMode -- "Normal / --wake" --> CheckFirst1{"onboarding_pending?"}
    CheckFirst1 -- "No" --> NormalWake["wake_up_to_listening() -> LISTENING"]
    CheckFirst1 -- "Si" --> DeferOnb["is_standby=True oculto + hilo _run_onboarding_presentation()"]

    CliMode -- "--startup" --> CheckFirst2{"onboarding_pending?"}
    CheckFirst2 -- "No" --> Greet["Hilo _run_startup_greeting()"]
    CheckFirst2 -- "Si" --> DeferOnb

    CliMode -- "--test-greeting" --> CheckFirst3{"onboarding_pending?"}
    CheckFirst3 -- "No" --> Greet
    CheckFirst3 -- "Si" --> DeferOnb

    CliMode -- "--standby" --> StayStandby["Permanecer oculto en STANDBY (onboarding_pending=True, onboarding_completed=False)"]
    StayStandby --> UserWake["Primera activacion interactiva: Tray / SingleInstance / Wake Word 'Oye Akai'"]
    UserWake --> LockGuard["Acquirir _onboarding_lock (skip _execute_recording_cycle si fue Wake Word)"]
    LockGuard --> DeferOnb

    DeferOnb --> NetCheck{"Internet y TTS Vivienne disponibles?"}
    NetCheck -- "No" --> AntiGlitch["Regla Anti-Glitch: log en logs/akai.log, permanecer oculto en STANDBY, onboarding_completed=False"]
    NetCheck -- "Si" --> WaitDom["Esperar _dock_loaded_event + construir guion determinista (0 tokens LLM)"]
    WaitDom --> DispatchUI["onboarding_pending=False -> set_dock_hit_region(True) 514px -> set_window_visible(True) -> playAkaiVoice(..., 'onboarding')"]
    DispatchUI --> Seal["mark_onboarding_completed(repo_root) -> config.json onboarding_completed=True"]
    Seal --> AudioEnd["Frontend llama on_tts_finished('onboarding')"]
    AudioEnd --> StandbyAbort{"Usuario presiono X (is_standby==True)?"}
    StandbyAbort -- "Si" --> AbortMic["No abrir microfono"]
    StandbyAbort -- "No" --> AutoMic["audio_engine_instance.trigger_auto_mic() -> LISTENING"]
```

### 2.3. Flujo de Datos Desacoplado: Identidad LTM, Clima Dinámico y Domótica Local (Bloque C)

```mermaid
flowchart LR
    LTM["src/akai_brain/long_term_memory.json"] -->|"mtime_ns + size cache (< 0.1 ms)"| Profile["user_profile.get_user_profile() -> UserProfile(name, location_text, pronouns)"]
    Devices["src/akai_brain/lighting_devices.json"] -->|"mtime cache (< 0.05 ms)"| DevMgr["DeviceManager (fast_path_router.py)"]

    Profile -->|"name / location_text"| Core["core.py (_run_startup_greeting, despedida)"]
    Profile -->|"name / location_text"| FPR["fast_path_router.py (clima, clarify_*, fallback)"]
    Profile -->|"name"| Daemon["antigravity_daemon.py (fallback vacio)"]
    Profile -->|"name"| Ack["instant_ack.py (prompts dinamicos)"]

    Profile -->|"location_text"| Weather["user_profile.fetch_local_weather()"]
    Weather -->|"Cache hit/miss"| Config["config.json (weather_location_cache)"]
    Weather -->|"Geocoding segmentos + Forecast"| OpenMeteo["Open-Meteo APIs (sin API key)"]

    DevMgr -->|"devices != {}"| TCP["Sockets TCP 5577 locales"]
    DevMgr -->|"devices == {}"| Polite["FastPathResult cortes (0 sockets TCP)"]
```

---

## 3. Especificación Técnica de Componentes

### 3.1. Bloque A: Higiene Git (`.gitignore`, `.env.example`, `git rm --cached`)

#### 3.1.1. Reglas de [`.gitignore`](../../.gitignore)
Preservar las reglas vigentes de `.gitignore` (`.venv/`, `.vscode/`, `logs/`, `*.bak`, `*.log`, `__pycache__/`, `*.pyc`, `src/akai_brain/.git`, `src/akai_brain/*.bak`, entradas heredadas Tuya) e incorporar explícitamente las entradas obligatorias de Spec 020:

```gitignore
# Spec 020: Configuración local, secretos y estado dinámico por máquina
config.json
.env
src/akai_brain/last_session_context.json
src/akai_brain/long_term_memory.json
src/akai_brain/long_term_memory.json.bak
src/akai_brain/lighting_devices.json
src/akai_brain/lighting_scenes.json

# Spec 020: Artefactos efímeros, scratch y respaldos de recuperación JSON
*.tmp
*.corrupt.bak
scratch/
```

> **Garantía de versionado:** `.env.example`, `blueprints/*.blueprint.json`, `src/akai_brain/AGENTS.md` y `src/akai_brain/.agents/skills/` **no** coinciden con ninguna regla de exclusión y permanecen bajo control de versiones.

#### 3.1.2. Plantilla [`.env.example`](../../.env.example)
Archivo versionado en la raíz con marcadores documentados y valores vacíos (`0` secretos):

```dotenv
# ==============================================================================
# Akai OS Assistant — Variables de Entorno de Ejemplo (.env.example)
# Copia este archivo como '.env' en la raíz del proyecto y completa tus claves.
# NUNCA subas el archivo '.env' real al control de versiones.
# ==============================================================================

# API Key de Groq para acuses instantáneos de voz (InstantAckSpeaker)
GROQ_API_KEY=

# Ruta opcional a modelo personalizado de Wake Word (OpenWakeWord por defecto usa models/oye_akai.onnx)
WAKE_WORD_MODEL_PATH=

# Clave opcional heredada de Picovoice Porcupine (si se habilita motor alternativo)
PICOVOICE_ACCESS_KEY=
```

#### 3.1.3. Desvinculación Segura del Índice Git (`git rm --cached`)
Antes de ejecutar `git rm --cached`, confirmar existencia de cada archivo real en disco; ejecutar únicamente:
```bash
git rm --cached .env src/akai_brain/last_session_context.json src/akai_brain/long_term_memory.json src/akai_brain/lighting_devices.json src/akai_brain/lighting_scenes.json
```
*(Si `src/akai_brain/long_term_memory.json.bak` o `config.json` aparecieran rastreados en `git ls-files`, desvincularlos también con `--cached --ignore-unmatch`)*. Queda **terminantemente prohibido** usar `git rm` sin `--cached`, `git checkout`, `git restore` o sobrescribir las copias locales en disco.

---

### 3.2. Bloque B: Carpeta `blueprints/` y Módulo [`src/backend/bootstrap.py`](../../src/backend/bootstrap.py)

#### 3.2.1. Catálogo Canónico en `blueprints/`

1. **`blueprints/config.blueprint.json`** $\rightarrow$ `config.json`:
   ```json
   {
     "schema_version": 1,
     "onboarding_completed": false,
     "voice_volume": 1.0,
     "ui": {
       "spatial_memory": {
         "expanded_window": {
           "x": null,
           "y": null,
           "width": 860,
           "height": 520,
           "monitor": null,
           "has_custom_geometry": false
         },
         "mini_widget": {
           "x": null,
           "y": null,
           "monitor": null,
           "has_custom_position": false
         }
       }
     },
     "weather_location_cache": null
   }
   ```
   *(Compatible con los defaults de `session_expanded_state` y `session_mini_state` en `core.py`, con `voice_volume: 1.0` listo para Spec 022 y `weather_location_cache` para caché de geocodificación).*

2. **`blueprints/last_session_context.blueprint.json`** $\rightarrow$ `src/akai_brain/last_session_context.json`:
   ```json
   {
     "session_turns": []
   }
   ```

3. **`blueprints/long_term_memory.blueprint.json`** $\rightarrow$ `src/akai_brain/long_term_memory.json`:
   ```json
   {
     "next_id": 1,
     "contexto_general": [],
     "reglas": [],
     "contexto_usuario": []
   }
   ```

4. **`blueprints/lighting_devices.blueprint.json`** $\rightarrow$ `src/akai_brain/lighting_devices.json`:
   ```json
   {
     "devices": {}
   }
   ```

5. **`blueprints/lighting_scenes.blueprint.json`** $\rightarrow$ `src/akai_brain/lighting_scenes.json`:
   Contiene `"default_scene": "modo_normal"` y exclusivamente las **4 escenas base protegidas** (`modo_normal`, `modo_akai`, `modo_calido`, `modo_2022`) con la misma estructura exacta de `ScenesDatabase` (`name`, `description`, `actions`) de `src/akai_brain/magichome_mcp/types.py`, **sin** `modo_cine` ni IPs/MACs.

#### 3.2.2. Diseño Interno de `src/backend/bootstrap.py`
Estructuras de datos y contrato público con tipado estático estricto:

```python
@dataclass(frozen=True)
class BlueprintEntry:
    key: str
    blueprint_rel: str
    target_rel: str
    is_state_indicator: bool = False
    required_dict_keys: Tuple[str, ...] = ()
    required_list_keys: Tuple[str, ...] = ()

@dataclass(frozen=True)
class BootstrapResult:
    is_first_run: bool
    created_files: List[str]
    migrated_files: List[str]
    recovered_files: List[str]
    elapsed_ms: float
    onboarding_completed: bool
    indicator_count_before: int
```

- **`BLUEPRINT_MANIFEST`**: Tupla inmutable de las 5 entradas `BlueprintEntry`:
  1. `config` (`blueprints/config.blueprint.json` $\rightarrow$ `config.json`, `is_state_indicator=True`)
  2. `last_session_context` (`blueprints/last_session_context.blueprint.json` $\rightarrow$ `src/akai_brain/last_session_context.json`, `is_state_indicator=True`, `required_list_keys=("session_turns",)`)
  3. `long_term_memory` (`blueprints/long_term_memory.blueprint.json` $\rightarrow$ `src/akai_brain/long_term_memory.json`, `is_state_indicator=True`, `required_list_keys=("contexto_general", "reglas", "contexto_usuario")`)
  4. `lighting_devices` (`blueprints/lighting_devices.blueprint.json` $\rightarrow$ `src/akai_brain/lighting_devices.json`, `is_state_indicator=False`, `required_dict_keys=("devices",)`)
  5. `lighting_scenes` (`blueprints/lighting_scenes.blueprint.json` $\rightarrow$ `src/akai_brain/lighting_scenes.json`, `is_state_indicator=False`, `required_dict_keys=("scenes",)`)

- **Sondeo Pre-Bootstrap (`_probe_previous_state(repo_root, manifest)`):**
  Se ejecuta **antes** de escribir o crear ningún archivo en disco:
  1. Evalúa los 3 indicadores (`config.json`, `long_term_memory.json`, `last_session_context.json`): registra existencia física (`indicator_count_before`) y validez JSON/tipo raíz (`dict` y contenedores requeridos válidos).
  2. `other_valid_exists = ltm_valid or session_ctx_valid`.
  3. Matriz exacta de decisión:
     - **`config_valid == True`:**
       - `onboarding_completed = bool(config_data.get("onboarding_completed", False))`
       - `is_first_run = not onboarding_completed`
       - `config_seed_onboarding = onboarding_completed` (si faltara la clave `onboarding_completed` en un `config.json` antiguo, se migra respetando `False`).
     - **`config_exists == False` (ausente) y `other_valid_exists == True` (`>= 1/3` existente):**
       - `config_seed_onboarding = True`
       - `is_first_run = False` (equipo preexistente del desarrollador $\rightarrow$ cero falsos disparos).
     - **`config_exists == True` pero `config_valid == False` (corrupto):**
       - Si `other_valid_exists == True`: `config_seed_onboarding = True`, `is_first_run = False` (Caso límite 7.1).
       - Si `other_valid_exists == False` (todos ausentes o corruptos): `config_seed_onboarding = False`, `is_first_run = True`.
     - **`0/3` existen en disco:**
       - `config_seed_onboarding = False`, `is_first_run = True`.

- **Validación Estructural, Recuperación de Corrupción y Escritura Atómica:**
  - `_validate_payload_structure(data, entry)`: verifica `isinstance(data, dict)`, `isinstance(data[k], dict)` para `required_dict_keys` si existen y `isinstance(data[k], list)` para `required_list_keys` si existen.
  - Si un archivo existente falla `json.load` o `_validate_payload_structure`:
    1. Respalda el contenido dañado atómicamente a `<target_path>.corrupt.bak` mediante `os.replace(target_path, corrupt_bak_path)` (si `os.replace` falla por archivo bloqueado, fallback `shutil.copy2`).
    2. Registra `WARNING` en `logs/akai.log` del `repo_root` activo (ver nota sobre pruebas aisladas en `repo_root` temporal).
    3. Regenera el archivo de forma atómica desde su blueprint (aplicando `config_seed_onboarding` si `entry.key == "config"`).
  - `_deep_merge_missing(target: Dict[str, Any], blueprint: Dict[str, Any]) -> bool`:
    - Recorre `(k, bp_val)` del blueprint:
      - Si `k not in target`: asigna `target[k] = copy.deepcopy(bp_val)` y marca `changed = True`.
      - Si `isinstance(bp_val, dict)` y `isinstance(target[k], dict)`: invoca recursivamente `_deep_merge_missing(target[k], bp_val)`.
      - Nunca sobrescribe escalares existentes ni muta listas de usuario (`contexto_usuario`, `reglas`, `session_turns`) ni borra claves adicionales (`modo_cine`, dispositivos registrados).
    - Caso especial `entry.key == "lighting_scenes"`: como el blueprint contiene las 4 escenas base protegidas dentro de `"scenes"`, `_deep_merge_missing` inyecta `default_scene` si faltara o cualquiera de las 4 escenas base si fue borrada, dejando `modo_cine` y demás escenas personalizadas intactas; si todas las claves ya existen, `changed == False` y **no** se escribe a disco.
  - `_write_json_atomic(target_path: str, payload: Dict[str, Any]) -> None`:
    - Garantiza `os.makedirs(os.path.dirname(target_path), exist_ok=True)`.
    - Escribe en `f"{target_path}.{os.getpid()}.{threading.get_ident()}.tmp"` con `indent=2, ensure_ascii=False`, `f.flush()`, y reemplaza con `os.replace(tmp_path, target_path)`. Limpia `.tmp` en `finally` si fallara antes del reemplazo.
    - Sin `os.fsync()` en bucle de 5 archivos durante bootstrap para garantizar latencia `< 5 ms` (total bootstrap `< 20 ms` RNF-1); `update_config_atomic` usa `_CONFIG_LOCK` para serializar lecturas/escrituras concurrentes.

- **Verificación Silenciosa de `.env` (`_check_env_silently(repo_root)`):**
  - Si `repo_root/.env` no existe: registra `WARNING` en `logs/akai.log` indicando copiar `.env.example` a `.env`.
  - Si `repo_root/.env` existe: verifica de forma ligera (sin dependencias ni bloqueo) que `GROQ_API_KEY` no esté ausente o vacío; si falta, registra `WARNING` en `logs/akai.log`. Nunca emite popups, voz ni excepciones.

- **Logging aislado por `repo_root`:**
  - Cuando `run_bootstrap(repo_root=...)` recibe un `repo_root` arbitrario (como un directorio temporal de QA), asegura que los mensajes `[Bootstrap]` se escriban tanto al logger estándar (`Bootstrap`, `propagate=False`) cuando apunta al repo principal, como directamente al archivo `<repo_root>/logs/akai.log` (creando `logs/` si falta) para que pruebas aisladas verifiquen los warnings sin contaminar el log principal.

- **Helpers Públicos Exportados en `src/backend/bootstrap.py`:**
  - `resolve_repo_root(repo_root: Optional[str] = None) -> str`
  - `load_blueprint(key: str, repo_root: Optional[str] = None) -> Dict[str, Any]`
  - `run_bootstrap(repo_root: Optional[str] = None) -> BootstrapResult`
  - `load_config(repo_root: Optional[str] = None) -> Dict[str, Any]`
  - `update_config_atomic(patch: Dict[str, Any], repo_root: Optional[str] = None) -> Dict[str, Any]` (realiza deep-merge de `patch` sobre el `config.json` actual bajo `_CONFIG_LOCK` y escribe atómicamente).
  - `mark_onboarding_completed(repo_root: Optional[str] = None) -> bool` (llama `update_config_atomic({"onboarding_completed": True}, repo_root=repo_root)` y retorna `True`/`False`).

---

### 3.3. Bloque C: Perfil Dinámico ([`src/backend/user_profile.py`](../../src/backend/user_profile.py)) y Desacoplamiento Total

#### 3.3.1. Diseño de `src/backend/user_profile.py`

1. **`UserProfile` y Caché por `mtime` (`< 0.1 ms`):**
   ```python
   @dataclass(frozen=True)
   class UserProfile:
       name: Optional[str] = None
       location_text: Optional[str] = None
       pronouns: Optional[str] = None
   ```
   - `get_user_profile(repo_root: Optional[str] = None, ltm_path: Optional[str] = None) -> UserProfile`:
     - Resuelve `ltm_path = <repo_root>/src/akai_brain/long_term_memory.json`.
     - Consulta `os.stat(ltm_path)`: clave de caché `(st.st_mtime_ns, st.st_size)` bajo `_PROFILE_CACHE_LOCK`. En caliente retorna la instancia cacheada en `< 0.02 ms`. Si el archivo no existe o falla JSON, retorna `UserProfile(None, None, None)` y registra `WARNING` si hubo corrupción.
   - **Extracción Segura de Nombre (`_extract_name_from_ltm(data)`):**
     - Recorre `contexto_usuario` y luego `reglas`.
     - **Guarda anti-apodo:** Omite frases de reemplazo de apodo en otro idioma (`"en inglés"`, `"en lugar de"`, `"apodo"`) para que la entrada `#4` (`"...ser llamado A.Z.Badger en lugar de Fabricio"`) no sobrescriba el nombre principal.
     - **Patrones ordenados por especificidad:**
       1. `r"(?:mi\s+nombre\s+es|me\s+llamo|nombre\s+del\s+usuario\s*[:=]|el\s+usuario\s+se\s+llama|su\s+nombre\s+es|ll[aá]mame)\s+([A-ZÁÉÍÓÚÜÑa-záéíóúüñ][A-Za-zÁÉÍÓÚÜÑáéíóúüñ'-]{1,29})"`
       2. `r"(?:^|[.,;]\s*)(?:hola,?\s+)?[Ss]oy\s+([A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]{1,25})(?:\s|,|\.|$)"` (sin `re.IGNORECASE` en el token capturado y filtrando `_NON_NAME_STOPWORDS` como `{"una", "un", "el", "la", "de", "del", "muy", "persona", "desarrollador", "programador", "estudiante", "ingeniero", "ingeniera", "usuario", "usuaria"}`). Esto garantiza que `"Soy una persona altamente interesada..."` en el LTM real **no** extraiga `"una"`.
       3. Fallback por título: si `title` contiene `"nombre"` (sin `"apodo"`) y `content` tiene `1..3` palabras sin verbos/stopword, toma el primer token capitalizado.
     - Normaliza inicial en mayúscula solo si venía todo en minúsculas (`"sofía"` $\rightarrow$ `"Sofía"`), preservando acentos y extrayendo el **primer nombre** (`"Fabricio"` desde `"Fabricio Moreno"`).
   - **Extracción Segura de Ubicación (`_extract_location_from_ltm(data)`):**
     - Patrón principal sobre `contexto_usuario` y `reglas`:
       `r"(?:vivo\s+en|resido\s+en|estoy\s+en|soy\s+de|radico\s+en|mi\s+ubicaci[oó]n\s+(?:es|:)|ubicaci[oó]n\s*[:=]|ciudad\s*[:=])\s*([^.;\n]+)"`
     - Recorta conectores de cláusula posterior (` y `, ` pero `, ` desde `) si aparecen y limpia puntuación final (`.`, `,`).
     - Fallback por título (`ubicaci[oó]n|residencia|ciudad`) si el contenido tiene `<= 6` palabras.
     - Ejemplo real: `"Vivo en San Francisco, Ciudad de Panamá, Panamá."` $\rightarrow$ `"San Francisco, Ciudad de Panamá, Panamá"`.
   - **Extracción de Pronombres (`_extract_pronouns_from_ltm(data)`):**
     - Detecta `"pronombres masculinos"` / `"trato masculino"` $\rightarrow$ `"masculino"`; `"pronombres femeninos"` / `"trato femenino"` $\rightarrow$ `"femenino"`; `"pronombres neutros"` / `"trato neutro"` $\rightarrow$ `"neutro"`; caso contrario `None`.

2. **Resolución Dinámica de Clima (`fetch_local_weather(location_text, repo_root=None) -> Optional[Tuple[float, str, str]]`):**
   - Si `not location_text or not location_text.strip()`: retorna `None` inmediatamente (cero llamadas HTTP).
   - **Caché de coordenadas en `config.json` (`weather_location_cache`):**
     - Lee `load_config(repo_root)`. Si `weather_location_cache` es `dict` con `query == location_text.strip()`, `display_city`, `lat`, `lon` numéricos válidos $\rightarrow$ omite Open-Meteo Geocoding API y salta directo al Forecast API.
     - Si el usuario edita su ubicación en LTM (`query != location_text.strip()`), se invalida automáticamente y re-geocodifica.
   - **Estrategia de Geocoding por Segmentos (`_geocode_location(location_text)`):**
     - Endpoint público sin API key: `https://geocoding-api.open-meteo.com/v1/search?name=<q>&count=10&language=es&format=json` (timeout `3.0s`).
     - Divide `segments = [s.strip() for s in location_text.split(",") if s.strip()]`.
     - Si `len(segments) >= 2`, toma `hint_tokens = normalize_tokens(segments[-1])` (país/región, ej. `"panama"`).
     - Prueba en orden de especificidad:
       1. Cada segmento desde `segments[0]` hasta `segments[-1]`:
          - Si el segmento no es el último (`i < len(segments) - 1`) y existen `hint_tokens`, exige coincidencia normalizada entre `hint_tokens` y `f"{r.get('country', '')} {r.get('admin1', '')} {r.get('admin2', '')}"` (evitando así que `"San Francisco"` resuelva a California, EE. UU. cuando la cadena es `"San Francisco, Ciudad de Panamá, Panamá"`).
          - Si un segmento específico (como `"San Francisco"`) no tiene resultado en Open-Meteo dentro de `"Panamá"`, avanza automáticamente al siguiente segmento (`"Ciudad de Panamá"`), que coincide con `country == "Panamá"` y retorna `display_city = "Ciudad de Panamá"`, `(lat, lon)`.
       2. Si `segments` tiene `len == 1` o ningún segmento filtró por hint, prueba la cadena completa y el primer resultado poblado válido como último recurso dentro de los segmentos dados.
     - Al resolver `(display_city, lat, lon)`, persiste atómicamente vía `update_config_atomic({"weather_location_cache": {"query": location_text.strip(), "display_city": display_city, "lat": lat, "lon": lon}}, repo_root=repo_root)`.
   - **Open-Meteo Forecast API:**
     - `https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,weather_code` (timeout `3.0s`).
     - Mapea `weather_code` a descripción natural en español (`cielo despejado`, `parcialmente nublado`, `nublado`, `niebla dispersa`, `llovizna intermitente`, `lluvia dispersa`, `tormenta eléctrica`, `clima templado`).
     - Retorna `(temp, desc, display_city)`; ante cualquier error de red o timeout, registra `WARNING` en `logs/akai.log` y retorna `None`.

#### 3.3.2. Plan de Intervención por Archivo (Desacoplamiento)

| Archivo | Cambios Exactos |
|---|---|
| [src/backend/core.py](../../src/backend/core.py) | • Mantener `SetCurrentProcessExplicitAppUserModelID("azbadger.akai.assistant.v1")`.<br>• Eliminar import y función `_fetch_panama_weather()`.<br>• Importar `run_bootstrap`, `mark_onboarding_completed`, `load_config` de `bootstrap` y `get_user_profile`, `fetch_local_weather` de `user_profile`.<br>• En `on_command_detected()` (confirmación de apagado, línea ~1695): `voz_despedida` interpola `profile.name` solo si existe (`"Entendido, apagando el equipo. Hasta luego, {name}."` vs `"Entendido, apagando el equipo. Hasta luego."`).<br>• En `_run_startup_greeting()`: obtiene `profile = get_user_profile(repo_root=repo_root)`. Si `has_internet` y `profile.location_text`, consulta `fetch_local_weather(profile.location_text, repo_root)`. Si no hay ubicación o falla el clima, omite el parte climático emitiendo saludo cálido de franja horaria + hora (`greetings_no_weather`); si `profile.name` es `None`, omite el nombre en el saludo y en `texto_orbe`. |
| [src/backend/fast_path_router.py](../../src/backend/fast_path_router.py) | • Eliminar `DEVICE_IPS` (`192.168.x.2`, `192.168.x.6`). Crear clase `DeviceManager` con recarga en caliente por `mtime` sobre `src/akai_brain/lighting_devices.json`.<br>• Actualizar `send_magic_home_async(devices_map, target_keys, packet)` y `SceneManager.apply_scene_async(scene_key, device_manager)` para leer IPs/puertos exclusivamente desde `DeviceManager`.<br>• En `_evaluate_lighting_scenes()`, `_evaluate_lighting_power()` y `resolve_clarification()` (`clarify_power_on`, `clarify_power_off`): si `not self.device_manager.has_devices()`, **no** abrir sockets TCP y retornar `FastPathResult(voz="Aún no tienes luces configuradas en tu archivo de dispositivos. Puedes añadirlas en lighting_devices.json cuando quieras.", texto_orbe="Sin luces configuradas", modulo_izquierdo=None, espera_respuesta=False, action="no_lighting_devices")`. Si hay dispositivos configurados pero no coincide el objetivo pedido, responder cortésmente sin sockets.<br>• Eliminar `"panama"` de `LOCAL_QUERY_MODIFIERS`. Actualizar `has_foreign_location_or_target(text, local_location_text=None)` para aceptar dinámicamente tokens de `profile.location_text` como locales (manteniendo 100% paridad para `"Panamá"` cuando está en LTM, y delegando a Deep Brain cuando la LTM está vacía o tiene otra ciudad).<br>• Eliminar `_fetch_panama_weather()` y actualizar `get_weather_fast()` con `get_user_profile()` + `fetch_local_weather()`. Si `location_text` es `None`, responder cortésmente sin inventar ciudad preguntando en qué ciudad se encuentra para recordarla (`"Aún no tengo tu ubicación configurada para consultar el clima local. ¿En qué ciudad te encuentras para recordarla?"`, `texto_orbe="Ubicación no configurada"`, `espera_respuesta=True`).<br>• Reemplazar `", Fabricio"` fijo en las 5 variantes de `_evaluate_truncated_command()` (`clarify_app`, `clarify_scene`, `clarify_power_on`, `clarify_power_off`, `clarify_ambiguous_pon`) y en `_build_aborted_clarification_result()` mediante helper `_get_name_suffix()` usando `get_user_profile().name`. |
| [src/backend/antigravity_daemon.py](../../src/backend/antigravity_daemon.py) | • En `send_instruction()` ante entrada vacía (línea ~448): consultar `get_user_profile(ltm_path=self.ltm_filepath).name` para construir `f"No alcancé a escucharte bien{name_suffix}. ¿Me repites qué necesitas?"` (`0` nombres hardcodeados). |
| [src/backend/instant_ack.py](../../src/backend/instant_ack.py) | • Eliminar `"Fabricio"` de `SYSTEM_PROMPT`, `REASONING_ACK_PROMPT` y `LIGHTING_ACK_PROMPT`.<br>• Sustituir por constructores dinámicos `_build_system_prompt(user_name)`, `_build_reasoning_ack_prompt(user_name)`, `_build_lighting_ack_prompt(user_name)` alimentados en cada invocación de `generate_ack_text()` por `get_user_profile().name`. Si `user_name` es `None`, instruir explícitamente trato neutro al usuario sin inventar nombres propios y usar ejemplos neutros. |
| [src/akai_brain/magichome_mcp/controller.py](../../src/akai_brain/magichome_mcp/controller.py) | • En `_load_default_devices()`: eliminar las entradas hardcodeadas (`192.168.x.2`, `<MAC_MONITOR>`, `192.168.x.6`, `<MAC_CAMA>`) y asignar únicamente `self.devices = {}`.<br>• Si `not self.devices`, los métodos `set_power`, `set_brightness`, `set_color`, `set_warm_white`, `get_status` retornan `{"success": False, "error": "No hay dispositivos de iluminación configurados en lighting_devices.json.", "available": []}` sin abrir sockets TCP. |
| [src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md) | • Reemplazar toda mención de `"Fabricio"` por `"el usuario"` (líneas 6, 36, 87, 92, 111, 113, 119, 122, 127, 149).<br>• En línea 6, especificar que nombre, apodos, pronombres preferidos y ubicación se consultan siempre en `long_term_memory.json` (manteniendo trato neutro y cercano si la LTM aún está vacía).<br>• En líneas 94–97, eliminar IPs/MACs personales (`192.168.x.2`, `<MAC_MONITOR>`, `192.168.x.6`, `<MAC_CAMA>`), indicando que los dispositivos disponibles se leen exclusivamente desde `lighting_devices.json` / MCP (`light_get_status`) y que si `"devices": {}` se debe informar amablemente al usuario. |
| [SKILL.md (os-control)](../../src/akai_brain/.agents/skills/akai-os-control/SKILL.md) & [SKILL.md (screen-view)](../../src/akai_brain/.agents/skills/akai-screen-view/SKILL.md) | • Reemplazar `"Fabricio"` por `"el usuario"` (ej. `"Abriendo la Guía PAA."` o usando el nombre registrado en LTM) y generalizar la ruta de ejemplo `C:\\Users\\Admin\\...` en `akai-screen-view/SKILL.md` por `C:\\Users\\<Usuario>\\AppData\\Local\\Temp\\akai_screen_capture.png`. |
| [src/akai_brain/long_term_memory.json](../../src/akai_brain/long_term_memory.json) *(solo local, no blueprint)* | • **RF-15:** Añadir entrada en `contexto_usuario` (`id: 7`, `next_id: 8`) registrando `"Prefiero un trato cercano, ágil y técnico, utilizando pronombres masculinos."` para preservar paridad 100% transparente en el equipo local tras retirarlo de `AGENTS.md`. |

---

### 3.4. Bloque D: Experiencia de Primera Ejecución (`_run_onboarding_presentation`) y Modos CLI

#### 3.4.1. Guión Determinista Local (`build_onboarding_payload()`)
Función pura en [src/backend/core.py](../../src/backend/core.py) (`0` tokens LLM, `< 1 ms`):

- **`voz`** (Vivienne `fr-FR-VivienneMultilingualNeural`, `xml:lang='es-ES'`, ~47 palabras para síntesis `< 1.5s`):
  ```python
  voz = (
      "Hola, soy Akai, tu asistente ultraligera para Windows. "
      "Puedo abrir aplicaciones, buscar archivos locales, resolver dudas rápidas o con razonamiento avanzado, "
      "recordar tus preferencias y automatizar tareas. "
      "Cuando me necesites, solo di: Oye Akai. "
      "Para empezar, ¿cómo te llamas o en qué te ayudo hoy?"
  )
  ```
- **`texto_orbe`** (`16` chars, `<= 60` chars): `"¡Hola! Soy Akai"`
- **`modulo_izquierdo`** (100% compatible con `parse_markdown_to_html`, tarjetas `[1]`/`[2]`/`[3]` + `•`, ajustado a los `260×307` px de `#preview-module`, `0` tablas GFM y `0` LaTeX):
  ```markdown
  ### ✨ Hola, soy Akai
  [1] **Control y Búsqueda**
  • Abrir apps, archivos y métricas del PC.

  [2] **Memoria e Inteligencia**
  • Recuerdo tus datos y analizo a fondo.

  [3] **Invocación por Voz**
  • Di **"Oye Akai"** cuando me necesites.
  ```
- **`espera_respuesta`**: `True`

#### 3.4.2. Secuencia de Despacho, Geometría Dock, Regla Anti-Glitch y Sellado Atómico
Variables de estado en `core.py`:
- `onboarding_pending: bool = False` (inicializado desde `bootstrap_result.is_first_run` en `main()`)
- `_onboarding_in_progress: bool = False`
- `_onboarding_lock = threading.Lock()`
- `_dock_loaded_event = threading.Event()` (señalizado al concluir `on_dock_loaded()`)

Secuencia exacta de `_run_onboarding_presentation()`:
1. Bajo `_onboarding_lock`: verificar `if not onboarding_pending or _onboarding_in_progress: return`; fijar `_onboarding_in_progress = True`.
2. Verificar red rápidamente (`_wait_for_internet_connection(timeout_seconds=2.0)`). Si `not has_internet`: loguear advertencia en `logs/akai.log`, mantener `onboarding_completed = False`, liberar `_onboarding_in_progress = False` y retornar en `STANDBY` (**Regla Anti-Glitch**).
3. Construir payload con `build_onboarding_payload()` y convertir `html_rendered = parse_markdown_to_html(modulo_izquierdo)`.
4. Sintetizar `voz` vía `synthesize_speech_bytes(voz, rate="+0%")` en `backend_async_loop` (timeout `25.0s`, cascada `Vivienne -> Catalina -> Dalia`). Si retorna `None` o vacío: loguear advertencia en `logs/akai.log`, mantener `onboarding_completed = False`, liberar `_onboarding_in_progress = False` y retornar en `STANDBY` (**Regla Anti-Glitch**).
5. Esperar a que `dock_window` y el DOM estén listos (`_dock_loaded_event.wait(timeout=8.0)`). Si no estuviera disponible: loguear y retornar en `STANDBY` conservando `onboarding_completed = False`.
6. Despacho visual y vocal dentro de `try`:
   - `if audio_engine_instance: audio_engine_instance.is_processing_locked = True`
   - Actualizar estado global:
     `onboarding_pending = False`
     `is_standby = False`
     `is_minimized = False`
     `current_left_module_html = html_rendered`
     `last_espera_respuesta = True`
   - Expandir geometría del Dock **antes** de mostrar (`has_left_module=True` $\rightarrow$ `514×339` px lógicos escalados por DPI):
     `set_dock_hit_region(has_left_module=True)`
   - Mostrar ventana y actualizar tray:
     `set_window_visible(dock_window, True)`
     `if tray_manager_instance: tray_manager_instance.update_status("SPEAKING")`
   - Lanzar animación y reproducción con `audioType = 'onboarding'`:
     ```python
     dock_window.evaluate_js("if(typeof window.emergeFromTaskbar === 'function') window.emergeFromTaskbar();")
     dock_window.evaluate_js(
         f"if(typeof window.playAkaiVoice === 'function') window.playAkaiVoice("
         f"{json.dumps(b64_audio)}, {json.dumps(sanitize_orb_text(texto_orbe))}, "
         f"{json.dumps(html_rendered)}, true, 'onboarding');"
     )
     ```
   - **Exclusivamente después** de que `evaluate_js` se ejecutó sin error: invocar `mark_onboarding_completed(repo_root=repo_root)` para sellar `"onboarding_completed": true` atómicamente en `config.json`.
7. En `except`: restaurar `onboarding_pending = True` si el despacho falló antes de `mark_onboarding_completed`, desbloquear `is_processing_locked`, loguear en `logs/akai.log` y retornar a `STANDBY` sin dock vacío. En `finally`: `_onboarding_in_progress = False`.

#### 3.4.3. Manejo Crítico de `audioType = 'onboarding'` (`on_tts_finished` y `app.js`)
- **En [`src/frontend/app.js`](../../src/frontend/app.js):**
  - Verificación confirmada sobre líneas 271–361: `isAck = (audioType === 'ack')` evalúa a `false` para `'onboarding'`, invoca `window.setSplitView(moduloIzquierdo)`, reproduce por `_playFinalAudio(..., esperaRespuesta=true)`, cambia el orbe a `LISTENING` (`ESCUCHANDO...`) al terminar y notifica `window.pywebview.api.on_tts_finished('onboarding')`. No requiere hacks ni parches invasivos en `app.js`.
- **En `AkaiApi.on_tts_finished(audio_type)` ([`src/backend/core.py`](../../src/backend/core.py)):**
  - **Prohibido** compartir la rama `elif audio_type == "startup":` (que dispara `_auto_standby_after_greeting()` y colapsa el dock).
  - Añadir rama dedicada:
    ```python
    elif audio_type == "onboarding":
        if audio_engine_instance:
            audio_engine_instance.is_processing_locked = False
        if is_standby:
            return
        if last_espera_respuesta and audio_engine_instance:
            if tray_manager_instance:
                tray_manager_instance.update_status("LISTENING")
            audio_engine_instance.trigger_auto_mic()
        elif tray_manager_instance:
            tray_manager_instance.update_status("LISTENING")
    ```

#### 3.4.4. Intercepción de Modos CLI (`RF-22`) y Wake Word desde `--standby`
En `main()` de `core.py` (después de `bootstrap_result = run_bootstrap(repo_root=repo_root)`):
- `onboarding_pending = bootstrap_result.is_first_run`
- **Normal / `--wake` (`start_in_wake_mode`):**
  - Si `onboarding_pending`: iniciar `is_standby = True`, `tray_manager_instance.update_status("STANDBY")` y lanzar `_run_onboarding_presentation()` en hilo demonio (evitando así `wake_up_to_listening()` silencioso y evitando parpadeo si no hay red).
  - Si no: `_deferred_wake()` $\rightarrow$ `wake_up_to_listening()`.
- **`--startup`:**
  - `is_standby = True`, `tray_manager_instance.update_status("STANDBY")`.
  - Si `onboarding_pending`: lanzar `_run_onboarding_presentation()` en hilo demonio.
  - Si no: lanzar `_run_startup_greeting()` en hilo demonio.
- **`--standby`:**
  - `is_standby = True`, `tray_manager_instance.update_status("STANDBY")`. No lanza presentación ni saludo; mantiene `onboarding_pending = True` y `onboarding_completed = False`.
  - **Primera activación interactiva posterior:**
    - *Tray ("Despertar Akai") / SingleInstance (`WAKE_LISTENING`):* `wake_up_to_listening()` verifica `if onboarding_pending or _onboarding_in_progress:` $\rightarrow$ lanza `_run_onboarding_presentation()` en hilo demonio y retorna antes de llamar a `trigger_auto_mic()`.
    - *Wake Word ("Oye Akai") en [`src/backend/audio_engine.py`](../../src/backend/audio_engine.py):* `on_wake_word_detected()` retorna `bool`: si `onboarding_pending or _onboarding_in_progress`, lanza `_run_onboarding_presentation()` en hilo demonio y retorna `True`. En `AudioEngine._listen_loop()`, si `self.on_wake_word()` retorna `True`, omite `_execute_recording_cycle(stream, model)` y ejecuta `model.reset()`, impidiendo que el micrófono empiece a grabar por encima de la voz de Vivienne durante la presentación; cuando Vivienne termina, `on_tts_finished('onboarding')` abre el micrófono limpiamente con `trigger_auto_mic()`.
- **`--test-greeting`:**
  - `is_standby = True`, `tray_manager_instance.update_status("STANDBY")`.
  - Si `onboarding_pending`: lanzar `_run_onboarding_presentation()`.
  - Si no: lanzar `_run_startup_greeting()`.

---

## 4. Inventario Completo de Archivos

| Archivo | Acción | Rol en Spec 020 |
|---|---|---|
| `.gitignore` | Modificar | Exclusión de `config.json`, `.env`, los 4 JSON dinámicos + `.bak`, `*.tmp`, `*.corrupt.bak`, `scratch/`. |
| `.env.example` | Crear | Plantilla versionada sin secretos (`GROQ_API_KEY`, `WAKE_WORD_MODEL_PATH`, `PICOVOICE_ACCESS_KEY`). |
| `blueprints/config.blueprint.json` | Crear | Esquema canónico de `config.json` (`schema_version: 1`, `onboarding_completed: false`, `voice_volume: 1.0`, `ui.spatial_memory`, `weather_location_cache`). |
| `blueprints/last_session_context.blueprint.json` | Crear | Esquema limpio `{"session_turns": []}`. |
| `blueprints/long_term_memory.blueprint.json` | Crear | Esquema limpio `{"next_id": 1, "contexto_general": [], "reglas": [], "contexto_usuario": []}`. |
| `blueprints/lighting_devices.blueprint.json` | Crear | Esquema limpio `{"devices": {}}`. |
| `blueprints/lighting_scenes.blueprint.json` | Crear | `default_scene: "modo_normal"` + solo las 4 escenas base protegidas. |
| `src/backend/bootstrap.py` | Crear | Manifiesto único `BLUEPRINT_MANIFEST`, sondeo pre-bootstrap, auto-bootstrap `< 20 ms`, migración no destructiva, recuperación `.corrupt.bak`, check silencioso `.env`, helpers atómicos. |
| `src/backend/user_profile.py` | Crear | Lectura LTM cacheada por `mtime`, extracción segura de `name`/`location_text`/`pronouns` y clima dinámico Open-Meteo Geocoding + Forecast cacheado en `config.json`. |
| `src/backend/core.py` | Modificar | Bootstrap temprano en `main()`, desacoplamiento de saludo/despedida, eliminación de `_fetch_panama_weather`, flujo completo de `_run_onboarding_presentation()`, `on_tts_finished('onboarding')` y modos CLI. |
| `src/backend/audio_engine.py` | Modificar | Respetar retorno `intercepted = self.on_wake_word()` en `_listen_loop()` para no abrir grabación simultánea sobre onboarding desde `--standby`. |
| `src/backend/fast_path_router.py` | Modificar | `DeviceManager` dinámico, eliminación de `DEVICE_IPS`, `"panama"`, `_fetch_panama_weather()` y `", Fabricio"` fijo; respuestas corteses con `devices: {}` o ubicación ausente. |
| `src/backend/antigravity_daemon.py` | Modificar | Fallback de entrada vacía resuelto vía `user_profile.py`. |
| `src/backend/instant_ack.py` | Modificar | Prompts dinámicos sin `"Fabricio"` hardcodeado, alimentados por `user_profile.py`. |
| `src/akai_brain/magichome_mcp/controller.py` | Modificar | `_load_default_devices()` vacío `{}` y manejo limpio sin IPs/MACs personales. |
| `src/akai_brain/AGENTS.md` | Modificar | Estandarización a `"el usuario"`, LTM dinámica y MCP/`lighting_devices.json`. |
| `src/akai_brain/.agents/skills/akai-os-control/SKILL.md` | Modificar | Estandarización a `"el usuario"` sin nombre fijo. |
| `src/akai_brain/.agents/skills/akai-screen-view/SKILL.md` | Modificar | Estandarización a `"el usuario"` y ruta genérica en ejemplo. |
| `src/akai_brain/long_term_memory.json` *(no versionado)* | Modificar local | Añadir entrada de trato/pronombres masculinos para paridad RF-15 (sin tocar blueprint). |
| `src/backend/tray_manager.py` | **Intacto** | Prohibido modificar (`git diff` vacío, RF-23). |
| `src/frontend/app.js` | **Verificado / Intacto** | Ya soporta `audioType = 'onboarding'` end-to-end (`setSplitView`, `_playFinalAudio`, `on_tts_finished('onboarding')`). |

---

## 5. Estrategia de Testing y Validación Sin Regresiones

Siguiendo la Constitución del proyecto y [ENVIRONMENT.md](../../ENVIRONMENT.md) (shell **Git Bash**, `./.venv/Scripts/python.exe`, `0` dependencias externas, `0` `pytest`/`unittest`):

1. **Verificación de Higiene Git y Regla Zero Data Loss:** Auditar `git ls-files`, `.gitignore`, `.env.example` y verificar que las copias reales locales en disco permanecen intactas y que `git status` reporta árbol limpio tras interactuar con Akai.
2. **Simulación Aislada en Directorio Temporal (`scratch/`):** Validar `run_bootstrap(repo_root=tmp)` para los 4 casos de `is_first_run`, medición de latencia `< 20 ms`, migración no destructiva conservando `modo_cine`, corrupción de `config.json` y JSONs dinámicos (`.corrupt.bak` + `logs/akai.log`), `.env` ausente, `user_profile.py` con LTM vacía vs poblada vs casos borde (`"Soy una persona..."`) y `FastPathRouter` con `devices: {}` (`0` TCP sockets).
3. **Pruebas E2E en PyWebView Real (`--wake`, `--startup`, `--standby`, `--test-greeting`):** Probar tanto entorno virgen simulado en directorio/estado temporal controlado (verificando locución Vivienne `< 1.5s`, tarjeta `[1]`/`[2]`/`[3]` en `514×339`, apertura automática de micrófono, anti-glitch sin red y sellado `onboarding_completed: true`) como paridad 100% en el equipo real del desarrollador, midiendo CPU `0.00%` en reposo, `0 MB` VRAM en RTX 2060 y purgando todo archivo temporal en `scratch/` al finalizar.
