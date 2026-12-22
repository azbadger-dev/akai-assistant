# Plan Técnico — Spec 040: Resolución Dinámica de Modelos y Preset Custom

## 1. Arquitectura y Archivos Afectados

### Módulo Nuevo (Lógica Pura, `<= 850` líneas)
* **`src/backend/model_resolver.py`** (reutiliza `akai_logger.log_akai_message` y `bootstrap.load_config` / `update_config_atomic` / `resolve_repo_root`):
  * Parseo determinista de la salida TSV de `agy models` (`id\tDisplay Label`).
  * Agrupación en **familias Gemini elegibles** (excluye `orchestrator` y proveedores no-Gemini), conservando `power_rank` decreciente (mayor = más capaz).
  * Caché atómica en `src/akai_brain/models_cache.json` (`TTL = 86400s`, ignorado en Git) + refresco en hilo daemon no bloqueante (`stdin=subprocess.DEVNULL`, `CREATE_NO_WINDOW`, timeout `15s`).
  * Resolución automática de roles `base` y `advanced`:
    * `advanced`: primera familia Gemini elegible del catálogo (`power_rank` más alto, hoy `Neon`).
    * `base`: prioriza familias estándar ligeras vigentes sobre familias heredadas (p. ej. excluye `hydrogen` cuando existe otra familia ligera no-flagship como `helium`; con fallback seguro a la última familia Gemini elegible si el catálogo cambia o solo hay 1–2 familias).
  * Resolución de presets `efficient`, `maximum` y `custom`:
    * `efficient`: Base = `(base_family, best_effort("low"))`, Avanzado = `(base_family, best_effort("high"))`, `enable_lighting_mcp = False`.
    * `maximum`: Base = `(base_family, best_effort("high"))`, Avanzado = `(advanced_family, best_effort("high"))`, `enable_lighting_mcp = True`.
    * `custom`: Base/Avanzado leídos desde `config.json["custom_models"]` con validación de jerarquía y fallback limpio si una familia deja de estar disponible.
  * Validación jerárquica `validate_custom_selection(catalog, base_model_id, advanced_model_id)` comparando tupla `(family_power_rank, effort_rank)`.
  * Migración silenciosa retrocompatible `migrate_legacy_model_config(repo_root, catalog)` cuando `config.json` conserva IDs heredados (ej. `gemini-4-hydrogen-*`).
  * Generación del paquete de etiquetas dinámicas `build_ui_model_labels(...)`.

### Módulos Existentes (Edición Quirúrgica)
* **`.gitignore`**: ignorar `src/akai_brain/models_cache.json`.
* **`src/backend/presets_manager.py`**:
  * `ALLOWED_PRESETS = ("efficient", "maximum", "custom")`.
  * `get_reasoning_profiles()`, `get_preset_display_labels()`, `render_agents_markdown()`, `render_mcp_config()` y `apply_consumption_preset(..., custom_models=None)` delegan en `model_resolver.py`.
  * Preserva estrictamente `long_term_memory.json` y `last_session_context.json`.
  * Añade `sync_brain_agents_if_models_changed(repo_root)` para re-materializar `AGENTS.md` (sin alterar `mcp_config.json` ni LTM) cuando cambia un ID efectivo tras refresco de catálogo.
* **`src/backend/antigravity_daemon.py`**:
  * Elimina checks estáticos `"neon"` / `"hydrogen"` en `_resolve_reasoning_mode()` y usa comparación contra los perfiles dinámicos resueltos.
  * Banners y mensajes usan `get_preset_display_labels()` dinámicos.
  * Refresca `_reasoning_profiles` tras cambio de preset o refresco de catálogo en `MODEL_NOT_ALLOWED`.
* **`src/backend/fail_gracefully.py`**:
  * Generaliza `_MODEL_NOT_ALLOWED_RE` sin exigir la palabra literal `neon`.
  * Añade `build_model_fallback_notice(voz, modulo_izquierdo, failed_label, base_label)` y mantiene `build_neon_fallback_notice` como wrapper de compatibilidad delegando a la función dinámica.
  * Texto genérico en `ERROR_CATALOG["MODEL_NOT_ALLOWED"]` sin nombres fijos.
* **`src/backend/onboarding_manager.py`**:
  * `complete_onboarding()` acepta `custom_models` opcional y valida jerarquía en backend antes de sellar.
* **`src/backend/onboarding_window.py`**:
  * `OnboardingApi.get_initial_state()` incluye `models_catalog`, `custom_models`, `preset_summary`, `initial_focus` (`"preset"` / `None`), `open_custom` (`bool`).
  * Expone `refresh_models_catalog()` y `validate_custom_models(payload)`.
  * `open_onboarding_window(..., focus_section=None, open_custom=False)` guarda la intención de foco para abrir o re-enfocar la ventana existente en Paso 2 → `#card-preset` (y emite evento JS si ya estaba abierta).
