# Tasks — Spec 018: Fast-Path Router Local Determinista (< 150 ms), Banco de Acuses en RAM y Candado de Wake Word

**Estado:** Completada y Certificada (100% PASS)  
**Especificación:** [specs/018-fast-path-local-router-and-ram-acks/spec.md](spec.md)  
**Plan Técnico:** [specs/018-fast-path-local-router-and-ram-acks/plan.md](plan.md)  

---

## Fase 1: Fast-Path Router Local Determinista (`src/backend/fast_path_router.py`)

- [x] **T1.1: Crear estructura base y normalización léxica en `fast_path_router.py`**
  - Implementar la clase de datos `FastPathResult(voz, texto_orbe, modulo_izquierdo, espera_respuesta)`.
  - Implementar `normalize_text(text: str) -> str` con Unicode NFKD, eliminación de acentos, minúsculas forzadas y limpieza de puntuación (< 0.1 ms de CPU).
  - Implementar guarda estricta de exclusión para el vocablo `"silencio"`, retornando de inmediato `None`.

- [x] **T1.2: Implementar indexador y caché en RAM de accesos directos del Menú Inicio**
  - Indexar accesos directos (`.lnk`, `.url`, ejecutables) desde `%APPDATA%\Microsoft\Windows\Start Menu\Programs` y `%ALLUSERSPROFILE%\Microsoft\Windows\Start Menu\Programs`.
  - Cachear el mapeo `{app_name_lower: target_path}` en RAM (< 150 KB) con expiración de 24 horas.
  - Implementar `launch_app(target_path: str) -> bool` desacoplado mediante `os.startfile(target_path)` (< 35 ms).

- [x] **T1.3: Implementar motor de resolución de apps en 3 capas**
  - Capa 1: Diccionario canónico de homófonos STT (`HOMOPHONES_DICT`) para Spotify, Discord, VS Code, Notepad, Chrome, PowerShell, Calculadora, Paint, Administrador de Tareas y Explorador.
  - Capa 2: Búsqueda difusa ligera con `difflib.SequenceMatcher` y umbral estricto $\ge 0.82$ sobre la caché de accesos directos.
  - Capa 3: Fallback transparente a Deep Brain (`return None`) si el ratio es $< 0.82$ o no hay coincidencia.
  - Generar contrato JSON: `voz: "Abriendo {app}."`, `texto_orbe: "Abriendo {app}"`.

- [x] **T1.4: Implementar conector directo TCP 5577 para domótica Magic Home (Zengge)**
  - Implementar función de socket binario directo a `192.168.x.2:5577` (Monitor) y `192.168.x.6:5577` (Cama) con timeout defensivo de 0.35s.
  - Implementar paquetes Zengge: Encendido (`0x71 0x23 0x0F 0xA3`), Apagado (`0x71 0x24 0x0F 0xA4`), Color RGB (`0x31 r g b 0x00 0xF0 0x0F checksum`) y Blanco Cálido (`0x31 0x00 0x00 0x00 w 0x0F 0x0F checksum`).
  - Mapear órdenes colectivas (*"apagar luces"*, *"encender luces"*) e individuales (*"apaga el monitor"*, *"enciende la cama"*).

- [x] **T1.5: Implementar recarga en caliente de escenas (`lighting_scenes.json`)**
  - Implementar verificación de timestamp `os.path.getmtime` sobre `src/akai_brain/lighting_scenes.json` (< 0.05 ms).
  - Recargar catálogo de escenas en caliente si el archivo cambia (< 2 ms).
  - Mapear comandos de activación de escenas base (`modo_normal`, `modo_akai`, `modo_calido`, `modo_2022`) y escenas dinámicas creadas por el usuario.
  - Generar contrato JSON: `voz: "{escena} activado."`, `texto_orbe: "{escena}"`.

