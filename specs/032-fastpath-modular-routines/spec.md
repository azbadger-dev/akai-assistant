# Spec 032 — Saneamiento Total de Datos Personales, Fast-Path Router Modular y Motor de Rutinas Dinámicas (`0 Tokens`)

Estado: Validada (Fase 3 completada — lista para Arquitectura)  
Sección de Roadmap cubierta: **Sección 12 (12.1 + 12.2)**  
Clasificación SDD: **Nivel 3 (`/sdd-team`)** — Multi-Subsistema (`fast_path_router`, `bootstrap`, `magichome_mcp`, `akai_brain`, `skills`, `core/IPC`, `UI #settings-module`, `qa_baseline`)

---

## 1. Motivación y Contexto

Tras consolidar el enrutador local determinista **Fast-Path (`src/backend/fast_path_router.py`)**, el sistema de auto-bootstrap por blueprints (`src/backend/bootstrap.py`), el servidor MCP local **Magic Home (`src/akai_brain/magichome_mcp/`)** y la suite unitaria base (**Spec 031**), el sistema funciona con alta velocidad local, pero conserva acoplamientos directos a preferencias y entorno personal del desarrollador dentro del código fuente versionado en Git:

1. **Datos personales y preferencias hardcodeadas en código fuente:**
   - `src/backend/fast_path_router.py` define en Python diccionarios estáticos (`HOMOPHONES_DICT`, `APP_VOICE_PHRASES`, `APP_DISPLAY_NAMES`, `NATIVE_SYSTEM_APPS`), frases fijas de escenas (`LIGHTING_SCENE_VOICE_PHRASES`), regex y ramas rígidas para dispositivos específicos (`_MONITOR_TARGET_RE`, `_CAMA_TARGET_RE`, `_AUTONOMOUS_LIGHTING_RE`, `"monitor"`, `"cama"`) y una evaluación fija de todos los dominios sin conmutadores modulares.
   - `src/akai_brain/AGENTS.md` contiene una ruta personal hardcodeada (`D:\Proyectos`), referencias rígidas a dispositivos (`monitor`, `cama`) y descripciones estáticas de escenas personales como si fueran fijas de sistema.
   - `src/akai_brain/magichome_mcp/` (`server.py`, `scenes.py`) y `src/akai_brain/.agents/skills/akai-os-control/scripts/launch_app.py` (y `system_info.py` si contiene referencias duplicadas) mantienen definiciones o fallbacks personales duplicados en lugar de consumir una única fuente de verdad dinámica.
2. **Falta de modularidad y control en tiempo real:**
   - El usuario no puede habilitar o deshabilitar dominios individuales del Fast-Path (`apps`, `datetime`, `weather`, `telemetry`, `lighting`, `routines`) desde la interfaz ni por voz sin editar código Python.
3. **Ausencia de rutinas multi-paso y auto-registro seguro en `0 tokens`:**
   - Acciones locales repetitivas (ej. abrir un conjunto de aplicaciones, archivos y URLs, o combinar una escena de luz con el entorno de trabajo) consumen tokens LLM cada vez o requieren scripts ad-hoc.
   - No existe un *harness* determinista ni una skill oficial cerrada que permita registrar aplicaciones nuevas o rutinas declarativas validando esquema, evitando colisiones y pre-generando audios de confirmación de latencia ~0 ms.

El objetivo de la **Spec 032** es **desacoplar al 100%** los datos personales y de entorno del código fuente hacia configuraciones externas ignoradas en Git (`src/akai_brain/fast_path_config.json`) inicializadas por blueprint neutro (`blueprints/fast_path_config.blueprint.json`), preservando **paridad funcional del 100%** en el entorno local actual, y construir sobre ese cimiento el **Motor de Rutinas Dinámicas**, la skill cerrada **`akai-fastpath-manager`** y la **pre-síntesis MP3 en `assets/cached_fastpath/`**.

---

## 2. Alcance, Exclusiones y Elementos Preservados

### 2.1. En Alcance (In-Scope)

#### Frente A — 12.1: Saneamiento de Código Fuente, Configuración Externa y Modularidad
1. **Archivo de configuración dinámica y Blueprint universal:**
   - Nuevo archivo dinámico local `src/akai_brain/fast_path_config.json` (ignorado en Git).
   - Nuevo blueprint neutro `blueprints/fast_path_config.blueprint.json` con apps estándar universales de Windows (`Chrome`, `Spotify`, `Discord`, `Code`, `Notepad`, `Calculator`, `Paint`, `Task Manager`, `Explorer`, `PowerShell`/`Terminal`), sin apps personales específicas (ej. sin `Warp` ni `Samsung Notes`) y con `lighting_aliases` / `lighting_scene_phrases` neutros o vacíos.
   - Registro en `BLUEPRINT_MANIFEST` dentro de `src/backend/bootstrap.py` para materialización automática, migración no destructiva de claves faltantes y recuperación `.corrupt.bak`.
   - Paridad local del 100% en la máquina actual (`AzDesktop`): `src/akai_brain/fast_path_config.json` preservará todos los homófonos, frases vocales, nombres visibles, apps nativas/sistema, dispositivos de iluminación (`monitor`/`barra`, `cama`/`cabecera`) y escenas (`modo_normal`, `modo_cine`, `modo_akai`, `modo_calido`, `modo_2022`) vigentes.
