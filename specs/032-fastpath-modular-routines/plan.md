# Plan de Arquitectura — Spec 032: Saneamiento Total, Fast-Path Router Modular y Motor de Rutinas Dinámicas (`0 Tokens`)

Estado: Diseño Completo (Fase 4 SDD — Listo para Implementación)  
Spec de origen: [`spec.md`](./spec.md)  
Clasificación: **Nivel 3 (`/sdd-team`)** — Arquitectura Híbrida Python (`asyncio` + módulos puros) + PyWebView HTML/CSS/JS (*Zero-Bloatware*, `0` dependencias nuevas)

---

## 1. Visión General de Arquitectura y Módulos Afectados

Para respetar la regla de **testabilidad pura con `unittest`** (recordando que `src/backend/core.py` adquiere el Mutex Win32 `SingleInstanceManager` e importa `webview` al cargarse) y preservar la política **Zero-Bloatware** (`~0%` CPU en reposo, `0` dependencias nuevas en `requirements.txt`), la arquitectura desacopla toda la lógica pura en módulos importables sin efectos secundarios:

### 1.1. Módulos Nuevos a Crear
1. **`blueprints/fast_path_config.blueprint.json`**
   - Esquema neutro universal versionado en Git con aplicaciones estándar de Windows (`Chrome`, `Spotify`, `Discord`, `Code`, `Notepad`, `Calculator`, `Paint`, `Task Manager`, `Explorer`, `PowerShell`), sin aplicaciones privadas (`Warp`, `Samsung Notes`, `Epic Games`, `Git Bash`), con `apps.custom_apps: {}`, `lighting.device_aliases: {}`, `lighting.scene_voice_phrases: {}` y `routines: {}`.
2. **`src/backend/fastpath_config.py`**
   - Módulo puro (`0` imports de UI/Mutex) con `FastPathConfigManager`, validación estricta de esquema (`validate_fastpath_config`), compilación perezosa de tablas e índices en RAM, recarga en caliente thread-safe por `(st_mtime_ns, st_size)` (`< 5 ms` CPU), escritura atómica (`.tmp` + `os.replace()` + `.bak`), y constantes oficiales (`FASTPATH_MODULES`, `ALLOWED_STEP_TYPES`, `GENERIC_TRIGGER_BLACKLIST`, `MAX_ROUTINE_STEPS`, `MIN_TRIGGER_LENGTH`).
3. **`src/backend/routine_executor.py`**
   - Motor seguro de ejecución de rutinas declarativas multi-paso (`RoutineExecutor`, `RoutineExecutionSummary`) sobre la lista blanca cerrada `{app, file, url, scene, wait}`. Prohibición estricta de `shell=True`, `eval`, `exec`, esquemas peligrosos o pausas fuera de `[100, 3000]` ms.
4. **`src/backend/fastpath_audio_cache.py`**
   - Gestor determinista de caché MP3 en `assets/cached_fastpath/` (`FastPathAudioCache`). Pre-síntesis con `edge_tts` (`es-CL-CatalinaNeural` -> fallback `es-MX-DaliaNeural`, reutilizando el parche `xml:lang='es-ES'` de `src/backend/cached_acks.py`), cuota estricta LRU (`50` archivos / `10 MB`), actualización de uso en lectura (`os.utime`) y limpieza segura sin *path traversal*.
5. **`src/akai_brain/.agents/skills/akai-fastpath-manager/`**
   - `SKILL.md`: documentación oficial Progressive Disclosure para el cerebro de Akai.
   - `scripts/manage_fastpath.py`: CLI determinista cerrado (`add_app`, `add_routine`, `remove_entry`, `list_entries`, `toggle_module`, `validate`) con auto-descubrimiento (`StartMenuAppIndexer` + UWP `Get-StartApps`), bloqueo de colisiones (`--force` opcional), bloqueo de triggers genéricos/cortos, escritura atómica + `.bak` y pre-cacheo MP3.
6. **Pruebas Unitarias Estándar (`tests/`):**
   - `tests/test_fastpath_config.py`
   - `tests/test_routine_executor.py`
   - `tests/test_fastpath_audio_cache.py`
   - `tests/test_fastpath_manager_skill.py`
   - Ampliación de `tests/test_fast_path_router.py` y `tests/test_bootstrap.py`.

### 1.2. Módulos Existentes a Modificar
1. **`src/backend/bootstrap.py`**
   - Añadir entrada `fast_path_config` a `BLUEPRINT_MANIFEST` (`target_rel="src/akai_brain/fast_path_config.json"`, `required_dict_keys=("enabled_modules", "apps", "lighting", "routines")`).
   - Implementar migración estructural no destructiva (`_merge_fastpath_config_missing`) para que el arranque inyecte nuevas claves estructurales/módulos faltantes sin re-inyectar apps estándar que el usuario haya eliminado intencionalmente ni sobrescribir alias/rutinas personalizadas.
