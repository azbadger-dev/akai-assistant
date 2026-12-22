# Tareas Atómicas — Spec 032: Saneamiento Total, Fast-Path Modular y Motor de Rutinas Dinámicas

Plan de arquitectura: [`plan.md`](./plan.md)  
Spec de origen: [`spec.md`](./spec.md)

---

## Fase 1 — Blueprint Neutro, Configuración Externa y Bootstrap (12.1)

- [x] **T1:** Actualizar `.gitignore` para excluir `src/akai_brain/fast_path_config.json`, `src/akai_brain/fast_path_config.json.bak` y `assets/cached_fastpath/`.
- [x] **T2:** Crear `blueprints/fast_path_config.blueprint.json` con esquema v1 neutro y universal (apps estándar `Chrome`, `Spotify`, `Discord`, `Code`, `Notepad`, `Calculator`, `Paint`, `Task Manager`, `Explorer`, `PowerShell`; sin `Warp`, `Samsung Notes`, `Git Bash` ni `Epic Games`; `custom_apps: {}`, `lighting: {"device_aliases": {}, "scene_voice_phrases": {}}`, `routines: {}`).
- [x] **T3:** Materializar `src/akai_brain/fast_path_config.json` en el entorno local (`AzDesktop`) preservando al 100% los alias (`HOMOPHONES_DICT`), `APP_VOICE_PHRASES`, `APP_DISPLAY_NAMES`, `NATIVE_SYSTEM_APPS`, `custom_apps` (`Warp`, `Samsung Notes`, `Git Bash`, `Epic Games`), `lighting.device_aliases` (`monitor`/`barra`, `cama`/`cabecera`) y `lighting.scene_voice_phrases` vigentes antes de purgar `fast_path_router.py`.
- [x] **T4:** Crear `src/backend/fastpath_config.py` (módulo puro sin imports de UI/Mutex) implementando `FastPathConfigManager`, `FastPathCompiledConfig`, validación estricta de esquema (`validate_fastpath_config`), recarga thread-safe por `(st_mtime_ns, st_size)` (`reload_if_changed()`), retención de última config válida en RAM ante JSON corrupto en caliente, escritura atómica (`.tmp` + `os.replace` + `.bak`), `toggle_module()` y `get_ui_summary()`.
- [x] **T5:** Registrar `fast_path_config` en `BLUEPRINT_MANIFEST` de `src/backend/bootstrap.py` e implementar migración estructural no destructiva para que nuevas claves estructurales/módulos se agreguen sin restaurar apps borradas ni alterar alias/rutinas del usuario, soportando recuperación `.corrupt.bak`.

## Fase 2 — Deshardcodeo del Router, Cerebro, MCP y Skills (12.1)

- [x] **T6:** Refactorizar `src/backend/fast_path_router.py` para consumir `FastPathConfigManager`:
  - Añadir `cached_audio_path: Optional[str] = None` a `FastPathResult`.
  - Eliminar `HOMOPHONES_DICT`, `APP_VOICE_PHRASES`, `APP_DISPLAY_NAMES`, `NATIVE_SYSTEM_APPS`, `LIGHTING_SCENE_VOICE_PHRASES`, `DEFAULT_BASE_SCENES`, `_MONITOR_TARGET_RE`, `_CAMA_TARGET_RE` y referencias personales en `StartMenuAppIndexer.find_target_for_canonical` y `_AUTONOMOUS_LIGHTING_RE`.
  - Implementar resolución dinámica de dispositivos de luz (`lighting.device_aliases` + `lighting_devices.json`) y verificación de `enabled_modules` (`apps`, `datetime`, `weather`, `telemetry`, `lighting`, `routines`) con retorno silencioso `None` cuando un dominio esté deshabilitado.
  - Hacer dinámica la descripción de GPU en `_fetch_gpu_telemetry()` / `get_pc_telemetry_fast()`.
- [x] **T7:** Sanear `src/akai_brain/AGENTS.md`: eliminar `D:\Proyectos`, sustituir ejemplos rígidos de `monitor`/`cama` y escenas fijas por directivas dinámicas referidas a `lighting_devices.json` y `lighting_scenes.json`, y registrar la skill oficial `akai-fastpath-manager` (preservando `azbadger.akai.assistant.v1`).
- [x] **T8:** Sanear `src/akai_brain/magichome_mcp/server.py` y `src/akai_brain/magichome_mcp/scenes.py`: eliminar `_load_fallback_scenes()` con escenas/dispositivos personales hardcodeados y limpiar docstrings con nombres de dispositivos personales fijos.
- [x] **T9:** Actualizar `src/akai_brain/.agents/skills/akai-os-control/scripts/launch_app.py` (y ejemplo `D:\Documents` en `SKILL.md`) para consumir `src/akai_brain/fast_path_config.json` (fallback al blueprint neutro) como única fuente de verdad de alias/ejecutables sin listas duplicadas.

## Fase 3 — Motor de Rutinas, Pre-Cacheo MP3 y Skill `akai-fastpath-manager` (12.2)