2. **Deshardcodeo y recarga en caliente en `src/backend/fast_path_router.py`:**
   - Mover `HOMOPHONES_DICT`, `APP_VOICE_PHRASES`, `APP_DISPLAY_NAMES`, `NATIVE_SYSTEM_APPS`, `LIGHTING_SCENE_VOICE_PHRASES`, alias/targets de dispositivos de luz (`lighting_aliases` / regex dinámicas por dispositivo) y `enabled_modules` (`apps`, `datetime`, `weather`, `telemetry`, `lighting`, `routines`) hacia `fast_path_config.json`.
   - Mantener intacto `StartMenuAppIndexer` como base universal de descubrimiento de accesos directos del Menú Inicio.
   - Implementar caché en RAM y recarga en caliente por `mtime` (`reload_if_changed()`, `< 5 ms` CPU) con recompilación perezosa de patrones cuando cambie el archivo.
3. **Auditoría y saneamiento en Cerebro, MCP y Skills:**
   - `src/akai_brain/AGENTS.md`: eliminar la ruta personal `D:\Proyectos`, sustituir ejemplos rígidos de dispositivos (`monitor`/`cama`) y escenas personales fijas por instrucciones neutras/dinámicas que referencien `lighting_devices.json` y `lighting_scenes.json` como única fuente de verdad, y registrar la nueva skill oficial `akai-fastpath-manager`.
   - `src/akai_brain/magichome_mcp/` (`server.py`, `scenes.py`): eliminar fallbacks obligatorios con escenas o dispositivos personales hardcodeados en código fuente; operar exclusivamente sobre `lighting_devices.json` y `lighting_scenes.json`.
   - `src/akai_brain/.agents/skills/akai-os-control/scripts/launch_app.py` (y `system_info.py` si aplica): unificar la lectura de alias/apps desde `fast_path_config.json` para eliminar listas duplicadas.
4. **Higiene Git y Privacidad (`tools/qa_baseline.py` + `.gitignore`):**
   - Ignorar `src/akai_brain/fast_path_config.json`, archivos `.bak` asociados y `assets/cached_fastpath/` en `.gitignore`.
   - Actualizar `tools/qa_baseline.py` para verificar la privacidad estática y la ausencia de estos archivos personales en el índice Git.
5. **Control UI (`#settings-module` Página 3) + IPC (`core.py`):**
   - Exponer métodos IPC seguros vía `pywebview.api` para consultar y conmutar `enabled_modules`, así como consultar el resumen/estado de rutinas y entradas configuradas.
   - Incorporar una **Página 3** en `#settings-module` respetando estrictamente la estética *Flat Matte Dark Surface Elevation*, la *Regla del Rojo Puro*, animaciones GPU cero-parpadeo y la ausencia total de inputs de texto conversacional.

#### Frente B — 12.2: Motor de Rutinas Dinámicas, Skill Cerrada y Pre-Síntesis MP3
1. **Motor de Rutinas Multi-Paso en `0 Tokens` (`< 150 ms` para disparo/inicio):**
   - Evaluación de disparadores declarativos definidos en `fast_path_config.json` dentro de `FastPathRouter`.
   - Ejecución secuencial segura sobre una **lista blanca cerrada** de tipos de paso: `app`, `file`, `url`, `scene` (y pausa corta segura opcional acotada), prohibiendo `shell=True` y ejecución de comandos arbitrarios, con tope máximo de pasos por rutina y manejo seguro de fallos parciales.
2. **Skill Oficial Cerrada `akai-fastpath-manager`:**
   - Ubicada en `src/akai_brain/.agents/skills/akai-fastpath-manager/` (`SKILL.md` + script CLI determinista).
   - Operaciones estrictamente acotadas y validadas: `add_app`, `add_routine`, `remove_entry`, `list_entries`, `toggle_module`, `validate`.
   - Auto-descubrimiento de apps instaladas vía `StartMenuAppIndexer` / UWP `AppUserModelId` / Menú Inicio, validación estricta de esquema, bloqueo de colisiones y de disparadores demasiado cortos/genéricos (`"abre"`, `"trabajo"`, `"ver"`, etc.), escritura atómica y respaldo `.bak`.
3. **Pre-Cacheo Automático de Audio de Confirmación (`assets/cached_fastpath/`):**
   - Al registrar una app o rutina mediante la skill, pre-sintetizar el MP3 de confirmación con `edge_tts` (`es-CL-CatalinaNeural`, con fallback `es-MX-DaliaNeural` / flujo TTS normal si falla la red), almacenándolo en `assets/cached_fastpath/` con cuota máxima / política de evicción LRU y limpieza al eliminar entradas.

