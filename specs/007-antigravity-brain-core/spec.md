# Spec 007 — Antigravity Brain Core (Reestructuración del Cerebro Principal de Akai)

**Estado:** Aprobada  
**Fecha:** 2026-10-15  
**Área:** Inteligencia Central, Razonamiento, Ejecución en SO y Streaming  

---

## 1. Motivación y Contexto

Hasta la fecha, Akai OS Assistant utilizaba un cliente de inferencia directa en la nube (`llm_client.py`) basado en llamadas puntuales a Groq/Gemini con un esquema JSON rígido de un solo turno. Este modelo inicial presenta limitaciones fundamentales:
1. **Falta de razonamiento de múltiples pasos:** El modelo debía adivinar de una sola vez la acción a realizar, sin capacidad para inspeccionar el entorno, corregir errores o encadenar herramientas.
2. **Ausencia de autonomía en el sistema operativo:** Para ejecutar tareas en Windows (búsqueda de archivos, manipulación de ventanas, comandos de sistema), el backend de Python debía programar controladores ad-hoc y parseadores frágiles de intents.
3. **Carencia de feedback en vivo:** Durante los segundos en que el modelo generaba su respuesta, la interfaz de usuario permanecía ciega y estática, sin reflejar el proceso mental o las acciones intermedias.

Para dar el salto definitivo hacia un verdadero asistente inteligente a nivel de sistema operativo, se reestructura el cerebro central de Akai sustituyendo `llm_client.py` por **Antigravity (`agy.exe`)**. Antigravity opera como un motor de razonamiento continuo y agente con autonomía completa para ejecutar herramientas nativas del sistema operativo (PowerShell, CMD, manipulación de archivos y búsqueda web).

La integración debe satisfacer tres pilares innegociables:
- **Streaming y feedback continuo:** PyWebView debe recibir en tiempo real lo que Akai está pensando y ejecutando antes de entregar la respuesta final.
- **Identidad femenina y memoria persistente:** Preservar la personalidad de Akai y su memoria a largo plazo local (`long_term_memory.json`) completamente aislada del perfil global de Antigravity.
- **Compatibilidad con la arquitectura existente (Zero-Bloatware):** Respetar el contrato de 4 campos consumido por la interfaz gráfica y el motor TTS, sin añadir frameworks pesados ni comprometer la GPU NVIDIA RTX 2060.

---

## 2. Definición del Motor y Enlace Técnico

- **Motor Central:** Binario ejecutable de Antigravity (`agy.exe`) operando en modo demonio persistente en segundo plano.
- **Modo de Comunicación:** Tuberías estándar del sistema operativo (`stdin` / `stdout`) utilizando NDJSON (Newline Delimited JSON).
- **Parámetros del Demonio:** Flags de streaming JSON bidireccional y autonomía total de herramientas:
  `--input-format stream-json --output-format stream-json --dangerously-skip-permissions`.
- **Búsqueda Indexada:** Voidtools Everything CLI (`es.exe`) ejecutado de forma transparente por Antigravity mediante comandos directos de PowerShell.
- **Aislamiento de Memoria:** Memoria a largo plazo alojada estrictamente en el archivo local del proyecto `long_term_memory.json`, sin sincronización en carpetas globales del sistema operativo.

---

## 3. Requerimientos Funcionales (EARS)

### RF-1: Proceso Demonio Persistente de Razonamiento
- **CUANDO** el núcleo de Akai OS Assistant se inicia, **EL SISTEMA DEBE** arrancar y mantener activo un proceso demonio en segundo plano ejecutando `agy.exe` con los modificadores `--input-format stream-json --output-format stream-json --dangerously-skip-permissions`.
- **MIENTRAS** el proceso demonio esté en ejecución, **EL SISTEMA DEBE** mantener abiertas las tuberías estándar (`stdin` y `stdout`) para el intercambio asíncrono y continuo de mensajes sin reinicializar el proceso en cada interacción.

