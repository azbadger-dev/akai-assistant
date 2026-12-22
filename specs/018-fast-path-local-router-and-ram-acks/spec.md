# Spec 018 — Fast-Path Router Local Determinista (< 150 ms), Banco de Acuses en RAM y Candado de Wake Word

**Estado:** Redactada y Lista para Arquitectura (SDD Phase 1)  
**Área:** Backend Local / Latencia Ultra-Baja / Enrutamiento Léxico / Síntesis en Memoria / Dominio Acústico  
**Fecha:** Noviembre 2026  
**Autor:** SDD Spec Writer (Product Manager)  

---

## 1. Contexto y Motivación

A lo largo de las especificaciones 001 a 017 y de los hotfixes HF-001 a HF-013, Akai OS Assistant se consolidó como una aplicación de escritorio nativa para Windows 11 de alto rendimiento, cero bloatware (~0% CPU en reposo, 0 MB VRAM en RTX 2060) y estética *glassmorphism* de vanguardia. La delegación de tareas complejas en un subproceso cognitivo desacoplado en la nube (`agy.exe` con Gemini Flash y Gemini Flash High) dotó a Akai de gran versatilidad y autonomía.

Sin embargo, el ciclo conversacional actual presenta tres fricciones críticas de latencia y robustez en la experiencia de usuario:

### 1.1. El Problema del "Viaje Completo a la Nube" para Comandos Mecánicos Deterministas
Actualmente, todas las locuciones del usuario —incluso las más triviales, repetitivas y mecánicas como *"abre Spotify"*, *"apaga la luz del monitor"*, *"activa modo normal"*, *"¿qué hora es?"* o *"¿cómo está el clima?"*— son despachadas obligatoriamente a través del pipeline completo de Deep Brain: transcripción STT, invocación del subproceso CLI `agy.exe`, viaje de ida y vuelta HTTP hacia la nube de Google, serialización JSON de respuesta y retorno a Python.  
Esto impone una **latencia percibida de 2.2 a 4.5 segundos** para tareas que el sistema operativo Windows y la red local (LAN) pueden resolver en menos de 30 milisegundos.

### 1.2. Latencia y Fragilidad de los Acuses Acústicos Dinámicos (*Track A*)
En la Spec 009 se introdujo el concepto de *Instant Ack* utilizando Groq y síntesis en vivo con Edge-TTS para disimular el tiempo de espera del LLM. No obstante, invocar Groq y sintetizar por red cada acuse consume entre 800 ms y 1,400 ms. Si la red sufre micro-cortes, el acuse se demora o colisiona con la respuesta profunda de Gemini, generando desincronizaciones acústicas en la UI.

### 1.3. Ruptura de Sesión por Disparo Accidental del Wake Word Durante Tareas Pesadas
El motor de escucha continua en [src/backend/audio_engine.py](../../src/backend/audio_engine.py) reanuda el escaneo de la palabra clave (*"Oye Akai"*) inmediatamente después de que el usuario termina de dictar su comando. Si Akai está en estado `THINKING`, ejecutando un script de PowerShell, leyendo un archivo o corriendo inferencia analítica pesada, y el usuario pronuncia accidentalmente la palabra *"Akai"* o conversa con alguien en la habitación, el motor detecta la wake word, interrumpe abruptamente la tarea en curso, silencia el dock y descarta el resultado analítico sin mostrárselo a Fabricio.

### 1.4. La Solución Integral (Spec 018)
Implementar una tríada de optimización arquitectónica de latencia ultra-baja y blindaje operacional:
1. **Fast-Path Router Local Determinista (`src/backend/fast_path_router.py`):** Un clasificador léxico de alta velocidad (< 5 ms en CPU) que intercepta órdenes mecánicas (lanzamiento de apps del Menú Inicio con búsqueda difusa y homófonos fonéticos, domótica TCP 5577 directa y métricas inmediatas de fecha, hora, clima y hardware) y genera directamente el contrato JSON oficial en < 150 ms percibidos, sin tocar la nube.
2. **Banco Pre-Cacheado de Instant ACKs en RAM (< 20 ms) & Audio Ducking:** 15 muestras de audio pre-sintetizadas con la voz oficial de Vivienne (`fr-FR-VivienneMultilingualNeural`, `xml:lang='es-ES'`) precargadas en memoria base64 (~600 KB en RAM) disparadas en < 20 ms hacia la UI solo cuando la orden sea analítica o requiera Deep Brain, junto con un desvanecimiento suave (Audio Ducking / Cross-Fade de 120 ms) en [src/frontend/visualizer.js](../../src/frontend/visualizer.js) si la respuesta de Gemini llega mientras suena el acuse.
3. **Candado de Inmunidad de Wake Word Durante Procesamiento (Wake Word Lockout):** Inhibición estricta del reconocimiento de la wake word mientras Akai se encuentre en `THINKING`, ejecutando tools o esperando el resultado de `deep_brain`, restableciendo la escucha únicamente cuando Akai retorne a reposo pasivo o concluya el despacho.

