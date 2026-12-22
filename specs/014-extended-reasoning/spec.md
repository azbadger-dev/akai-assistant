# Spec 014 — Razonamiento Extendido / Razonamiento Avanzado (Extended Reasoning Mode) y Conmutación Cognitiva Dinámica

Estado: cerrada y validada al 100% por QA y el usuario

---

## 1. Contexto y Motivación

A lo largo de las especificaciones 001 a 013, Akai OS Assistant se consolidó como una aplicación nativa de sistema operativo ligera, rápida y libre de bloatware. Su arquitectura cognitiva desacoplada (aislada en [src/akai_brain/](../../src/akai_brain)) opera mediante el subproceso [AntigravityDaemon](../../src/backend/antigravity_daemon.py) (`agy.exe`).

En su configuración cotidiana de reposo y operación estándar, Akai utiliza el modelo:
`gemini-3.8-flash-low` con la bandera `--effort low`.

Este perfil base liviano ("Low") es óptimo para el 95% de las tareas diarias:
- Búsquedas MFT instantáneas en disco mediante Everything CLI (`es.exe`).
- Apertura de aplicaciones del sistema y accesos directos.
- Comprobación de estado de hardware, volumen y monitores.
- Gestión de memoria a largo plazo (LTM) y reciclaje seguro de archivos.
- Respuestas conversacionales fluidas con latencia mínima (<1.5s) y cero consumo innecesario de cuotas o tokens.

### El Problema
Existen situaciones complejas donde el usuario requiere un análisis cognitivo significativamente más profundo:
1. Arquitectura de software compleja o refactorizaciones de código intrincadas.
2. Razonamiento matemático, lógico o algorítmico avanzado.
3. Análisis comparativo multifuente o resolución de problemas de depuración oscuros en el sistema operativo.
4. Planificación multi-etapa con dependencias críticas.

Bajo `--effort low`, el modelo busca responder con la máxima brevedad y economía computacional, lo cual puede producir análisis superficiales o requerir múltiples repreguntas para llegar a la profundidad deseada.

### La Solución
Implementar el **Modo de Razonamiento Extendido / Avanzado (Extended Reasoning)**: un sistema de elevación cognitiva bajo demanda que conmuta dinámicamente a:
`gemini-3.8-flash-high` con la bandera `--effort high`.

### Desafíos Técnicos Superados
1. **Incompatibilidad de comandos interactivos en `stream-json`:** En modo headless no interactivo (`--input-format stream-json --output-format stream-json`), `agy.exe` rechaza comandos de chat como `/model` o `/effort` arrojando error *"takes no arguments"*. La conmutación entre niveles de razonamiento debe realizarse mediante un **reinicio en caliente del demonio utilizando la bandera `--continue`** (`agy.exe --continue --model gemini-3.8-flash-high --effort high`), preservando la continuidad de la sesión conversacional activa.
2. **Latencia de Conmutación Oculta (0 ms percibidos):** El reinicio en caliente con `--continue` toma aproximadamente ~800 ms. Para que el usuario no experimente interrupción ni retraso, la conmutación se ejecuta en segundo plano durante los ~2.5s a 3.0s que dura la locución del **Instant Ack acústico en Track A** (vía Groq), logrando que la inferencia profunda comience de inmediato con **cero milisegundos de latencia percibida**.
3. **Sesgo Estricto de Retorno a la Base (Bias hacia Low):** Para proteger las cuotas de API de Gemini y garantizar que el asistente vuelva siempre a su estado ultrarrápido por defecto, Akai asume una política estricta de caducidad:
   - Tareas de un solo paso (`espera_respuesta: false`): Akai concluye la tarea y revierte automáticamente a Low.
   - Tareas multi-paso (`espera_respuesta: true`): Akai formula una pregunta de cierre orgánica al final de su mensaje (*"¿Deseas que continúe el siguiente paso con razonamiento avanzado?"*). Si el usuario no confirma explícitamente ("sí", "claro", "continúa"), o ante un timeout de 10s en micrófono, o ante comandos de descanso (*"ciérrate"*), Akai revierte inmediatamente a Low.