### RF-2: Autonomía Operativa en el Sistema Operativo (PowerShell / CMD)
- **CUANDO** una instrucción del usuario requiera consultar información del sistema, gestionar procesos, interactuar con el portapapeles, manipular archivos o administrar aplicaciones en Windows, **EL SISTEMA DEBE** permitir que Antigravity ejecute de forma autónoma comandos nativos de PowerShell o CMD y analice su salida estándar para elaborar la solución.
- **SI** un comando ejecutado por Antigravity devuelve un código de error o stderr en el sistema operativo, **ENTONCES EL SISTEMA DEBE** permitir que Antigravity analice el fallo, formule un paso de corrección o responda al usuario de manera informada y natural.

### RF-3: Búsqueda Ultrarrápida con Everything CLI (`tools/es.exe`)
- **CUANDO** el usuario solicite localizar archivos, carpetas o extensiones en el almacenamiento local, **EL SISTEMA DEBE** permitir que Antigravity invoque la utilidad `es.exe` ubicada en la carpeta local `tools/es.exe` del proyecto mediante la línea de comandos de Windows, garantizando portabilidad sin depender del PATH global.
- **CUANDO** se obtengan los resultados de búsqueda de `es.exe`, **EL SISTEMA DEBE** estructurar la salida para que Antigravity pueda seleccionar, abrir o presentar las rutas encontradas en la interfaz de usuario.

### RF-4: Streaming de Pensamiento y Feedback en Vivo en la UI
- **MIENTRAS** Antigravity esté procesando una solicitud (generando pensamientos internos o invocando herramientas como PowerShell o búsqueda web), **EL SISTEMA DEBE** capturar los eventos NDJSON intermedios emitidos por `stdout` en tiempo real.
- **MIENTRAS** se reciban eventos intermedios de razonamiento y herramientas, **EL SISTEMA DEBE** despachar dichos eventos de inmediato hacia el campo central `texto_orbe` debajo del visualizador en PyWebView, mostrando indicadores dinámicos y concisos (ej. `[Pensando...]`, `[Consultando Everything...]`, `[Ejecutando PowerShell...]`, `[Investigando en la web...]`) mientras el orbe pulsa activamente, sin congelar la ventana gráfica.

### RF-5: Inyección y Gestión de Memoria a Largo Plazo (LTM)
- **CUANDO** se inicialice la sesión de trabajo con el demonio de Antigravity, **EL SISTEMA DEBE** inyectar como directivas de contexto inicial el contenido íntegro y estructurado del archivo local `long_term_memory.json` (categorías: "Contexto General", "Reglas" y "Contexto Usuario").
- **CUANDO** el usuario ordene explícitamente guardar, modificar o eliminar un recuerdo o regla (ej. "Recuerda que mi editor favorito es VS Code", "Olvida la regla número 2"), **EL SISTEMA DEBE** permitir que Antigravity consulte, modifique o sobreescriba directamente el archivo local `long_term_memory.json` utilizando sus capacidades de manipulación de archivos locales.
- **MIENTRAS** se gestione la memoria LTM, **EL SISTEMA DEBE** asegurar que los cambios persistan exclusivamente en el archivo local del repositorio de Akai, manteniéndolo aislado del almacenamiento o contexto global de Antigravity.

### RF-6: Identidad de Género y Personalidad de Akai
- **EL SISTEMA DEBE** instruir estrictamente a Antigravity en sus directivas iniciales para que asuma la identidad de **Akai**: una asistente virtual femenina de sistema operativo, inteligente, concisa, eficiente y técnica.
- **EL SISTEMA DEBE** obligar al uso exclusivo de pronombres y flexiones de género femeninas para Akai al referirse a sí misma (ej. "estoy lista", "estoy configurada") y el tratamiento adecuado hacia el usuario acordado en la memoria LTM.