---

## 2. Usuarios e Historias de Usuario

### 2.1. Usuarios
- **Usuario Principal (Fabricio Moreno / Azbadger):** Desarrollador y creador de Akai. Exige respuesta reactiva cuasi-instantánea (< 150 ms) para sus comandos de control cotidiano (aplicaciones, iluminación y consultas de estado) y continuidad acústica sin fallos ni interrupciones accidentales al trabajar en su setup de 3 monitores.
- **Akai OS Assistant (Núcleo Local & Deep Brain):** Asistente híbrido residente que actúa con autonomía local inmediata para tareas mecánicas, delegando a la nube únicamente aquellos problemas que demandan inteligencia analítica real.

### 2.2. Historias de Usuario (HU)

- **HU-1: Apertura Instantánea de Programas Cotidianos sin Latencia de Nube**  
  *Como* desarrollador en flujo de trabajo continuo,  
  *quiero* decir *"abre Spotify"*, *"abre el código"*, *"pon la terminal"* o *"lanza el bloc de notas"*,  
  *para que* la aplicación se ejecute en mi escritorio en menos de 150 ms, compensando cualquier variación fonética del STT mediante alias y búsqueda difusa sin consultar al LLM.

- **HU-2: Domótica Local Instantánea y Extensible en Caliente**  
  *Como* usuario en mi habitación,  
  *quiero* decir *"apaga las luces"*, *"enciende el monitor"* o *"activa modo normal"*,  
  *para que* los sockets TCP 5577 locales de Magic Home conmuten en ~25 ms y el dock confirme la acción verbalmente en menos de 150 ms, reconociendo de inmediato cualquier escena nueva creada dinámicamente en `lighting_scenes.json`.

- **HU-3: Consultas Mecánicas de Sistema, Fecha, Hora y Clima en Milisegundos**  
  *Como* usuario consultando datos rápidos de contexto,  
  *quiero* preguntar *"¿qué hora es?"*, *"¿qué día es hoy?"*, *"¿cómo está el clima?"* o *"¿cómo está el sistema?"*,  
  *para que* Akai me entregue la información precisa extraída directamente de APIs del SO y Open-Meteo al instante, sin quemar tokens ni demorarse en la nube.

- **HU-4: Fallback Transparente a Gemini Flash ante Ambigüedad o Incertidumbre**  
  *Como* usuario con peticiones atípicas o complejas,  
  *quiero* que si una orden contiene una app no reconocida o no alcanza la certeza matemática mínima (ratio difflib < 0.82),  
  *Akai* delegue transparentemente la consulta al Deep Brain en Gemini Flash sin romperse, sin mostrar advertencias ni bloquear la interacción.

- **HU-5: Acuse Acústico Instantáneo desde RAM (< 20 ms) con Empalme Suave (Audio Ducking)**  
  *Como* usuario formulando una consulta analítica o de búsqueda profunda,  
  *quiero* escuchar un acuse natural de Vivienne en menos de 20 ms desde memoria RAM,  
  *y que* si el Deep Brain responde rápido, el acuse se atenúe suavemente en 120 ms mediante *audio ducking* sin cortes bruscos ni colisiones sonoras.

- **HU-6: Protección Absoluta contra Interrupciones Accidentales (Wake Word Lockout)**  
  *Como* usuario ejecutando tareas analíticas de larga duración,  
  *quiero* que si menciono el nombre "Akai" o hay ruido en la habitación mientras Akai procesa o corre herramientas,  
  *el motor* ignore la wake word hasta que la tarea termine completamente y se emita la respuesta final, evitando la pérdida del trabajo en progreso.

---

## 3. Definiciones y Terminología