- [x] **T1.6: Implementar resolvedores de consultas rápidas de contexto y sistema**
  - Hora actual: Formato en lenguaje natural en español con franja horaria (ej. *"Son las tres y cuarto de la tarde"*). Texto orbe: `HH:MM AM/PM`.
  - Fecha actual: Formato en lenguaje natural (ej. *"Hoy es domingo, quince de noviembre"*). Texto orbe: `Día, DD de mes`.
  - Clima de Panamá: Reutilización de `_fetch_panama_weather()` para temperatura y condición. Texto orbe: `XX°C • Condición`.
  - Telemetría Completa de PC (Ajuste Grill-Me): CPU (`psutil.cpu_percent`), RAM en GB y % (`psutil.virtual_memory`), GPU RTX 2060 (`nvidia-smi` no bloqueante con timeout 0.35s) y espacio libre en GB de discos fijos (C:, D: con `number_to_spanish_words` expandido a centenas hasta 999). Texto orbe: `CPU: X% • RAM: X.XGB • GPU: X% • C: XXGB • D: XXGB` ($\le 60$ caracteres).

---

## Fase 2: Banco Pre-Cacheado de Instant ACKs en RAM (`src/backend/cached_acks.py`)

- [x] **T2.1: Definir catálogo cerrado de 15 acuses en `cached_acks.py`**
  - Categoría 1 (General, 5 variantes): *"Comprendido, analizando tu petición."*, *"Entendido, déjame revisar eso."*, *"Enseguida, procesando la solicitud."*, *"De acuerdo, trabajando en ello."*, *"Listo, dame un instante para evaluarlo."*.
  - Categoría 2 (Búsqueda de archivos, 5 variantes): *"Buscando los archivos en el equipo."*, *"Rastreando documentos en el disco."*, *"Localizando los elementos solicitados."*, *"Explorando el sistema de archivos."*, *"Consultando las rutas del sistema."*.
  - Categoría 3 (Razonamiento avanzado, 5 variantes): *"Iniciando análisis profundo con razonamiento extendido."*, *"Elevando nivel analítico para procesar la instrucción."*, *"Razonando el problema a fondo, dame unos momentos."*, *"Activando modo de análisis exhaustivo."*, *"Estructurando cadena de razonamiento avanzado."*.

- [x] **T2.2: Implementar módulo de generación / empaquetado de audios Base64**
  - Crear carpeta `assets/cached_acks/`.
  - Implementar función de pre-síntesis utilizando `synthesize_speech_bytes` con la voz `fr-FR-VivienneMultilingualNeural` y cabecera forzada `xml:lang='es-ES'`.
  - Generar y verificar la existencia de los 15 archivos `.mp3` en disco.

- [x] **T2.3: Implementar precarga en memoria RAM y selector reactivo (< 20 ms)**
  - Cargar los 15 audios MP3 codificados en Base64 en memoria RAM al arrancar Akai (< 5 ms de carga, huella neta en RAM < 1.0 MB / ~600 KB).
  - Implementar `select_ack(texto: str, is_reasoning_high: bool) -> tuple[str, str]` que retorne aleatoriamente `(texto_acuse, b64_audio)` según la intención en < 0.1 ms.

---

## Fase 3: Audio Ducking / Cross-Fade Suave en Frontend (`visualizer.js` y `app.js`)

- [x] **T3.1: Refactorizar arquitectura Web Audio API en `visualizer.js`**
  - Crear canales de audio desacoplados: `ackAudio` con `ackGainNode` y `finalAudio` con `finalGainNode`.
  - Conectar ambos GainNodes hacia `this.analyser` y `this.audioCtx.destination`.
  - Mantener la reactividad 3D de la esfera para cualquiera de los dos canales de audio activos.

- [x] **T3.2: Implementar curva de desvanecimiento suave (Audio Ducking) de 120 ms**
  - Al recibir `playAkaiVoice` con `audioType === 'final'` mientras suena un acuse (`this.isAckPlaying === true`):
    - Aplicar `linearRampToValueAtTime(0.001, currentTime + 0.120)` sobre `ackGainNode`.
    - Programar timer de 120 ms: pausar y purgar `ackAudio`, resetear `isAckPlaying = false` y arrancar `finalAudio`.
  - Si no hay acuse en reproducción, reproducir `finalAudio` de inmediato sin retardo.

