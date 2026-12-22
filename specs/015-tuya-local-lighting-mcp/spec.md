# Spec 015 — Servidor MCP para Iluminación Local (Magic Home / FluxLED) y Motor de Escenas Dinámicas

**Estado:** Aprobada e Implementada  
**Área:** Ecosistema MCP / IoT Local / Domótica Hardware / Automatización de Entorno Físico  
**Fecha:** Octubre 2026  
**Autor:** SDD Spec Writer & Architect  

---

## 1. Contexto y Motivación

A lo largo de las especificaciones 001 a 014, Akai OS Assistant se consolidó como una aplicación nativa de sistema operativo rápida, no intrusiva y con tolerancia cero al bloatware. Su arquitectura cognitiva desacoplada en [src/akai_brain/](../../src/akai_brain) le otorga soberanía operativa completa sobre el sistema de archivos (Everything SDK/CLI), control de aplicaciones y ventanas Win32, reciclaje seguro, memoria semántica a largo plazo y conmutación de razonamiento extendido.

No obstante, la interacción de Akai ha permanecido confinada dentro de los límites virtuales de la pantalla y el sistema operativo. Para evolucionar hacia un asistente personal omnipresente y contextual para su creador (Fabricio Moreno / Azbadger), Akai debe extender sus capacidades hacia el **entorno físico** del espacio de trabajo.

### El Entorno Físico Actual
En el espacio de trabajo del usuario operan actualmente dos fuentes de iluminación inteligente regulable:
1. **Luz del Monitor:** Barra de iluminación / tira de monitor (IP: `192.168.x.2`, MAC: `<MAC_MONITOR>`).
2. **Luz de la Cama:** Tira o luminaria ambiental de cabecera (IP: `192.168.x.6`, MAC: `<MAC_CAMA>`).

Ambos dispositivos operan bajo el hardware **Controller RGB&W (0x04)** compatible con el protocolo **Magic Home / Zengge (FluxLED)** en el puerto local **TCP 5577**. Permiten control instantáneo de encendido/apagado, modulación de brillo (0-100%), color RGB cromático y diodos dedicados de luz blanca cálida nativa (CCT/Warm White), **sin requerir cuentas en la nube, ni APIs externas, ni claves criptográficas locales**.

### La Solución
Implementar el **Servidor MCP de Iluminación Local Magic Home (Smart Lighting MCP) y Motor de Escenas Dinámicas**:
- **Protocolo Abierto MCP (Model Context Protocol):** Integración nativa a través del estándar abierto de Anthropic/Linux Foundation, permitiendo que el subproceso cognitivo de Akai (`agy.exe` en [src/akai_brain/](../../src/akai_brain)) descubra, razone y ejecute herramientas de domótica sin fricción.
- **Control 100% Local en Tiempo de Ejecución (Zero Cloud en Runtime):** Comunicación directa mediante sockets TCP en el puerto 5577 utilizando `flux_led`. Las órdenes se transmiten directamente desde la PC a las IPs de las bombillas con latencias ínfimas (~15 ms - 50 ms), funcionando de forma ininterrumpida incluso si se corta la conexión exterior a internet.
- **Aislamiento de Entorno `.venv_mcp`:** Entorno virtual secundario dedicado exclusivamente al MCP en `src/akai_brain/.venv_mcp/`, garantizando aislamiento hermético y cero impacto en el `.venv` raíz.
- **Motor Extensible de Escenas (`lighting_scenes.json`):** Creación de un sistema declarativo de presets ambientales ("Modo normal", "Modo Akai", "Modo cálido", "Modo 2022") con capacidad para que el usuario defina y guarde nuevas escenas en lenguaje natural directamente hablando con Akai. El "Modo normal" actúa como estado predeterminado de encendido.
- **Respuesta Acústica Instantánea en Track A (<800 ms):** Acuses contextuales ultra rápidos generados en Groq y sintetizados con la voz oficial de Akai (`fr-FR-VivienneMultilingualNeural`), cubriendo de forma elegante el tiempo de despacho del socket.

---

## 2. Usuarios e Historias de Usuario

### 2.1. Usuarios
- **Usuario Principal (Fabricio Moreno / Azbadger):** Desarrollador y creador de Akai. Trabaja en un setup de 3 monitores y requiere manipular su entorno físico de iluminación mediante órdenes verbales concisas o escenas complejas, sin esperas, sin tocar su smartphone y con absoluta privacidad.
- **Akai OS Assistant (Agente / Cerebro Cognitivo):** Asistente residente que coordina las herramientas MCP en segundo plano, respetando su contrato de 4 campos JSON y manteniendo inalterado el principio de consumo cero de recursos en reposo.

### 2.2. Historias de Usuario (HU)