- **Fast-Path Router:** Módulo de decisión léxica local y determinista en Python que evalúa locuciones del usuario contra patrones de intención mecánicos, ejecutando la acción directamente y produciendo el contrato JSON sin invocar el subproceso del LLM.
- **Deep Brain (Vía Analítica):** Pipeline tradicional gestionado por `AntigravityDaemon` y el subproceso `agy.exe` (Gemini Flash / Gemini Flash High) utilizado para razonamiento, consultas abiertas, manipulación multimodal y análisis cognitivo complejo.
- **Homófonos / Alias Fonéticos:** Mapeo normalizado que transforma transcripciones imperfectas del motor STT (ej. *"espotifai"*, *"crom"*, *"discor"*, *"blog de notas"*) a identificadores estándar de software instalados.
- **Búsqueda Difusa (Fuzzy Matching con `difflib`):** Comparación basada en el algoritmo de coincidencia de secuencias (*Gestalt pattern matching*) de la librería estándar de Python (`difflib.SequenceMatcher`), evaluando la similitud entre la consulta y los accesos directos indexados.
- **Ratio de Certeza (Umbral 0.82):** Puntuación normalizada entre 0.0 y 1.0; solo coincidencias con score $\ge 0.82$ se ejecutan por la vía rápida; valores inferiores se delegan de inmediato a Deep Brain.
- **Magic Home TCP 5577 (Protocolo Zengge / FluxLED):** Protocolo de comunicación binario en red de área local (LAN) para controladores RGB&W sin requerimiento de nube.
- **Banco de Acuses en RAM (Pre-cached ACKs):** Colección en memoria de fragmentos de audio MP3 codificados en Base64, sintetizados previamente con la voz neuronal oficial de Vivienne e indexados por categorías semánticas.
- **Audio Ducking / Cross-Fade:** Técnica de atenuación progresiva de ganancia de audio (120 ms) implementada en Web Audio API para reducir el volumen de una pista introductoria cuando la pista principal entra en reproducción.
- **Wake Word Lockout:** Estado de exclusión mutua en el que el bucle de captura de audio descarta temporalmente las inferencias positivas del modelo de Wake Word (`models/oye_akai.onnx`) mientras el sistema se encuentra en estado de procesamiento activo.

---

## 4. Requisitos Funcionales (EARS)

### 4.1. Fast-Path Router Local Determinista (`fast_path_router.py`)

#### 4.1.1. Arquitectura de Intercepción y Evaluación Rápida
- **RF-1 (Ubiquitous):** EL SISTEMA mantendrá un módulo determinista [src/backend/fast_path_router.py](../../src/backend/fast_path_router.py) que interceptará cada comando de voz transcrito antes de cualquier despacho hacia `AntigravityDaemon` o `InstantAckSpeaker`.
- **RF-2 (Ubiquitous):** EL SISTEMA ejecutará la evaluación léxica del Fast-Path Router en menos de **5 milisegundos de tiempo de CPU**, utilizando normalización Unicode NFKD sin tildes, minúsculas forzadas y expresiones regulares precompiladas.
- **RF-3 (State-driven):** MIENTRAS el Fast-Path Router determine con certeza matemática que la orden coincide con una regla determinista soportada, EL SISTEMA resolverá la acción íntegramente en Python local, emitirá el contrato de 4 campos JSON y OMITIRÁ la invocación de `agy.exe` y la consulta a la API de Groq.
- **RF-4 (Event-driven):** CUANDO la locución del usuario no coincida con ningún patrón determinista del Fast-Path Router o su confianza sea inferior al umbral, EL SISTEMA derivará la instrucción inmediatamente al pipeline de Deep Brain y al banco de acuses en RAM en menos de **2 milisegundos**.

#### 4.1.2. Dominio 1: Apertura de Aplicaciones del Menú Inicio (Motor de 3 Capas)
- **RF-5 (Ubiquitous):** EL SISTEMA implementará un motor de 3 capas para la resolución de comandos verbales de apertura y ejecución de aplicaciones:
  - **Capa 1 (Diccionario Fonético y Homófonos STT):** Mapeo canónico predefinido que normalizará variaciones típicas del motor de reconocimiento de voz hacia nombres oficiales de programas instalados:
    - *"espotifai"*, *"spotifai"*, *"espotifay"*, *"musica"* $\rightarrow$ `Spotify`
    - *"discor"*, *"diskor"*, *"discordia"* $\rightarrow$ `Discord`
    - *"visual studio code"*, *"visual code"*, *"vs code"*, *"codigo"* $\rightarrow$ `Code`
    - *"blog de notas"*, *"bloc de notas"*, *"block de notas"*, *"notas"* $\rightarrow$ `Notepad`
    - *"crom"*, *"gugul crom"*, *"google crom"*, *"navegador"* $\rightarrow$ `Chrome`
    - *"consola"*, *"terminal"*, *"simbolo del sistema"* $\rightarrow$ `PowerShell`
    - *"calculadora"*, *"cuenta"*, *"calc"* $\rightarrow$ `Calculator`
    - *"paint"*, *"dibujo"*, *"mspaint"* $\rightarrow$ `Paint`
    - *"administrador de tareas"*, *"procesos"*, *"taskmgr"* $\rightarrow$ `Task Manager`
    - *"explorador"*, *"explorador de archivos"*, *"archivos"* $\rightarrow$ `Explorer`
  - **Capa 2 (Búsqueda Difusa Ligera con Umbral Estricto):** Coincidencia difusa utilizando `difflib.SequenceMatcher` contra la lista de accesos directos indexados del Menú Inicio (`.lnk` y UWP) con un **umbral estricto $\ge 0.82$**.
  - **Capa 3 (Fallback Transparente Instantáneo):** Si el ratio de coincidencia es $< 0.82$, no coincide ningún homófono o se detecta ambigüedad irreconciliable, EL SISTEMA derivará la orden de forma transparente y silenciosa a Deep Brain (`agy.exe`), sin emitir errores ni bloquear la interacción.