### 2.2. Fuera de Alcance (Out-of-Scope)
- Wizard interactivo de **Onboarding Inicial**, migración multi-usuario completa, instalación guiada de dependencias o empaquetado portátil (reservados para **Sección 13**).
- Generación o mutación automática de código Python en tiempo de ejecución (*zero self-modifying code*).
- Ejecución de comandos arbitrarios de PowerShell/CMD/Bash como pasos de una rutina declarativa.
- Edición libre de rutinas o creación manual de macros mediante campos de texto dentro de la UI PyWebView (la creación/edición conversacional ocurre por voz vía `akai-fastpath-manager` o edición declarativa del JSON; la UI ofrece conmutación y visualización/estado).
- Cambios en el `AppUserModelID` técnico de la aplicación (`azbadger.akai.assistant.v1`), para no romper el anclaje en la barra de tareas de Windows.

### 2.3. Elementos Preservados (No Regresión)
- `src/backend/tray_manager.py` y `requirements.txt` intactos (`0` dependencias nuevas).
- Arquitectura híbrida Python + PyWebView, motor OpenWakeWord + Edge-TTS (`Catalina -> Dalia`), y contrato JSON estricto de 4 campos (`voz`, `texto_orbe`, `modulo_izquierdo`, `espera_respuesta`).
- Comportamiento funcional actual en `AzDesktop` (paridad del 100% en reconocimiento de apps, homófonos, iluminación Magic Home TCP 5577, fecha/hora, clima y telemetría).

---

## 3. Usuarios e Historias de Usuario

- **Usuario Actual (AzDesktop / Power User):**
  - *Como usuario actual de Akai*, quiero que todas mis aplicaciones, homófonos, luces (`monitor`, `cama`) y escenas (`modo_normal`, `modo_cine`, `modo_akai`, `modo_calido`, `modo_2022`) sigan funcionando exactamente igual tras la refactorización, para no perder productividad ni hábitos previos.
  - *Como usuario*, quiero crear por voz rutinas multi-paso (ej. *"Akai, crea una rutina llamada entorno de desarrollo que abra VS Code, Chrome y mi proyecto"*) y ejecutarlas después en menos de 150 ms y `0` tokens, para agilizar mi flujo diario sin esperar al LLM.
  - *Como usuario*, quiero activar o desactivar módulos específicos del Fast-Path (ej. apagar `lighting` o `telemetry`) desde el panel de Configuración o por voz sin reiniciar Akai.
- **Usuario Nuevo / Instalación Limpia (Portabilidad):**
  - *Como usuario nuevo en otra PC con Windows*, quiero que Akai arranque con una configuración neutra y universal basada en las aplicaciones estándar que tengo instaladas, sin heredar rutas (`D:\Proyectos`), dispositivos (`cama`/`monitor`) ni aplicaciones privadas de otro usuario.
- **Agente / Desarrollador SDD:**
  - *Como mantenedor del repositorio*, quiero que el código fuente en Git esté 100% libre de datos personales y que `qa_baseline.py` verifique automáticamente que ningún archivo de configuración personal o caché de audio se filtre en un commit.

---

## 4. Requerimientos Funcionales (Formato EARS)

### 4.1. Configuración Externa, Blueprints y Paridad (12.1)

- **RF-01 (Materialización y Migración No Destructiva):**
  - `WHEN` Akai ejecute el arranque en `src/backend/bootstrap.py`, `THE SYSTEM SHALL` verificar la existencia de `src/akai_brain/fast_path_config.json` y, si no existe, materializarlo atómicamente desde `blueprints/fast_path_config.blueprint.json`.
  - `WHILE` `src/akai_brain/fast_path_config.json` exista en el entorno local, `THE SYSTEM SHALL` migrar únicamente las claves estructurales nuevas faltantes sin sobrescribir ni borrar los alias, módulos, dispositivos o rutinas personalizadas del usuario, aplicando recuperación `.corrupt.bak` si el archivo JSON estuviera corrupto.

- **RF-02 (Blueprint Neutro vs. Paridad Local 100%):**
  - `WHERE` el archivo sea `blueprints/fast_path_config.blueprint.json` versionado en Git, `THE SYSTEM SHALL` contener exclusivamente un esquema limpio y universal con aplicaciones estándar comunes (`Chrome`, `Spotify`, `Discord`, `Code`, `Notepad`, `Calculator`, `Paint`, `Task Manager`, `Explorer`, `PowerShell`), sin aplicaciones personales ni alias/escenas de iluminación particulares.
  - `WHERE` el entorno sea la instalación local actual del desarrollador, `THE SYSTEM SHALL` preservar en `src/akai_brain/fast_path_config.json` la paridad del 100% con los `HOMOPHONES_DICT`, `APP_VOICE_PHRASES`, `APP_DISPLAY_NAMES`, `NATIVE_SYSTEM_APPS`, `LIGHTING_SCENE_VOICE_PHRASES`, alias de iluminación (`monitor`/`barra`, `cama`/`cabecera`) y escenas (`modo_normal`, `modo_cine`, `modo_akai`, `modo_calido`, `modo_2022`) existentes antes de esta spec.

