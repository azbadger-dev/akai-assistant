# Spec 011 — Aislamiento de Entorno Cognitivo (src/akai_brain/), Puente de Sesión en Frío y Skills Nativas con Progressive Disclosure

Estado: validada (aprobada en Fase 3 — Grill-Me Secundario)


---

## 1. Contexto y Motivación

En las iteraciones previas del proyecto (Specs 007 a 010), Akai integró el motor de inferencia agéntica mediante `AntigravityDaemon`, el cual gestiona la ejecución del subproceso `agy.exe` (Antigravity CLI) utilizando tuberías NDJSON en modo streaming (`stream-json`). 

Sin embargo, en la arquitectura actual, `agy.exe` es lanzado tomando como directorio de trabajo (`cwd`) la raíz del repositorio de desarrollo (`A.K.A.I. (Azbadger's Kernel Automated Intelligence)`). Esta configuración presenta fricciones estructurales críticas:

1. **Contaminación de Rol y Desperdicio de Contexto Base (~2,800 tokens):** Al nacer en la raíz del proyecto, Antigravity CLI escanea el espacio de trabajo y carga automáticamente el `AGENTS.md` de desarrollo del repositorio (orientado a subagentes de programación SDD), las 16 skills de ingeniería (`sdd-plan`, `sdd-team`, `sdd-tasks`, `sdd-implement`, etc.) y 5 subagentes de desarrollo. Esto introduce una sobrecarga pasiva de ~2,800 tokens en cada turno y genera confusión cognitiva donde Akai corre el riesgo de asumir directivas de ingeniería de software en lugar de su identidad como asistente de escritorio.
2. **Saturación del System Prompt con Manuales de Terminal:** Actualmente, `antigravity_daemon.py` construye programáticamente un prompt inicial extenso que incluye instrucciones detalladas para ejecutar PowerShell, sintaxis de `es.exe` (Everything CLI), reglas de borrado seguro y manipulación de archivos JSON. Esto satura el contexto y propicia alucinaciones en comandos de terminal o errores sintácticos con rutas de Windows que contienen espacios en blanco.
3. **Pérdida de Continuidad entre Sesiones (Arranque en Frío):** Aunque Antigravity CLI retiene el contexto conversacional en memoria durante una sesión activa (incluso a lo largo de ciclos de *Standby*), si el proceso se cierra por completo o se reinicia la máquina, Akai despierta sin memoria de lo conversado previamente. Los enfoques previos basados en reenviar todo el historial en cada turno incrementaban los costos y la latencia.
4. **Artefactos Legados en el Repositorio:** Permanecen en la estructura del proyecto archivos obsoletos como `chat_history.json` y `src/backend/memory_manager.py`, los cuales ya no forman parte del pipeline agéntico actual y generan inconsistencia arquitectónica.

Para resolver estos desafíos, la presente especificación implementa las secciones **6.1, 6.2 y 6.3** de `docs/roadmap.md`, estableciendo:
- Un **Aislamiento Cognitivo** estricto en la subcarpeta `src/akai_brain/` dentro del propio repositorio, manteniendo el código 100% abierto, editable y auditable en caliente (sin compilación a binarios `.exe` cerrados ni mudanzas a carpetas opacas como `AppData`).
- Un **Marcador de Frontera de Raíz** en `src/akai_brain/` para impedir que `agy.exe` escale hacia la raíz del repositorio y lea las directivas SDD de desarrollo.
- La reactivación de comandos y Progressive Disclosure retirando la bandera `--disable-slash-commands`.
- Un `AGENTS.md` propio de ~300 tokens enfocado exclusivamente en la identidad femenina de Akai, su trato técnico/cercano con Fabricio y el Contrato Estricto Innegociable de 4 Campos JSON.
- Un **Puente de Sesión en Frío** respaldado por un búfer rotativo persistente de 10 intercambios (20 mensajes) en `last_session_context.json`, que se inyecta **una única vez en el mensaje #1** junto con `long_term_memory.json`, garantizando continuidad inmediata con cero sobrecarga de tokens en los turnos posteriores.
- Cuatro **Skills Nativas con Progressive Disclosure** (`akai-search-mft`, `akai-safe-recycle`, `akai-os-control` y `akai-ltm-memory`) soportadas por scripts deterministas en Python (`scripts/*.py`), asegurando ejecución infalible y gasto de 0 tokens en conversaciones casuales.
- La eliminación definitiva de los componentes legados `chat_history.json` y `src/backend/memory_manager.py`.

---

## 2. Usuarios

