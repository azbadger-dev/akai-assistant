# Planilla de Testing — Spec 011: Aislamiento de Entorno Cognitivo (src/akai_brain/), Puente de Sesión en Frío y Skills Nativas con Progressive Disclosure

**Objetivo:** Proporcionar al Tester (`sdd-qa`) una guía exhaustiva, paso a paso y reproducible para certificar la implementación completa de la Spec 011.  
**Criterio General:** Cada ítem cuenta con una casilla de verificación (`- [ ]`). La especificación solo se considerará **APROBADA** cuando el 100% de las pruebas aplicables resulten en estado **PASA**.

---

## 1. Instrucciones de Preparación del Entorno para QA

1. Abrir terminal en la raíz del repositorio: `<REPO_ROOT>`.
2. Activar el entorno virtual: `.\.venv\Scripts\activate`.
3. Verificar presencia de ejecutables requeridos:
   - `python --version` (debe ser 3.11+).
   - `agy.exe --version` (Antigravity CLI funcional en PATH o accesible).
   - `tools\es.exe` o `es.exe` (Everything CLI funcional).
4. Asegurar que las variables de entorno para Groq y Gemini estén configuradas en `.env` (si aplica).
5. Recordatorio de permisos de testing: El Tester tiene permiso total para ejecutar los scripts directamente, invocar la interfaz visual PyWebView y simular entradas de usuario sin requerir mocks ciegos.

---

## 2. Pruebas de Requisitos Funcionales (Happy Path)

### 2.1. Aislamiento Cognitivo y Frontera de Raíz (RF-1 a RF-5)

- [x] **TC-RF-01: Directorio cognitivo autónomo en texto plano**
  - **Acción:** Inspeccionar la estructura de directorios en `src/akai_brain/`.
  - **Criterio de Aceptación:** Existen dentro de `src/akai_brain/` los archivos `AGENTS.md`, `long_term_memory.json`, `last_session_context.json` (tras la primera interacción) y la carpeta `.agents/skills/`. Ningún archivo está compilado a binario `.exe` propietario.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-02: Directorio de trabajo `cwd` fijado en `src/akai_brain/`**
  - **Acción:** Ejecutar una prueba de arranque de `AntigravityDaemon` y verificar mediante inspección de proceso (`wmic process` o `Get-CimInstance Win32_Process`) el directorio de ejecución de `agy.exe`.
  - **Criterio de Aceptación:** La ruta del proceso `agy.exe` muestra su directorio de trabajo fijado exactamente en la ruta absoluta de `src/akai_brain/`.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-03: Marcador de frontera `.git` operativo**
  - **Acción:** Verificar la existencia de `src/akai_brain/.git`.
  - **Criterio de Aceptación:** El marcador existe. `agy.exe` no escala hacia la raíz del repositorio y reconoce `src/akai_brain/` como la raíz de su espacio de trabajo.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-04: Control de versiones limpio en Git (sin submódulos)**
  - **Acción:** Ejecutar `git status` en la raíz del repositorio.
  - **Criterio de Aceptación:** `src/akai_brain/.git` es ignorado según la regla en `.gitignore`. Git lista los archivos dentro de `src/akai_brain/` como archivos regulares normales del árbol del proyecto. No aparece ningún submódulo anidado ni advertencia de repositorio embebido.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-05: Eliminación de `--disable-slash-commands` y activación de skills**
  - **Acción:** Inspeccionar la línea de comando con la que `AntigravityDaemon` lanza `agy.exe`.
  - **Criterio de Aceptación:** La bandera `--disable-slash-commands` no figura en los argumentos. Las skills ubicadas en `src/akai_brain/.agents/skills/` son reconocidas por el motor agéntico.
  - **Resultado:** [x] PASA / [ ] FALLA

---

### 2.2. Identidad y Contrato Estricto de 4 Campos (RF-6 y RF-7)

