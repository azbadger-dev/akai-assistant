# Tareas de Implementación — Spec 015: Servidor MCP para Iluminación Local Tuya (Smart Lighting MCP) y Motor de Escenas Dinámicas

**Estado:** Completada / Lista para Auditoría QA  
**Área:** Ecosistema MCP / IoT Local / Domótica Hardware / Automatización de Entorno Físico  
**Fecha:** Octubre 2026  
**Arquitecto:** SDD Software Architect  

---

## Resumen de Fases

- [x] **Fase 1: Preparación del Entorno Aislado `.venv_mcp`, Reglas de Firewall y Seguridad Git**
- [x] **Fase 2: Driver Tuya Local v3.3 y Servidor MCP (`tuya_local_mcp`)**
- [x] **Fase 3: Motor Declarativo de Escenas y Persistencia Atómica (`lighting_scenes.json`)**
- [x] **Fase 4: Pipeline Acústico Instant Ack (Track A) y Secuenciador Concurrente**
- [x] **Fase 5: Integración Cognitiva (`AGENTS.md`) y Visualización UI en PyWebView**
- [x] **Fase 6: Wizard de Extracción de Credenciales, Template y Verificación E2E**

---

## Fase 1: Preparación del Entorno Aislado `.venv_mcp`, Reglas de Firewall y Seguridad Git

- [x] **T1.1: Actualizar `.gitignore` para blindar credenciales locales y el entorno secundario**
  - Añadir las siguientes reglas en el archivo `.gitignore` raíz:
    - `src/akai_brain/.venv_mcp/`
    - `src/akai_brain/tuya_devices.json`
    - `src/akai_brain/tuya_devices.json.bak`
    - `src/akai_brain/tinytuya.json`
    - `src/akai_brain/devices.json`
    - `tuya_devices.json`
  - Validar que `git status` no reporte rastros de archivos con credenciales ni entornos secundarios.

- [x] **T1.2: Crear el entorno virtual secundario dedicado `src/akai_brain/.venv_mcp/`**
  - Ejecutar la creación del venv usando el Python base del sistema:
    `python -m venv src/akai_brain/.venv_mcp`
  - Instalar las dependencias aisladas dentro de `.venv_mcp`:
    `./src/akai_brain/.venv_mcp/Scripts/pip install "tinytuya>=1.14.0" "mcp>=1.2.0" "pycryptodome"`
  - Verificar que el `.venv` raíz de Akai permanezca 100% inalterado (cero paquetes nuevos en `.venv`).

- [x] **T1.3: Crear script PowerShell de autorización de firewall para beacons UDP**
  - Crear `tools/setup_firewall_rules.ps1` para autorizar tráfico UDP entrante en puertos 6666 y 6667 hacia `src/akai_brain/.venv_mcp/Scripts/python.exe`.
  - Proveer instrucción de ejecución compatible con Git Bash:
    `powershell -ExecutionPolicy Bypass -File tools/setup_firewall_rules.ps1`
  - Validar que la regla se registre correctamente en Windows Defender Firewall sin errores de permisos.

- [x] **T1.4: Crear plantilla de credenciales `src/akai_brain/tuya_devices.template.json`**
  - Crear el archivo plantilla con la estructura JSON de ejemplo, nombres `"monitor"` y `"cama"`, IPs de ejemplo, MACs documentadas (`<MAC_MONITOR>` y `<MAC_CAMA>`) y comentarios explicativos.

---

## Fase 2: Driver Tuya Local v3.3 y Servidor MCP (`tuya_local_mcp`)

- [x] **T2.1: Crear paquete `tuya_local_mcp` y modelo de tipos (`types.py` / `__init__.py`)**
  - Crear el directorio `src/akai_brain/tuya_local_mcp/`.
  - Crear `__init__.py` y `types.py` con tipado estricto: `TuyaDeviceConfig`, `DeviceStatus`, `SceneAction`, `SceneConfig`.