4. **Identidad Visual Innegociable de Akai:** El nombre de Akai proviene de "Rojo" en japonés. La interfaz **no utilizará púrpuras, azules ni colores ajenos**. En su lugar, el modo de razonamiento extendido se proyectará visualmente como un estado de **máxima concentración energética**: el Dock de vidrio translúcido ahumado (`.smoked-glass`) conmuta a un **negro opaco profundo** (`#000000` / `#050505`) con borde de resplandor carmesí, mientras que el visualizador 3D Three.js y el orbe adoptan un **rojo neón láser ultra saturado** (`#FF0000` / `#DD0F0E`) con bloom limpio e intenso.

---

## 2. Usuarios e Historias de Usuario

### 2.1. Usuarios
- **Usuario Principal (Fabricio Moreno / Power User):** Interactúa con Akai a través de la voz en un setup de 3 monitores. Necesita respuestas ultrarrápidas en el día a día, pero desea pedirle verbalmente a Akai que "piense a fondo" o use "razonamiento avanzado" cuando enfrenta un problema técnico desafiante, confiando en que Akai volverá automáticamente a su modo liviano cuando termine.
- **Ecosistema / Agente Asistente Akai:** Procesa peticiones manteniendo una huella de recursos mínima (~0% CPU en reposo, 0 MB VRAM) y preserva el contrato conversacional estricto de 4 campos JSON (`voz`, `texto_orbe`, `modulo_izquierdo`, `espera_respuesta`).

### 2.2. Historias de Usuario (HU)

- **HU-1 (Activación por Lenguaje Natural):** Como usuario, quiero poder pedirle a Akai de forma verbal que utilice razonamiento avanzado, pensamiento extendido o su mayor nivel de inteligencia dentro de una consulta, para elevar su capacidad analítica sin tener que abrir consolas ni modificar archivos de configuración manualmente.
- **HU-2 (Acuse Acústico Instantáneo Especializado):** Como usuario, al solicitar razonamiento avanzado quiero escuchar un acuse de recibo inmediato y cálido en menos de 800 ms (ej: *"Activando razonamiento avanzado, dame unos segundos para pensarlo a fondo y te respondo en breve"*) para saber que mi orden fue comprendida mientras el sistema prepara la respuesta profunda.
- **HU-3 (Cero Latencia Percibida en Conmutación):** Como usuario, quiero que la preparación del motor de razonamiento profundo (`gemini-3.8-flash-high`) ocurra en segundo plano mientras escucho la locución del acuse rápido, de modo que no perciba pausas ni trabas antes de que comience el análisis.
- **HU-4 (Retorno Automático en Tareas de Un Solo Paso):** Como usuario, cuando haga una pregunta puntual que requiera razonamiento avanzado, quiero que Akai responda con profundidad y que inmediatamente después el sistema regrese al modo base (Low), asegurando que mis siguientes consultas no consuman cuotas de razonamiento innecesariamente.
- **HU-5 (Confirmación Orgánica en Tareas Multi-Paso):** Como usuario, cuando una tarea compleja requiera varias etapas de interacción, quiero que Akai me pregunte orgánicamente al final de su turno si deseo continuar el siguiente paso con razonamiento avanzado, de manera que yo mantenga el control del nivel de esfuerzo cognitivo.
- **HU-6 (Reversión Inmediata ante Desistimiento o Silencio):** Como usuario, si Akai me pregunta si deseo seguir con razonamiento avanzado y yo digo "no", doy otra orden no relacionada, me quedo en silencio durante 10 segundos, o le digo "ciérrate", quiero que el sistema descarte el modo avanzado y regrese a Low sin fricción.
- **HU-7 (Señalización Visual de Alta Concentración):** Como usuario, quiero que durante el modo de razonamiento avanzado el Dock adquiera un fondo negro opaco profundo y el orbe 3D brille en rojo neón láser ultra saturado con la etiqueta `[Razonamiento Avanzado]`, para tener certeza visual instantánea del estado cognitivo de Akai respetando su estética carmesí.
- **HU-8 (Degradación Silenciosa y Resiliencia):** Como usuario, si la conmutación al modelo High falla o tarda más de lo previsto, quiero que Akai responda con el modelo base y registre el suceso silenciosamente en el log, sin ventanas emergentes de error ni bloqueos de pantalla.

---

## 3. Definiciones