- **RF-6 (Event-driven):** CUANDO una aplicación coincida con certeza $\ge 0.82$ o por homófono directo, EL SISTEMA ejecutará el programa en el escritorio interactivo del usuario (`WinSta0\Default`) utilizando la lógica de lanzamiento desacoplada (`launch_target` vía `os.startfile` o subproceso desacoplado) en **menos de 35 ms**.
- **RF-7 (Ubiquitous):** EL SISTEMA mantendrá en memoria una caché de los accesos directos del Menú Inicio (`.lnk` y UWP) indexados en el arranque de Akai, refrescándola únicamente bajo demanda o si transcurren más de 24 horas, garantizando cero lectura redundante de disco en cada comando.

#### 4.1.3. Dominio 2: Domótica de Iluminación Local Magic Home (TCP 5577)
- **RF-8 (Ubiquitous):** EL SISTEMA reconocerá patrones directos para el control de iluminación física de la habitación de Fabricio sin pasar por el servidor MCP ni por `agy.exe`:
  - **Órdenes Colectivas:** *"apagar las luces"*, *"apaga las luces"*, *"apágalas"*, *"apagar todo"*, *"encender las luces"*, *"enciende las luces"*, *"enciéndelas"*, *"encender todo"*.
  - **Órdenes Individuales por Dispositivo:**
    - Monitor: *"apaga el monitor"*, *"apaga la luz del monitor"*, *"apaga la barra"*, *"enciende el monitor"*, *"enciende la luz del monitor"*, *"prende el monitor"*.
    - Cama: *"apaga la cama"*, *"apaga la luz de la cama"*, *"apaga la cabecera"*, *"enciende la cama"*, *"enciende la luz de la cama"*, *"prende la cama"*.
- **RF-9 (Ubiquitous):** EL SISTEMA implementará un motor de carga e indexación dinámica de escenas en caliente desde [src/akai_brain/lighting_scenes.json](../../src/akai_brain/lighting_scenes.json).
- **RF-10 (Event-driven):** CUANDO el archivo `lighting_scenes.json` sea modificado (detectado mediante verificación ligera del timestamp de modificación `os.path.getmtime`), EL SISTEMA recargará automáticamente el catálogo de escenas en caliente en menos de **2 ms**, reconociendo de inmediato nuevas escenas creadas verbalmente o de forma manual (ej. *"modo lectura"*, *"modo cine"*, *"modo gaming"*), sumadas a las escenas nativas (*"modo normal"*, *"modo akai"*, *"modo calido"*, *"modo 2022"*).
- **RF-11 (Event-driven):** CUANDO se detecte un comando de escena o conmutación de energía, EL SISTEMA despachará los paquetes de socket TCP directamente a las direcciones IP locales correspondientes (Monitor: `192.168.x.2:5577`, Cama: `192.168.x.6:5577`) en un hilo o tarea asíncrona dedicada, completando la transmisión física en **menos de 30 milisegundos**.

#### 4.1.4. Dominio 3: Consultas Rápidas de Sistema y Contexto
- **RF-12 (Ubiquitous):** EL SISTEMA resolverá localmente consultas cotidianas de fecha, hora, clima y telemetría de hardware:
  - **Hora Actual:** Patrones como *"¿qué hora es?"*, *"dime la hora"*, *"qué hora tienes"*, *"la hora"* $\rightarrow$ Lectura inmediata de `datetime.now()` con formato natural en español (ej. *"Son las tres y veinticinco de la tarde"*).
  - **Fecha Actual:** Patrones como *"¿qué día es hoy?"*, *"dime la fecha"*, *"la fecha"*, *"qué día cae"* $\rightarrow$ Lectura de `datetime.now()` con formato en lenguaje natural (ej. *"Hoy es domingo, quince de noviembre"*).
  - **Clima de Panamá:** Patrones como *"¿cómo está el clima?"*, *"el clima"*, *"cuál es el clima actual"* $\rightarrow$ Reutilización directa de la función síncrona `_fetch_panama_weather()` (Open-Meteo para San Francisco, Ciudad de Panamá) entregando temperatura y condición meteorológica.
  - **Estado del PC / Recursos:** Patrones como *"¿cómo está el sistema?"*, *"uso de ram"*, *"estado del pc"*, *"recursos del pc"* $\rightarrow$ Lectura ligera mediante `psutil` de porcentaje de uso de CPU y memoria RAM (ej. *"El sistema opera con veintidós por ciento de procesador y siete punto cuatro gigabytes de memoria en uso"*).
