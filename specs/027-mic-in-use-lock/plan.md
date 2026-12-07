# Plan Técnico — Spec 027 (`Mic-In-Use Lock`)

## Resumen Arquitectónico
Implementación nativa *Zero-Bloatware* (`0` dependencias nuevas, `0 MB` VRAM) para pausar automáticamente la escucha pasiva (`OpenWakeWord`) y liberar el stream de `PyAudio` cuando otra aplicación en Windows mantenga una sesión de captura de audio activa (`AudioSessionStateActive == 1`) según Windows Core Audio API (`IMMDeviceEnumerator -> IAudioSessionManager2 -> IAudioSessionControl2` mediante `ctypes` puro), respetando turnos activos, preservando el despertar manual (`--wake` / System Tray) y exponiendo un interruptor visual **`Auto-pausa micro`** (`26 px`) en `#settings-module` (`⚙`) con persistencia en `config.json`.

## Inventario de Archivos a Modificar (6 archivos — 1 subsistema acotado)
1. [config.blueprint.json](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/blueprints/config.blueprint.json)
2. [audio_engine.py](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/src/backend/audio_engine.py)
3. [core.py](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/src/backend/core.py)
4. [index.html](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/src/frontend/index.html)
5. [styles.css](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/src/frontend/styles.css)
6. [app.js](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/src/frontend/app.js)

*(Protegidos sin cambios: `src/backend/tray_manager.py` y `requirements.txt`.)*

---

## Diseño Detallado por Componente

### 1. Blueprint y Persistencia ([config.blueprint.json](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/blueprints/config.blueprint.json))
* Añadir dos claves raíz compatibles con `src/backend/bootstrap.py`:
  * `"mic_in_use_lock_enabled": true`
  * `"mic_in_use_lock_exclusions": []`

### 2. Detector Nativo y Control de Stream en [audio_engine.py](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/src/backend/audio_engine.py)
* **Funciones puras de detección (`ctypes` Core Audio, solo stdlib):**
  * `_extract_friendly_app_name(raw_name: str) -> str`: extrae nombre legible desde ruta ejecutable (`Discord`, `SoundRecorder`, `chrome`) o identificador de sesión.
  * `_get_process_image_path(pid: int) -> str`: consulta la ruta real del proceso vía `OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION)` + `QueryFullProcessImageNameW`.
  * `detect_external_mic_in_use(exclusions: Optional[List[str]] = None, self_pids: Optional[Set[int]] = None) -> Tuple[bool, str]`:
    * Inicializa COM de forma segura por hilo (`CoInitializeEx`, respetando `RPC_E_CHANGED_MODE`) y libera cada puntero COM con `IUnknown::Release()`.
    * Enumera todos los endpoints de captura activos (`EnumAudioEndpoints(eCapture=1, DEVICE_STATE_ACTIVE=1)`), activa `IAudioSessionManager2`, recorre `IAudioSessionEnumerator` e inspecciona `IAudioSessionControl2`.
    * Considera activa una sesión cuando `state == 1` (`AudioSessionStateActive`), `pid > 0`, `pid not in self_pids` y `IsSystemSoundsSession() != S_OK`.
    * Resuelve nombre amigable, filtra `exclusions` *case-insensitive* y maneja cualquier error COM/Win32 silenciosamente retornando `(False, "")`.
