# Plan Técnico — Spec 039: Optimización GPU del Visualizador 3D y Modo Ligero

- **Spec:** [`spec.md`](./spec.md)
- **Flujo:** `/sdd-lite` (1 subsistema / arquitectura modular anti-monolito)
- **Restricciones Ratchet:** `src/backend/core.py <= 5020` L (actual: `5007` L, máx. `+8` L), `src/frontend/visualizer.js <= 1200` L (actual: `1120` L), `requirements.txt` y `src/backend/tray_manager.py` intactos.

---

## 1. Arquitectura Modular y Archivos Afectados

1. **`src/backend/visualizer_quality.py` (NUEVO, stdlib puro, `<= 160` L):**
   - Constantes: `DEFAULT_VISUALIZER_QUALITY = "auto"`, `VALID_VISUALIZER_QUALITIES = ("auto", "high", "low")`.
   - `sanitize_visualizer_quality(value: Any) -> Tuple[str, bool]`: normaliza string (`strip().lower()`), cualquier valor ausente/inválido retorna `("auto", True)`.
   - `load_visualizer_quality(repo_root: Optional[str] = None) -> Tuple[str, bool]`: lee `config.json` → `ui.visualizer_quality` con manejo silencioso de errores y logging en `akai_logger`.
   - `save_visualizer_quality(mode: Any, repo_root: Optional[str] = None) -> Tuple[str, bool]`: lectura-modificación-escritura atómica (archivo temporal en el mismo directorio + `os.replace` con retry breve ante `PermissionError`/`WinError 5`), preservando todas las demás claves de `config.json` y de `config["ui"]` (`scale`, `spatial_memory`).
   - `build_visualizer_quality_payload(mode: str, persisted: bool = True) -> Dict[str, Any]`: retorna `{"ok": True, "mode": mode, "persisted": persisted}`.
   - `classify_gpu_renderer(renderer_str: Optional[str], vendor_str: Optional[str] = None) -> Dict[str, str]`: clasificador puro determinista que espeja exactamente la heurística JS:
     - Software (`swiftshader`, `llvmpipe`, `microsoft basic render`, `warp`, `vmware`, `virtualbox`, `mesa offscreen`) → `{"profile": "low", "reason": "gpu_software"}`.
     - Integrada (`intel uhd`, `intel hd`, `intel iris`, `intel(r) graphics` excluyendo discretas `arc a`/`arc b`; `radeon vega`, `radeon(tm) graphics` sin `rx`/`pro`; `radeon 610m`/`660m`/`680m`/`740m`/`760m`/`780m`/`860m`/`880m`/`890m`; `adreno`; `mali`) → `{"profile": "low", "reason": "gpu_integrated"}`.
     - Dedicada (`nvidia`, `geforce`, `rtx`, `gtx`, `quadro`, `radeon rx`, `radeon pro`, `intel arc a`, `intel arc b`) → `{"profile": "high", "reason": "gpu_dedicated"}`.
     - Vacío / desconocido → `{"profile": "high", "reason": "gpu_unknown"}`.

2. **`src/backend/core.py` (máx. `+8` líneas → `<= 5015/5020` L):**
   - Línea ~100 (junto a `import ui_scaling as _uis`): `import visualizer_quality as _vq`.
   - En `AkaiApi` (después de `reset_ui_scale`, línea ~2750):
     - `get_visualizer_quality_state(self) -> Dict[str, Any]`.
     - `set_visualizer_quality(self, mode: str) -> Dict[str, Any]`.
   - En `on_dock_loaded` (junto a `setUiScaleState`, línea ~4857): inyectar `window.setVisualizerQualityState(...)`.

3. **`blueprints/config.blueprint.json` (`+1` línea):**
   - Añadir `"visualizer_quality": "auto"` dentro de `"ui"`.

4. **`src/frontend/visualizer_quality.js` (NUEVO, IIFE autocontenida `<= 350` L):**
   - Expone `window.AkaiVisualizerQuality` y `window.setVisualizerQualityState(payload)`.
   - Tabla `PROFILES`:
     - `high`: `{ useBloom: true, bloomScale: 1.0, normalDetail: 16, miniDetail: 6, maxDpr: 2, showParticles: true, particleCount: 1200, idleFpsCap: 0, speakingFpsCap: 0, pointsSizeNormal: 0.08, pointsSizeMini: 0.095 }`
     - `low` (*Modo Ligero Fiel*): `{ useBloom: true, bloomScale: 0.5, normalDetail: 12, miniDetail: 5, maxDpr: 1, showParticles: true, particleCount: 500, idleFpsCap: 60, speakingFpsCap: 60, pointsSizeNormal: 0.08, pointsSizeMini: 0.095 }`
   - `detectGpuProfile(glContext)`: lee `WEBGL_debug_renderer_info` (`UNMASKED_RENDERER_WEBGL`, `UNMASKED_VENDOR_WEBGL`) envuelto en `try/catch`; aplica la misma heurística que `classify_gpu_renderer`.
   - `createFpsMonitor({ thresholdFps: 35, windowMs: 3000, minSamples: 30 })`: ignora deltas `> 500 ms` (pausas o ventana oculta); si mantiene promedio `< 35 FPS` (`avgDt > 28.57 ms`) durante `>= 3000 ms` continuos, dispara `onDegrade('fps_degraded')` una sola vez por sesión mientras `mode === 'auto'`.
   - Control UI en Página 4 (`#visualizer-quality-control`, botones `#btn-viz-quality-auto`, `#btn-viz-quality-high`, `#btn-viz-quality-low`): hidratación desde backend, cambio en caliente invocando `window.akaiVisualizer.setQualityMode(mode)`, persistencia vía `pywebview.api.set_visualizer_quality(mode)`, estado `aria-pressed`/`.is-active`, y tooltip dinámico con el perfil efectivo (`"Calidad del orbe: Auto · Ligero activo (...)"`).

