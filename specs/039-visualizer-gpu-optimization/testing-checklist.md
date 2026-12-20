# Planilla de Pruebas QA — Spec 039: Optimización GPU del Visualizador 3D y Modo Ligero

> **Paso 1 obligatorio:** `./.venv/Scripts/python.exe tools/qa_baseline.py --all` → `VEREDICTO: PASS` (`171` tests OK, `core.py` `5015/5020` L, `visualizer.js` `1161/1200` L, `MEMORY.md` `9746/10240` B).
> **Veredicto Final QA (Fase 5):** `13/13 PASS` — Validado en `unittest` (`13/13 OK`) y E2E real en PyWebView/WebView2 (`RTX` GPU dedicada, DPR `1.75`).

---

## 1. Baseline y Gobernanza

- [x] **QA-01 — Harness Integral (`qa_baseline.py --all`):** Compilación, privacidad, higiene Git, gobernanza (`MEMORY.md <= 10 KB`), modularidad/Ratchet (`core.py <= 5020` L, `visualizer.js <= 1200` L), recursos y suite `unittest` completa retornan `VEREDICTO: PASS`.
- [x] **QA-02 — Cero Dependencias / Integridad Intacta:** `requirements.txt` y `src/backend/tray_manager.py` sin modificaciones.

## 2. Lógica Backend, Blueprint y Persistencia (`unittest`)

- [x] **QA-03 — Suite Unitaria (`tests/test_visualizer_quality.py`):** 100% `OK` cubriendo sanitización (`auto`/`high`/`low`/mayúsculas/espacios/inválidos → `auto`), payload IPC, presencia de `"visualizer_quality": "auto"` en `blueprints/config.blueprint.json`, guardado atómico preservando `ui.scale` y `ui.spatial_memory`, y tolerancia ante `config.json` corrupto/ausente.
- [x] **QA-04 — Heurística GPU (`classify_gpu_renderer`):** GPUs integradas/software (Intel UHD/HD/Iris, Radeon Vega/780M, SwiftShader, Microsoft Basic Render Driver) → `low`; dedicadas (NVIDIA RTX 2060, Radeon RX 7800, Intel Arc A770) → `high`; vacío/desconocido → `high` (`gpu_unknown`).

## 3. UI Página 4 en PyWebView Real

- [x] **QA-05 — Disposición Página 4 (`210 × 212 px`):** `#visualizer-quality-control` aparece en `data-page="3"` justo debajo de `#ui-scale-control`, con exactamente 4 páginas (sin 5.ª página), sin desbordes ni recortes, y respetando *Flat Matte Dark* y *Regla del Rojo Puro*.
- [x] **QA-06 — Tooltip Dinámico y Persistencia en Vivo:** Alternar `Auto` → `Ligero` → `Alto` → `Auto` actualiza `.is-active`, `aria-pressed`, el tooltip con el perfil efectivo (`Auto · Alto activo` / `Auto · Ligero activo`) y persiste `ui.visualizer_quality` en `config.json` (restaurando el valor previo al finalizar la prueba).

## 4. Motor WebGL, Rendimiento y Reducción GPU (E2E en PyWebView)

- [x] **QA-07 — Perfil `high` Optimizado + Dirty Flags:** `vertexCount === 17340`, `usesComposer === true`, `particlesVisible === true`; una vez estabilizado en `WAITING`, `positionUploads` y `colorUploads` dejan de incrementarse en cuadros consecutivos (`0` re-subidas innecesarias).
- [x] **QA-08 — Perfil `low` (*Modo Ligero Fiel*):** `vertexCount === 10140` (`-41.5%`), `usesComposer === true`, `bloomScale === 0.5`, `composerDelta > 0`, `particlesVisible === true`, `activeParticleCount === 500` (`setDrawRange`), `dpr === 1`, y `.viz-no-bloom` inactivo (Bloom real activo, sin halo CSS duplicado).
- [x] **QA-09 — Objetivo Continuo `60 FPS` en `low`:** `idleFpsCap === 60`, `speakingFpsCap === 60`, sin limitador artificial a `30 FPS` (`>= 45 FPS` medidos en `WAITING` en GPU capaz) y rotación escalada por `delta`.
- [x] **QA-10 — Degradación Automática (`fpsMonitor` en `auto`):** Deltas `> 500 ms` se ignoran (sin falso positivo); ráfaga sostenida `< 35 FPS` por `>= 3000 ms` dispara degradación a `low` (`fps_degraded`) una sola vez en sesión sin sobrescribir `"auto"` en `config.json`.
- [x] **QA-11 — Cambio en Caliente y Coherencia Mini-Widget (`88×88 px`):** Cambiar entre `high` y `low` en `Mini` actualiza geometría (`detail 6` / `2,940` v. vs `detail 5` / `2,160` v.) y respeta `usesComposer`/`bloomScale`/`dpr` (`particlesVisible === false`) sin romper estado, audio en curso ni Deep Focus (`.is-deep-focus`).
- [x] **QA-12 — Reposo Absoluto (`STANDBY`):** Pasar a `STANDBY` detiene `rAF` (`framesRendered` no incrementa: `0` FPS) tanto en `high` como en `low`.
- [x] **QA-13 — Limpieza Final:** `0` procesos zombi (`pythonw`/`python` de prueba cerrados), `scratch/` inexistente (`Test-Path scratch` = `False`) y `config.json` del usuario restaurado limpio.
