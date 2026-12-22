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
*   **Procesamiento LLM:** Nube vía Antigravity (`agy.exe`, catálogo dinámico `model_resolver.py` + presets `efficient`/`maximum`/`custom`) y Groq para acuses instantáneos. API Keys en `.env` (ignorado en Git; plantilla `.env.example`).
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
*   **Punto Actual:** **Spec 040 (`13/13 PASS`, `180/180 unittest`)** completada (`model_resolver.py` + preset `Custom`).
*   **Qué estamos haciendo:** Validación manual de Spec 040 y `Akai-Setup.exe` (`HF-030`); siguiente hito **Sección `19`** (Wi-Fi / Bluetooth `/sdd-lite`).
*   **Cola Próxima:** **`19`** Controles SO / Apps → **`20`** Full-Duplex → **`21`** Móvil → **`22`** Multi-Agente → **`23`** `AKAI Swarm`.
*   **Estrategia de Cuota:** Abrir un **chat nuevo por cada spec**, usar `/sdd-lite` en specs de 3–6 archivos, `Model: "flash"` en `sdd-spec-writer`/`sdd-reviewer`/`sdd-qa`, y `/compact` en sesiones largas.

## Índice Resumido de Hitos (Detalle técnico en `docs/history.md` — On-Demand Only)
*   **Spec 040 (`13/13 PASS`):** `model_resolver.py` (662L): `agy models` dinámico, caché `24h` (`0.25ms`), `efficient`/`maximum`/`custom` (UI 2 filas + Onboarding `#custom-models-panel`, validación `Avanzado >= Base`, MCP switch), fallback y etiquetas dinámicas (`180/180 unittest`).
*   **Spec 039 (`13/13 PASS`):** GPU/Modo Ligero Fiel: `auto`/`high`/`low` + `fpsMonitor` `<35 FPS/3s`, `detail 12` (`-41.5%`), Bloom `0.5×` + `dpr 1.0`, `500` partículas, objetivo `60 FPS`, *dirty flags* y Pág. 4 (`171/171 unittest`).
*   **Spec 038 (`22/22 PASS`):** Setup Wizard Inno Setup 6 (`Akai-Setup.exe`, `58.89 MB`): payload limpio + `src/akai_brain/.git`, Python 3.11.9 `/passive` + VC++/WebView2 embebidos sin timeout fijo, anti-stub, `.venv`/OWW atómico, Git `main`, desinstalador dual sin `tasklist` (`158/158 unittest`).
*   **Spec 037 (`11/11 PASS`):** Onboarding UX Polish: `[hidden]` estricto CSS, Paso 1 informativo, Paso 2 en cascada de 3 niveles sin sub-números, barra `agy` instalado + modal confirmación y `reinstall_agy_cli_windows()` con rollback, banner permanente cuota + botón discreto `Verificar (0 tokens)`, toggle `.ob-switch`, fallback `20s` navegador y `Personalización rápida` con chevron + resumen vivo (`143/143 unittest`).
*   **Spec 036 (`13/13 PASA`):** `ui_scaling.py` (810L, 6 niveles `50%–175%`), `ZoomFactor` + geometría física Win32/`SetWindowRgn` en todas las ventanas, auto-ajuste `rcWork` con margen `>=24 px` sin sobrescribir `ui.scale`, Pág. 4 anti-salto (`ui_scale.*`), normalización `1.0x` sin deriva en Expandida, Tray `"Restablecer escala (100%)"` y fixes en `onboarding_window.py` (`WinDLL` aislado) + `bootstrap.py` (retry `WinError 5`). (`137/137 unittest`).
*   **Spec 035 (`16/16 PASA`):** Onboarding PyWebView independiente en 2 partes (`onboarding_*`), `fail_gracefully.py` (9 códigos + fallback `Neon -> Hydrogen`), `presets_manager.py` (`efficient`/`maximum` + blueprints recortados sin tocar LTM), `quota_monitor.py` `is_weekly_only` (oculta `5h` en Consola) y Pág. 2 `⚙` con reinicio validado (`105/105 unittest`).
*   **Spec 034 (`7/7 PASA`):** `fastpath_display.py` (442L) para `set`/`adjust` (`±20%`)/`get`/`power-off` directo (`1.5s` daemon) + `clarify_power_off`, guardas luz/PC/volumen, módulo `"display"` v1 retrocompatible, `#btn-fp-display` Pág. 3 y paso `"display"` en rutinas/Consola (`94/94 unittest`).
*   **Spec 033 (`7/7 PASA`):** `display_control.py` DDC/CI + fallback WMI + `power-off` síncrono 64-bit (`SendMessageTimeoutW`/`PostMessageW`), éxito parcial, `SKILL.md`/`AGENTS.md` y `tests/test_display_control.py` (`11/11`; `87/87 unittest`).
*   **Spec 032 (`19/19 PASA`):** Deshardcodeo total + `fastpath_config.py` (`mtime`, `device_phrases`, toggles/salud rutinas), `routine_executor.py`, `fastpath_audio_cache.py`, `akai-fastpath-manager`, Pág. 3 + Consola `Rutinas` (`71/71 unittest`).
*   **Spec 031 (`6/6 PASA`):** Suite `unittest` stdlib (`0` deps): `intent_filters.py`, tests núcleo y `qa_baseline.py --check-unit`/`--all` fail-closed (`48/48 OK`).
*   **Spec 030 (`16/16 PASA`):** `markdown_parser.py` + `KaTeX 0.16.11` offline, `markdown_enhancer.js`/`markdown_rich.css`, tablas GFM, callouts/SVG, **Copiar** (`CF_UNICODETEXT`), fade Dock y `src/akai_brain/AGENTS.md`.
*   **Spec 029 (`21/21 PASA`):** *Flat Matte Dark* (`88%`/`94%` Deep Focus + `NEON`), Orbe rojo puro, `#status-module` `102 px`, enlaces carmesí, `SetWindowRgn` `514×580` cero-parpadeo + animaciones GPU.
*   **Spec 028 (`8/8 PASA`):** `Media Auto-Pause & Ducking` GSMTC (`pythonnet`) + Core Audio `eRender` `15%`, árbol PID protegido, ciclo doble y barra `#auto-pause-control` en Pág. 2.
*   **Spec 027 (`9/9 PASA`):** `Mic-In-Use Lock` Core Audio `eCapture` (`ctypes`), pausa serializada `OpenWakeWord`, Tray intacto y `#settings-module` paginado (`210×212 px`).
*   **Spec 026 (`12/12 PASA`):** Dictado continuo encadenado (`>= 44.5s` vs 4s), `24/24` avisos Catalina RAM, `_dictation_prompt_done_event` y `max_dictation_segments=15`.
*   **Spec 025 (`15/15 PASA`):** `#btn-voice-replay` (`lastSpokenAudioB64`), toggle Detener, auto-unmute y bloqueo Wake Word.
*   **Specs 020–024:** Higiene Git + `blueprints/`/`bootstrap.py` (`020`), Panel `⚙` (`021`), Consola *Smoked-Glass* (`022`), pestaña `Tokens` + Fail-Safe `429` (`023`), Volumen de Voz pre-fader (`024`).
*   **Specs 014–019:** `--continue` + `.dock-deep-focus` (`014`), MCP Magic Home TCP 5577 (`015`), PowerShell nativo sin Everything (`016`), `akai-screen-view` (`017`), Fast-Path `< 150 ms` (`018`), `Hydrogen High`/`Neon High` (`019`).
*   **Specs 001–013:** MVP búsqueda/núcleo/UI/LTM (`001–006`), doble ventana + orbe 3D (`008`), Dual-Track Groq + Deep Brain (`009`), `"Oye Akai"` (`010`), `src/akai_brain/` (`011`), Mini-Widget `88×88` (`012`), v1.0.0 Mutex/Pipe/Tray (`013`).
*   **Hotfixes `HF-001`–`HF-031`:** Tray Dark Mode (`HF-001`/`022`), Instant Ack, `Catalina -> Dalia`, Standby/VAD, pipes (`HF-010`), Deep Focus/`xml:lang`, supresión `LOW` (`HF-018`), DWM/malla Mini `detail=6` (`HF-019`/`020`), `dictation_pause` (`HF-021`), alineación cerebro/skills (`HF-023`), `$...$` GFM (`HF-024`), scrollbars KaTeX (`HF-025`), Tray `"Desplegar Akai"` + `"Abrir consola"` (`HF-026`), ducking Core Audio (`HF-027`), anclaje Dock principal (`HF-028`), spinner rojo `agy` (`HF-029`), hardening Defender/PE `Akai-Setup.exe` (`HF-030`) y `--deploy` al reiniciar sin saludo al guardar config (`HF-031`).
