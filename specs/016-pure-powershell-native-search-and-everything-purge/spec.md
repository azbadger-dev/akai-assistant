# Spec 016 — Pure PowerShell Native Search & Everything Daemon Purge (Erradicación Total y Playbook de Comandos Blindados)

Estado: Borrador Formal para Revisión y Aprobación del SDD Team y Usuario

---

## 1. Contexto y Motivación

A lo largo de las especificaciones iniciales del proyecto Akai OS Assistant, se contempló el uso del motor de terceros Voidtools "Everything" (a través de su demonio residente `Everything.exe` y su interfaz CLI `es.exe`) como el mecanismo principal para resolver búsquedas difusas en disco con acceso a la Master File Table (MFT).

### El Problema (Hallazgos de Telemetría en Producción)
Una auditoría exhaustiva sobre **88 sesiones reales de Akai en producción** (totalizando **1,365 tool calls** registradas en telemetría) reveló discrepancias críticas entre la arquitectura teórica y el comportamiento real del modelo cognitivo:
1. **Desuso y Predilección por Shell Nativo:** Akai recurre a scripts inline de Python y comandos de PowerShell directo **más de 4 veces más** que a las llamadas de Everything CLI (429 ejecuciones de scripts directos frente a solo 78 invocaciones de Everything).
2. **Fragilidad por Alucinación de Banderas CLI:** El LLM (Gemini) frecuentemente alucina banderas de línea de comandos para `es.exe` que no existen o son incompatibles en modo CLI (ej. `-d`, `-m`, `-l`), provocando fallos sistemáticos con código de salida 1 (`exit code 1`). Esto forzaba una degradación torpe y reintentos innecesarios.
3. **Contravención del Principio Zero-Bloatware:** Para mantener `es.exe` funcional, Akai se veía obligado a levantar y supervisar un subproceso permanente en segundo plano (`Everything.exe -startup`), el cual consume entre **20 y 40 MB de memoria RAM de forma permanente** en el sistema de Windows, incluso durante horas de reposo e inactividad.
4. **Sandboxing y Complejidad IPC:** Mantener la sincronización IPC entre la ventana `EVERYTHING_TASKBAR_NOTIFICATION` y el subproceso aislado de `agy.exe` requería puentes Win32 complejos (`SetThreadDesktop`, `WinSta0\Default`), introduciendo puntos de falla frágiles.