- **RF-03 (Deshardcodeo de `fast_path_router.py`):**
  - `WHEN` `FastPathRouter` evalúe solicitudes de lanzamiento de aplicaciones o control de iluminación, `THE SYSTEM SHALL` resolver homófonos, nombres visibles, frases vocales, ejecutables nativos de respaldo, frases de escenas y alias de dispositivos de luz exclusivamente desde la configuración cargada de `fast_path_config.json` y el índice dinámico `StartMenuAppIndexer` / `lighting_devices.json` / `lighting_scenes.json`, eliminando diccionarios y regex personales hardcodeadas en Python.
  - `IF` un dispositivo de iluminación no existe en `lighting_devices.json` o `lighting_aliases`, `THE SYSTEM SHALL` evitar emitir referencias rígidas a dispositivos ajenos (como `"monitor"` o `"cama"`) y responder usando nombres genéricos o los dispositivos realmente definidos en la configuración activa.

- **RF-04 (Saneamiento de `AGENTS.md`, `magichome_mcp` y `akai-os-control`):**
  - `WHERE` existan instrucciones en `src/akai_brain/AGENTS.md`, `THE SYSTEM SHALL` eliminar la ruta personal `D:\Proyectos`, sustituir referencias fijas a `monitor`/`cama` y escenas personales como reglas rígidas por directivas dinámicas referidas a `lighting_devices.json` y `lighting_scenes.json`, y documentar la skill `akai-fastpath-manager` (conservando intacto el `AppUserModelID` técnico `azbadger.akai.assistant.v1`).
  - `WHERE` operen `src/akai_brain/magichome_mcp/server.py` y `scenes.py`, `THE SYSTEM SHALL` utilizar `lighting_devices.json` y `lighting_scenes.json` como única fuente de verdad, eliminando fallbacks obligatorios en código fuente que inyecten dispositivos o escenas personales hardcodeadas.
  - `WHEN` `src/akai_brain/.agents/skills/akai-os-control/scripts/launch_app.py` (y `system_info.py` si contiene mapeos de apps) necesite resolver alias o aplicaciones configuradas, `THE SYSTEM SHALL` consultar `src/akai_brain/fast_path_config.json` como fuente única compartida sin mantener listas paralelas hardcodeadas.

### 4.2. Router Modular y Recarga en Caliente (12.1)

- **RF-05 (Conmutación Modular de Dominios):**
  - `WHILE` `FastPathRouter` procese un comando verbal, `THE SYSTEM SHALL` consultar el mapa `enabled_modules` (`apps`, `datetime`, `weather`, `telemetry`, `lighting`, `routines`) antes de evaluar cada dominio.
  - `IF` un módulo se encuentra deshabilitado (`false`) en `enabled_modules`, `THE SYSTEM SHALL` omitir la evaluación Fast-Path de ese dominio y delegar el turno de forma transparente (retornando `None` si ningún otro módulo activo coincide) para que continúe el flujo normal del asistente.

- **RF-06 (Recarga en Caliente por `mtime`):**
  - `WHEN` se evalúe una orden en `FastPathRouter` o se consulte su configuración, `THE SYSTEM SHALL` verificar el `mtime` de `src/akai_brain/fast_path_config.json` mediante `reload_if_changed()` de forma *thread-safe*.
  - `IF` el `mtime` no ha cambiado, `THE SYSTEM SHALL` reutilizar las estructuras y expresiones regulares precompiladas en RAM con un costo `< 5 ms` de CPU.
  - `IF` el `mtime` cambió, `THE SYSTEM SHALL` recargar y validar el archivo al instante y recompilar únicamente en ese evento las regex/tablas en memoria, conservando la última configuración válida en RAM (y registrando el fallo en `logs/akai.log`) si el nuevo archivo presentara un error de sintaxis JSON.

### 4.3. Control en UI (`#settings-module` Página 3) e IPC (12.1)

- **RF-07 (API IPC de Configuración Fast-Path):**
  - `WHEN` la interfaz PyWebView solicite consultar o modificar la configuración modular vía `pywebview.api` (`src/backend/core.py`), `THE SYSTEM SHALL` exponer métodos deterministas para leer el estado de `enabled_modules`, alternar un módulo concreto (persistiendo atómicamente en `fast_path_config.json`) y obtener el listado resumido de rutinas y apps personalizadas registradas.

- **RF-08 (Página 3 de `#settings-module`):**
  - `WHEN` el usuario navegue a la Página 3 (`data-page="2"`) dentro de `#settings-module` (`210×212 px`), `THE SYSTEM SHALL` presentar exactamente **3 filas** manteniendo el layout compacto: **2 filas de switches iconográficos (3 módulos por fila, estilo `#auto-pause-control`)** para conmutar `apps`, `datetime`, `weather`, `telemetry`, `lighting` y `routines`, más **1 fila de resumen/estado de rutinas activas**, conservando estrictamente el diseño *Flat Matte Dark Surface Elevation*, la *Regla del Rojo Puro*, animaciones GPU cero-parpadeo, cero campos de texto conversacional y sin alterar `src/backend/tray_manager.py`.
  - `WHEN` el usuario alterne un módulo desde la Página 3 (o por voz mediante `akai-fastpath-manager`), `THE SYSTEM SHALL` reflejar el cambio en caliente tanto en `FastPathRouter` como en el estado visual de la UI sin requerir reinicio de Akai.

