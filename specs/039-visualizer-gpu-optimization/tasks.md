# Tareas — Spec 039: Optimización GPU del Visualizador 3D y Modo Ligero

- [x] **T-01:** Crear `src/backend/visualizer_quality.py` (stdlib puro, `<= 160` L) con sanitización, lectura/escritura atómica en `config.json` (`ui.visualizer_quality` preservando `ui.scale` y `ui.spatial_memory`), payload IPC y `classify_gpu_renderer()`.
- [x] **T-02:** Actualizar `blueprints/config.blueprint.json` añadiendo `"visualizer_quality": "auto"` dentro de `"ui"`.
- [x] **T-03:** Conectar `src/backend/core.py` (máx. `+8` L, `<= 5020` L Ratchet): import `_vq`, métodos IPC `get_visualizer_quality_state` y `set_visualizer_quality` en `AkaiApi`, y push `window.setVisualizerQualityState(...)` en `on_dock_loaded`.
- [x] **T-04:** Crear `src/frontend/visualizer_quality.js` (`<= 350` L) y `src/frontend/visualizer_quality.css` (`<= 120` L) con perfiles `high`/`low`, detección GPU `WEBGL_debug_renderer_info`, monitor adaptativo `< 35 FPS` / `3s`, halo CSS ligero para *Regla del Rojo Puro* y cableado de Página 4 (`Auto | Alto | Ligero`).
- [x] **T-05:** Integrar optimizaciones GPU en `src/frontend/visualizer.js` (`<= 1200` L Ratchet): lazy `EffectComposer`/`UnrealBloomPass`, *dirty flags* de posición/color/partículas, cadencia adaptativa `30/60 FPS` en `low`, degradación automática en `auto`, cambio en caliente (`setQualityMode`), `oldGeo.dispose()`, Mini-Widget y `getQualityDiagnostics()`.
- [x] **T-06:** Integrar `visualizer_quality.css`, el bloque `#visualizer-quality-control` en Página 4 (`data-page="3"`) y `visualizer_quality.js` en `src/frontend/index.html`.
- [x] **T-07:** Crear `tests/test_visualizer_quality.py` (`unittest` stdlib) y ejecutar `tools/qa_baseline.py --check-compile`, `tools/qa_baseline.py --check-modularity` y `python -m unittest tests/test_visualizer_quality.py -v`.
