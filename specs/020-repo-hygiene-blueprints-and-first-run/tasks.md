# Tasks — Spec 020: Higiene del Repositorio, Sistema de Auto-Bootstrap por Blueprints, Desacoplamiento Total de Identidad y Experiencia de Primera Ejecución

**Estado:** Completada y Certificada por QA (25/25 PASA)  
**Especificación:** [specs/020-repo-hygiene-blueprints-and-first-run/spec.md](spec.md)  
**Plan Técnico:** [specs/020-repo-hygiene-blueprints-and-first-run/plan.md](plan.md)  
**Planilla de Testing:** [specs/020-repo-hygiene-blueprints-and-first-run/testing-checklist.md](testing-checklist.md)

---

## Fase 1: Bloque A — Higiene del Repositorio y Regla Zero Data Loss

- [x] **T1: Inventariar seguimiento Git y verificar copias reales en disco antes de desvincular**
  - Inspeccionar con `git ls-files` y `ls -la` en Git Bash los archivos `.env`, `src/akai_brain/last_session_context.json`, `src/akai_brain/long_term_memory.json`, `src/akai_brain/long_term_memory.json.bak`, `src/akai_brain/lighting_devices.json` y `src/akai_brain/lighting_scenes.json`, registrando su existencia y tamaños para verificar integridad posterior (RF-3).

- [x] **T2: Reforzar `.gitignore` con todo el inventario dinámico, privado y efímero**
  - Editar [.gitignore](../../.gitignore) conservando las reglas existentes y añadiendo `config.json`, `.env`, `src/akai_brain/last_session_context.json`, `src/akai_brain/long_term_memory.json`, `src/akai_brain/long_term_memory.json.bak`, `src/akai_brain/lighting_devices.json`, `src/akai_brain/lighting_scenes.json`, `*.tmp`, `*.corrupt.bak` y `scratch/` (RF-2).
  - Verificar con `git check-ignore -v` que `.env.example`, `blueprints/*.blueprint.json`, `src/akai_brain/AGENTS.md` y `.agents/skills/` **no** queden ignorados (RF-1).

- [x] **T3: Crear plantilla pública `.env.example` sin secretos**
  - Crear [.env.example](../../.env.example) en la raíz declarando de forma documentada `GROQ_API_KEY=`, `WAKE_WORD_MODEL_PATH=` y `PICOVOICE_ACCESS_KEY=` con valores vacíos (`0` claves reales, RF-4).

- [x] **T4: Ejecutar `git rm --cached` sobre archivos dinámicos y privados verificando 0 pérdida de datos**
  - Ejecutar `git rm --cached .env src/akai_brain/last_session_context.json src/akai_brain/long_term_memory.json src/akai_brain/lighting_devices.json src/akai_brain/lighting_scenes.json` (y cualquier `.bak` rastreado si existiera en `git ls-files`).
  - Confirmar inmediatamente que todos los archivos reales en disco conservan exactamente su contenido y tamaño previos al comando (RF-3, RNF-4).

---

## Fase 2: Bloque B — Carpeta `blueprints/` y Motor `src/backend/bootstrap.py`

- [x] **T5: Crear la carpeta `blueprints/` y los 5 blueprints JSON canónicos en la raíz**
  - Crear `blueprints/config.blueprint.json` (`schema_version: 1`, `onboarding_completed: false`, `voice_volume: 1.0`, bloque `ui.spatial_memory` con `expanded_window` y `mini_widget`, `weather_location_cache: null`).
  - Crear `blueprints/last_session_context.blueprint.json` (`{"session_turns": []}`).
  - Crear `blueprints/long_term_memory.blueprint.json` (`{"next_id": 1, "contexto_general": [], "reglas": [], "contexto_usuario": []}`).
  - Crear `blueprints/lighting_devices.blueprint.json` (`{"devices": {}}`).
  - Crear `blueprints/lighting_scenes.blueprint.json` (`"default_scene": "modo_normal"` y exclusivamente las 4 escenas base protegidas `modo_normal`, `modo_akai`, `modo_calido`, `modo_2022`, sin `modo_cine` ni IPs/MACs, RF-6).

