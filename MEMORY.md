# Akai OS Assistant - Agent Memory

## Entorno de Ejecución Objetivo (AzDesktop)
*   **CPU:** AMD Ryzen 5 5500.
*   **GPU:** NVIDIA GeForce RTX 2060 (6GB VRAM).
*   **RAM:** 16GB (3600 MT/s).
*   **Displays:** Configuración de 3 monitores (Monitor principal 27" 2K 165Hz, secundario 24" FHD 100Hz, etc.).
*   **Política del Sistema:** Tolerancia cero al bloatware.
*   **Shell y Preferencias del Desarrollador:** Git Bash (MSYS2). Ver [ENVIRONMENT.md](ENVIRONMENT.md) para sintaxis POSIX, escape de flags Windows (`//F //IM`), control de Mutex y cortacircuitos anti-cuelgue.

## Decisiones Arquitectónicas Clave
*   **Procesamiento LLM:** Nube vía Antigravity (`agy.exe`: `LOW = gemini-4-hydrogen-high`, `HIGH = gemini-4-neon-high`) y Groq para acuses instantáneos. API Keys en `.env` (ignorado en Git; plantilla `.env.example`).
*   **Framework de Interfaz:** **PyWebView** (HTML/CSS/JS nativo, Glassmorphism con acento `#D60B0B`, Boxicons). Prohibido migrar a Electron/Tauri/PyQt.
*   **Búsqueda y Audio:** Búsqueda nativa PowerShell (Everything purgado en Spec 016), **OpenWakeWord** (`models/oye_akai.onnx`) y **Edge-TTS** (`Catalina -> Dalia`, `xml:lang='es-ES'`).
*   **Persistencia y Blueprints:** Estado dinámico desacoplado de Git (`config.json`, `.env`, `long_term_memory.json`, `last_session_context.json`, `lighting_devices.json`, `lighting_scenes.json`) e inicializado por `blueprints/` + `src/backend/bootstrap.py` (`< 11 ms`).
*   **Flujo SDD en 3 Niveles:** `/hotfix` (`<= 2` archivos), `/sdd-lite` (`3–6` archivos / 1 subsistema, 2 subagentes: Dev `pro` + QA `flash`), `/sdd-team` (`> 6` archivos / multi-subsistema, 5 subagentes con *Model Tiering*).
*   **Memoria en 2 Niveles (`MEMORY.md` + `docs/history.md`):** Este archivo conserva solo contexto recurrente, estado activo y resúmenes de 1 línea (`<= 10 KB`). El detalle técnico completo de specs/hotfixes pasados vive en [docs/history.md](docs/history.md) (*On-Demand Only*).

## Reglas de Comportamiento, UI y Gobernanza
*   **Resource Monitor Lock & Memoria Espacial:** Suspender escucha/UI ante juegos exigentes; el visualizador sin inputs de texto recuerda su monitor y geometría en `config.json`.
*   **Testing Zero-Bloatware:** Ejecutar `tools/qa_baseline.py --all` + pruebas reales en PyWebView sin mocks ciegos en frontend y sin `pytest`/`unittest`.
*   **Prohibición de Supresión Autónoma y Commits Anticipados:** Prohibido retirar/degradar características ante fallos sin consultar al desarrollador, y prohibido crear `git commit` sin autorización explícita tras validación manual.
*   **Gobernanza de Lectura Selectiva:** Leer siempre `AGENTS.md`, `MEMORY.md`, `ENVIRONMENT.md` y `docs/constitution.md`. Prohibido auto-leer `docs/roadmap.md`, `docs/history.md`, `specs/` cerradas, `hotfixes/`, `USER.md` o `.git-archive-log.md` salvo petición explícita del usuario o lectura acotada por rango autorizada.