- **Modo Base (Low Effort):** Estado operativo predeterminado de Akai. Ejecuta `agy.exe` con `--model gemini-3.8-flash-low --effort low`. Optimizado para latencia ultrabaja, fluidez verbal y consumo mínimo de tokens.
- **Modo Razonamiento Extendido / Avanzado (High Effort):** Estado cognitivo de alta concentración. Ejecuta `agy.exe` con `--model gemini-3.8-flash-high --effort high`. El modelo genera cadenas de pensamiento profundas antes de emitir su síntesis final.
- **Reinicio en Caliente con Continuidad (`--continue`):** Procedimiento en [AntigravityDaemon](../../src/backend/antigravity_daemon.py) mediante el cual el subproceso actual de `agy.exe` es finalizado limpiamente y sustituido por uno nuevo con parámetros actualizados (`--model` / `--effort`), cargando la sesión previa intacta mediante la bandera `--continue`.
- **Pre-filtro Híbrido en Python:** Función de inspección léxica síncrona en [src/backend/core.py](../../src/backend/core.py) con tiempo de ejecución < 2 ms, encargada de detectar disparadores explícitos de pensamiento avanzado antes de despachar el comando a Groq y al Daemon.
- **Track A (Instant Ack - Groq Function Calling):** Vía rápida acústica en [src/backend/instant_ack.py](../../src/backend/instant_ack.py) que detecta la intención mediante Tool Calling (`activar_razonamiento_avanzado`) o System Prompt calibrado y sintetiza la locución de acuse de amortiguamiento en Edge-TTS.
- **Track B (Deep Brain - AntigravityDaemon):** Vía de inferencia principal en [src/backend/antigravity_daemon.py](../../src/backend/antigravity_daemon.py) encargada del razonamiento, acceso a herramientas y producción del contrato de 4 campos JSON.
- **Sesgo a Base (Bias hacia Low):** Regla arquitectónica inmutable según la cual el estado cognitivo de Akai tiende naturalmente hacia el modo Low; la permanencia en High requiere confirmación explícita y activa del usuario en cada turno.
- **Estética Neón Oscuro Carmesí:** Esquema visual en [src/frontend/styles.css](../../src/frontend/styles.css) y [src/frontend/visualizer.js](../../src/frontend/visualizer.js) donde el Dock abandona la translucidez en favor de un negro opaco absoluto (`#000000`) y la esfera 3D intensifica su shader de bloom a rojo neón láser saturado (`#FF0000`).

---

## 4. Requisitos Funcionales (EARS)

### 4.1. Detección Híbrida de Intención de Razonamiento Extendido

- **RF-1 (Ubiquitous):** EL SISTEMA reconocerá patrones lingüísticos y frases gatillo naturales en español indicativas de razonamiento avanzado, incluyendo entre otras:
  - *"utiliza razonamiento avanzado"* / *"usa razonamiento avanzado"*
  - *"activa el razonamiento extendido"* / *"con razonamiento extendido"*
  - *"analiza a fondo con razonamiento avanzado"*
  - *"usa tu mayor nivel de inteligencia"* / *"nivel máximo de razonamiento"*
  - *"piensa esto muy bien"* / *"razona esto a fondo"*
  - *"modo razonamiento"* / *"pensamiento profundo"*
- **RF-2 (Event-driven):** CUANDO el usuario pronuncie un comando de voz, EL SISTEMA ejecutará en menos de 2 milisegundos un pre-filtro léxico en Python ([src/backend/core.py](../../src/backend/core.py)) para determinar si el texto contiene gatillos de razonamiento extendido.
- **RF-3 (Event-driven):** CUANDO el pre-filtro de Python identifique un gatillo o cuando Groq en Track A evalúe la solicitud:
  - El motor de Groq ([src/backend/instant_ack.py](../../src/backend/instant_ack.py)) confirmará la invocación de la herramienta/función `activar_razonamiento_avanzado`.
  - El sistema iniciará inmediatamente el procedimiento de conmutación concurrente en [AntigravityDaemon](../../src/backend/antigravity_daemon.py).
- **RF-4 (Event-driven):** CUANDO se active el modo de razonamiento avanzado, EL SISTEMA generará a través de Track A una locución de acuse inmediato (Instant Ack) de longitud acotada (≤ 16 palabras, ≤ 85 caracteres) que confirme explícitamente la elevación cognitiva y amortigüe el tiempo de pensamiento (ejemplos):
  - *"Activando razonamiento avanzado, dame unos segundos para pensarlo a fondo y te respondo en breve."*
  - *"Entendido Fabricio, elevaré mi nivel de razonamiento para analizarlo y ya te digo."*
  - *"Comprendido, activo razonamiento profundo para revisar esto con cuidado y te cuento enseguida."*