- [x] **T6: Implementar `BLUEPRINT_MANIFEST`, `BootstrapResult`, Sondeo Pre-Bootstrap y check silencioso de `.env` en `src/backend/bootstrap.py`**
  - Crear [src/backend/bootstrap.py](../../src/backend/bootstrap.py) con tipado estático estricto (`BlueprintEntry`, `BootstrapResult`, `BLUEPRINT_MANIFEST` único para las 5 entradas marcando los 3 indicadores de estado: `config.json`, `long_term_memory.json`, `last_session_context.json`).
  - Implementar `_probe_previous_state()` cubriendo la matriz completa de RF-16 y el caso límite de `config.json` corrupto: `0/3` $\rightarrow$ `is_first_run=True` / `onboarding_completed=False`; `>=1/3` válidos sin `config.json` $\rightarrow$ `onboarding_completed=True` / `is_first_run=False`; `config.json` válido $\rightarrow$ `is_first_run = not onboarding_completed`; `config.json` corrupto con otro indicador válido $\rightarrow$ `onboarding_completed=True` / `is_first_run=False`; todos corruptos/ausentes $\rightarrow$ `onboarding_completed=False` / `is_first_run=True`.
  - Implementar `_check_env_silently(repo_root)` registrando únicamente `WARNING` en `logs/akai.log` si falta `.env` o `GROQ_API_KEY` está vacía, sin bloqueos, audio ni popups.

- [x] **T7: Implementar creación atómica, migración no destructiva, recuperación `.corrupt.bak` y helpers públicos en `src/backend/bootstrap.py`**
  - Implementar `_validate_payload_structure()`, `_recover_corrupt_json()` (respaldo a `.corrupt.bak` + log `WARNING` en `<repo_root>/logs/akai.log` + regeneración atómica), `_deep_merge_missing()` (inyecta únicamente claves y sub-claves faltantes sin pisar valores existentes, listas ni escenas personalizadas como `modo_cine`; restaura las 4 escenas base si faltaran; evita escrituras si no hubo cambios) y `_write_json_atomic()` (`.tmp` + `os.replace`).
  - Implementar `run_bootstrap(repo_root=None) -> BootstrapResult` garantizando ejecución en `< 20 ms` (RF-7, RF-8, RNF-1).
  - Exportar los helpers públicos `resolve_repo_root()`, `load_blueprint()`, `load_config()`, `update_config_atomic(patch, repo_root=None)` y `mark_onboarding_completed(repo_root=None)`.

---

## Fase 3: Bloque C — Perfil Dinámico (`user_profile.py`), Desacoplamiento Total y Paridad Local

- [x] **T8: Crear `src/backend/user_profile.py` con lectura LTM cacheada por `mtime` y extracción segura de perfil**
  - Crear [src/backend/user_profile.py](../../src/backend/user_profile.py) definiendo `@dataclass(frozen=True) class UserProfile(name, location_text, pronouns)` y `get_user_profile(repo_root=None, ltm_path=None)` con caché thread-safe por `(st_mtime_ns, st_size)` (`< 0.1 ms` en caliente).
  - Implementar extracción de primer nombre (patrones `"Mi nombre es X"`, `"Me llamo X"`, `"Soy X"` con guarda contra palabras comunes como `"Soy una persona..."` y omitiendo entradas de apodo como `"en lugar de Fabricio"`), ubicación (`"Vivo en ..."`, `"Resido en ..."`, `"Ubicación: ..."`, etc.) y pronombres (`masculino`/`femenino`/`neutro`). Retornar `None` en cada campo ausente o cuando la LTM esté vacía.

- [x] **T9: Implementar `fetch_local_weather()` con Open-Meteo Geocoding segmentado y caché persistente en `config.json`**
  - En `src/backend/user_profile.py`, implementar `fetch_local_weather(location_text, repo_root=None) -> Optional[Tuple[float, str, str]]`:
    - Si `location_text` es `None` o vacío, retornar `None` inmediatamente sin llamadas HTTP.
    - Consultar `weather_location_cache` vía `bootstrap.load_config(repo_root)` e invalidar automáticamente si cambia `location_text`.
    - Resolver coordenadas mediante `https://geocoding-api.open-meteo.com/v1/search` (`0` API keys) probando segmentos separados por coma de mayor especificidad a ciudad/país con filtrado por país/región (resolviendo `"San Francisco, Ciudad de Panamá, Panamá"` $\rightarrow$ `"Ciudad de Panamá"`), guardando `(query, display_city, lat, lon)` vía `update_config_atomic`.
    - Consultar `https://api.open-meteo.com/v1/forecast` y mapear `weather_code` al español; en fallo de red/timeout registrar `WARNING` silencioso y retornar `None`.