- **Usuario Principal (Fabricio / Power User):** Interactúa con Akai mediante comandos de voz y la interfaz visual audio-reactiva en Windows. Requiere respuestas inmediatas, coherencia conversacional entre reinicios del sistema, seguridad absoluta al gestionar archivos (confirmación verbal antes de reciclar) y apertura determinista de aplicaciones oficiales y documentos.
- **Desarrollador del Proyecto (Developer Agent / Engineer):** Requiere inspeccionar, depurar y extender el comportamiento, las skills y la personalidad de Akai en texto plano directamente dentro del árbol del repositorio en caliente, sin pasos de compilación ni dispersión de archivos fuera del control de versiones.

---

## 3. Historias de Usuario

- **HU-1 (Aislamiento de Rol y Agilidad):** Como usuario, quiero que Akai nazca en su propio entorno cognitivo (`src/akai_brain/`) para que sus respuestas sean inmediatas, no consuma tokens en herramientas de desarrollo ajenas a su función y mantenga fielmente su identidad de asistente personal.
- **HU-2 (Continuidad de Sesión en Arranque en Frío):** Como usuario, cuando cierre y vuelva a abrir Akai (o reinicie la PC), quiero que el asistente recuerde de forma natural los últimos temas conversados y mis recuerdos a largo plazo sin que yo deba repetir contexto, y sin que eso encarezca los mensajes posteriores.
- **HU-3 (Búsqueda MFT y Apertura Segura de Archivos):** Como usuario, quiero pedirle a Akai que busque archivos y carpetas locales mediante Everything CLI y que abra cualquier resultado (incluso con espacios y nombres largos) de forma segura y sin bloqueos de interfaz ni errores de permisos.
- **HU-4 (Seguridad Estricta al Descartar Archivos):** Como usuario, quiero tener la garantía absoluta de que Akai nunca borrará de forma destructiva o permanente ningún archivo ni carpeta, sino que siempre me pedirá confirmación verbal explícita y enviará el elemento exclusivamente a la Papelera de Reciclaje de Windows.
- **HU-5 (Apertura de Aplicaciones Oficiales del Sistema):** Como usuario, quiero pedirle a Akai que abra programas instalados (ej. "Abre Steam", "Inicia Spotify", "Abre la calculadora") y que localice la aplicación mediante el catálogo oficial de Windows sin alucinar comandos de PowerShell en frío.
- **HU-6 (Manejo Autónomo de Recuerdos a Largo Plazo):** Como usuario, quiero que Akai guarde, consulte o descarte datos sobre mis gustos o reglas en su memoria a largo plazo preservando siempre la validez de su esquema de almacenamiento.
- **HU-7 (Código 100% Abierto y Transparente):** Como desarrollador, quiero que todo el cerebro de Akai viva en subcarpetas del repositorio en texto plano (`.md`, `.py`, `.json`), sin binarios propietarios cerrados ni traslados a carpetas externas como `AppData`.

---

## 4. Definiciones

- **Aislamiento Cognitivo:** Separación contextual y de directorio de ejecución donde `agy.exe` se inicia con su directorio de trabajo (`cwd`) fijado en `src/akai_brain/`, garantizando que su espacio de trabajo inicial reconozca exclusivamente las reglas, memorias y habilidades de Akai.
- **Marcador de Frontera de Raíz:** Archivo o mecanismo de configuración presente en `src/akai_brain/` que le indica a Antigravity CLI que dicha subcarpeta es la raíz de su espacio de trabajo, evitando que el escáner del motor ascienda hacia la raíz del repositorio de desarrollo. Dicho marcador debe estar incluido en el `.gitignore` del repositorio para permitir que Git rastree `src/akai_brain/` como archivos convencionales (y nunca como submódulo).
- **Progressive Disclosure (Revelación Progresiva):** Técnica de optimización contextual agéntica donde las herramientas solo exponen un resumen ultracorto en metadatos YAML (nombre y descripción, ~30-50 tokens por skill). El cuerpo completo de la instrucción (`SKILL.md`) y sus scripts asociados solo se inyectan en el contexto cuando el agente decide voluntariamente utilizar dicha habilidad.
- **Contrato Estricto de 4 Campos:** Estructura JSON canónica innegociable exigida a Akai en cada turno de respuesta:
  - `voz`: Cadena de narración verbal limpia, fluida y explicativa para el sintetizador de voz (TTS), libre de sintaxis markdown o bloques crudos de código.
  - `texto_orbe`: Cadena ultracorta para el módulo de estado del Dock (estrictamente máximo 60 caracteres / 6-10 palabras).
  - `modulo_izquierdo`: Cadena en Markdown para el previsualizador lateral desplegable (tarjetas Glassmorphism `[1]`, `[2]`, listas numeradas, bloques de código ````lenguaje```` o previsualizaciones) cuando la respuesta amerite lectura visual, o estrictamente `null` si la respuesta es casual o autoconclusiva por voz.
  - `espera_respuesta`: Booleano (`true` únicamente si se requiere confirmación verbal del usuario o el turno es una pregunta abierta; `false` si el turno concluye y el asistente retorna a reposo).