### 4.2. Conmutación Concurrente en AntigravityDaemon

- **RF-5 (State-driven):** MIENTRAS `agy.exe` opere en modo headless `stream-json`, EL SISTEMA **NO** enviará directivas interactivas `/model` ni `/effort` a través del pipe `stdin`, evitando el error de argumentos de Antigravity CLI.
- **RF-6 (Event-driven):** CUANDO se solicite la conmutación al Modo Razonamiento Avanzado:
  1. [AntigravityDaemon](../../src/backend/antigravity_daemon.py) detendrá de forma ordenada el proceso activo de `agy.exe`.
  2. Lanzará de inmediato una nueva instancia del subproceso en `src/akai_brain/` utilizando las banderas:
     `agy.exe --continue --model gemini-3.8-flash-high --effort high --input-format stream-json --output-format stream-json --dangerously-skip-permissions`
  3. Establecerá el flag interno `current_reasoning_mode = "HIGH"`.
- **RF-7 (Ubiquitous):** EL SISTEMA ejecutará el reinicio en caliente de `agy.exe` de forma asíncrona y paralela a la síntesis y reproducción de voz del Instant Ack (Track A), garantizando que el nuevo demonio esté listo para recibir el prompt antes o en el mismo instante en que concluye la locución del acuse rápido.
- **RF-8 (State-driven):** MIENTRAS se encuentre en modo High, EL SISTEMA inyectará en la instrucción enviada al Daemon la directiva explícita de razonamiento profundo para orientar la formulación de la respuesta estructurada.

### 4.3. Flujo Conversacional, Confirmación Multi-paso y Sesgo a Base (Bias hacia Low)

- **RF-9 (State-driven):** MIENTRAS la respuesta generada por Deep Brain en modo High tenga el atributo `espera_respuesta: false` (tarea de un solo paso o consulta auto-conclusiva):
  - EL SISTEMA reproducirá la voz de respuesta completa y presentará el contenido visual.
  - Al concluir la reproducción de audio, EL SISTEMA revertirá **automáticamente** [AntigravityDaemon](../../src/backend/antigravity_daemon.py) al modo base (`gemini-3.8-flash-low` con `--effort low`) mediante un reinicio en segundo plano con `--continue`.
  - Akai pasará a reposo (`STANDBY`) o espera normal sin intervención del usuario.
- **RF-10 (State-driven):** MIENTRAS la respuesta generada por Deep Brain en modo High tenga el atributo `espera_respuesta: true` (tarea interactiva o de múltiples pasos):
  - EL SISTEMA instruirá al modelo en [src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md) para que añada orgánicamente al final de su mensaje de voz la confirmación:
    *"¿Deseas que continúe el siguiente paso con razonamiento avanzado?"* (o fórmula conversacional equivalente).
  - EL SISTEMA abrirá la captura de audio en modo `LISTENING` con un timeout estricto de **10 segundos**.
- **RF-11 (Event-driven):** CUANDO el usuario responda a la pregunta de confirmación con una afirmación explícita (*"sí"*, *"claro"*, *"por favor"*, *"continúa"*, *"dale"*, *"adelante"*):
  - EL SISTEMA mantendrá el demonio en modo `gemini-3.8-flash-high` para el siguiente turno conversacional.
  - Si el usuario incluye la siguiente orden en la misma frase afirmativa (ej. *"Sí, ahora analiza la estructura de la base de datos"*), EL SISTEMA procesará dicha instrucción de inmediato en modo High dentro de esa misma interacción sin requerir un turno extra.
- **RF-12 (Event-driven):** CUANDO el usuario responda negativamente (*"no"*, *"déjalo ahí"*, *"así está bien"*), emita una orden no afirmativa genérica (ej. *"abre la calculadora"*), ocurra un timeout de 10 segundos de silencio, pronuncie un comando de standby (*"ciérrate"*, *"descansa"*), o presione el botón manual `✕` / minimizado:
  - EL SISTEMA revertirá **inmediatamente** [AntigravityDaemon](../../src/backend/antigravity_daemon.py) al modo base Low (`gemini-3.8-flash-low` con `--effort low`).
  - Si el usuario emitió una orden alternativa (ej. *"abre la calculadora"*), dicha orden será despachada en modo base Low.