- **HU-1 (Control Granular e Individual de Dispositivos):**  
  Como usuario, quiero pedirle a Akai que encienda, apague, cambie de color, modifique la temperatura de blanco o ajuste el brillo de una luz específica ("luz del monitor" o "luz de la cama") mediante voz natural, para adaptar la iluminación puntual de cada zona según mi actividad sin recurrir a la aplicación móvil.

- **HU-2 (Control Grupal Sincronizado):**  
  Como usuario, quiero dar órdenes colectivas como *"apaga todas las luces"*, *"enciende las luces"* o *"pon la iluminación al 50%"*, para controlar simultáneamente ambos focos en una única orden verbal y sin latencia añadida.

- **HU-3 (Activación Inmediata de Escenas Predefinidas):**  
  Como usuario, quiero invocar presets de iluminación mediante comandos directos como *"activa modo normal"*, *"modo cálido"*, *"modo 2022"* o *"modo Akai"*, para que Akai reconfigure instantáneamente el estado, brillo y tono de todas las luces del espacio según el ambiente deseado. El "Modo normal" es el estado base de encendido por defecto.

- **HU-4 (Creación y Extensión Dinámica de Escenas por Voz):**  
  Como usuario, quiero poder solicitarle a Akai que cree, modifique o memorice una nueva escena personalizada verbalmente (ej. *"Akai, guarda una escena llamada 'Lectura' con la cama al 40% en blanco cálido y el monitor al 20%"*), para que persista automáticamente en el archivo de escenas y esté disponible para usos futuros sin necesidad de editar código manualmente.

- **HU-5 (Acuse Acústico Instantáneo en Track A y Confirmación Cero-Fricción):**  
  Como usuario, al dar un comando de iluminación, quiero escuchar una confirmación vocal natural y breve en menos de 800 ms (ej. *"Apagando la luz del monitor"*, *"Activando modo normal y calibrando el ambiente"*), asegurando una experiencia auditiva reactiva y fluida mientras el hardware físico reacciona en tiempo real.

- **HU-6 (Aislamiento de Dependencias y Seguridad de Credenciales):**  
  Como desarrollador, quiero que las dependencias del servidor MCP residan en un entorno virtual aislado (`src/akai_brain/.venv_mcp/`) y que las claves criptográficas locales (`local_key`) permanezcan en un archivo ignorado por control de versiones (`tuya_devices.json`), evitando la contaminación de librerías globales y la exposición accidental de secretos en repositorios Git.

---

## 3. Definiciones Técnicas

- **Model Context Protocol (MCP):** Especificación de protocolo abierto desarrollada para conectar de manera segura y estandarizada modelos de lenguaje con herramientas externas y fuentes de datos locales mediante transporte JSON-RPC sobre `stdio`.
- **`tinytuya`:** Librería de Python especializada en la ingeniería inversa y comunicación local con dispositivos Tuya WiFi (protocolos 3.1, 3.3, 3.4 y 3.5), permitiendo emitir comandos directos cifrados por socket TCP/UDP sin consultar servidores externos.
- **`tuya-local-mcp`:** Servidor MCP que expone las primitivas de `tinytuya` como herramientas estándar (`tools`) consumibles por clientes compatibles como `agy.exe`.
- **`device_id` (Virtual ID):** Identificador alfanumérico único asignado por Tuya a cada hardware.
- **`local_key`:** Llave de cifrado simétrico AES-128 de 16 caracteres generada durante el emparejamiento del dispositivo con la nube, indispensable para autenticar y cifrar los paquetes de control local en la LAN.
- **DPs (Data Points):** Puntos de datos estandarizados del modelo de objetos Tuya:
  - `DP 20` (Switch): Booleano (`true` / `false`) para encendido/apagado.
  - `DP 21` (Mode): Modo de operación (`"white"` para blancos, `"colour"` para RGB, `"scene"`, `"music"`).
  - `DP 22` (Bright): Nivel de brillo de blanco (escala entera 10 a 1000).
  - `DP 23` (Temp): Temperatura de color de blanco (escala 0 a 1000, cálido a frío).
  - `DP 24` (Colour): Cadena hexadecimal codificada en HSV (Hue 0-360, Sat 0-1000, Val 0-1000).
- **Beacons UDP Tuya (Puertos 6666 y 6667):** Difusiones UDP de descubrimiento que los dispositivos Tuya emiten periódicamente en la subred local para reportar su dirección IP y estado en tiempo real.
- **`mcp_config.json`:** Archivo de configuración estándar que `agy.exe` lee al iniciar en `src/akai_brain/` para instanciar subprocesos servidores de herramientas MCP.
- **Entorno Aislado `.venv_mcp`:** Subdirectorio `src/akai_brain/.venv_mcp/` que contiene su propio intérprete de Python y árbol de paquetes `site-packages`, blindado del entorno de ejecución principal de Akai.
- **Track A (Instant Ack):** Pipeline acústico rápido en [src/backend/instant_ack.py](../../src/backend/instant_ack.py) que detecta la intención y sintetiza un acuse vocal de amortiguamiento en <800 ms.
- **Track B (Deep Brain & MCP Execution):** Subproceso `agy.exe` que ejecuta el razonamiento y la invocación de herramientas MCP mediante sockets locales LAN en ~50-150 ms.