### 4.4. Motor de Rutinas Dinámicas Multi-Paso (12.2)

- **RF-09 (Evaluación, Precedencia y Disparo en `0 Tokens`):**
  - `WHEN` el texto normalizado del usuario coincida con el disparador (`trigger`) o alias configurado de una rutina habilitada y el módulo `routines` esté activo, `THE SYSTEM SHALL` otorgar **precedencia absoluta al dominio `routines`** sobre `apps` y `lighting`, interceptar la orden en `FastPathRouter` sin invocar al LLM (`0` tokens) e iniciar la ejecución de sus pasos y respuesta de confirmación en `< 150 ms` percibidos.

- **RF-10 (Lista Blanca Cerrada de Pasos y Límites de Seguridad):**
  - `WHILE` el motor procese los pasos declarativos de una rutina, `THE SYSTEM SHALL` admitir únicamente los tipos de paso en lista blanca cerrada:
    1. `app`: lanzamiento de aplicación registrada o indexada (sin `shell=True`).
    2. `file`: apertura segura de archivo o carpeta local existente mediante API nativa del SO (`os.startfile` / lanzador seguro sin shell).
    3. `url`: apertura de URL con esquema estrictamente validado (`http://` o `https://`).
    4. `scene`: activación de escena registrada en `lighting_scenes.json` mediante `SceneManager`.
    5. `wait`: pausa corta segura acotada entre `100` y `3000 ms` (ejecutada en el hilo asíncrono de la rutina sin bloquear PyWebView ni el audio).
  - `THE SYSTEM SHALL` rechazar cualquier paso fuera de la lista blanca o con parámetros inseguros (ej. `javascript:`, `file://` malicioso, `wait` fuera de rango, scripts arbitrarios o `shell=True`) y aplicar un límite máximo explícito de **8 pasos por rutina**.

- **RF-11 (Tolerancia a Fallos Parciales en Rutinas):**
  - `IF` un paso individual de una rutina falla durante la ejecución (ej. archivo movido/inexistente, aplicación no instalada o foco TCP 5577 desconectado), `THE SYSTEM SHALL` registrar el incidente en `logs/akai.log`, continuar ejecutando el resto de pasos válidos de la rutina sin abortar la cadena completa ni emitir ventanas de error del sistema operativo, y reflejar de forma sutil en `voz`/`texto_orbe` si hubo pasos omitidos o completados parcialmente.

### 4.5. Skill Oficial Cerrada `akai-fastpath-manager` (12.2)

- **RF-12 (Operaciones Deterministas Validadas):**
  - `WHEN` el cerebro invoque la skill `src/akai_brain/.agents/skills/akai-fastpath-manager/`, `THE SYSTEM SHALL` ejecutar únicamente un script CLI determinista con las acciones cerradas: `add_app`, `add_routine`, `remove_entry`, `list_entries`, `toggle_module` y `validate`.
  - `THE SYSTEM SHALL` prohibir que la skill o el router escriban, parcheen o generen código Python en tiempo de ejecución; toda mutación deberá realizarse exclusivamente sobre datos estructurados de `src/akai_brain/fast_path_config.json`.

- **RF-13 (Auto-Descubrimiento, Anti-Colisión y Escritura Atómica):**
  - `WHEN` se ejecute `add_app`, `THE SYSTEM SHALL` resolver automáticamente el objetivo consultando `StartMenuAppIndexer`, aplicaciones UWP (`AppUserModelId`) o ejecutables conocidos del Menú Inicio/sistema, y generar/validar sus alias y frase de confirmación.
  - `WHEN` se ejecute `add_app` o `add_routine`, `THE SYSTEM SHALL` validar el esquema completo (máx. `8` pasos por rutina; triggers/alias de longitud `>= 4` caracteres y fuera de la lista negra de verbos/palabras genéricas como `"abre"`, `"abrir"`, `"pon"`, `"trabajo"`, `"ver"`, `"haz"`, `"ejecuta"`, `"akai"`, artículos sueltos, etc.), **bloquear por defecto colisiones con disparadores/alias existentes salvo flag `--force` explícito**, y ejecutar una escritura atómica en `fast_path_config.json` creando un respaldo `.bak` antes de reemplazar el archivo activo.

### 4.6. Pre-Síntesis MP3 y Gestión de Caché (`assets/cached_fastpath/`) (12.2)

- **RF-14 (Pre-Generación Automática y Reproducción Zero-Latency):**
  - `WHEN` `akai-fastpath-manager` registre exitosamente una nueva app o rutina mediante `add_app` o `add_routine`, `THE SYSTEM SHALL` pre-sintetizar automáticamente el audio MP3 de su frase de confirmación usando `edge_tts` (`es-CL-CatalinaNeural`, con fallback `es-MX-DaliaNeural`) en `assets/cached_fastpath/`.
  - `IF` ocurre un fallo de red o timeout de `edge_tts` durante el registro, `THE SYSTEM SHALL` completar el registro de la entrada en `fast_path_config.json` sin bloquear ni fallar la operación, dejando constancia en logs para que la ejecución use el flujo TTS normal como fallback.
  - `WHEN` `FastPathRouter` ejecute una app o rutina con audio pre-cacheado válido en `assets/cached_fastpath/`, `THE SYSTEM SHALL` priorizar la reproducción directa del MP3 cacheado (`~0 ms` de latencia de síntesis), y al eliminar una entrada (`remove_entry`) o superar la cuota máxima de caché (**`50` archivos o `10 MB`**), `THE SYSTEM SHALL` eliminar el MP3 huérfano o evictar entradas antiguas mediante política LRU.