### 4.4. Sistema de Diseño e Identidad Visual (PyWebView / Three.js)

- **RF-13 (Ubiquitous):** EL SISTEMA mantendrá estricta fidelidad a la identidad cromática carmesí de Akai ("Rojo" en japonés). Queda prohibido el empleo de tonalidades moradas, violetas o colores desalineados con la identidad de marca.
- **RF-14 (State-driven):** MIENTRAS el sistema se encuentre en Modo Razonamiento Avanzado (`current_reasoning_mode == "HIGH"`):
  1. El contenedor del Dock ([src/frontend/styles.css](../../src/frontend/styles.css)), el panel izquierdo de tarjetas/Markdown/código (`#preview-module`), y la Ventana Grande ([src/frontend/expanded.css](../../src/frontend/expanded.css)) adoptarán de forma sincronizada la clase `.dock-deep-focus` con fondo **negro opaco absoluto** (`#000000` / `#050505`), realzado por bordes carmesí láser de alta definición (`rgba(255, 30, 30, 0.65)`) y sombras de resplandor profundo (`0 0 24px rgba(220, 15, 15, 0.28)`).
  2. El visualizador 3D Three.js ([src/frontend/visualizer.js](../../src/frontend/visualizer.js)) transicionará sus gradientes de color superior e inferior a un **rojo neón láser ultra saturado** (`colorTop = #FF2020`, `colorBottom = #DD0F0E`), elevando el umbral y ganancia del pase de postprocesamiento (`UnrealBloomPass`) a un bloom concentrado y nítido.
  3. El visualizador renderizará el texto de estado en el orbe como `[Razonamiento Avanzado]`, truncado defensivamente a ≤ 60 caracteres.
- **RF-15 (Event-driven):** CUANDO el sistema revierta al modo base Low:
  - EL SISTEMA removerá la clase `.dock-deep-focus` aplicando una transición CSS suave (400ms fade) para retornar fluidamente al vidrio translúcido ahumado (`.smoked-glass`) tanto en el Dock, como en el panel izquierdo y la ventana grande al finalizar la locución del audio de respuesta.
  - El visualizador 3D restaurará fluidamente los valores de color y bloom correspondientes al estado operativo estándar (`WAITING`, `LISTENING`, `THINKING` o `STANDBY`).
- **RF-16 (State-driven):** MIENTRAS el asistente esté minimizado en el Mini-Visualizador Low-Poly (88×88 px), EL SISTEMA reflejará el modo de razonamiento avanzado mediante el pulso de la malla en rojo láser saturado y un borde de acento carmesí reforzado.
- **RF-17 (State-driven):** MIENTRAS el sistema esté en modo razonamiento avanzado, el gestor de la bandeja del sistema (`TrayManager` en [src/backend/core.py](../../src/backend/core.py)) actualizará el tooltip dinámico a:
  *"Akai — Razonamiento Avanzado (Pensando a fondo)"*.

### 4.5. Tolerancia a Fallos y Comportamiento no Deseado (Unwanted Behavior)

- **RF-18 (Unwanted behavior):** SI la solicitud de conmutación a `gemini-3.8-flash-high` genera un error o si el subproceso de `agy.exe` tarda más de 5.0 segundos en responder a la señal de arranque:
  - EL SISTEMA registrará la advertencia en [logs/akai.log](../../logs/akai.log).
  - EL SISTEMA cancelará el intento de conmutación y despachará la consulta utilizando el proceso base activo en `gemini-3.8-flash-low`.
  - EL SISTEMA **NO** desplegará ventanas de alerta del sistema operativo ni interrumpirá el flujo vocal con el usuario.
- **RF-19 (Unwanted behavior):** SI el usuario corta la interacción abruptamente mediante el botón `✕` (`request_standby()`) mientras se ejecuta una inferencia en High:
  - EL SISTEMA cancelará la llamada a la API (`global_interaction_id += 1`), abortará la captura de audio en 0.032 ms y forzará la reversión del demonio a Low antes de consolidar el estado de reposo.

---

## 5. Requisitos No Funcionales (RNF)