---

## 4. Requisitos Funcionales (EARS)

### 4.1. Infraestructura MCP, Aislamiento `.venv_mcp` y Descubrimiento en `agy.exe`

- **RF-1 (Ubiquitous):** EL SISTEMA mantendrá un entorno virtual independiente ubicado estrictamente en `src/akai_brain/.venv_mcp/`, con sus propias dependencias instaladas (`tinytuya`, servidor MCP y dependencias de transporte), sin tocar ni modificar los paquetes del `.venv` raíz de Akai.
- **RF-2 (Ubiquitous):** EL SISTEMA definirá la configuración del servidor de iluminación en `src/akai_brain/.agents/mcp_config.json`, configurando el comando de arranque apuntando al intérprete de Python aislado:
  ```json
  {
    "mcpServers": {
      "tuya-local-lighting": {
        "command": ".venv_mcp/Scripts/python.exe",
        "args": ["-m", "tuya_local_mcp.server"],
        "env": {
          "TUYA_DEVICES_CONFIG": "tuya_devices.json",
          "TUYA_SCENES_CONFIG": "lighting_scenes.json"
        }
      }
    }
  }
  ```
- **RF-3 (Event-driven):** CUANDO `agy.exe` inicie su ejecución dentro de `src/akai_brain/`, EL SISTEMA cargará automáticamente las herramientas del servidor `tuya-local-lighting` sin requerir parámetros de línea de comandos adicionales.
- **RF-4 (Event-driven):** CUANDO se instale o configure el servidor MCP por primera vez, EL SISTEMA proporcionará una regla de firewall de Windows (PowerShell con permisos de administrador) para habilitar el tráfico UDP entrante en los puertos **6666** y **6667** dirigido a `src\akai_brain\.venv_mcp\Scripts\python.exe`, garantizando la escucha sin obstáculos de los paquetes beacon de descubrimiento.

### 4.2. Control Granular Individual (Monitor y Cama)

- **RF-5 (Ubiquitous):** EL SISTEMA reconocerá y mapeará los siguientes identificadores y alias lingüísticos para cada dispositivo físico:
  - **Dispositivo Monitor:**
    - Alias: `"monitor"`, `"luz del monitor"`, `"barra del monitor"`, `"pantalla"`, `"luz de la pantalla"`.
    - ID/MAC de hardware: `<MAC_MONITOR>`.
  - **Dispositivo Cama:**
    - Alias: `"cama"`, `"luz de la cama"`, `"cabecera"`, `"cuarto"`, `"luz del cuarto"`.
    - ID/MAC de hardware: `<MAC_CAMA>`.
- **RF-6 (Event-driven):** CUANDO el usuario ordene encender o apagar una luz individual (ej. *"enciende la luz de la cama"*, *"apaga el monitor"*), EL SISTEMA invocará la herramienta correspondiente transmitiendo la instrucción por socket TCP local al `device_id` respectivo, conmutando el estado en menos de 150 ms.
- **RF-7 (Event-driven):** CUANDO el usuario ordene regular el brillo de una luz individual con un valor relativo o absoluto del 0% al 100% (ej. *"pon la luz del monitor al 30%"*, *"baja el brillo de la cama al mínimo"*):
  - EL SISTEMA escalará el valor porcentual a la escala interna de Tuya (rango 10 a 1000).
  - EL SISTEMA aplicará el ajuste inmediatamente sobre el dispositivo correspondiente en la LAN.
- **RF-8 (Event-driven):** CUANDO el usuario ordene cambiar el color de una luz individual especificando un color cromático o código hexadecimal (ej. *"pon la luz de la cama en rojo"*, *"cambia el monitor a azul celeste"*):
  - EL SISTEMA conmutará el modo a `colour`.
  - EL SISTEMA convertirá el valor de color a coordenadas HSV y las transmitirá al Data Point de color del dispositivo local.
- **RF-9 (Event-driven):** CUANDO el usuario ordene cambiar la temperatura de blanco de una luz individual (ej. *"pon la luz del monitor en blanco cálido"*, *"luz neutra en la cama"*, *"blanco frío"*):
  - EL SISTEMA conmutará el modo a `white`.
  - EL SISTEMA modulará la escala de temperatura (0 a 1000) correspondiendo a cálido (~2700K / 0), neutro (~4000K / 500) o frío (~6500K / 1000).