- **Puente de Sesión en Frío:** Mecanismo de persistencia e inyección inicial que rescata los últimos 10 intercambios conversacionales (20 mensajes) desde el archivo rotativo `last_session_context.json` y el contenido de `long_term_memory.json`, inyectándolos en el mensaje inicial (#1) de una nueva sesión tras un cierre total del proceso.
- **Búfer Rotativo de Sesión (`last_session_context.json`):** Archivo JSON local que almacena de forma secuencial y acotada los últimos 10 intercambios (máximo 20 mensajes alternados Usuario/Akai), sobreescribiendo los más antiguos con política FIFO.

---

## 5. Requisitos Funcionales (EARS)

### 5.1. Aislamiento de Entorno Cognitivo (`src/akai_brain/`) y Lanzamiento de Demonio

- **RF-1 (Ubiquitous):** EL SISTEMA mantendrá la totalidad de los archivos que componen el cerebro de Akai (`AGENTS.md`, configuraciones de sesión, memorias y skills nativas) dentro de la subcarpeta `src/akai_brain/` en el árbol del repositorio principal, en formato de texto plano sin compilar ni empaquetar a ejecutables binarios cerrados.
- **RF-2 (Ubiquitous):** EL SISTEMA configurará `AntigravityDaemon` para instanciar el subproceso `agy.exe` estableciendo de forma fija el parámetro de directorio de trabajo (`cwd`) apuntando a la ruta absoluta de `src/akai_brain/`.
- **RF-3 (State-driven):** MIENTRAS `AntigravityDaemon` inicialice o ejecute el subproceso `agy.exe`, EL SISTEMA garantizará la presencia de un marcador de frontera de raíz dentro de `src/akai_brain/` que detenga el escaneo ascendente de Antigravity CLI hacia la raíz del repositorio, impidiendo la lectura del `AGENTS.md` de desarrollo y de las skills de ingeniería (`.agents/skills/sdd-*`).
- **RF-4 (Ubiquitous):** EL SISTEMA mantendrá la regla correspondiente en el archivo `.gitignore` del proyecto para que el marcador de frontera de raíz dentro de `src/akai_brain/` sea ignorado por el control de versiones, asegurando que Git rastree la carpeta `src/akai_brain/` y su contenido como archivos regulares del proyecto y nunca como submódulo Git ni repositorio anidado.
- **RF-5 (Ubiquitous):** EL SISTEMA eliminará la bandera `--disable-slash-commands` de la línea de comandos de invocación de `agy.exe` en `AntigravityDaemon`, permitiendo la carga y expansión nativa de las skills ubicadas en `src/akai_brain/.agents/skills/`.

### 5.2. `src/akai_brain/AGENTS.md` y Contrato Estricto de 4 Campos

- **RF-6 (Ubiquitous):** EL SISTEMA dispondrá de un archivo `src/akai_brain/AGENTS.md` con una extensión máxima aproximada de 300 tokens, que defina de manera concisa:
  1. La identidad estrictamente femenina de Akai (pronombres y adjetivos femeninos para autodefinirse, pronombres masculinos y trato cercano y técnico hacia Fabricio).
  2. Su rol como asistente del sistema operativo Windows para búsqueda, gestión de archivos, control de aplicaciones y asistencia rápida.
  3. El Contrato Estricto Innegociable de 4 Campos JSON (`voz`, `texto_orbe`, `modulo_izquierdo`, `espera_respuesta`).
  4. La regla de formatear respuestas visuales con tarjetas Glassmorphism identificadas mediante corchetes (`[1]`, `[2]`) o código fuente formateado en `modulo_izquierdo` cuando amerite visualización, asignando `null` en caso de charla breve o confirmaciones simples.
- **RF-7 (State-driven):** MIENTRAS Akai genere una respuesta a través del subproceso `agy.exe`, EL SISTEMA exigirá y validará que la salida estructurada respete estrictamente los tipos y restricciones del Contrato de 4 Campos:
  - `voz`: `string` no vacío sin formato Markdown ni código.
  - `texto_orbe`: `string` con longitud menor o igual a 60 caracteres.
  - `modulo_izquierdo`: `string` en Markdown estructurado o valor literal `None` / `null`.
  - `espera_respuesta`: valor booleano (`True` o `False`).

### 5.3. Puente de Sesión en Frío y Búfer Rotativo Persistente

- **RF-8 (State-driven):** MIENTRAS la aplicación permanezca en una misma sesión en ejecución (incluyendo transiciones entre estado activo y modo *Standby*), EL SISTEMA no reenviará el historial de mensajes acumulados en cada turno, apoyándose en la retención nativa de contexto del subproceso `agy.exe`.
- **RF-9 (Event-driven):** TRAS COMPLETAR cada turno conversacional exitoso (mensaje entrante del usuario y respuesta generada por Akai), EL SISTEMA registrará de manera inmediata ambos mensajes en el archivo de búfer rotativo `src/akai_brain/last_session_context.json`, incluyendo para la respuesta de Akai tanto su narración verbal (`voz`) como el contenido visual de `modulo_izquierdo` (cuando contenga tarjetas `[1]`, `[2]` o rutas) para preservar la referencia de índices tras reiniciar el programa.
- **RF-10 (State-driven):** MIENTRAS se actualice `last_session_context.json`, EL SISTEMA mantendrá como límite máximo estricto los últimos 10 intercambios conversacionales completos (20 mensajes en total: 10 del usuario y 10 de Akai), eliminando automáticamente los intercambios más antiguos bajo política FIFO.
- **RF-11 (Event-driven):** CUANDO la aplicación se inicie desde cero tras un cierre total del proceso (`_initialized_session == False`), EL SISTEMA inyectará por única vez en el mensaje inicial (#1) hacia `agy.exe`:
  1. El contenido estructurado del archivo `src/akai_brain/long_term_memory.json`.
  2. El historial conversacional de los últimos 10 intercambios almacenados en `src/akai_brain/last_session_context.json` (si dicho archivo contiene registros previos).
- **RF-12 (State-driven):** TRAS procesar el mensaje inicial (#1) de una sesión, EL SISTEMA conmutará el indicador `_initialized_session = True` y enviará los mensajes subsiguientes del usuario directamente sin reinyecciones de LTM ni del historial de sesión anterior, garantizando cero sobrecosto de tokens en turnos posteriores.

### 5.4. Retiro de Componentes Legados y Unificación de LTM

- **RF-13 (Event-driven):** CUANDO se implemente la especificación, EL SISTEMA trasladará el archivo `long_term_memory.json` (con todos los recuerdos actuales del usuario intactos) desde la raíz del proyecto hacia `src/akai_brain/long_term_memory.json` (eliminando el duplicado de la raíz), y eliminará físicamente de manera definitiva los archivos obsoletos `chat_history.json` y `src/backend/memory_manager.py`.
- **RF-14 (Ubiquitous):** EL SISTEMA desvinculará cualquier referencia residual a `MemoryManager` o `chat_history.json` en los módulos del backend (`src/backend/core.py`, `src/backend/antigravity_daemon.py`, `src/backend/ltm_manager.py` u otros), canalizando la gestión de memoria exclusivamente a través de `src/akai_brain/last_session_context.json` y `src/akai_brain/long_term_memory.json`.

### 5.5. Skill Nativa: `akai-search-mft` (Búsqueda MFT y Apertura Segura)

- **RF-15 (Ubiquitous):** EL SISTEMA dispondrá en `src/akai_brain/.agents/skills/akai-search-mft/` de una skill nativa provista de:
  1. Archivo `SKILL.md` con encabezado YAML (`name: akai-search-mft`, `description` indicando búsqueda ultrarrápida de archivos y carpetas en Windows mediante la MFT de Everything y apertura segura de elementos).
  2. Instrucciones para invocar la herramienta CLI local `tools/es.exe` con limitadores de resultados y estructurar los elementos devueltos en tarjetas Glassmorphism numeradas (`[1]`, `[2]`, `[3]`) dentro de `modulo_izquierdo`.
  3. Script determinista `scripts/open_item.py` en Python que reciba como parámetro una ruta absoluta o relativa a abrir en el sistema operativo.
- **RF-16 (Event-driven):** CUANDO el agente requiera abrir un archivo o carpeta solicitado por el usuario, EL SISTEMA ejecutará el script `scripts/open_item.py`, el cual desacoplará el proceso utilizando `os.startfile` (o subproceso de Windows sin bloqueo de consola) soportando rutas con espacios, caracteres Unicode y evitando el bloqueo de la tubería de Antigravity.

### 5.6. Skill Nativa: `akai-safe-recycle` (Protocolo de Borrado Seguro)

- **RF-17 (Ubiquitous):** EL SISTEMA dispondrá en `src/akai_brain/.agents/skills/akai-safe-recycle/` de una skill nativa provista de:
  1. Archivo `SKILL.md` con encabezado YAML (`name: akai-safe-recycle`, `description` indicando envío seguro de archivos y directorios a la Papelera de Reciclaje de Windows bajo confirmación verbal).
  2. La regla innegociable de doble confirmación verbal: ante una solicitud de eliminación, Akai DEBE preguntar explícitamente en `voz` si el usuario confirma enviar el elemento específico a la Papelera de Reciclaje, retornando `espera_respuesta: true` y sin invocar la herramienta de reciclaje en ese turno.
  3. Script determinista `scripts/recycle_item.py` en Python que ejecute la operación de descarte enviando el elemento única y exclusivamente a la Papelera de Reciclaje de Windows.
- **RF-18 (Event-driven):** CUANDO el usuario confirme verbalmente de forma afirmativa ('sí', 'confirmo', 'adelante', 'recíclalo'), EL SISTEMA ejecutará `scripts/recycle_item.py` pasando la ruta verificada, notificando el éxito o advertencia en `voz` y `texto_orbe`.
- **RF-19 (Unwanted behavior):** SI el usuario responde de manera negativa ('no', 'cancela', 'espera') o cambia de tema conversacional, ENTONCES EL SISTEMA abortará la operación de eliminación sin invocar `scripts/recycle_item.py` y confirmará la cancelación en `voz` retornando `espera_respuesta: false`.
- **RF-20 (Ubiquitous):** EL SISTEMA prohíbe de forma terminante cualquier instrucción de borrado destructivo o permanente (`os.remove`, `shutil.rmtree`, `Remove-Item` sin reciclaje o comando `del` de terminal).

### 5.7. Skill Nativa: `akai-os-control` (Lanzamiento de Aplicaciones y Consultas del SO)

- **RF-21 (Ubiquitous):** EL SISTEMA dispondrá en `src/akai_brain/.agents/skills/akai-os-control/` de una skill nativa provista de:
  1. Archivo `SKILL.md` con encabezado YAML (`name: akai-os-control`, `description` indicando localización y ejecución de aplicaciones oficiales reconocidas por Windows y consulta no destructiva de estado del sistema).
  2. Script determinista `scripts/launch_app.py` en Python para buscar y ejecutar programas indexando los accesos directos oficiales en `%ProgramData%\Microsoft\Windows\Start Menu\Programs`, `%AppData%\Microsoft\Windows\Start Menu\Programs` y la lista de aplicaciones empaquetadas registradas en el sistema (`Get-StartApps`).
  3. Script determinista `scripts/system_info.py` en Python para consultar información básica y segura del sistema (volumen actual, memoria, estado de batería o almacenamiento) sin requerir que el LLM redacte sentencias arbitrarias de PowerShell.
- **RF-22 (Event-driven):** CUANDO el usuario pida abrir o iniciar una aplicación por su nombre común (ej. "Abre Steam", "Inicia Discord", "Abre la calculadora"), EL SISTEMA invocará `scripts/launch_app.py`: si existe una coincidencia clara, la ejecutará de inmediato de forma desacoplada; si existe ambigüedad real entre dos o más programas distintos instalados, devolverá los candidatos para que Akai los muestre en tarjetas (`[1]`, `[2]`) en `modulo_izquierdo` y pregunte cuál abrir (`espera_respuesta: true`).

### 5.8. Skill Nativa: `akai-ltm-memory` (Gestión Estructurada de Recuerdos)

- **RF-23 (Ubiquitous):** EL SISTEMA dispondrá en `src/akai_brain/.agents/skills/akai-ltm-memory/` de una skill nativa provista de:
  1. Archivo `SKILL.md` con encabezado YAML (`name: akai-ltm-memory`, `description` indicando operaciones de lectura, incorporación, actualización y eliminación de recuerdos a largo plazo del usuario).
  2. Script determinista `scripts/manage_ltm.py` en Python para interactuar con `src/akai_brain/long_term_memory.json` manteniendo estrictamente el esquema JSON existente (`next_id`, `contexto_general`, `reglas`, `contexto_usuario`).
- **RF-24 (Event-driven):** CUANDO el usuario solicite recordar un hecho, regla o preferencia (o descartar un recuerdo previo por su ID o contenido), EL SISTEMA invocará `scripts/manage_ltm.py` con las banderas correspondientes (`--action add|get|update|delete`), actualizando el archivo local y confirmando la acción de forma concisa por voz.

---

## 6. Requisitos No Funcionales (RNF)

- **RNF-1 (Zero-Bloatware y Consumo de CPU en Reposo):** El entorno cognitivo y las 4 skills nativas no deben añadir procesos en segundo plano ni hilos de escucha activos permanentes. El consumo de CPU del asistente en modo reposo (*Standby*) debe permanecer en ~0% (promedio < 1.0% en AMD Ryzen 5 5500).
- **RNF-2 (Cero Asignación de VRAM - RTX 2060):** Toda la lógica de `AntigravityDaemon`, el subproceso `agy.exe` y los scripts en Python de las skills deben ejecutarse en espacio de CPU y memoria RAM convencional, consumiendo exactamente **0 MB de VRAM** en la tarjeta gráfica dedicada NVIDIA GeForce RTX 2060.
- **RNF-3 (Economía Estricta de Contexto y Tokens):**
  - La carga de contexto inicial en cada turno dentro de `src/akai_brain/` no debe superar los ~500 tokens (compuesto por los ~300 tokens de `AGENTS.md` y ~150-200 tokens de metadatos YAML de las 4 skills).
  - Se debe garantizar una reducción superior al 80% respecto a los ~2,800 tokens que consumía la inicialización en la raíz con el stack de programación SDD.
  - En los turnos conversacionales ordinarios dentro de una sesión activa (donde no se invoquen herramientas), el costo de tokens consumido debe corresponder únicamente al nuevo mensaje del usuario y la respuesta de Akai, sin retransmisión de historiales repetitivos.
- **RNF-4 (Latencia de Respuesta Rápida):**
  - Para respuestas puramente conversacionales (sin requerimiento de herramientas), el tiempo hasta la recepción del primer evento de voz no debe superar los 1.5 segundos.
  - Para ejecución de scripts deterministas locales (`open_item.py`, `recycle_item.py`, `launch_app.py`), el tiempo de ejecución del script en Python no debe superar los 250 milisegundos.
- **RNF-5 (Tolerancia a Fallos Silenciosa y Sin Diálogos Nativos):** Ningún error en la invocación de herramientas, fallas de Everything CLI o excepciones en scripts debe disparar ventanas emergentes del sistema operativo (`MessageBox`). En caso de excepción, el backend registrará el incidente en `logs/akai.log` y emitirá una respuesta suave de contingencia con `texto_orbe` descriptivo.
- **RNF-6 (Integridad de Sistema de Archivos y Portabilidad en Windows):** Los scripts deterministas de las skills deben procesar rutas con espacios en blanco (ej. `%USERPROFILE%\Desktop\Mi Archivo.txt`), caracteres internacionales y rutas relativas sin desbordamientos de buffer ni fallos de escape de caracteres en el JSON devuelto.

---

## 7. Casos de Uso (Flujos de Interacción)

### Caso de Uso 1: Arranque en Frío y Continuidad Inmediata con el Puente de Sesión
1. La computadora se enciende y el usuario ejecuta Akai por primera vez en el día (`_initialized_session == False`).
2. `AntigravityDaemon` inicia `agy.exe` fijando su directorio de trabajo en `src/akai_brain/`.
3. El usuario activa al asistente por voz diciendo: *"Oye Akai, buenos días"*.
4. El daemon detecta que es el turno inicial (#1), lee `src/akai_brain/long_term_memory.json` y los últimos intercambios en `src/akai_brain/last_session_context.json` (donde la noche anterior el usuario consultó el presupuesto de un proyecto).
5. Se inyecta por única vez este bloque de continuidad junto al saludo del usuario.
6. Akai responde en voz: *"¡Buenos días, Fabricio! Lista para hoy. ¿Retomamos la revisión del presupuesto del proyecto que vimos anoche?"*, con `texto_orbe: "Buenos días, Fabricio"`, `modulo_izquierdo: null`, `espera_respuesta: false`.
7. El daemon guarda este nuevo intercambio en `last_session_context.json` y marca `_initialized_session = True`.
8. En el turno #2, el usuario pregunta: *"¿Qué hora tienes?"*. El daemon envía únicamente el texto nuevo, sin reinyectar LTM ni el historial previo, respondiendo en menos de 1 segundo.

### Caso de Uso 2: Búsqueda MFT y Despliegue en Tarjetas Glassmorphism
1. El usuario dice: *"Akai, búscame los reportes financieros en PDF"*.
2. Akai identifica la necesidad de consultar la MFT y mediante Progressive Disclosure consulta la skill `akai-search-mft`.
3. La skill ejecuta `tools/es.exe reportes financieros .pdf -n 5` y devuelve los resultados locales.
4. Akai estructura su respuesta:
   - `voz`: *"Encontré cinco reportes en PDF en tu disco. Te los desplegué en el panel para que los revises."*
   - `texto_orbe`: *"5 reportes encontrados"*
   - `modulo_izquierdo`:
     ```markdown
     ### Reportes Financieros
     * [1] **Reporte_Q1_2026.pdf** — `D:\Documentos\Finanzas`
     * [2] **Reporte_Anual_2025.pdf** — `D:\Documentos\Finanzas`
     * [3] **Reporte_Preliminar.pdf** — `%USERPROFILE%\Downloads`
     ```
   - `espera_respuesta`: `false`
5. La interfaz visual detecta contenido en `modulo_izquierdo` y expande el previsualizador lateral Glassmorphism instantáneamente.

### Caso de Uso 3: Apertura Segura de Archivos con Nombres Complejos
1. Tras la búsqueda del Caso 2, el usuario dice: *"Abre el número dos"*.
2. Akai relaciona el contexto con el elemento `[2]` (`D:\Documentos\Finanzas\Reporte_Anual_2025.pdf`).
3. Akai activa el script de la skill `akai-search-mft`:
   `python scripts/open_item.py "D:\Documentos\Finanzas\Reporte_Anual_2025.pdf"`
4. El script invoca la apertura mediante el sistema operativo en un proceso desacoplado sin bloquear a Python.
5. Akai confirma:
   - `voz`: *"Abriendo el reporte anual de 2025 en tu lector predeterminado."*
   - `texto_orbe`: *"Abriendo Reporte_Anual_2025.pdf"*
   - `modulo_izquierdo`: `null`
   - `espera_respuesta`: `false`

### Caso de Uso 4: Protocolo de Doble Confirmación y Envío a Papelera de Reciclaje
1. El usuario dice: *"Akai, elimina el archivo borrador_viejo.docx de mi escritorio"*.
2. Akai identifica la intención de borrado y consulta la skill `akai-safe-recycle`.
3. Respetando la regla innegociable, Akai no ejecuta ninguna eliminación y formula:
   - `voz`: *"¿Estás seguro de que deseas enviar el archivo borrador viejo a la papelera de reciclaje?"*
   - `texto_orbe`: *"¿Enviar a papelera?"*
   - `modulo_izquierdo`: null
   - `espera_respuesta`: `true`
4. El visualizador mantiene el orbe en escucha activa. El usuario dice: *"Sí, adelante, envíalo"*.
5. Akai recibe la confirmación positiva e invoca el script seguro:
   `python scripts/recycle_item.py "%USERPROFILE%\Desktop\borrador_viejo.docx"`
6. El archivo es trasladado a la Papelera de Reciclaje de Windows mediante la API del sistema operativo.
7. Akai confirma:
   - `voz`: *"Listo, el archivo fue enviado a la papelera de reciclaje."*
   - `texto_orbe`: *"Enviado a la papelera"*
   - `modulo_izquierdo`: `null`
   - `espera_respuesta`: `false`

### Caso de Uso 5: Apertura de Programa Oficial vía `akai-os-control`
1. El usuario dice: *"Oye Akai, abre Spotify"*.
2. Akai consulta la skill `akai-os-control` y ejecuta:
   `python scripts/launch_app.py "Spotify"`
3. El script busca coincidencias en los directorios de accesos directos de Start Menu y en las aplicaciones UWP registradas, localizando el acceso oficial de Spotify y lanzándolo desacoplado.
4. Akai responde:
   - `voz`: *"Abriendo Spotify."*
   - `texto_orbe`: *"Iniciando Spotify"*
   - `modulo_izquierdo`: `null`
   - `espera_respuesta`: `false`

### Caso de Uso 6: Gestión Autónoma de Memoria a Largo Plazo
1. El usuario menciona: *"Akai, acuérdate de que mi cumpleaños es el 14 de mayo"*.
2. Akai reconoce una directiva de memoria permanente y mediante la skill `akai-ltm-memory` ejecuta:
   `python scripts/manage_ltm.py --action add --category contexto_usuario --title "Cumpleaños" --content "El cumpleaños de Fabricio es el 14 de mayo"`
3. El script actualiza de manera segura `src/akai_brain/long_term_memory.json` preservando la integridad del formato JSON y actualizando el contador `next_id`.
4. Akai confirma:
   - `voz`: *"Anotado en mi memoria. Lo recordaré."*
   - `texto_orbe`: *"Cumpleaños recordado"*
   - `modulo_izquierdo`: `null`
   - `espera_respuesta`: `false`

---

## 8. Casos Límite y Contingencias

1. **Archivo `last_session_context.json` Inexistente o Corrupto:** Si el archivo no existe o contiene sintaxis no válida en el arranque en frío, el sistema debe capturar el error de forma silenciosa, inicializar una lista vacía y proceder normalmente sin interrumpir el arranque.
2. **Archivo a Abrir No Encontrado o con Bloqueo de Acceso:** Si en `open_item.py` la ruta objetivo fue movida o requiere privilegios elevados no concedidos, el script debe retornar un código de salida descriptivo sin levantar excepciones no controladas. Akai debe comunicar en `voz` de forma amable que el archivo no pudo ser localizado o abierto.
3. **Rechazo o Cambio de Opinión en Borrado Seguro:** Si tras la pregunta de confirmación el usuario dice *"No, mejor déjalo ahí"* o formula una pregunta distinta, Akai debe omitir el borrado, responder de acuerdo a la nueva intención y desactivar la confirmación.
4. **Programa No Encontrado en el Catálogo de Windows:** Si `launch_app.py` no encuentra ninguna coincidencia para el término solicitado en Start Menu ni Get-StartApps, el script notificará la ausencia a Akai, quien informará por voz que no localizó la aplicación instalada sugiriendo el nombre exacto o una búsqueda alternativa en disco.
5. **Cierre Inesperado del Proceso `agy.exe`:** Si el subproceso finaliza intempestivamente durante una instrucción, `AntigravityDaemon` capturará el evento, reiniciará el proceso en caliente y emitirá el mensaje de contingencia suave en el Dock sin mostrar cuadros de error de Windows.

---

## 9. Fuera de Alcance

- **Ecosistema MCP Extendido (Roadmap Sección 6.4):** La integración de servidores MCP externos para Home Assistant (domótica), GitHub y Spotify queda formalmente excluida de esta especificación v1.0 y reservada para una spec posterior.
- **Portabilidad Universal Multi-Proveedor (Roadmap Sección 6.5):** La conmutación de backend hacia Claude Code u otros motores alternativos queda aplazada para fases posteriores a la v1.0.
- **Empaquetado a Binario Cerrado (`.exe` compilado):** Queda prohibida la compilación o empaquetado del código de Akai en binarios cerrados; todo el proyecto se mantendrá en texto plano y código abierto dentro del repositorio.
- **Migración a Carpetas Ocultas del Sistema (`AppData`):** El cerebro y memorias de Akai vivirán en `src/akai_brain/` dentro del árbol del repositorio, evitando traslados opacos fuera del workspace de trabajo.
- **Borrado Permanente Directo:** Queda terminantemente vetada cualquier función de borrado que omita la Papelera de Reciclaje de Windows.
- **Adición de Campos de Entrada de Texto en UI:** La interfaz visual continúa siendo audio-reactiva y de visualización pura, sin controles de input de texto.

---

## 10. Criterios de Aceptación y Finalización

1. **Aislamiento Cognitivo Efectivo en `src/akai_brain/`:**
   - `AntigravityDaemon` ejecuta `agy.exe` con `cwd` fijado en `src/akai_brain/`.
   - El escaneo ascendente de Antigravity CLI se detiene en `src/akai_brain/` gracias al marcador de frontera de raíz, impidiendo la lectura del `AGENTS.md` de desarrollo de la raíz y de las 16 skills SDD de ingeniería.
   - El archivo `.gitignore` del proyecto contiene la regla para ignorar el marcador de frontera interno de `src/akai_brain/`, manteniendo los archivos de Akai bajo seguimiento normal en Git.
   - La bandera `--disable-slash-commands` ha sido removida del lanzamiento del demonio.
2. **`AGENTS.md` Propio y Contrato de 4 Campos:**
   - Existe el archivo `src/akai_brain/AGENTS.md` con un peso aproximado de 300 tokens, definiendo la personalidad técnica/femenina de Akai y las restricciones del Contrato de 4 Campos JSON.
   - El parser valida estrictamente las salidas asegurando que `voz` sea fluido, `texto_orbe` sea menor o igual a 60 caracteres y `modulo_izquierdo` reciba `null` o markdown enriquecido.
3. **Puente de Sesión en Frío Verificado:**
   - Los turnos conversacionales completados se registran de forma continua en `src/akai_brain/last_session_context.json`.
   - El archivo almacena como máximo los últimos 10 intercambios (20 mensajes) bajo política FIFO.
   - Al reiniciar el proceso de Akai por completo, en el mensaje #1 se inyecta el historial previo junto a `long_term_memory.json`.
   - A partir del mensaje #2, los mensajes se envían de forma directa sin sobrecarga repetitiva de tokens.
4. **Purga de Elementos Legados Realizada:**
   - Los archivos `chat_history.json` y `src/backend/memory_manager.py` han sido eliminados del repositorio.
   - Ningún módulo de `src/backend/` conserva referencias ni dependencias a dichos archivos.
5. **Las Cuatro Skills Nativas Operativas con Progressive Disclosure:**
   - Existen las carpetas y archivos correspondientes en `src/akai_brain/.agents/skills/`:
     - `akai-search-mft/SKILL.md` y `scripts/open_item.py`.
     - `akai-safe-recycle/SKILL.md` y `scripts/recycle_item.py`.
     - `akai-os-control/SKILL.md`, `scripts/launch_app.py` y `scripts/system_info.py`.
     - `akai-ltm-memory/SKILL.md` y `scripts/manage_ltm.py`.
   - En conversaciones casuales, las skills permanecen en reposo y consumen 0 tokens de instrucciones detalladas.
   - Ante la petición de borrado de un archivo, Akai exige confirmación verbal obligatoria y el descarte se realiza únicamente a la Papelera de Reciclaje.
   - La apertura de aplicaciones oficiales y de archivos con espacios se ejecuta de forma desacoplada y sin errores.
6. **Cumplimiento de Reglas Constitucionales y RNF:**
   - CPU en reposo en ~0% y 0 MB VRAM consumidos en la NVIDIA RTX 2060.
   - Tolerancia a fallos silenciosa: ninguna excepción provoca cuadros de diálogo nativos de Windows.
