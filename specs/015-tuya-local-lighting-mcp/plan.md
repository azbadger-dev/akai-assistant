# Plan de Arquitectura Técnica — Spec 015: Servidor MCP para Iluminación Local Tuya (Smart Lighting MCP) y Motor de Escenas Dinámicas

**Estado:** Aprobado para Implementación  
**Área:** Ecosistema MCP / IoT Local / Domótica Hardware / Automatización de Entorno Físico  
**Fecha:** Octubre 2026  
**Autor:** SDD Software Architect  

---

## 1. Visión General y Objetivos Técnicos

La **Spec 015** extiende la soberanía operativa de **Akai OS Assistant** desde el espacio de software virtual (sistema operativo, archivos, ventanas) hacia el **entorno físico del usuario** (espacio de trabajo con setup de 3 monitores).

### Principios Arquitectónicos Clave
1. **Zero-Cloud en Runtime (100% LAN Local):** La emisión de comandos a los dispositivos de iluminación se realiza directamente vía paquetes criptográficos TCP/UDP en la subred doméstica (`192.168.x.0/24`) utilizando la biblioteca `tinytuya`. Cero llamadas a APIs en la nube de Tuya, cero latencias de internet exterior (>1.5s eliminadas a ~80ms) y cero consumo de cuotas de desarrollador.
2. **Aislamiento Hermético de Dependencias (`.venv_mcp`):** Ninguna librería de domótica o transporte MCP contamina el entorno virtual principal de Akai (`.venv` raíz). Se crea un entorno virtual secundario dedicado en `src/akai_brain/.venv_mcp/`.
3. **Estándar Abierto Model Context Protocol (MCP):** El subproceso cognitivo de Akai (`agy.exe` corriendo en `src/akai_brain/`) descubre y orquesta las herramientas de iluminación a través del archivo estándar de configuración `.agents/mcp_config.json` sobre el transporte JSON-RPC `stdio`.
4. **Doble Vía Asíncrona Concurrente:**
   - **Track A (Instant Ack):** Respuesta acústica de amortiguamiento en `< 800 ms` generada en Groq y sintetizada en RAM con la voz oficial `fr-FR-VivienneMultilingualNeural`.
   - **Track B (MCP Execution):** Invocación de herramientas en `agy.exe` y despacho por socket TCP en `~50-150 ms`, logrando que la luz física cambie antes o simultáneamente con la finalización de la locución auditiva.
5. **Zero-Bloatware:** Consumo de CPU de **~0.00%** en reposo, consumo de RAM inferior a **25 MB** para el servidor MCP, y **0 MB** de asignación en la GPU NVIDIA RTX 2060.

---

## 2. Mapa de Componentes y Flujo de Datos