### 4.3. Control Grupal y Colectivo

- **RF-10 (Event-driven):** CUANDO el usuario emita una orden colectiva de encendido o apagado general (ej. *"apaga todas las luces"*, *"enciende las luces"*, *"apaga todo"*):
  - EL SISTEMA enviará la orden de forma concurrente o en ráfaga rápida (pipeline LAN) a todos los dispositivos registrados en `tuya_devices.json`.
  - El tiempo total de despacho para el conjunto no excederá los 250 ms.
- **RF-11 (Event-driven):** CUANDO el usuario emita una orden colectiva de brillo o tonalidad (ej. *"pon todas las luces al 50%"*, *"todas las luces en blanco cálido"*), EL SISTEMA aplicará los parámetros estandarizados a todos los dispositivos simultáneamente.

### 4.4. Motor Dinámico y Extensible de Escenas (`lighting_scenes.json`)

- **RF-12 (Ubiquitous):** EL SISTEMA mantendrá el archivo de configuración declarativo `src/akai_brain/lighting_scenes.json` con el inventario de presets ambientales, estructurado con el siguiente esquema JSON:
  ```json
  {
    "default_scene": "modo_normal",
    "scenes": {
      "modo_normal": {
        "name": "Modo normal",
        "description": "Modo predeterminado de encendido: Monitor en rojo y cama en salmón suave",
        "actions": {
          "cama": { "power": true, "mode": "colour", "brightness": 100, "rgb": [255, 120, 120], "color_hex": "#FF7878" },
          "monitor": { "power": true, "mode": "colour", "brightness": 100, "rgb": [255, 0, 0], "color_hex": "#FF0000" }
        }
      },
      "modo_akai": {
        "name": "Modo Akai",
        "description": "Ambiente inmersivo con ambas luces en rojo distintivo de Akai",
        "actions": {
          "monitor": { "power": true, "mode": "colour", "brightness": 100, "rgb": [255, 0, 0], "color_hex": "#FF0000" },
          "cama": { "power": true, "mode": "colour", "brightness": 100, "rgb": [255, 0, 0], "color_hex": "#FF0000" }
        }
      },
      "modo_calido": {
        "name": "Modo cálido",
        "description": "Luz cálida relajante activando diodos de blanco cálido nativos (Monitor 15%, Cama 30%)",
        "actions": {
          "monitor": { "power": true, "mode": "white", "brightness": 15, "temperature": 0 },
          "cama": { "power": true, "mode": "white", "brightness": 30, "temperature": 0 }
        }
      },
      "modo_2022": {
        "name": "Modo 2022",
        "description": "Contraste temático con monitor en azul puro y cama en rojo vibrante",
        "actions": {
          "monitor": { "power": true, "mode": "colour", "brightness": 100, "rgb": [0, 0, 255], "color_hex": "#0000FF" },
          "cama": { "power": true, "mode": "colour", "brightness": 100, "rgb": [255, 0, 0], "color_hex": "#FF0000" }
        }
      }
    }
  }
  ```
- **RF-13 (Event-driven):** CUANDO el usuario invoque verbalmente una escena (ej. *"activa modo normal"*, *"pon modo cálido"*, *"activa modo Akai"*, *"modo 2022"*):
  - EL SISTEMA consultará las directivas de dicha escena en `lighting_scenes.json`.
  - EL SISTEMA despachará los estados y parámetros correspondientes a cada luz en paralelo por socket LAN.
  - Al encender las luces sin especificar escena o tras reinicio, EL SISTEMA aplicará `modo_normal` como estado base predeterminado.
  - EL SISTEMA consultará las directivas de dicha escena en `lighting_scenes.json`.
  - EL SISTEMA despachará los estados y parámetros correspondientes a cada luz en paralelo por socket LAN.
- **RF-14 (Event-driven):** CUANDO el usuario solicite verbalmente registrar o actualizar una nueva escena (ej. *"Akai, guarda una escena llamada 'estudio' con el monitor al 80% blanco frío y la cama al 20%"*):
  - Akai estructurará la nueva escena dentro del esquema formal.
  - Akai persistirá la nueva entrada de forma atómica en `src/akai_brain/lighting_scenes.json`.
  - Akai confirmará la acción con la voz oficial y resumirá la configuración registrada.
- **RF-15 (Event-driven):** CUANDO el usuario pregunte por las escenas disponibles (ej. *"¿qué modos o escenas de luces tienes?"*):
  - Akai enumerará verbalmente los modos disponibles.
  - Akai renderizará en el panel visual izquierdo (`modulo_izquierdo`) tarjetas numeradas Glassmorphism (`[1]`, `[2]`, etc.) con el nombre, descripción y valores clave de cada escena para fácil referencia visual.

