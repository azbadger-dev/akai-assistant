<div align="center">

<img src="assets/akai-3-01.png" alt="Akai OS Assistant Logo" width="145" />

# A.K.A.I.
### *Azbadger's Kernel Automated Intelligence*

**Asistente de Sistema Operativo Híbrido, Ultraligero y Audio-Reactivo para Windows 11**

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PyWebView](https://img.shields.io/badge/UI-PyWebView%20%2B%20WebView2-0078D4?style=for-the-badge&logo=windows11&logoColor=white)](https://pywebview.flowrl.com/)
[![Three.js](https://img.shields.io/badge/3D%20Orb-Three.js-000000?style=for-the-badge&logo=threedotjs&logoColor=white)](https://threejs.org/)
[![OpenWakeWord](https://img.shields.io/badge/Wake%20Word-OpenWakeWord%20ONNX-D60B0B?style=for-the-badge)](https://github.com/dscripka/openWakeWord)
[![FastMCP](https://img.shields.io/badge/Dom%C3%B3tica-FastMCP%20Local%20TCP-141418?style=for-the-badge)](https://modelcontextprotocol.io/)
[![Zero Bloatware](https://img.shields.io/badge/Idle%20CPU-0.00%25%20%7C%200%20MB%20VRAM-D60B0B?style=for-the-badge)](#filosof%C3%ADa-zero-bloatware-y-m%C3%A9tricas-reales)

</div>

---

## Qué es A.K.A.I.

**Akai** es un asistente virtual a nivel de sistema operativo diseñado bajo una regla estricta: **tolerancia cero al bloatware**. Vive oculto en la bandeja del sistema de Windows consumiendo **~0.00% de CPU en reposo** y **0 MB de VRAM**, despierta al instante con su Wake Word personalizada (*"Oye Akai"*), ejecuta órdenes cotidianas localmente en **menos de 150 ms**, y emerge sobre el escritorio con una interfaz flotante **Smoked-Glass** y un orbe 3D audio-reactivo en **Three.js** sin depender de Electron, Tauri ni frameworks pesados.

---

## Filosofía Zero-Bloatware y Métricas Reales

| Métrica Operativa | Resultado Verificado |
| :--- | :--- |
| **CPU en Reposo (`STANDBY`)** | **`0.00%` CPU** · `0` FPS en WebGL |
| **VRAM Dedicada en GPU (RTX 2060)** | **`0 MB` VRAM** (cero LLMs locales en GPU) |
| **Fast-Path Router Local** | **`< 150 ms`** (apps en ~30 ms, luces TCP en ~30 ms, telemetría en < 5 ms) |
| **Banco de Acuses en RAM** | **`< 20 ms`** (15 locuciones Vivienne en `< 1 MB` RAM + *audio ducking* de 120 ms) |
| **Auto-Bootstrap por Blueprints** | **`5.25 – 10.07 ms`** al arranque, con migración no destructiva |
| **Caché de Perfil Dinámico (LTM)** | **`~0.06 ms`** en caliente validado por `(st_mtime_ns, st_size)` |
| **Ventanas de Consola Negras (CMD)** | **`0`** (`CREATE_NO_WINDOW = 0x08000000` en todos los subprocesos) |

---

## Arquitectura Híbrida

```mermaid
flowchart LR
    Mic["Micrófono + OpenWakeWord ('Oye Akai' .onnx)"] -->|"Detección < 2.5 ms"| Audio["AudioEngine (VAD + Candado Mutex)"]
    Audio -->|"Transcripción"| FPR{"Fast-Path Router Local (< 150 ms)"}

    FPR -->|"Apps, Luces TCP 5577, Clima, Telemetría, Truncados"| LocalExec["Ejecución Determinista Local (0 Tokens LLM)"]
    FPR -->|"Consultas Analíticas / Multi-Paso"| DualTrack["Pipeline Dual-Track"]

    subgraph DualTrack ["Concurrencia Sin Bloqueo"]
        TrackA["Track A: 15 Acuses Vivienne en RAM (< 20 ms) / Groq Instant Ack"]
        TrackB["Track B: AntigravityDaemon (src/akai_brain/) + Skills Win32 + FastMCP"]
    end

    LocalExec --> TTS["Edge-TTS (Vivienne -> Catalina -> Dalia)"]
    DualTrack --> TTS
    TTS --> UI["PyWebView Doble Ventana (Dock Smoked-Glass + Orbe 3D Three.js + Expanded)"]
```

---

## Logros y Capacidades Clave

### 1. Interfaz Modular *Smoked-Glass* & Orbe 3D Audio-Reactivo
* **Doble Ventana Flotante Nativa:** Dock compacto anclado sobre el reloj de Windows (expansible a `514×339 px` con tarjetas Glassmorphism `[1]`, `[2]`, `[3]`) + Ventana Expandida desacoplada con memoria espacial multi-monitor.
* **Visualizador 3D en Three.js:** Icosaedro con deformación Simplex procedural y `UnrealBloomPass` transparente sobre vidrio ahumado (`#D60B0B` carmesí / obsidiana `#0a0a0c`), reactivo exclusivamente a la voz de Akai mediante **Web Audio API**.
* **Mini-Widget Low-Poly (`88×88 px`):** Contrae el dock a un orbe minimalista arrastrable a 120 Hz con **Snap Magnético con Histéresis** en las esquinas de setups multi-monitor.
* **System Tray Nativo Dark Mode Win32:** Menú contextual oscuro estilo Windows 11 (`uxtheme.dll` + DWM), instancia única por Mutex + Named Pipe (`< 30 ms`) y supresión total de la barra de tareas (`ITaskbarList::DeleteTab`).

### 2. Velocidad Extrema: Fast-Path Local y Pipeline Acústico Dual
* **Fast-Path Router (`< 150 ms`):** Resuelve localmente sin tocar la nube la apertura de apps, control directo de iluminación LAN, fecha/hora, clima dinámico (Open-Meteo), telemetría CPU/RAM/GPU/SSDs y apagado seguro con doble confirmación verbal.
* **Recuperación Mecánica de Comandos Truncados:** Si el audio se corta (*"abre..."*, *"pon el modo..."*, *"enciende..."*), Akai pregunta y resuelve en el siguiente turno en `< 150 ms` sin gastar inferencia LLM.
* **Banco de Acuses en RAM + Audio Ducking:** 15 acuses pre-sintetizados de espera en `< 20 ms` con fundido cruzado suave de `120 ms` al llegar la respuesta final.
* **Identidad Vocal Multilingüe:** Voz oficial `fr-FR-VivienneMultilingualNeural` con detección automática de idioma (`xml:lang='es-ES'` / `'en-US'`), cascada de resiliencia de 3 niveles y *Wake Word* propio (`models/oye_akai.onnx`) inmune a subpalabras.

### 3. Cerebro Aislado, Razonamiento Extendido y Skills Nativas
* **Aislamiento Cognitivo (`src/akai_brain/`):** Directivas en texto plano (`AGENTS.md`), puente de sesión en frío FIFO (`last_session_context.json`) y **Memoria a Largo Plazo (`long_term_memory.json`)** con respaldo automático.
* **Conmutación Cognitiva (*Deep Focus*):** Escala en caliente entre perfil base ágil (`gemini-4-hydrogen-high`) y razonamiento profundo (`gemini-4-neon-high` con `--continue` y estética láser carmesí opaca), revirtiendo automáticamente al concluir.
* **Skills Nativas con *Progressive Disclosure*:**
  * `akai-screen-view`: Captura instantánea Win32/GDI multi-monitor o de ventana activa con *Per-Monitor DPI Awareness V2*.
  * `akai-os-control`: Lanzamiento de apps indexadas en Windows + telemetría del sistema en ~146 ms.
  * `akai-safe-recycle`: Envío seguro a la Papelera de Reciclaje (`SHFileOperationW` + doble confirmación).
  * `akai-ltm-memory`: CRUD estructurado sobre la memoria a largo plazo.
* **Domótica Local Cero-Nube (`magichome_mcp`):** Servidor FastMCP en entorno aislado `.venv_mcp` controlando tiras RGB&W Magic Home/Zengge por TCP `5577` en `< 30 ms` con escenas calibradas protegidas.

### 4. Portabilidad *Out-of-the-Box* (Auto-Bootstrap & Desacoplamiento)
* **Sistema de Blueprints (`blueprints/`):** Al clonar en cualquier equipo nuevo, `src/backend/bootstrap.py` materializa automáticamente en `< 11 ms` `config.json`, memorias, dispositivos y escenas base, aplica migración no destructiva ante nuevas claves y recupera archivos corruptos (`.corrupt.bak`).
* **Identidad 100% Desacoplada:** Cero nombres, coordenadas, IPs o claves hardcodeadas; todo se resuelve dinámicamente desde la LTM y `lighting_devices.json`.
* **Bienvenida en Primera Ejecución:** Detecta entornos vírgenes o *Factory Reset* y se presenta proactivamente por voz y tarjeta visual antes de abrir el micrófono para conocer al nuevo usuario.

---

## Instalación y Primer Arranque (Windows 11)

> Recomendado ejecutar desde **Git Bash** (MSYS2).

1. **Clonar el repositorio y crear el entorno virtual:**
   ```bash
   git clone https://github.com/azbadger-dev/akai-assistant.git
   cd akai-assistant
   python -m venv .venv
   ./.venv/Scripts/python.exe -m pip install -r requirements.txt
   ```

2. **Configurar variables de entorno:**
   ```bash
   cp .env.example .env
   ```
   Completa en `.env` tu `GROQ_API_KEY` (acuses instantáneos opcionales). El modelo de Wake Word por defecto apunta a `models/oye_akai.onnx`.

3. ***(Opcional)* Entorno aislado para iluminación local Magic Home MCP:**
   ```bash
   python -m venv src/akai_brain/.venv_mcp
   ./src/akai_brain/.venv_mcp/Scripts/python.exe -m pip install mcp flux_led
   ```
   Añade tus dispositivos locales en `src/akai_brain/lighting_devices.json` (generado automáticamente desde su blueprint en el primer arranque).

4. **Iniciar Akai:**
   ```bash
   ./.venv/Scripts/python.exe src/backend/core.py
   ```
   En el primer arranque, el sistema ejecutará el Auto-Bootstrap en `< 11 ms`, desplegará su tarjeta de bienvenida, se presentará por voz y abrirá el micrófono para conocerte.

   *Integración opcional con Menú Inicio e inicio silencioso con Windows:*
   ```bash
   ./.venv/Scripts/python.exe tools/setup_system_integration.py
   ```

---

## Estructura del Proyecto

```text
├── blueprints/              # Plantillas JSON canónicas para Auto-Bootstrap limpio
├── docs/                    # Constitución del proyecto, roadmap e historial técnico
├── specs/ & hotfixes/       # Documentación Spec-Driven Development (SDD)
├── models/                  # Modelo OpenWakeWord personalizado (oye_akai.onnx)
├── assets/                  # Iconografía oficial (.ico/.png) y acuses pre-cacheables
├── src/
│   ├── backend/             # Orquestador asyncio/PyWebView, Fast-Path, Bootstrap, Audio
│   ├── frontend/            # UI nativa HTML/CSS Smoked-Glass + Orbe 3D Three.js
│   └── akai_brain/          # Cerebro cognitivo aislado (AGENTS.md, Skills, FastMCP)
└── tools/                   # Integración Windows Shell, entreno de voz, QA Baseline
```

---

## Próximas Evoluciones (Roadmap)

- [ ] **Panel de Configuración Modular (`⚙`)** desplegable sobre el visualizador (`#settings-module`).
- [ ] **Control Independiente de Volumen de Voz** (`masterVoiceGainNode` pre-fader) y **Replay Instantáneo** (`↺`) del último audio en RAM.
- [ ] **Tablas Markdown GFM & LaTeX Offline (`KaTeX`)** sin peticiones externas.
- [ ] **Auditoría Visual Integral & Micro-Animaciones Orgánicas GPU**.
- [ ] **Integraciones OS Avanzadas** (`Mic-In-Use Lock` para Discord/juegos y `Media Auto-Pause & Ducking`).
- [ ] **Modo Conversacional Full-Duplex** (Streaming bidireccional + Barge-in con AEC) y **AKAI Swarm & Station**.

---

<div align="center">

Construido bajo arquitectura híbrida **Python + PyWebView + Three.js** · *Zero-Bloatware by Design*

</div>