- **RF-13 (Unwanted Behaviour):** EL SISTEMA EXCLUIRÁ explícitamente cualquier captura de comandos del vocablo *"silencio"* en el Fast-Path Router, evitando colisiones con la directiva del usuario de descarte de esa orden.

#### 4.1.5. Emisión del Contrato Estricto JSON
- **RF-14 (Ubiquitous):** En toda resolución exitosa del Fast-Path Router, EL SISTEMA generará síncronamente un objeto estructurado que cumplirá con el contrato innegociable de Akai:
  ```json
  {
    "voz": "Locución clara, concisa y natural para sintetizar con Vivienne en < 150 ms.",
    "texto_orbe": "Resumen ultracorto (estrictamente ≤ 60 caracteres).",
    "modulo_izquierdo": null,
    "espera_respuesta": false
  }
  ```
- **RF-15 (Ubiquitous):** La latencia total acumulada para las órdenes atendidas por el Fast-Path Router (clasificación léxica + acción física + generación de contrato JSON) será estrictamente **inferior a 150 milisegundos**.

---

### 4.2. Banco Pre-Cacheado de Instant ACKs en RAM (< 20 ms) & Audio Ducking

#### 4.2.1. Catálogo Cerrado y Precarga en Memoria RAM
- **RF-16 (Ubiquitous):** EL SISTEMA generará y precargará en memoria RAM durante el arranque un banco cerrado de **15 archivos de audio pre-sintetizados** en formato MP3 codificados en Base64, con la voz oficial neuronal de Vivienne (`fr-FR-VivienneMultilingualNeural`) y cabecera SSML forzada a `xml:lang='es-ES'`.
- **RF-17 (Ubiquitous):** El banco de 15 acuses se estructurará formalmente en tres categorías semánticas:
  1. **Acuses Generales (5 variantes):**
     - *"Comprendido, analizando tu petición."*
     - *"Entendido, déjame revisar eso."*
     - *"Enseguida, procesando la solicitud."*
     - *"De acuerdo, trabajando en ello."*
     - *"Listo, dame un instante para evaluarlo."*
  2. **Acuses de Búsqueda y Exploración de Archivos (5 variantes):**
     - *"Buscando los archivos en el equipo."*
     - *"Rastreando documentos en el disco."*
     - *"Localizando los elementos solicitados."*
     - *"Explorando el sistema de archivos."*
     - *"Consultando las rutas del sistema."*
  3. **Acuses de Razonamiento Avanzado / Deep Focus (5 variantes):**
     - *"Iniciando análisis profundo con razonamiento extendido."*
     - *"Elevando nivel analítico para procesar la instrucción."*
     - *"Razonando el problema a fondo, dame unos momentos."*
     - *"Activando modo de análisis exhaustivo."*
     - *"Estructurando cadena de razonamiento avanzado."*
- **RF-18 (Ubiquitous):** La huella total de memoria RAM ocupada por el banco de 15 audios precargados será estrictamente **inferior a 1.0 Megabyte** (~600 Kilobytes de carga útil).

#### 4.2.2. Disparo Acústico Reactivo (< 20 ms)
- **RF-19 (Event-driven):** CUANDO una orden sea catalogada para procesamiento en Deep Brain (`agy.exe`), EL SISTEMA seleccionará aleatoriamente un acuse correspondiente a la categoría de la instrucción y transmitirá el audio Base64 hacia la interfaz de PyWebView en un tiempo **menor a 20 milisegundos**.
- **RF-20 (State-driven):** MIENTRAS la orden sea resuelta por el Fast-Path Router Local, EL SISTEMA NO disparará ningún acuse del banco de RAM, procediendo directamente a reproducir la respuesta final de la acción mecánica.