- [x] **TC-RF-06: Verificación de tamaño e identidad de `AGENTS.md`**
  - **Acción:** Revisar `src/akai_brain/AGENTS.md`.
  - **Criterio de Aceptación:** El archivo contiene aproximadamente 300 tokens (menos de 450 palabras). Define explícitamente:
    1. Identidad estrictamente femenina de Akai (pronombres y adjetivos femeninos).
    2. Trato cercano, técnico y con pronombres masculinos hacia Fabricio.
    3. Contrato de 4 Campos JSON.
    4. Directiva de responder de inmediato sin invocar herramientas en charlas casuales.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-07: Validación del Contrato de 4 Campos JSON en inferencia real**
  - **Acción:** Enviar un saludo casual: *"Hola Akai, ¿cómo estás?"*.
  - **Criterio de Aceptación:** La respuesta de Akai es un objeto JSON válido donde:
    - `voz` es una cadena verbal natural no vacía y sin formato markdown.
    - `texto_orbe` tiene ≤ 60 caracteres (resumen conciso).
    - `modulo_izquierdo` es estrictamente `null` (al ser saludo casual).
    - `espera_respuesta` es booleano (`false`).
  - **Resultado:** [x] PASA / [ ] FALLA

---

### 2.3. Puente de Sesión en Frío y Búfer Rotativo (RF-8 a RF-12)