---

## 5. Requisitos No Funcionales y Seguridad

1. **RNF-01 (Rendimiento y Zero-Bloatware):**
   - Evaluación Fast-Path + verificación `mtime`: `< 5 ms` CPU.
   - Inicio de respuesta + disparo de rutina multi-paso: `< 150 ms` percibidos.
   - Consumo de CPU en reposo: `~0%` (sin hilos *polling* continuos para vigilar `fast_path_config.json`; la verificación de `mtime` ocurre bajo demanda o por evento IPC).
   - Cero dependencias nuevas en `requirements.txt`.
2. **RNF-02 (Seguridad de Ejecución):**
   - Prohibición estricta de `subprocess(..., shell=True)` en lanzamiento de apps y pasos de rutinas.
   - Validación estricta de tipos de paso (`app`, `file`, `url`, `scene`, y `wait` si aplica), longitud de strings y límites máximos de pasos por rutina y longitud máxima de archivos/URLs.
   - Prohibición absoluta de código autogenerado o evaluación dinámica (`eval`, `exec`).
3. **RNF-03 (Integridad de Datos y Atomicidad):**
   - Toda escritura programática sobre `fast_path_config.json` (desde `bootstrap.py`, `core.py` IPC o `akai-fastpath-manager`) deberá usar escritura temporal + `os.replace()` atómico bajo lock y respaldo `.bak` (o `.corrupt.bak` en recuperación).
4. **RNF-04 (Privacidad e Higiene Git):**
   - `src/akai_brain/fast_path_config.json`, `*.bak` locales y `assets/cached_fastpath/` deben estar en `.gitignore` y auditados por `tools/qa_baseline.py` para impedir la filtración de rutas personales, nombres de apps privadas o audios locales al repositorio.
5. **RNF-05 (Tolerancia a Fallos Silenciosa):**
   - Cualquier error de parseo JSON, fallo de un paso en rutina, error de `edge_tts` o ausencia de archivo debe registrarse silenciosamente en `logs/akai.log` sin mostrar cuadros de diálogo nativos de Windows ni bloquear el hilo principal de PyWebView.
6. **RNF-06 (Estabilidad Visual y Diseño UI):**
   - La Página 3 de `#settings-module` debe cumplir al 100% `docs/constitution.md` §4 (Flat Matte Dark, Rule of Pure Red, GPU compositing `transform`/`opacity` sin parpadeo DWM).
7. **RNF-07 (Verificabilidad Determinista):**
   - Toda la lógica pura nueva (carga/recarga `mtime`, módulos conmutables, resolución dinámica de iluminación/rutinas, validaciones de `akai-fastpath-manager`, política LRU y migración en `bootstrap.py`) deberá quedar cubierta por pruebas unitarias estándar (`unittest`) ejecutables vía `tools/qa_baseline.py --all` sin red ni efectos secundarios en el workspace real.

---

## 6. Esquema Conceptual y Contratos