#### 4.2.3. Audio Ducking / Cross-Fade Suave en Frontend (120 ms)
- **RF-21 (State-driven):** MIENTRAS un acuse acústico de RAM se encuentre en reproducción en [src/frontend/visualizer.js](../../src/frontend/visualizer.js), SI arriba la locución final sintetizada de Gemini desde el backend, EL SISTEMA ejecutará una curva lineal o exponencial de desvanecimiento (*ducking*) de **120 milisegundos** sobre el audio del acuse utilizando un nodo de ganancia `GainNode` de la Web Audio API.
- **RF-22 (Event-driven):** Al concluir los 120 ms de atenuación, EL SISTEMA pausará y liberará el acuse previo e iniciará fluidamente la reproducción de la respuesta final de Vivienne, garantizando cero colisiones acústicas, cero silencios artificiales y cero artefactos de audio (*clicks* o cortes secos).

---

### 4.3. Candado de Inmunidad de Wake Word Durante Procesamiento (Wake Word Lockout)

#### 4.3.1. Inhibición Activa del Motor de Escucha
- **RF-23 (State-driven):** MIENTRAS Akai se encuentre activamente en estado `THINKING`, ejecutando scripts, corriendo herramientas del sistema, comunicándose con sockets de domótica o aguardando la respuesta del LLM en `AntigravityDaemon`, EL SISTEMA **inhibirá y descartará** cualquier detección de la palabra clave *"Oye Akai"* generada por el hilo de inferencia de OpenWakeWord en [src/backend/audio_engine.py](../../src/backend/audio_engine.py).
- **RF-24 (Ubiquitous):** EL SISTEMA mantendrá una bandera atómica booleana de estado de procesamiento (`is_processing_locked`) controlada de manera centralizada desde el bucle de coordinación en `core.py`.
- **RF-25 (State-driven):** La palabra clave *"Oye Akai"* SOLO será aceptada y provocará una nueva captura de micrófono cuando el sistema se encuentre estrictamente en:
  1. Estado de reposo pasivo (`STANDBY` o `WAITING` libre).
  2. Estado final de habla (`SPEAKING`), siempre que el procesamiento cognitivo haya concluido y únicamente reste la reproducción sonora de la respuesta final.
- **RF-26 (Unwanted Behaviour):** EL SISTEMA NO permitirá bajo ninguna circunstancia que menciones incidentales de la palabra "Akai" o ruidos del entorno interrumpan, aborten, limpien o sobrescriban una tarea en ejecución ni sus componentes visuales asociados en el dock o ventana extendida.

---

## 5. Requerimientos No Funcionales (RNF)

- **RNF-1 (Latencia del Fast-Path Router):** El tiempo transcurrido desde que el usuario finaliza la locución mecánica hasta que la acción física se ejecuta y el contrato JSON comienza a reproducir voz en la UI será **inferior a 150 milisegundos**.
- **RNF-2 (Latencia de Disparo de Acuse en RAM):** El despacho del audio Base64 precargado hacia PyWebView ante órdenes de Deep Brain será **inferior a 20 milisegundos**.
- **RNF-3 (Huella de CPU en Reposo - Zero-Bloatware):** El consumo continuo de procesador en reposo del Fast-Path Router y del gestor de acuses en memoria será de **0.00% CPU** (estrictamente $\le 0.1\%$ en picos).
- **RNF-4 (Huella de VRAM - Innegociable):** La solución exigirá **0 MB de VRAM dedicada** en la tarjeta gráfica NVIDIA GeForce RTX 2060, preservando el 100% de los 6 GB de memoria gráfica para tareas de usuario y renderizado.
- **RNF-5 (Huella de Memoria RAM):** El incremento neto total de consumo de memoria RAM de Akai tras la incorporación del Fast-Path Router y el banco de 15 acuses pre-cacheados será **menor a 2.5 MB**.
- **RNF-6 (Tolerancia a Fallos y Manejo Silencioso):** Si la consulta de clima falla por corte de red o una bombilla Magic Home está desconectada físicamente, el Fast-Path Router capturará la excepción internamente, reportará un mensaje natural breve en el contrato JSON (ej. *"No pude conectar con las luces"*), registrará el evento en [logs/akai.log](../../logs/akai.log) y regresará suavemente a reposo sin emitir ventanas modales ni errores de Windows.
- **RNF-7 (Consistencia de Identidad Vocal):** Todo audio emitido (tanto acuses pre-cacheados como respuestas dinámicas del Fast-Path Router) empleará rigurosamente la voz oficial `fr-FR-VivienneMultilingualNeural` con cabecera forzada a `xml:lang='es-ES'`, respetando la jerarquía de contingencia oficial de HF-005 ante caídas de red.

---

## 6. Casos de Uso y Flujos de Interacción