### 4.5. Pipeline Acústico e Instant Ack Especializado (Track A)

- **RF-16 (Event-driven):** CUANDO el usuario pronuncie una orden de iluminación o activación de escena, EL SISTEMA evaluará la intención en Track A ([src/backend/instant_ack.py](../../src/backend/instant_ack.py)) mediante un prompt de sistema especializado o pre-filtro rápido, generando un acuse auditivo ultra reactivo en **menos de 800 ms**.
- **RF-17 (Ubiquitous):** Las locuciones de acuse rápido de iluminación cumplirán con las siguientes directivas:
  - Longitud estricta: Una sola frase concisa de 5 a 11 palabras (máximo 60 caracteres).
  - Tono cálido, asertivo y de acompañamiento inmediato (ejemplos):
    - *"Apagando la luz del monitor."*
    - *"Encendiendo la iluminación de la cama."*
    - *"Ajustando el brillo de las luces al cincuenta por ciento."*
    - *"Activando modo normal y adecuando el ambiente."*
    - *"Modo Akai activado, sincronizando el carmesí."*
    - *"Cambiando las luces a blanco cálido."*
- **RF-18 (State-driven):** MIENTRAS Track A sintetiza y reproduce la locución de confirmación inmediata, Track B despachará concurrentemente la invocación de herramientas MCP sobre los sockets locales en ~50-150 ms, logrando que el cambio físico de las luces ocurra **antes o simultáneamente** con la finalización de la locución auditiva.

### 4.6. Seguridad de Credenciales y Protocolo de Insumos (`tuya_devices.json`)

- **RF-19 (Ubiquitous):** EL SISTEMA almacenará el mapa de dispositivos y claves simétricas en `src/akai_brain/tuya_devices.json` con el siguiente esquema:
  ```json
  {
    "devices": [
      {
        "name": "monitor",
        "ip": "192.168.1.XX",
        "device_id": "<MAC_MONITOR>_REAL_ID",
        "local_key": "16_CHAR_LOCAL_KEY",
        "protocol_version": "3.3"
      },
      {
        "name": "cama",
        "ip": "192.168.1.YY",
        "device_id": "<MAC_CAMA>_REAL_ID",
        "local_key": "16_CHAR_LOCAL_KEY",
        "protocol_version": "3.3"
      }
    ]
  }
  ```
- **RF-20 (Ubiquitous):** EL SISTEMA mantendrá `src/akai_brain/tuya_devices.json` y `*.bak` estrictamente incluidos en el archivo `.gitignore`, prohibiendo cualquier commit o exportación que exponga direcciones IP locales o claves `local_key`.
- **RF-21 (Ubiquitous):** EL SISTEMA proveerá instrucciones y scripts asistentes de una sola vez (`tools/extract_tuya_keys.py` o integración guiada de `tinytuya wizard`) para que el usuario vincule temporalmente sus dispositivos a la cuenta Smart Life / Tuya Smart (`<tu-correo-tuya@ejemplo.com>`) en `iot.tuya.com`, extraiga las credenciales locales de forma automática y las deposite en `tuya_devices.json`. Tras esta extracción inicial, las luces **no volverán a depender de Tuya Cloud**.

### 4.7. Tolerancia a Fallos y Comportamiento No Deseado (Unwanted Behavior)

- **RF-22 (Unwanted behavior):** SI una bombilla física está desconectada del enchufe de pared, apagada desde el interruptor manual de corriente o su dirección IP en la LAN cambia:
  - El socket local de `tinytuya` emitirá un timeout de conexión controlado (máximo 1.5s).
  - EL SISTEMA capturará la excepción internamente y registrará el evento en [logs/akai.log](../../logs/akai.log).
  - Akai responderá verbalmente de forma relajada y natural (ej. *"No pude conectar con la luz de la cama, parece estar apagada desde el interruptor"*), sin bloquear la interfaz gráfica ni disparar ventanas de error del sistema operativo.
- **RF-23 (Unwanted behavior):** SI ocurre una orden grupal o de escena y uno de los dispositivos falla pero el otro responde con éxito:
  - EL SISTEMA aplicará la configuración sobre el dispositivo disponible.
  - Akai informará que completó la acción parcialmente indicando cuál foco no respondió, manteniendo el flujo fluido.
- **RF-24 (Unwanted behavior):** SI el archivo `tuya_devices.json` no existe o no tiene dispositivos configurados:
  - Akai indicará amablemente en voz alta que la configuración de luces locales aún requiere el archivo de credenciales.
  - EL SISTEMA desplegará en `modulo_izquierdo` una tarjeta Glassmorphism limpia con los pasos rápidos para generar `tuya_devices.json`.

---

## 5. Requisitos No Funcionales (RNF)