2. **`src/backend/fast_path_router.py`**
   - Eliminar todos los diccionarios personales y regex rígidas hardcodeadas (`HOMOPHONES_DICT`, `APP_VOICE_PHRASES`, `APP_DISPLAY_NAMES`, `NATIVE_SYSTEM_APPS`, `LIGHTING_SCENE_VOICE_PHRASES`, `DEFAULT_BASE_SCENES`, `_MONITOR_TARGET_RE`, `_CAMA_TARGET_RE`, `_AUTONOMOUS_LIGHTING_RE` con palabras fijas personales, y rutas privadas en `StartMenuAppIndexer.find_target_for_canonical`).
   - Consumir exclusivamente `FastPathConfigManager`, `StartMenuAppIndexer` (base universal + `custom_apps`), `DeviceManager` y `SceneManager`.
   - Agregar `cached_audio_path: Optional[str] = None` al final de `FastPathResult` (retrocompatible).
   - Evaluar `enabled_modules` antes de cada dominio (`routines` -> `shutdown` seguro -> `datetime`/`weather`/`telemetry` -> `lighting` -> `apps` -> comandos truncados), otorgando **precedencia absoluta a `routines`**.
   - Resolución dinámica de dispositivos de luz combinando `lighting.device_aliases` (desde `fast_path_config.json`) + claves/nombres reales presentes en `lighting_devices.json`.
   - Integrar `_fetch_gpu_telemetry()` dinámico sin hardware fijo hardcodeado en la locución cuando no corresponda.
3. **`src/backend/core.py`**
   - En `_dispatch_fast_path_result()`: priorizar lectura directa de `fp_result.cached_audio_path` (`~0 ms` de síntesis, actualizando LRU `touch_cached_audio`) con fallback transparente a `synthesize_speech_bytes(fp_result.voz)`.
   - En `AkaiApi`: exponer `get_fastpath_state()`, `toggle_fastpath_module(module_name, enabled)` e incluir el snapshot `fastpath` dentro de `get_settings_panel_state()`.
   - Tras completar un turno en Deep Brain (`execute_action()`), ejecutar `fast_path_router.config_manager.reload_if_changed()` y, si hubo cambio, notificar `window.setFastPathState(...)` a `dock_window` para sincronización en caliente sin *polling*.
4. **`src/frontend/index.html`, `src/frontend/styles.css`, `src/frontend/app.js`**
   - Añadir Página 3 (`data-page="2"`) en `#settings-module` (`210×212 px`) con exactamente **3 filas** dentro de `.settings-slots-viewport` (`88 px`): 2 filas de 3 switches compactos estilo `#auto-pause-control` (`apps`, `datetime`, `weather` y `telemetry`, `lighting`, `routines`) + 1 fila resumen de rutinas activas.
   - Añadir 3er dot de paginación y wiring JS (`window.setFastPathState`, listeners de los 6 switches con bloqueo `inFlight`).
5. **`src/akai_brain/AGENTS.md`**
   - Eliminar `D:\Proyectos`, sustituir referencias rígidas a `monitor`/`cama` y escenas fijas por directivas dinámicas referidas a `lighting_devices.json` y `lighting_scenes.json`, y documentar `akai-fastpath-manager` (conservando `azbadger.akai.assistant.v1` en `core.py`).
6. **`src/akai_brain/magichome_mcp/server.py` y `scenes.py`**
   - Eliminar `_load_fallback_scenes()` con escenas/dispositivos personales hardcodeados y limpiar docstrings con nombres personales fijos en `server.py`.
7. **`src/akai_brain/.agents/skills/akai-os-control/scripts/launch_app.py` y `SKILL.md`**
   - Hacer que `launch_app.py` lea alias/ejecutables desde `src/akai_brain/fast_path_config.json` (con fallback al blueprint neutro), eliminando diccionarios duplicados; limpiar ejemplo `D:\Documents` en `SKILL.md`.
8. **`.gitignore` y `tools/qa_baseline.py`**
   - Ignorar `src/akai_brain/fast_path_config.json`, `src/akai_brain/fast_path_config.json.bak`, `assets/cached_fastpath/`.
   - Ampliar `tools/qa_baseline.py` (`DYNAMIC_GIT_EXCLUSIONS`, verificación de `*.bak` y `assets/cached_fastpath/` no rastreados, validación del blueprint neutro y escaneo estático anti-datos-personales para **CA-01**).
9. **Elementos Intactos (No Regresión):**
   - `src/backend/tray_manager.py` y `requirements.txt` permanecen **sin cambios** (`git diff` vacío).

---

## 2. Flujo de Datos Asíncrono y Ciclo de Vida

1. **Arranque (`bootstrap.py` -> `core.py`):**
   - `run_bootstrap()` verifica `src/akai_brain/fast_path_config.json`. Si falta, copia atómicamente `blueprints/fast_path_config.blueprint.json`. Si existe y está corrupto, mueve a `.corrupt.bak` y regenera desde blueprint. Si existe válido, realiza migración estructural no destructiva.
   - `FastPathRouter(repo_root=...)` instancia `FastPathConfigManager` y compila en RAM las tablas normalizadas, regex de dispositivos de luz y tabla de triggers de rutinas.