- **RNF-1 (Zero-Bloatware y Recursos de Sistema):**
  - El proceso de conmutación entre modos no debe incrementar el consumo de memoria RAM del proceso principal de Python en más de **8 MB**.
  - En estado de reposo (`STANDBY`), el uso de CPU debe mantenerse en **~0.00%** y la VRAM en **0 MB** dedicados en la GPU NVIDIA RTX 2060.
- **RNF-2 (Latencia Percibida Cero - Masked Latency):**
  - La conmutación en caliente de `agy.exe` (que insume ~800 ms) debe completarse íntegramente durante la reproducción de audio del Instant Ack (que insume entre 2.2s y 3.5s), logrando **0 ms de latencia adicional percibida** por el usuario.
- **RNF-3 (Tiempo de Detección de Intención < 2 ms):**
  - El pre-filtro de intención en Python debe resolver la clasificación del comando en menos de 2 milisegundos sin llamadas externas a red ni operaciones bloqueantes de I/O.
- **RNF-4 (Economía de Cuotas y Tokens - Sesgo Estricto a Base):**
  - El sistema no debe permanecer en modo High por más de 1 turno conversacional sin una confirmación afirmativa explícita del usuario, previniendo el agotamiento involuntario del límite de cuotas de Gemini.
- **RNF-5 (Tolerancia a Fallos Silenciosa):**
  - Cualquier degradación de red, error de reinicio o fallo de parsing debe resolverse internamente en silencio, volcando trazas limpias a [logs/akai.log](../../logs/akai.log) y preservando siempre la continuidad del asistente.
- **RNF-6 (Integridad Estética):**
  - La paleta visual debe cumplir rigurosamente con los lineamientos de diseño de Akai: negro obsidiana (`#000000` / `#050505`), rojo carmesí (`#D60B0B`) y rojo neón láser (`#FF0000`), sin desviaciones hacia paletas violáceas.

---

## 6. Casos de Uso y Flujos de Interacción Paso a Paso

```mermaid
sequenceDiagram
    autonumber
    actor Usuario
    participant UI as PyWebView (Dock / Three.js)
    participant Core as Backend Python (core.py)
    participant Ack as Track A (Groq Instant Ack)
    participant Daemon as Track B (AntigravityDaemon agy.exe)

    Usuario->>Core: "Oye Akai, analiza a fondo con razonamiento avanzado el flujo de datos"
    Core->>UI: setProcessing() -> UI cambia a [Pensando...]
    Core->>Core: Pre-filtro Python (<2ms) detecta 'razonamiento avanzado'
    
    par Concurrencia de Acuse y Conmutación en Caliente
        Core->>Ack: Generar acuse de amortiguamiento (Tool call)
        Ack-->>Core: "Activando razonamiento avanzado, dame unos segundos..."
        Core->>UI: playAkaiVoice() [Acuse inmediato] + Activar .dock-deep-focus (Negro + Rojo Neón)
    and
        Core->>Daemon: Reinicio en caliente: agy.exe --continue --model gemini-3.8-flash-high --effort high
        Daemon-->>Core: Daemon listo en High (~800ms, cubierto por la voz del acuse)
    end

    Core->>Daemon: Enviar prompt con contexto de análisis profundo
    Daemon-->>Core: Retorna JSON {voz, texto_orbe, modulo_izquierdo, espera_respuesta}
    
    Core->>UI: playAkaiVoice() [Respuesta definitiva profunda] + Renderizar Markdown
    
    alt Caso A: espera_respuesta == false (Paso Único)
        UI-->>Core: Audio finalizado
        Core->>Daemon: Reversión automática a Low (--continue --model gemini-3.8-flash-low --effort low)
        Core->>UI: Remover .dock-deep-focus (Retorno a .smoked-glass)
    else Caso B: espera_respuesta == true (Multi-paso)
        UI-->>Core: Audio finalizado con pregunta: "¿Deseas continuar el siguiente paso con razonamiento avanzado?"
        Core->>UI: setListening() con timeout 10s
        alt Usuario dice "Sí, continúa"
            Usuario->>Core: "Sí, dale"
            Core->>Daemon: Siguiente turno procesado en High
        else Usuario dice "No" / Silencio 10s / "Ciérrate"
            Usuario->>Core: [Silencio / "No" / "Descansa"]
            Core->>Daemon: Reversión inmediata a Low
            Core->>UI: Remover .dock-deep-focus (Retorno a .smoked-glass)
        end
    end
```