- **RNF-1 (Zero-Bloatware y Cero Consumo de CPU en Reposo):**
  - El servidor MCP de iluminación no debe mantener bucles de sondeo activo (polling) pesados. En estado de reposo, el consumo de CPU de todo el subsistema MCP debe ser **~0.00%**.
  - La memoria RAM dedicada al subproceso MCP debe permanecer por debajo de **25 MB**.
  - Cero impacto o asignación de memoria VRAM en la GPU NVIDIA GeForce RTX 2060.
- **RNF-2 (Latencia LAN y Tiempo de Reacción Físico):**
  - El tiempo transcurrido desde que Track B despacha el comando por socket TCP local hasta que la bombilla física ejecuta el cambio no debe superar los **150 ms** en condiciones normales de red WiFi doméstica.
  - La latencia total percibida por el usuario para escuchar el acuse de recibo acústico (Track A) debe ser inferior a **800 ms**.
- **RNF-3 (Aislamiento Arquitectónico Estricto):**
  - Queda terminantemente prohibido instalar paquetes de Tuya o MCP en el `.venv` raíz de Akai. Todo artefacto de domótica reside en `src/akai_brain/.venv_mcp/`.
- **RNF-4 (Independencia de Nube Externa en Tiempo de Ejecución):**
  - El 100% de las operaciones de control de brillo, color, encendido, apagado y escenas debe ejecutarse de forma puramente local en la LAN mediante sockets TCP/UDP. Ningún comando de control en tiempo de ejecución debe viajar a través de internet ni consumir cuotas de APIs de Tuya Cloud.
- **RNF-5 (Tolerancia a Fallos Silenciosa y Sin Crashes):**
  - Fallos de socket, cortes de WiFi o anomalías en los Data Points deben manejarse con try/except defensivos. Bajo ninguna circunstancia una desconexión de bombilla debe congelar el hilo principal de PyWebView, tirar el proceso de Python o interrumpir la escucha del Wake Word.
- **RNF-6 (Sincronización Estética y Fidelidad de Marca):**
  - El preset "Modo Akai" debe utilizar con exactitud matemática el color carmesí oficial `#D60B0B` (HSV: 360°, 95%, 84%), asegurando armonía visual completa entre el visualizador 3D, el dock y el entorno físico del usuario.

---

## 6. Casos de Uso y Flujos de Interacción

### 6.1. Diagrama de Secuencia Mermaid de Doble Vía (Track A Acuse + Track B Socket LAN MCP)

```mermaid
sequenceDiagram
    autonumber
    actor Usuario
    participant UI as PyWebView (Dock / Visualizador 3D)
    participant Core as Backend Python (core.py)
    participant Ack as Track A (Groq Instant Ack + Edge-TTS)
    participant Brain as Track B (AntigravityDaemon agy.exe)
    participant MCP as Servidor MCP Tuya (.venv_mcp)
    participant LAN as Red LAN Local (Sockets TCP/UDP)
    participant Luces as Bombillas Tuya (Monitor / Cama)

    Usuario->>Core: "Oye Akai, pon la luz de la cama al 30% en blanco cálido"
    Core->>UI: setProcessing() -> Orbe en [Pensando...]
    
    par Doble Vía Asíncrona Concurrente
        Core->>Ack: Enviar transcripción para acuse rápido
        Ack-->>Core: Síntesis de voz: "Ajustando la luz de la cama al 30% en blanco cálido" (<800ms)
        Core->>UI: playAkaiVoice() [Acuse inmediato] + texto_orbe: "[Luz de Cama: 30% Cálido]"
    and
        Core->>Brain: Enviar prompt con contexto conversacional
        Brain->>Brain: Razonamiento e invocación de Tool MCP
        Brain->>MCP: JSON-RPC Call: set_light_state(device="cama", power=true, brightness=30, temp=0)
        MCP->>LAN: Paquete cifrado TCP AES-128 directo a IP:6668
        LAN->>Luces: Modulación física de hardware en ~80ms
        Luces-->>LAN: ACK de confirmación de estado
        LAN-->>MCP: Socket OK
        MCP-->>Brain: Tool Result: {success: true, state: "cama updated"}
        Brain-->>Core: Contrato 4 campos JSON {voz, texto_orbe, modulo_izquierdo, espera_respuesta: false}
    end

    Note over Core,UI: La luz cambia físicamente mientras Akai termina de pronunciar la frase de confirmación
    Core->>UI: Sincronización final y retorno fluido a STANDBY
```

---

### 6.2. Casos de Uso Paso a Paso