5. **`src/frontend/visualizer_quality.css` (NUEVO, `<= 120` L):**
   - Estilos compactos `.viz-quality-row`, `.viz-quality-segmented`, `.viz-quality-btn` (`height: 26px`, ajustado al ancho interno `176px` de Página 4, sin agregar 5.ª página ni agrandar `#settings-module` de `210 × 212 px`).
   - Halo CSS ligero exclusivo como fallback de emergencia (`#visualizer-container.viz-no-bloom`) cuando `UnrealBloomPass` no está disponible (sin `backdrop-filter`, sin borgoña):
     - `data-viz-state="WAITING"` / `"STANDBY"`: `filter: drop-shadow(0 0 6px rgba(255, 255, 255, 0.22))` (monocromático en reposo).
     - `data-viz-state="LISTENING"` / `"SPEAKING"`: `filter: drop-shadow(0 0 8px rgba(214, 11, 11, 0.44))` (rojo puro).
     - `data-viz-state="THINKING"` o `.is-deep-focus`: `filter: drop-shadow(0 0 10px rgba(225, 29, 46, 0.54))` (rojo puro intenso).

6. **`src/frontend/visualizer.js` (`<= 1200` L estrictos):**
   - Resolver perfil inicial vía `window.AkaiVisualizerQuality`.
   - **Inicialización perezosa y tamaño escalado de `EffectComposer` / `UnrealBloomPass` (`_ensureBloomComposer()` + `_applyComposerSize(dpr)`):** conserva Bloom real en `high` (`bloomScale: 1.0`) y `low` (`bloomScale: 0.5`, ejecutando `bloomPass.setSize(...)` después de `composer.setSize(...)`).
   - **Optimización base (*dirty flags* en `renderFrame()` para `high` y `low`):**
     - Omitir bucle `noise3D()` y `position.needsUpdate = true` cuando `noiseAmplitude === 0` y `!this._hadDeformation` (solo 1 cuadro de restauración a `originalPositions` al salir de `SPEAKING`).
     - Omitir bucle de colores de esfera, `color.needsUpdate = true` y `updateParticleColors()` cuando el lerp cromático convergió (`delta < 0.0008`), `audioActivity === 0`, `crownActive` no cambió y `!this._colorsDirty`.
     - Escalar velocidad de rotación con `Math.min(delta * 60, 3.0)`.
   - **Objetivo continuo de `60 FPS` en `low`:** sin limitador artificial a `30 FPS` (`idleFpsCap: 60`, `speakingFpsCap: 60`); baja naturalmente solo por límite de hardware.
   - **Monitor FPS en `auto`:** cuando `mode === 'auto'` y `effectiveQuality === 'high'`, alimentar `fpsMonitor` en cada frame visible; si dispara `fps_degraded`, degradar en caliente a `low` solo en memoria de sesión (sin tocar `config.json`).
   - **Cambio en caliente (`setQualityMode(mode, opts)`):** actualiza DPR (`maxDpr`), reconstruye geometría (`detail 16/6` en `high` vs `12/5` en `low`; `detail 12` = `10,140` vértices = **-41.5%** vs `17,340`), llama `oldGeo.dispose()`, recorta partículas vía `setDrawRange(0, 500|1200)`, actualiza `.viz-no-bloom` y `data-viz-state` en `#visualizer-container`, sin tocar audio ni estado operativo.
   - **Diagnóstico (`getQualityDiagnostics()`):** retorna `{ mode, effectiveQuality, reason, vertexCount, usesComposer, bloomScale, particlesVisible, activeParticleCount, idleFpsCap, speakingFpsCap, dpr, isMini, state, stats: { framesRendered, positionUploads, colorUploads, composerRenders, directRenders } }`.

7. **`src/frontend/index.html`:**
   - Añadir `<link rel="stylesheet" href="visualizer_quality.css">` tras `ui_scale.css`.
   - Añadir `#visualizer-quality-control` en Página 4 (`data-page="3"`) justo debajo de `#ui-scale-control`.
   - Añadir `<script src="visualizer_quality.js"></script>` tras `ui_scale.js` y antes del `<script type="module">` de `visualizer.js`.