```mermaid
flowchart TB
    subgraph Frontend ["PyWebView Frontend (HTML / CSS Glassmorphism / JS)"]
        UI_Dock["Dock Compacto (dock.html)"]
        UI_Three["Visualizador 3D Three.js"]
        UI_Left["Panel Izquierdo (modulo_izquierdo)"]
    end

    subgraph Backend_Core ["Backend Central de Akai (Python 3.11 - .venv Raíz)"]
        CorePy["core.py (Orquestador Asíncrono)"]
        InstantAck["instant_ack.py (Track A - Groq & Vivienne TTS)"]
        AudioEng["audio_engine.py (Micrófono & Wake Word)"]
        DaemonManager["antigravity_daemon.py (Gestor de Subproceso agy.exe)"]
    end

    subgraph Cognitive_Brain ["Entorno Cognitivo Aislado (src/akai_brain/)"]
        AgyProcess["Antigravity CLI (agy.exe)"]
        AgentsMD["AGENTS.md (Directivas del Asistente & Mapeo Semántico)"]
        MCPConfig[".agents/mcp_config.json"]
        ScenesJSON["lighting_scenes.json (Motor Declarativo de Escenas)"]
        DevicesJSON["tuya_devices.json (Credenciales Criptográficas Locales)"]
    end

    subgraph MCP_Server ["Servidor MCP Iluminación Local (src/akai_brain/.venv_mcp/)"]
        PythonMCP[".venv_mcp/Scripts/python.exe"]
        ServerModule["tuya_local_mcp.server (FastMCP / stdio JSON-RPC)"]
        Controller["tuya_local_mcp.controller (Driver tinytuya & TCP Sockets)"]
        ScenesEngine["tuya_local_mcp.scenes (Gestor de Presets & CRUD)"]
        Discovery["tuya_local_mcp.discovery (Beacons UDP 6666/6667)"]
    end

    subgraph Physical_LAN ["Red Doméstica LAN (WiFi 192.168.x.0/24)"]
        LightMonitor["Barra del Monitor (192.168.x.2 - MAC <MAC_MONITOR>)"]
        LightBed["Luz de la Cama (192.168.x.6 - MAC <MAC_CAMA>)"]
    end

    %% Relaciones
    AudioEng -->|Orden de Voz Transcrita| CorePy
    CorePy -->|Track A: Transcripción| InstantAck
    InstantAck -->|Acuse de Voz en RAM Base64 < 800ms| CorePy
    CorePy -->|playAkaiVoice| UI_Dock

    CorePy -->|Track B: Prompt| DaemonManager
    DaemonManager -->|JSON-RPC stdin| AgyProcess
    AgyProcess -->|Lee Configuración| MCPConfig
    AgyProcess -->|Spawns via stdio| PythonMCP
    PythonMCP --> ServerModule
    ServerModule --> Controller
    ServerModule --> ScenesEngine
    ScenesEngine --> ScenesJSON
    Controller --> DevicesJSON
    Controller -->|TCP Port 6668 AES-128 Directo| LightMonitor
    Controller -->|TCP Port 6668 AES-128 Directo| LightBed
    Discovery -.->|UDP Beacons 6666/6667| LightMonitor
    Discovery -.->|UDP Beacons 6666/6667| LightBed

    ServerModule -->|Resultado Tool JSON| AgyProcess
    AgyProcess -->|Contrato 4 Campos JSON| DaemonManager
    DaemonManager --> CorePy
    CorePy -->|updateLeftModule / cards| UI_Left
    CorePy -->|Sincronización Carmesí #D60B0B| UI_Three
```

---

## 3. Especificación Técnica de Componentes

### 3.1. Entorno Virtual Secundario Dedicado (`src/akai_brain/.venv_mcp/`)
Para cumplir estrictamente con **RF-1** y la regla innegociable **Zero-Bloatware / No Dependency Hell**, el servidor MCP opera en un entorno virtual aislado:
- **Ruta física:** `src/akai_brain/.venv_mcp/`
- **Intérprete ejecutable:** `src/akai_brain/.venv_mcp/Scripts/python.exe`
- **Dependencias específicas instaladas en `.venv_mcp`:**
  - `tinytuya>=1.14.0` (comunicación criptográfica TCP/UDP directa con bombillas).
  - `mcp>=1.2.0` (librería estándar oficial Model Context Protocol de Anthropic/Linux Foundation con soporte FastMCP).
  - `pycryptodome` (primitivas criptográficas AES-128 CBC/GCM para payloads Tuya).
- **Prohibición:** Queda terminantemente vetado instalar `tinytuya` o `mcp` en el `.venv` raíz del proyecto.

### 3.2. Configuración del Servidor MCP (`src/akai_brain/.agents/mcp_config.json`)
Antigravity CLI (`agy.exe`) se ejecuta con `cwd = src/akai_brain/`. Al inicializarse, lee `.agents/mcp_config.json` para descubrir los servidores MCP registrados.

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

### 3.3. Estructura del Módulo `tuya_local_mcp`
El paquete se ubica en `src/akai_brain/tuya_local_mcp/`, quedando disponible de inmediato para el intérprete `.venv_mcp/Scripts/python.exe` al invocarse como `-m tuya_local_mcp.server` desde `cwd = src/akai_brain/`.