- [x] **T2.2: Implementar el controlador de hardware y sockets TCP (`controller.py`)**
  - Implementar la clase `TuyaDeviceController`:
    - Carga y parseo seguro de `tuya_devices.json`.
    - Comunicación por socket TCP directo en puerto 6668 utilizando `tinytuya.OutletDevice` / `tinytuya.BulbDevice` con versión de protocolo `"3.3"`.
    - Conversión de color RGB a cadena hexadecimal Tuya `HHHHSSSSVVVV` (DP 24) y escalado de brillo a rango 10-1000 (DP 22).
    - Modulación de diodos blancos nativos: conmutación de DP 21 a `"white"` y control de temperatura de color (DP 23) de 0 (cálido) a 1000 (frío).
    - Despacho concurrente de órdenes a múltiples dispositivos utilizando `asyncio.to_thread` o `ThreadPoolExecutor` con timeout estricto de 1.5s por socket.
    - Captura defensiva de errores de red (`socket.timeout`, `ConnectionRefusedError`) para retorno limpio de errores sin lanzar excepciones no controladas.

- [x] **T2.3: Implementar listener de descubrimiento automático de IPs (`discovery.py`)**
  - Implementar `TuyaDiscoveryService`:
    - Escucha de paquetes broadcast/beacon UDP en puertos 6666 y 6667.
    - Detección de cambios de dirección IP asignada por DHCP a partir del `device_id` / MAC.
    - Actualización dinámica de la IP en la instancia de conexión en memoria sin interrumpir el funcionamiento ni requerir reinicio del proceso.

- [x] **T2.4: Implementar servidor FastMCP con registro de herramientas (`server.py`)**
  - Configurar instancia `FastMCP("tuya-local-lighting")`.
  - Registrar las 8 herramientas estándar bajo el protocolo MCP:
    1. `tuya_set_power(device: str, power: bool) -> dict`
    2. `tuya_set_brightness(device: str, brightness: int) -> dict`
    3. `tuya_set_color(device: str, color_hex: str = None, rgb: list[int] = None) -> dict`
    4. `tuya_set_white_temperature(device: str, temperature: int, brightness: int = None) -> dict`
    5. `tuya_apply_scene(scene_key: str) -> dict`
    6. `tuya_save_scene(scene_key: str, name: str, description: str, actions: dict) -> dict`
    7. `tuya_list_scenes() -> dict`
    8. `tuya_get_status(device: str = "all") -> dict`
  - Punto de entrada ejecutable al invocarse con `python -m tuya_local_mcp.server`.

- [x] **T2.5: Registrar el servidor MCP en `src/akai_brain/.agents/mcp_config.json`**
  - Crear o actualizar `.agents/mcp_config.json` dentro de `src/akai_brain/` con el comando `.venv_mcp/Scripts/python.exe` y variables de entorno correspondientes.
  - Verificar manualmente que `agy.exe` detecte el servidor MCP `tuya-local-lighting` sin arrojar errores de arranque.

---

## Fase 3: Motor Declarativo de Escenas y Persistencia Atómica (`lighting_scenes.json`)

- [x] **T3.1: Crear archivo declarativo inicial `src/akai_brain/lighting_scenes.json`**
  - Inicializar el JSON con las 4 escenas calibradas:
    - `modo_normal` (Default de encendido: Monitor `#FF0000`, Cama `#FF7878`).
    - `modo_akai` (Monitor `#D60B0B` / `#FF0000`, Cama `#D60B0B` / `#FF0000`).
    - `modo_calido` (Modo blanco nativo, Monitor 15% cálido, Cama 30% cálido).
    - `modo_2022` (Monitor azul puro `#0000FF`, Cama roja `#FF0000`).
  - Configurar `"default_scene": "modo_normal"`.

- [x] **T3.2: Implementar módulo de escenas (`scenes.py`)**
  - Implementar la clase `ScenesManager`:
    - Lectura resiliente de `lighting_scenes.json` con cache en memoria.
    - Función `apply_scene(scene_key: str, controller: TuyaDeviceController) -> dict` para despacho concurrente por socket.
    - Soporte para escena predeterminada de encendido (`modo_normal`).
    - Función `save_scene(scene_key: str, scene_data: dict) -> dict` con escritura atómica segura (escritura en temporal `.tmp` y renombrado atómico con `os.replace`).
    - Función `list_scenes() -> list[dict]` estructurada para consumo tanto por TTS como por el previsualizador de UI.

---

## Fase 4: Pipeline Acústico Instant Ack (Track A) y Secuenciador Concurrente