### 6.1. Esquema Conceptual de `src/akai_brain/fast_path_config.json`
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
    "homophones": { "<alias_normalizado>": "<CanonicalAppName>" },
    "display_names": { "<CanonicalAppName>": "<Nombre Amigable TTS>" },
    "voice_phrases": { "<CanonicalAppName>": "<Frase de confirmación TTS>" },
    "native_system_apps": { "<CanonicalAppName>": "<ejecutable.exe>" },
    "custom_apps": {
      "<CanonicalAppName>": {
        "target": "<ruta_exe | AppUserModelId | StartMenuName>",
        "launch_type": "path | uwp | start_menu",
        "voice_phrase": "<Frase de confirmación>",
        "cached_audio": "<nombre_archivo.mp3 | null>"
      }
    }
  },
  "lighting": {
    "device_aliases": {
      "<device_key_en_lighting_devices>": ["<alias_1>", "<alias_2>"]
    },
    "scene_voice_phrases": {
      "<scene_key>": "<Frase de confirmación TTS>"
    }
  },
  "routines": {
    "<routine_id>": {
      "name": "<Nombre legible>",
      "triggers": ["<disparador principal>", "<alias opcional>"],
      "enabled": true,
      "voice_phrase": "<Frase de confirmación>",
      "cached_audio": "<nombre_archivo.mp3 | null>",
      "steps": [
        { "type": "app", "target": "<CanonicalAppName>" },
        { "type": "file", "target": "<ruta_absoluta_archivo_o_carpeta>" },
        { "type": "url", "target": "https://..." },
        { "type": "scene", "target": "<scene_key>" },
        { "type": "wait", "ms": 500 }
      ]
    }
  }
}
```
*(Nota: El blueprint `blueprints/fast_path_config.blueprint.json` usa exactamente este esquema con `lighting.device_aliases: {}`, `lighting.scene_voice_phrases: {}`, `apps.custom_apps: {}`, `routines: {}`, y únicamente las apps estándar universales).*

### 6.2. Contrato Conceptual de `akai-fastpath-manager`
- `--action validate`: valida sintaxis, esquema, tipos de paso, triggers y colisiones.
- `--action list_entries [--kind apps|routines|modules|all]`: retorna JSON estructurado con módulos activos, apps y rutinas configuradas.
- `--action toggle_module --module <nombre> --enabled <true|false>`: activa/desactiva un módulo en `enabled_modules`.
- `--action add_app --name <Nombre> --aliases "<a1,a2>" [--target <ruta|aumid>] [--voice "<frase>"] [--force]`: auto-descubre vía `StartMenuAppIndexer` / UWP si no se provee `--target`, valida anti-colisión (bloqueo estricto por defecto; reemplazo con `--force`), escribe atómicamente + `.bak` y pre-sintetiza MP3 en `assets/cached_fastpath/`.
- `--action add_routine --id <id> --name "<Nombre>" --triggers "<t1,t2>" --steps '<json_steps>' [--voice "<frase>"] [--force]`: valida lista blanca de pasos (`app`, `file`, `url`, `scene`, `wait` 100–3000 ms), límite máximo de `8` pasos, longitud `>= 4` / especificidad de triggers, anti-colisión (`--force` opcional), escribe atómicamente + `.bak` y pre-sintetiza MP3.
- `--action remove_entry --kind <app|routine> --key <nombre_o_id>`: elimina entrada y limpia su MP3 asociado en `assets/cached_fastpath/`.

### 6.3. Contrato IPC (`pywebview.api`)
- Consulta de estado: obtiene `enabled_modules`, conteo/resumen de rutinas y apps configuradas.
- Mutación modular: `toggle_fastpath_module(module_name: str, enabled: bool)` -> persiste atómicamente en `fast_path_config.json`, dispara recarga limpia y devuelve el estado actualizado para sincronizar la UI.

---

## 7. Casos de Uso, Casos Límite y Criterios de Aceptación

### 7.1. Casos de Uso Clave
1. **CU-01 — Paridad en AzDesktop tras actualización:** El usuario dice *"Oye Akai, abre la terminal"*, *"pon Spotify"* o *"apaga la luz de la cabecera"*. Akai lee `fast_path_config.json` local, abre Warp / Spotify o apaga `cama` en `< 150 ms` y `0` tokens idéntico al comportamiento previo.
2. **CU-02 — Arranque limpio en PC nueva (Portabilidad):** Un usuario clona el repo sin `fast_path_config.json`. `bootstrap.py` materializa el blueprint neutro. El usuario dice *"abre Chrome"* -> funciona vía blueprint + `StartMenuAppIndexer`; dice *"apaga la luz del monitor"* sin tener dispositivos en `lighting_devices.json` -> responde de forma genérica que no hay luces configuradas sin asumir hardware de otro usuario.
3. **CU-03 — Creación y ejecución de Rutina por voz:** El usuario pide *"Akai, crea una rutina 'modo estudio' que abra Notion, Chrome y active modo cálido"*. El LLM invoca `akai-fastpath-manager --action add_routine ...`, se valida, se guarda en `fast_path_config.json` y se pre-cachea `assets/cached_fastpath/routine_modo_estudio.mp3`. En el siguiente turno, al decir *"Oye Akai, modo estudio"*, Fast-Path ejecuta los 3 pasos en `< 150 ms` y `0` tokens reproduciendo el MP3 pre-cacheado.
4. **CU-04 — Control modular desde UI:** El usuario abre `#settings-module`, navega a la Página 3 y desactiva `lighting`. Inmediatamente, `fast_path_router.py` detecta el nuevo `mtime` (`< 5 ms`) y deja de interceptar comandos de luces por Fast-Path sin reiniciar Akai.

### 7.2. Casos Límite (Edge Cases)
- **CE-01 (JSON corrupto en caliente):** Si el usuario edita manualmente `fast_path_config.json` y deja una coma inválida, `FastPathRouter` no debe crashear; conserva la última configuración válida en RAM (o fallback seguro neutro al arranque vía `.corrupt.bak`) y registra el error en `logs/akai.log`.
- **CE-02 (Disparador genérico o demasiado corto):** Si el usuario intenta crear una rutina o alias llamado `"abre"`, `"trabajo"`, `"ver"` o de 1–2 caracteres, `akai-fastpath-manager` lo rechaza con mensaje claro para evitar secuestrar frases cotidianas.
- **CE-03 (Colisión de triggers/alias):** Si una nueva rutina intenta usar un trigger ya ocupado por otra rutina o por un homófono activo de app, la skill bloquea la operación reportando el conflicto.
- **CE-04 (Fallo de red durante pre-síntesis MP3):** Si al registrar una app/rutina no hay conexión con Edge-TTS, la entrada se guarda igual en `fast_path_config.json` con `cached_audio: null` y al dispararse se usa el sintetizador estándar sin fallar.
- **CE-05 (Paso inválido o archivo movido en rutina):** Si una rutina tiene 4 pasos y el paso 2 apunta a un PDF eliminado, los pasos 1, 3 y 4 se ejecutan igualmente y el fallo del paso 2 queda registrado en `logs/akai.log`.
- **CE-06 (Dispositivos de iluminación vacíos o renombrados):** Si `lighting_devices.json` define una luz llamada `"escritorio"` con alias `["escritorio", "led"]` en `fast_path_config.json`, el router la resuelve dinámicamente sin requerir que exista `"monitor"` ni `"cama"` en el código.
- **CE-07 (Límite de cuota de caché MP3):** Al superar la cuota máxima en `assets/cached_fastpath/`, los archivos menos usados recientemente (LRU) se depuran automáticamente sin afectar las entradas en `fast_path_config.json` (regenerables o con fallback TTS normal).

