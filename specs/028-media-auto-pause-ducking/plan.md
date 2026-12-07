# Plan Técnico — Spec 028 (`Media Auto-Pause & Ducking`)

## Arquitectura General
La solución incorpora un módulo especializado y sin nuevas dependencias (`src/backend/media_controller.py`) que orquesta **Windows GSMTC** (vía `pythonnet` / `System.Runtime.WindowsRuntime` ya cargado por PyWebView) y **Windows Core Audio API `eRender`** (vía `ctypes` puro sobre `IAudioSessionManager2`, `IAudioSessionControl2`, `ISimpleAudioVolume` e `IAudioMeterInformation`), conectado estrictamente por eventos al ciclo de vida de voz en `src/backend/core.py` y expuesto en la Página 2 del panel modular `⚙`.

```
[Wake Word / --wake / Replay / Startup] ──► media_controller.acquire_hold(reason)
                                                ├── 1. GSMTC: Session.PlaybackStatus == Playing (4) -> TryPauseAsync()
                                                └── 2. Core Audio eRender (apps activas no-Akai, no-GSMTC, peak > 0.0002)
                                                       -> ISimpleAudioVolume.SetMasterVolume(orig * duck_ratio)

[on_tts_finished("ack") / Deep Brain Think] ──► media_controller.release_hold("thinking")
                                                ├── GSMTC paused by Akai & still Paused -> TryPlayAsync()
                                                └── Core Audio ducked -> fade-in suave ~300 ms (6x50ms)

[Final TTS Speaking / Fallback / Shutdown]  ──► media_controller.acquire_hold("speaking_final")
[on_tts_finished("final") (espera=False)]   ──► media_controller.release_hold("turn_complete")
[on_tts_finished("final") (espera=True)]    ──► mantener hold activo -> LISTENING -> siguiente ciclo
[Timeout / Standby / Barge-In / Toggle OFF] ──► media_controller.release_hold(reason)
```

## Módulos y Cambios Exactos

### 1. Configuración y Blueprint (`blueprints/config.blueprint.json`)
- Añadir las 3 claves nuevas preservando `schema_version` / claves previas:
  - `"media_auto_pause_enabled": true`
  - `"media_duck_volume": 0.15`
  - `"media_exclusions": []`
- `src/backend/bootstrap.py` ya migra automáticamente claves faltantes desde `blueprints/config.blueprint.json` hacia `config.json` sin tocar preferencias previas (no requiere edición).