### 6.1. Flujo 1: Apertura de Programa Cotidiano por Fast-Path (Spotify)
1. **Usuario:** Dice *"Oye Akai"*.
2. **Akai:** Despierta de inmediato (`LISTENING`).
3. **Usuario:** Dice *"abre espotifai"*.
4. **VAD:** Cierra la captura de voz tras pausa reflexiva.
5. **Fast-Path Router:**
   - Normaliza la entrada a *"abre espotifai"*.
   - Capa 1: Detecta homófono *"espotifai"* $\rightarrow$ resuelve a `Spotify`.
   - Lanza proceso `Spotify.exe` en WinSta0\Default (~25 ms).
   - Genera contrato JSON:
     - `voz`: *"Abriendo Spotify."*
     - `texto_orbe`: *"Abriendo Spotify"*
     - `modulo_izquierdo`: `null`
     - `espera_respuesta`: `false`
6. **UI:** Muestra *"Abriendo Spotify"* en el orbe e inicia locución en < 150 ms totales.
7. **Resultado:** Spotify queda abierto en pantalla; Akai regresa a reposo. Gemini nunca fue invocado.

### 6.2. Flujo 2: Domótica Local por Fast-Path con Detección en Caliente
1. **Usuario:** Dice *"Oye Akai, activa modo normal"*.
2. **Fast-Path Router:**
   - Verifica mtime de `lighting_scenes.json` (< 0.1 ms, sin cambios).
   - Identifica patrón de escena: *"modo normal"*.
   - Lee configuración: Monitor (`#FF0000`, 100%), Cama (`#FF9696`, 100%).
   - Despacha sockets binarios directos a `192.168.x.2:5577` y `192.168.x.6:5577` (~22 ms).
   - Genera contrato JSON con locución síncrona: *"Modo normal activado."*
3. **Hardware & UI:** Las luces conmutan físicamente en tiempo real mientras Vivienne confirma la acción verbalmente en < 150 ms totales.

### 6.3. Flujo 3: Consulta Rápida de Clima y Hora
1. **Usuario:** Dice *"Oye Akai, ¿qué hora es?"*.
2. **Fast-Path Router:**
   - Detecta patrón de hora (`¿qué hora es?`).
   - Lee `datetime.now()` (ej. 16:42).
   - Genera contrato JSON:
     - `voz`: *"Son las cuatro y cuarenta y dos de la tarde."*
     - `texto_orbe`: *"4:42 PM"*
3. **UI:** El orbe actualiza el texto y reproduce la síntesis local en < 120 ms.

### 6.4. Flujo 4: Consulta Analítica Compleja con Acuse de RAM y Audio Ducking
1. **Usuario:** Dice *"Oye Akai, analiza el rendimiento del último script y compárame dos arquitecturas de bases de datos"*.
2. **Fast-Path Router:**
   - Evalúa léxico: no coincide con apps, domótica ni consultas rápidas (Certeza 0.00).
   - Despacha a Deep Brain (`agy.exe`).
3. **RAM ACKs:**
   - Detecta categoría general/razonamiento.
   - En < 15 ms, envía audio Base64 precargado a la UI: *"Comprendido, analizando tu petición."*
4. **UI:** El visualizador 3D pasa a `SPEAKING` mientras `agy.exe` razona en la nube.
5. **Wake Word Lockout:** La bandera `is_processing_locked = True` bloquea cualquier activación accidental si el usuario dice *"Akai"* mientras el LLM trabaja.
6. **Llegada de Respuesta & Audio Ducking:**
   - A los 2.1 segundos, Gemini Flash completa la respuesta mientras el acuse aún suena en sus últimos 300 ms.
   - `visualizer.js` atenúa suavemente el acuse en 120 ms mediante `GainNode` e inicia la locución final sin saltos ni pausas.
7. **Cierre:** Al finalizar la voz de Vivienne, `is_processing_locked` pasa a `False` y Akai queda listo en reposo para nuevas órdenes.

---

## 7. Criterios de Aceptación y Testing Checklist (QA)