- [x] **T10: Integrar `run_bootstrap()` y desacoplar saludo, despedida y clima en `src/backend/core.py`**
  - En [src/backend/core.py](../../src/backend/core.py), invocar `run_bootstrap(repo_root=repo_root)` dentro de `main()` **antes** de instanciar `SearchEngine`, `LtmManager`, `AntigravityDaemon`, `InstantAckSpeaker`, `FastPathRouter` y `CachedAcksManager`.
  - Eliminar la importación y definición duplicada de `_fetch_panama_weather()`. Mantener intacto `SetCurrentProcessExplicitAppUserModelID("azbadger.akai.assistant.v1")`.
  - Refactorizar `_run_startup_greeting()` y `voz_despedida` (en confirmación de apagado) usando `get_user_profile()` y `fetch_local_weather()`: saludo/despedida neutra y sin parte meteorológico si falta nombre o ubicación en LTM; saludo/despedida personalizada + clima dinámico si están presentes en LTM (RF-9, RF-10).

- [x] **T11: Desacoplar dispositivos, clima y frases de re-pregunta en `src/backend/fast_path_router.py`**
  - Eliminar `DEVICE_IPS` hardcodeado (`192.168.x.2`, `192.168.x.6`) y crear `DeviceManager` con recarga en caliente por `mtime` sobre `src/akai_brain/lighting_devices.json`.
  - Actualizar `SceneManager.apply_scene_async()`, `send_magic_home_async()`, `_evaluate_lighting_scenes()`, `_evaluate_lighting_power()` y `resolve_clarification()` (`clarify_power_on`, `clarify_power_off`) para operar exclusivamente con `DeviceManager`; cuando `devices` sea `{}` o no exista el dispositivo solicitado, **no** abrir sockets TCP y devolver `FastPathResult` cortés (`espera_respuesta=False`) (RF-11.3).
  - Eliminar `"panama"` de `LOCAL_QUERY_MODIFIERS`, adaptar `has_foreign_location_or_target()` con tokens dinámicos de `profile.location_text`, eliminar `_fetch_panama_weather()` y actualizar `get_weather_fast()` con `user_profile.py` (respondiendo cortésmente sin inventar ciudad cuando falte ubicación en LTM, RF-11.1).
  - Reemplazar `", Fabricio"` fijo en las 5 variantes de `_evaluate_truncated_command()` (`clarify_app`, `clarify_scene`, `clarify_power_on`, `clarify_power_off`, `clarify_ambiguous_pon`) y en `_build_aborted_clarification_result()` usando `get_user_profile().name` dinámicamente (RF-11.2).

- [x] **T12: Desacoplar `src/backend/antigravity_daemon.py` y `src/backend/instant_ack.py`**
  - En [src/backend/antigravity_daemon.py](../../src/backend/antigravity_daemon.py), reemplazar `"Fabricio"` en el fallback ante entrada vacía de `send_instruction()` usando `get_user_profile(ltm_path=self.ltm_filepath).name` (RF-12.1).
  - En [src/backend/instant_ack.py](../../src/backend/instant_ack.py), eliminar `"Fabricio"` de `SYSTEM_PROMPT`, `REASONING_ACK_PROMPT` y `LIGHTING_ACK_PROMPT` construyendo prompts dinámicos desde `get_user_profile().name` (con trato neutro explícito cuando sea `None`, RF-12.2).

- [x] **T13: Eliminar IPs/MACs personales de `src/akai_brain/magichome_mcp/controller.py`**
  - Editar `_load_default_devices()` en [src/akai_brain/magichome_mcp/controller.py](../../src/akai_brain/magichome_mcp/controller.py) para inicializar `self.devices = {}` vacío sin IPs ni MACs privadas, y devolver error descriptivo limpio cuando `self.devices` esté vacío sin abrir sockets TCP (RF-14).

- [x] **T14: Estandarizar `AGENTS.md`, `SKILL.md` y asegurar paridad en LTM local (RF-13, RF-15)**
  - Editar [src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md), [akai-os-control/SKILL.md](../../src/akai_brain/.agents/skills/akai-os-control/SKILL.md) y [akai-screen-view/SKILL.md](../../src/akai_brain/.agents/skills/akai-screen-view/SKILL.md): eliminar `"Fabricio"`, IPs (`192.168.x.2`, `192.168.x.6`), MACs (`<MAC_MONITOR>`, `<MAC_CAMA>`) y usuario Windows fijo, refiriéndose a `"el usuario"` y delegando identidad/trato a `long_term_memory.json` y dispositivos a MCP / `lighting_devices.json`.
  - Añadir en el archivo local `src/akai_brain/long_term_memory.json` (solo local, nunca en el blueprint) la entrada en `contexto_usuario` con la preferencia de trato cercano, ágil y técnico con pronombres masculinos (RF-15).

---

## Fase 4: Bloque D — Experiencia de Primera Ejecución (`_run_onboarding_presentation`) y Modos CLI