#### Caso de Uso 1: Control Granular Individual ("Apaga la luz del monitor")
1. **Invocación:** El usuario pronuncia: *"Oye Akai, apaga la luz del monitor"*.
2. **Detección y Acuse (Track A):** El motor Instant Ack de Groq identifica la intención en < 300 ms y genera la locución *"Apagando la luz del monitor"*, sintetizada en RAM con Vivienne.
3. **Despacho Local (Track B):** En paralelo, `agy.exe` recibe el comando, invoca la herramienta MCP `tuya_set_power(device="monitor", power=false)`.
4. **Ejecución LAN:** El servidor MCP en `.venv_mcp` abre el socket TCP a la IP local del monitor (`<MAC_MONITOR>`) y envía el DP 20 en `false`. La luz del monitor se apaga físicamente en ~90 ms.
5. **Cierre:** Al finalizar la locución del acuse, Akai retorna fluidamente a `STANDBY` en la bandeja del sistema.

#### Caso de Uso 2: Control Grupal Colectivo ("Pon todas las luces al 50%")
1. **Invocación:** El usuario pronuncia: *"Oye Akai, pon todas las luces al 50%"*.
2. **Track A:** Emite el acuse: *"Ajustando todas las luces al cincuenta por ciento"*.
3. **Track B:** `agy.exe` invoca la herramienta grupal `tuya_set_all(brightness=50)`.
4. **Ejecución LAN:** El servidor MCP envía paquetes paralelos a las IPs de monitor y cama. Ambas luces atenúan su brillo al unísono.
5. **Visualización:** El dock muestra en `texto_orbe`: `[Luces: 50%]`.

#### Caso de Uso 3: Activación de Escena Predefinida ("Modo cine" / "Modo Akai")
1. **Invocación:** El usuario pronuncia: *"Oye Akai, activa el modo Akai"*.
2. **Track A:** Emite el acuse acústico: *"Modo Akai activado, sincronizando el carmesí"*.
3. **Track B:** `agy.exe` consulta `lighting_scenes.json` para la clave `modo_akai`, obteniendo la configuración: monitor al 80% en `#D60B0B` y cama al 80% en `#D60B0B`.
4. **Ejecución LAN:** El servidor MCP despacha los comandos a ambas bombillas. El cuarto completo adquiere el brillo rojo carmesí de Akai en ~120 ms.
5. **UI PyWebView:** El visualizador 3D Three.js sincroniza su orbe de partículas con la misma vibración carmesí.

#### Caso de Uso 4: Creación Dinámica de Nueva Escena por Voz
1. **Invocación:** El usuario dice: *"Akai, guarda una escena llamada 'Lectura nocturna' con la luz de la cama al 20% en blanco cálido y el monitor apagado"*.
2. **Track A:** Emite acuse: *"Entendido, configurando y guardando la nueva escena"*.
3. **Track B:** `agy.exe` extrae los parámetros solicitados, construye la estructura de la escena e invoca la herramienta MCP `tuya_save_scene(scene_key="lectura_nocturna", ...)`.
4. **Persistencia:** La función actualiza atómicamente `src/akai_brain/lighting_scenes.json` sin reiniciar procesos.
5. **Respuesta Visual y Vocal:** Akai anuncia verbalmente: *"He guardado la escena 'Lectura nocturna'. Puedes activarla cuando gustes diciéndome 'activa lectura nocturna'"*. En `modulo_izquierdo`, renderiza una tarjeta Glassmorphism resumiendo los parámetros guardados.

#### Caso de Uso 5: Falla de Conectividad LAN o Dispositivo Desconectado
1. **Invocación:** El usuario pide encender la cama, pero la lámpara fue apagada manualmente desde el interruptor físico de pared.
2. **Track A:** Emite el acuse preventivo habitual: *"Encendiendo la luz de la cama"*.
3. **Track B:** El socket TCP intenta comunicarse con la IP de la cama durante un timeout defensivo de 1.5s sin recibir respuesta.
4. **Tolerancia a Fallos:** El servidor MCP captura el socket timeout y devuelve un estado descriptivo `{success: false, device: "cama", error: "Device unreachable / timeout"}`.
5. **Respuesta Asertiva:** Akai comunica con calma: *"Fabricio, no pude conectar con la luz de la cama; parece estar apagada desde la pared o sin corriente"*.
6. **Integridad:** Cero errores en pantalla, traza limpia registrada en `logs/akai.log`.

---

## 7. Casos Límite y Contingencias

1. **Cambio de Dirección IP Local (DHCP Lease Renewal):**  
   Si el router doméstico renueva las direcciones IP de las bombillas y la IP almacenada en `tuya_devices.json` queda desactualizada, el servidor MCP utilizará los beacons UDP de escucha en puertos 6666/6667 (`tinytuya.deviceScan()`) para descubrir automáticamente la nueva IP asociada a la MAC/device_id y actualizar en memoria la conexión sin interrumpir el servicio.
2. **Peticiones Sucesivas Rápidas (Race Conditions):**  
   Si el usuario pide *"enciende la cama"* y un segundo después *"apágala"*, el servidor MCP implementará una cola interna o cancelación de socket en vuelo por dispositivo para evitar colisiones en los Data Points.