### Caso de Uso 1: Consulta Compleja de Un Solo Paso con Razonamiento Avanzado
1. El usuario invoca: *"Oye Akai, utiliza el razonamiento avanzado para explicarme las diferencias arquitectónicas entre un modelo monolítico y microservicios reactivos"*.
2. El pre-filtro de Python detecta la intención en < 2 ms.
3. Track A genera el acuse instantáneo: *"Activando razonamiento avanzado, dame unos segundos para pensarlo a fondo y te respondo en breve"*.
4. PyWebView activa la clase `.dock-deep-focus`: el Dock se transforma en negro obsidiana profundo y el visualizador 3D se ilumina en rojo neón láser saturado (`#FF0000`).
5. En paralelo, [AntigravityDaemon](../../src/backend/antigravity_daemon.py) se reinicia con `--continue --model gemini-3.8-flash-high --effort high` en ~800 ms mientras el usuario escucha la locución de acuse.
6. El Daemon procesa la instrucción con esfuerzo High y retorna la respuesta exhaustiva con `espera_respuesta: false` y tarjetas de análisis en `modulo_izquierdo`.
7. Akai reproduce la síntesis de voz completa y despliega las tarjetas en el previsualizador.
8. Al terminar de hablar, como `espera_respuesta` es `false`, Akai revierte de inmediato el subproceso a Low (`gemini-3.8-flash-low` con `--effort low`), restaura el fondo translúcido `.smoked-glass` y entra a `STANDBY`.

### Caso de Uso 2: Tarea Multi-Paso con Confirmación Activa del Usuario
1. El usuario solicita: *"Oye Akai, con razonamiento avanzado refactoricemos el pipeline de audio paso a paso"*.
2. Akai emite el acuse rápido y conmuta a High en segundo plano.
3. Deep Brain genera el análisis del paso 1 con `espera_respuesta: true` y añade al final de la voz: *"He estructurado la primera fase de desacoplamiento del buffer. ¿Deseas que continúe el siguiente paso con razonamiento avanzado?"*.
4. Akai abre el micrófono (`LISTENING`) durante 10 segundos.
5. El usuario responde claramente: *"Sí, continuemos con el paso dos"*.
6. El sistema detecta la confirmación afirmativa y mantiene el Daemon en High para ejecutar el paso 2 con profundidad.

### Caso de Uso 3: Tarea Multi-Paso con Desistimiento o Silencio (Sesgo a Low)
1. Continuando el Caso de Uso 2, Akai presenta el paso 2 y pregunta: *"¿Deseas que sigamos con razonamiento avanzado para la tercera fase?"*.
2. El usuario dice: *"No, déjalo así por ahora, abre el bloc de notas"*.
3. El sistema detecta la no-afirmación / orden común.
4. Akai revierte de inmediato el Daemon a Low, restaura la estética de vidrio ahumado y despacha la orden de abrir el bloc de notas a través de la skill base de sistema.

### Caso de Uso 4: Cancelación por Standby o Cierre Manual
1. Mientras Akai está en pleno proceso de pensamiento profundo en modo High, el usuario dice: *"Akai, ciérrate"* o hace clic en el botón `✕` del Dock.
2. El backend aborta la tarea asíncrona, silencia el audio, revierte el demonio a Low y oculta la ventana en la bandeja del sistema en menos de 50 ms.

---

## 7. Casos Límite y Contingencias