### RF-7: Contrato Estricto con la Interfaz Visual y Motor de Voz (4 Campos)
- **CUANDO** Antigravity complete su razonamiento y la ejecución de herramientas, **EL SISTEMA DEBE** asegurar que la respuesta final emitida sea un objeto JSON estricto con exactamente los siguientes cuatro campos:
  1. `voz` (string): Narración verbal completa, rica y fluida destinada al motor Text-to-Speech (TTS). Akai debe explicar por voz todas las ideas, respuestas a preguntas, documentación o resultados de investigación en la web, permitiendo al usuario continuar escuchando mientras realiza otras tareas (como jugar o programar). Queda estrictamente excluido de la lectura por voz la sintaxis cruda de código, caracteres de formateo markdown o rutas extensas ilegibles.
  2. `texto_orbe` (string): Frase breve (máximo 6-8 palabras) para mostrarse en la interfaz central junto al orbe visual de Akai.
  3. `modulo_izquierdo` (string | null): Contenido destinado al panel izquierdo. **DEBE contener siempre el reflejo textual estructurado de la respuesta** (explicaciones, resúmenes, ideas o documentación para que el usuario pueda consultarlo y leerlo a posteriori), además de bloques de código formateados (estilo Gemini) y Tarjetas interactivas Glassmorphism (Cards) numeradas en base 1 (`[1]`, `[2]`). Solo será `null` en confirmaciones ultra breves o comandos directos de ejecución inmediata (ej. *"Abriendo archivo..."*, *"Cerrando..."*).
  4. `espera_respuesta` (boolean): `true` si Akai espera una confirmación o respuesta inmediata del usuario (manteniendo el canal de escucha abierto); `false` si la interacción concluye y el sistema debe retornar al estado pasivo de reposo.

### RF-8: Cierre Seguro y Gestión de Ciclo de Vida
- **CUANDO** el usuario cierre la aplicación de Akai OS Assistant o se envíe una señal de terminación al proceso principal de Python, **EL SISTEMA DEBE** enviar la señal de cierre ordenado al proceso demonio de `agy.exe` y finalizar cualquier subproceso hijo derivado en Windows, evitando procesos zombi en el Administrador de Tareas.

### RF-9: Tolerancia a Fallos y Recuperación con Aviso Verbal Suave
- **SI** el ejecutable `agy.exe` no se encuentra en el sistema, falla al arrancar, o la tubería estándar se interrumpe de forma inesperada, **ENTONCES EL SISTEMA DEBE**:
  1. Capturar la excepción internamente y registrar el detalle en `logs/akai.log`.
  2. Reinicializar el subproceso demonio de forma limpia en segundo plano.
  3. Notificar verbalmente al usuario con una locución suave y natural (ej. *"Tuve una pequeña interrupción en mi núcleo; ya me restablecí, ¿puedes repetirme la instrucción?"*) para garantizar transparencia y evitar desincronizaciones de estado.
  4. Evitar en todo momento la aparición de ventanas emergentes o cuadros de diálogo de error del sistema operativo.

### RF-10: Seguridad de Borrado y Eliminación a la Papelera de Reciclaje
- **CUANDO** el usuario solicite borrar o eliminar cualquier archivo o carpeta del sistema, **EL SISTEMA DEBE** solicitar obligatoriamente una confirmación verbal previa (ej. *"¿Estás seguro de que deseas enviar [nombre del archivo] a la papelera de reciclaje?"*) con `espera_respuesta: true`.
- **SOLO TRAS** recibir una confirmación verbal afirmativa explícita (ej. *"sí"*, *"bórralo"*, *"confirmo"*), **EL SISTEMA DEBE** ejecutar la eliminación moviendo el archivo a la **Papelera de Reciclaje de Windows** (mediante PowerShell con `SendToRecycleBin` o `send2trash` en Python). Queda estrictamente prohibido el borrado permanente directo e irrecuperable.

---

## 4. Requerimientos No Funcionales (RNF)