3. **Corte Total de Conexión a Internet:**  
   Al operar con `tinytuya` de forma 100% local, las órdenes de encendido, apagado, brillo y color continuarán funcionando con normalidad incluso si el router pierde la conexión WAN exterior con el proveedor de internet.
4. **Múltiples Nombres o Variantes Lingüísticas:**  
   Si el usuario dice *"cabecera"* en lugar de *"cama"*, o *"pantalla"* en lugar de *"monitor"*, el prompt de `AGENTS.md` y la definición de las herramientas MCP mapearán de forma flexible los sinónimos al identificador correspondiente.
5. **Valores Numéricos Fuera de Escala:**  
   Si el usuario pide *"pon el brillo a 150%"* o *"a menos diez"*, el servidor clampeará defensivamente los valores al rango admitido [0%, 100%].

---

## 8. Fuera de Alcance

- **Control Remoto Fuera de la Casa (Cloud Relaying):** Akai está diseñada como un asistente de escritorio residente en la PC local; no se implementará ningún servicio de retransmisión web o proxy público para controlar las luces fuera de la red local WiFi.
- **Soporte de Dispositivos Zigbee o Matter sin Pasarela Tuya:** Esta especificación cubre exclusivamente bombillas y tiras Tuya WiFi locales (protocolo 3.1 a 3.5). Dispositivos Zigbee requerirían un coordinador USB adicional no contemplado en este hito.
- **Controles de Sliders o Paletas Gráficas en Pantalla:** Fieles a la constitución de Akai, la interfaz PyWebView es audio-reactiva e informativa; no se diseñarán deslizadores manuales ni selectores de color interactivos con el mouse.
- **Suscripciones de Pago o Tuya Cloud API en Runtime:** Queda terminantemente descartado el uso de endpoints de cobro o cuotas de Tuya Developer en tiempo de ejecución.

---

## 9. Matriz de Trazabilidad y Criterios de Aceptación

| ID Requisito | Historia de Usuario | Componente Principal | Criterio de Aceptación Verificable |
| :--- | :--- | :--- | :--- |
| **RF-1, RF-2, RF-3** | HU-6 | `src/akai_brain/.venv_mcp/` / `.agents/mcp_config.json` | El entorno virtual secundario `.venv_mcp` queda aislado y `agy.exe` detecta el servidor MCP de iluminación al iniciar sesión. |
| **RF-4** | HU-6 | Reglas Firewall Win32 | Puertos UDP 6666 y 6667 quedan habilitados para `python.exe` en `.venv_mcp`, permitiendo la recepción de beacons. |
| **RF-5, RF-6** | HU-1 | `tuya_local_mcp` | Órdenes individuales de encendido/apagado para "monitor" y "cama" se ejecutan físicamente en < 150 ms en la LAN. |
| **RF-7, RF-8, RF-9** | HU-1 | `tuya_local_mcp` | Ajustes individuales de brillo (0-100%), color (RGB/HSV) y temperatura de blanco se modulan correctamente en el hardware. |
| **RF-10, RF-11** | HU-2 | `tuya_local_mcp` | Comandos colectivos ("apaga todas las luces", "pon todas al 50%") despachan a ambos dispositivos al unísono en < 250 ms. |
| **RF-12, RF-13** | HU-3 | `src/akai_brain/lighting_scenes.json` | Presets predefinidos ("Modo normal", "Modo Akai", "Modo cálido", "Modo 2022") se aplican instantáneamente al pedirlos por voz. |
| **RF-14, RF-15** | HU-4 | `src/akai_brain/lighting_scenes.json` | El usuario puede crear verbalmente nuevas escenas, las cuales persisten atómicamente y son enumeradas en `modulo_izquierdo`. |
| **RF-16, RF-17, RF-18**| HU-5 | `src/backend/instant_ack.py` | Track A emite un acuse acústico de amortiguamiento en < 800 ms con voz Vivienne, mientras Track B despacha el socket. |
| **RF-19, RF-20, RF-21**| HU-6 | `.gitignore` / `tuya_devices.json` | Credenciales e IPs locales permanecen cifradas e ignoradas por git; guía clara de extracción con `tinytuya wizard`. |
| **RF-22, RF-23, RF-24**| HU-1..HU-4| Tolerancia a Fallos | Desconexiones de red o bombillas apagadas no provocan caídas ni popups; Akai informa con voz natural y registra en logs. |
| **RNF-1 a RNF-6** | HU-1..HU-6 | Arquitectura General | ~0.00% CPU en reposo, < 25 MB RAM para el MCP, cero llamadas a la nube en runtime y 100% de color carmesí `#D60B0B` en Modo Akai. |