```
src/akai_brain/tuya_local_mcp/
├── __init__.py                # Exportaciones y versión del módulo
├── server.py                  # Instanciación de FastMCP y registro de Tools
├── controller.py              # Gestión de sockets tinytuya, threading y DPs
├── scenes.py                  # Carga, validación y persistencia atómica de escenas
├── discovery.py               # Receptor de beacons UDP 6666/6667 para auto-IP
└── types.py                   # Modelos de datos tipados (TypedDict / dataclasses)
```

---

## 4. Herramientas MCP Expuestas (Tool Registry)

El servidor registra las siguientes herramientas bajo la especificación JSON-RPC de MCP:

| Nombre de la Herramienta | Parámetros | Descripción Funcional |
| :--- | :--- | :--- |
| `tuya_set_power` | `device: str` (`"monitor"`, `"cama"`, `"all"`), `power: bool` | Conmuta encendido/apagado en el hardware. |
| `tuya_set_brightness` | `device: str`, `brightness: int` (0-100) | Ajusta el brillo escalando al rango Tuya (10-1000). Modula DP 22 o HSV-Val según modo. |
| `tuya_set_color` | `device: str`, `color_hex: str` (opcional), `rgb: list[int]` (opcional) | Conmuta a modo `colour` y transmite coordenadas HSV al DP 24. |
| `tuya_set_white_temperature` | `device: str`, `temperature: int` (0-1000: cálido=0, neutro=500, frío=1000), `brightness: int` (opcional 0-100) | Activa los diodos de blanco cálido/frío nativos conmutando a modo `white` (DP 21). |
| `tuya_apply_scene` | `scene_key: str` (`"modo_normal"`, `"modo_akai"`, `"modo_calido"`, `"modo_2022"`, etc.) | Aplica un preset ambiental despachando en paralelo a los dispositivos registrados. |
| `tuya_save_scene` | `scene_key: str`, `name: str`, `description: str`, `actions: dict` | Persiste atómicamente una nueva escena en `lighting_scenes.json`. |
| `tuya_list_scenes` | Ninguno | Retorna el listado completo de escenas disponibles con sus metadatos para UI y TTS. |
| `tuya_get_status` | `device: str` (opcional, `"all"`, `"monitor"`, `"cama"`) | Consulta el estado reportado por socket de los dispositivos. |

---

## 5. Mapeo de Hardware y Protocolo de Data Points (DPs) Tuya

Ambos dispositivos (Monitor y Cama) operan bajo el protocolo Tuya v3.3 con la siguiente asignación de DPs:

```mermaid
classDiagram
    class TuyaLightDevice {
        +String name
        +String ip
        +String device_id
        +String local_key
        +String protocol_version ("3.3")
        +String mac
        +set_status(dps: dict) bool
        +status() dict
    }

    class DataPoints {
        +DP_20_SWITCH: bool (true/false)
        +DP_21_MODE: str ("white" | "colour" | "scene" | "music")
        +DP_22_BRIGHTNESS: int (10..1000)
        +DP_23_TEMPERATURE: int (0..1000: 0=Cálido, 1000=Frío)
        +DP_24_COLOUR_DATA: hex_string (HHHHSSSSVVVV)
    }

    TuyaLightDevice --> DataPoints : Envía comandos cifrados AES-128
```

### Conversión de Color HSV para DP 24
Tuya v3.3 codifica el color en una cadena hexadecimal de 12 o 14 caracteres: `HHHHSSSSVVVV` donde:
- `HHHH`: Matiz (Hue) en hexadecimal (0 a 360 grados, escalado a `0000` - `0168`).
- `SSSS`: Saturación en hexadecimal (0 a 1000, escalado a `0000` - `03E8`).
- `VVVV`: Valor / Brillo en hexadecimal (0 a 1000, escalado a `0000` - `03E8`).

El controlador `tuya_local_mcp.controller` implementa la función matemática pura:
```python
def rgb_to_tuya_hex(r: int, g: int, b: int) -> str:
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    hue_int = int(round(h * 360.0))
    sat_int = int(round(s * 1000.0))
    val_int = int(round(v * 1000.0))
    return f"{hue_int:04x}{sat_int:04x}{val_int:04x}"
```

---