- [x] **T15: Implementar `build_onboarding_payload()` determinista en `src/backend/core.py`**
  - Crear `build_onboarding_payload()` generando localmente (`0` tokens LLM) `voz` (identidad, capacidades, invocación *"Oye Akai"* e invitación abierta), `texto_orbe` (`<= 60` chars), `modulo_izquierdo` (tarjetas `[1]`, `[2]`, `[3]` con viñetas `•` compatibles con `parse_markdown_to_html`, 0 tablas GFM y 0 LaTeX) y `espera_respuesta=True` (RF-18, RF-19, RF-24, RNF-5).

- [x] **T16: Implementar `_run_onboarding_presentation()` con expansión Dock 514px, Anti-Glitch y sellado atómico en `src/backend/core.py`**
  - Incorporar `_dock_loaded_event`, `_onboarding_lock` y `_onboarding_in_progress`.
  - En `_run_onboarding_presentation()`: validar red y sintetizar audio Vivienne (`< 1.5s` objetivo); ante falta de red o fallo total de TTS aplicar regla Anti-Glitch (mantener `STANDBY` oculto, log en `logs/akai.log`, conservar `onboarding_completed=False` y `onboarding_pending=True`).
  - Tras síntesis exitosa y espera a `_dock_loaded_event`: expandir Dock (`set_dock_hit_region(has_left_module=True)`, `514×339` px), mostrar ventana, ejecutar `emergeFromTaskbar()` y `playAkaiVoice(..., 'onboarding')`, y sellar `mark_onboarding_completed(repo_root)` exclusivamente tras confirmar despacho sin error (RF-17, RF-20, RF-21).

- [x] **T17: Implementar rama `audio_type == "onboarding"` en `AkaiApi.on_tts_finished()` y verificar `src/frontend/app.js`**
  - Añadir `elif audio_type == "onboarding":` en `AkaiApi.on_tts_finished()` dentro de `src/backend/core.py` (desbloquea `is_processing_locked`, verifica guarda `if is_standby: return`, actualiza Tray `"LISTENING"` e invoca `audio_engine_instance.trigger_auto_mic()` **sin** colapsar a Standby como `"startup"`).
  - Auditar [src/frontend/app.js](../../src/frontend/app.js) confirmando manejo íntegro de `audioType = 'onboarding'` (tarjeta `#preview-module`, transición a `LISTENING` y callback `on_tts_finished('onboarding')`).

- [x] **T18: Orquestar los 4 modos CLI e interceptar primera activación desde `--standby` en `core.py` y `audio_engine.py`**
  - Actualizar `main()` en `src/backend/core.py` para inicializar `onboarding_pending = bootstrap_result.is_first_run` y despachar exactamente según modo: normal/`--wake` $\rightarrow$ `_run_onboarding_presentation()`, `--startup` $\rightarrow$ `_run_onboarding_presentation()`, `--test-greeting` $\rightarrow$ `_run_onboarding_presentation()` si `is_first_run` o `_run_startup_greeting()` si `False`, `--standby` $\rightarrow$ permanecer oculto en `STANDBY` manteniendo `onboarding_pending=True` y `onboarding_completed=False` (RF-22).
  - Actualizar `wake_up_to_listening()` y `on_wake_word_detected() -> bool` en `src/backend/core.py` junto con `AudioEngine._listen_loop()` en [src/backend/audio_engine.py](../../src/backend/audio_engine.py) para interceptar la primera activación interactiva (Tray, SingleInstance o Wake Word *"Oye Akai"*) lanzando `_run_onboarding_presentation()` sin iniciar grabación simultánea sobre la locución de bienvenida.

---

## Fase 5: Auditoría Final, Integridad de `tray_manager.py` y Limpieza

- [x] **T19: Auditar `tray_manager.py`, `requirements.txt` y rastreo estático de datos personales**
  - Confirmar con `git diff src/backend/tray_manager.py` que el System Tray está 100% intacto (RF-23), confirmar `0` dependencias nuevas en `requirements.txt` (RNF-2) y ejecutar búsqueda estática sobre todo archivo versionado verificando `0` ocurrencias de `"Fabricio"`, `"San Francisco, Ciudad de Panamá"`, `8.9897`, `-79.5028`, `192.168.x.2`, `192.168.x.6`, `<MAC_MONITOR>` y `<MAC_CAMA>` (manteniendo `AppUserModelID` intacto).

- [x] **T20: Validación de humo integral, higiene `git status` y purga de temporales**
  - Ejecutar pruebas de humo en directorio temporal y en el entorno real (verificando `< 20 ms` de bootstrap, paridad de saludo/clima/luces y `git status` con working tree limpio respecto a archivos dinámicos).
  - Eliminar cualquier archivo o script temporal en `scratch/` dejando el repositorio inmaculado antes de entregar al Reviewer/QA.