1. **Invocación Redundante ("Spam" de comandos de razonamiento):** Si el usuario pide *"razonamiento avanzado"* cuando Akai ya se encuentra en modo High, el sistema no forzará reinicios repetidos de `agy.exe`; validará que `current_reasoning_mode == "HIGH"` y procesará la orden directamente sin latencia adicional.
2. **Caída o Cuelgue de `agy.exe` durante el Reinicio:** Si el subproceso tarda más de 5 segundos en levantar la nueva sesión, el watchdog interno de [AntigravityDaemon](../../src/backend/antigravity_daemon.py) abortará la conmutación, relanzará el modelo Low base y servirá la respuesta estándar informando al log.
3. **Omisión de la Pregunta de Confirmación por parte del LLM:** Si por variación estocástica el LLM emite `espera_respuesta: true` pero olvida formular la pregunta al final de su locución, el backend detectará que la frase de confirmación está ausente e inyectará de forma defensiva el retorno a Low en el siguiente turno salvo que el usuario vuelva a solicitar High de forma explícita.
4. **Respuestas Ambiguas del Usuario:** Si ante la pregunta de confirmación el usuario dice algo no clasificable como afirmativo (ej. *"tal vez"*, *"no sé"*, o carraspea), la política de Sesgo a Low considerará la respuesta como no afirmativa y revertirá inmediatamente a Low.
5. **Cierre Inesperado de Windows o Crash de Explorador:** Al persistirse el estado conversacional en [src/akai_brain/last_session_context.json](../../src/akai_brain/last_session_context.json), un reinicio de sistema siempre arrancará a Akai en modo Low por defecto, garantizando cero herencia involuntaria de modos de alto consumo en arranques en frío.

---

## 8. Fuera de Alcance

- **Ejecución de LLMs Locales de Alto Parámetro:** No se integrarán modelos locales de 32B o 70B en Ollama/vLLM para no saturar la RTX 2060 (6GB VRAM) ni competir con tareas gráficas del usuario.
- **Selectores Gráficos Manuales (Sliders/Dropdowns) en la UI:** Siguiendo la constitución de Akai, no se agregarán controles manuales de selección de modelo en la pantalla; la interacción se gobierna puramente por voz.
- **Modificación del Contrato de 4 Campos JSON:** El esquema de comunicación entre Deep Brain y Python permanece estrictamente limitado a `{voz, texto_orbe, modulo_izquierdo, espera_respuesta}`.
- **Cambio Permanente a Modo High:** No se contempla ninguna opción de configuración para dejar Akai fijada permanentemente en High; el sesgo de retorno al modo Low base es absoluto.

---

## 9. Matriz de Trazabilidad y Criterios de Aceptación

| ID Requisito | Historia de Usuario | Componente Principal | Criterio de Aceptación Verificable |
| :--- | :--- | :--- | :--- |
| **RF-1, RF-2** | HU-1 | `src/backend/core.py` | El pre-filtro de Python reconoce comandos clave en < 2 ms y marca la bandera de elevación cognitiva. |
| **RF-3, RF-4** | HU-2 | `src/backend/instant_ack.py` | Track A sintetiza y reproduce una locución específica de acuse de razonamiento avanzado en < 800 ms. |
| **RF-5, RF-6, RF-7**| HU-3 | `src/backend/antigravity_daemon.py`| `agy.exe` se reinicia en caliente con `--continue --model gemini-3.8-flash-high --effort high` en ~800 ms durante el acuse (0 ms latencia percibida). |
| **RF-8, RF-9** | HU-4 | `src/backend/core.py` | Ante tareas de un solo paso (`espera_respuesta: false`), Akai responde a fondo y revierte automáticamente a Low al silenciarse. |
| **RF-10, RF-11** | HU-5 | `src/akai_brain/AGENTS.md` | En tareas multi-paso (`espera_respuesta: true`), Akai incluye la pregunta orgánica de confirmación; si el usuario dice "sí", permanece en High. |
| **RF-12** | HU-6 | `src/backend/core.py` | Ante respuesta negativa, orden no afirmativa, timeout de 10s o comando standby, Akai conmuta de inmediato a Low. |
| **RF-13, RF-14, RF-15**| HU-7 | `src/frontend/styles.css` / `visualizer.js` | En modo High, el Dock adquiere fondo negro opaco profundo (`.dock-deep-focus`) y el orbe Three.js brilla en rojo neón láser saturado (`#FF0000`). |
| **RF-16, RF-17** | HU-7 | `src/frontend/` / `TrayManager` | El texto del orbe muestra `[Razonamiento Avanzado]` (≤60 chars) y el tooltip del Tray se actualiza correspondientemente. |
| **RF-18, RF-19** | HU-8 | `src/backend/antigravity_daemon.py` | Ante fallos o cancelaciones por `✕`, el sistema no emite errores del SO, registra en `logs/akai.log` y regresa limpiamente a Low. |
| **RNF-1 a RNF-6**| HU-1..HU-8| Arquitectura General | 0.00% CPU en reposo, 0 MB VRAM dedicada, 0 ms latencia percibida y 100% fidelidad estética carmesí. |