### 2. Controlador Multimedia (`src/backend/media_controller.py` — archivo nuevo)
- Clase `MediaController`:
  - Estado protegido con `threading.RLock()`:
    - `enabled: bool`, `duck_volume: float` (clamp `[0.05, 0.90]`, default `0.15`), `exclusions: List[str]`.
    - `_hold_active: bool`, `_hold_mode: str` (`"none"`, `"paused"`, `"ducked"`, `"hybrid"`), `_hold_label: str`, `_hold_reason: str`.
    - `_paused_gsmtc_apps: List[str]` (`SourceAppUserModelId` pausados por Akai en el ciclo vigente).
    - `_ducked_sessions: Dict[str, Tuple[float, float, str]]` mapeando `session_instance_id -> (orig_vol, applied_vol, app_name)`.
    - `_fade_generation: int` para cancelar de forma segura cualquier hilo de *fade-in* si inicia un nuevo `acquire_hold` durante los `300 ms` de restauración.
  - **Exclusión segura de Akai y utilidades loopback:**
    - `_get_self_process_tree_pids()`: `os.getpid()` + descendientes recursivos via `psutil.Process(os.getpid()).children(recursive=True)` (protege `msedgewebview2.exe` de PyWebView para no atenuar la propia voz de Akai).
    - `_BUILTIN_NON_CONTENT_EXCLUSIONS = {"audiodg", "svchost", "fxsound", "rainmeter", "voicemeeter", "equalizerapo"}` para evitar tocar procesos DSP de ruteo virtual o widgets pasivos.
  - **GSMTC (`clr` + `System.Runtime.WindowsRuntime`):**
    - Precalentamiento opcional ligero (`warmup()`) en segundo plano tras arrancar para que la primera llamada caliente tarde `< 35 ms`.
    - Cachear `GlobalSystemMediaTransportControlsSessionManager` (solicitado una vez con `AsTask` + timeout seguro `< 1.0 s`) y re-solicitarlo solo si falla la llamada COM.
    - Para cada sesión con `PlaybackStatus == 4` (`Playing`) y no excluida: llamar `TryPauseAsync()` y almacenar su `SourceAppUserModelId` y nombre amigable.
    - En `release_hold`: volver a consultar `mgr.GetSessions()`; solo enviar `TryPlayAsync()` a sesiones cuyo `SourceAppUserModelId` esté en `_paused_gsmtc_apps` **y** cuya sesión siga en `PlaybackStatus == 5` (`Paused`).
  - **Core Audio Ducking (`ctypes` puro sobre `eRender`):**
    - Reutilizar/compartir primitivas COM ligeras (`_COM_GUID`, `_com_vtable_call`, `_com_release`, `_get_process_image_path`, `_extract_friendly_app_name`) o importar los helpers privados seguros de `audio_engine.py` sin tocar la lógica de `AudioEngine`.
    - GUIDs verificados:
      - `_IID_ISIMPLE_AUDIO_VOLUME = 87CE5498-68D6-44E5-9215-6DA47EF883D8` (`3=SetMasterVolume`, `4=GetMasterVolume`, `6=GetMute`)
      - `_IID_IAUDIO_METER_INFORMATION = C02216F6-8C67-4B5B-9D00-D008E73E0064` (`3=GetPeakValue`)
      - `IAudioSessionControl2` (`13=GetSessionInstanceIdentifier`, `14=GetProcessId`, `15=IsSystemSoundsSession`)
    - En `acquire_hold`: enumerar dispositivos activos `eRender` (`0`), filtrar `AudioSessionState == 1`, no sistema (`IsSystemSoundsSession() != 0`), PID fuera del árbol Akai, nombre fuera de exclusiones y apps ya pausadas vía GSMTC, `muted == False`, `orig_vol > 0.02`, y `peak > 0.0002`. Guardar `(orig_vol, ducked_vol, app_name)` por `session_instance_id` (o clave fallback `pid:device_idx:sess_idx`) y bajar volumen a `max(0.01, min(orig_vol, orig_vol * duck_volume))`.
    - En `release_hold`: en hilo daemon ligero (`6` pasos × `50 ms` = `~300 ms`), interpolar suavemente de `applied_vol -> orig_vol`, verificando antes de subir que el volumen actual de la sesión siga dentro de `±0.04` respecto a `applied_vol` (respetando cambios manuales del usuario en el mezclador de Windows). Limpiar memoria al terminar y liberar todas las interfaces COM con `_com_release()`.
  - **Idempotencia:**
    - Si `acquire_hold` se llama estando `_hold_active == True`, actualizar `_hold_reason` / detectar **solo sesiones nuevas adicionales** que no estén aún capturadas sin sobrescribir `orig_vol` ni borrar `_paused_gsmtc_apps` ya retenidos.
    - Si `set_enabled(False)` se llama con `_hold_active == True`, deshabilitar y ejecutar `release_hold("disabled_by_user")` inmediatamente.

### 3. Orquestación e IPC en `src/backend/core.py`
- Config startup y `Api` (cerca de líneas `900-1035`, `1845-1905`, `1945-1980`):
  - Cargar `"media_auto_pause_enabled"`, `"media_duck_volume"`, `"media_exclusions"` desde `config.json` e instanciar `media_controller_instance = MediaController(...)` con callback `on_state_changed=_on_media_hold_changed` (que empujará `window.setMediaLockState(...)` al Dock).
  - Extender `Api.get_settings_panel_state()` con `"media_lock_enabled"`, `"media_lock_active"`, `"media_lock_mode"`, `"media_lock_app"`.
  - Agregar `Api.set_media_auto_pause_enabled(enabled: Any) -> Dict[str, Any]` persistiéndolo atómicamente con `update_config_atomic(...)` y conmutando en caliente `media_controller_instance.set_enabled(...)`.