2. **Evaluación en Tiempo Real (`FastPathRouter.evaluate_and_execute`):**
   - Llama `config_manager.reload_if_changed()` (`os.stat` -> compara `(st_mtime_ns, st_size)` bajo `threading.Lock`; costo `< 0.1 ms` si no cambió).
   - Normaliza el texto (`normalize_text`) y aplica guarda `"silencio"`.
   - Evalúa confirmación de apagado de PC (si aplica).
   - Evalúa **`routines`** (si `enabled_modules["routines"]` es `True`): precedencia absoluta sobre `apps` y `lighting`. Si coincide, `RoutineExecutor` valida y ejecuta pasos rápidos inmediatos (`< 30 ms`) y despacha `wait`/pasos restantes en hilo daemon no bloqueante, retornando `FastPathResult(..., cached_audio_path=...)` en `< 150 ms`.
   - Evalúa **`datetime`**, **`weather`**, **`telemetry`** (cada uno condicionado a su flag en `enabled_modules`).
   - Evalúa **`lighting`** (escenas -> encendido/apagado dinámico por `lighting.device_aliases` + `lighting_devices.json`, condicionado a `enabled_modules["lighting"]`).
   - Evalúa **`apps`** (homófonos + `custom_apps` + fuzzy `difflib >= 0.82` + `StartMenuAppIndexer`, condicionado a `enabled_modules["apps"]`).
   - Evalúa comandos truncados únicamente para módulos habilitados.
   - Si ningún módulo activo coincide -> retorna `None` silenciosamente -> continúa flujo normal hacia Deep Brain (`agy.exe`).
3. **Despacho de Audio (`core.py` -> `dock_window`):**
   - `_dispatch_fast_path_result` corre en `backend_async_loop`.
   - Si `fp_result.cached_audio_path` existe y es válido (`> 100` bytes), lee el MP3 local directamente (`0 ms` de red, toca `mtime` para LRU) y lo envía a `window.playAkaiVoice(...)`.
   - En caso contrario (`None`, archivo faltante o fallo parcial de rutina), sintetiza en memoria con `synthesize_speech_bytes(fp_result.voz)`.
4. **Sincronización Bidireccional UI <-> Skill:**
   - **UI -> Backend:** clic en switch de Página 3 invoca `pywebview.api.toggle_fastpath_module(name, enabled)` -> escritura atómica + `.bak` -> `reload_if_changed()` inmediato -> retorna snapshot actualizado.
   - **Voz -> Skill -> Backend -> UI:** Gemini ejecuta `manage_fastpath.py` -> escritura atómica + pre-síntesis MP3 -> al concluir el turno en `core.py`, `reload_if_changed()` detecta nuevo `mtime` y empuja `window.setFastPathState(snapshot)` al frontend.

---

## 3. Bloque Obligatorio (1): Contrato Exacto de Entrada/Salida de Datos

### 3.1. Esquema JSON de `src/akai_brain/fast_path_config.json` y `blueprints/fast_path_config.blueprint.json`

```json
{
  "version": 1,
  "enabled_modules": {
    "apps": true,
    "datetime": true,
    "weather": true,
    "telemetry": true,
    "lighting": true,
    "routines": true
  },
  "apps": {
    "homophones": {
      "<alias_normalizado>": "<CanonicalAppName>"
    },
    "display_names": {
      "<CanonicalAppName>": "<Nombre Amigable TTS>"
    },
    "voice_phrases": {
      "<CanonicalAppName>": "<Frase de confirmación TTS>"
    },
    "native_system_apps": {
      "<CanonicalAppName>": "<ejecutable.exe>"
    },
    "custom_apps": {
      "<CanonicalAppName>": {
        "target": "<ruta_exe | shell:AppsFolder\\... | ruta_lnk | uri>",
        "launch_type": "path | uwp | start_menu | uri",
        "voice_phrase": "<Frase de confirmación TTS>",
        "cached_audio": "<archivo.mp3 | null>"
      }
    }
  },
  "lighting": {
    "device_aliases": {
      "<device_key_en_lighting_devices>": ["<alias_normalizado_1>", "<alias_normalizado_2>"]
    },
    "scene_voice_phrases": {
      "<scene_key>": "<Frase de confirmación TTS>"
    }
  },
  "routines": {
    "<routine_id_slug>": {
      "name": "<Nombre legible>",
      "triggers": ["<disparador principal normalizado>", "<alias opcional>"],
      "enabled": true,
      "voice_phrase": "<Frase de confirmación TTS>",
      "cached_audio": "<archivo.mp3 | null>",
      "steps": [
        { "type": "app", "target": "<CanonicalAppName o ruta/alias>" },
        { "type": "file", "target": "<ruta_absoluta_archivo_o_carpeta>" },
        { "type": "url", "target": "https://..." },
        { "type": "scene", "target": "<scene_key>" },
        { "type": "wait", "ms": 500 }
      ]
    }
  }
}
```

