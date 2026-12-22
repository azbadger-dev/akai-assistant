<div align="center">

<img src="assets/akai-3-01.png" alt="Akai OS Assistant Logo" width="145" />

# A.K.A.I.
### *Azbadger's Kernel Automated Intelligence*

**Asistente de Sistema Operativo Híbrido, Ultraligero y Audio-Reactivo para Windows 11**

[![Release v1.0.0](assets/badges/release-v1.0.0.svg)](#instalación-y-primer-arranque-windows-11)
[![Windows 11](assets/badges/os-windows11.svg)](#instalación-y-primer-arranque-windows-11)
[![Python](assets/badges/python.svg)](https://www.python.org/)
[![PyWebView](assets/badges/pywebview.svg)](https://pywebview.flowrl.com/)
[![Three.js](assets/badges/threejs.svg)](https://threejs.org/)
[![OpenWakeWord](assets/badges/openwakeword.svg)](https://github.com/dscripka/openWakeWord)
[![FastMCP](assets/badges/fastmcp.svg)](https://modelcontextprotocol.io/)
[![Zero Bloatware](assets/badges/zero-bloatware.svg)](#filosofía-zero-bloatware-y-métricas-reales)

</div>

---

## Qué es A.K.A.I.

**Akai** es un asistente virtual a nivel de sistema operativo diseñado bajo una regla estricta: **tolerancia cero al bloatware**. Permanece oculto en la bandeja del sistema de Windows consumiendo **`~0.00%` de CPU en reposo** y **`0 MB` de VRAM**, despierta al instante con su *Wake Word* personalizado (*"Oye Akai"*), resuelve órdenes cotidianas localmente en **menos de 150 ms**, y emerge sobre el escritorio con una interfaz **Flat Matte Dark** y un orbe 3D audio-reactivo en **Three.js** sin depender de Electron, Tauri ni frameworks pesados.

> **Versión actual:** `v1.0.0` · Revisa el historial completo en [CHANGELOG.md](CHANGELOG.md).

---

## Filosofía Zero-Bloatware y Métricas Reales

| Métrica Operativa | Resultado Verificado |
| :--- | :--- |
| **CPU en Reposo (`STANDBY`)** | **`0.00%` CPU** · `0` FPS en WebGL |
| **VRAM Dedicada en GPU (RTX 2060)** | **`0 MB` VRAM** (cero LLMs locales en GPU) |
| **Fast-Path Router Local** | **`< 150 ms`** (apps ~30 ms, luces TCP ~30 ms, telemetría < 5 ms) |
| **Banco de Audios en RAM** | **`< 20 ms`** (24 locuciones `Catalina` en `< 1 MB` RAM: 15 acuses + 9 avisos de dictado) |
| **Auto-Bootstrap por Blueprints** | **`5.25 – 10.07 ms`** al arranque, con migración no destructiva |
| **Caché Dinámica de Modelos (`agy`)** | **`0.25 ms`** en caliente (TTL `24h`, `model_resolver.py`) |
| **Pruebas Unitarias (`unittest` stdlib)** | **`180 / 180` OK** (`0` dependencias externas) |
| **Ventanas de Consola Negras (CMD)** | **`0`** (`CREATE_NO_WINDOW = 0x08000000` en todos los subprocesos) |

---

## Arquitectura Híbrida

```mermaid
flowchart LR
    Mic["Micrófono + OpenWakeWord ('Oye Akai' .onnx)"] -->|"Detección < 2.5 ms"| Audio["AudioEngine (VAD + Dictado Encadenado + Locks)"]
    Audio -->|"Transcripción"| FPR{"Fast-Path Router Local (< 150 ms)"}

    FPR -->|"Apps, Pantalla DDC/CI, Luces TCP 5577, Rutinas, Telemetría"| LocalExec["Ejecución Determinista Local (0 Tokens LLM)"]
    FPR -->|"Consultas Analíticas / Multi-Paso"| DualTrack["Pipeline Dual-Track"]

    subgraph DualTrack ["Concurrencia Sin Bloqueo"]
        TrackA["Track A: 24 Audios Catalina en RAM (< 20 ms) / Groq Instant Ack"]
        TrackB["Track B: AntigravityDaemon (src/akai_brain/) + 5 Skills Win32 + FastMCP"]
    end

    LocalExec --> TTS["Edge-TTS (Catalina -> Dalia, xml:lang='es-ES')"]
    DualTrack --> TTS
    TTS --> UI["PyWebView Doble Ventana (Dock Flat Matte Dark + Orbe 3D + Consola)"]
```

---

## Capacidades Principales (v1.0.0)

### 1. Interfaz *Flat Matte Dark*, Orbe 3D & Consola *Smoked-Glass*
* **Doble Ventana Flotante Nativa:** Dock compacto anclado al monitor principal (`88%` neutro / `94%` en *Deep Focus*, acento rojo puro `#D60B0B` / `#E11D2E`) + Ventana Expandida desacoplada con **Consola de Diagnóstico *Smoked-Glass*** (logs en vivo, pestaña **`Tokens`** con monitor de cuota y *fail-safe* `429`, y gestor visual de **Rutinas**).
* **Orbe 3D Audio-Reactivo con Perfiles GPU:** icosaedro **Three.js** con perfiles **`auto` / `high` / `low`**, monitor de rendimiento (`< 35 FPS/3s`), modo ligero fiel y *dirty flags*. Reactivo exclusivamente a la voz de Akai mediante **Web Audio API**.
* **Mini-Widget Low-Poly (`88×88 px`):** contrae el dock a un orbe minimalista arrastrable con **Snap Magnético con Histéresis** en setups multi-monitor.
* **Escala Global de UI (`50%–175%`):** 6 niveles con `ZoomFactor` + geometría física Win32/`SetWindowRgn`, auto-ajuste a `rcWork` y opción *"Restablecer escala (100%)"* desde el Tray.
* **Panel de Configuración Modular (`⚙`) de 4 Páginas:**
  1. Control de volumen de voz independiente y **Replay instantáneo (`↺`)**.
  2. *Auto-pausa* multimedia/micrófono y presets de consumo (`Eficiente` / `Máximo` / `Personalizado`).
  3. Toggles de módulos *Fast-Path* y control de pantalla.
  4. Escala global de interfaz (`50%–175%`) y perfil de calidad GPU.
* **Motor Markdown GFM + LaTeX Offline:** renderizado local de tablas, callouts, ecuaciones con **`KaTeX 0.16.11` offline** y bloques de código con botón **Copiar** (`CF_UNICODETEXT`), sin peticiones externas.
* **System Tray Nativo Dark Mode Win32:** menú oscuro estilo Windows 11 (`uxtheme.dll` + DWM), despliegue silencioso, apertura directa de consola, clic izquierdo para despertar, instancia única por Mutex + Named Pipe y reinicio en modo despliegue sin escuchar (`--deploy`).

### 2. Audio, Voz y Conciencia del Entorno
* **Fast-Path Router Externalizado (`fast_path_config.json`):** ejecuta localmente en `< 150 ms` la apertura de apps, control de iluminación LAN, **brillo/apagado de pantalla** (`DDC/CI` + fallback `WMI` y apagado síncrono), rutinas dinámicas (`routine_executor.py`), clima (Open-Meteo), fecha/hora, telemetría CPU/RAM/GPU/SSDs y recuperación mecánica de comandos truncados.
* **Identidad Vocal con Caché en RAM:** voz oficial **`Catalina` (`es-CL-CatalinaNeural`, `xml:lang='es-ES'`)** con respaldo **`Dalia` (`es-MX-DaliaNeural`)** y **24 audios pre-cacheados en RAM** (`< 20 ms`: 15 acuses de espera + 9 avisos de dictado).
* **Dictado Continuo Encadenado:** captura multi-segmento sin límite rígido de 45s, con avisos auditivos y reactividad en el visualizador.
* **`Mic-In-Use Lock`:** detecta si Discord, juegos u otra app usan el micrófono (Core Audio `eCapture`) y pausa la escucha de *OpenWakeWord* automáticamente.
* **`Media Auto-Pause & Ducking`:** detecta reproducción activa vía GSMTC y aplica pausa o *ducking* (Core Audio `eRender`) con restauración gradual al terminar.

### 3. Cerebro Aislado, Modelos Dinámicos y Skills Nativas
* **Aislamiento Cognitivo (`src/akai_brain/`):** directivas en texto plano (`AGENTS.md`), puente de sesión FIFO (`last_session_context.json`) y **Memoria a Largo Plazo (`long_term_memory.json`)** con respaldo automático.
* **Resolución Dinámica de Modelos (`model_resolver.py`):** consulta el catálogo real disponible mediante **`agy models`** (caché `24h`, fallback seguro y etiquetas vivas en UI) con presets **`Eficiente`**, **`Máximo`** y **`Personalizado`** (`Custom`, con validación `Avanzado >= Base`).
* **Conmutación Cognitiva (*Deep Focus*):** escala en caliente al modelo avanzado configurado con `--continue` y estética láser carmesí opaca, revirtiendo automáticamente al concluir.
* **5 Skills Nativas con *Progressive Disclosure*:**
  * `akai-screen-view`: captura instantánea Win32/GDI multi-monitor o de ventana activa (*Per-Monitor DPI Awareness V2*).
  * `akai-os-control`: lanzamiento de apps indexadas, telemetría del sistema y brillo/apagado de pantalla (`DDC/CI` + `WMI`).
  * `akai-safe-recycle`: envío seguro a la Papelera de Reciclaje (`SHFileOperationW` + doble confirmación).
  * `akai-ltm-memory`: CRUD estructurado sobre la memoria a largo plazo.
  * `akai-fastpath-manager`: gestión guiada de frases, rutinas y módulos *Fast-Path*.
* **Domótica Local Cero-Nube (`magichome_mcp`):** servidor FastMCP en entorno aislado `.venv_mcp` para tiras RGB&W Magic Home/Zengge por TCP `5577` en `< 30 ms`.

### 4. Instalador Oficial, Onboarding & Portabilidad
* **Instalador Nativo (`Akai-Setup.exe`):** asistente Inno Setup 6 con runtimes embebidos (Python 3.11.9, Visual C++ x64 y WebView2), creación atómica de `.venv`/OpenWakeWord, vinculación opcional a la rama `main` y desinstalador dual (conservar datos personales o borrado completo).
* **Onboarding Visual en 2 Pasos:** asistente PyWebView independiente con instalación y login OAuth 1-click de `agy`, rollback seguro, verificación de cuota (`0 tokens`), presets de consumo y `fail_gracefully.py`.
* **Auto-Bootstrap por Blueprints (`blueprints/`):** en cualquier equipo limpio materializa en `< 11 ms` `config.json`, memorias, dispositivos y rutinas base, con migración no destructiva y recuperación `.corrupt.bak`.

---

## Instalación y Primer Arranque (Windows 11)

### Opción 1 (Recomendada): Instalador Oficial `Akai-Setup.exe`

1. Descarga **`Akai-Setup.exe`** desde la sección **Releases (`v1.0.0`)** de este repositorio.
2. Ejecuta el asistente:
   - Se instala por defecto en **`%LOCALAPPDATA%\Akai`** (sin exigir permisos de administrador).
   - Instala automáticamente los prerrequisitos faltantes (Visual C++ x64, WebView2, Python 3.11.9), crea `.venv` y descarga los modelos base de OpenWakeWord.
   - Opcionalmente vincula el repositorio remoto en la rama **`main`** para futuras actualizaciones.
3. Al finalizar, Akai lanza el **Onboarding visual en 2 pasos** para verificar `agy`, elegir tu preset de consumo (`Eficiente`, `Máximo` o `Personalizado`) y presentarse por voz.

### Opción 2 (Desarrolladores): Desde Código Fuente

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
   Completa `GROQ_API_KEY` en `.env` si deseas acuses instantáneos opcionales. El *Wake Word* por defecto usa `models/oye_akai.onnx`.

3. ***(Opcional)* Entorno aislado para iluminación local Magic Home MCP:**
   ```bash
   python -m venv src/akai_brain/.venv_mcp
   ./src/akai_brain/.venv_mcp/Scripts/python.exe -m pip install mcp flux_led
   ```
   Configura tus dispositivos locales en `src/akai_brain/lighting_devices.json` (generado automáticamente desde su blueprint en el primer arranque).

4. **Iniciar Akai:**
   ```bash
   ./.venv/Scripts/python.exe src/backend/core.py
   ```
   *Integración opcional con Menú Inicio e inicio silencioso con Windows:*
   ```bash
   ./.venv/Scripts/python.exe tools/setup_system_integration.py
   ```

---

## Verificación y Suite de Pruebas

El proyecto aplica pruebas con la librería estándar **`unittest`** (`0` dependencias adicionales) y auditorías automáticas de compilación, privacidad, higiene Git y modularidad:

```bash
./.venv/Scripts/python.exe tools/qa_baseline.py --all
```

---

## Estructura del Proyecto

```text
├── assets/                  # Iconografía oficial (.ico/.png), badges SVG y audios cacheados
├── blueprints/              # Plantillas JSON canónicas para Auto-Bootstrap limpio
├── docs/                    # Constitución del proyecto, roadmap e historial técnico
├── installer/               # Setup Wizard Inno Setup 6 (akai_setup.iss, build_installer.py)
├── models/                  # Modelo OpenWakeWord personalizado (oye_akai.onnx)
├── specs/ & hotfixes/       # Documentación Spec-Driven Development (SDD)
├── src/
│   ├── backend/             # Orquestador asyncio/PyWebView, Fast-Path, Modelos, Onboarding, UI Scale
│   ├── frontend/            # UI nativa Flat Matte Dark + Orbe 3D Three.js + KaTeX offline
│   └── akai_brain/          # Cerebro cognitivo aislado (AGENTS.md, 5 Skills, FastMCP)
├── tests/                   # Suite unittest (180 pruebas unitarias, 0 deps externas)
├── tools/                   # Integración Windows Shell, voces y QA Baseline
├── CHANGELOG.md             # Historial de versiones (SemVer / Keep a Changelog)
└── LICENSE                  # Derechos de autor y condiciones de uso personal
```

---

## Próximas Evoluciones (Roadmap)

- [ ] **Controles Avanzados del SO y Apps:** reloj/alarmas, calendario, control multimedia avanzado y **gestión de planes de energía de Windows** (`powercfg`, más a futuro).
- [ ] **Modo Conversacional Full-Duplex** (`Gemini Live`, streaming bidireccional y *barge-in* con AEC).
- [ ] **Puente Móvil** para interacción remota segura.
- [ ] **Framework Multi-Agente** y **AKAI Swarm & Station**.

---

## Licencia

Distribuido bajo licencia de **Todos los derechos reservados — Uso personal y no comercial**. Consulta [LICENSE](LICENSE) para más detalles.

<div align="center">

Copyright © 2026 **azbadger-dev** · Construido bajo arquitectura híbrida **Python + PyWebView + Three.js** · *Zero-Bloatware by Design*

</div>