8. **`tests/test_visualizer_quality.py` (NUEVO, `unittest` estándar):**
   - Tests unitarios puros para `visualizer_quality.py` y presencia de `"visualizer_quality": "auto"` en `blueprints/config.blueprint.json`.

---

## 2. Contrato Determinista de Entrada / Salida

| Canal | Entrada | Salida Exacta |
| :--- | :--- | :--- |
| `config.json` | `ui.visualizer_quality` | `"auto" \| "high" \| "low"` (por defecto `"auto"`) |
| `pywebview.api.get_visualizer_quality_state()` | *(sin argumentos)* | `{"ok": true, "mode": "auto\|high\|low", "persisted": true}` |
| `pywebview.api.set_visualizer_quality(mode)` | `mode: str` | `{"ok": true, "mode": "<sanitized>", "persisted": bool}` |
| Push backend → frontend | `window.setVisualizerQualityState(payload)` | Sincroniza estado visual y `setQualityMode(payload.mode, { persist: false })` |
| Diagnóstico visualizador | `window.akaiVisualizer.getQualityDiagnostics()` | `{ mode, effectiveQuality, reason, vertexCount, usesComposer, particlesVisible, dpr, isMini, state, stats: { framesRendered, positionUploads, colorUploads, composerRenders, directRenders } }` |

---

## 3. Modos de Fallo y Fallbacks Cubiertos

1. **`config.json` ausente, corrupto o `ui.visualizer_quality` inválido:** `load_visualizer_quality()` y `sanitize_visualizer_quality()` normalizan silenciosamente a `"auto"` y registran warning en `logs/akai.log`.
2. **Fallo de escritura en disco al guardar (`PermissionError` / `OSError`):** retry breve ante bloqueo transitorio de Windows (`WinError 5`); si persiste, no aborta la app, retorna `{"ok": true, "mode": sanitized, "persisted": false}` y mantiene el cambio activo en memoria.
3. **`WEBGL_debug_renderer_info` bloqueado o excepción en lectura GPU:** fallback a `{"profile": "high", "reason": "gpu_unknown"}`; si el equipo realmente no sostiene el rendimiento, el monitor adaptativo degrada a `low` (`fps_degraded`) tras `~3s` por debajo de `35 FPS`.
4. **Fallo creando `EffectComposer` / `UnrealBloomPass` en GPU limitada:** `_ensureBloomComposer()` atrapa el error, registra warning en consola y degrada limpiamente a `renderer.render(scene, camera)` directo.
5. **Cambio en caliente durante `SPEAKING`, `THINKING` (Deep Focus) o `Mini-Widget`:** se preserva estado, volumen, elementos `<audio>`, clase `.is-deep-focus`, tamaño `88×88` / `210×210` y solo se reemplaza geometría/pipeline liberando memoria (`oldGeo.dispose()`).
6. **Pausa de ventana / ocultamiento (`STANDBY` o `dt > 500 ms`):** `STANDBY` cancela `rAF` (`0` frames) y `fpsMonitor` descarta deltas `> 500 ms` para evitar falsas degradaciones.

---

## 4. Pruebas Deterministas Reproducibles

1. **Harness base obligatorio:** `./.venv/Scripts/python.exe tools/qa_baseline.py --all` (verifica compilación, privacidad, higiene Git, gobernanza, modularidad/Ratchet y todos los tests unitarios).
2. **Unit tests nuevos (`unittest` stdlib):** `./.venv/Scripts/python.exe -m unittest tests/test_visualizer_quality.py -v` (sanitización, persistencia atómica preservando `ui.scale`/`spatial_memory`, blueprint, `classify_gpu_renderer`, payload IPC).
3. **Pruebas E2E reales en PyWebView:**
   - Inspección visual y geométrica de Página 4 (`#settings-module` `210 × 212 px`, sin desborde ni 5.ª página, controles `Auto | Alto | Ligero` alineados).
   - Verificación en vivo de `getQualityDiagnostics()` en `high` (`vertexCount === 17340`, `usesComposer === true`, `particlesVisible === true`) vs `low` (`vertexCount === 2160` = `-87.5%`, `usesComposer === false`, `composerRenders` sin incremento, `particlesVisible === false`, `dpr <= 1`).
   - Verificación de *dirty flags*: en `WAITING` estable, `positionUploads` y `colorUploads` se detienen en `0` incrementos tanto en `high` como en `low`.
   - Verificación de degradación automática (`fpsMonitor`) con muestras sintéticas `< 35 FPS` durante `> 3s` (y descarte de pausas `> 500 ms`).
   - Verificación de cadencia adaptativa (`30 FPS` reposo vs `60 FPS` `SPEAKING` en `low`), coherencia `Mini-Widget` (`88×88`), Deep Focus + Regla del Rojo Puro (CSS `drop-shadow`) y `0` frames en `STANDBY`.
