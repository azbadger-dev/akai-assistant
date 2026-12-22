# Changelog

Todos los cambios relevantes de **A.K.A.I. OS Assistant** (*Azbadger's Kernel Automated Intelligence*) se documentan en este archivo.

El formato sigue la convención [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y este proyecto utiliza [Versionado Semántico](https://semver.org/lang/es/).

## [1.0.0] - 2026-12-21

Primera versión oficial estable lista para instalación en Windows 11.

### Agregado

#### Instalador & Onboarding
- **Setup Wizard nativo Inno Setup 6 (`Akai-Setup.exe`):** instalación en `%LOCALAPPDATA%\Akai` sin exigir elevación UAC por defecto, icono propio (`assets/akai_setup.ico`), payload limpio auditado por `manifest.json` con SHA-256, metadatos PE completos, runtimes embebidos (Python 3.11.9, Visual C++ x64 y WebView2), creación atómica de `.venv`/OpenWakeWord, vinculación opcional con la rama `main` y desinstalador dual (conservando datos personales o borrado completo).
- **Onboarding visual independiente en 2 pasos:** asistente PyWebView con instalación y login OAuth 1-click de `agy`, rollback seguro ante reinstalación, banner de cuota con verificación de 0 tokens, toggle de inicio manual, selector de presets y `fail_gracefully.py`.
- **Auto-Bootstrap por Blueprints (`blueprints/`):** inicialización no destructiva en `< 11 ms` de configuración, memorias, escenas y dispositivos en cualquier equipo limpio, con recuperación `.corrupt.bak`.

#### Interfaz & Visualización
- **Rediseño *Flat Matte Dark*:** superficie mate oscura (`88%` neutro / `94%` en modo *Deep Focus*) con acento rojo puro (`#D60B0B` / `#E11D2E`), animaciones GPU sin parpadeo y *System Tray* oscuro nativo de Windows 11 (con despliegue silencioso, apertura de consola y clic izquierdo para despertar).
- **Orbe 3D Three.js audio-reactivo con perfiles GPU:** modos `auto` / `high` / `low` con `fpsMonitor` (`< 35 FPS/3s`), modo ligero fiel, *dirty flags*, y Mini-Widget `88×88 px` arrastrable con *Snap Magnético* multi-monitor.
- **Escala global de interfaz (`50%–175%`):** 6 niveles con `ZoomFactor` + geometría física Win32/`SetWindowRgn`, auto-ajuste a `rcWork` y opción de restablecimiento `100%` en el Tray.
- **Panel de Configuración modular (`⚙`) de 4 páginas:** volumen de voz y Replay (`↺`), auto-pausa/presets, controles Fast-Path/pantalla y escala global/calidad GPU.
- **Consola de Diagnóstico *Smoked-Glass*:** visor de logs en vivo, pestaña `Tokens` con monitor de cuota y *fail-safe* `429`, y gestor visual de rutinas dinámicas.
- **Motor Markdown GFM + LaTeX offline:** renderizado local con `KaTeX 0.16.11`, tablas GFM, callouts, bloques de código con botón **Copiar** (`CF_UNICODETEXT`) y cero peticiones externas.

#### Audio & Voz
- **Wake Word propio (`"Oye Akai"`):** modelo `OpenWakeWord` (`models/oye_akai.onnx`) con `~0.00%` de CPU en reposo y exclusión mutua en PortAudio.
- **Identidad vocal en español con caché en RAM:** voz oficial `Catalina` (`es-CL-CatalinaNeural`, `xml:lang='es-ES'`) con respaldo `Dalia` (`es-MX-DaliaNeural`) y **24 audios pre-cacheados en RAM** (`< 20 ms`: 15 acuses de espera + 9 avisos de dictado).
- **Control independiente de volumen de voz y Replay instantáneo (`↺`):** ajuste pre-fader sin alterar el volumen del sistema y reproducción inmediata de la última respuesta en RAM.
- **Dictado continuo encadenado:** captura multi-segmento sin límite rígido de 45s con avisos auditivos y reactividad del visualizador.
- **`Mic-In-Use Lock` y `Media Auto-Pause & Ducking`:** pausa automática de escucha si Discord/juegos usan el micrófono (Core Audio `eCapture`) y pausa/ducking de multimedia vía GSMTC + Core Audio `eRender` con restauración suave.

#### Cerebro Cognitivo & Modelos Dinámicos
- **Aislamiento cognitivo en `src/akai_brain/`:** directivas `AGENTS.md`, puente de sesión FIFO (`last_session_context.json`) y memoria a largo plazo (`long_term_memory.json`) con respaldo automático.
- **Resolución dinámica de modelos (`model_resolver.py`):** consulta del catálogo real mediante `agy models` (caché `24h`), presets **`Eficiente`**, **`Máximo`** y **`Personalizado`** (`Custom` con validación `Avanzado >= Base`), etiquetas vivas en UI y *Deep Focus* con `--continue`.
- **5 Skills nativas con *Progressive Disclosure*:** `akai-screen-view`, `akai-os-control`, `akai-safe-recycle`, `akai-ltm-memory` y `akai-fastpath-manager`.
- **Domótica local cero-nube (`magichome_mcp`):** servidor FastMCP aislado en `.venv_mcp` para tiras LED Magic Home/Zengge por TCP `5577` en `< 30 ms`.

#### Fast-Path, Control del SO & Calidad
- **Fast-Path Router local externalizado (`fast_path_config.json`):** respuestas `< 150 ms` para apps, iluminación LAN, clima, fecha/hora, telemetría, apagado seguro, recuperación mecánica de comandos truncados y motor de rutinas dinámicas (`routine_executor.py`).
- **Control nativo de pantalla:** brillo DDC/CI con fallback WMI (`display_control.py` + `fastpath_display.py`) y apagado síncrono de monitores.
- **Reinicio con despliegue en reposo (`--deploy`):** al reiniciar Akai, la ventana se despliega sin abrir el micrófono ni repetir el saludo inicial de primera configuración (`HF-031`).
- **Harness de verificación *Zero-Bloatware*:** `tools/qa_baseline.py --all` con presupuesto de gobernanza, *ratchet* de modularidad y suite de **180 pruebas unitarias** (`unittest` de librería estándar, `0` dependencias externas).