- [x] **T10:** Crear `src/backend/routine_executor.py` (módulo puro) con `RoutineExecutor` y `RoutineExecutionSummary`:
  - Lista blanca cerrada `{app, file, url, scene, wait}` (`wait` en `100..3000 ms`, máximo `8` pasos, `0` `shell=True`, validación estricta `http://`/`https://` en URLs).
  - Ejecución inmediata no bloqueante de pasos previos al primer `wait` (`< 150 ms`), ejecución secuencial asíncrona en hilo daemon para `wait` y cola restante, y tolerancia a fallos parciales (registra en `logs/akai.log`, continúa pasos restantes, sin popups del SO, refleja fallo parcial en `voz`/`texto_orbe`).
- [x] **T11:** Integrar `RoutineExecutor` en `FastPathRouter` (`_evaluate_routines`) con **precedencia absoluta** de `routines` sobre `apps` y `lighting` cuando `enabled_modules["routines"]` es `True`.
- [x] **T12:** Crear `src/backend/fastpath_audio_cache.py` con `FastPathAudioCache`: pre-síntesis `edge_tts` (`es-CL-CatalinaNeural` -> `es-MX-DaliaNeural` con `xml:lang='es-ES'`), fallback silencioso `None` ante error/timeout de red, escritura atómica, verificación segura sin *path traversal*, actualización de uso LRU (`touch_cached_audio`) y evicción estricta por cuota (`50` archivos / `10 MB`).
- [x] **T13:** Crear la skill cerrada `src/akai_brain/.agents/skills/akai-fastpath-manager/`:
  - `SKILL.md` con guía de invocación y reglas de seguridad.
  - `scripts/manage_fastpath.py` implementando `--action validate | list_entries | toggle_module | add_app | add_routine | remove_entry`, auto-descubrimiento vía `StartMenuAppIndexer` + UWP `Get-StartApps`, rechazo de triggers `< 4` chars o genéricos, bloqueo de colisiones (`--force` opcional), escritura atómica + `.bak`, pre-síntesis MP3 y limpieza de MP3 huérfanos en `remove_entry`.

## Fase 4 — Integración IPC (`core.py`) y UI Página 3 (`#settings-module`)

- [x] **T14:** Integrar Spec 032 en `src/backend/core.py`:
  - Actualizar `_dispatch_fast_path_result()` para reproducir directamente `fp_result.cached_audio_path` (`~0 ms` síntesis) actualizando LRU, con fallback transparente a `synthesize_speech_bytes(fp_result.voz)`.
  - Exponer `get_fastpath_state()` y `toggle_fastpath_module(module_name, enabled)` en `AkaiApi`, e incluir `"fastpath"` en `get_settings_panel_state()`.
  - Al finalizar turnos de Deep Brain en `execute_action()`, llamar `fast_path_router.config_manager.reload_if_changed()` y empujar `window.setFastPathState(...)` a `dock_window` si la configuración cambió.
- [x] **T15:** Implementar Página 3 (`data-page="2"`) en `src/frontend/index.html`, `src/frontend/styles.css` y `src/frontend/app.js`:
  - 3 filas exactas dentro de `210×212 px` (`88 px` viewport): 2 filas de 3 switches compactos (estilo `#auto-pause-control`) para `apps`, `datetime`, `weather` y `telemetry`, `lighting`, `routines` + 1 fila resumen de estado de rutinas activas (`#fastpath-routines-summary`), sin campos de texto conversacional y cumpliendo *Flat Matte Dark* + *Regla del Rojo Puro* + GPU compositing.
  - Añadir 3er dot en `#settings-pagination-bar`, `window.setFastPathState(...)` y handlers IPC con bloqueo anti-reentrada.

## Fase 5 — Auditoría Estática, Suite `unittest` y Validación QA Integral

- [x] **T16:** Actualizar `tools/qa_baseline.py`: añadir `src/akai_brain/fast_path_config.json`, `.bak` y `assets/cached_fastpath` a `DYNAMIC_GIT_EXCLUSIONS` / chequeo Git, añadir escaneo estático anti-datos-personales (**CA-01**) y validación estructural de `blueprints/fast_path_config.blueprint.json`.
- [x] **T17:** Crear y ampliar la suite `unittest` (`0` dependencias externas, aislada con `TemporaryDirectory`):
  - `tests/test_fastpath_config.py`
  - `tests/test_routine_executor.py`
  - `tests/test_fastpath_audio_cache.py`
  - `tests/test_fastpath_manager_skill.py`
  - Actualizar `tests/test_bootstrap.py` y `tests/test_fast_path_router.py`.
- [x] **T18:** Ejecutar la planilla completa [`testing-checklist.md`](./testing-checklist.md) (incluyendo `tools/qa_baseline.py --all --strict-tray --strict-reqs --strict-zombies`, paridad AzDesktop y prueba visual real en PyWebView) y verificar limpieza del repositorio sin archivos temporales.