## Estado Actual del Proyecto
*   **Fase:** Desarrollo activo en rama pública `develop` (`azbadger-dev/akai-assistant`); rama `main` pública en modo "Próximamente" (solo `README.md`) hasta primera release estable.
*   **Punto Actual:** **Spec 026** completada y certificada `12/12 PASA` (`0` procesos zombi, `0.0 MB` VRAM, `tray_manager.py` intacto). Historial previo de 55 commits archivado localmente en `../A.K.A.I.-archive-private` e índice en `.git-archive-log.md`; repositorio público inicializado con rama `develop` limpia desde cero.
*   **Qué estamos haciendo:** Avanzamos **secuencialmente spec por spec** en orden ascendente de menor a mayor complejidad/impacto según `docs/roadmap.md`, manteniendo `tray_manager.py` 100% intacto.
*   **Cola de Próximas Specs (orden de ejecución):**
    1. **Sección 10 (`Spec 027` — Siguiente paso inmediato, usar `/sdd-team` + `frontend-design` en sesión dedicada):** Revisión Estética Integral de toda la UI + Motor de Renderizado Enriquecido de Markdown Dinámico (Tablas GFM, Callouts, Código, Tarjetas) & LaTeX Offline (`KaTeX` local) + Micro-Animaciones GPU + Visual QA autónomo.
    2. **Secciones 16.2 y 16.3:** `Mic-In-Use Lock` y `Media Auto-Pause & Ducking`.
    3. **Secciones 11 y 12:** Gemini Live Full-Duplex (Barge-in + AEC) y `AKAI Swarm & Station`.
    4. **Largo plazo (`13.5`, `16.4`, `17`–`20`):** Portabilidad de cerebro, Conexión Móvil, Plugins/Function Calling, OS API, Apps de Terceros y Context-Aware Visual.
*   **Estrategia de Cuota:** Abrir un **chat nuevo por cada spec**, usar `/sdd-lite` en specs de 3–6 archivos, `Model: "flash"` en `sdd-spec-writer`/`sdd-reviewer`/`sdd-qa`, y `/compact` en sesiones largas.

