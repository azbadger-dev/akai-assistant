# Tareas — Spec 040: Resolución Dinámica de Modelos y Preset Custom

- [x] **T1. Ignorar caché local y crear `src/backend/model_resolver.py`.** RF-1, RF-2, RF-3, RF-5, RF-7, RNF-1, RNF-2, RNF-3
  - Hecho cuando: `.gitignore` incluye `src/akai_brain/models_cache.json` y `model_resolver.py` (`<= 850` líneas) implementa parseo TSV real de `agy models`, ranking (`advanced`/`base` sin `Orchestrator`/Claude), caché atómica `24h`, refresco daemon no bloqueante (`DEVNULL`/`CREATE_NO_WINDOW`), validación jerárquica `advanced >= base`, migración legacy y etiquetas dinámicas.

- [x] **T2. Integrar `custom` y resolución dinámica en `presets_manager.py`, `antigravity_daemon.py` y `fail_gracefully.py`.** RF-3, RF-4, RF-5, RF-6, RF-7, RF-8
  - Hecho cuando: `presets_manager.py` soporta `efficient | maximum | custom` (con `custom_models` + switch MCP preservando LTM), `antigravity_daemon.py` elimina comparaciones fijas `"neon"`/`"hydrogen"` y `fail_gracefully.py` usa avisos dinámicos genéricos.

- [x] **T3. Conectar backend IPC en `onboarding_manager.py`, `onboarding_window.py` y `core.py`.** RF-2, RF-4, RF-5, RF-6, RF-8
  - Hecho cuando: `OnboardingApi` expone catálogo, validación, refresco, `custom_models` y foco directo (`focus_section="preset"`, `open_custom=True`); `core.py` mantiene solo pegamento IPC, refresca en background al iniciar, migra silenciosamente, empuja etiquetas dinámicas a Dock/Expandida y maneja `MODEL_NOT_ALLOWED` con refresco en caliente.

- [x] **T4. Actualizar UI de Dock (`index.html`, `settings_presets.*`, `app.js`) y Ventana Expandida (`expanded.*`).** RF-4, RF-8
  - Hecho cuando: `#preset-control` se renderiza en 2 filas (`Preset` + `Editar` si `Custom`; 3 columnas iguales `Eficiente | Máximo | Custom`), pulsar `Custom`/`Editar` abre Onboarding enfocado en Preset/Custom, píldoras `#status-neon-pill`/`#expanded-neon-pill` y `#settings-profile-label` son 100% dinámicos, y `#tokens-group-subtitle` es neutro (`Ventanas compartidas de modelos Gemini`).

- [x] **T5. Actualizar UI de Onboarding (`onboarding.html`, `onboarding.css`, `onboarding.js`).** RF-4, RF-5, RF-8
  - Hecho cuando: Onboarding muestra 3 tarjetas dinámicas (`Eficiente`, `Máximo`, `Custom`), panel inline `#custom-models-panel` con selectores Base/Avanzado (esfuerzos filtrados por familia), switch MCP iluminación, botón `Actualizar lista`, bloqueo visual si `Avanzado < Base`, aviso informativo si `Avanzado == Base` y foco automático cuando se abre desde el Dock.

- [x] **T6. Crear `tests/test_model_resolver.py` y actualizar tests afectados (`test_spec035_*`/`test_spec037_*`).** RNF-4
  - Hecho cuando: `./.venv/Scripts/python.exe tools/qa_baseline.py --check-compile`, `--check-modularity` y `--check-unit` pasan al 100% con cobertura completa de lógica pura.