* **`src/backend/core.py`** (solo pegamento IPC mínimo):
  * `get_settings_state()` añade `advanced_badge`, `base_family_label`, `advanced_family_label`, `preset_labels` y actualiza `profile_label` dinámicamente.
  * `open_onboarding(focus_section=None, open_custom=False)` delega parámetros opcionales.
  * `set_consumption_preset(preset, custom_models=None)` soporta payload opcional y empuja estado + etiquetas al Dock y Ventana Expandida.
  * En `MODEL_NOT_ALLOWED`: dispara `refresh_models_catalog_now()`, degrada a `LOW` vigente y usa `build_model_fallback_notice()`.
  * Arranque no bloqueante: carga caché de inmediato y lanza `schedule_background_refresh()`.
* **Frontend Dock (`src/frontend/index.html`, `src/frontend/settings_presets.css`, `src/frontend/settings_presets.js`, `src/frontend/app.js`)**:
  * Bloque `#preset-control` apilado en 2 filas dentro de Página 2 (`Preset` + botón `Editar` visible cuando `custom` está activo; segmentado `Eficiente | Máximo | Custom` en `grid-template-columns: repeat(3, 1fr)`).
  * Pulsar `Custom` o `Editar` invoca `open_onboarding('preset', true)`.
  * Píldora `#status-neon-pill` y `#settings-profile-label` actualizados dinámicamente (`window.setModelLabelsState(labels)`).
  * Tooltips dinámicos para los 3 botones de preset.
* **Frontend Ventana Expandida (`src/frontend/expanded.html`, `src/frontend/expanded.js`)**:
  * Píldora `#expanded-neon-pill` actualizada dinámicamente (`advanced_badge`).
  * Subtítulo `#tokens-group-subtitle` cambiado a `"Ventanas compartidas de modelos Gemini"`.
* **Frontend Onboarding (`src/frontend/onboarding.html`, `src/frontend/onboarding.css`, `src/frontend/onboarding.js`)**:
  * Grid de 3 tarjetas (`Eficiente`, `Máximo`, `Custom`) con descripciones inyectadas dinámicamente desde `preset_summary`.
  * Panel inline `#custom-models-panel` (colapsado/oculto salvo cuando `state.preset === 'custom'`):
    * Selectores **Base** (Familia + Esfuerzo filtrado a los disponibles).
    * Selectores **Avanzado** (Familia + Esfuerzo filtrado a los disponibles).
    * Switch `.ob-switch` para habilitar herramientas MCP de iluminación en `Custom`.
    * Botón discreto `Actualizar lista` (`refresh_models_catalog()`).
    * Banner de validación en vivo: error bloqueante rojo si `Avanzado < Base` (deshabilita `Finalizar y comenzar`); aviso sutil informativo si `Avanzado == Base`.
  * Al recibir `initial_focus === 'preset'` (o evento `window.focusOnboardingSection('preset', true)`), cambia automáticamente a Paso 2, selecciona/despliega `Custom` si procede y hace `scrollIntoView` a `#card-preset`.

---

## 2. Bloques Deterministas Obligatorios

### (1) Contrato Exacto de Entrada / Salida de Datos
* **`src/akai_brain/models_cache.json`:**
  ```json
  {
    "schema_version": 1,
    "fetched_at": 1797900000.0,
    "source": "agy_models",
    "families": [
      {
        "family_key": "neon",
        "display_name": "Gemini Neon",
        "short_name": "Neon",
        "badge": "NEON",
        "power_rank": 3,
        "efforts": [
          {"effort": "low", "id": "gemini-4-neon-low", "label": "Gemini Neon (Low)"},
          {"effort": "medium", "id": "gemini-4-neon-medium", "label": "Gemini Neon (Medium)"},
          {"effort": "high", "id": "gemini-4-neon-high", "label": "Gemini Neon (High)"},
          {"effort": "xhigh", "id": "gemini-4-neon-xhigh", "label": "Gemini Neon (XHigh)"}
        ]
      }
    ]
  }
  ```
* **`config.json` (nuevo campo opcional `custom_models`):**
  ```json
  {
    "consumption_preset": "custom",
    "custom_models": {
      "base_model": "gemini-helium-low",
      "base_effort": "low",
      "advanced_model": "gemini-4-neon-high",
      "advanced_effort": "high",
      "enable_lighting_mcp": false
    }
  }
  ```
* **`validate_custom_selection(catalog, base_model, advanced_model)` → `dict`:**
  ```json
  {
    "ok": true,
    "relation": "greater | equal | lower | invalid_model",
    "warning": null,
    "error": null,
    "base": {"id": "...", "family_key": "...", "short_name": "...", "effort": "...", "label": "..."},
    "advanced": {"id": "...", "family_key": "...", "short_name": "...", "effort": "...", "label": "..."}
  }
  ```
* **`get_preset_display_labels(...)` → `dict`:**
  Claves garantizadas: `title`, `low_label`, `high_label`, `low_model`, `high_model`, `low_family`, `high_family`, `advanced_badge`, `profile_low`, `profile_high`, `efficient_desc`, `maximum_desc`, `custom_desc`, `enable_lighting_mcp`.
* **`apply_consumption_preset(preset, repo_root=None, persist_config=True, custom_models=None)` → `dict`:**
  `{"ok": bool, "preset": str, "custom_models": dict|None, "restart_required": bool, "ltm_preserved": True, "error": str|None, "labels": dict}`.