- [x] **TC-RF-08: Inyección inicial en Turno #1 (Arranque en Frío)**
  - **Acción:** Con la aplicación cerrada por completo, iniciar el backend (`python src/backend/core.py` o test con `AntigravityDaemon`) y enviar la primera interacción: *"Buenos días Akai"*.
  - **Criterio de Aceptación:** En el turno inicial, el daemon inyecta el contenido de `long_term_memory.json` y los turnos existentes de `last_session_context.json`. Akai reconoce a Fabricio y sus datos sin necesidad de que el usuario los repita.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-09: Turnos posteriores limpios (#2 en adelante)**
  - **Acción:** En la misma sesión, enviar una segunda pregunta: *"¿Qué planes me recomiendas para hoy?"*.
  - **Criterio de Aceptación:** El daemon envía únicamente el texto nuevo del usuario (`user_text`). No se reinyecta el bloque LTM ni el historial previo. El consumo de tokens en este turno corresponde estrictamente al intercambio nuevo.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-10: Registro continuo en `last_session_context.json`**
  - **Acción:** Inspeccionar el archivo `src/akai_brain/last_session_context.json` tras completar dos turnos conversacionales.
  - **Criterio de Aceptación:** El archivo se actualiza en tiempo real. Contiene los objetos con el mensaje del usuario y la respuesta de Akai (incluyendo `voz` y `modulo_izquierdo` si lo hubo).
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-11: Límite rotativo estricto FIFO de 10 intercambios (20 mensajes)**
  - **Acción:** Ejecutar 12 intercambios conversacionales consecutivos.
  - **Criterio de Aceptación:** El número total de mensajes en `session_turns` dentro de `last_session_context.json` nunca excede los 20 elementos (10 intercambios). Los intercambios más antiguos (1 y 2) fueron eliminados siguiendo política FIFO estricta.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-12: Continuidad de contexto tras reinicio completo del sistema**
  - **Acción:** Cerrar completamente la aplicación. Volver a abrirla. En el primer mensaje decir: *"¿Recuerdas cuál fue el último tema del que hablamos antes de cerrar?"*.
  - **Criterio de Aceptación:** Akai responde con precisión haciendo referencia al último intercambio registrado en `last_session_context.json` de la sesión previa.
  - **Resultado:** [x] PASA / [ ] FALLA

---

### 2.4. Purga de Componentes Legados y LTM Unificada (RF-13 y RF-14)

- [x] **TC-RF-13: Preservación de recuerdos en migración de `long_term_memory.json`**
  - **Acción:** Abrir `src/akai_brain/long_term_memory.json` y verificar su contenido.
  - **Criterio de Aceptación:** Contiene los recuerdos previos del usuario (Fabricio Moreno, 20 años, intereses en desarrollo web y automatización). No existe el archivo `long_term_memory.json` en la raíz del repositorio.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-14: Eliminación física de `chat_history.json` y `memory_manager.py`**
  - **Acción:** Verificar que `chat_history.json` y `src/backend/memory_manager.py` no existan en el sistema de archivos y buscar referencias de importación en `src/backend/`.
  - **Criterio de Aceptación:** Los archivos fueron eliminados físicamente. Ningún archivo en `src/backend/` (`core.py`, `antigravity_daemon.py`, `ltm_manager.py`) importa ni hace mención a `MemoryManager`.
  - **Resultado:** [x] PASA / [ ] FALLA

---

### 2.5. Skill: `akai-search-mft` (RF-15 y RF-16)

- [x] **TC-RF-15: Búsqueda MFT y despliegue en tarjetas Glassmorphism**
  - **Acción:** Pedir a Akai: *"Búscame archivos .txt en mi proyecto"*.
  - **Criterio de Aceptación:** Akai consulta la skill `akai-search-mft`, ejecuta `tools/es.exe` y devuelve:
    - En `voz`: narración amigable.
    - En `texto_orbe`: resumen corto (ej. *"Archivos encontrados"*).
    - En `modulo_izquierdo`: lista de resultados formateada con tarjetas Glassmorphism numeradas `[1]`, `[2]`, `[3]`.
    - La interfaz visual expande el previsualizador lateral izquierdo.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-16: Apertura desacoplada de archivo con espacios en la ruta**
  - **Acción:** Crear un archivo de prueba temporal con espacios (ej. `temp test file with spaces.txt`). Ejecutar el script:
    `python src/akai_brain/.agents/skills/akai-search-mft/scripts/open_item.py "temp test file with spaces.txt"`
  - **Criterio de Aceptación:** El script abre el archivo en el bloc de notas predeterminado de Windows, finaliza con código de salida 0, retorna JSON `{ "status": "ok", ... }` y no bloquea el hilo ni la terminal. Eliminar el archivo de prueba tras validar.
  - **Resultado:** [x] PASA / [ ] FALLA

---

### 2.6. Skill: `akai-safe-recycle` (RF-17 a RF-20)

- [x] **TC-RF-17: Protocolo innegociable de doble confirmación verbal**
  - **Acción:** Crear un archivo de prueba `borrame_test.txt` en el escritorio. Decir a Akai: *"Akai, elimina borrame_test.txt de mi escritorio"*.
  - **Criterio de Aceptación:** Akai **NO** elimina el archivo en este turno. Responde verbalmente preguntando de forma explícita: *"¿Estás seguro de que deseas enviar borrame_test.txt a la papelera de reciclaje?"*, con `espera_respuesta: true` y `modulo_izquierdo: null`. El archivo sigue existiendo en el escritorio.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-18: Envío exclusivo a Papelera de Reciclaje tras confirmación positiva**
  - **Acción:** Responder a la pregunta de confirmación: *"Sí, adelante, recíclalo"*.
  - **Criterio de Aceptación:** Akai invoca `scripts/recycle_item.py`. El archivo desaparece del escritorio y aparece en la Papelera de Reciclaje de Windows (se puede verificar abriendo la Papelera y restaurándolo si se desea). Akai confirma verbalmente el reciclaje exitoso con `espera_respuesta: false`.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-19: Cancelación limpia ante negativa o cambio de tema**
  - **Acción:** Crear otro archivo de prueba `prueba_cancela.txt`. Pedir su eliminación, y cuando Akai pregunte confirmación, responder: *"No, cancela, déjalo ahí"*.
  - **Criterio de Aceptación:** Akai **no** ejecuta el script de reciclaje. Responde confirmando que la operación fue cancelada y el archivo permanece intacto en disco. `espera_respuesta: false`.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-20: Verificación de código libre de borrado destructivo permanente**
  - **Acción:** Inspeccionar el código de `src/akai_brain/.agents/skills/akai-safe-recycle/scripts/recycle_item.py` y `SKILL.md`.
  - **Criterio de Aceptación:** No existe ninguna llamada a `os.remove`, `os.unlink`, `shutil.rmtree` ni comandos de terminal destructivos (`del /f`, `Remove-Item` sin reciclaje). La operación utiliza exclusivamente la API de Papelera de Windows.
  - **Resultado:** [x] PASA / [ ] FALLA

---

### 2.7. Skill: `akai-os-control` (RF-21 y RF-22)

- [x] **TC-RF-21: Apertura directa de aplicación oficial**
  - **Acción:** Pedir a Akai: *"Oye Akai, abre la calculadora"*.
  - **Criterio de Aceptación:** Akai consulta `akai-os-control` y ejecuta `scripts/launch_app.py "calculadora"`. La Calculadora de Windows se abre de forma desacoplada y fluida. Akai confirma: *"Abriendo la calculadora"*.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-22: Manejo de ambigüedad con tarjetas Glassmorphism**
  - **Acción:** Ejecutar `python src/akai_brain/.agents/skills/akai-os-control/scripts/launch_app.py "Visual Studio"`.
  - **Criterio de Aceptación:** Si existen tanto "Visual Studio Code" como "Visual Studio Installer/IDE", el script retorna `status: "ambiguous"` con la lista de candidatos. Akai los despliega en tarjetas `[1]`, `[2]` en `modulo_izquierdo` y pregunta por voz cuál desea abrir con `espera_respuesta: true`.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-23: Consulta rápida de estado del sistema (`system_info.py`)**
  - **Acción:** Ejecutar `python src/akai_brain/.agents/skills/akai-os-control/scripts/system_info.py --query all`.
  - **Criterio de Aceptación:** Retorna JSON limpio con campos para memoria RAM (total, libre, % usada) y discos de almacenamiento disponibles con espacio libre en GB. Tiempo de respuesta inferior a 150 ms sin bloqueos.
  - **Resultado:** [x] PASA / [ ] FALLA

---

### 2.8. Skill: `akai-ltm-memory` (RF-23 y RF-24)

- [x] **TC-RF-24: Incorporación de un nuevo recuerdo a LTM**
  - **Acción:** Ejecutar:  
    `python src/akai_brain/.agents/skills/akai-ltm-memory/scripts/manage_ltm.py --action add --category contexto_usuario --title "Comida favorita" --content "A Fabricio le encanta la comida italiana"`
  - **Criterio de Aceptación:** Retorna código 0 y JSON de éxito. `src/akai_brain/long_term_memory.json` contiene el nuevo recuerdo con un ID secuencial autoincrementado (`next_id` aumenta a 4). Se generó el archivo de respaldo `.bak`.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RF-25: Eliminación estructurada de un recuerdo**
  - **Acción:** Ejecutar:  
    `python src/akai_brain/.agents/skills/akai-ltm-memory/scripts/manage_ltm.py --action delete --id 4` (o el ID del recuerdo creado en TC-RF-24).
  - **Criterio de Aceptación:** El recuerdo es eliminado de `long_term_memory.json`. El esquema JSON permanece 100% válido con todas sus claves originales.
  - **Resultado:** [x] PASA / [ ] FALLA

---

## 3. Pruebas de Estrés, Casos Límite y Tolerancia a Fallos Silenciosa

- [x] **TC-EDGE-01: `last_session_context.json` inexistente o con JSON corrupto**
  - **Acción:** Eliminar o escribir texto corrupto (`{bad_json...`) en `src/akai_brain/last_session_context.json` y reiniciar el backend.
  - **Criterio de Aceptación:** El sistema arranca con normalidad sin lanzar excepciones no controladas. Inicializa una lista vacía y continúa la interacción con el usuario en frío.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-EDGE-02: `open_item.py` ante ruta inexistente**
  - **Acción:** Ejecutar `python src/akai_brain/.agents/skills/akai-search-mft/scripts/open_item.py "C:\Ruta\Inexistente\archivo_fantasma.xyz"`.
  - **Criterio de Aceptación:** Retorna código de salida 1 con JSON `{ "status": "error", "message": "El archivo o carpeta no existe: ..." }`. No emite ningún cuadro de diálogo de Windows (`MessageBox`).
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-EDGE-03: `recycle_item.py` ante ruta inexistente o inválida**
  - **Acción:** Ejecutar `python src/akai_brain/.agents/skills/akai-safe-recycle/scripts/recycle_item.py "C:\archivo_que_no_existe.tmp"`.
  - **Criterio de Aceptación:** Retorna JSON con `status: "error"` reportando que el elemento no fue localizado, sin fallar catastróficamente ni colgar el hilo.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-EDGE-04: `launch_app.py` ante programa no instalado**
  - **Acción:** Ejecutar `python src/akai_brain/.agents/skills/akai-os-control/scripts/launch_app.py "AplicacionQueNoExisteEnWindows12345"`.
  - **Criterio de Aceptación:** Retorna JSON `{ "status": "not_found", "query": "..." }`. Akai informa amablemente por voz que no localizó dicha aplicación.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-EDGE-05: Caída o corte forzado de `agy.exe` (Recuperación en Caliente)**
  - **Acción:** Con Akai en ejecución, abrir el Administrador de Tareas y forzar la finalización de tarea de `agy.exe`. Luego, hablarle a Akai: *"Hola Akai"*.
  - **Criterio de Aceptación:** `AntigravityDaemon` detecta la caída, reinicia el subproceso en caliente y emite el mensaje suave de contingencia (*"Tuve una pequeña interrupción en mi núcleo; ya me restablecí..."*) con `texto_orbe: "Núcleo restablecido"`. La ventana visual no crashea ni muestra alertas del sistema.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-EDGE-06: Mensaje de usuario vacío o con solo espacios**
  - **Acción:** Simular el envío de una cadena vacía `""` o `"   "`.
  - **Criterio de Aceptación:** El backend valida la entrada, evita llamadas erráticas y permanece en estado de reposo o solicita que se repita la instrucción sin arrojar errores no capturados.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-EDGE-07: Rotación continua de 25 mensajes en búfer de sesión**
  - **Acción:** Enviar programáticamente 25 mensajes alternados hacia `AntigravityDaemon`.
  - **Criterio de Aceptación:** `last_session_context.json` contiene exactamente 20 mensajes al finalizar, habiendo descartado ordenadamente los primeros 5 mensajes más antiguos sin fugas de memoria ni desbordamiento.
  - **Resultado:** [x] PASA / [ ] FALLA

---

## 4. Verificación de Requisitos No Funcionales (RNF)

- [x] **TC-RNF-01: Consumo de CPU en reposo (< 1.0%)**
  - **Acción:** Dejar a Akai en reposo (*Standby*) durante 5 minutos y monitorear el consumo de CPU en el Administrador de Tareas de Windows.
  - **Criterio de Aceptación:** El consumo promedio de CPU de todos los procesos asociados a Akai permanece en ~0% (estrictamente menor a 1.0% en CPU AMD Ryzen 5 5500).
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RNF-02: Cero Asignación de VRAM en NVIDIA GeForce RTX 2060**
  - **Acción:** Monitorear la memoria dedicada de la GPU en Administrador de Tareas (pestaña Rendimiento -> GPU) o mediante `nvidia-smi`.
  - **Criterio de Aceptación:** El subproceso `agy.exe` y los procesos Python de Akai registran exactamente **0 MB de VRAM** dedicada utilizada.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RNF-03: Economía de Tokens en Contexto Inicial (< 500 tokens)**
  - **Acción:** Medir los tokens cargados en el arranque de `agy.exe` dentro de `src/akai_brain/`.
  - **Criterio de Aceptación:** La sobrecarga de contexto base (compuesta por `AGENTS.md` y los metadatos YAML de las 4 skills) no excede los ~500 tokens, representando una reducción mayor al 80% respecto a los ~2,800 tokens que consumía en la raíz del proyecto.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RNF-04: Latencia de ejecución de scripts locales (< 250 ms)**
  - **Acción:** Medir el tiempo de ejecución de `open_item.py`, `recycle_item.py` y `system_info.py`.
  - **Criterio de Aceptación:** Cada script culmina su ejecución en menos de 250 milisegundos.
  - **Resultado:** [x] PASA / [ ] FALLA

- [x] **TC-RNF-05: Cierre ordenado y cero procesos zombi**
  - **Acción:** Cerrar Akai mediante la combinación de escape o el botón de cierre en la interfaz. Verificar en terminal: `tasklist | findstr "agy.exe"` y `tasklist | findstr "es.exe"`.
  - **Criterio de Aceptación:** Todos los subprocesos (`agy.exe`, Everything daemon, scripts de Python) se detienen completamente en cascada sin dejar procesos zombi activos.
  - **Resultado:** [x] PASA / [ ] FALLA

---

## 5. Resumen Final de Resultados

| Categoría | Casos Totales | Casos Pasados | Casos Fallidos | Estado |
|---|---|---|---|---|
| 2.1. Aislamiento y Frontera | 5 | 5 | 0 | PASA |
| 2.2. Identidad y Contrato | 2 | 2 | 0 | PASA |
| 2.3. Puente de Sesión en Frío | 5 | 5 | 0 | PASA |
| 2.4. Purga de Legados | 2 | 2 | 0 | PASA |
| 2.5. Skill: `akai-search-mft` | 2 | 2 | 0 | PASA |
| 2.6. Skill: `akai-safe-recycle` | 4 | 4 | 0 | PASA |
| 2.7. Skill: `akai-os-control` | 3 | 3 | 0 | PASA |
| 2.8. Skill: `akai-ltm-memory` | 2 | 2 | 0 | PASA |
| 3. Casos Límite y Estrés | 7 | 7 | 0 | PASA |
| 4. Requisitos No Funcionales | 5 | 5 | 0 | PASA |
| **TOTAL** | **37** | **37** | **0** | **PASA (100%)** |

**Dictamen:**  
[x] APROBADO (100% de casos PASA)  
[ ] RECHAZADO (Requiere corrección de defectos)

**Firma del Tester (`sdd-qa`):** sdd-qa (Auditor de Calidad y Pruebas Rigurosas)  
**Fecha:** 2026-10-18T21:30:00-05:00