**Reglas de contrato del esquema:**
- `version`: entero `>= 1`.
- `enabled_modules`: las 6 claves obligatorias `apps`, `datetime`, `weather`, `telemetry`, `lighting`, `routines` (booleanos estrictos).
- `apps.custom_apps[key].launch_type`: enum cerrado `{"path", "uwp", "start_menu", "uri"}`.
- `apps.custom_apps[key].cached_audio` y `routines[id].cached_audio`: nombre de archivo relativo dentro de `assets/cached_fastpath/` (sin `/`, `\` ni `..`) o `null`.
- `routines[id].steps`: lista no vacía, longitud `1 <= len(steps) <= 8`.
  - `type == "app"`: `target` string no vacío (`<= 512` chars).
  - `type == "file"`: `target` string no vacío (`<= 512` chars), ruta local sin caracteres de control.
  - `type == "url"`: `target` string `<= 1024` chars, esquema obligatorio `http://` o `https://` con `netloc` no vacío (prohibido `javascript:`, `data:`, `file://`, etc.).
  - `type == "scene"`: `target` string no vacío (`<= 128` chars).
  - `type == "wait"`: `ms` entero (no `bool`) en rango cerrado `100 <= ms <= 3000`.
- `blueprints/fast_path_config.blueprint.json`: contiene exactamente este esquema con `apps` restringido a las 10 apps universales (`Chrome`, `Spotify`, `Discord`, `Code`, `Notepad`, `Calculator`, `Paint`, `Task Manager`, `Explorer`, `PowerShell`), `custom_apps: {}`, `lighting: {"device_aliases": {}, "scene_voice_phrases": {}}`, `routines: {}`.

### 3.2. Contratos Python (`src/backend/`)

1. **`FastPathResult` (`src/backend/fast_path_router.py`):**
   ```python
   @dataclass
   class FastPathResult:
       voz: str
       texto_orbe: str
       modulo_izquierdo: Optional[str] = None
       espera_respuesta: bool = False
       action: Optional[str] = None
       cached_audio_path: Optional[str] = None
   ```
2. **`FastPathConfigManager` (`src/backend/fastpath_config.py`):**
   - `__init__(self, repo_root: Optional[str] = None, config_path: Optional[str] = None)`
   - `reload_if_changed(self) -> bool` — thread-safe, retorna `True` solo si el archivo cambió en disco y se recargó con éxito.
   - `get_snapshot(self) -> FastPathCompiledConfig` — retorna estructura inmutable/copia segura en RAM con `enabled_modules`, tablas de apps, `device_aliases`, `device_alias_regexes`, `scene_voice_phrases` y `routines` normalizadas.
   - `get_ui_summary(self) -> Dict[str, Any]` — retorna:
     ```python
     {
         "enabled_modules": { "apps": True, "datetime": True, "weather": True, "telemetry": True, "lighting": True, "routines": True },
         "routines_total": int,
         "routines_active": int,
         "routine_names": List[str],
         "custom_apps_count": int,
     }
     ```
   - `toggle_module(self, module_name: str, enabled: bool) -> Dict[str, Any]` — valida `module_name in FASTPATH_MODULES`, actualiza atómicamente (`.tmp` + `os.replace` + `.bak`), recarga en RAM y retorna `get_ui_summary()`. Lanza `ValueError` si `module_name` es inválido.
   - `save_config_atomic(self, payload: Dict[str, Any], create_backup: bool = True) -> None` — valida esquema completo antes de persistir bajo lock.
3. **`RoutineExecutor` (`src/backend/routine_executor.py`):**
   - `validate_routine_steps(steps: List[Dict[str, Any]]) -> Tuple[bool, List[str]]`
   - `execute_routine(self, routine_id: str, routine_def: Dict[str, Any], app_indexer: Any, scene_manager: Any, device_manager: Any, config_snapshot: Any) -> RoutineExecutionSummary`
     - `RoutineExecutionSummary(routine_id: str, name: str, total_steps: int, immediate_ok: int, immediate_failed: int, failed_reasons: List[str], has_async_tail: bool)`
4. **`FastPathAudioCache` (`src/backend/fastpath_audio_cache.py`):**
   - `MAX_CACHE_FILES = 50`, `MAX_CACHE_BYTES = 10 * 1024 * 1024`
   - `resolve_valid_audio_path(self, cached_audio: Optional[str]) -> Optional[str]` — valida nombre seguro, existencia y tamaño `> 100` bytes.
   - `touch_cached_audio(self, filename_or_path: str) -> None` — actualiza `mtime` para política LRU.
   - `synthesize_and_cache(self, phrase: str, target_filename: str, timeout_s: float = 12.0) -> Optional[str]` — async/sync wrapper; retorna `target_filename` si tuvo éxito o `None` en error/timeout.
   - `remove_cached_audio(self, filename: Optional[str]) -> bool`
   - `enforce_lru_quota(self) -> List[str]` — retorna nombres de archivos eliminados por cuota LRU.

### 3.3. Contratos IPC (`pywebview.api` en `src/backend/core.py` y Bridge JS)

1. **`AkaiApi.get_fastpath_state(self) -> Dict[str, Any]`:**
   - Llama `fast_path_router.config_manager.reload_if_changed()` y retorna:
     ```json
     {
       "ok": true,
       "enabled_modules": {
         "apps": true, "datetime": true, "weather": true,
         "telemetry": true, "lighting": true, "routines": true
       },
       "routines_total": 2,
       "routines_active": 2,
       "routine_names": ["Modo Estudio", "Entorno Dev"],
       "custom_apps_count": 3
     }
     ```
2. **`AkaiApi.toggle_fastpath_module(self, module_name: str, enabled: Any) -> Dict[str, Any]`:**
   - Sanitiza `module_name` y `enabled` (acepta bool/int/str), llama `fast_path_router.config_manager.toggle_module(...)`, retorna `get_settings_panel_state()` enriquecido con `"ok": True`, `"persisted": True`, `"fastpath": <ui_summary>`.
   - Si `module_name` es desconocido: retorna `{"ok": False, "error": "Módulo desconocido", "fastpath": <ui_summary>}` sin excepciones no controladas.
3. **`AkaiApi.get_settings_panel_state(self) -> Dict[str, Any]`:**
   - Incluye la clave `"fastpath"` con el contrato exacto de `get_fastpath_state()`.
4. **Push Python -> JS:**
   - `window.setFastPathState(fastpathSnapshot)` en `src/frontend/app.js` actualiza los 6 switches y la fila resumen de rutinas sin recargar la página ni cerrar el panel.

### 3.4. Contrato CLI Exacto de `akai-fastpath-manager` (`manage_fastpath.py`)

Invocación estándar desde `src/akai_brain/`:
```bash
../../.venv/Scripts/python.exe .agents/skills/akai-fastpath-manager/scripts/manage_fastpath.py --action <accion> [flags]
```
*(Soporta `--config <ruta>` y `--cache-dir <ruta>` opcionales para aislamiento absoluto en pruebas `unittest` sin tocar el workspace).*

- **Acciones cerradas (`--action`):**
  1. `validate`: valida esquema completo, tipos de paso, triggers y ausencia de colisiones.
     - Stdout JSON (`exit 0` si válido, `exit 1` si inválido): `{"status": "ok"|"error", "valid": bool, "errors": [...], "warnings": [...]}`
  2. `list_entries [--kind apps|routines|modules|all]`:
     - Stdout JSON (`exit 0`): `{"status": "ok", "enabled_modules": {...}, "apps": {...}, "routines": {...}, "counts": {...}}`
  3. `toggle_module --module <apps|datetime|weather|telemetry|lighting|routines> --enabled <true|false>`:
     - Stdout JSON (`exit 0` / `exit 1`): `{"status": "ok", "module": "...", "enabled": true, "enabled_modules": {...}}`
  4. `add_app --name "<Nombre>" --aliases "<a1,a2>" [--target "<ruta|aumid>"] [--launch-type path|uwp|start_menu|uri] [--voice "<frase>"] [--force] [--no-tts]`:
     - Stdout JSON (`exit 0` / `exit 1`):
       `{"status": "ok", "action": "add_app", "app": "<Nombre>", "target": "...", "launch_type": "...", "aliases_added": [...], "voice_phrase": "...", "cached_audio": "app_....mp3"|null, "backup_created": true}`
     - En colisión o trigger inválido sin `--force`: `exit 1` y `{"status": "error", "code": "collision"|"invalid_trigger"|"target_not_found"|"schema_error", "message": "...", "conflicts": [...]}`
  5. `add_routine --id "<slug>" --name "<Nombre>" --triggers "<t1,t2>" --steps '<json_array>' [--voice "<frase>"] [--enabled true|false] [--force] [--no-tts]`:
     - Stdout JSON (`exit 0` / `exit 1`):
       `{"status": "ok", "action": "add_routine", "routine_id": "...", "name": "...", "triggers": [...], "steps_count": N, "voice_phrase": "...", "cached_audio": "routine_....mp3"|null, "backup_created": true}`
     - En fallo de validación (`> 8` pasos, paso fuera de lista blanca, `wait` fuera de `100..3000`, trigger `< 4` chars o genérico, colisión sin `--force`): `exit 1` y JSON `{"status": "error", "code": "...", "message": "..."}` sin escribir en disco.
  6. `remove_entry --kind <app|routine> --key "<Nombre_o_ID>"`:
     - Elimina la entrada (`custom_apps`/alias asociados o `routines[key]`), borra su `.mp3` en `assets/cached_fastpath/` si existía, guarda atómicamente con `.bak` y retorna `{"status": "ok", "action": "remove_entry", "kind": "...", "key": "...", "removed_audio": "....mp3"|null}`.
- Toda salida operativa va exclusivamente en JSON válido por `stdout`; diagnósticos internos críticos nunca emiten popups ni texto libre fuera de JSON cuando hay `--action`.

---

## 4. Blueprint Neutro vs. Paridad 100% en AzDesktop

1. **Blueprint Neutro (`blueprints/fast_path_config.blueprint.json`):**
   - Versionado en Git. Contiene exclusivamente:
     - `enabled_modules`: todos en `true`.
     - `apps`: únicamente las 10 aplicaciones estándar universales de Windows (`Chrome`, `Spotify`, `Discord`, `Code`, `Notepad`, `Calculator`, `Paint`, `Task Manager`, `Explorer`, `PowerShell`) con sus homófonos genéricos, `display_names`, `voice_phrases` y `native_system_apps` (`Notepad`, `Calculator`, `Paint`, `Task Manager`, `Explorer`).
     - `apps.custom_apps`: `{}`.
     - `lighting`: `{"device_aliases": {}, "scene_voice_phrases": {}}`.
     - `routines`: `{}`.
   - Cero menciones a `Warp`, `Samsung Notes`, `Epic Games`, `Git Bash`, `D:\Proyectos`, `monitor` o `cama`.

2. **Materialización Local de Paridad 100% en AzDesktop (`src/akai_brain/fast_path_config.json`):**
   - Ignorado en Git (`.gitignore` + auditado por `tools/qa_baseline.py`).
   - Durante la migración en el entorno local (`AzDesktop`), antes de remover los diccionarios legados de `fast_path_router.py`, se materializa `src/akai_brain/fast_path_config.json` fusionando el blueprint neutro con los mapeos vigentes de AzDesktop:
     - Apps adicionales de AzDesktop (`Warp`, `Samsung Notes`, `Git Bash`, `Epic Games`) en `apps.homophones`, `apps.display_names`, `apps.voice_phrases` y `apps.custom_apps` (`Warp` y `Samsung Notes` con sus targets UWP/AppData exactos).
     - `lighting.device_aliases`: `{"monitor": ["monitor", "barra"], "cama": ["cama", "cabecera"]}` (solo en el JSON local gitignored, **nunca** en Python ni blueprints).
     - `lighting.scene_voice_phrases`: `modo_normal`, `modo_cine`, `modo_akai`, `modo_calido`, `modo_2022`.
   - En futuras ejecuciones de `bootstrap.py`, `_merge_fastpath_config_missing` preserva íntegramente estos datos locales sin sobrescribirlos.

3. **Portabilidad en PC Nueva (Sin Config Previa):**
   - Si un usuario nuevo clona el repo y no tiene `src/akai_brain/fast_path_config.json`, `bootstrap.py` materializa `blueprints/fast_path_config.blueprint.json`.
   - `FastPathRouter` resuelve apps estándar vía `StartMenuAppIndexer` + blueprint neutro, y si `lighting_devices.json` está vacío (`{"devices": {}}`), responde con `_build_no_lighting_devices_result()` sin asumir dispositivos personales.
   - Si `lighting_devices.json` define cualquier dispositivo nuevo (ej. `"escritorio"`), `FastPathRouter` construye automáticamente sus patrones a partir de las claves/nombres de `lighting_devices.json` + `lighting.device_aliases`.

---

## 5. Diseño UI — Página 3 (`data-page="2"`) de `#settings-module` (`210×212 px`)

Respetando `docs/constitution.md` §4 (*Flat Matte Dark Surface Elevation*, *Regla del Rojo Puro*, GPU compositing `transform`/`opacity`) y sin modificar `src/backend/tray_manager.py`:

- **Contenedor `.settings-slots-viewport` (`186×88 px` útiles dentro de `210×212 px`):**
  - Se añade `<div class="settings-slots-page" data-page="2" aria-hidden="true">` con **3 filas exactas** (`26 px` cada una, `gap: 5px` = `88 px`):
    1. **Fila 1 (`#fastpath-domains-row-1`, clase `.settings-auto-pause-row`):**
       - Título compacto izquierda: `"Fast-Path"` (`settings-slot-title`)
       - 3 switches compactos `19×19 px` (`.auto-pause-switch` / `.fastpath-module-switch`, `data-module="..."`, `aria-pressed`):
         - `apps` (icono ventana/app SVG)
         - `datetime` (icono reloj SVG)
         - `weather` (icono nube/sol SVG)
    2. **Fila 2 (`#fastpath-domains-row-2`, clase `.settings-auto-pause-row`):**
       - Título compacto izquierda: `"Sistema"` (`settings-slot-title`)
       - 3 switches compactos `19×19 px`:
         - `telemetry` (icono chip/actividad SVG)
         - `lighting` (icono foco/luz SVG)
         - `routines` (icono rayo/flujo SVG)
    3. **Fila 3 (`#fastpath-routines-summary`, clase `.settings-slot-btn` / indicador pasivo):**
       - Lado izquierdo: icono lista/flujo + título `"Rutinas"`
       - Lado derecho: badge `#fastpath-routines-badge` (`"0 activas"` / `"N activas"` / `"En pausa"` si `routines === false`) y `title` dinámico con los nombres de las rutinas activas. **Cero campos de entrada de texto conversacional**.
- **Paginación (`#settings-pagination-bar`):**
  - Añadir 3er botón `<button class="settings-page-dot" data-page="2" aria-label="Página 3 de 3">`, actualizar `aria-label` de páginas 1 y 2 a `"Página X de 3"`.
- **Estética y GPU:**
  - Switch activo: `.is-active` (`var(--accent-crimson-tint)` + `var(--accent-crimson-border)` + icono blanco `#FFFFFF`).
  - Switch desactivado: `.is-disabled` (`rgba(255, 255, 255, 0.04)` + borde neutro `var(--border-subtle)` + icono atenuado).
  - Transiciones exclusivamente con `transform`, `opacity`, `background`, `border-color`, `color` (`160 ms`, sin filtros difusos ni reflujos de ventana).

---

## 6. Bloque Obligatorio (2): Modos de Fallo y Fallbacks Cubiertos

| Escenario de Fallo | Componente | Comportamiento / Fallback Silencioso Garantizado |
| :--- | :--- | :--- |
| **JSON corrupto en arranque** | `bootstrap.py` | `_recover_corrupt_json()` mueve el archivo corrupto a `fast_path_config.json.corrupt.bak`, registra `WARNING` en `logs/akai.log` y regenera atómicamente desde `blueprints/fast_path_config.blueprint.json` sin popups. |
| **JSON corrupto o esquema inválido en caliente** | `FastPathConfigManager` | `reload_if_changed()` detecta `JSONDecodeError` o fallo de esquema, **conserva intacta la última configuración válida en RAM**, marca la firma fallida para no inundar el log en cada turno, y registra `ERROR`/`WARNING` en `logs/akai.log`. |
| **`fast_path_config.json` ausente (ej. tests aislados)** | `FastPathConfigManager` | Carga en memoria `blueprints/fast_path_config.blueprint.json` como fallback de solo lectura sin escribir en disco ni romper tests offline. |
| **Fallo de red o timeout de `edge_tts` en registro** | `FastPathAudioCache` / `manage_fastpath.py` | Captura timeout (`12s`) o excepción de red, registra `WARNING`, guarda la entrada en `fast_path_config.json` con `"cached_audio": null` y retorna `status: "ok"` sin abortar el registro. |
| **MP3 cacheado ausente/corrupto en ejecución** | `core.py` (`_dispatch_fast_path_result`) | Si `cached_audio_path` no existe o mide `<= 100` bytes, hace fallback transparente a `synthesize_speech_bytes(fp_result.voz)`. |
| **Fallo de paso individual en rutina multi-paso** | `RoutineExecutor` | Un archivo borrado, app no instalada o foco TCP 5577 offline registra el fallo en `logs/akai.log`, **continúa ejecutando todos los pasos restantes**, nunca emite popups del SO, omite el MP3 cacheado estático y ajusta `voz`/`texto_orbe` reflejando ejecución parcial. |
| **Trigger corto (`< 4` chars), genérico o en colisión** | `manage_fastpath.py` | Rechaza la operación antes de escribir en disco (`exit 1`, JSON `status: "error"`). Colisiones permiten override solo con `--force`; triggers `< 4` chars o en `GENERIC_TRIGGER_BLACKLIST` nunca se permiten ni con `--force`. |
| **Módulo deshabilitado (`false`) en `enabled_modules`** | `FastPathRouter` | Omite evaluación del dominio deshabilitado (incluyendo rutinas o aclaraciones de ese dominio) y retorna `None` silenciosamente para delegar al LLM. |
| **Dispositivos de luz vacíos o desconocidos** | `FastPathRouter` / `magichome_mcp` | Responde de forma neutra (`"Aún no tienes luces configuradas..."` o `"No encontré esa luz..."`) sin asumir `"monitor"` ni `"cama"`. |
| **Cuota de caché MP3 excedida (`> 50` archivos o `> 10 MB`)** | `FastPathAudioCache` | `enforce_lru_quota()` elimina los `.mp3` menos usados recientemente (por `st_mtime_ns`) hasta cumplir ambos límites sin borrar entradas de `fast_path_config.json`. |
| **Error en mutación IPC desde PyWebView** | `core.py` / `app.js` | `toggle_fastpath_module` captura error, registra en `logs/akai.log` y retorna `ok: False`; `app.js` recupera estado real llamando `get_settings_panel_state()` para evitar desincronización visual. |

---

## 7. Bloque Obligatorio (3): Pruebas Deterministas Reproducibles

### 7.1. Suite `unittest` Estándar (`0` dependencias externas, aislada en `TemporaryDirectory`)
Ejecutable individualmente o vía `tools/qa_baseline.py --check-unit`:
1. **`tests/test_fastpath_config.py`:**
   - Carga desde `fast_path_config.json` y fallback en memoria al blueprint neutro si no existe.
   - `reload_if_changed()`: `< 5 ms` cuando no cambia `mtime`, detección inmediata cuando cambia, retención de última config válida en RAM ante JSON corrupto en caliente.
   - `toggle_module()`: persistencia atómica + `.bak`, rechazo de nombre de módulo inválido.
   - Validación de esquema: rechazo de `steps > 8`, `wait` fuera de `[100, 3000]`, URL `javascript:` / `file://`, triggers `< 4` chars o en lista negra.
2. **`tests/test_routine_executor.py`:**
   - Precedencia absoluta de `routines` sobre `apps` y `lighting` en `FastPathRouter`.
   - Módulo `routines: false` retorna `None` (delega al LLM) aunque coincida el trigger.
   - Ejecución de pasos `app`, `file`, `url`, `scene`, `wait` (mockeando `os.startfile`/`Popen`, `webbrowser.open`, `send_raw_magic_home_packet`, `time.sleep` cuando aplique), verificando **cero `shell=True`**.
   - Tolerancia a fallo parcial: paso 2 (`file` inexistente) falla -> pasos 1, 3 y 4 se ejecutan igual, resumen refleja fallo parcial y `cached_audio_path` se anula.
   - Desempeño: disparo de rutina multi-paso `< 150 ms`.
3. **`tests/test_fastpath_audio_cache.py`:**
   - Pre-síntesis con mock de `edge_tts.Communicate`, escritura atómica en `cache_dir` temporal.
   - Fallo de red/timeout en `edge_tts` retorna `None` sin lanzar excepción.
   - Evicción LRU estricta al superar `50` archivos o `10 MB` (verificando orden por `os.utime` simulando hits recientes).
   - `remove_cached_audio` bloquea *path traversal* (`../`).
4. **`tests/test_fastpath_manager_skill.py`:**
   - Pruebas CLI reales por subproceso (o función `main(argv)`) sobre `--config` y `--cache-dir` temporales:
     - `add_app` con auto-descubrimiento mockeado (`StartMenuAppIndexer`/UWP), creación de `.bak` y MP3 cacheado.
     - `add_app` y `add_routine` con fallo de red TTS -> entrada guardada con `cached_audio: null`.
     - Bloqueo de colisiones por defecto y reemplazo con `--force`.
     - Bloqueo de triggers cortos (`"abc"`) o genéricos (`"abre"`, `"trabajo"`).
     - `remove_entry` elimina entrada y borra MP3 asociado.
     - `toggle_module`, `list_entries`, `validate`.
5. **`tests/test_fast_path_router.py` y `tests/test_bootstrap.py`:**
   - Actualización de `test_bootstrap.py`: verificar materialización de `fast_path_config.json` desde blueprint neutro, migración estructural no destructiva y recuperación `.corrupt.bak`.
   - Ampliación de `test_fast_path_router.py`: conmutación de los 6 módulos en `enabled_modules`, dispositivo de luz dinámico `"escritorio"` sin `"monitor"`/`"cama"` en código, `lighting_devices.json` vacío sin menciones rígidas, y precedencia de rutinas.

### 7.2. Comandos Exactos de Verificación Reproducible (Git Bash)
```bash
# 1. Harness base completo (compilación, unittest, auditoría estática, higiene Git, gobernanza, recursos)
./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs --strict-zombies

# 2. Suite unitaria aislada sin caché bytecode
./.venv/Scripts/python.exe -B -m unittest discover -s tests -p "test_*.py" -v

# 3. Verificación CLI determinista de akai-fastpath-manager en entorno vivo (solo lectura)
./.venv/Scripts/python.exe src/akai_brain/.agents/skills/akai-fastpath-manager/scripts/manage_fastpath.py --action validate
./.venv/Scripts/python.exe src/akai_brain/.agents/skills/akai-fastpath-manager/scripts/manage_fastpath.py --action list_entries --kind all
```

### 7.3. Validación Real en PyWebView
1. Matar instancia previa: `taskkill //F //IM pythonw.exe 2>/dev/null || true`
2. Lanzar Akai con logs en vivo (`./.venv/Scripts/python.exe src/backend/core.py --wake` o `--test-greeting`).
3. Abrir Panel Modular (`⚙`), navegar a Página 3 (3er dot / flecha derecha), verificar las 3 filas exactas dentro de `210×212 px` sin scrollbars, desbordes ni parpadeos DWM.
4. Conmutar módulos desde Página 3 y validar que `src/akai_brain/fast_path_config.json` se actualice en disco y que el dominio deshabilitado deje de interceptar comandos inmediatamente en el siguiente turno.

---

## 8. Puntos de Riesgo Identificados y Mitigaciones

1. **Riesgo de regresión en `tests/test_fast_path_router.py` al eliminar diccionarios estáticos:** `TestFastPathRouterOffline` crea un `tmp_root` sin `fast_path_config.json`. **Mitigación:** `FastPathConfigManager` hace fallback automático en memoria al blueprint `blueprints/fast_path_config.blueprint.json` del repositorio raíz cuando `fast_path_config.json` no existe en `repo_root`.
2. **Riesgo de contaminación de datos personales en código (CA-01) al construir la paridad de AzDesktop:** Si se incluye un script migrador con `"Warp"` o `"Samsung Notes"` en `src/backend/`, fallaría la auditoría estática. **Mitigación:** La materialización inicial de `src/akai_brain/fast_path_config.json` en AzDesktop se ejecuta una sola vez antes de purgar los diccionarios legados de `fast_path_router.py`; ningún código versionado contendrá apps ni dispositivos personales.
3. **Riesgo de re-inyección de apps eliminadas en `bootstrap.py`:** `_deep_merge_missing` recursivo podría restaurar `"chrome"` si el usuario lo borró de `apps.homophones`. **Mitigación:** Para `fast_path_config`, la migración en `bootstrap.py` solo fusiona claves estructurales de primer/segundo nivel y nuevas claves de `enabled_modules`, respetando listas/diccionarios de usuario existentes.
4. **Riesgo de bloqueo de hilo UI o Audio por `wait` en rutinas:** **Mitigación:** `RoutineExecutor` ejecuta pasos `wait` (`100–3000 ms`) exclusivamente dentro de un hilo `threading.Thread(..., daemon=True)` tras completar la respuesta `FastPathResult` en `< 150 ms`.