- [x] **T3.3: Blindar paradas de audio y barge-in en `visualizer.js` y `app.js`**
  - En `stopVoice()` o al invocar `window.stopAkaiVoice()`: pausar ambos elementos de audio (`ackAudio` y `finalAudio`), reiniciar sus tiempos a 0 y resetear los GainNodes a 1.0.
  - Asegurar que el orbe y título de estado no parpadeen durante los 120 ms de transición de ducking.

---

## Fase 4: Candado de Inmunidad de Wake Word (`audio_engine.py` y `core.py`)

- [x] **T4.1: Implementar bandera `is_processing_locked` en `AudioEngine`**
  - Añadir atributo booleano `self.is_processing_locked = False` en `src/backend/audio_engine.py`.
  - En `_listen_loop()`, ante predicción `score >= self.threshold`:
    - Si `self.is_processing_locked == True`: descartar la detección, reiniciar el modelo (`model.reset()`) y registrar advertencia silenciosa en consola/log sin llamar a `on_wake_word`.

- [x] **T4.2: Sincronizar ciclo de vida de `is_processing_locked` en `core.py`**
  - Activar `audio.is_processing_locked = True` inmediatamente al ingresar a `on_command_detected`.
  - Mantener activo durante todo el estado `THINKING`, ejecución de herramientas y espera de respuesta de `agy.exe`.
  - Liberar a `audio.is_processing_locked = False` al iniciar la reproducción de la locución final en `SPEAKING`, al concluir la interacción en `on_tts_finished`, o al pasar a `STANDBY` / cancelar con `✕`.

---

## Fase 5: Orquestación e Integración Central en `src/backend/core.py`

- [x] **T5.1: Interceptar comandos en `on_command_detected` con `FastPathRouter`**
  - Instanciar `FastPathRouter` durante el inicio en `main()`.
  - En `on_command_detected`, evaluar `router.evaluate_and_execute(texto)` inmediatamente tras verificar `is_standby_command`.
  - Si coincide una orden Fast-Path:
    - Generar síntesis local de voz de la respuesta en memoria.
    - Emitir contrato JSON a la UI en < 150 ms totales.
    - Omitir completamente la invocación de `InstantAckSpeaker` y `AntigravityDaemon` (`agy.exe`).

- [x] **T5.2: Conectar Banco de RAM ACKs para comandos de Deep Brain**
  - Si la orden no coincide con Fast-Path (retorna `None`):
    - Seleccionar acuse del banco de RAM mediante `cached_acks.select_ack(texto, is_reasoning_high)`.
    - Despachar audio Base64 hacia la UI en < 20 ms con `dock_window.evaluate_js(...)`.
    - Disparar en paralelo `daemon.send_instruction(texto, ...)` hacia Deep Brain.
    - Al llegar la respuesta final de Gemini, despacharla a la UI permitiendo que `visualizer.js` ejecute el ducking de 120 ms.

- [x] **T5.3: Tolerancia a fallos silenciosa y logging en `fast_path_router.py` y `core.py`**
  - Capturar excepciones de sockets TCP, clima o atajos no encontrados sin emitir modales ni errores del sistema operativo.
  - Registrar eventos anómalos en `logs/akai.log` y emitir locución breve natural de recuperación.

---

## Fase 6: Verificación E2E y Validación de Cero-Bloatware

- [x] **T6.1: Ejecutar verificación manual de los 20 Criterios de Aceptación (CA-01 a CA-20)**
  - Seguir exhaustivamente [specs/018-fast-path-local-router-and-ram-acks/testing-checklist.md](testing-checklist.md).
  - Validar los 4 dominios de Fast-Path (Apps, Luces, Escenas, Consultas rápidas).
  - Validar latencias de RAM ACKs (< 20 ms), Audio Ducking (120 ms) y Wake Word Lockout.

- [x] **T6.2: Auditoría de Rendimiento Zero-Bloatware**
  - Verificar **0.00% CPU en reposo** en Administrador de Tareas.
  - Verificar **0 MB de VRAM dedicada** en GPU NVIDIA GeForce RTX 2060.
  - Verificar que el incremento neto de RAM sea estrictamente **inferior a 2.5 MB** (~311 KB reales para los 15 audios).
  - Comprobar que no queden procesos huérfanos ni archivos temporales residuales.
