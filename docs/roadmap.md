# Akai OS Assistant - Roadmap y Planes Futuros

Este documento contiene la visión arquitectónica a mediano y largo plazo para llevar a Akai al nivel de integración nativa de un asistente avanzado (tipo Gemini en Android), adaptado al entorno de escritorio Windows. Conforme estas ideas se transformen en Specs y sean implementadas, se eliminarán de este documento para mantenerlo actualizado como un "backlog de ideas de alto nivel".

## 1. Futuros Hotfixes y Ajustes Técnicos Pendientes (Hotfix Backlog)

> **Propósito:** Esta sección actúa como el inventario oficial de hotfixes, micro-ajustes y calibraciones quirúrgicas pendientes. Cuando se consulte qué hotfixes restan por abordar, este es el punto de referencia único de consulta.

### 1.1. `[x]` HF-005: Cadena de Contingencia Vocal Resiliente (Vivienne -> Seraphina -> Catalina -> Dalia) (Completado)
* **Problema resuelto:** Caídas ocasionales de red en Microsoft Edge-TTS conmutaban hacia la voz peninsular española (`es-ES-ElviraNeural`), provocando que Akai hablara con acento de España en lugar de mantener la voz oficial o neutra. Además, los errores no se persistían en `logs/akai.log` por usar `print()`.
* **Solución implementada:** Se integró la jerarquía de 4 niveles acordada: `Vivienne` (Oficial) -> `Seraphina` (Respaldo 1: Multilingüe) -> `Catalina` (Respaldo 2: Chilena neutralizada) -> `Dalia` (Respaldo 3: Mexicana cálida), erradicando las voces peninsulares con 'c/z' e integrando logging estructurado (`logging.warning`) ante cualquier contingencia. Aislado en `hotfixes/HF-005-voice-contingency-cascade/hotfix.md`.

### 1.2. `[x]` HF-006: Filtrado Estricto de Intención para Comandos Verbales de Standby (Completado)
* **Problema resuelto:** Durante narraciones o consultas largas donde el usuario pronunciaba palabras o verbos comunes como *"salir"*, *"cerrar"*, *"cancelar"* o *"duerme"* dentro de un contexto casual (ej. *"...para poder salir de eso más rápido..."*), una búsqueda de subcadena ciega disparaba el apagado/colapso involuntario de Akai a Standby.
* **Solución implementada:** Se implementó `is_standby_command(texto)` en `src/backend/core.py` con una guarda de longitud máxima estricta (≤ 4 palabras) y coincidencia exacta contra un conjunto cerrado de comandos (`"descansa"`, `"modo de espera"`, `"hasta luego"`, `"cierra"`, etc.) o invocaciones directas (`"akai descansa"`). Todo discurso extenso queda blindado contra falsos positivos. Aislado en `hotfixes/HF-006-standby-intent-filtering/hotfix.md`.

### 1.3. `[x]` HF-007: Calibración de Posicionamiento Multi-Monitor, Márgenes Perimetrales y Snap Magnético en Modo Minimizado (Completado)

* **Diagnóstico Técnico & Causa Raíz:**
  1. **Reset al Monitor Principal:** Al minimizar a modo orbe/mini-widget (`88×88 px`), la función `get_mini_physical_geometry()` en `src/backend/core.py` valida la posición guardada en `session_mini_state["x"]` y `session_mini_state["y"]` utilizando `SPI_GETWORKAREA`. Dicha llamada Win32 retorna exclusivamente el área de trabajo del **monitor principal** (`left = 0, top = 0`). Cualquier coordenada correspondiente a un monitor secundario o superior (coordenadas fuera del rectángulo primario) es forzada por el clamping defensivo hacia adentro del monitor principal, haciendo que Akai olvide dónde lo dejó el usuario en su setup de 3 monitores.
  2. **Disparidad de Límites Perimetrales:** Durante el arrastre Win32 en `start_mini_drag()`, el límite se calcula usando las métricas globales del escritorio virtual (`SM_CXVIRTUALSCREEN` / `SM_CYVIRTUALSCREEN`) sin respetar los márgenes de seguridad individuales ni la barra de tareas de los monitores alternos, permitiendo que el widget choque contra el borde o se desborde visualmente.

* **Requisitos y Desglose de Implementación:**
  1. **Detección Geométrica Multi-Monitor Nativa (Win32 API):**
     * Sustituir la llamada ciega a `SPI_GETWORKAREA` por `MonitorFromPoint` o `EnumDisplayMonitors` junto con `GetMonitorInfoW` (`MONITORINFO.rcWork` y `rcMonitor`).
     * Determinar dinámicamente en cuál de los 3 monitores se encuentra el centro del widget tanto durante el arrastre interactivo como al restaurar la posición en `get_mini_physical_geometry()`.
  2. **Márgenes de Seguridad Uniformes en los 3 Monitores:**
     * Replicar el margen de seguridad perimetral (`padding` defensivo contra bordes y barras de tareas secundarias) para que el mini-visualizador nunca quede incrustado ni cortado en el borde físico de ninguna de las 3 pantallas.
  3. **Memoria Espacial Multi-Monitor Permanente en Sesión:**
     * Al desplegar el Dock Compacto y volver a presionar minimizar (`—`), restaurar con exactitud matemática las coordenadas `(x, y)` en el monitor específico donde el usuario lo ubicó, aplicando el clamping contra el `rcWork` de ese monitor.
  4. **Snap Magnético a las Esquinas (Magnetic Corner Snapping) con Histéresis:**
     * **Zona de Atracción:** Definir un umbral de proximidad magnética (ej. 35 a 50 px de distancia de las 4 esquinas del monitor activo: Superior Izquierda, Superior Derecha, Inferior Izquierda, Inferior Derecha, considerando los márgenes de seguridad).
     * **Adherencia Automática:** Cuando el usuario arrastre el orbe hacia una esquina y cruce el umbral, el widget debe "imantarse" suavemente a la posición de la esquina sin requerir precisión milimétrica manual.
     * **Histéresis para Micro-Ajustes:** Si el usuario hace clic en el tirador para arrastrarlo y sacarlo de la esquina, el imán se desacopla inmediatamente permitiendo micro-movimientos libres, y no vuelve a atrapar el widget hasta que el cursor se haya alejado suficientemente de la zona de atracción y regrese de nuevo intencionalmente.


### 1.4. [x] HF-008: Calibración Acústica de VAD para Captura Confiable de Comandos de Una Sola Palabra (Completado)
* **Problema resuelto:** Comandos breves de una sola palabra (ej. *"ciérrate"*, *"descansa"*, *"salir"*) eran descartados por el motor STT o se quedaban esperando 10 segundos en silencio hasta agotar el timeout, obligando al usuario a usar muletillas forzadas (*"ciérrete por favor"*) como bypass empírico.
* **Solución implementada:**
  1. Se eliminó el bloqueo de 500 ms de `adjust_for_ambient_noise` al inicio de cada locución, trasladando la calibración acústica a una única ejecución en segundo plano durante el arranque de Akai (`_calibrate_ambient`).
  2. Se redujo `phrase_threshold` de 0.3s a 0.1s en `speech_recognition`, permitiendo que vocablos breves (<300 ms) sean aceptados como frases legítimas en vez de ser descartados como ruido.
  3. Se acotó el umbral de energía (`min(350.0, max(220.0, measured * 1.35))`) y se preservó `pause_threshold = 2.0` y `dynamic_energy_threshold = False`, garantizando cero cuelgues por siseo de ventiladores y pausas reflexivas naturales en relatos extensos. Aislado en `hotfixes/HF-008-vad-single-word-capture/hotfix.md`.