* **Estado y Monitor en `AudioEngine`:**
  * Nuevos parámetros en `__init__`: `mic_in_use_lock_enabled: bool = True`, `mic_in_use_lock_exclusions: Optional[List[str]] = None`, `on_mic_lock_change_callback=None`, `mic_poll_interval: float = 1.5`.
  * Atributos: `self.is_mic_in_use_locked = False`, `self.mic_lock_app_name = ""`, `self._external_mic_in_use = False`, `self._external_mic_app = ""`, `self._mic_lock_wakeup = threading.Event()`.
  * Hilo demonio `_mic_monitor_loop()` iniciado en `start()` y detenido en `stop()`:
    * Si `not self._mic_lock_enabled`: limpia `_external_mic_in_use` y espera en `self._mic_lock_wakeup.wait(timeout=1.0)` (`~0%` CPU).
    * Si está habilitado: ejecuta `detect_external_mic_in_use(...)` y espera `self._mic_lock_wakeup.wait(timeout=self._mic_poll_interval)`.
  * **Serialización PortAudio en `_listen_loop()` (0 riesgo `0xc0000005`):**
    * Extraer `_open_wakeword_stream() -> Tuple[pyaudio.PyAudio, Any]` y `_close_wakeword_stream(audio, stream) -> Tuple[None, None]`.
    * Helper `_should_pause_wakeword() -> bool`: `bool(self._mic_lock_enabled and self._external_mic_in_use and not self.is_processing_locked and not self._is_recording)`.
    * Al inicio de cada iteración de `while self._is_listening`:
      1. Si `self._trigger_mic_event.is_set()` → ejecutar despertar manual inmediato (`_execute_recording_cycle(stream, model)`), incluso si `stream is None` (pausado por candado).
      2. Si `self._should_pause_wakeword()`:
         * Si `stream is not None`: cerrar stream y terminar PyAudio (`audio, stream = self._close_wakeword_stream(audio, stream)`).
         * Si cambia de no-bloqueado a bloqueado (o cambia app): actualizar `self.is_mic_in_use_locked = True`, `self.mic_lock_app_name = self._external_mic_app` y notificar `on_mic_lock_change`.
         * Esperar en `self._trigger_mic_event.wait(timeout=0.2)` sin consumir CPU.
         * `continue`.
      3. Si NO debe pausar y `stream is None`:
         * Reabrir `audio, stream = self._open_wakeword_stream()`, reiniciar `model.reset()`.
         * Si estaba bloqueado, actualizar `self.is_mic_in_use_locked = False`, `self.mic_lock_app_name = ""` y notificar `on_mic_lock_change(False, "")`.
      4. Leer `stream.read(1280, exception_on_overflow=False)` y evaluar `model.predict(audio_data)` como hasta ahora.
    * En `_execute_recording_cycle(stream, model)`: proteger `if stream is not None:` antes de `stop_stream()` / `start_stream()` / `get_read_available()`.
  * Setters en caliente: `set_mic_in_use_lock_enabled(enabled: bool)` (despierta `_mic_lock_wakeup` y `_trigger_mic_event`? Mejor usar un evento separado `_mic_state_wakeup` o verificar en `< 0.2s` en el sleep del bucle pausado), `set_mic_in_use_lock_exclusions(exclusions: List[str])`, `get_mic_lock_state() -> Dict[str, Any]`.

### 3. Orquestación, API PyWebView y Geometría en [core.py](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/src/backend/core.py)
* **Geometría del panel modular (`0 px` delta inferior, cero recortes):**
  * Actualizar `DOCK_SETTINGS_PANEL_HEIGHT = 212` (`196 + 16` para la barra minimalista de paginación manteniendo máx. 3 filas por página), `DOCK_SETTINGS_EXTRA_HEIGHT = 224` (`242x563` / `514x563`). `get_dock_physical_geometry()` sigue anclando `bottom_anchor` y creciendo solo hacia arriba con clamping contra `rcWork.top`.
* **Estado y sanitización de configuración:**
  * Variables globales: `current_mic_lock_enabled: bool = True`, `current_mic_lock_exclusions: List[str] = []`, `is_mic_in_use_locked: bool = False`, `mic_lock_app_name: str = ""`, `_mic_lock_config_lock = threading.Lock()`.
  * En `main()` (cerca de líneas `3644–3675`): leer y sanitizar `mic_in_use_lock_enabled` (bool estricta, default `True`) y `mic_in_use_lock_exclusions` (`list[str]`, default `[]`), sincronizando con `update_config_atomic` si faltan o son inválidas.
* **Callbacks y Estado:**
  * `_format_engine_status_label(status, fallback_active=False, mic_locked=False, mic_app="")`: si `mic_locked` y `norm in ("STANDBY", "WAITING", "FALLBACK")`, retornar `f"Pausado · {mic_app}"` (truncado seguro) o `"Pausado (micrófono en uso)"`.
  * `on_mic_in_use_lock_changed(locked: bool, app_name: str)`:
    * Registra `[MicLock]` en `logging.info` / `print`.
    * Actualiza `is_mic_in_use_locked` y `mic_lock_app_name`.
    * Actualiza `tray_manager_instance.update_status("Pausado (micrófono en uso)" if locked else ("STANDBY" if is_standby else "LISTENING"))` (sin modificar `tray_manager.py`).
    * Sincroniza UI vía `dock_window.evaluate_js(...)` llamando `window.setMicInUseLockState(...)`.