### 7.3. Criterios de Aceptación Verificables
- [ ] **CA-01 (Cero Datos Personales en Git):** Una búsqueda estática en todo el código fuente versionado (`src/backend/`, `src/akai_brain/AGENTS.md`, `src/akai_brain/magichome_mcp/`, `src/akai_brain/.agents/skills/`, `blueprints/`) confirma `0` ocurrencias de `D:\Proyectos`, `Warp`, `Samsung Notes`, `monitor`/`cama` como llaves obligatorias en Python o escenas personales hardcodeadas como fallback obligatorio.
- [ ] **CA-02 (Paridad 100% Local):** En el entorno local del desarrollador, todas las pruebas de regresión de `tests/test_fast_path_router.py` y casos reales de apps (`Warp`, `Spotify`, `Code`, `Samsung Notes`, etc.), luces (`monitor`, `cama`) y escenas (`modo_normal`, `modo_cine`, `modo_akai`, `modo_calido`, `modo_2022`) pasan con resultado idéntico al previo.
- [ ] **CA-03 (Latencia y Recarga):** `reload_if_changed()` mantiene `< 5 ms` CPU cuando el `mtime` no cambia y refleja ediciones externas en el siguiente turno sin reiniciar.
- [ ] **CA-04 (Motor de Rutinas Seguro):** Las rutinas declarativas ejecutan pasos `app`, `file`, `url`, `scene` en `< 150 ms` y `0` tokens, rechazan tipos no permitidos y `shell=True`, y sobreviven a fallos parciales sin popups del SO.
- [ ] **CA-05 (Skill y Pre-Cacheo MP3):** `akai-fastpath-manager` completa `add_app`, `add_routine`, `remove_entry`, `list_entries`, `toggle_module` y `validate` con escritura atómica, respaldo `.bak`, rechazo de triggers genéricos/colisiones y generación/limpieza de MP3 en `assets/cached_fastpath/`.
- [ ] **CA-06 (UI Página 3 e IPC):** La Página 3 de `#settings-module` en PyWebView permite conmutar módulos en caliente con diseño *Flat Matte Dark* sin parpadeos ni inputs de texto conversacionales, manteniendo `tray_manager.py` sin cambios.
- [ ] **CA-07 (Suite QA Verde):** `tools/qa_baseline.py --all` (incluyendo las nuevas pruebas `unittest` para configuración modular, bootstrap, rutinas, skill CLI y caché LRU) finaliza con `PASS` al 100% y sin archivos temporales o personales rastreados por Git.

---

## 8. Decisiones Consolidadas en Fase 3 (Grill-Me Secundario)

1. **Distribución visual en `#settings-module` Página 3 (`data-page="2"`):** Se adopta una Página 3 única con **3 filas**: **2 filas de switches compactos (3 módulos por fila, estilo `#auto-pause-control`)** cubriendo los 6 módulos (`apps`, `datetime`, `weather`, `telemetry`, `lighting`, `routines`) + **1 fila resumen/estado de Rutinas**, respetando `210×212 px` y el estilo *Flat Matte Dark*.
2. **Paso `wait` en rutinas:** Confirmado dentro de la lista blanca cerrada `{app, file, url, scene, wait}` con rango acotado `100–3000 ms` ejecutado de forma no bloqueante.
3. **Precedencia y colisiones:** El dominio `routines` tiene **precedencia absoluta** sobre `apps` y `lighting` al evaluar órdenes en `FastPathRouter`. `add_app` y `add_routine` rechazan cualquier colisión por defecto salvo flag `--force` explícito.
4. **Cuotas y límites numéricos por defecto:**
   - Máximo **`8` pasos** por rutina.
   - Longitud mínima de trigger/alias: **`>= 4` caracteres** (además de exclusión de palabras genéricas).
   - Cuota máxima en `assets/cached_fastpath/`: **`50` archivos o `10 MB`** con evicción LRU.
5. **Comportamiento de módulo deshabilitado:** Al estar en `false` en `enabled_modules`, `FastPathRouter` retorna `None` silenciosamente (si no coincide otro dominio activo) para delegar el turno al flujo conversacional normal del LLM.