- [x] **T4.1: Integrar detección de órdenes de iluminación y prompt en `instant_ack.py`**
  - Añadir clasificador rápido o prompt especializado `LIGHTING_ACK_PROMPT` en `InstantAckSpeaker`.
  - Asegurar locuciones ultra concisas de 5 a 11 palabras (máximo 60 caracteres) con tono cálido y asertivo:
    - *"Apagando la luz del monitor."*
    - *"Encendiendo la iluminación de la cama."*
    - *"Ajustando el brillo de las luces al cincuenta por ciento."*
    - *"Activando modo normal y adecuando el ambiente."*
    - *"Modo Akai activado, sincronizando el carmesí."*
    - *"Cambiando la iluminación a blanco cálido."*
  - Garantizar tiempo de síntesis y retorno `< 800 ms`.

- [x] **T4.2: Calibrar concurrencia Track A / Track B en `core.py`**
  - Asegurar que la ejecución de la herramienta MCP por socket LAN en Track B (~80 ms) se complete mientras Track A aún está reproduciendo el acuse auditivo.
  - Validar que el secuenciador anti-colisión de `core.py` prevenga solapamiento de audios cuando Track B emita la confirmación vocal final.

---

## Fase 5: Integración Cognitiva (`AGENTS.md`) y Visualización UI en PyWebView

- [x] **T5.1: Actualizar directivas de `src/akai_brain/AGENTS.md`**
  - Incorporar la sección "Herramientas de Iluminación Local Tuya (Smart Lighting MCP)":
    - Explicar las tools disponibles y cuándo usarlas.
    - Mapeo semántico de dispositivos:
      - Monitor: `"monitor"`, `"luz del monitor"`, `"barra del monitor"`, `"pantalla"`, `"luz de la pantalla"`.
      - Cama: `"cama"`, `"luz de la cama"`, `"cabecera"`, `"cuarto"`, `"luz del cuarto"`.
      - Colectivo: `"luces"`, `"todas las luces"`, `"iluminación"`.
    - Mapeo de escenas: "modo normal" (predeterminado de encendido), "modo Akai", "modo cálido", "modo 2022".
    - Instrucciones para creación dinámica de escenas por voz: persistir vía `tuya_save_scene`.
    - Formato de respuesta en `modulo_izquierdo` para listado de escenas (tarjetas Glassmorphism `[1]`, `[2]`).
    - Manejo de fallos de red sin romper la ilusión del asistente.

- [x] **T5.2: Renderizado visual en `modulo_izquierdo` y orbe de estado**
  - Verificar que las consultas de escenas muestren tarjetas Glassmorphism legibles con nombres y colores.
  - Asegurar que el `texto_orbe` refleje estados limpios como `[Modo Normal Activo]`, `[Luz Monitor: OFF]`, `[Luces: 50%]`, respetando el límite de 60 caracteres.
  - En "Modo Akai", verificar que la UI sincronice el resplandor carmesí `#D60B0B`.

---

## Fase 6: Wizard de Extracción de Credenciales, Template y Verificación E2E

- [x] **T6.1: Crear script interactivo asistente `tools/extract_tuya_keys.py`**
  - Script en Python compatible con Git Bash (`./.venv/Scripts/python.exe tools/extract_tuya_keys.py`):
    - Comprueba si existe `.venv_mcp` y las librerías necesarias.
    - Permite al usuario ingresar API Key / Secret / UID de Tuya Cloud IoT Developer o lanzar `tinytuya wizard`.
    - Genera automáticamente `src/akai_brain/tuya_devices.json` con los `device_id`, `local_key` e IPs actuales para "monitor" (`<MAC_MONITOR>`) y "cama" (`<MAC_CAMA>`).
    - Ejecuta un test inmediato de conexión TCP a ambas IPs para confirmar que las llaves son válidas.

- [x] **T6.2: Verificación E2E de Consumo y Rendimiento (Zero-Bloatware)**
  - Verificar que el subproceso MCP en reposo consuma ~0.00% de CPU y < 25 MB de RAM.
  - Validar que no haya asignación de VRAM en la GPU NVIDIA RTX 2060.
  - Verificar latencia física < 150 ms en la red local WiFi.