| ID | Categoría | Condición de Prueba | Comportamiento Esperado | Criterio de Éxito |
|---|---|---|---|---|
| **CA-01** | Fast-Path Apps | Dictar *"abre espotifai"* o *"abre spotifai"* | Reconoce homófono en Capa 1 y ejecuta Spotify en < 150 ms | PASA / FALLA |
| **CA-02** | Fast-Path Apps | Dictar *"abre visual studio code"* o *"abre el codigo"* | Reconoce alias y ejecuta VS Code en < 150 ms | PASA / FALLA |
| **CA-03** | Fast-Path Apps | Dictar *"abre discordia"* o *"abre discor"* | Mapea a Discord y lanza la aplicación sin llamar a Gemini | PASA / FALLA |
| **CA-04** | Fast-Path Apps | Dictar una aplicación con difflib $\ge 0.82$ (ej. *"abre bloc notas"*) | Coincidencia difusa Capa 2 ejecuta Notepad exitosamente | PASA / FALLA |
| **CA-05** | Fallback Nube | Dictar orden ambigua o inexistente (ej. *"abre el super hiper editor 3000"*) | Certeza < 0.82 $\rightarrow$ fallback silencioso a Gemini Flash | PASA / FALLA |
| **CA-06** | Domótica Luces | Dictar *"apaga las luces"* o *"apágalas"* | Sockets TCP 5577 apagan ambas luces en ~25 ms y Vivienne confirma | PASA / FALLA |
| **CA-07** | Domótica Luces | Dictar *"enciende el monitor"* o *"apaga la cama"* | Conmuta dispositivo individual sin tocar al otro | PASA / FALLA |
| **CA-08** | Domótica Escenas | Dictar *"activa modo normal"* o *"modo akai"* | Aplica presets de color/brillo correspondientes al instante | PASA / FALLA |
| **CA-09** | Escenas en Caliente| Añadir nueva escena en `lighting_scenes.json` y pedirla de inmediato | Detecta nuevo mtime y activa la escena sin reiniciar Akai | PASA / FALLA |
| **CA-10** | Consulta Hora | Preguntar *"¿qué hora es?"* | Responde con la hora del sistema en lenguaje natural (< 150 ms) | PASA / FALLA |
| **CA-11** | Consulta Fecha | Preguntar *"¿qué día es hoy?"* | Responde con día de semana y fecha en lenguaje natural | PASA / FALLA |
| **CA-12** | Consulta Clima | Preguntar *"¿cómo está el clima?"* | Consulta `_fetch_panama_weather` y responde con temp y cielo | PASA / FALLA |
| **CA-13** | Telemetría PC | Preguntar *"¿cómo está el sistema?"* o *"uso de ram"* | Retorna métricas de CPU y RAM leídas vía `psutil` | PASA / FALLA |
| **CA-14** | Exclusión Silencio| Decir *"silencio"* | Fast-Path NO captura la palabra; se procesa según reglas base | PASA / FALLA |
| **CA-15** | RAM ACKs Latencia | Dictar orden analítica profunda | Acuse acústico pre-cacheado suena en UI en < 20 ms | PASA / FALLA |
| **CA-16** | RAM ACKs Memoria | Medir peso del banco de 15 audios precargados | Huella total en RAM < 1.0 MB (~600 KB reales) | PASA / FALLA |
| **CA-17** | Audio Ducking | Gemini responde antes de que termine el acuse en RAM | Acuse se atenúa suavemente en 120 ms y entra respuesta final | PASA / FALLA |
| **CA-18** | Wake Word Lockout| Pronunciar *"Oye Akai"* mientras corre una tarea pesada en Deep Brain | El sistema ignora el wake word por completo y no aborta la tarea | PASA / FALLA |
| **CA-19** | Wake Word Release| Pronunciar *"Oye Akai"* una vez finalizada la tarea (en reposo) | El wake word es aceptado normalmente y abre nueva escucha | PASA / FALLA |
| **CA-20** | Zero-Bloatware | Monitorear CPU y VRAM con Akai en reposo | 0.00% CPU en reposo y estrictamente 0 MB VRAM en RTX 2060 | PASA / FALLA |

---

## 8. Hitos de Implementación (Roadmap de la Spec)

- **Fase 1 (Fast-Path Router Engine):**
  - Creación de [src/backend/fast_path_router.py](../../src/backend/fast_path_router.py).
  - Implementación del diccionario de homófonos y búsqueda difusa con `difflib` ($\ge 0.82$).
  - Integración del conector socket TCP 5577 local directo e indexador de escenas dinámicas con monitoreo de `mtime`.
  - Integración de consultas locales de fecha, hora, clima y hardware.
- **Fase 2 (Banco de Acuses en RAM & Audio Ducking):**
  - Generación / extracción de las 15 muestras Base64 de Vivienne (`xml:lang='es-ES'`) en [src/backend/cached_acks.py](../../src/backend/cached_acks.py).
  - Implementación de la precarga en RAM durante el arranque de Akai.
  - Implementación del nodo `GainNode` con rampa de atenuación lineal de 120 ms en [src/frontend/visualizer.js](../../src/frontend/visualizer.js).
- **Fase 3 (Blindaje de Wake Word Lockout):**
  - Introducción de `is_processing_locked` en [src/backend/audio_engine.py](../../src/backend/audio_engine.py) y sincronización con el ciclo de vida en `core.py`.
- **Fase 4 (Integración E2E y Certificación QA):**
  - Ejecución de la planilla de 20 casos de prueba y validación manual con PyWebView.
