# Akai OS Assistant - Agent Memory
<!-- harness_version: 2.0 -->

## Entorno de Ejecución Objetivo (AzDesktop)
*   **CPU:** AMD Ryzen 5 5500.
*   **GPU:** NVIDIA GeForce RTX 2060 (6GB VRAM).
*   **RAM:** 16GB (3600 MT/s).
*   **Displays:** Configuración de 3 monitores (Monitor principal 27" 2K 165Hz, secundario 24" FHD 100Hz, etc.).
*   **Política del Sistema:** Tolerancia cero al bloatware.
*   **Shell y Preferencias del Desarrollador:** Git Bash (MSYS2). Ver [ENVIRONMENT.md](ENVIRONMENT.md) para sintaxis POSIX, escape de flags Windows (`//F //IM`), control de Mutex y cortacircuitos anti-cuelgue.

## Decisiones Arquitectónicas Clave
*   **Procesamiento LLM:** Nube vía Antigravity (`agy.exe`: `LOW = gemini-4-hydrogen-high`, `HIGH = gemini-4-neon-high`) y Groq para acuses instantáneos. API Keys en `.env` (ignorado en Git; plantilla `.env.example`).
*   **Framework de Interfaz:** **PyWebView** (HTML/CSS/JS nativo, *Flat Matte Dark Surface Elevation* `~88%` neutro / `94%` Deep Focus con acento rojo puro `#D60B0B` / `#E11D2E`, Boxicons). Prohibido migrar a Electron/Tauri/PyQt.
*   **Búsqueda y Audio:** Búsqueda nativa PowerShell (Everything purgado en Spec 016), **OpenWakeWord** (`models/oye_akai.onnx`) y **Edge-TTS** (`Catalina -> Dalia`, `xml:lang='es-ES'`).
*   **Persistencia y Blueprints:** Estado dinámico desacoplado de Git (`config.json`, `.env`, `long_term_memory.json`, `last_session_context.json`, `lighting_devices.json`, `lighting_scenes.json`, `fast_path_config.json`, `assets/cached_fastpath/`) e inicializado por `blueprints/` + `src/backend/bootstrap.py` (`< 11 ms`).
*   **Flujo SDD en 3 Niveles:** `/hotfix` (`<= 2` archivos), `/sdd-lite` (`3–6` archivos / 1 subsistema, 2 subagentes: Dev `pro` + QA `flash`), `/sdd-team` (`> 6` archivos / multi-subsistema, 5 subagentes con *Model Tiering*).
*   **Memoria en 2 Niveles (`MEMORY.md` + `docs/history.md`):** Este archivo conserva solo contexto recurrente, estado activo y resúmenes de 1 línea (`<= 10 KB`). El detalle técnico completo de specs/hotfixes pasados vive en [docs/history.md](docs/history.md) (*On-Demand Only*).

## Reglas de Comportamiento, UI y Gobernanza
*   **Resource Monitor Lock & Memoria Espacial:** Suspender escucha/UI ante juegos exigentes; el visualizador sin inputs de texto recuerda su monitor y geometría en `config.json`.
*   **Testing Zero-Bloatware y Guardrails:** Ejecutar `tools/qa_baseline.py --all` (incluye presupuesto de gobernanza `MEMORY.md <= 10 KB` y `AGENTS.md <= 20 KB`), pruebas unitarias estándar con `unittest` (`0` deps externas) para lógica pura + pruebas reales en PyWebView sin mocks ciegos ni `pytest`. Todo `plan.md` exige contrato E/S, modos de fallo/fallbacks y pruebas reproducibles. Hooks deterministas activos en `.agents/hooks.json`.
*   **Prohibición de Supresión Autónoma y Commits Anticipados:** Prohibido retirar/degradar características ante fallos sin consultar al desarrollador, y prohibido crear `git commit` sin autorización explícita tras validación manual.
*   **Gobernanza de Lectura Selectiva:** Leer siempre `AGENTS.md`, `MEMORY.md`, `ENVIRONMENT.md` y `docs/constitution.md`. Prohibido auto-leer `docs/roadmap.md`, `docs/history.md`, `specs/` cerradas, `hotfixes/`, `USER.md` o `.git-archive-log.md` salvo petición explícita del usuario o lectura acotada por rango autorizada.