- Hooks exactos del ciclo de vida (sin polling):
  1. `on_tts_finished("ack")` (L2176): `release_media_hold("thinking")` antes de continuar esperando a Deep Brain.
  2. `on_tts_finished("final")` (L2183): si `not last_espera_respuesta`, llamar `release_media_hold("turn_complete")` (y si `last_espera_respuesta` es `True`, mantener la retención intacta hacia `LISTENING` / `trigger_auto_mic()`).
  3. `on_tts_finished("startup")` (L2215): `release_media_hold("startup_complete")`.
  4. `on_tts_finished("onboarding")` (L2222): si `not last_espera_respuesta` (o `is_standby`), `release_media_hold("onboarding_complete")`; si `last_espera_respuesta` es `True`, mantener activo.
  5. `Api.set_replay_state(active)` (L1945): `acquire_media_hold("replay")` al iniciar replay (`target_active == True`), y `release_media_hold("replay_complete")` al detener/terminar (`was_replay`).
  6. `request_standby()`, `standby_completed()`, verbal `is_standby_command`, `on_timeout()` y salida en `restart_akai()`: `release_media_hold(...)`.
  7. `on_wake_word_detected()` (L2395) y `wake_up_to_listening()` (L3632): `acquire_media_hold("listening")`.
  8. `execute_action()` en `on_command_detected()` (L2960-L3106):
     - Si `cached_acks_manager` **no** emite `ack_b64` para ese turno (o no hay `dock_window`) antes de `daemon.send_instruction(...)`, ejecutar `release_media_hold("thinking_no_ack")` para que la música suene mientras Gemini piensa.
     - Justo antes de `_dispatch_final_ui_response(...)`, Fast-Path (`_dispatch_fast_path_result`), Quota Cooldown (`_dispatch_quota_cooldown_response`), apagado confirmado (`execute_shutdown_sequence`), `announce_fallback_voice()`, `_run_onboarding_presentation()` y saludo `startup`: ejecutar `acquire_media_hold(...)`.
     - En `except`/`finally` si el turno se cancela o termina con error sin despechar respuesta final, asegurar `release_media_hold("turn_aborted")`.
- Precalentamiento ligero en `main()` en hilo daemon tras inicializar `MediaController`.

### 4. Frontend Modular Página 2 (`src/frontend/index.html`, `styles.css`, `app.js`)
- `index.html` (L111-125): Dentro de `.settings-slots-page[data-page="1"]` (justo debajo de `#btn-mic-lock-toggle`), agregar `#btn-media-lock-toggle` (`26 px`, icono SVG musical/audífonos/parlante minimalista, título `"Auto-pausa media"`, badge `#media-lock-badge` con texto inicial `Activo`). Geometría intacta (`2` filas en Página 2 de hasta `3` permitidas -> `0` cambios de altura en `#settings-module` / `#right-column`).
- `styles.css` (L755-849): Agrupar selectores de `.settings-mic-lock-btn` junto a `.settings-media-lock-btn` para compartir estilos `.is-disabled`, `.is-active` y hover carmesí/obsidiana sin duplicar CSS, añadiendo el acento ámbar/púrpura/carmesí para estado activo de pausa/atenuación `.is-holding`.
- `app.js` (cerca de L70-100, L275-335, L1340-1370): Estado `mediaLockEnabled`, `mediaLockActive`, `mediaLockMode`, `mediaLockApp`; helpers `renderMediaLockUI()`, `window.setMediaLockState(...)`, sincronización dentro de `syncSettingsPanelStateFromBackend()` y click listener de `#btn-media-lock-toggle` con anti-rebote (`180 ms`) llamando `window.pywebview.api.set_media_auto_pause_enabled(!next)`.

## Verificación Planificada
- Paso 1 obligatorio: `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs`.
- Prueba unitaria/funcional directa de `MediaController` contra GSMTC real (ej. Spotify/Edge en reproducción) y Core Audio `eRender` (`duck_volume=0.15`, fade-in `300 ms`, exclusión de `paused` previos y de procesos propios).
- Prueba integrada en runtime real (`src/backend/core.py`) verificando logs y máquina de estados completa (`LISTENING` -> `ack` -> `release en THINKING` -> `hold en SPEAKING final` -> `release`), más `espera_respuesta=true`, `Replay`, `Startup`, `Standby` y geometría visual PyWebView Página 2.