## Índice Resumido de Hitos (Detalle técnico en `docs/history.md` — On-Demand Only)
*   **Spec 026 (`12/12 PASA`):** Dictado continuo encadenado sin límite de 45s (`_compute_audio_duration` >= 44.5s vs silencio 4s), `24/24` avisos Catalina RAM (`< 0.01 ms`, Track A sin pisar Replay), sincronización `_dictation_prompt_done_event`, `1` reintento STT/consolidación en Timeout y `max_dictation_segments=15` (`0` = ilimitado).
*   **Spec 025 (`15/15 PASA`):** Botón `#btn-voice-replay` (`26 px`) con ranura única en RAM (`lastSpokenAudioB64`) solo para locuciones sustantivas (`final`/`startup`/`onboarding`), reproducción `< 20 ms` (`1.0 ms`), toggle Detener, auto-unmute desde `0%`, orbe 3D sin alterar texto/panel, bloqueo Wake Word y sin auto-mic al terminar.
*   **Spec 024 (`15/15 PASA`):** Control independiente de volumen de voz en `#settings-module` (fila única `26 px`, `210×196 px` intactos), `masterVoiceGainNode` pre-fader (`v²` + `setTargetAtTime` `15 ms`, ducking `120 ms` intacto), Mute/Unmute, muestra RAM al soltar (`0` tokens) y persistencia en `config.json` con suelo `20%` al reiniciar tras `0%`.
*   **Spec 023 (`17/17 PASA`):** Visor `Tokens` (`Todos`/`Avisos`/`Tokens`, `agy -p "/usage"` con `0` tokens, anillos SVG 5h/1s en Blanco/`#FF7A8A`/`#D60B0B`, timer JS 1s detenido en reposo, alternancia `Copiar`/`↻ Actualizar`) + Fail-Safe `429` (`quota_blocked_until` `< 150 ms`, hora/día local exactos, Fast-Path 100% operativo).
*   **Spec 022 (`21/21 PASA`):** Consola en Vivo *Smoked-Glass* reutilizando `expanded_window` (`0` ventanas extra), captura RAM `<= 400` líneas (`stdout/stderr=None` seguro), batch 50 ms, filtro `Todos`/`Avisos`, copia `CF_UNICODETEXT`, reinicio 2 clics, conmutador `Consola`/`Contenido`, `Escape` local y `tray_manager.py` intacto.
*   **Spec 021 (`21/21 PASA`):** Panel de configuración modular `⚙` (`#settings-module` `210×196 px`) expandiendo hacia arriba (`0 px` delta inferior, clamping multi-DPI), estado/perfil vivo, accesos `Logs`/`Config`, 3 ranuras `Próximamente`, cierre en Mini/Standby, prioridad `Escape` y `tray_manager.py` intacto.
*   **Spec 020 (`25/25 PASA`):** Higiene Git (`.gitignore`, `.env.example`, `git rm --cached`), `blueprints/` + `bootstrap.py` (`< 11 ms`), desacoplamiento de identidad (`user_profile.py` + Open-Meteo) y bienvenida de primera ejecución (`--wake`/`--startup`/`--standby`).
*   **Spec 019 (`26/26 PASA`):** `HF-015` (modelos `gemini-4-hydrogen-high` / `gemini-4-neon-high`, watchdog `8.0s`) + `HF-016` (recuperación local `< 150 ms` de comandos truncados).
*   **Spec 018:** Fast-Path Router local (`< 150 ms`), 15 acuses RAM (`< 20 ms`) + *audio ducking*, candado Wake Word y saludo local de inicio.
*   **Spec 017:** Skill `akai-screen-view` (Win32/GDI multi-monitor) y directivas de tarjetas Glassmorphism en `AGENTS.md`.
*   **Spec 016:** Purga total de Everything Daemon y búsqueda nativa asíncrona con PowerShell + Golden Commands Playbook.
*   **Spec 015:** Servidor MCP local Magic Home/FluxLED (TCP 5577, `.venv_mcp`, escenas protegidas y pipeline dual).
*   **Spec 014 (`32/32 PASA`):** Razonamiento extendido con conmutación en caliente (`--continue`), sesgo a base y estética `.dock-deep-focus`.
*   **Spec 013 (`29/29 PASA`):** Consolidación v1.0.0 (Mutex Win32, Named Pipe, System Tray, supresión barra de tareas, botón `✕` standby y apertura de enlaces).
*   **Spec 012:** Transparencia real WebGL/Three.js, voz Vivienne oficial y Mini-Visualizador Low-Poly (`88×88 px`).
*   **Spec 011 (`37/37 PASA`):** Aislamiento cognitivo en `src/akai_brain/` (marcador `.git`), sesión FIFO, LTM unificada y 4 skills nativas.
*   **Spec 010 (`22/22 PASA`):** Wake Word custom `"Oye Akai"` (`models/oye_akai.onnx`) + `tools/personalizar_voz.py`.
*   **Spec 009 (`24/24 PASA`):** Pipeline Dual-Track (Groq + Deep Brain), secuenciador anti-colisión y persistencia en Standby.
*   **Spec 008:** Doble ventana PyWebView (Dock + Expanded), orbe 3D Three.js, transparencia Windows 11 y parser Markdown.
*   **Specs 001–006:** Búsqueda difusa MVP, núcleo conversacional, UI Glassmorphism, TTS/Barge-in, LTM categorizada y tarjetas numeradas.
*   **Hotfixes `HF-001`–`HF-014`:** Tray Dark Mode (`HF-001`), arranque sin delays (`HF-002`), Instant Ack (`HF-003`), Wake Word `"Oye Akai"` (`HF-004`), cascada vocal sin Seraphina (`HF-005`, `HF-014`), filtro Standby (`HF-006`), snap multi-monitor (`HF-007`), VAD 1 palabra (`HF-008`), iconografía `akai-3-01.png` (`HF-009`), purga de pipes en cancelación (`HF-010`), pausa VAD 4s (`HF-011`), patrones Deep Focus (`HF-012`) y detección `xml:lang='es-ES'` (`HF-013`).
*   **Hotfix `HF-017`:** Resiliencia TTS (`edge-tts 7.4.2` + `3` reintentos `0.2s/0.4s` en `instant_ack.py` y `core.py`), biblioteca ampliada a 28 voces oficiales GA y promoción definitiva de `Catalina -> Dalia` (`15/15` acuses RAM regenerados `276.2 KB`; `5/5` + `2/2` en vivo sin caídas).
*   **Hotfix `HF-018`:** Eliminación de oferta espuria de razonamiento avanzado en modo base (`LOW`) mediante encabezado explícito por turno, prohibición en `src/akai_brain/AGENTS.md` y saneamiento `_strip_spurious_reasoning_offer()` en `antigravity_daemon.py` (`tools/qa_baseline.py --all --strict-tray` = `PASS`).