### Alineación con el Usuario (Grill-Me)
En sesión de clarificación con el usuario y creador del proyecto (Fabricio Moreno / Azbadger), se adoptaron las siguientes directivas estratégicas innegociables:
- **A1 (Capacidad de Búsqueda):** Eliminar por completo la skill `akai-search-mft`. No sustituirla por ninguna skill o wrapper intermedio que sobrecargue el contexto de tokens; Akai operará con **PowerShell 100% nativo** asistido directamente por un **Playbook de Comandos Blindados (Golden Commands Playbook)** documentado en sus directivas maestras (`src/akai_brain/AGENTS.md`).
- **A2 (Estrategia de Escaneo en Disco):** Búsqueda abierta en todo el sistema de archivos con PowerShell (`Get-ChildItem`), comenzando prioritariamente por los directorios comunes del usuario (`Workspace`, `Desktop`, `Documents`, `Downloads`), pero con total libertad y capacidad para barrer el resto del disco (`C:\`, `D:\`) si la consulta lo requiere.
- **A3 (Alcance de Purga de Everything):** Autorización expresa para una **purga física total** de Everything, tanto a nivel del repositorio como del sistema operativo Windows:
  - Finalización forzada de cualquier proceso `Everything.exe` en ejecución.
  - Eliminación de `tools/es.exe` y cualquier binario residual en el repositorio.
  - Eliminación completa de directorios y datos residuales de configuración en `%APPDATA%\voidtools` y `%LOCALAPPDATA%\voidtools`.

### La Solución
Desacoplar radicalmente a Akai de cualquier dependencia de Everything, purgar los binarios y rastros en disco, recuperar 20-40 MB de memoria RAM, y facultar al asistente con sintaxis de PowerShell nativa, robusta y probada mediante un Playbook de Comandos Blindados y una lista negra estricta de anti-patrones en su directiva central.

---

## 2. Usuarios e Historias de Usuario

### 2.1. Usuarios
- **Usuario Principal (Fabricio Moreno / Azbadger):** Usuario avanzado de Windows con setup multimonitor que interactúa por voz con Akai. Exige que el asistente consuma la mínima memoria indispensable, no deje demonios huérfanos de fondo, busque archivos velozmente y sea capaz de abrirlos inmediatamente en el escritorio sin errores de sintaxis.
- **Asistente Cognitivo (Akai Brain / agy.exe):** Agente de sistema operativo que ejecuta comandos en Windows a través de la herramienta `run_command` (PowerShell) guiándose por reglas claras y concisas, sin alucinar banderas ni anidar intérpretes.

### 2.2. Historias de Usuario (HU)

- **HU-1 (Búsqueda Nativa de Archivos sin Demonios):** Como usuario, quiero pedirle a Akai que busque archivos, carpetas o proyectos locales en mi computadora utilizando comandos nativos de PowerShell, para no depender de programas residentes en memoria ni indexadores externos de terceros.
- **HU-2 (Apertura Directa y Confiable de Resultados):** Como usuario, quiero que cuando Akai localice un archivo o cuando yo le pida abrir un elemento encontrado, este se abra inmediatamente en mi escritorio de Windows en su aplicación predeterminada, sin scripts intermedios rotos ni fallos de permisos.
- **HU-3 (Recuperación de Memoria y Purga Limpia):** Como usuario, quiero que todo proceso de Everything sea cerrado y sus archivos residuales eliminados de mi sistema y del repositorio de Akai, garantizando una reducción real de 20 a 40 MB de RAM y cero bloatware.
- **HU-4 (Ejecución Blindada sin Alucinaciones):** Como usuario, quiero que Akai utilice fórmulas de PowerShell probadas y de una sola línea al consultar el sistema de archivos, eliminando por completo errores por scripts anidados, comillas mal escapadas o importaciones de librerías de Python inexistentes.
- **HU-5 (Búsqueda Orientada por Prioridad):** Como usuario, quiero que Akai priorice la búsqueda en mis carpetas de trabajo cotidiano (`Workspace`, `Desktop`, `Documents`, `Downloads`), pero que sea capaz de buscar en el resto de mis discos si no lo encuentra allí, optimizando el tiempo de respuesta.
- **HU-6 (Feedback Visual Limpio y Transparente):** Como usuario, mientras Akai busca información o archivos en mis discos, quiero ver en el orbe la indicación clara `[Buscando archivos...]`, erradicando cualquier etiqueta obsoleta que haga mención a servicios que ya no existen.

---

## 3. Definiciones y Terminología

- **PowerShell Nativo:** Intérprete predeterminado de Windows (`powershell.exe`) ejecutado por `run_command` en el entorno cognitivo de Akai, sin capas intermedias.
- **Golden Commands Playbook:** Catálogo de comandos de PowerShell de una sola línea, probados y garantizados, inyectados en `src/akai_brain/AGENTS.md`, diseñados para tareas comunes de inspección, búsqueda y apertura en disco.
- **Lista Negra de Anti-Patrones:** Conjunto explícito de restricciones sintácticas impuestas a Akai para erradicar vicios detectados en la auditoría de telemetría (ej. comillas anidadas `python -c` dentro de PowerShell, dependencias externas no instaladas).
- **Rutas Prioritarias de Usuario:** Ubicaciones clave en el perfil de Fabricio donde reside el 90%+ de sus archivos de trabajo:
  - `%USERPROFILE%\Workspace`
  - `%USERPROFILE%\Desktop`
  - `%USERPROFILE%\Documents`
  - `%USERPROFILE%\Downloads`
  - Discos de datos adicionales (ej. `D:\`).
- **Purga Total:** Acción atómica de matar el proceso `Everything.exe`, desvincularlo del ciclo de vida del backend de Akai, eliminar el ejecutable `tools/es.exe`, y borrar los directorios de almacenamiento en `%APPDATA%\voidtools` y `%LOCALAPPDATA%\voidtools`.

---

## 4. Requerimientos Funcionales (EARS)

### 4.1. Desacoplamiento de Backend en Akai

- **RF-01.1 (Ubiquitous):** EL SISTEMA desacoplará por completo el ciclo de vida de Akai de cualquier proceso de Everything.
- **RF-01.2 (Event-driven):** CUANDO se inicie el backend de Akai ([src/backend/core.py](../../src/backend/core.py)):
  - EL SISTEMA **NO** invocará `start_everything_daemon()` ni intentará detectar la ventana Win32 `EVERYTHING_TASKBAR_NOTIFICATION`.
  - EL SISTEMA inicializará sus servicios principales sin crear ni supervisar subprocesos de Everything.
- **RF-01.3 (Event-driven):** CUANDO el backend de Akai finalice su ejecución (cierre de ventanas, Standby o evento `atexit` en [src/backend/core.py](../../src/backend/core.py)):
  - EL SISTEMA **NO** invocará `stop_everything_daemon()`.
- **RF-01.4 (State-driven):** MIENTRAS se ejecute la búsqueda interna o de respaldo en el backend ([src/backend/search_engine.py](../../src/backend/search_engine.py)):
  - EL SISTEMA eliminará toda invocación a `es.exe` o `Everything.exe`.
  - La lógica de búsqueda se basará exclusivamente en rutinas asíncronas de PowerShell nativo (`Get-ChildItem`) optimizadas con límites de resultados y silenciamiento de errores (`-ErrorAction SilentlyContinue`).
- **RF-01.5 (State-driven):** MIENTRAS [AntigravityDaemon](../../src/backend/antigravity_daemon.py) procese el streaming de herramientas de Akai:
  - CUANDO se detecte un comando de búsqueda o inspección de archivos en el stream de herramientas, EL SISTEMA actualizará la etiqueta de estado visual en el orbe a:
    `[Buscando archivos...]`
  - EL SISTEMA eliminará definitivamente la etiqueta `[Consultando Everything...]`.
- **RF-01.6 (Ubiquitous):** En la utilidad de lanzamiento de aplicaciones ([src/akai_brain/.agents/skills/akai-os-control/scripts/launch_app.py](../../src/akai_brain/.agents/skills/akai-os-control/scripts/launch_app.py)):
  - EL SISTEMA eliminará la búsqueda secundaria mediante `es.exe` para resolver archivos con extensión.
  - La resolución de archivos se efectuará directamente verificando la existencia en disco (`os.path.exists`) o mediante búsqueda nativa acotada.

---

### 4.2. Purga Física de Everything (Proyecto y Sistema de Windows)

- **RF-02.1 (Event-driven):** CUANDO se ejecute la tarea de purga en el entorno de desarrollo o despliegue:
  - EL SISTEMA terminará forzosamente cualquier proceso activo de `Everything.exe` en Windows mediante comando de sistema (ej. `taskkill //F //IM Everything.exe`).
- **RF-02.2 (Ubiquitous):** EL SISTEMA eliminará físicamente del repositorio el binario `tools/es.exe` y cualquier ejecutable o enlace residual de Everything en la raíz o carpetas del proyecto.
- **RF-02.3 (Event-driven):** CUANDO se proceda a la limpieza del sistema del usuario (Fabricio):
  - EL SISTEMA eliminará el directorio de configuración de datos de usuario en:
    `%APPDATA%\voidtools` (típicamente `%USERPROFILE%\AppData\Roaming\voidtools`).
  - EL SISTEMA eliminará el directorio de datos locales y cachés en:
    `%LOCALAPPDATA%\voidtools` (típicamente `%USERPROFILE%\AppData\Local\voidtools`).
  - Si alguno de estos directorios no existe o ya fue eliminado, la operación continuará de forma silenciosa e idempotente.

---

### 4.3. Remoción y Deprecación de la Skill `akai-search-mft`

- **RF-03.1 (Ubiquitous):** EL SISTEMA eliminará de forma integral el directorio de la skill obsoleta:
  [src/akai_brain/.agents/skills/akai-search-mft/](../../src/akai_brain/.agents/skills/akai-search-mft) incluyendo sus scripts internos (`search_mft.py`, `open_item.py`) y su archivo de metadatos `SKILL.md`.
- **RF-03.2 (State-driven):** MIENTRAS Akai opere en su cerebro cognitivo, EL SISTEMA reconocerá únicamente las siguientes 3 skills nativas oficiales:
  1. `akai-safe-recycle`: reciclaje seguro de archivos a la Papelera de Windows con confirmación.
  2. `akai-os-control`: lanzamiento de aplicaciones oficiales, apertura directa de archivos y telemetría ligera de sistema.
  3. `akai-ltm-memory`: persistencia estructurada de memoria a largo plazo.
- **RF-03.3 (Ubiquitous):** Queda terminantemente prohibido crear skills intermedias o wrappers adicionales para la búsqueda; la búsqueda de archivos se ejecutará directamente vía PowerShell nativo en `run_command`.

---

### 4.4. Golden Commands Playbook y Reglas de Shell en `src/akai_brain/AGENTS.md`

- **RF-04.1 (Ubiquitous):** EL SISTEMA actualizará el archivo maestro de directivas cognitivas ([src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md)), eliminando cualquier mención o exigencia de uso de `akai-search-mft`, `search_mft.py` o Everything CLI.
- **RF-04.2 (State-driven):** EL SISTEMA incorporará en [src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md) la sección oficial **Golden Commands Playbook (Búsqueda y Exploración con PowerShell Nativo)** con sintaxis verificada de una sola línea:
  1. **Búsqueda Rápida en Rutas Clave de Usuario:**
     ```powershell
     Get-ChildItem -Path "$HOME\Workspace", "$HOME\Desktop", "$HOME\Documents", "$HOME\Downloads" -Filter "*<termino>*" -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 10 -ExpandProperty FullName
     ```
  2. **Búsqueda por Extensión Específica:**
     ```powershell
     Get-ChildItem -Path "$HOME\Workspace", "$HOME\Desktop", "$HOME\Documents" -Filter "*.pdf" -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 10 -ExpandProperty FullName
     ```
  3. **Búsqueda de Directorios o Proyectos:**
     ```powershell
     Get-ChildItem -Path "$HOME\Workspace", "$HOME\Desktop" -Filter "*<nombre_carpeta>*" -Recurse -Directory -ErrorAction SilentlyContinue | Select-Object -First 10 -ExpandProperty FullName
     ```
  4. **Exploración de Contenido Inmediato de una Carpeta (No Recursivo):**
     ```powershell
     Get-ChildItem -Path "D:\Proyectos" -ErrorAction SilentlyContinue | Select-Object -First 15 Name, Length, LastWriteTime
     ```
  5. **Búsqueda Abierta en Toda la Unidad (Cuando no esté en rutas prioritarias):**
     ```powershell
     Get-ChildItem -Path "C:\" -Filter "*<termino>*" -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 10 -ExpandProperty FullName
     ```
  6. **Apertura Nativa en el Escritorio del Usuario:**
     ```powershell
     Start-Process "<ruta_completa>"
     ```
     o alternativamente mediante:
     ```powershell
     Invoke-Item "<ruta_completa>"
     ```
- **RF-04.3 (Ubiquitous):** EL SISTEMA incorporará en [src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md) la sección oficial **Lista Negra de Anti-Patrones Prohibidos en el Shell**:
  - ❌ **Anti-Patrón 1 (Anidación de Comillas Múltiples):** Queda estrictamente prohibido anidar intérpretes llamando a `powershell -Command "..."` dentro de scripts `python -c "subprocess.run(...)"` o viceversa con múltiples niveles de escape de comillas (`\"`, `'\"'`). Toda instrucción debe ser un comando nativo limpio y directo.
  - ❌ **Anti-Patrón 2 (Importación de Dependencias Fantasma):** Queda estrictamente prohibido asumir o importar librerías de Python no instaladas en el `.venv` del proyecto (tales como `win32com`, `docx`, `requests`, `openpyxl`, `cv2`, etc.). Si se requiere automatización del sistema, se deben usar comandos nativos de PowerShell o módulos nativos de la librería estándar de Python (`os`, `sys`, `json`, `ctypes`, `pathlib`).
  - ❌ **Anti-Patrón 3 (Scripts Kilométricos de Una Sola Línea):** Queda estrictamente prohibido encadenar bloques de código infinitos de Python en una sola línea mediante `;`. Tareas que requieran lógica compleja deben descomponerse en comandos atómicos o scripts claros.
  - ❌ **Anti-Patrón 4 (Búsqueda Ciega sin Límite ni Silenciamiento):** Queda prohibido ejecutar `Get-ChildItem -Recurse` sobre la raíz sin acompañarlo de `-ErrorAction SilentlyContinue` y `Select-Object -First <N>`, previniendo el desbordamiento de búfer o congelamiento por carpetas protegidas del sistema operativo (`System Volume Information`, `$Recycle.Bin`).

---

### 4.5. Presentación Visual y Enlaces Clicables

- **RF-05.1 (State-driven):** CUANDO Akai presente resultados de búsqueda de archivos o carpetas en el panel izquierdo (`modulo_izquierdo`), estructurará las tarjetas Glassmorphism numeradas incluyendo enlaces clicables directos:
  ```markdown
  ### 🔍 Resultados de Búsqueda
  * [1] **Reporte_Financiero_2026.pdf**
    `%USERPROFILE%\Documents\Reportes\Reporte_Financiero_2026.pdf`
    [Abrir archivo](file:///%USERPROFILE%/Documents/Reportes/Reporte_Financiero_2026.pdf)
  ```
- **RF-05.2 (Event-driven):** CUANDO el usuario solicite abrir verbalmente uno de los resultados (ej. *"Abre el primero"*, *"Abre el número 2"* o *"Abre el reporte financiero"*):
  - EL SISTEMA ejecutará el comando nativo de apertura (`Start-Process "<ruta>"` o mediante `launch_app.py "<ruta>"`).
  - EL SISTEMA confirmará la acción en `voz` (ej. *"Abriendo el reporte financiero, Fabricio."*), establecerá `texto_orbe` como `"Abriendo [nombre]"` (≤60 chars), y fijará `espera_respuesta: false`.

---

### 4.6. Comportamiento No Deseado y Casos Límite (Unwanted Behavior)

- **RF-06.1 (Unwanted behavior):** SI una búsqueda en rutas prioritarias (`Workspace`, `Desktop`, `Documents`, `Downloads`) no devuelve resultados:
  - EL SISTEMA no fallará ni dirá inmediatamente que el archivo no existe sin antes evaluar si amerita una búsqueda en el disco completo o preguntar al usuario si desea explorar una unidad específica (ej. `D:\`).
- **RF-06.2 (Unwanted behavior):** SI el comando `Get-ChildItem` encuentra carpetas de sistema con acceso denegado (ej. `C:\Windows\System32\config`):
  - El parámetro `-ErrorAction SilentlyContinue` suprimirá la excepción sin interrumpir el flujo del pipeline ni arrojar trazas de error al usuario.
- **RF-06.3 (Unwanted behavior):** SI el usuario solicita abrir un archivo que ya no existe físicamente en disco:
  - EL SISTEMA notificará amablemente en voz que el archivo fue movido o no se encuentra disponible, sin lanzar excepciones no controladas ni colapsar la interfaz.

---

## 5. Requisitos No Funcionales (RNF)

- **RNF-01 (Zero-Bloatware y Recuperación de Memoria RAM):**
  - La eliminación del demonio permanente `Everything.exe` debe reflejar una reducción neta inmediata de **20 a 40 MB de memoria RAM en reposo** en el Administrador de Tareas de Windows.
  - En estado de reposo (`STANDBY`), el uso de CPU de Akai debe mantenerse en **~0.00%**, la VRAM en **0 MB** dedicados en la GPU NVIDIA RTX 2060, y **estrictamente 0 procesos de fondo de Everything en ejecución**.
- **RNF-02 (Rendimiento y Latencia de Búsqueda):**
  - La ejecución de búsquedas con `Get-ChildItem` sobre las rutas prioritarias del usuario (`Workspace`, `Desktop`, `Documents`, `Downloads`) con filtro y `Select-Object -First 10` debe completarse en **menos de 1.5 segundos** en el entorno local (disco SSD NVMe).
- **RNF-03 (Reducción de Huella de Repositorio):**
  - Erradicación completa de binarios ejecutables de terceros (`tools/es.exe`), manteniendo el repositorio más ligero, portable y fácil de auditar.
- **RNF-04 (Tolerancia a Fallos Silenciosa):**
  - Toda consulta de shell debe gestionar de forma transparente accesos denegados, caracteres especiales en rutas (espacios, tildes, corchetes) y errores de I/O sin desplegar consolas emergentes de Windows ni ventanas de error del sistema operativo.
- **RNF-05 (Economía de Tokens y Claridad Cognitiva):**
  - La eliminación de la skill `akai-search-mft` y la consolidación de comandos directos en `AGENTS.md` reducirá el consumo de tokens en el prompt del sistema y evitará turnos de inferencia desperdiciados en resolver errores de flags CLI alucinadas.

---

## 6. Casos de Uso y Flujos de Interacción Paso a Paso

```mermaid
sequenceDiagram
    autonumber
    actor Usuario as Fabricio (Usuario)
    participant Core as Backend Python (core.py)
    participant Daemon as AntigravityDaemon (agy.exe)
    participant PS as Windows PowerShell (run_command)
    participant UI as PyWebView (Dock / Three.js)

    Usuario->>Core: "Oye Akai, busca el archivo reporte anual en mi Workspace"
    Core->>UI: setProcessing() -> UI: [Pensando...]
    Core->>Daemon: Enviar prompt de usuario
    Daemon->>UI: stream_callback() -> [Buscando archivos...]
    
    Note over Daemon,PS: Akai aplica el Golden Commands Playbook
    Daemon->>PS: Get-ChildItem -Path "$HOME\Workspace" -Filter "*reporte*anual*" -Recurse -File ...
    PS-->>Daemon: Retorna: %USERPROFILE%\Workspace\Finanzas\reporte_anual_2026.pdf
    
    Daemon-->>Core: Retorna JSON {voz, texto_orbe, modulo_izquierdo, espera_respuesta}
    Core->>UI: playAkaiVoice() + Renderizar Tarjeta con enlace clicable
    Note over UI: Muestra tarjeta [1] con botón/enlace de apertura
    
    Usuario->>Core: "Oye Akai, abre el reporte anual"
    Core->>Daemon: "Abre el reporte anual"
    Daemon->>PS: Start-Process "%USERPROFILE%\Workspace\Finanzas\reporte_anual_2026.pdf"
    PS-->>Daemon: Proceso lanzado exitosamente en Windows
    Daemon-->>Core: Retorna JSON {voz: "Abriendo el reporte...", texto_orbe: "Abriendo reporte"}
    Core->>UI: playAkaiVoice() -> [Abriendo reporte]
```

### Caso de Uso 1: Búsqueda Focalizada en Rutas de Usuario
1. El usuario invoca verbalmente: *"Oye Akai, busca el archivo de configuración de las luces de la habitación"*.
2. El streaming de herramientas detecta la búsqueda de disco e instruye a la UI para mostrar en el orbe: `[Buscando archivos...]`.
3. Akai ejecuta directamente a través de `run_command` la sintaxis del Playbook:
   ```powershell
   Get-ChildItem -Path "$HOME\Workspace", "$HOME\Desktop", "$HOME\Documents" -Filter "*luz*.json" -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 5 -ExpandProperty FullName
   ```
4. PowerShell devuelve la ruta exacta en menos de 400 ms: `%USERPROFILE%\Workspace\personal-projects\A.K.A.I.\src\akai_brain\lighting_scenes.json`.
5. Akai responde en voz: *"Encontré el archivo de escenas de iluminación en tu proyecto de Akai, Fabricio."*
6. Presenta en `modulo_izquierdo` la tarjeta interactiva con el enlace `file:///...`.

### Caso de Uso 2: Apertura Inmediata por Comando de Voz
1. El usuario dice: *"Akai, abre ese archivo"* o *"Abre el número 1"*.
2. Akai identifica la ruta del contexto conversacional inmediato.
3. Ejecuta directamente:
   ```powershell
   Start-Process "%USERPROFILE%\Workspace\personal-projects\A.K.A.I.\src\akai_brain\lighting_scenes.json"
   ```
4. El archivo se abre instantáneamente en el editor predeterminado del sistema (VS Code / Bloc de notas).
5. Akai confirma con su voz oficial: *"Abriendo el archivo de escenas, Fabricio."*, texto de orbe `"Abriendo lighting_scenes.json"`, y pasa a `STANDBY`.

### Caso de Uso 3: Exploración Rápida de Directorio
1. El usuario dice: *"Oye Akai, ¿qué archivos tengo en la raíz de mi disco D?"*.
2. Akai consulta el Playbook para listado no recursivo:
   ```powershell
   Get-ChildItem -Path "D:\" -ErrorAction SilentlyContinue | Select-Object -First 10 Name, Length, LastWriteTime
   ```
3. Akai procesa la salida estructurada y genera una respuesta conversacional fluida enumerando las carpetas principales, acompañada de tarjetas en el panel izquierdo.

### Caso de Uso 4: Purga y Comprobación de Higiene del Sistema
1. El desarrollador/usuario ejecuta la rutina de purga de Everything.
2. El sistema verifica que `Everything.exe` ha sido terminado.
3. El archivo `tools/es.exe` es eliminado.
4. Las carpetas en `%APPDATA%\voidtools` y `%LOCALAPPDATA%\voidtools` son removidas.
5. El Administrador de Tareas confirma que no hay procesos de Voidtools en memoria y se recuperan ~30 MB de RAM.
6. Akai inicia y opera normalmente sin advertencias ni errores en `logs/akai.log`.

---

## 7. Casos Límite y Contingencias

1. **Rutas con Espacios o Caracteres Especiales:**
   - Si una ruta contiene espacios (ej. `%USERPROFILE%\Documents\Mis Trabajos\tesis final.docx`), el Playbook obliga al uso estricto de comillas dobles en `-Path` y `Start-Process`.
2. **Búsqueda en Discos Secundarios o Desconectados:**
   - Si el usuario solicita buscar en `D:\` o `E:\` y la unidad no está montada, PowerShell devuelve un error silencioso por `-ErrorAction SilentlyContinue`, permitiendo a Akai explicar cordialmente en voz que la unidad no está disponible.
3. **Múltiples Archivos con Nombres Similares:**
   - Gracias al filtro `Select-Object -First 10`, Akai nunca saturará la memoria del subproceso ni el contexto del LLM con miles de líneas. Presentará los primeros candidatos y preguntará en voz si desea refinar la búsqueda o elegir uno específico.
4. **Archivos Bloqueados por el Sistema:**
   - Al abrir un archivo con `Start-Process`, si el archivo requiere permisos elevados (UAC), Windows desplegará su diálogo nativo estándar sin bloquear el bucle de eventos de Akai.

---

## 8. Fuera de Alcance

- **Instalación de Nuevos Motores de Indexación:** No se instalarán alternativas pesadas (ej. Locust, Windows Search Indexer personalizado o servicios residentes en Rust/C++). La búsqueda se mantendrá 100% nativa con herramientas integradas del sistema operativo.
- **Búsqueda de Contenido Profundo (Full-Text Search) en Todo el Disco:** El alcance de esta especificación se concentra en la búsqueda y localización de archivos y carpetas por nombre, extensión y metadatos básicos, no en el escaneo OCR o indexación de texto completo de gigabytes de archivos binarios.
- **Sustitución de Otras Skills Nativas:** Las skills `akai-safe-recycle`, `akai-os-control` y `akai-ltm-memory` se mantienen intactas en su alcance, salvo la remoción de dependencias residuales de `es.exe` en `launch_app.py`.

---

## 9. Matriz de Trazabilidad y Criterios de Aceptación

| ID Requisito | Historia de Usuario | Componente Principal | Criterio de Aceptación Verificable |
| :--- | :--- | :--- | :--- |
| **RF-01.1, RF-01.2, RF-01.3** | HU-1, HU-3 | `src/backend/core.py` | Akai arranca y se cierra limpiamente sin llamar a `start_everything_daemon()` ni `stop_everything_daemon()`. Cero advertencias en `logs/akai.log`. |
| **RF-01.4** | HU-1 | `src/backend/search_engine.py` | El módulo de búsqueda no referencia `es.exe` ni `Everything.exe`; utiliza PowerShell nativo como mecanismo único. |
| **RF-01.5** | HU-6 | `src/backend/antigravity_daemon.py` | Durante la búsqueda, el orbe en PyWebView muestra `[Buscando archivos...]`. La etiqueta `[Consultando Everything...]` queda erradicada. |
| **RF-01.6** | HU-2 | `launch_app.py` | La resolución de archivos se realiza sin invocar `es.exe`. Los archivos existentes se lanzan limpiamente en Windows. |
| **RF-02.1, RF-02.2, RF-02.3** | HU-3 | Sistema Operativo y Repositorio | Proceso `Everything.exe` terminado. `tools/es.exe` eliminado. `%APPDATA%\voidtools` y `%LOCALAPPDATA%\voidtools` purgados al 100%. |
| **RF-03.1, RF-03.2, RF-03.3** | HU-1, HU-4 | `src/akai_brain/.agents/skills/` | Directorio `akai-search-mft/` eliminado por completo. Solo existen 3 skills oficiales en el cerebro de Akai. |
| **RF-04.1, RF-04.2** | HU-1, HU-4, HU-5 | `src/akai_brain/AGENTS.md` | `AGENTS.md` contiene el **Golden Commands Playbook** con sintaxis probada de PowerShell para búsquedas en rutas prioritarias y apertura con `Start-Process`. |
| **RF-04.3** | HU-4 | `src/akai_brain/AGENTS.md` | `AGENTS.md` incluye la sección de **Lista Negra de Anti-Patrones Prohibidos** (sin anidación de comillas `python -c`, sin dependencias fantasma, sin scripts infinitos). |
| **RF-05.1, RF-05.2** | HU-2 | PyWebView UI / `AGENTS.md` | Resultados desplegados en `modulo_izquierdo` con enlaces `file:///...` y apertura directa ante confirmación verbal del usuario. |
| **RF-06.1 a RF-06.3** | HU-5 | Backend y Cerebro | Búsquedas resilientes con `-ErrorAction SilentlyContinue`, tolerancia a rutas inexistentes y degradación silenciosa. |
| **RNF-01 a RNF-05** | HU-1..HU-6 | Arquitectura General | Ahorro permanente de 20-40 MB de RAM. 0.00% CPU en reposo. Cero procesos huérfanos. Búsqueda en rutas prioritarias en < 1.5s. |