### (2) Modos de Fallo y Fallbacks Cubiertos
1. **`agy models` falla por red caída, timeout (`15s`) o binario ausente:** registra en `logs/akai.log` vía `akai_logger`, conserva la última caché válida (`stale_cache`), o usa `_STATIC_EMERGENCY_CATALOG` si no hay caché. Cero popups del SO.
2. **Salida TSV malformada / líneas vacías / `Fetching available models...`:** el parser ignora encabezados/ruido y acepta solo líneas con `<id>\t<label>` válidas; si resultan 0 familias Gemini, conserva caché previa.
3. **Renombre o retirada de familia (`gemini-4-hydrogen-*` → `gemini-helium-*`, o retirada de `custom_models`):** `resolve_preset_profiles()` detecta que el ID guardado no existe en el catálogo actual y cae limpiamente al rol equivalente vigente (`base`/`advanced`), migrando `config.json` y `src/akai_brain/AGENTS.md` de forma silenciosa y atómica.
4. **Intento de guardar `custom` con `Avanzado < Base` o ID inexistente:** rechazado en UI (botón deshabilitado + explicación inline) y en backend (`ok: False`, no persiste ni sobrescribe `config.json`/`AGENTS.md`).
5. **Familia sin prefijo numérico (`gemini-helium-high`) o subconjunto parcial de esfuerzos:** el agrupamiento usa el prefijo/etiqueta (`display_name` sin `(Effort)`) y no asume `gemini-4-`; `pick_effort()` selecciona el esfuerzo preferido o el más cercano disponible.
6. **Bloqueo/concurrencia de escritura en caché o config:** escritura atómica `.tmp` + `os.fsync` + `os.replace` protegida por `threading.Lock`.
7. **Error `MODEL_NOT_ALLOWED` durante un turno:** refresca catálogo en caliente, degrada a `LOW` vigente y notifica con los nombres reales (`build_model_fallback_notice`).

### (3) Pruebas Deterministas Reproducibles
* **`tests/test_model_resolver.py` (`unittest` stdlib, `0` deps):**
  * Parseo real del volcado actual de `agy models` (incluyendo `gemini-helium-*` sin `4-`, exclusión de `Orchestrator` y `Claude`).
  * Ranking automático `Neon` (Avanzado) y `Helium` (Base sobre legacy `Hydrogen`).
  * Escenario futuro hipotético: retiro de `Hydrogen` y `Neon`, aparición de familia nueva (ej. `gemini-argon-*`).
  * Subconjunto parcial de esfuerzos (`medium`/`high` sin `low`).
  * Validación jerárquica: `Avanzado > Base` (`ok`), `Avanzado == Base` (`ok` + `warning`), `Avanzado < Base` misma familia (`error`), `Avanzado < Base` distinta familia (`error`), ID desconocido (`error`).
  * Caché TTL (`24h`), fallback ante `subprocess` fallido y salida corrupta.
  * Migración silenciosa de IDs legacy y preservación de `long_term_memory.json`.
  * Materialización de `AGENTS.md` y `mcp_config.json` para `efficient`, `maximum` y `custom` (MCP on/off).
  * `fail_gracefully.classify_agy_error` y `build_model_fallback_notice` dinámicos.
* **Suite existente:** actualizar aserciones si algún test previo (`test_spec035_*`, `test_spec037_*`) asumía textos fijos `"Hydrogen"`/`"Neon"` o solo 2 presets.
* **Validación real PyWebView (`testing-checklist.md`):**
  * `./.venv/Scripts/python.exe tools/qa_baseline.py --all`
  * Prueba real de Dock (`#preset-control` en 2 filas, `Eficiente | Máximo | Custom`, `Editar`, píldora dinámica, perfil `Base · <Familia>`).
  * Prueba real de Ventana Expandida (`#expanded-neon-pill`, subtítulo neutro en pestaña Tokens).
  * Prueba real de Onboarding (3 tarjetas, panel inline `Custom`, esfuerzos filtrados dinámicamente, bloqueo visual `Avanzado < Base`, aviso `Avanzado == Base`, switch MCP, foco directo desde Dock).

## 3. Trazabilidad RF → Componentes
| RF | Implementación |
|---|---|
| RF-1 | `model_resolver.parse_agy_models_output()` + `fetch_models_catalog()` |
| RF-2 | `model_resolver.load_catalog_cache()` + `schedule_background_refresh()` + fallback |
| RF-3 | `model_resolver.resolve_auto_roles()` + `resolve_preset_profiles()` |
| RF-4 | `presets_manager.py` + `onboarding_window.py` + `onboarding.*` + `settings_presets.*` |
| RF-5 | `model_resolver.validate_custom_selection()` + UI inline + backend guard |
| RF-6 | `presets_manager.apply_consumption_preset()` + `sync_brain_agents_if_models_changed()` + `core.py` `MODEL_NOT_ALLOWED` + `fail_gracefully.py` |
| RF-7 | `model_resolver.migrate_legacy_model_config()` |
| RF-8 | `core.py` + `app.js` + `index.html` + `expanded.*` + `onboarding.*` |