## Estado Actual del Proyecto
*   **Fase:** Desarrollo activo en rama pública `develop` (`azbadger-dev/akai-assistant`); rama `main` pública en modo "Próximamente" (solo `README.md`) hasta primera release estable.
*   **Punto Actual:** **Spec 033 (`Control Nativo de Brillo y Apagado de Pantallas` — Sección 21 Pantallas)** completada y certificada **`7/7 PASA`** (`display_control.py` DDC/CI `dxva2.dll` + WMI + `power-off` síncrono 64-bit, `87/87 unittest`, `0` warns nuevos, `core.py`/`tray_manager.py`/`requirements.txt` intactos). Historial previo archivado en `.git-archive-log.md`.
*   **Qué estamos haciendo:** Avanzamos **secuencialmente spec por spec** en `docs/roadmap.md` con `tray_manager.py` intacto.
*   **Cola de Próximas Specs (orden de ejecución):**
    1. **Secciones 13 y 14 (Siguiente bloque prioritario — Portabilidad/Comercial):** Onboarding Portable + Presets de Consumo + *Fail Gracefully* (`13`), y Framework Multi-Agente con Selector de Motor (`14`).
    2. **Alto impacto y largo plazo (`15`, `16`, `20.4`, `21`):** Voz Full-Duplex (`15`), `AKAI Swarm & Station` (`16`), Conexión Móvil (`20.4`) y resto de Apps/SO (`21`: Wi-Fi/BT, Reloj, Calendario, Spotify).
*   **Estrategia de Cuota:** Abrir un **chat nuevo por cada spec**, usar `/sdd-lite` en specs de 3–6 archivos, `Model: "flash"` en `sdd-spec-writer`/`sdd-reviewer`/`sdd-qa`, y `/compact` en sesiones largas.