* **Métodos en `Api`:**
  * Extender `get_settings_panel_state()` con `"mic_lock_enabled"`, `"mic_lock_active"`, `"mic_lock_app"`.
  * Añadir `set_mic_in_use_lock_enabled(self, enabled: Any) -> Dict[str, Any]`: sanitiza `bool`, persiste atómicamente en `config.json`, aplica en caliente sobre `audio_engine_instance`, actualiza UI/Tray si procede y retorna el snapshot actualizado.
* **En `on_dock_loaded()`:** inyectar estado inicial `window.setMicInUseLockState(...)` antes de despejar `_dock_loaded_event`.

### 4. Interruptor Visual Paginado en Panel `⚙` ([index.html](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/src/frontend/index.html), [styles.css](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/src/frontend/styles.css), [app.js](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/src/frontend/app.js))
* **HTML (`index.html`):** estructurar `#settings-future-slots` con un viewport de altura fija (`88 px`, máx. 3 filas por página) dividido en `.settings-slots-page` (`data-page="0"` con `Consola en vivo`, `Volumen de voz`, `Repetir audio`; `data-page="1"` con `#btn-mic-lock-toggle` `Auto-pausa micro` y `#mic-lock-badge`) más una barra inferior `#settings-pagination-bar` (`16 px`) con flecha atrás (`#btn-settings-prev-page`), contenedor de puntitos (`#settings-pagination-dots`) y flecha adelante (`#btn-settings-next-page`).
* **CSS (`styles.css`):**
  * Actualizar `#dock-container.settings-open #right-column` a `height: 531px; min-height: 531px; max-height: 531px;` (`307 + 12 + 212 = 531`) y `#settings-module` a `height: 212px; min-height: 212px; max-height: 212px;` (`padding: 8px 12px; gap: 5px;`), eliminando cualquier recorte de `#status-module`.
  * Estilizar `.settings-slots-viewport` (`88 px`), `.settings-slots-page` (animación sutil de entrada), `.settings-pagination-bar` (`16 px`), puntitos minimalistas (`.settings-page-dot.is-active`) y flechas condicionales (`.is-hidden` con `visibility: hidden; pointer-events: none;` para ocultar totalmente la flecha no disponible sin descentrar los puntitos).
  * Mantener las variantes `.settings-mic-lock-btn.is-paused`, `.is-disabled` y `.settings-status-dot.dot-mic-paused`.
* **JS (`app.js`):**
  * Gestión de paginación (`currentSettingsPage`, `setSettingsPage(index)`): actualiza páginas visibles, puntitos activos y oculta la flecha atrás en la primera página o la flecha adelante en la última página.
  * Soporte de rueda del ratón (`wheel` en `#settings-future-slots`): `e.deltaY < 0` (scroll ascendente) avanza de página (`+1`) y `e.deltaY > 0` (scroll descendente) retrocede (`-1`) con cooldown breve (`140 ms`) e ignorando eventos ya detenidos por `#voice-volume-slider`.
  * Mantener sincronización de `micLockEnabled`, `micLockActive`, `micLockApp` y clic en `#btn-mic-lock-toggle`.

---

## Plan de Verificación
1. `tools/qa_baseline.py --all --strict-tray --strict-reqs` (verifica compilación, higiene Git, `tray_manager.py` intacto, `requirements.txt` intacto, `0` procesos zombi y `0.0 MB` VRAM).
2. Pruebas unitarias en Python de `detect_external_mic_in_use()` con mocks de registro + verificación real del lector sobre `HKCU\...\ConsentStore\microphone` en Windows 11.
3. Prueba E2E real en PyWebView ejecutando `core.py` y abriendo una app externa con micrófono (Grabadora de voz de Windows / navegador) validando: pausa automática, respeto de turno activo, despertar manual (`--wake`), liberación automática, crecimiento hacia arriba del panel `⚙`, toggle en caliente y persistencia en `config.json`.