### 1.5. [x] HF-009: Actualización General de Iconografía Oficial (akai-3-01.png) (Completado)
* **Problema resuelto:** Actualización del diseño de logotipo oficial de Akai en todo el sistema (Tools, Core, Windows Shell, tareas, bandeja y ventanas) utilizando el nuevo raster de alta resolución entregado en `assets/akai-3-01.png` (4893×4893 px RGBA).
* **Solución implementada:**
  1. Se actualizó `tools/setup_system_integration.py` para priorizar `assets/akai-3-01.png` como fuente primaria de generación.
  2. Se recompiló `assets/akai.ico` con las 6 capas multirresolución (256, 128, 64, 48, 32, 16 px) y se sincronizó `ssets/Akai-Logo.png.
  3. Se re-instalaron los accesos directos en el Menú Inicio y Startup de Windows, sincronizando el nuevo isotipo en System Tray, Alt+Tab y Task Manager.


### 1.6. `[x]` HF-013: Detección Automática de Idioma y Forzado de `xml:lang='es-ES'` en Síntesis Vocal Multilingüe (Completado)

* **Diagnóstico Técnico & Causa Raíz:**
  1. La voz oficial `fr-FR-VivienneMultilingualNeural` es un modelo con soporte multilingüe dinámico. Sin embargo, la función `edge_tts.communicate.mkssml` empaqueta por defecto todas las solicitudes con la cabecera `<speak ... xml:lang='en-US'>`.
  2. Al recibir frases cotidianas en español que inician con palabras o nombres con fonética ambigua (ej. *"Listo, Fabricio"* o términos técnicos), el sintetizador aplica temporalmente fonología inglesa antes de estabilizar el resto de la frase en español, produciendo un acento anglosajón antiestético.

* **Requisitos y Desglose de Implementación:**
  1. **Regla por Defecto 'Español Primero' en Backend (`src/backend/core.py` e `instant_ack.py`):**
     * Interceptar o configurar la generación SSML para inyectar `xml:lang='es-ES'` en el 100% de las síntesis por defecto.
  2. **Detección Dinámica de Idioma sin Romper el Contrato JSON:**
     * Antes de sintetizar (`synthesize_speech_bytes` y en el acuse acústico), analizar el texto saliente con una heurística ligera en Python (palabras clave / detector léxico rápido de la librería estándar, < 2 ms).
     * Si el texto está predominantemente en inglés (ej. diálogo con A.Z.Badger o traducción solicitada), conmuta automáticamente a `xml:lang='en-US'`.
     * De lo contrario, se preserva estrictamente `xml:lang='es-ES'`.
  3. **Preservación de Términos Técnicos:**
     * Si la frase está en español pero incluye términos en inglés (ej. *"hice un pull request en el repo"*), el motor mantiene la fonética base hispana sin distorsionar el saludo inicial. Aislado en `hotfixes/HF-013-multilingual-tts-lang-detection/hotfix.md`.


### 1.7. `[x]` HF-014: Eliminación de Seraphina de la Cascada de Contingencia Vocal (Vivienne -> Catalina -> Dalia) (Completado)
* **Problema resuelto:** Ante fallos ocasionales de Edge-TTS con `Vivienne`, el salto automático a `de-DE-SeraphinaMultilingualNeural` introducía un cambio fonético no deseado respecto a las voces hispanohablantes de contingencia.
* **Solución implementada:** Se retiró definitivamente `de-DE-SeraphinaMultilingualNeural` de `VOICE_CASCADE` en `src/backend/instant_ack.py`, promoviendo `Catalina` a Respaldo 1 y `Dalia` a Respaldo 2, se eliminó la excepción `en-US` exclusiva de Seraphina en `ensure_edge_tts_patched()`, y se sincronizaron los docstrings en `src/backend/instant_ack.py` y `src/backend/core.py`. Aislado en `hotfixes/HF-014-remove-seraphina-voice-cascade/hotfix.md`.


### 1.8. `[x]` HF-015: Actualización de Modelos del Cerebro de Akai — Base: Hydrogen High / Razonamiento Avanzado: Neon High (Completado — Spec 019)

* **Contexto y Motivación:**
  * Con el **Fast-Path Router Local (Spec 018)** interceptando comandos mecánicos (apertura de apps, iluminación Magic Home, hora/fecha, telemetría y saludo inicial) sin invocar al daemon de Antigravity, el consumo real de tokens en la nube se ha reducido drásticamente.
  * Esto permite elevar el nivel cognitivo del cerebro diario de Akai para obtener mayor precisión y calidad en las tareas que sí llegan al LLM, reservando un modelo superior exclusivamente para consultas puntuales de razonamiento profundo sin comprometer la cuota.

* **Cambio de Perfil de Modelos Objetivo:**
  * **Modelo Base (Operación Estándar / Modo `LOW`):** Migrar de `gemini-3.8-flash-low` (`effort="low"`) a **Hydrogen High** (`gemini-4-hydrogen-high`, `effort="high"`).
  * **Modelo de Razonamiento Avanzado (Modo `HIGH` / Deep Reasoning):** Migrar de `gemini-3.8-flash-high` (`effort="high"`) a **Neon High** (`gemini-4-neon-high`, `effort="high"`).

* **Alcance Técnico y Puntos a Intervenir (≤ 2 archivos, flujo `/hotfix`):**
  1. **Verificación de Identificadores Exactos en CLI:** Consultar `agy models` al iniciar la implementación para confirmar los IDs exactos de `--model` correspondientes a **Hydrogen High** (`gemini-4-hydrogen-high`) y **Neon High** (`gemini-4-neon-high`) y validar los flags `--effort`.
  2. **Centralización de Perfiles en `src/backend/antigravity_daemon.py`:**
     * Definir constantes explícitas para los perfiles base y avanzado (modelo + effort) y sustituir todas las referencias hardcodeadas de `gemini-3.8-flash-low` / `gemini-3.8-flash-high` en `__init__`, `_start_unlocked`, `switch_reasoning_mode` (incluyendo fallback ante timeout), `abort_in_flight` y el bloque `except asyncio.CancelledError` de `send_instruction`.
  3. **Corrección Crítica de Clasificación de Modo (`current_reasoning_mode`):**
     * Actualmente `_start_unlocked()` infiere `self.current_reasoning_mode = "HIGH" if effort.lower() == "high" else "LOW"`. Como ahora ambos perfiles usan `effort="high"`, derivar el modo desde `effort` habría roto la distinción entre `LOW` y `HIGH`. Se debe derivar el modo lógico (`LOW`/base vs `HIGH`/avanzado) explícitamente del perfil seleccionado y no del valor de `effort`.
  4. **Validación E2E:** Verificar arranque en frío con Hydrogen High, conmutación dinámica a Neon High con `--continue` al solicitar razonamiento profundo, retorno automático al perfil base al finalizar y cumplimiento estricto del contrato JSON de 4 campos.


### 1.9. `[x]` HF-016: Recuperación Mecánica Local ante Comandos Truncados en Fast-Path Router (Completado — Spec 019)

* **Problema / Síntoma:**
  * Cuando el audio del usuario o el transcriptor STT se corta antes de capturar el objeto o destino de un comando mecánico —resultando en frases truncadas como *"abre..."*, *"abre el..."*, *"pon el modo..."*, *"pon modo..."*, *"cambia la luz a..."*, *"enciende..."* o *"apaga..."*—, el **Fast-Path Router** no logra resolver la orden completa y delega la frase incompleta al LLM en la nube (`agy.exe`).
  * Esto provoca un viaje innecesario de varios segundos hasta Gemini solo para que el modelo pregunte qué aplicación o modo quería el usuario, rompiendo la sensación de respuesta instantánea.

* **Solución Propuesta (Resolución Local < 150 ms sin tocar la nube):**
  1. **Detección de Intención Mecánica Incompleta (`src/backend/fast_path_router.py`):**
     * Incorporar patrones regex para prefijos de intención mecánica sin argumento válido (ej. apertura de apps sin nombre de app, cambio de escena/modo sin nombre de escena, control de luces sin objetivo).
  2. **Re-pregunta Mecánica Inmediata (`espera_respuesta: true`):**
     * Emitir de forma local y síncrona una pregunta breve y cálida según la categoría truncada (ej. *"¿Qué aplicación quieres que abra, Fabricio?"*, *"¿Qué modo de luz deseas poner?"*, *"¿Qué luz quieres que encienda o apague?"*) dejando el micrófono abierto automáticamente para recibir la respuesta.
  3. **Estado Pendiente Efímero de Aclaración (`src/backend/core.py`):**
     * Guardar temporalmente la intención pendiente (`pending_fast_path_intent`, análogo al flujo de doble confirmación de apagado) durante el turno de respuesta.
     * Al recibir la respuesta corta del usuario (ej. *"Spotify"*, *"modo cine"*, *"la del monitor"*), combinarla localmente con la intención pendiente y ejecutar la acción vía Fast-Path en **< 150 ms**, sin pasar por Gemini. Si el usuario responde algo ajeno o cancela, limpiar el estado pendiente y enrutar normalmente.


### 1.10. `[x]` HF-030: Endurecimiento Anti-Falsos Positivos de Windows Defender en el Instalador (`Akai-Setup.exe`) (Completado)

* **Problema / Síntoma:** En computadoras limpias sin reputación previa del binario, Microsoft Defender Antivirus marca `Akai-Setup.exe` como amenaza heurística/ML y lo bloquea automáticamente, obligando al usuario a ir a *Seguridad de Windows → Protección contra virus y amenazas → Exclusiones* para poder ejecutarlo.
* **Causa Raíz Identificada:**
  1. Binario sin firma digital Authenticode ni reputación en la nube de Microsoft.
  2. `SolidCompression=yes` (`lzma2/normal`) en `installer/akai_setup.iss` empaquetando otros `.exe` y scripts `.ps1`, lo que produce un bloque de alta entropía típico de falsos positivos de ML (`Wacatac!ml` / `Sabsik`).
  3. Metadatos PE incompletos (faltan `VersionInfoCompany`, `VersionInfoProductName`, `VersionInfoCopyright`, `AppPublisherURL`).
  4. Invocación oculta de `powershell.exe -ExecutionPolicy Bypass` desde `%TEMP%` durante el provisionamiento.
* **Alcance Técnico (`<= 2` archivos, flujo `/hotfix`):**
  1. Ajustar `installer/akai_setup.iss`: cambiar `SolidCompression=no` (compresión no sólida inspeccionable por Defender) y completar toda la metadata PE oficial (`VersionInfoCompany`, `VersionInfoProductName`, `VersionInfoCopyright`, `AppPublisherURL`, `AppSupportURL`).
  2. Recompilar con `installer/build_installer.py`, validar detección real en equipo con Windows Defender activo / VirusTotal y documentar el envío oficial de cada release estable a **Microsoft Security Intelligence (`wdsi/filesubmission`)** (evaluando a mediano plazo firma OSS gratuita con **SignPath Foundation** para GitHub Releases).


---

## 2. `[x]` Fast-Path Router Local Determinista (< 150 ms) & Banco de Acuses en RAM (Completado - Spec 018)

> **Visión y Objetivo:** Sustituir la antigua propuesta de cargar modelos LLM locales pesados en VRAM (la cual violaba la directiva innegociable de *Zero-Bloatware* y 0 MB de VRAM dedicada en la RTX 2060) por un **enrutador híbrido de latencia ultrabaja** que resuelva órdenes mecánicas sin tocar la nube, junto a un banco de acuses acústicos cargados en memoria RAM.

### 2.1. Fast-Path Router Local Determinista (< 150 ms de Respuesta Total)
* **El Problema:** Comandos cotidianos y deterministas (ej. *"abre la calculadora"*, *"apaga la luz del monitor"*, *"qué hora es"*) realizan el viaje completo hacia el LLM en la nube (`agy.exe` con Gemini), dilatando la ejecución entre 2.5s y 4.0s para acciones que el sistema operativo puede resolver en milisegundos.
* **Arquitectura de Intercepción en `src/backend/fast_path_router.py`:**
  * Pre-filtro léxico síncrono mediante expresiones regulares y heurísticas compiladas (< 5 ms de CPU, 0 MB de VRAM).
  * **Catálogo de Ejecución Inmediata:**
    1. **Apertura de Aplicaciones Comunes:** Lanzamiento no bloqueante de programas conocidos (`Spotify`, `Calculadora`, `Discord`, `VS Code`, `Chrome`, `Bloc de notas`, `Terminal`) vía `launch_app.py` en **~30 ms**.
    2. **Domótica de Iluminación Local:** Conmutación directa de sockets TCP locales (puerto 5577) para encender/apagar tiras LED o cambiar de escena sin pasar por el subproceso MCP de Antigravity en **~60 ms**.
    3. **Métricas Rápidas del SO / Fecha y Hora:** Lectura inmediata por Windows API / `datetime.now()` (RAM, discos, batería) en **< 5 ms**.
  * **Emisión Inmediata de Contrato:** Generación síncrona del contrato de 4 campos JSON (`voz`, `texto_orbe`, `modulo_izquierdo`, `espera_respuesta: false`) resolviendo la interacción en **menos de 150 ms de latencia percibida**.

### 2.2. Banco Pre-Cacheado de Instant ACKs en RAM (< 20 ms) con Audio Ducking
* **El Problema:** El acuse acústico actual (*Track A*) consulta a la API de Groq y sintetiza en vivo con Edge-TTS, introduciendo una latencia de 800 ms a 1400 ms que se siente lenta antes de empezar a procesar tareas pesadas.
* **Implementación:**
  * Pre-sintetizar un banco cerrado de 15 archivos de audio con la voz oficial de Vivienne (`fr-FR-VivienneMultilingualNeural`), organizados por contexto (General, Búsqueda, Razonamiento Avanzado).
  * Cargar las muestras Base64 directamente en memoria RAM durante el arranque de Akai (~600 KB en total).
  * Disparar el acuse acústico a la UI en **< 20 ms** exclusivamente cuando la orden sea clasificada hacia tareas analíticas profundas o de ejecución de herramientas (*Deep Brain*).
  * **Audio Ducking / Cross-Fade Inteligente (120 ms):** En `src/frontend/visualizer.js`, si la respuesta final de Gemini llega mientras el acuse aún suena, el motor Web Audio atenúa suavemente el volumen del acuse y empalma la respuesta sin silencios artificiales ni colisiones.

---

## 3. `[x]` Auditoría de Higiene del Repositorio, Desacoplamiento de Estado Dinámico (.gitignore) y Sistema de Auto-Bootstrap por Blueprints (Completado — Spec 020)

> **Visión y Objetivo:** Erradicar definitivamente la contaminación del árbol de trabajo de Git (`git status`) provocada por archivos de estado operativo mutables (como `src/akai_brain/last_session_context.json`, historiales rotativos o memorias locales que cambian tras cada conversación con Akai), sin comprometer la portabilidad del proyecto. Implementado íntegramente bajo **Spec 020**: `.gitignore` reforzado + `git rm --cached` sin pérdida de datos + `.env.example`, carpeta `blueprints/` bajo manifiesto único (`BLUEPRINT_MANIFEST`) con `src/backend/bootstrap.py` (`5.25–10.07 ms` `< 20 ms`, migración no destructiva y recuperación `.corrupt.bak`), desacoplamiento total de identidad personal y dispositivos hacia `long_term_memory.json` y `lighting_devices.json` (`src/backend/user_profile.py`, Open-Meteo dinámico), y experiencia de primera ejecución con Presentación de Bienvenida local determinista (`build_onboarding_payload()` + `audioType='onboarding'` + regla Anti-Glitch). Aislado en `specs/020-repo-hygiene-blueprints-and-first-run/`.

### 3.1. Diagnóstico del Problema y Causa Raíz
1. **Contaminación Constante del Git Tree:**
   * Archivos de estado en tiempo de ejecución (como `src/akai_brain/last_session_context.json`) están versionados activamente en el repositorio. Cada vez que el desarrollador interactúa con Akai por voz, estos archivos mutan, dejando el árbol de Git permanentemente "sucio" (`modified: ...`), dificultando commits limpios y arriesgando el volcado involuntario de datos personales o contextos efímeros en commits de código fuente.
2. **El Riesgo del `.gitignore` Ciego (Pérdida de Portabilidad):**
   * Si se añade simplemente `last_session_context.json` o la memoria a `.gitignore` sin una arquitectura de respaldo, al clonar el repositorio en una máquina nueva o entorno virgen, Akai fallará al no encontrar el archivo o el esquema esperado.
   * Además, si en el futuro se evoluciona la estructura de la memoria o los campos requeridos por el LLM, las instalaciones existentes o nuevas carecerían de la plantilla base actualizada.

### 3.2. Pilares de Arquitectura Técnica (Recomendaciones Especializadas)

1. **Auditoría e Inventario Exhaustivo de Archivos (Frontera Estático vs. Dinámico):**
   * **Archivos Estáticos / Código Fuente (Estrictamente Versionados en Git):**
     * Código de backend (`src/backend/*.py`), frontend (`src/frontend/`), modelos acústicos (`models/*.onnx`), iconografía (`assets/`), especificaciones (`specs/`, `hotfixes/`) y directivas inmutables del cerebro (`src/akai_brain/AGENTS.md`, `skills/`).
   * **Archivos de Estado Dinámico / Runtime (Estrictamente Ignorados en `.gitignore`):**
     * Contexto rotativo de sesión (`src/akai_brain/last_session_context.json`).
     * Logs de telemetría y ejecución (`logs/*.log`, `*.log`).
     * Archivos temporales de audio o capturas de pantalla residuales.
     * Archivos de configuración local privada con tokens o rutas específicas de máquina (`config.json`, `.env`).
2. **Patrón Canónico de Blueprints / Plantillas Versionadas (`blueprints/` o `.blueprint.json`):**
   * Crear y versionar formalmente en Git las plantillas base de esquema:
     * `src/akai_brain/blueprints/last_session_context.blueprint.json`: Esquema JSON canónico con estructura limpia (`{"intercambios": []}`).
     * `src/akai_brain/blueprints/long_term_memory.blueprint.json`: Esquema canónico de memoria a largo plazo con categorías vacías estándar.
     * `config.blueprint.json`: Plantilla de configuración con parámetros predeterminados del sistema.
   * Estos blueprints actúan como el contrato formal de datos del proyecto: si la estructura de memoria cambia en una nueva versión, se actualiza el blueprint en el repositorio.
3. **Hook de Auto-Bootstrap y Migración Suave en Inicialización (`SingleInstanceManager` / `core.py`):**
   * Al arrancar Akai, se ejecuta una verificación ultrarrápida (< 1 ms) antes de cargar cualquier servicio:
     * **Creación Automática:** Si el archivo dinámico (`last_session_context.json`, `long_term_memory.json`, etc.) no existe en el disco, Akai lo crea automáticamente copiando el blueprint canónico respectivo. El proyecto funciona *out-of-the-box* tras un `git clone` limpio sin requerir setup manual.
     * **Migración No Destructiva de Esquema:** Si el archivo ya existe pero faltan nuevas claves requeridas introducidas en versiones recientes del blueprint, el hook inyecta únicamente los campos faltantes sin borrar ni sobrescribir los datos o recuerdos preexistentes del usuario.
4. **Purga Higiénica del Índice de Git (`git rm --cached`):**
   * Desvincular del seguimiento de Git (`git rm --cached`) los archivos que actualmente están trackeados pero pertenecen al dominio dinámico, asegurando que `.gitignore` los proteja de ahí en adelante sin eliminarlos del disco local de trabajo.

### 3.3. Criterios de Aceptación y Beneficios de Higiene
* **Git Tree 100% Inmaculado:** Charlar con Akai durante horas deja el árbol de Git (`git status`) totalmente limpio (`nothing to commit, working tree clean`).
* **Instalación Cero-Fricción en Nuevos Equipos:** Clonar el repositorio en cualquier otra máquina (`git clone`) e iniciar Akai levanta el entorno de inmediato, generando automáticamente sus archivos de memoria y sesión a partir de los blueprints.
* **Preservación Segura de Privacidad:** Las conversaciones reales, tokens locales y preferencias espaciales nunca se filtran accidentalmente al control de versiones público o compartido.

---

## 4. `[x]` Panel de Configuración Modular sobre el Visualizador (Botón de Engranaje `⚙` en el Dock Compacto) (Completado — Spec 021)

> **Visión y Objetivo:** Dotar al Dock Compacto de Akai de un centro extensible de ajustes y acciones rápidas integrado de forma 100% orgánica en su mosaico visual, **manteniendo intacto el icono del System Tray (`tray_manager.py`)** y su estética nativa de Windows Dark Mode. Implementado íntegramente bajo **Spec 021** (`specs/021-dock-modular-settings-panel/`): botón `#btn-settings-dock` (`28×28 px`), panel `#settings-module.smoked-glass` (`210×196 px`) expandiendo hacia arriba (`0 px` delta inferior, clamping multi-DPI), indicador vivo de estado/perfil (`Base · Hydrogen` / `Avanzado · Neon`), fila dual `Logs`/`Config` vía `explorer.exe`, 3 ranuras `Próximamente`, cierre automático en Modo Mini/Standby y prioridad `Escape` (`21/21 PASA`).

### 4.1. Dirección de Diseño e Integración Visual (Skill `frontend-design`)
* **Uso Obligatorio de la Skill `frontend-design`:** El diseño visual, la micro-tipografía, el espaciado, la iconografía SVG y las micro-interacciones de este panel y de los controles que alojará (consola en vivo, volumen, repetición de audio y ajustes futuros) se elaboraron apoyándose en la skill **`frontend-design`**, usando estrictamente **HTML semántico y CSS nativo** (cero librerías externas).
* **Coherencia con el Mosaico `.smoked-glass`:**
  * **Botón Disparador (`#btn-settings-dock`):** Icono de engranaje minimalista ubicado en la **esquina superior izquierda** de `#visualizer-module` (simétrico a `#btn-minimize-dock` `—` y `#btn-close-dock` `✕` de la esquina superior derecha; oculto automáticamente en Modo Mini `88×88 px`).
  * **Pieza Modular Superior (`#settings-module.smoked-glass`):** Ubicada dentro de `#right-column` inmediatamente **por encima** de `#visualizer-module`, ocupando exactamente el mismo ancho completo (`210 px`), con el mismo radio de bordes, cristal ahumado, acento carmesí `#D60B0B` y separación de grilla del Dock.

### 4.2. Pilares de Arquitectura Técnica
1. **Expansión Vertical Hacia Arriba sin Desplazamiento del Dock (`src/backend/core.py`):**
   * Al desplegar o contraer `#settings-module`, la ventana Win32/PyWebView del Dock ajustará dinámicamente su coordenada `y` y altura `height` **creciendo exclusivamente hacia arriba**, manteniendo anclados en píxeles exactos `#visualizer-module` y `#status-module` sobre el reloj de Windows (cero saltos visuales ni *layout shift*).
   * Respeto estricto de los límites `MONITORINFO.rcWork` y compatibilidad cuando `#preview-module` (columna izquierda) esté visible u oculto.
2. **Contenedor Extensible de Acciones Rápidas y Configuración (`src/frontend/index.html`, `styles.css`, `app.js`):**
   * Estructura modular por bloques/ranuras preparada para recibir futuras configuraciones sin rediseñar el contenedor (empezando con los controles de las **Secciones 5, 6, 7 y 8**).
   * Integración inmediata de acciones rápidas existentes vía `pywebview.api` (indicador de estado/perfil en vivo y accesos directos `Logs` / `Config`) preservando el System Tray sin cambios estéticos ni funcionales.
3. **Cero Impacto en Reposo (Zero-Bloatware):**
   * Cuando el panel está replegado o Akai está en `STANDBY`, el módulo consume **0% CPU y 0 MB VRAM** adicionales.

---

## 5. `[x]` Consola en Vivo *Smoked-Glass* (Modo Consola Reutilizando la Ventana Grande — Completado — Spec 022)

> **Visión y Objetivo:** Dotar a Akai de una **consola de diagnóstico en tiempo real** con estética *Smoked-Glass* activable desde el botón **Consola en vivo** del panel modular (`⚙`), permitiendo al usuario inspeccionar al instante qué está ejecutando o esperando Akai en segundo plano bajo `pythonw.exe` sin abrir consolas negras CMD. Implementada y certificada al 100% en **Spec 022** (`specs/022-live-smoked-glass-console/`, `21/21 PASA`).

### 5.1. Pilares de Arquitectura Técnica (`0 MB` RAM Extra — Zero-Bloatware)
1. **Búfer Circular en RAM (`src/backend/core.py`):**
   * Interceptación de `sys.stdout` (segura cuando es `None` bajo `pythonw.exe`), `sys.stderr` y `logging` hacia `LiveConsoleBuffer` (`deque(maxlen=400)`, ~150 KB, `< 256 KB`) con deduplicación, guardia anti-recursión y coalescing batch de 50 ms activo únicamente con la consola abierta (**0% CPU y 0 FPS adicionales** al estar cerrada).
2. **Reutilización de `expanded_window` en Modo Consola (`src/frontend/expanded.html`, `expanded.css`, `expanded.js`):**
   * `expanded_window` alterna limpiamente entre **Contenido** y **Consola** (`0` procesos WebView2 adicionales), heredando arrastre Win32 (`• • •`), 8 bordes de redimensionamiento, memoria espacial y `.dock-deep-focus`, con diferenciación `INFO`/`WARN`/`ERROR` (`textContent` anti-XSS), auto-scroll inteligente (`↓ Ir al final`), filtro `Todos`/`Avisos`, copiado Win32 `CF_UNICODETEXT` (`"Copiado"` 1.5s), reinicio en 2 clics (`"¿Confirmar?"` 3s) y cierre exclusivo de la consola con `Escape`.

---

## 6. `[x]` Visor de Uso de Tokens en Consola ("Tokens") y Fail-Safe de Cuota en Akai (Completado — Spec 023)

> **Visión y Objetivo:** Evitar que el usuario se quede sin cuota de Antigravity sin previo aviso —tanto durante sesiones de desarrollo como en el uso diario de **Akai (`Hydrogen High`)**— integrando una tercera pestaña **`Tokens`** dentro de la Consola en Vivo (`Todos` | `Avisos` | `Tokens`) con gráficas nativas actualizadas en tiempo real de las ventanas de **5 horas** y **1 semana**, junto con un **Fail-Safe conversacional** en Akai ante errores `429` / `RESOURCE_EXHAUSTED` que informe exactamente hasta qué hora y qué día podrá volver a utilizarla.

### 6.1. Consulta Oficial en Tiempo Real sin Consumo (`agy -p "/usage" --output-format json`)
* **Fuente Oficial Documentada (`0` Tokens Consumidos):** En lugar de estimaciones aproximadas, un módulo ligero en backend (`src/backend/quota_monitor.py` o helper en `core.py`) invoca de forma asíncrona el comando oficial `agy.exe -p "/usage" --output-format json --print-timeout 15s` con `creationflags=0x08000000` (`CREATE_NO_WINDOW`) y timeout defensivo (`15s`).
* **Cero Impacto en Reposo (*Zero-Bloatware*):** La consulta solo se ejecuta bajo demanda al abrir/refrescar la pestaña `Tokens`, tras concluir un turno de Akai únicamente si dicha pestaña está visible en pantalla, o ante un evento de error de cuota (`0%` CPU y `0` subprocesos en reposo o con la pestaña cerrada).
* **Extracción y Formato Local de Horarios:** Parsea del grupo **`Gemini Models`** los dos cubos oficiales (`gemini-5h` para la ventana de **5 horas** y `gemini-weekly` para la ventana de **1 semana**), calculando `% restante`, `% usado` (`1 - remaining_fraction`), tiempo restante legible en español y conversión exacta de `reset_time` (ISO UTC) a **hora y día local** de Windows (ej. *"hoy a las 10:00 PM"* o *"martes 8 de diciembre a las 5:00 PM"*).

### 6.2. Tercera Pestaña `"Tokens"` en Consola en Vivo (`expanded.html`, `expanded.css`, `expanded.js`)
* **Ubicación en `#console-toolbar`:** Añadir el tercer botón **`Tokens`** dentro del grupo segmentado de filtros junto a **`Todos`** y **`Avisos`** (`Todos` | `Avisos` | `Tokens`).
* **Gráficas Nativas en Vivo (*Smoked-Glass* — Skill `frontend-design`):**
  * Renderizadas íntegramente con **SVG/HTML/CSS nativo** (cero librerías externas de gráficas), mostrando medidores circulares/barras actualizadas al instante para la **ventana de 5 horas** y la **ventana de 1 semana** de `Gemini Models` (`Hydrogen High` / `Neon High`), con cuenta regresiva, fecha/hora exacta de renovación, porcentaje usado/restante y botón de refresco manual (`↻`).
  * **Paleta Oficial de Umbrales de Akai (Aprobada por el Usuario):**
    * **Buena disponibilidad (`>= 30%` en 5h y `>= 20%` semanal):** **Blanco / Platino** (`#FFFFFF` / `#E5E4E2`).
    * **Cantidad mediana / precaución (`15%–29%` en 5h o `10%–19%` semanal):** **Rojo aclarado rosado** (`#FF7A8A`, tono rosado carmesí coherente con el setup, nunca naranja).
    * **Cuota crítica (`< 15%` en 5h o `< 10%` semanal):** **Rojo oscuro** (`#D60B0B` / `#9E0808`).

### 6.3. Fail-Safe de Cuota Agotada (`429` / `RESOURCE_EXHAUSTED`) en Akai (`antigravity_daemon.py` + `core.py`)
* **Intercepción Específica en `AntigravityDaemon`:** Detectar errores `RESOURCE_EXHAUSTED`, `code 429`, `Individual quota reached` o `Resets in XhYmZs` en `stdout`/`stderr` de `agy.exe`, evitando caer en el mensaje genérico de *"tuve una pequeña interrupción en mi núcleo"*.
* **Mensaje Compuesto con Hora y Día Exactos:** Al dispararse el fail-safe, Akai consulta `/usage` (o parsea `Resets in XhYmZs` como respaldo inmediato), identifica si el límite alcanzado corresponde a la ventana de 5 horas o a la ventana semanal, y emite una respuesta clara y compuesta (**voz con Vivienne** + `texto_orbe` + tarjeta informativa en `modulo_izquierdo`) indicando que se quedó sin cuota de uso y **exactamente hasta qué hora y qué día** podrá volver a utilizarla en la nube.
* **Caché de Cooldown y Supervivencia Local (`< 150 ms`):** Guardar `quota_blocked_until` en memoria para responder instantáneamente durante el cooldown sin reintentar llamadas fallidas a `agy.exe` (y limpiar el bloqueo automáticamente si `/usage` confirma renovación), manteniendo **100% operativo el Fast-Path Router local** (apertura de apps, iluminación Magic Home, fecha/hora y telemetría).

---

## 7. `[x]` Control Independiente de Volumen de Voz de Akai (Slider Integrado en el Panel del Engranaje — Completado — Spec 024)

> **Visión y Objetivo:** Permitir al usuario nivelar de forma independiente el volumen de la voz de Akai (`0%` a `100%` + silenciado rápido) directamente desde el panel modular superior del engranaje (**Sección 4**), sin alterar el volumen maestro de Windows ni el audio de otras aplicaciones (juegos, música, Discord). Implementado y certificado al 100% en **Spec 024** (`specs/024-independent-voice-volume/`, `15/15 PASA`).

### 7.1. Diagnóstico Actual
* En `src/frontend/visualizer.js`, los nodos `ackGainNode` (Track A: acuses en RAM) y `finalGainNode` (Track B: locuciones de Fast-Path, saludo de inicio y respuestas de Gemini) operan con ganancia fija en `1.0` conectados directamente a `audioCtx.destination`, sin nivelador maestro ni persistencia de preferencia entre sesiones.

### 7.2. Pilares de Arquitectura Técnica
1. **Slider Estilizado en `#settings-module` (Skill `frontend-design`):**
   * Control `<input type="range" min="0" max="100">` estilizado en CSS nativo con pista traslúcida, relleno dinámico carmesí `#D60B0B`, lectura de porcentaje en vivo e ícono interactivo de altavoz (clic para alternar *Mute / Unmute* recordando el último nivel activo).
   * Integración opcional de un micro-acuse o feedback acústico breve al soltar el slider para validar el volumen elegido al instante.
2. **Nodo de Ganancia Maestra Pre-Fader en Web Audio API (`src/frontend/visualizer.js`):**
   * Interponer un **`masterVoiceGainNode`** justo antes de `audioCtx.destination`, recibiendo tanto `ackGainNode` como `finalGainNode`:
     * **Compatibilidad Total con Audio Ducking (120 ms):** `ackGainNode` sigue ejecutando el desvanecimiento cruzado independiente sin interferir con el volumen configurado.
     * **Curva Perceptual Suave Anti-Clic:** Mapear el slider lineal (`0.0 – 1.0`) a una curva cuadrática natural (`gain = v²`) con rampa suave (`setTargetAtTime` ~15 ms) para evitar chasquidos incluso al moverlo mientras Akai está hablando.
     * **Orbe 3D Pre-Fader:** Mantener `this.analyser` conectado **antes** del `masterVoiceGainNode` para que el orbe 3D y el mini-widget sigan reaccionando orgánicamente a la voz aunque el volumen de salida esté bajo (ej. 15% – 20%).
3. **Sincronización IPC y Persistencia en `config.json` (`src/backend/core.py`):**
   * Actualización en vivo en **< 5 ms** al arrastrar el slider (`input`), y guardado persistente con *debounce* de `"voice_volume"` (`0.0` – `1.0`, por defecto `1.0`) en `config.json` al soltar (`change`), compatible con `config.blueprint.json` (Sección 3) y restaurado automáticamente al arrancar Akai.
   * *(Extensión futura opcional vía Fast-Path):* Comandos de voz como *"Akai, baja tu volumen al 40%"* sincronizados bidireccionalmente con el mismo slider.

---

## 8. `[x]` Repetición Instantánea del Último Audio de Akai (Botón *Replay* con Caché Volátil de Última Locución) — ✅ *Spec 025 Implementada y Certificada (`15/15 PASA`)*

> **Visión y Objetivo:** Incorporar dentro del panel modular del engranaje (**Sección 4**) un botón estilizado para **re-escuchar al instante la última locución hablada por Akai**, ideal cuando el usuario se ausentó unos segundos o no alcanzó a escuchar lo que dijo, evitando tener que invocar de nuevo la Wake Word o pedirle a Gemini que repita el mensaje.

### 8.1. Política de Retención de Ranura Única (*Single-Slot Overwrite* — Zero-Bloatware)
* **Un Único Audio Vigente (Cero Acumulación):** En lugar de descartar el buffer de audio inmediatamente al terminar la locución, el sistema conserva **exclusivamente el último audio hablado** en una única ranura sobrescribible en memoria RAM (`last_spoken_audio`, Base64/bytes, ~40 KB – 250 KB típicos, sin crear carpetas de historial ni basura en disco).
* **Reemplazo Automático en Caliente:** Cada vez que Akai genera una nueva locución sustantiva, el nuevo audio **reemplaza automáticamente** al anterior, liberando la referencia vieja de inmediato para que los audios pasados nunca se acumulen.
* **Filtro de Locuciones Sustantivas vs. Acuses Transitorios:**
  * Solo las respuestas reales (respuesta final de Gemini, respuesta de Fast-Path Router y saludo de inicio) sobrescriben la ranura de *Replay*.
  * Los acuses transitorios de espera en RAM (*Track A*, ej. *"Déjame revisar eso..."*) **no** sobrescriben el último audio útil, garantizando que pulsar *Replay* siempre repita lo que Akai realmente respondió.

### 8.2. Pilares de Arquitectura Técnica
1. **Botón de Repetición Estilizado en `#settings-module` (Skill `frontend-design`):**
   * Botón táctil limpio con icono de repetición (`↺`) y etiqueta clara (*Repetir último audio*) en el panel superior del engranaje.
   * **Estados Visuales Claros:**
     * *Deshabilitado / tenue* si Akai aún no ha pronunciado ninguna locución en la sesión.
     * *Activo / Reproduciendo* (con opción de detener si se vuelve a pulsar durante la repetición).
2. **Reproducción Local Instantánea (< 20 ms, 0 Tokens, 0 Red):**
   * Al pulsar el botón, `app.js` / `visualizer.js` reproduce directamente el audio retenido a través del pipeline Web Audio (`finalGainNode -> masterVoiceGainNode -> destination`) sin llamar a Gemini ni volver a sintetizar con Edge-TTS.
   * **Integración Completa:** La repetición respeta automáticamente el nivel del **slider de volumen (Sección 7)**, anima en vivo el **orbe 3D** (`SPEAKING`), mantiene el candado de Wake Word activo durante la locución para evitar auto-disparos y no reactiva el micrófono al finalizar (`espera_respuesta` no forzada en replay).

---

## 9. `[x]` Dictado Continuo Encadenado por Lotes (Sin Límite de 45s) para Peticiones Extensas y Razonamiento Avanzado (`/sdd-lite`) — ✅ *Spec 026 Implementada y Certificada (`12/12 PASA`)*

> **Visión y Objetivo:** Permitir al usuario dictar peticiones muy largas, complejas y matizadas por voz —especialmente pensadas para alimentar cadenas de pensamiento profundas en **Razonamiento Avanzado (`Neon High`)**— superando la ventana rígida actual de `45 segundos` por grabación (`phrase_time_limit=45` en `AudioEngine._record_and_transcribe()`). En lugar de estirar una sola grabación monolítica (donde Google Web Speech API falla o pierde precisión cerca de los 60s), Akai detectará cuando el corte se produjo por tope de tiempo y no por silencio, transcribirá y resguardará en caché temporal el bloque capturado, y reabrirá automáticamente el micrófono en bucle continuo indefinido (5, 10 o más segmentos seguidos) hasta que el usuario finalice naturalmente con una pausa de silencio de **4 segundos (`pause_threshold = 4.0s`)**.

### 9.1. Diagnóstico del Límite Actual y Viabilidad de Contexto en Gemini
* **Por qué existe el tope de 45 segundos:** En `src/backend/audio_engine.py`, `r.listen(source, timeout=10, phrase_time_limit=45)` acota cada captura porque `r.recognize_google(audio, language="es-ES")` degrada su precisión o rechaza clips únicos próximos o superiores a 1 minuto.
* **Impacto Real de la Longitud de Texto en Gemini (`Hydrogen High` / `Neon High`):** Incluso dictando **5 a 10 bloques continuos de 45 segundos** (~3.7 a 7.5 minutos de habla ininterrumpida), la transcripción consolidada ronda entre **600 y 1,200 palabras (~900 a 2,000 tokens)**, lo cual representa menos del **0.2% de la ventana de contexto** de Gemini. Lejos de ser un problema, entregar el contexto completo en un único turno consolidado maximiza la calidad analítica del modo **Razonamiento Avanzado (`Neon High`)** para temas delicados o complejos.
* **Puente Pragmático antes de Gemini Live (Sección 20):** Resuelve el dictado extenso de forma determinista y *Zero-Bloatware* (0 dependencias nuevas, 0 MB VRAM) sobre el pipeline *Half-Duplex* actual.

### 9.2. Flujo Conversacional Encadenado y Frases Definidas para Akai (Pre-Cacheadas en RAM `< 20 ms`)
Para evitar latencias de síntesis Edge-TTS entre segmentos, los avisos vocales de transición se pre-sintetizarán con la voz oficial de **Vivienne (`fr-FR-VivienneMultilingualNeural`, `xml:lang='es-ES'`)** y vivirán en memoria RAM dentro de `src/backend/cached_acks.py` (`< 20 ms`):

1. **Diferenciación de Corte por Límite vs. Corte por Silencio (`src/backend/audio_engine.py`):**
   * Al concluir `r.listen(source, timeout=10, phrase_time_limit=45)`, calcular la duración efectiva capturada del buffer PCM (`len(audio.frame_data) / (audio.sample_rate * audio.sample_width)`) junto con el tiempo monotónico de captura:
     * **Corte por Silencio Natural (`pause_threshold = 4.0s`):** Duración inferior al tope límite con cierre por silencio → se considera el **segmento final**.
     * **Corte por Tope de Ventana (`duration >= phrase_time_limit - 0.5s`):** El usuario seguía hablando al agotarse los 45s → se activa el **ciclo de dictado encadenado**.
2. **Aviso Vocal Inmediato de Pausa para Procesar (`< 20 ms` desde RAM):**
   * En cuanto salta el límite de 45s, Akai avisa al usuario al instante para que haga una pausa breve mientras procesa el bloque:
     * **Frase principal recomendada:** *"Un segundo, proceso esta parte para que sigas."*
     * **Variantes rotativas breves (opcionales en banco RAM):** *"Dame un momento, guardo esto y continuamos."* / *"Pausa un instante, proceso este bloque y seguimos."*
   * En el Dock Compacto (`texto_orbe`), se muestra el progreso en vivo (ej. *"Procesando parte 1..."*) manteniendo `is_processing_locked = True` para inmunidad de Wake Word.
3. **Transcripción y Caché Volátil Multi-Segmento en RAM (*Zero-Clutter*):**
   * Se transcribe el bloque de 45s mediante `r.recognize_google(audio, language="es-ES")` y el texto se anexa a un búfer temporal en memoria (`dictation_segments: list[str]`).
   * Los bytes crudos de `AudioData` se liberan inmediatamente tras cada transcripción (cero archivos residuales en disco y huella mínima de RAM).
4. **Aviso de Reanudación y Reapertura Automática del Micrófono:**
   * Apenas queda guardado el texto del segmento en el búfer temporal, Akai reproduce un aviso ultracorto pre-cacheado en RAM (`< 20 ms`):
     * **Frase principal recomendada:** *"Listo, continúa."*
     * **Variantes rotativas breves (opcionales en banco RAM):** *"Listo, sigue."* / *"Te escucho, continúa."*
   * Al terminar la reproducción del aviso (garantizando que el micro no capture la propia voz de Akai), `AudioEngine` reabre la captura **dentro del mismo hilo secuencial de audio** (respetando la exclusión mutua de PortAudio/Win32 sin riesgo de `0xc0000005`) y actualiza `texto_orbe` (ej. *"Escuchando (parte 2)..."*).
5. **Bucle Indefinido y Despacho Consolidado al Cerebro:**
   * Los pasos 1 a 4 se repiten indefinidamente (5, 10 o más bloques seguidos) hasta que un segmento finalice por **silencio natural de 4 segundos**.
   * Al cerrar el último bloque, Akai concatena todos los fragmentos acumulados (`" ".join(dictation_segments)`), limpia el búfer temporal en RAM y despacha la instrucción completa a `on_command(texto_completo)` como un único mensaje cohesivo hacia `core.py` / `AntigravityDaemon`.

### 9.3. Salvaguardas de Robustez e Integración con el Sistema
1. **Cero Pérdida ante Silencio en Bloque de Continuación (`WaitTimeoutError`):**
   * Si tras el aviso *"Listo, continúa."* el usuario decide que ya terminó de explicar su idea y guarda silencio hasta vencer el timeout de escucha (`10s`) —o pronuncia una frase breve de cierre como *"eso es todo"* / *"listo, envíalo"*—, Akai **no descarta** los segmentos previos: consolida y envía automáticamente todo el texto acumulado hasta ese punto.
2. **Resiliencia ante Error de STT en un Segmento Intermedio:**
   * Si `recognize_google` arroja `UnknownValueError` o falla momentáneamente la red en el segmento *N* cuando ya existen *N-1* bloques guardados, el búfer acumulado **se conserva intacto**; Akai avisa brevemente para que el usuario repita ese fragmento o guarde silencio para enviar lo ya acumulado.
3. **Cancelación Inmediata y Purga de Caché (`✕` / `Escape` / `abort_recording()`):**
   * Cualquier cancelación manual durante el dictado encadenado purga de inmediato `dictation_segments` en RAM y devuelve a Akai a `STANDBY` sin enviar fragmentos parciales a Gemini.
4. **Coexistencia Limpia con Módulos del Roadmap:**
   * **Ranura de *Replay* (Sección 8):** Los avisos transitorios de pausa y continuación se clasifican como acuses (*Track A*), de modo que **nunca sobrescriben** el último audio sustantivo guardado para el botón *Replay*.
   * **Blindaje de Comandos de Standby (HF-006):** Al consolidarse múltiples segmentos (`> 4 palabras`), el filtro estricto `is_standby_command` garantiza cero falsos positivos de apagado aunque el discurso mencione palabras como *"salir"* o *"cerrar"*.
   * **Telemetría y Alcance Técnico (`/sdd-lite`, 3–4 archivos):** Registro ligero en `logs/akai.log` (cantidad de segmentos y longitud final en caracteres) y tope opcional configurable en `config.json`. Archivos previstos: `src/backend/audio_engine.py`, `src/backend/cached_acks.py`, `src/backend/core.py` y ajustes menores de estado en `src/frontend/app.js`.

---

## 10. Revisión Estética Integral (*Spec 029* `[x]`) & Motor Markdown/LaTeX Dinámico (*Spec 030* `[x]`)

> **Estado Actual:** La auditoría estética integral, migración a **Flat Matte Dark Surface Elevation**, rediseño de **Deep Focus (`Neon High`)**, Orbe 3D rojo puro, `#status-module` de 3 líneas (`102 px`) y animaciones GPU cero-parpadeo fueron certificados en **Spec 029** (`21/21 PASA`), y el **Motor de Renderizado Enriquecido de Markdown Dinámico y LaTeX Offline (`KaTeX`)** de la **Sección 10.1** quedó implementado y certificado al 100% en la **Spec 030** (`specs/030-rich-markdown-and-offline-katex/`, **`16/16 PASA`**).

### 10.1. `[x]` Motor de Renderizado Enriquecido de Markdown Dinámico & LaTeX Offline — Completado (*Spec 030*, `16/16 PASA`) (Módulo Izquierdo y Ventana Expandida)
* **Diagnóstico del Parser Actual:** Actualmente, el renderizador en `src/backend/core.py` (`parse_markdown_to_html`) opera con un motor regex ligero sin soporte para tablas, bloques dinámicos enriquecidos ni fórmulas algebraicas. Si el LLM emite tablas (`| col | col |`), las filas colapsan en párrafos corridos; si emite bloques enriquecidos o notación LaTeX (`$...$`), se muestran planos o como código crudo.
* **Pilares de Arquitectura y Diseño Visual (`frontend-design`):**
  1. **Parser Nativo de Tablas GFM en Backend (`src/backend/core.py`):**
     * Extensión de `parse_markdown_to_html` con un reconocedor robusto de bloques tabulares GitHub Flavored Markdown (`|`).
     * Generación estructurada de elementos semánticos `<table>`, `<thead>`, `<tbody>`, `<tr>`, `<th>` y `<td>` con clases *Flat Matte Dark* (`.akai-table`) y contenedores con scroll horizontal elástico suave si superan los `514 px` del Dock.
  2. **Librería KaTeX 100% Local y Offline en Frontend (`src/frontend/libs/katex/`):**
     * Incrustación de los archivos estáticos de KaTeX (`katex.min.js`, `katex.min.css` y fuentes vectoriales WOFF2) manteniendo estricta la política *Zero-Bloatware* (cero peticiones a CDNs ni dependencias en la nube).
     * Invocación automática en `src/frontend/app.js` (`renderMathInElement`) al inyectar contenido en `#preview-content` y en `expanded_window`, renderizando fórmulas en línea (`$...$`) y bloques algebraicos (`$$...$$`).
  3. **Bloques Dinámicos, Componentes Visuales y Bloques de Código con Copiado Rápido (Estilo Gemini Web — Idea #7):**
     * Optimización del motor para soportar y renderizar con acabados *Flat Matte Dark* elegantes y legibles más elementos dinámicos en el módulo izquierdo desplegado y en ventana grande: **callouts/alertas** (`> [!NOTE]`, `[!TIP]`, `[!WARNING]`, `[!IMPORTANT]`), **bloques de código interactivos estilo Gemini Web**, **tarjetas/badges estructurados**, **citas estilizadas**, **separadores refinados**, **listas anidadas y checklists interactivos/visuales**.
     * **Bloques de Código Interactivos (Paridad `#preview-content` y `expanded_window`):** Cada bloque de código renderizado dejará de ser una separación puramente visual para incluir una cabecera con el nombre del lenguaje detectado y un **botón funcional de copiado rápido** con feedback temporal (`"Copiado"`), conectado a un puente seguro hacia el portapapeles (`navigator.clipboard` con respaldo Win32 `CF_UNICODETEXT` vía `pywebview.api`, reutilizando el patrón validado de la consola en `expanded_window`).
     * Armonización de superficies mate neutras, bordes *hairline*, acentos carmesí puros (`#D60B0B` / `#E11D2E`), jerarquía tipográfica y márgenes para que cada bloque dinámico se sienta nativo de la UI de Akai.
  4. **Actualización de Directivas en `src/akai_brain/AGENTS.md`:**
     * Una vez implementado este soporte, se levantará la restricción temporal de tablas y LaTeX en las instrucciones del cerebro de Akai, guiándolo sobre cuándo aprovechar tablas GFM, fórmulas KaTeX y bloques dinámicos enriquecidos en `modulo_izquierdo`.

### 10.2. `[x]` Dock Compacto, Previsualizador, Ventana Expandida, Mini-Widget, Orbe Rojo Puro y Animaciones GPU Cero-Parpadeo (Completado — Spec 029, `21/21 PASA`)
* **Sistema *Flat Matte Dark Surface Elevation* & Regla del Rojo Puro:** Superficies mate neutras (`88%` estándar, `94%` obsidiana en Deep Focus) con bordes *hairline* neutros y reflejo superior sutil; reposo monocromático y rojo puro (`#D60B0B` / `#E11D2E` / `#9E0808`) reservado para estados activos, controles activos, enlaces y Orbe 3D (`WAITING` blanco/platino → activos rojo puro sin salmón; `#FF7A8A` confinado únicamente a severidad media de **Tokens**).
* **Deep Focus (`Neon High`) & `#status-module` (`210 × 102 px`):** Riel superior `2px` en rojo puro sin halos + píldora `NEON`, `#status-module` centrado con salto automático a 3 líneas y acciones normalizadas sin corte en línea 1 (`+17 px` alineado con `#preview-module` `324 px`).
* **Zero-Flicker (`SetWindowRgn` + Lienzo Constante `514 × 580` + Coreografía 2 Tiempos):** Inicialización única DWM (`_dwm_initialized_hwnds`), cero parpadeo DXGI al abrir `⚙` o `#preview-module`, coreografía 2 tiempos con `_transition_epoch` anti-race (`~320–380 ms` *spring*) en Wake/Standby, Mini-Widget (`88×88 px`) ↔ Dock y `expanded_window`, más alineación normativa de `docs/constitution.md` (§4) y `.agents/skills/web-ui-bridge/SKILL.md`.

---

## 11. `[x]` Suite Base de Pruebas Unitarias Estándar (`unittest`) Integrada en `qa_baseline.py` (Completado — Spec 031, `6/6 PASA`, `48/48 OK`)

> **Visión y Objetivo:** Materializar la habilitación normativa de `unittest` (ya aprobada y aplicada en `docs/constitution.md` §3.5 y `AGENTS.md` §7 junto a la regla de los 3 bloques deterministas en `plan.md` — Ideas #3 y #5) mediante una suite base de pruebas unitarias de la librería estándar de Python (`0` dependencias externas, `0 MB` extra en `.venv`) que blinde la lógica pura crítica contra regresiones silenciosas antes de iniciar las specs de portabilidad.

### 11.1. Cobertura Inicial de Lógica Pura (`/sdd-lite`, 0 Dependencias Nuevas)
* **Módulos Cubiertos (`48 tests` totales):**
  1. Parser Markdown/GFM (`src/backend/markdown_parser.py` -> `tests/test_markdown_parser.py`, `17` tests).
  2. Clasificador y resolución determinista (`src/backend/fast_path_router.py` -> `tests/test_fast_path_router.py`, `10` tests offline con mocks y `TemporaryDirectory`).
  3. Auto-bootstrap, migración no destructiva y recuperación `.corrupt.bak` (`src/backend/bootstrap.py` -> `tests/test_bootstrap.py`, `4` tests aislados).
  4. Parseo de ventanas y umbrales de cuota (`src/backend/quota_monitor.py` -> `tests/test_quota_monitor.py`, `7` tests deterministas).
  5. Filtros de intención deterministas (`src/backend/intent_filters.py` con `is_standby_command()` desacoplado y re-exportado en `core.py`) y detección de idioma TTS (`instant_ack.detect_speech_language` -> `tests/test_intent_and_tts.py`, `10` tests).
* **Integración en el Harness Oficial (`tools/qa_baseline.py --all` y `--check-unit`):**
  * Ejecución automática vía subproceso `-B` (`PYTHONDONTWRITEBYTECODE=1`, `0` residuos `__pycache__`) con reporte JSON/texto, guarda fail-closed ante `tests_run == 0`/fallos/timeouts y `suite_ms` en `~258–381 ms` (`< 1000 ms`, `tray_manager.py` y `requirements.txt` intactos).

---

## 12. `[x]` Saneamiento Total de Datos Personales Hardcodeados, Fast-Path Router Modular y Motor de Rutinas Dinámicas (`0 Tokens` — Ideas #9 y #10 — Prioridad Portabilidad)

> **Visión y Objetivo:** Desacoplar por completo cualquier rastro de datos personales, alias, aplicaciones, rutas o dispositivos de iluminación hardcodeados en el código fuente bruto de Akai hacia archivos dinámicos declarativos conectados al motor —manteniendo **paridad funcional del 100%** con el comportamiento actual en esta PC— y evolucionar ese mismo cimiento hacia un motor determinista de rutinas multi-paso y auto-registro de apps con audio pre-sintetizado en `0 tokens`. Constituye la base técnica directa del track portable y multi-usuario (**Sección 13**).

### 12.1. `[x]` Auditoría de Deshardcodeo Personal & Fast-Path Router Modular Configurable (Idea #9)
* **Diagnóstico Actual:** Aunque `StartMenuAppIndexer` indexa accesos directos dinámicamente y `lighting_devices.json`/`lighting_scenes.json` viven fuera de Git, `src/backend/fast_path_router.py` (y posibles referencias remanentes en backend/cerebro) todavía mantienen hardcodeados en código Python los diccionarios de alias/homófonos (`HOMOPHONES_DICT` como `"navegador" -> Chrome`, `"terminal" -> Warp`, `"musica" -> Spotify`, `"samsung notes"`), frases vocales (`APP_VOICE_PHRASES`), rutas de respaldo, regex de objetivos de iluminación (`monitor`/`barra`, `cama`/`cabecera`) y la lista fija de módulos activos.
* **Pilares de Implementación:**
  1. **Auditoría de Saneamiento de Código Bruto (Paridad 100%):** Barrer el repositorio para mover cualquier dato personal o preferencia específica remanente del desarrollador desde código Python/prompts estáticos hacia archivos JSON dinámicos (ignorados en Git) con blueprints genéricos limpios, garantizando que el resultado operativo actual (conocimientos, datos y funciones) se conserve idéntico pero 100% desacoplado del código fuente.
  2. **Configuración Externa Editable (`fast_path_config.json` + Blueprint):** Extraer a `fast_path_config.json` (con blueprint en `blueprints/` y soporte de `bootstrap.py`) los flags `enabled_modules` (apps, hora/fecha, clima, telemetría, domótica, multimedia/sistema), `HOMOPHONES_DICT`, `APP_DISPLAY_NAMES`, `APP_VOICE_PHRASES`, rutas de respaldo y alias de objetivos domóticos.
  3. **Recarga en Caliente Zero-Latency (`< 5 ms` CPU):** Cachear la configuración en RAM y recompilar expresiones regulares únicamente cuando cambie el `mtime` del JSON (`reload_if_changed()`, mismo patrón que `SceneManager`/`DeviceManager`), manteniendo intacto `StartMenuAppIndexer` como base universal.
  4. **Control desde UI y Voz:** Exponer toggles de módulos y mapeos favoritos para su configuración en el Onboarding (**Sección 13**) o panel de Configuración, y habilitar edición/desactivación en caliente sin reiniciar Akai.

### 12.2. `[x]` Motor de Rutinas Dinámicas, Auto-Registro Determinista de Apps y Pre-Síntesis de Audio bajo Harness (Idea #10)
* **Evolución Data-Driven (Cero Código Autogenerado):** Sobre el esquema externo de **12.1**, permitir al usuario crear automatizaciones locales repetitivas por voz (ej. *"crea una rutina 'entorno de trabajo' que abra VS Code, Chrome y estos 2 archivos"*) o incorporar aplicaciones nuevas bajo un **harness determinista estricto** (el código Python de `fast_path_router.py` nunca muta ni genera scripts ad-hoc):
  1. **Motor de Rutinas Multi-Paso en `0 Tokens` (`< 150 ms`):** Macros declarativas en JSON asociadas a un disparador vocal que ejecutan en secuencia segura una lista blanca cerrada de tipos de paso (`app`, `file`, `url`, `scene`), sin `shell=True` ni comandos arbitrarios y con límite máximo de acciones por rutina.
  2. **Skill Oficial Cerrada (`akai-fastpath-manager`):** Script CLI único y determinista (análogo a `akai-ltm-memory`) que expone exclusivamente operaciones validadas (`add_app`, `add_routine`, `remove_entry`, `list_entries`, `validate`) con auto-descubrimiento vía `StartMenuAppIndexer` / `AppUserModelId` / registro de Windows, validación estricta de schema, escritura atómica, respaldo `.bak` y detección de colisiones de alias/triggers (bloqueando disparadores demasiado cortos o genéricos como `"abre"`, `"trabajo"`, `"ver"`).
  3. **Pre-Cacheo Automático de Audio de Confirmación (Zero-Latency TTS):** Al registrar una nueva app o rutina, el harness invoca automáticamente `edge_tts` con la voz oficial (`es-CL-CatalinaNeural`, reutilizando el patrón de `src/backend/cached_acks.py`) para pre-generar y guardar el MP3 de confirmación en `assets/cached_fastpath/` con cuota máxima / limpieza LRU y fallback seguro al flujo TTS normal si falla la red durante el registro.

---

## 13. `[x]` Menú de Primer Inicio (Onboarding Portable), Guía de Antigravity, Presets de Consumo y Manejo Elegante de Errores (*Fail Gracefully* — Ideas #1 y #8 — Completado — Spec 035, `16/16 PASA`)

> **Visión y Objetivo:** Eliminar toda barrera técnica de configuración manual (`.env`, consola o edición de JSONs) cuando A.K.A.I. se distribuya como aplicación portable para cualquier usuario final —incluso usuarios con cuenta gratuita de Google Antigravity—, ofreciendo una experiencia guiada cohesiva con la identidad visual *Flat Matte Dark*, presets de consumo inteligente y manejo transparente de errores sin tracebacks.

### 13.1. Flujo Guiado de Primer Arranque en 2 Partes (UI *Flat Matte Dark*)
Tras la presentación inicial de Akai explicando quién es, desplegar un asistente visual integrado en el ecosistema PyWebView dividido en dos secciones claras:
1. **Parte 1 — Guía de Prerrequisitos y Preparación Paso a Paso:**
   * Explicación clara de lo que el usuario debe tener listo antes de sincronizar: instalación de Google Antigravity CLI (`agy`), inicio de sesión con su cuenta de Google, obtención de API Key de Groq y cualquier credencial requerida por el stack de voz/servicios (auditando automáticamente las variables reales que exija el backend en ese momento).
2. **Parte 2 — Formulario de Sincronización, Credenciales y Preferencias Iniciales:**
   * Vinculación / validación de sesión de Antigravity (idealmente con acceso rápido mediante flujo Google de `agy`).
   * Campos limpios para **API Key de Groq** y configuración básica restante (incluyendo paso opcional ligero de módulos y apps favoritas del Fast-Path de la **Sección 12.1**).
   * Validación en vivo de conectividad/credenciales antes de cerrar el asistente y persistencia local segura (`.env`, `config.json`, `fast_path_config.json`).

### 13.2. Selector de Presets de Consumo en Instalación Inicial (Blueprints Recortados)
Presentar dos perfiles orientados al objetivo del usuario (sin etiquetarlos como "Free vs. Pro"):
* **Modo Ahorro de Tokens / Eficiente** *(ideal para cuentas gratuitas de Antigravity o máxima duración de cuota)*:
  * Parametriza `REASONING_PROFILES` desde `config.json` en `src/backend/antigravity_daemon.py` hacia **Gemini 4 Hydrogen (esfuerzo bajo)** en base + **Gemini 4 Hydrogen (esfuerzo alto)** en análisis profundo (sin dependencia obligatoria de Neon).
  * Materializa el entorno inicial desde **blueprints recortados** (`blueprints/eco/` o renderizado condicional en `src/backend/bootstrap.py`): `AGENTS.md` compacto sin secciones inactivas, MCPs opcionales (`magichome-lighting`) desactivados por defecto para ahorrar decenas de definiciones de herramientas por turno y contexto mínimo de arranque.
  * Adapta `src/backend/quota_monitor.py` para interpretar cuentas gratuitas (reinicio semanal sin bucket de 5h) sin falsos avisos ni errores de parseo.
* **Modo Inteligencia Máxima / Extendido** *(ideal para cuentas Google AI Pro/Ultra)*:
  * Aplica el stack completo actual (**Gemini 4 Hydrogen esfuerzo alto** en base + **Gemini 4 Neon esfuerzo alto** en razonamiento profundo) junto con los blueprints completos (`blueprints/full/`).

### 13.3. Manejo Elegante de Errores (*Fail Gracefully*)
* Envolver cada paso de detección, sincronización y validación en bloques `try/except` estrictamente tipificados que **jamás** colapsen la UI ni muestren tracebacks técnicos.
* Ante cualquier incidencia, mostrar en pantalla exactamente qué falló y cómo resolverlo: `agy` CLI no encontrado en `PATH`, sesión de Google no autenticada/expirada, API Key de Groq inválida, falta de conexión, cuota agotada o modelo no permitido por la cuenta.

---

## 14. `[x]` Escala Proporcional Global de Interfaz (50%–175% + Auto-Ajuste por Pantalla — Completado — Spec 036, `13/13 PASA`)

> **Visión y Objetivo:** Permitir que cualquier persona ajuste proporcionalmente el tamaño completo de Akai mediante niveles discretos de escala (**50%, 75%, 100% por defecto, 125%, 150% y 175%**), logrando una experiencia consistente tanto en monitores grandes/alta densidad como en pantallas pequeñas de portátil sin que la interfaz choque con el borde superior de la pantalla.

### 14.1. Arquitectura Híbrida (`WebView2 ZoomFactor` + Geometría Física Win32)
1. **Módulo Puro Dedicado (`src/backend/ui_scaling.py`):**
   * Centralizar los niveles discretos permitidos (`0.50` a `1.75`), validación/snap, persistencia atómica en `config.json` (`ui.scale`, reflejada en `blueprints/config.blueprint.json`), cálculos de geometría física (`effective_scale = dpi_scale * user_scale`) y delegación limpia desde `src/backend/core.py` (preservando el techo *Ratchet* anti-monolito).
2. **Alcance Global en Todas las Ventanas de Akai:**
   * Aplicar `CoreWebView2Controller.ZoomFactor = user_scale` junto con el escalado físico de ventana y rectángulos click-through (`SetWindowRgn` con tolerancia de redondeo) de forma unificada en **Dock Compacto, Previsualizador, Panel de Configuración, Mini-Widget** (incluyendo radios de *snap* magnético) y **Ventana Expandida / Consola** (y ventana de **Onboarding** si `ui.scale` está configurado).
3. **Auto-Ajuste Resiliente por Pantalla (`rcWork` + Margen Superior):**
   * Calcular el techo máximo efectivo en función del área útil (`rcWork`) de la pantalla activa reservando un **margen superior de respiro** (para que el Dock con el panel de configuración abierto nunca pegue contra el techo de la pantalla ni recorte el DOM en pantallas pequeñas con escalas altas), conservando la preferencia elegida en `config.json` para monitores más amplios.

### 14.2. Control en `#settings-module` (Página 4) y Salvaguardas UX
1. **Nueva Página 4 en el Panel `⚙` (`src/frontend/ui_scale.js` + `ui_scale.css`):**
   * Añadir una 4.ª página (`data-page="3"`) al paginador modular de `#settings-module` con una fila `26 px` que integre icono de escala (clic rápido para restablecer a `100%`), **slider discreto por saltos** (`50%` a `175%`, paso `25%`) y badge numérico (`100%`).
   * **Anti-salto al arrastrar:** Previsualizar el porcentaje en el badge durante `input` y ejecutar el redimensionado físico (`SetBounds` + `SetWindowRgn` + `ZoomFactor`) al confirmar (`change` / clic / teclado) para evitar que el Dock crezca/encoja bajo el puntero mientras se arrastra.
2. **Rescate Seguro para Escalas Mínimas (`50%`):**
   * Mantener habilitado el nivel mínimo `50%` para pantallas pequeñas/especiales, acompañado de mecanismo de restablecimiento rápido a `100%` (clic en icono de fila / menú de bandeja del sistema).

---

## 15. `[x]` Revisión Integral de UX, Orden del Flujo y Usabilidad del Menú de Primer Inicio (Onboarding Polish — Spec 037)

> **Visión y Objetivo:** Manteniendo intacta toda la lógica funcional validada en la **Sección 13 (Spec 035)**, realizar una auditoría y reorganización visual centrada en usuarios no técnicos: simplificar el orden de pasos y jerarquía de controles, reducir fricción cognitiva durante la instalación/vinculación de `agy`, depurar textos y ayudas contextuales, y dejar una experiencia de bienvenida aún más intuitiva antes de empaquetar el instalador portable (**Sección 16**).

### 15.1. Estudio de Flujo, Jerarquía Visual y Experiencia de Usuario
1. **Reordenamiento y Claridad del Flujo:**
   * Evaluar la disposición actual entre *Requisitos y Auditoría*, *Conexión con Antigravity (instalación 1-clic, código OAuth, enlace de verificación gratuita de cuenta Google)*, *Preset de Consumo* y *Personalización rápida* para que el recorrido siga el orden mental más natural de un usuario nuevo.
2. **Reducción de Densidad Visual y Mensajería Amigable:**
   * Refinar etiquetas, descripciones, advertencias de verificación de cuenta Google y jerarquía de botones para evitar sobrecarga visual en pantalla sin perder la estética *Flat Matte Dark* ni las capacidades implementadas.
3. **Ajustes Complementarios Post-Validación:**
   * Incorporar los hallazgos y mejoras puntuales recopilados tras el estudio real de uso del menú antes de pasar al instalador guiado (**Sección 16**).

---

## 16. `[x]` Instalador Portable / Setup Wizard Guiado de Despliegue (Completado — Spec 038, 22/22 PASS)

> **Visión y Objetivo:** Cerrar el ciclo de portabilidad tras el Onboarding y su pulido UX (**Secciones 13 y 15**) para que cualquier usuario pueda instalar A.K.A.I. en una computadora virgen mediante un **Wizard visual clásico de instalación** (ejecutable Setup portátil) sin abrir consolas ni crear archivos `.bat` visibles en el escritorio. Desde fuera se comporta e integra como una aplicación nativa completa de Windows (Menú Inicio, Startup y System Tray), pero por dentro mantiene su código abierto y editable en caliente (actualizable con un simple `git pull` + reinicio) y conecta directo con las dos presentaciones y el Onboarding.

### 16.1. Setup Wizard Visual con Selector de Ruta y Progreso en Tiempo Real
* **Ejecutable Setup Ligero (Zero-Bloatware / Sin Congelar el Núcleo):** Instalador Windows tipo Wizard guiado (`.exe` ligero como Inno Setup / NSIS o equivalente nativo, sin Electron/Tauri) que:
  1. Permite al usuario **elegir la carpeta de destino** donde instalar A.K.A.I. (como cualquier programa estándar).
  2. Despliega el árbol abierto y limpio del proyecto (`src/backend/`, `src/frontend/`, `src/akai_brain/`, `models/`, `blueprints/`, manteniendo frontera `.git` limpia y estructura compatible con `git pull` para evolución constante con solo reiniciar Akai, sin `.env`, `config.json`, memorias personales ni atributos `ReadOnly`).
  3. Muestra paso a paso el avance visual real en la interfaz del wizard (especialmente durante la descarga/instalación de Python, que es la etapa más larga):
     * **Paso 1:** Despliegue de archivos base en la ruta seleccionada.
     * **Paso 2:** Prerrequisitos de sistema (VC++ / WebView2) e instalación de **Python 3.11 real** con indicador claro de descarga/instalación.
     * **Paso 3:** Creación de `.venv`, instalación de dependencias (`requirements.txt`) y pre-descarga de modelos base de **OpenWakeWord**.
     * **Paso 4:** Registro como aplicación del sistema y botón final de **Finalizar**.

### 16.2. Integración Nativa de Sistema (Cero `.bat` Expuestos) y Flujo Continuo End-to-End
1. **Integración Nativa Limpia:** Registrar automáticamente accesos directos e iconos oficiales (`tools/setup_system_integration.py`, Menú Inicio, inicio silencioso en **System Tray** vía `pythonw.exe`). Los archivos auxiliares internos quedan encapsulados dentro de la carpeta instalada sin llenar el escritorio del usuario de archivos `.bat` visibles.
2. **Arranque Encadenado Post-Finalizar:** Al pulsar **Finalizar** en el wizard:
   * Se lanza Akai automáticamente y reproduce su **1.ª presentación de bienvenida**.
   * Abre el **Menú de Primer Inicio (Onboarding)** para instalar/vincular Antigravity CLI (`agy`) y cuenta Google.
   * Al completar el Onboarding, Akai se reinicia solo (`--post-onboarding`), ejecuta su **2.ª presentación interactiva** solicitando nombre, rutas y hábitos para memoria LTM y queda lista y residente en el System Tray.

### 16.3. Provisionamiento Resiliente, Reanudación y Desinstalación Limpia
Incorporar explícitamente las lecciones detectadas en pruebas limpias sobre Windows Sandbox para garantizar instalación sin intervención manual:
1. **Prerrequisitos de Sistema:** Verificación/instalación silenciosa de **Visual C++ Redistributable x64** (`msvcp140.dll`) y **Microsoft Edge WebView2 Runtime** (detectando `HKLM`, `HKCU` y ruta de aplicación nativa, y aceptando el código `0x80040902` / `-2147219198` cuando ya está instalado sin abortar).
2. **Python 3.11 Real (Anti-Stub de Microsoft Store):** Detección estricta de un intérprete Python 3.11 real ignorando el alias `WindowsApps\python.exe` de Windows 11; descarga e instalación automática con indicador de progreso si falta.
3. **Dependencias y Audio Base:** Creación de `.venv`, instalación completa de `requirements.txt` (incluyendo `pystray`, `pillow`, `psutil`) manejando advertencias de `pip` sin falsos abortos por `stderr`, y pre-descarga de modelos base de **OpenWakeWord** (`melspectrogram`/`embedding_model`) para cargar `models/oye_akai.onnx` desde el primer arranque.
4. **Manejo *Fail Gracefully* y Desinstalación Limpia:** Si falla la red o una descarga durante el setup, mostrar diagnóstico claro en español con botón **Reintentar paso** sin reiniciar todo; incluir desinstalador limpio que cierre procesos activos de Akai de forma ordenada y elimine accesos directos y archivos sin dejar basura en el sistema.

---

## 17. `[x]` Optimización GPU del Visualizador 3D y Modo Ligero / Low-Detail para Gráficos Integrados (Completado — Spec 039, 13/13 PASS)

> **Visión y Objetivo:** Mantener la filosofía *Zero-Bloatware / Ultra Ligero* de A.K.A.I. en laptops y equipos con gráficos integrados (Intel UHD/Iris, Radeon Vega, etc.), eliminando el consumo excesivo de GPU del orbe 3D y garantizando animaciones fluidas sin degradar la experiencia en GPUs dedicadas.

* **Diagnóstico Técnico Actual (`src/frontend/visualizer.js`):**
  1. `IcosahedronGeometry(4, 16)` genera **5,780 caras (`17,340` vértices no indexados)** renderizados en **3 capas simultáneas** (`coreMesh` + `wireframeMesh` + `pointsMesh` = **52,020 vértices/frame**) más `1,200` partículas ambientales.
  2. En cada cuadro (`renderFrame()`), JavaScript recalcula `noise3D()` y `lerpColors()` en CPU sobre los `17,340` vértices y re-sube ambos buffers (`position` y `color`, ~416 KB/frame) a la GPU incluso en estados sin deformación (`WAITING` / `LISTENING`).
  3. `EffectComposer` + `UnrealBloomPass` con `antialias: true` y `dpr` hasta `2.0` ejecuta ~12–15 pasadas de post-procesado offscreen por cuadro sobre un canvas transparente, saturando el ancho de banda de GPUs integradas.
* **Pilares de Solución (`/sdd-lite`, 3–6 archivos / 1 subsistema):**
  1. **Optimización de Base (todos los equipos):** Evitar re-subidas de buffers `position`/`color` cuando no haya cambios reales de deformación o color, reducir redundancia de vértices (geometría indexada o shader GLSL en GPU para deformación/gradiente) y optimizar el bucle de partículas sin perder calidad visual.
  2. **Perfiles de Calidad Gráfica (`auto` / `high` / `low` — Modo Ligero *Low-Detail*):**
     * **Modo Ligero (`low`):** Renderizado directo (`renderer.render(scene, camera)`) **sin `EffectComposer` ni `UnrealBloomPass`** (reemplazado por brillo ligero CSS/shader económico que recorta ~70–80% del costo de GPU), malla optimizada (`detail = 5–6`), `dpr` acotado a `1.0`, partículas reducidas/desactivables y ritmo de frames eficiente, conservando el orbe carmesí/platino y la reactividad fluida a la voz.
     * **Detección Automática (`auto`):** Identificación ligera de GPU integrada o renderizado por software vía `WEBGL_debug_renderer_info` + telemetría de frame-time para activar el perfil ligero automáticamente en laptops modestas y mantener `high` en GPUs dedicadas.
  3. **Selector Persistente en Configuración (`config.json` + `blueprints/config.blueprint.json`):** Control en el panel de Configuración para alternar en caliente entre **Automático**, **Estándar (Alto)** y **Ligero (Bajo consumo GPU)** sin reiniciar Akai.

---

## 18. `[x]` Resolución Dinámica de Modelos de Antigravity (Razonamiento Base vs. Avanzado — Anti-Renombres) (Completado — Spec 040, `13/13 PASS`)

> **Visión y Objetivo:** Eliminar la dependencia de nombres/títulos de modelos hardcodeados (`Hydrogen`, `Neon`, etc.) en código, presets, blueprints y UI para que A.K.A.I. sobreviva automáticamente a futuros renombres o cambios de catálogo de Google en Antigravity CLI (por ejemplo, la transición de `Hydrogen` a `Helium` o futuros reemplazos de `Neon`).

* **Descubrimiento Dinámico de Roles (`base` / `avanzado`):** Consultar dinámicamente el catálogo vigente expuesto por Antigravity CLI (`agy`) y mapear automáticamente qué modelo vigente corresponde al rol de **razonamiento base / día a día** y cuál al rol de **razonamiento avanzado / Deep Focus**, con caché ligera local y fallback seguro sin bloquear el arranque si no hay red.
* **Deshardcodeo en Backend, Blueprints y UI:** Sustituir referencias estáticas a `Hydrogen Low/High` y `Neon High` en `presets_manager.py`, `antigravity_daemon.py`/`core.py`, `fail_gracefully.py`, `config.blueprint.json`, píldora de Deep Focus y descripciones de presets en Onboarding/Configuración por etiquetas semánticas dinámicas (mostrando el nombre real del modelo resuelto cuando esté disponible).
* **Cero Ruptura Retrocompatible:** Migrar transparentemente configuraciones previas en `config.json` que aún guarden IDs antiguos (como `gemini-4-hydrogen-*` o `gemini-4-neon-*`) al rol/ID vigente sin obligar al usuario a reconfigurar Akai.

---

## 19. `[ ]` Integración con Aplicaciones de Terceros y Controles Puntuales de Hardware/SO
* **Descripción:** Interacciones profundas con apps de uso diario y controles puntuales del sistema operativo no cubiertos aún por `akai-os-control` ni por el Fast-Path actual.
* **Alcance:**
    * **Controles Puntuales de Hardware/SO (rescatados de la antigua Sección 18):**
        * `[x]` **Brillo y Apagado de Pantallas (`Spec 033`, `7/7 PASA`):** Control nativo multi-monitor DDC/CI (`dxva2.dll`) + fallback WMI y apagado directo síncrono en proceso (`SendMessageTimeoutW` 64-bit + fallback `PostMessageW`, `SC_MONITORPOWER=2`) dentro de `akai-os-control` (`display_control.py`, `87/87 unittest`).
        * `[x]` **Fast-Path de Pantallas, Brillo y Rutinas `display` (`Spec 034`, `7/7 PASA`):** Resolución determinista `< 150 ms` (`0` tokens) para `set`/`adjust` (`±20%` default y presets)/`get`/`power-off` directo (`delay=1.5s`) + aclaración `clarify_power_off`, módulo configurable `"display"` retrocompatible, toggle `#btn-fp-display` en Pág. 3 y 6.º tipo de paso `"display"` en rutinas multi-paso y Consola (`94/94 unittest`).
        * `[ ]` **Gestión de planes de energía de Windows *(más a futuro)*:** Consultar planes disponibles y el plan activo (`powercfg /list`, `/getactivescheme`: *Alto rendimiento*, *Equilibrado*, *Ahorro de energía*, etc.) y cambiar entre ellos (`/setactive`) vía script acotado en `akai-os-control` (sin bridge arbitrario). Evaluar como extensión opcional la creación/duplicación de planes personalizados (`powercfg /duplicatescheme`, `/changename`, `/setacvalueindex`/`/setdcvalueindex`), considerando que en laptops con *Modern Standby (S0)* Windows oculta ciertos planes clásicos y algunos ajustes profundos pueden requerir permisos elevados (UAC).
    * **Reloj y Alarmas:** Manejo de timers locales, cronómetros y eventos de alerta.
    * **Calendario:** Integración con Windows Graph API o Google Calendar.
    * **Multimedia (Spotify, etc.):** Control nativo (Play/Pause, saltar, buscar canción) usando SDKs, GSMTC o simulación de teclas multimedia.

---

## 20. Modo Conversacional Full-Duplex en Tiempo Real (Gemini Live / Voice Streaming con Interrupción "Barge-in")

> **Visión y Objetivo:** Transformar la experiencia conversacional de Akai desde el paradigma por turnos semibloqueantes (*Half-Duplex*: Escuchar -> Pausa VAD -> Transcribir STT -> Inferencia LLM -> Sintetizar TTS -> Reproducir) hacia un **flujo continuo de voz bidireccional en tiempo real (*Full-Duplex*)** idéntico a **Gemini Live** en dispositivos móviles. El usuario puede hablar de forma fluida, Akai comienza a responder en milisegundos mediante audio streaming, y si el usuario interrumpe a mitad de frase (*barge-in*), Akai detiene instantáneamente su reproducción de voz, descarta el audio restante y reanuda la escucha activa sin perder el hilo conceptual de la charla.

### 20.1. Diagnóstico del Paradigma Actual vs. Paradigma Live

| Dimensión | Paradigma Actual (Turn-based / Half-Duplex) | Paradigma Objetivo (Gemini Live / Full-Duplex) |
| :--- | :--- | :--- |
| **Latencia Percibida** | 3.5s – 6.5s (Acumulación: VAD 4s + STT Google + LLM + TTS Edge) | **< 300 ms – 600 ms** (Streaming directo audio-a-audio / chunked token streaming) |
| **Manejo de Silencios** | Rígido por temporizador (`pause_threshold = 4.0s`). El usuario debe callar para procesar. | **Adaptativo por contexto semántico**: El modelo detecta entonación y cierre de idea, no solo silencio plano. |
| **Interrupción (*Barge-in*)** | Bloqueante: Akai reproduce el buffer de audio completo salvo cancelación manual en UI (`✕`). | **Instantánea (< 80 ms):** Si el micrófono detecta voz del usuario mientras Akai habla, cancela el playback y atiende la interrupción. |
| **Protocolo de Audio** | Archivo `.mp3` completo descargado y reproducido en un solo bloque. | **WebSocket bidireccional / PCM Chunks** (Audio streaming in/out concurrente). |
| **Cancelación de Eco (AEC)** | Pasiva: Dependiente del hardware o silenciado de micrófono durante salida. | **AEC de Software (Acoustic Echo Cancellation):** Resta la voz de Akai captada por el micro para no interrumpirse a sí misma. |

---

### 20.2. Pilares de Arquitectura Técnica

#### 1. Gemini Multimodal Live API (WebSockets Bidireccionales)
* **Conexión Directa Persistente:** Establecimiento de un WebSocket asíncrono hacia `wss://generativelanguage.googleapis.com/.../BidiStream` (o la API Live de Gemini 2.0 Flash / Live Audio).
* **Streaming PCM de Entrada:** El motor de audio captura fragmentos PCM de 16 kHz / 16-bit mono en paquetes de ~20-50 ms y los transmite en tiempo real por el socket.
* **Streaming de Salida en Caliente:** El modelo devuelve chunks de audio PCM (24 kHz) directamente procesados para reproducción inmediata en colas de audio locales (`PyAudio` / `sounddevice`), eliminando el paso intermedio de transcripción a texto y posterior síntesis TTS.

#### 2. Protocolo Acústico de Interrupción Natural (*Barge-in Handler*)
* **Escucha Concurrente con Acoustic Echo Cancellation (AEC):**
  * Para que Akai no se "escuche a sí misma" cuando los altavoces reproduzcan su voz, se implementa filtrado por software (ej. `webrtcvad` / `speexdsp` o supresión de eco nativa de Windows CoreAudio).
* **Corte Instantáneo de Playback:** Al detectar energía vocal humana real por encima del umbral calibrado durante la locución de Akai:
  1. Se vacía el buffer de la cola de audio de salida en < 50 ms.
  2. Se envía un paquete de control de corte (*Interruption Frame*) por el WebSocket para que el LLM detenga la generación.
  3. El visualizador Three.js transiciona de inmediato de onda de habla (`TALKING`) a onda de escucha receptiva (`LISTENING`).

#### 3. Preservación del Contrato Visual y Acciones MCP (Arquitectura Híbrida)
* Mientras el Track Vocal opera en streaming a velocidad de conversación humana, el canal de datos JSON y Function Calling / MCP (`magichome-lighting`, scripts de sistema) se despacha en paralelo de forma asíncrona.
* Las tarjetas visuales de `modulo_izquierdo` se actualizan incrementalmente en el DOM de PyWebView sin retrasar la voz.

---

### 20.3. Fases de Implementación Sugeridas para el Roadmap (Horizonte Muy a Futuro — Guardrail Pragmático Idea #6)

> **Directiva de Ejecución Incremental (Muy a Futuro / Post-Portabilidad):** Cuando se aborde esta sección en el futuro, ejecutar estrictamente **Fase A** y **Fase B** sobre el pipeline actual antes de evaluar la **Fase C** (Gemini Live WebSocket), evitando comprometer prematuramente la compatibilidad con el contrato JSON de 4 campos, el Fast-Path en `0 tokens`, el ecosistema MCP y la cuota de Antigravity/Google One.

* **Fase A (Hot-Interrupt / Barge-in Local sobre Pipeline Actual):**
  * Mantener Edge-TTS y Groq/Gemini, pero permitir que el micrófono permanezca abierto durante la reproducción de audio.
  * Si el usuario habla mientras Akai reproduce, cortar de inmediato `pygame.mixer` o el reproductor de audio y activar la captura de voz sin tocar la UI.
* **Fase B (Streaming Chunked TTS en Pipeline):**
  * En lugar de esperar a que el LLM genere la respuesta completa para sintetizarla, segmentar la respuesta en oraciones y sintetizar/reproducir la primera frase en cuanto esté lista (~500 ms de latencia percibida).
* **Fase C (Migración a Gemini Live Multimodal WebSocket Full-Duplex):**
  * Integración nativa de la API WebSocket de Gemini Live con streaming bidireccional PCM de baja latencia (<300 ms).

---

## 21. `[ ]` Conexión Móvil con Akai de Escritorio (Idea #15 — Largo Plazo / Post v1.0)
* **Estado:** Idea exploratoria reservada para **después de terminar la versión 1.0**, planificada justo antes de abrir el sistema al Framework Multi-Agente y a AKAI Swarm.
* **Nota preliminar:** Aún por definir el formato definitivo; la opción de usar un puente mediante **Telegram o Discord** para pedirle datos o archivos a la PC desde el celular se perfila como una alternativa atractiva para evaluar en el futuro.

---

## 22. `[ ]` Framework Multi-Agente Estandarizado y Selector de Motor en Configuración/Onboarding (Idea #2 — Horizonte Muy Largo Plazo)

> **Visión y Objetivo:** Evolucionar la portabilidad arquitectónica del cerebro de Akai (originalmente planteada como migración manual en la antigua Sección 13.5) hacia un **framework estandarizado independiente del proveedor de agente**, permitiendo elegir y conmutar motores (Antigravity/Gemini, Claude Code, Codex u otros futuros) desde el Onboarding (**Sección 13**) y el panel de Configuración sin perder la interfaz, voz, memoria LTM, skills ni capacidades proactivas de escritorio de Akai. **Nota de prioridad:** Queda reservado para un horizonte muy largo plazo, ya que Akai permanecerá 100% *powered by Antigravity* hasta terminar de pulir todo el sistema.

### 22.1. Pilares de Arquitectura Modular por Adaptadores
1. **Selector de Agente / Motor en Onboarding y Configuración:**
   * Permitir al usuario seleccionar el motor deseado (Antigravity, Claude Code, Codex, etc.) tanto en el primer inicio como posteriormente desde ajustes, habilitando además la separación de cuotas (ej. reservar Antigravity para programación y usar otro motor en el día a día).
2. **Formulario Dinámico de Credenciales y Parámetros:**
   * Al cambiar el motor seleccionado, renderizar dinámicamente solo los campos requeridos por ese proveedor (autenticación OAuth/CLI, API keys, ruta de ejecutable, perfiles de modelo/esfuerzo).
3. **Capa de Adaptación Interna y Contrato Común:**
   * Definir una interfaz/contrato unificado de adaptadores en backend (entrada de turno, contrato de salida JSON de 4 campos, manejo de sesión/arranque en frío, reglas `AGENTS.md` / `CLAUDE.md`, carga de `skills/` y servidores `MCP`).
   * Al presionar Guardar, normalizar la configuración al formato interno del adaptador activo y validar conectividad (*Fail Gracefully*), manteniendo el resto de Akai (`core.py`, Fast-Path, audio, UI) 100% agnóstico al proveedor.

---

## 23. Ecosistema Multiagente Orquestado y Centro de Mando ("AKAI Swarm & Station")

> **Visión y Objetivo:** Evolucionar la arquitectura de Akai desde un asistente personal individual hacia una **estación de control y orquestación multiagente**. Akai se consolida como el núcleo central del sistema operativo y enlace conversacional con Fabricio, coordinando a un escuadrón de agentes autónomos especializados ("Líderes de Dominio") con identidades cromáticas inspiradas en el japonés. El ecosistema se visualiza en una aplicación dedicada de ventana/pantalla completa en el monitor superior (complementaria al dock flotante de Akai), permitiendo supervisar desarrollos en paralelo sobre proyectos y blueprints sin saturar la atención del usuario.

### 23.1. Arquitectura de Roles y Dominios Especializados (Identidad Cromática)

En lugar de fragmentar un mismo archivo entre micro-roles de programación, cada agente opera como **dueño autónomo de su propio dominio** de principio a fin:

* **1. Akai (赤 - Rojo Carmesí) — Núcleo del Sistema Operativo & Orquestadora:**
  * **Rol:** Asistente maestra de Windows, puente de voz directo con Fabricio, gestión del contexto unificado, supervisión de hardware y coordinación macro del enjambre.
  * **Visualizador:** Orbe esférico orgánico central con deformación vocal fluida (`IcosahedronGeometry` + Three.js).
* **2. Aoi (青 - Azul Cobalto / Cian Eléctrico) — Especialista en Frontend, UI/UX & Entornos Interactivos:**
  * **Rol:** Diseño de interfaces modernas (Glassmorphism, Bento Grid, Canvas, WebGL) y desarrollo de aplicaciones cliente. Dueña de proyectos como el *Gestor y Hub Académico (`academic-knowledge-hub.md`)* y el *Dashboard de Monitor Secundario (`secondary-screen-hud.md`)*.
  * **Insignia Visual:** Rosa Azul 3D (alusión a la cantante japonesa Ado) renderizada como constelación de vértices cristalinos en Three.js con shaders GPU reactivos.
* **3. Kuroi (黒 - Negro Azabache / Carbón) — Arquitectura de Sistemas & Backend:**
  * **Rol:** Infraestructura de alto rendimiento, manipulación de bajo nivel del File System, APIs locales y bases de datos.
  * **Visualizador:** Dodecaedro o prisma facetado denso con oscilación de ondas graves.
* **4. Midori (緑 - Verde Esmeralda) — Automatización, Flujos de Trabajo & QA:**
  * **Rol:** Pipelines personales, sincronización de entornos, testing automatizado y depuración continua.
  * **Visualizador:** Toroide o estructura armónica con pulsos longitudinales.
* **5. Shiroi (白 - Blanco Platino) — Research, Documentación & Optimización:**
  * **Rol:** Síntesis técnica, refinamiento de especificaciones y optimización de prompts y arquitectura.

---

### 23.2. Estación de Control / Dashboard en Monitor Superior (Mission Control UI)

* **Naturaleza del Software:** Aplicación de ventana o pantalla completa (`F11`) diseñada específicamente para residir en el monitor superior (setup vertical multi-monitor), diferenciada del dock compacto minimalista de Akai.
* **Disposición Visual:**
  * **Núcleo Central:** Akai presidiendo la estación con su orbe rojo reactivo a la conversación y comandos globales.
  * **Satélites Periféricos:** Representaciones 3D de los agentes de dominio activos con sus colores y deformaciones reactivas a sus propios subprocesos.
  * **Tarjetas Bento de Monitoreo Concurrente:**
    * Estado de tareas y porcentaje de avance de cada proyecto en desarrollo.
    * Commits recientes y diffs de código sin salir del centro de mando.
    * Salida de consola en vivo (logs resumidos) y telemetría de recursos (tokens, CPU, RAM).
* **Intervención Ágil:** Botones rápidos para pausar, reanudar o asignar nuevas directivas a un agente con un solo clic o comando de voz.

---

### 23.3. Pipeline Visual 3D y Shaders de Nueva Generación (Aprendizajes de Aoi)

A partir del prototipo consolidado en `personal-projects/audio-visualizer/visualizador-aoi/`, se estandarizan las directivas para renderizar mallas 3D complejas en el ecosistema:

* **Diezmado Geométrico Inteligente:** Reducción de modelos CAD masivos (ej. de 450k a ~8k vértices mediante voxel grid clustering) para preservar definición estética y silueta orgánica sin saturar buffers.
* **Deformación en GPU (GLSL Simplex Noise Vertex Shaders):** La oscilación por audio se ejecuta 100% en paralelo en la tarjeta gráfica, garantizando 60 a 120 FPS estables con consumo nulo de CPU.
* **Núcleo Negro Oclusor (`depthWrite: true`, `polygonOffset`):** Masa sólida con el mismo color del fondo espacial que bloquea físicamente la geometría trasera para evitar cruces confusos o sobreexposición luminosa.
* **Gradiente Proyectado en Espacio de Mundo (`worldPos.y`):** El degradado cromático se calcula a partir de las coordenadas reales en la pantalla en cada cuadro; al rotar el objeto sobre su eje frontal, el color base (ej. azul) permanece siempre anclado abajo mientras la flor gira de cara al usuario.

---

### 23.4. Infraestructura de Aislamiento, Concurrencia y Workspaces

* **Aislamiento de Workspaces:** Cada agente opera sobre su propio directorio o rama desacoplada, evitando bloqueos de archivos o conflictos de Git durante ejecuciones concurrentes.
* **Orquestación en Segundo Plano:** Ejecución mediante subprocesos CLI desatendidos supervisados por el núcleo de Akai, reportando hitos a través de eventos ligeros de socket o colas IPC.
* **Plantillas de Identidad Modulares:** Inyección de `AGENTS.md` especializados con tono, habilidades y restricciones acotadas a cada dominio.

---

### 23.5. Fases de Implementación Sugeridas para el Roadmap (Horizonte Muy a Futuro — Guardrail Pragmático Idea #6)

> **Directiva de Validación Vertical (Muy a Futuro / Post-Portabilidad):** Antes de construir el enjambre completo de 5 agentes y el dashboard 3D multi-agente, validar primero **un único agente de dominio** (ej. **Aoi**) completando un flujo real de principio a fin con aislamiento de workspace y telemetría real de consumo de tokens, evitando sobre-ingeniería y agotamiento prematuro de cuota.

* **Fase A `[x]` (Prototipo Visual 3D de Aoi - Completado):**
  * Separación de carpetas en `personal-projects/audio-visualizer/` (`visualizador-akai` y `visualizador-aoi`).
  * Optimización de la Rosa Azul (`Rose_lowpoly.obj`), shaders de mundo, oclusión negra y giro frontal en constelación de vértices.
* **Fase B `[ ]` (Protocolo de Aislamiento y Comunicación Inter-Agente):**
  * Definición del bus de mensajes y workspaces independientes para ejecución concurrente desde consola.
* **Fase C `[ ]` (Aplicación Frontend del Centro de Mando):**
  * Maquetación de la interfaz completa para el monitor superior con tarjetas Bento y orbes multi-Three.js sincronizados.
* **Fase D `[ ]` (Despliegue del Primer Agente Autónomo - Aoi):**
  * Asignación de Aoi al desarrollo autónomo supervisado del *StudyHub* o del *Secondary Screen HUD*.

---

## 24. Aislamiento Cognitivo, Skills Nativas y Ecosistema MCP Propio

> **Estado Actual:** Las secciones **24.1, 24.2 y 24.3** fueron implementadas en la **Spec 011**, y la sección **24.4 (Domótica de Iluminación Local MCP)** fue implementada y certificada en la **Spec 015** (`specs/015-tuya-local-lighting-mcp/`). La antigua subsección de *Portabilidad Universal de Cerebro* evolucionó y fue promovida a la **Sección 22** (*Framework Multi-Agente Estandarizado y Selector de Motor*).

### 24.1. `[x]` Separación de Entornos sin Empaquetado Cerrado (Completado en Spec 011)
* **Problema resuelto:** Al iniciar `agy.exe` en la raíz del repositorio de desarrollo, Akai hereda el `AGENTS.md`, las 16 skills SDD (`sdd-plan`, `sdd-team`, etc.) y los 5 subagentes de programación destinados únicamente a la asistente desarrolladora (~2,800 tokens de sobrecarga y cruce de roles).
* **Arquitectura de Subcarpeta con Frontera Propia (`src/akai_brain/` dentro del proyecto, sin irse a AppData):**
    * Akai **no se mueve a carpetas externas como `AppData`**: todo permanece dentro de este mismo repositorio en una subcarpeta más profunda (`src/akai_brain/`).
    * Para evitar que `agy.exe` suba desde `src/akai_brain/` hasta la raíz del repositorio y lea las skills de programación SDD, `src/akai_brain/` cuenta con un marcador de frontera de raíz propio (`.git` ignorado en el `.gitignore` raíz), deteniendo el escaneo ascendente en esa subcarpeta.
    * **Cero compilación a `.exe`:** Akai jamás se empaquetará en un binario cerrado; todo su código Python (`src/backend/`), interfaz (`src/frontend/`) y cerebro (`src/akai_brain/`) permanece siempre abierto y editable en caliente desde el mismo editor.
    * **Flujo Dual Transparente:** Cuando el usuario abre la raíz del proyecto para programar, la asistente desarrolladora carga las herramientas SDD y puede editar todo el proyecto. Cuando se ejecuta Akai (`core.py`), su proceso nace en `src/akai_brain/`, cargando **únicamente** la mente y habilidades de Akai sin perder ni un ápice de su inteligencia y autonomía.

### 24.2. `[x]` `AGENTS.md` Propio y Memoria de Arranque en Frío (Completado en Spec 011)
* **`src/akai_brain/AGENTS.md` (~300 tokens):** Exclusivo para Akai. Contiene su identidad femenina, personalidad cómplice/técnica, el Contrato Estricto de 4 Campos JSON (`voz`, `texto_orbe`, `modulo_izquierdo`, `espera_respuesta`) y conservación del 100% de su autonomía para tareas fuera de sus 4 skills.
* **Puente de Última Sesión (Arranque en Frío):**
    * Durante una sesión activa (incluyendo ciclos de *Standby*), Antigravity conserva toda la conversación de forma nativa en su sesión, por lo que no se reenvía historial en cada mensaje.
    * Solo al cerrar el programa por completo y volver a abrirlo desde cero, se inyecta **una única vez en el mensaje #1** el búfer de los últimos **10 intercambios (20 mensajes)** (`last_session_context.json`, incluyendo `voz` y `modulo_izquierdo`) junto con `src/akai_brain/long_term_memory.json`, logrando continuidad entre sesiones con gasto cero de tokens extra en los turnos posteriores.
    * Se eliminaron definitivamente los módulos legados `chat_history.json` y `memory_manager.py`.

### 24.3. `[x]` Herramientas Operativas como Skills Nativas con Progressive Disclosure (Completado en Spec 011)
En lugar de saturar el prompt inicial con manuales de PowerShell y sintaxis de comandos, las capacidades frecuentes de Akai viven en `src/akai_brain/.agents/skills/`. Gracias a la revelación progresiva nativa, consumen **0 tokens** en charlas normales y solo se cargan cuando Akai decide invocarlas:
* **`akai-search-mft`:** Búsqueda instantánea con `es.exe` (Everything CLI), formateo en tarjetas Glassmorphism `[1]`, `[2]` y script Python seguro (`open_item.py`) para apertura de archivos/rutas con espacios en Windows.
* **`akai-safe-recycle`:** Protocolo innegociable de doble confirmación (`espera_respuesta: true`) y script nativo (`recycle_item.py`) de envío exclusivo a la Papelera de Reciclaje de Windows.
* **`akai-os-control`:** Scripts Python/Win32 pre-validados (`launch_app.py` y `system_info.py`) para abrir programas reconocidos por Windows (con desambiguación en tarjetas `[1]`, `[2]`) y consultar RAM, discos, batería y volumen maestro Win32 (`winmm.dll`), evitando improvisar comandos de PowerShell en frío.
* **`akai-ltm-memory`:** Gestión estructurada (`manage_ltm.py`) de lectura, alta, actualización y baja de recuerdos en `src/akai_brain/long_term_memory.json` con respaldo `.bak`.

### 24.4. `[x]` Ecosistema MCP Propio de Akai (`mcp_config.json`) — Domótica de Iluminación Local (Completado en Spec 015)
Configurado de forma aislada dentro del entorno de Akai (`src/akai_brain/.agents/mcp_config.json`) para conectarla con el mundo físico y servicios externos sin contaminar el entorno de desarrollo:
* **Domótica y Luces Inteligentes (`magichome-lighting` MCP):** Control local 100% libre de nube por sockets TCP 5577 para encender/apagar luces ("monitor" y "cama"), ajustar brillo/colores, modular diodos blancos cálidos nativos y activar escenas persistentes (`lighting_scenes.json`) mediante voz y acuses instantáneos con Vivienne (<800ms).
* **Futuras Integraciones MCP (En Pausa):** GitHub MCP, Spotify / Multimedia MCP, Calendar / Notion MCP.

---

## 25. Refinamiento Visual del Visualizador, Modo Minimizado Activo y Nueva Voz

> **Estado Actual:** Las secciones **25.1, 25.2, 25.3 y 25.4** fueron implementadas y certificadas al 100% en la **Spec 012** (`specs/012-visualizer-transparency-mini-mode-and-voice/`).

### 25.1. `[x]` Botón de Minimizar (`—`) y Modo "Mini-Widget" Low-Poly (`88×88 px`) (Completado en Spec 012)
* **Diferenciación de Controles:** El visualizador normal (`210×210 px`) cuenta con dos botones en la esquina superior derecha:
    * **Botón `✕` (`#btn-close-dock`, Standby):** Pasa a Akai a modo de reposo ocultándola en la barra de tareas.
    * **Botón `—` (`#btn-minimize-dock`, Minimizar en Activo):** Contrae a Akai al **Mini-Visualizador (`88×88 px`)** con malla geodésica low-poly (`IcosahedronGeometry(4, 3)`, 162 vértices) sin cancelar ni interrumpir las tareas ni la voz en curso (ocultando también la ventana grande si estaba abierta).
* **Controles y Memoria del Mini-Visualizador:** No tiene botones `✕` ni `—`; incluye únicamente un tirador de arrastre superior (`• • •`, `#mini-drag-handle`) para moverlo libremente por cualquier monitor (recordando su posición en la sesión). Al hacer clic fuera del tirador, restaura SIEMPRE el Dock Compacto en su Posición Oficial fija sobre el reloj de Windows.
* **Reacción a la Voz y Acumulación en Segundo Plano:** Reacciona en tiempo real a las frecuencias de voz de Akai, no se auto-expande al terminar tareas, acumula `texto_orbe` y `modulo_izquierdo` (mostrando un borde carmesí sutil `.has-pending-cards` cuando hay tarjetas nuevas pendientes), y si se despliega a mitad de locución continúa hablando sin el menor corte de audio.

### 25.2. `[x]` Transparencia Smoked-Glass Real en Ambos Visualizadores (Completado en Spec 012)
* Se parcheó el fragment shader de `UnrealBloomPass.compositeMaterial` (`bloomAlpha` proporcional a la luminancia) y se dejó el núcleo interno 100% hueco (`coreMaterial.opacity = 0.0`, `coreMesh.visible = false`), logrando que tanto el Visualizador Normal (`210×210 px`) como el Mini-Visualizador (`88×88 px`) tengan exactamente la misma transparencia `.smoked-glass` hacia el escritorio que los módulos izquierdo e inferior.

### 25.3. `[x]` Reducción Suave de Brillo (`Bloom`) al Hablar Manteniendo la Dinámica de Color (Completado en Spec 012)
* Se calibraron `bloomPass.strength`, `dynamicBloom` y `toneMappingExposure = 1.0`, eliminando el quemado blanquecino al hablar y conservando intacta la dinámica de frecuencias y el cambio a rojo carmesí puro (`#D60B0B`).

### 25.4. `[x]` Nueva Voz Oficial Femenina de Akai (`fr-FR-VivienneMultilingualNeural`) (Completado en Spec 012)
* Seleccionada tras pruebas auditivas de 18 muestras e integrada en `instant_ack.py` y `core.py` (`fr-FR-VivienneMultilingualNeural`, `rate="+0%"`, `pitch="+0Hz"`), con fallback silencioso automático a `es-ES-ElviraNeural`.

---

## 26. Consolidación de Akai como Aplicación Nativa de Sistema (Hito Pre-v1.0 / v0.1)

> **Estado Actual:** Las secciones **26.1 a 26.5** fueron implementadas y certificadas al 100% en la **Spec 013** (`specs/013-system-integration-and-v1-release/`).

### 26.1. `[x]` Arranque Silencioso en Segundo Plano sin Compilación Cerrada (Zero-Binary Startup) (Completado en Spec 013)
* **Principio Innegociable:** Cero compilación a binarios `.exe` cerrados o congelados (PyInstaller/Nuitka). Todo el código fuente (`src/backend/`, `src/frontend/`, `src/akai_brain/`) se mantiene siempre abierto y modificable en tiempo real.
* **Mecanismo de Ejecución Silenciosa:**
    * Ejecución desacoplada mediante `.venv\Scripts\pythonw.exe src\backend\core.py` (intérprete nativo de Windows GUI que **no crea ninguna ventana de consola negra**, ni siquiera por un milisegundo) con bandera Win32 `CREATE_NO_WINDOW = 0x08000000`.
    * Entrada de inicio automático configurada en el registro del usuario (`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`) o en el directorio de inicio (`%AppData%\Microsoft\Windows\Start Menu\Programs\Startup\`).
    * Al arrancar, Akai entra inmediatamente en modo `STANDBY` (reposo absoluto: ~0% CPU, 0 MB VRAM, 0 FPS) a la espera pasiva de la Wake Word (*"Oye Akai"* / *"Akai"*) o de activación manual desde la bandeja.
    * *(Opcional)* Launcher ultraligero (`Akai.exe` de ~20 KB en la raíz o script runner) cuyo único propósito es despachar la ruta de `pythonw.exe` sin empaquetar código adentro.

### 26.2. `[x]` Integración en la Bandeja del Sistema (Hidden Icons / System Tray) (Completado en Spec 013)
* **Objetivo:** Proveer control permanente y discreto de Akai a través de un icono oficial ubicado en la bandeja del sistema (*hidden icons* / *system tray*).
* **Interacción del Icono:**
    * **Clic / Menú Contextual:**
        * **"Despertar Akai" / "Show Akai" / "Escuchar":** Saca a Akai del reposo (`STANDBY`) y la despliega directamente en estado `LISTENING` (idéntico a haber pronunciado *"Oye Akai"* por voz), lista para recibir instrucciones sin necesidad de hablarle primero.
        * **"Salir de Akai" / "Quit Akai":** Cierre limpio y ordenado de todos los hilos, subprocesos de fondo (Everything daemon, AntigravityDaemon), motor de audio y ventanas PyWebView.
    * **Tooltip Dinámico:** Muestra el estado operativo de Akai al pasar el ratón por encima (ej. *"Akai OS Assistant — En reposo"* / *"Akai — Escuchando"*).
* **Arquitectura Técnica:** Implementación ligera mediante `pystray` o `win32gui` nativo, garantizando consumo residual de memoria y cero bloqueo del loop asíncrono.

### 26.3. `[x]` Acceso Directo Indexado en el Menú Inicio (Start Menu & Windows Search) (Completado en Spec 013)
* **Objetivo:** Permitir que el usuario busque y lance a Akai como cualquier aplicación oficial de Windows (presionando `Windows`, escribiendo *"Akai"* y pulsando `Enter`).
* **Mecanismo Single-Instance:**
    * Creación del acceso directo oficial `%AppData%\Microsoft\Windows\Start Menu\Programs\Akai.lnk` con icono oficial de alta resolución apuntando a `pythonw.exe`.
    * **Comportamiento Inteligente:**
        * Si Akai **ya está ejecutándose en segundo plano**: el acceso directo actúa como un disparador (vía IPC o socket Win32 local) que despierta la ventana y la pasa a `LISTENING` inmediatamente.
        * Si Akai **no está corriendo**: levanta el proceso silencioso en segundo plano y lo aloja en el System Tray.

### 26.4. `[x]` Limpieza de Barra de Tareas y Supresión del Icono de Python (Completado en Spec 013)
* **Problema:** Al desplegarse Akai en pantalla, Windows crea un botón en la barra de tareas con el icono estándar de Python (la serpiente azul y amarilla), ocupando espacio innecesario y restando aspecto de widget nativo.
* **Solución de Barra de Tareas (`ShowInTaskbar = False`):**
    * Configurar `form.ShowInTaskbar = False` en WinForms/PyWebView para todas las ventanas (Dock, Previsualizador, Mini Widget).
    * Al abrirse o minimizarse, Akai **desaparece por completo de la barra de tareas**, comportándose como un verdadero overlay/widget flotante del sistema sin estorbar las aplicaciones abiertas del usuario.
* **Sustitución Total del Icono de Python:**
    * En los puntos donde el sistema operativo requiera mostrar el icono del proceso (menú Alt+Tab, cabeceras Win32 y Administrador de Tareas), se inyectará el icono oficial de Akai mediante `form.Icon = Icon(akai_icon_path)`, erradicando por completo cualquier presencia visual de Python.

### 26.5. `[x]` Soporte de Iconografía Oficial (.ico y PNG de Alta Resolución) (Completado en Spec 013)
* **Especificaciones de Icono:**
    * Icono oficial de aplicación para el acceso directo del Menú Inicio y cabeceras de ventana.
    * Icono adaptado para el System Tray (visibilidad optimizada para 16×16 y 32×32 píxeles con soporte de tema claro/oscuro de Windows).
    * Compatibilidad técnica total: se soportan tanto archivos `.ico` multirresolución nativos (16px a 256px) como imágenes `.png` en alta resolución (512×512 o superior), que un script interno compilará a `.ico` multiformato sin pérdida mediante Pillow.

---

## 27. Auditoría y Trazabilidad de Ideas Iniciales (Decisiones Confirmadas)

### Ideas Ya Completadas, Cubiertas o Descartadas (`[x]`)
* `[x]` **#1. LLM conversacional que solo busque archivos cuando se requiera:** Logrado en Specs 002, 007 y 009.
* `[x]` **#2. Búsqueda MFT, listado, metadata y eliminación con confirmación a Papelera:** Logrado en Specs 001, 006, 007 y 011 (`akai-search-mft`, `akai-safe-recycle`).
* `[x]` **#3. Interfaz con visualizador a la derecha y panel de opciones a la izquierda:** Logrado y perfeccionado con el Dock Compacto + Previsualizador Izquierdo + Ventana Grande Desplegada (Spec 008).
* `[x]` **#4. Delimitar bien el contexto del agente:** Logrado al 100% con el aislamiento cognitivo en `src/akai_brain/` y su `AGENTS.md` propio (Spec 011).
* `[x]` **#5. Cambiar la Wake Word por "Akai":** Logrado al 100% con el modelo personalizado `models/oye_akai.onnx` entrenado con la voz real del usuario para *"Oye Akai"* y *"Akai"* (Spec 010).
* `[x]` **#6. Abrir Programas Oficialmente Reconocidos por Windows:** Logrado en Spec 011 con la skill `akai-os-control` (`scripts/launch_app.py`), indexando `Start Menu` (`%ProgramData%`, `%AppData%`) y `Get-StartApps` con desambiguación en tarjetas `[1]`, `[2]`.
* `[x]` **#8. Modo ventana con F11 y posición entre sesiones:** Descartado/Superado. Con el modo flotante actual (Spec 008) ya no se usa pantalla completa bloqueante, y se prefiere que al iniciar una nueva sesión siempre aparezca en su posición predeterminada limpia.
* `[x]` **#9. Comando para cerrar/reposar el programa:** Logrado con comandos de voz de Standby, botón `✕` y cierre de emergencia con `Escape` (Spec 008).
* `[x]` **#10. Comandos por voz para cambiar de modo ("modo web", "modo búsqueda"):** Superado; el cerebro agéntico detecta la intención automáticamente sin obligar al usuario a cambiar de modo manualmente.
* `[x]` **#11. Analizar imágenes, PDFs y archivos (ej. renombrar wallpapers según su contenido visual):** Ya funciona de forma 100% nativa y automática gracias a las herramientas multimodales integradas en Antigravity (`view_file`), sin necesidad de desarrollo adicional.
* `[x]` **#12 y #14. Conectar servicios web y alternativa a Google Home:** Contemplado dentro de la **Sección 24.4 (Ecosistema MCP Propio de Akai)**.
* `[x]` **#13. Archivo de contexto personal que Akai pueda leer y modificar:** Logrado y perfeccionado con `src/akai_brain/long_term_memory.json` y la skill `akai-ltm-memory` (Specs 005, 007 y 011).
* `[x]` **#15. Conexión Móvil con Akai de Escritorio:** Promovida formalmente a la **Sección 21** del roadmap (planificada tras el modo Full-Duplex y antes del Framework Multi-Agente).
* `[x]` **#16. Búsquedas menos rígidas apoyadas en el contexto de la conversación:** Logrado gracias a la sesión continua de Antigravity y el puente de 10 intercambios en frío (`last_session_context.json`, Spec 011).
* `[x]` **Saneamiento de secciones legadas (antiguas 17, 18 y 20 — Idea #4):** Retiradas por quedar superadas por la arquitectura actual (`skills/`, servidor MCP `magichome-lighting`, PowerShell nativo en Spec 016 y `akai-screen-view` en Spec 017); los micro-requisitos vigentes de hardware/SO (brillo y apagado de pantallas) quedaron rescatados en la **Sección 19**.
* `[x]` **Conmutadores rápidos de Wi-Fi / Bluetooth (Descartado):** Retirado del roadmap por decisión de producto; Akai se asume dependiente de conexión a internet (por lo que un toggle de Wi-Fi no aplica en operación normal) y la desactivación de Bluetooth no aporta valor prioritario frente a la gestión de **planes de energía de Windows** (añadida como idea futura en la **Sección 19**).

---

### Ideas Aprobadas e Implementadas en el Roadmap (`[x]`)

#### 27.2. `[x]` Pausa Inteligente cuando Otra Aplicación Usa el Micrófono (`Mic-In-Use Lock` — Completado — Spec 027, `9/9 PASA`)
* **Objetivo:** En lugar de apagar a Akai por procesos pesados, hacer que **no escuche pasivamente cuando otra aplicación esté utilizando el micrófono en ese momento** (por ejemplo, al estar hablando por **Discord**, en una llamada o en el chat de voz de un juego).
* **Solución implementada (`specs/027-mic-in-use-lock/`):** Monitor ligero nativo con Windows Core Audio API (`IMMDeviceEnumerator -> IAudioSessionManager2 -> IAudioSessionControl2` vía `ctypes` puro, `p50=5.06–5.76 ms`, `0` dependencias nuevas, auto-exclusión por `os.getpid()` + `IsSystemSoundsSession()` y lista configurable `mic_in_use_lock_exclusions`), cierre/reapertura serializada del stream de `OpenWakeWord` en `AudioEngine` (`438.0 ms` pausa / `256.3 ms` reanudación / `0.0%` CPU / `0.0 MB` VRAM) respetando turnos activos y despertar manual `--wake`, más interruptor paginado **`Auto-pausa micro`** en `#settings-module` (`210 × 212 px`, `#right-column` `531 px`, máx. 3 filas/página con puntitos, flechas condicionales y rueda del ratón) con persistencia en `config.json` (`tray_manager.py` y `requirements.txt` intactos).

#### 27.3. `[x]` Auto-Pausa / Atenuación Multimedia Durante Locución y Procesamiento (`Media Auto-Pause & Ducking` — Completado — Spec 028, `8/8 PASA`)
* **Objetivo:** Detectar si el sistema operativo está reproduciendo audio activo (música en Spotify, videos de YouTube, podcasts o reproductores multimedia) y poner en pausa automáticamente la reproducción al momento de procesar o comenzar a hablar, reanudándola suavemente al terminar la locución (o aplicar *audio ducking* temporal).
* **Solución implementada (`specs/028-media-auto-pause-ducking/`):** Controlador híbrido nativo en `src/backend/media_controller.py` (`0` deps nuevas, `~0%` CPU en reposo) que combina pausa selectiva **WinRT GSMTC** (`PlaybackStatus == 4`, reanudando solo sesiones retenidas que sigan en `Paused == 5`, `~51–54 ms`) con fallback *Audio Ducking* al **`15%`** sobre Core Audio `eRender` (`ctypes`, `ISimpleAudioVolume` + `IAudioMeterInformation` `peak > 0.0002`, fade-in `~300 ms`, `~21–22 ms`), excluyendo el árbol PID de Akai (`msedgewebview2.exe`), `IsSystemSoundsSession()` y hosts DSP (`fxsound`/`rainmeter`/`voicemeeter`). Conectado por eventos en `src/backend/core.py` con doble ciclo (`LISTENING` + `ack` -> libera en `THINKING` / sin-`ack` -> re-retiene en `SPEAKING` final -> conserva en `espera_respuesta` / libera al terminar, cubriendo también `Replay`, `startup`, `onboarding`, `timeout` y `Standby`) y control unificado `#auto-pause-control` (`26 px`) en Página 2 (`[⏸] Auto-pausa` a la izquierda + switches `[🎤]` y `[🔊]` a la derecha, `tray_manager.py` y `requirements.txt` intactos).

---