## Índice Resumido de Hitos (Detalle técnico en `docs/history.md` — On-Demand Only)
*   **Spec 033 (`7/7 PASA`):** `display_control.py` DDC/CI + fallback WMI + `power-off` síncrono 64-bit (`SendMessageTimeoutW`/`PostMessageW`), éxito parcial multi-monitor, `SKILL.md`/`AGENTS.md` y `tests/test_display_control.py` (`11/11` OK; `87/87 unittest`).
*   **Spec 032 (`19/19 PASA`):** Deshardcodeo total + `fastpath_config.py` (`0.17 ms` `mtime`, `device_phrases`, salud/toggles de rutinas), `routine_executor.py` (`{app,file,url,scene,wait}`, `0` `shell=True`), `fastpath_audio_cache.py` (LRU `50`/`10 MB`), `akai-fastpath-manager`, Pág. 3 + Consola `Rutinas` y `71/71 unittest`.
*   **Spec 031 (`6/6 PASA`):** `unittest` stdlib (`48/48 OK` en `~258–381 ms`, `0` deps): `intent_filters.py` + `test_intent_and_tts.py`, `test_fast_path_router.py`, `test_bootstrap.py`, `test_quota_monitor.py`, `test_markdown_parser.py` y `qa_baseline.py --check-unit`/`--all` (`-B`, fail-closed).
*   **Spec 030 (`16/16 PASA`):** Parser puro `markdown_parser.py` + `tests/test_markdown_parser.py` (`15/15` `0.002s`), `KaTeX 0.16.11` offline (`.woff2`), `markdown_enhancer.js`/`markdown_rich.css` (*Flat Matte Dark* + Rojo Puro + Deep Focus), tablas GFM, callouts/SVG inline, código con **Copiar** (`CF_UNICODETEXT`), checklists efímeros, fade dinámico Dock y `src/akai_brain/AGENTS.md`.
*   **Spec 029 (`21/21 PASA`):** *Flat Matte Dark* (`88%` neutro / `94%` Deep Focus + riel `2px` + `NEON`), Orbe rojo puro, `#status-module` `102 px` centrado (3 líneas), enlaces carmesí, `SetWindowRgn` lienzo constante `514×580` cero-parpadeo + coreografía 2 tiempos GPU (`~320–380 ms`).
*   **Spec 028 (`8/8 PASA`):** `Media Auto-Pause & Ducking` híbrido GSMTC (`pythonnet`, `~52 ms`) + Core Audio `eRender` Ducking `15%` (`ctypes`, `~22 ms`, fade-in `300 ms`), árbol PID protegido, ciclo doble (`LISTENING/ack`->libera `THINKING`->`SPEAKING/Replay/Startup`), y barra unificada `#auto-pause-control` (`[⏸] Auto-pausa [🎤][🔊]`) en Pág. 2.
*   **Spec 027 (`9/9 PASA`):** `Mic-In-Use Lock` Core Audio `eCapture` (`ctypes`, `~5.1 ms`, `0` deps), pausa/reapertura serializada `OpenWakeWord` (`0.0%` CPU), Tray intacto y `#settings-module` paginado (`210×212 px`, `#right-column` `531 px`, máx. 3 filas/pág.).
*   **Spec 026 (`12/12 PASA`):** Dictado continuo encadenado sin límite de 45s (`>= 44.5s` vs silencio 4s), `24/24` avisos Catalina RAM (`< 0.01 ms`), `_dictation_prompt_done_event`, `1` reintento STT/Timeout y `max_dictation_segments=15`.
*   **Spec 025 (`15/15 PASA`):** `#btn-voice-replay` (`26 px`) con ranura única RAM (`lastSpokenAudioB64`, `< 20 ms`), solo locuciones sustantivas, toggle Detener, auto-unmute desde `0%`, orbe 3D sin alterar texto/panel y bloqueo Wake Word.
*   **Specs 020–024:** Higiene Git + `blueprints/`/`bootstrap.py` + primera ejecución (`020`), Panel Modular `⚙` hacia arriba (`021`), Consola en Vivo *Smoked-Glass* (`022`), pestaña `Tokens` (`agy -p "/usage"`) + Fail-Safe `429` (`023`) y Volumen de Voz pre-fader con muestra RAM (`024`).
*   **Specs 014–019:** Razonamiento extendido `--continue` + `.dock-deep-focus` (`014`), MCP local Magic Home TCP 5577 (`015`), purga Everything + PowerShell nativo (`016`), skill `akai-screen-view` (`017`), Fast-Path Router `< 150 ms` + acuses RAM (`018`), modelos `Hydrogen High`/`Neon High` + recuperación comandos truncados (`019`).
*   **Specs 001–013:** MVP búsqueda/núcleo/UI Glassmorphism/LTM (`001–006`), doble ventana PyWebView + orbe 3D (`008`), Dual-Track Groq + Deep Brain (`009`), Wake Word `"Oye Akai"` (`010`), aislamiento `src/akai_brain/` (`011`), transparencia real + Mini-Widget `88×88` (`012`) y consolidación v1.0.0 Mutex/Pipe/Tray (`013`).
*   **Hotfixes `HF-001`–`HF-025`:** Tray Dark Mode y despertar directo en clic izquierdo (`HF-001`/`022`), arranque sin delays, Instant Ack, Wake Word `"Oye Akai"`, cascada vocal `Catalina -> Dalia` (`HF-005`/`014`/`017`), filtro Standby, snap multi-monitor, VAD (`HF-008`/`011`), logo `akai-3-01.png`, purga pipes en cancelación (`HF-010`), patrones Deep Focus, `xml:lang='es-ES'` (`HF-013`), supresión de razonamiento espurio en `LOW` (`HF-018`), blindaje DWM/WebView2 + malla Mini `detail=6` (`HF-019`), `--shadow-matte` (`HF-020`), conexión reactiva en `dictation_pause` (`HF-021`), alineación cerebro/skills (`HF-023`), aislamiento `$...$` por celda GFM (`HF-024`) y fix de scrollbars espurias en KaTeX inline (`HF-025`).