- **RNF-1: Política Zero-Bloatware en Reposo:** El proceso demonio de Antigravity y el puente de Python en reposo (mientras no se esté procesando una solicitud) deben mantener un consumo de CPU cercano a ~0% y un impacto despreciable en memoria RAM.
- **RNF-2: Preservación Absoluta de la GPU:** Queda terminantemente prohibida la carga o ejecución de modelos de lenguaje locales (LLMs cuantizados tipo GGUF u Ollama) que compitan por la memoria VRAM o los núcleos de la tarjeta gráfica NVIDIA GeForce RTX 2060 (6 GB VRAM). Toda la inferencia pesada de Antigravity debe canalizarse a través de sus endpoints en la nube.
- **RNF-3: Rendimiento Asíncrono de UI:** La comunicación bidireccional con el demonio a través de NDJSON debe ejecutarse de forma 100% asíncrona (`asyncio`). El hilo principal de PyWebView jamás debe bloquearse ni sufrir caídas de fotogramas durante la emisión de eventos de streaming o la ejecución de comandos de PowerShell.
- **RNF-4: Latencia en Streaming:** El retardo entre la emisión de un fragmento de pensamiento/herramienta en el stdout de Antigravity y su visualización reactiva en PyWebView no debe superar los 50 milisegundos.
- **RNF-5: Aislamiento y Privacidad:** El archivo `long_term_memory.json` debe permanecer contenido dentro del directorio de trabajo de Akai y no debe sincronizarse ni exponerse a almacenes globales del sistema.
- **RNF-6: Compatibilidad con el Ecosistema Windows:** El sistema debe operar de forma nativa en Windows 10/11 utilizando PowerShell (5.1 y Core 7+) y CMD, gestionando correctamente rutas absolutas con letras de unidad (ej. `C:\`, `D:\`), espacios en nombres de archivo y codificación UTF-8 estricta en las tuberías estándar.

---

## 5. Casos de Uso Detallados (Flujo de Interacción)

### Caso de Uso 1: Búsqueda Ultrarrápida y Presentación en Tarjetas Numeradas
1. **Invocación:** El usuario pronuncia la wake word: *"Oye Akai, busca el archivo de presupuesto de marzo en mis documentos"*.
2. **Activación de UI:** La interfaz se activa, el orbe entra en estado de escucha activa y captura la transcripción.
3. **Inicio de Streaming:** El backend envía la solicitud al demonio de Antigravity vía `stdin`.
4. **Feedback en Tiempo Real:** Antigravity decide usar `es.exe`. La UI de PyWebView recibe los eventos NDJSON intermedios y muestra:
   - Estado 1: `[Pensando...]`
   - Estado 2: `[Buscando en Everything: es.exe "presupuesto marzo" docs...]`
5. **Ejecución y Formateo:** Antigravity obtiene las rutas desde Everything CLI, selecciona las coincidencias más relevantes y formula la respuesta estructurada en los 4 campos.
6. **Despliegue Final:**
   - `texto_orbe`: *"Encontré 3 archivos de presupuesto."*
   - `voz`: *"He encontrado tres archivos que coinciden. ¿Cuál de ellos deseas abrir?"*
   - `modulo_izquierdo`: Renderiza 3 Tarjetas Glassmorphism con numeración visible `[1]`, `[2]`, `[3]` mostrando nombre, ruta y fecha.
   - `espera_respuesta`: `true`
7. **Selección por Voz:** El usuario responde: *"Abre el número dos"*.
8. **Ejecución de Acción:** Antigravity recibe la respuesta de seguimiento, ejecuta el comando `Start-Process` de PowerShell para abrir el archivo correspondiente, el orbe confirma con voz: *"Abriendo presupuesto versión dos"* y retorna a reposo pasivo (`espera_respuesta: false`).

---

### Caso de Uso 2: Tarea Autónoma de Sistema Operativo con PowerShell
1. **Invocación:** El usuario dice: *"Oye Akai, dime cuánta memoria RAM libre tengo y qué proceso consume más"*.
2. **Feedback en Streaming:**
   - La UI muestra: `[Ejecutando PowerShell: Get-Process / Get-CimInstance...]`
3. **Razonamiento:** Antigravity ejecuta el comando PowerShell, analiza los objetos devueltos, calcula la memoria disponible y detecta el proceso con mayor uso de memoria.
4. **Respuesta Estructurada:**
   - `texto_orbe`: *"RAM libre: 9.4 GB. Proceso líder: Chrome."*
   - `voz`: *"Cuentas con nueve punto cuatro gigabytes de memoria RAM disponibles. El proceso con mayor consumo es Google Chrome con uno punto dos gigabytes."*
   - `modulo_izquierdo`: Tarjeta Glassmorphism detallando los 5 procesos principales con mayor consumo de memoria.
   - `espera_respuesta`: `false`
5. **Cierre:** El orbe realiza la transición visual a reposo pasivo.

---

### Caso de Uso 3: Gestión de Memoria a Largo Plazo (Recordar y Consultar)
1. **Invocación:** El usuario dice: *"Oye Akai, a partir de ahora recuerda que mi proyecto principal se llama Proyecto Fénix y está en D:\Dev\Fenix"*.
2. **Streaming:** La UI refleja: `[Actualizando memoria a largo plazo...]`
3. **Modificación de Archivo:** Antigravity abre e inspecciona el archivo local `long_term_memory.json`, añade una nueva entrada bajo la categoría `"Contexto Usuario"` con un ID único y descripción estructurada, y guarda el archivo en disco.
4. **Respuesta Estructurada:**
   - `texto_orbe`: *"Regla guardada en memoria."*
   - `voz`: *"He registrado la ubicación de tu Proyecto Fénix en mi memoria a largo plazo."*
   - `modulo_izquierdo`: Tarjeta informativa mostrando el nuevo registro incorporado a la memoria.
   - `espera_respuesta`: `false`

---

### Caso de Uso 4: Consulta Informativa o Investigación Web
1. **Invocación:** El usuario pregunta: *"Oye Akai, ¿cuál es el pronóstico del clima para hoy en mi ciudad?"*.
2. **Streaming:** Antigravity ejecuta su herramienta de búsqueda web nativa. La UI muestra en vivo:
   - `[Buscando en la web: pronóstico clima...]`
3. **Respuesta Estructurada:**
   - `texto_orbe`: *"Parcialmente nublado, 22°C."*
   - `voz`: *"Hoy tendremos un día parcialmente nublado con una temperatura máxima de veintidós grados y baja probabilidad de lluvia."*
   - `modulo_izquierdo`: `null`
   - `espera_respuesta`: `false`

---

### Caso de Uso 5: Recuperación Silenciosa ante Fallo del Demonio
1. **Situación anómala:** Durante la ejecución, el proceso `agy.exe` sufre una caída imprevista o el canal de tuberías se desconecta.
2. **Detección Inmediata:** El subsistema de enlace en Python detecta la terminación anormal del proceso o la ruptura del stream NDJSON.
3. **Acción Silenciosa:**
   - Se escribe el traceback o causa en `logs/akai.log`.
   - Se evita lanzar cualquier popup o alerta nativa de Windows.
   - El orbe de PyWebView cambia a un color rojo sutil (`#D60B0B`) indicando indisponibilidad momentánea o retorna a reposo.
   - El demonio se reinicializa en segundo plano de manera limpia para quedar listo ante la siguiente petición.

---

## 6. Casos Límite y Manejo de Excepciones

1. **Comandos de PowerShell Bloqueantes o Interactivos:**
   - *Riesgo:* Un comando que solicite confirmación de usuario por consola (`[Y/N]`) podría bloquear la tubería de ejecución.
   - *Manejo:* Todo comando ejecutado en PowerShell debe invocarse con parámetros no interactivos (por ejemplo `-NonInteractive -NoProfile -Confirm:$false`) y contar con un timeout estricto de seguridad.
2. **Respuesta que no cumpla el esquema JSON de 4 campos:**
   - *Riesgo:* Antigravity devuelve texto plano sin formato JSON al concluir una tarea compleja.
   - *Manejo:* El backend de Python debe implementar un parseador resiliente con sanitización automática (extrayendo el bloque JSON o envolviendo el texto en un esquema de 4 campos por defecto) para que PyWebView y el TTS nunca reciban estructuras rotas.
3. **Inaccesibilidad de `long_term_memory.json`:**
   - *Riesgo:* El archivo no existe o se encuentra corrupto por una escritura previa incompleta.
   - *Manejo:* El sistema debe regenerar una plantilla JSON mínima válida ("Contexto General", "Reglas", "Contexto Usuario") sin detener la ejecución.
4. **Peticiones de Acciones Destructivas en el SO:**
   - *Riesgo:* Instrucciones accidentales que impliquen borrar volúmenes de disco (`Format-Volume`, borrado de `C:\Windows`, etc.).
   - *Manejo:* Antigravity debe contar con directivas de seguridad para abortar comandos de destrucción masiva no solicitados explícitamente y requerir una doble confirmación verbal del usuario.
5. **Corte de Conectividad a Internet:**
   - *Riesgo:* La API en la nube de Antigravity no puede responder.
   - *Manejo:* El sistema informa verbalmente con gracia (*"No tengo conexión a internet en este momento, no puedo completar tu petición"*) y vuelve a reposo silencioso.

---

## 7. Fuera de Alcance

- **Ejecución de LLMs Locales:** No se contemplan modelos ejecutados directamente en la CPU o GPU del equipo (como Llama.cpp, Ollama o vLLM), para proteger al 100% los recursos de la GPU NVIDIA RTX 2060.
- **Reemplazo de PyWebView:** No se considerará la migración a Electron, Tauri ni frameworks gráficos basados en Python (PyQt, Tkinter).
- **Visión por Computadora / Captura de Pantalla Continua:** El análisis visual en tiempo real de la pantalla mediante modelos multimodales queda fuera del alcance de este núcleo de razonamiento inicial.
- **Bases de Datos Vectoriales Pesadas:** No se integrarán bases de datos vectoriales (ChromaDB, Pinecone, Milvus) para la memoria LTM; el almacenamiento se mantendrá estrictamente en JSON local.

---

## 8. Criterios de Aceptación y Finalización

- [ ] **Demonio Operativo:** `agy.exe` corre de forma continua en segundo plano mediante tuberías NDJSON (`--input-format stream-json --output-format stream-json --dangerously-skip-permissions`) con consumo de CPU en reposo de ~0%.
- [ ] **Streaming Verificado:** Durante la generación de respuesta y uso de herramientas, PyWebView recibe y muestra en vivo eventos intermedios de estado (`[Pensando...]`, `[Ejecutando PowerShell...]`, etc.) sin congelar la ventana.
- [ ] **Integración con Everything CLI:** Antigravity es capaz de ejecutar `es.exe` mediante PowerShell y devolver resultados de archivos en menos de 1 segundo.
- [ ] **Autonomía en Windows:** Antigravity puede ejecutar tareas de sistema (consultar procesos, abrir aplicaciones, obtener estado de hardware) con PowerShell de forma autónoma.
- [ ] **Memoria LTM Funcional:** `long_term_memory.json` se inyecta en el contexto de inicio, y Antigravity puede consultar o modificar dicho archivo local ante comandos verbales de recordar u olvidar.
- [ ] **Contrato de 4 Campos Respetado:** El 100% de las respuestas finales hacia la UI y TTS cumplen la estructura (`voz`, `texto_orbe`, `modulo_izquierdo` con Cards numeradas 1-based, `espera_respuesta`).
- [ ] **Tolerancia a Fallos:** La desconexión o interrupción forzada de `agy.exe` no genera popups de error en Windows y el sistema se recupera silenciosamente.