## 6. Inventario de Escenas Calibradas (`lighting_scenes.json`)

El archivo declarativo `src/akai_brain/lighting_scenes.json` se inicializa con los presets calibrados para el setup de Fabricio:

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
      "description": "Ambiente inmersivo con ambas luces en rojo distintivo de Akai (#D60B0B)",
      "actions": {
        "monitor": { "power": true, "mode": "colour", "brightness": 100, "rgb": [214, 11, 11], "color_hex": "#D60B0B" },
        "cama": { "power": true, "mode": "colour", "brightness": 100, "rgb": [214, 11, 11], "color_hex": "#D60B0B" }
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

---

## 7. Pipeline Acústico Instant Ack (Track A) y Secuenciador

### 7.1. Detección Temprana en `instant_ack.py`
Para órdenes de iluminación física, la latencia es crítica. Un retraso perceptivo rompe la ilusión de inmediatez.
- `InstantAckSpeaker` incorpora un discriminador rápido de intención de domótica (`detect_lighting_intent(texto)`) y un prompt especializado `LIGHTING_ACK_PROMPT`.
- Si el comando coincide con patrones estándar (ej. *"enciende las luces"*, *"apaga el monitor"*, *"activa modo normal"*, *"pon la cama en cálido"*), el sistema evalúa la frase en Groq con un presupuesto de 30 tokens, generando locuciones de confirmación natural en `< 400 ms`.
- Directiva acústica: 5 a 11 palabras (máximo 60 caracteres). Ejemplos:
  - *"Activando modo normal y adecuando el ambiente."*
  - *"Apagando la luz del monitor."*
  - *"Encendiendo la iluminación de la cama."*
  - *"Modo Akai activado, sincronizando el carmesí."*
  - *"Cambiando la iluminación a blanco cálido."*

### 7.2. Secuenciación Asíncrona en `core.py`
```
Tiempo (ms)   Track A (Instant Ack)                 Track B (Brain & MCP)
0 ms          Inicia análisis en Groq               Inicia send_instruction a agy.exe
280 ms        Groq genera: "Activando modo normal"   agy.exe invoca tuya_apply_scene("modo_normal")
350 ms        Edge-TTS sintetiza Vivienne en RAM    FastMCP abre socket TCP AES-128
420 ms        UI reproduce voz: "Activando..."      TCP ACK recibido: ¡LUCES CAMBIAN FÍSICAMENTE!
850 ms        Voz de acuse concluye                 Deep Brain entrega contrato JSON final
860 ms        UI retorna a STANDBY con orbe fluido
```
El usuario ve el cambio en la habitación física **mientras la frase de confirmación aún está sonando en sus altavoces**, generando sensación de tiempo de respuesta instantáneo o "cero latencia".

---

## 8. Seguridad de Credenciales y Protocolo Git

### 8.1. Archivo `tuya_devices.json`
Contiene direcciones IP locales y claves criptográficas simétricas `local_key` (AES-128).
- **Ruta:** `src/akai_brain/tuya_devices.json`
- **Exclusión obligatoria en `.gitignore`:**
  - `src/akai_brain/tuya_devices.json`
  - `src/akai_brain/tuya_devices.json.bak`
  - `src/akai_brain/.venv_mcp/`
  - `src/akai_brain/tinytuya.json`
  - `src/akai_brain/devices.json`
- **Plantilla para el repositorio:** Se versionará `src/akai_brain/tuya_devices.template.json` con identificadores y claves dummy.

### 8.2. Script Asistente de Extracción (`tools/extract_tuya_keys.py`)
Script interactivo que guía al desarrollador en Git Bash para:
1. Instalar `tinytuya` en `.venv_mcp`.
2. Ejecutar de forma segura el wizard de vinculación con la cuenta Tuya Cloud IoT Developer (`<tu-correo-tuya@ejemplo.com>`).
3. Extraer automáticamente las `local_key`, `device_id` e IPs de los dispositivos vinculados ("Monitor" y "cama").
4. Generar limpiamente el archivo `src/akai_brain/tuya_devices.json`.
5. Probar conectividad local inmediata enviando un paquete de ping/status.

---

## 9. Regla de Firewall de Windows (Win32 Script)

Para permitir el descubrimiento dinámico mediante beacons UDP en puertos 6666 y 6667 hacia el ejecutable aislado:
- Se provee el script `tools/setup_firewall_rules.ps1` con la directiva:
  ```powershell
  $mcpPython = Join-Path (Get-Location) "src\akai_brain\.venv_mcp\Scripts\python.exe"
  New-NetFirewallRule -DisplayName "Akai Tuya MCP UDP Discovery" `
                      -Direction Inbound `
                      -Program $mcpPython `
                      -Protocol UDP `
                      -LocalPort 6666,6667 `
                      -Action Allow
  ```
- Y su invocación adaptada a Git Bash:
  ```bash
  powershell -ExecutionPolicy Bypass -File tools/setup_firewall_rules.ps1
  ```

---

## 10. Tolerancia a Fallos y Manejo Defensivo de Sockets

1. **Timeout Defensivo de Socket (1.5s):**  
   Si una bombilla está desconectada de la pared, `tinytuya` arrojará un `socket.timeout`. El controlador captura la excepción y retorna `{ "success": false, "device": "cama", "error": "timeout" }`.
2. **Degradación Elegante:**  
   Akai detecta el fallo parcial y responde con voz serena: *"Fabricio, no pude conectar con la luz de la cama; parece estar apagada desde el interruptor manual"*, sin popups ni caídas del sistema.
3. **Idempotencia y Cancelación:**  
   Peticiones sucesivas rápidas utilizan locks de socket por dispositivo para evitar estados corruptos en los buffers TCP.
4. **Auto-Descubrimiento de IP:**  
   Si una IP cambia por DHCP, el módulo `discovery.py` actualiza la tabla en memoria a partir de los beacons UDP sin exigir intervención del usuario.

---

## 11. Estructura de Archivos a Crear y Modificar

| Acción | Archivo | Propósito |
| :--- | :--- | :--- |
| **Crear** | `src/akai_brain/tuya_local_mcp/__init__.py` | Declaración de paquete Python. |
| **Crear** | `src/akai_brain/tuya_local_mcp/types.py` | Definiciones de tipos (`DeviceConfig`, `SceneConfig`, etc.). |
| **Crear** | `src/akai_brain/tuya_local_mcp/controller.py` | Driver de control Tuya v3.3, sockets TCP concurrentes y DPs. |
| **Crear** | `src/akai_brain/tuya_local_mcp/scenes.py` | Motor de escenas dinámicas y persistencia JSON. |
| **Crear** | `src/akai_brain/tuya_local_mcp/discovery.py` | Listener UDP de beacons 6666/6667 para auto-IP. |
| **Crear** | `src/akai_brain/tuya_local_mcp/server.py` | Servidor FastMCP JSON-RPC stdio con registro de tools. |
| **Crear** | `src/akai_brain/.agents/mcp_config.json` | Registro del servidor MCP para Antigravity (`agy.exe`). |
| **Crear** | `src/akai_brain/lighting_scenes.json` | Configuración inicial de presets calibrados. |
| **Crear** | `src/akai_brain/tuya_devices.template.json` | Plantilla pública sin secretos de configuración de dispositivos. |
| **Crear** | `tools/setup_firewall_rules.ps1` | Script para autorizar puertos UDP 6666/6667 en Windows Firewall. |
| **Crear** | `tools/extract_tuya_keys.py` | Wizard CLI de configuración inicial y extracción de `local_key`. |
| **Modificar** | `.gitignore` | Proteger `tuya_devices.json`, `*.bak`, `.venv_mcp/`, etc. |
| **Modificar** | `src/akai_brain/AGENTS.md` | Directivas operativas para el uso inteligente de las herramientas MCP. |
| **Modificar** | `src/backend/instant_ack.py` | Soporte de detección y acuses acústicos ultra reactivos de iluminación. |
| **Modificar** | `src/backend/core.py` | Mapeo visual y manejo de eventos de domótica hacia PyWebView. |
