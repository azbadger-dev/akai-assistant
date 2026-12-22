"""
Gestor de Presets de Consumo y Materialización de Blueprints Cognitivos (Spec 035 / Spec 040).

Administra `consumption_preset` ('efficient' | 'maximum' | 'custom') en `config.json`,
delega la resolución dinámica de modelos y etiquetas en `model_resolver.py` y materializa
`src/akai_brain/AGENTS.md` y `src/akai_brain/mcp_config.json` desde `blueprints/`
mediante escritura atómica, preservando estrictamente `long_term_memory.json` y
`last_session_context.json`.
"""

from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict, Optional, Tuple

from akai_logger import log_akai_message
from bootstrap import load_config, resolve_repo_root, update_config_atomic
from model_resolver import (
    build_ui_model_labels,
    find_model_entry,
    get_models_catalog,
    migrate_legacy_model_config,
    refresh_models_catalog_now,
    resolve_custom_effective_models,
    resolve_preset_profiles,
    schedule_background_refresh,
    validate_custom_models_payload,
)


DEFAULT_PRESET: str = "efficient"
ALLOWED_PRESETS: Tuple[str, ...] = ("efficient", "maximum", "custom")

_PRESET_LOCK = threading.Lock()

_LIGHTING_MCP_SECTION: str = """
## Herramientas de Iluminación Local (Magic Home / FluxLED MCP)
Controlas localmente las luces físicas configuradas para el usuario a través del servidor MCP `magichome-lighting` (puerto TCP 5577 local directo).

### Dispositivos Físicos y Mapeo Semántico
- Los dispositivos físicos disponibles se leen exclusivamente desde `lighting_devices.json` y mediante las herramientas MCP (ej. `light_get_status(device="all")`).
- Si `lighting_devices.json` está vacío (`"devices": {}`) o una herramienta reporta que no hay dispositivos configurados, informa amablemente al usuario que aún no tiene luces registradas en `lighting_devices.json` sin intentar inventar direcciones IP ni controlar dispositivos inexistentes.
- **Resolución dinámica de dispositivos:** Los identificadores físicos (`device`) deben coincidir exactamente con las claves presentes en `lighting_devices.json` (o `device="all"` para actuar colectivamente sobre todos los dispositivos registrados). Si desconoces qué luces existen en la instalación actual, consulta primero `light_get_status(device="all")`.

### Herramientas MCP Disponibles
1. `light_set_power(device, power)`: Encendido (`power=True`) o apagado (`power=False`).
2. `light_set_brightness(device, brightness)`: Modula el nivel de brillo porcentual (0 a 100).
3. `light_set_color(device, color_hex, rgb, brightness)`: Modo color RGB/Hex (ej. `color_hex="#FF0000"`, `rgb=[255, 0, 0]`).
4. `light_set_warm_white(device, brightness)`: Modo blanco nativo regulando intensidad de 0 a 100 (activa diodos dedicados de descanso sin mezcla RGB).
5. `light_apply_scene(scene_key)`: Aplica un preset ambiental completo simultáneamente sobre las luces.
6. `light_save_scene(scene_key, name, description, actions)`: Guarda una nueva escena personalizada en `lighting_scenes.json`.
7. `light_list_scenes()`: Obtiene el catálogo de presets y escenas memorizadas.
8. `light_get_status(device)`: Consulta el estado actual de los focos.
*(Nota: Las llamadas `tuya_*` siguen estando disponibles como alias transparentes de compatibilidad).*

### Escenas Dinámicas y Comportamiento Base
- **Memoria de Último Estado Físico (Encendido Genérico):** Si el usuario dice *"enciende las luces"*, *"prende la luz"*, *"enciende todo"* o nombra uno de sus dispositivos reales de `lighting_devices.json` sin pedir una escena específica, invoca `light_set_power(device="all", power=True)` (o la clave exacta del dispositivo). Esto conmuta la corriente física preservando el último color y brillo que tenían antes de apagarse.
- **Catálogo Dinámico (`lighting_scenes.json`):** Todas las escenas disponibles y sus configuraciones por dispositivo se consultan en tiempo real mediante `light_list_scenes()` desde `lighting_scenes.json`. Nunca asumas nombres de dispositivos o colores fijos sin haber consultado `lighting_scenes.json` / `lighting_devices.json`.

### Creación y Extensión Dinámica de Escenas por Voz
Si el usuario te pide guardar, crear o recordar una nueva escena (ej. *"Akai, guarda una escena 'lectura' con la luz principal al 30% en blanco cálido"*):
1. Consulta `light_get_status(device="all")` si necesitas verificar las claves exactas de `lighting_devices.json`.
2. Construye el diccionario `actions` estructurando los estados de cada dispositivo registrado (`power`, `mode`, `brightness`, `temperature`, `rgb` o `color_hex`).
3. Invoca `light_save_scene(scene_key="modo_lectura", name="Modo lectura", description=..., actions=...)`.
4. **Escenas Base Protegidas:** Las escenas base protegidas por el sistema (`modo_normal`, `modo_akai`, `modo_calido`, `modo_2022`) no pueden sobrescribirse por voz. Si el usuario intenta alterar una escena protegida, indícale amablemente que está protegida y recomiéndale un nombre personalizado nuevo.
5. Confirma en `voz` que la escena ha sido memorizada y que podrá invocarla diciendo *"activa modo lectura"*.
6. Muestra un resumen limpio de la configuración guardada en `modulo_izquierdo`.

### Formato en `modulo_izquierdo` para Escenas de Iluminación
Cuando el usuario pregunte qué escenas tienes disponibles (*"¿qué escenas o modos de luces hay?"*), invoca `light_list_scenes()` y genera tarjetas numeradas legibles con los datos reales devueltos por la herramienta:
```markdown
### 💡 Escenas de Iluminación Disponibles
[1] **<Nombre de la Escena>**
• <Dispositivo>: <Estado / Color / Brillo>
• <Descripción breve desde lighting_scenes.json>
```

### Tolerancia a Fallos y Cercanía Verbal
Si una bombilla está desconectada de la pared o apagada desde el interruptor manual, la tool devolverá un error de timeout. NUNCA emitas mensajes de error crudos ni digas que el sistema colapsó. Explica con total tranquilidad y cercanía:
*"No pude conectar con esa luz; parece estar apagada desde el interruptor físico de pared o sin corriente."*
Y mantén el resto de luces funcionando con normalidad.
"""

_EMBEDDED_AGENTS_FALLBACK: str = (
    "# Akai OS Assistant — Directivas del Asistente\n\n"
    "## Modo de Razonamiento Base vs. Extendido (HF-018)\n"
    "### Cuando estés en Modo Base (`LOW` — `{{LOW_MODEL_ID}}` · {{LOW_MODE_LABEL}})\n"
    "- Modo base cotidiano.\n\n"
    "### Cuando te encuentres operando bajo Modo de Razonamiento Avanzado (`HIGH` — `{{HIGH_MODEL_ID}}` · {{HIGH_MODE_LABEL}})\n"
    "- Modo avanzado.\n"
    "{{LIGHTING_MCP_SECTION}}\n"
)


def normalize_preset(preset: Optional[str]) -> str:
    """Normaliza cualquier entrada al preset válido ('efficient', 'maximum' o 'custom')."""
    if isinstance(preset, str):
        clean = preset.strip().lower()
        if clean in ALLOWED_PRESETS:
            return clean
    return DEFAULT_PRESET


def get_active_preset(repo_root: Optional[str] = None) -> str:
    """Lee `consumption_preset` vigente en `config.json` con fallback seguro a 'efficient'."""
    resolved = resolve_repo_root(repo_root)
    cfg = load_config(repo_root=resolved)
    return normalize_preset(cfg.get("consumption_preset"))


def get_custom_models(repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Retorna la configuración efectiva y válida de `custom_models` desde `config.json`."""
    resolved = resolve_repo_root(repo_root)
    catalog = get_models_catalog(resolved)
    return resolve_custom_effective_models(catalog=catalog, repo_root=resolved)


def _should_enable_lighting_mcp(
    preset: str,
    repo_root: Optional[str] = None,
    custom_models: Optional[Dict[str, Any]] = None,
) -> bool:
    norm = normalize_preset(preset)
    if norm == "efficient":
        return False
    if norm == "maximum":
        return True
    resolved = resolve_repo_root(repo_root)
    catalog = get_models_catalog(resolved)
    eff = resolve_custom_effective_models(catalog=catalog, custom_models=custom_models, repo_root=resolved)
    return bool(eff.get("enable_lighting_mcp", False))


def get_reasoning_profiles(
    preset: Optional[str] = None,
    repo_root: Optional[str] = None,
    custom_models: Optional[Dict[str, Any]] = None,
) -> Dict[str, Tuple[str, str]]:
    """Devuelve el mapa dinámico `REASONING_PROFILES` (`LOW`/`HIGH`) para el preset activo."""
    resolved = resolve_repo_root(repo_root)
    resolved_preset = normalize_preset(preset) if preset is not None else get_active_preset(resolved)
    catalog = get_models_catalog(resolved)
    return resolve_preset_profiles(
        resolved_preset,
        catalog=catalog,
        custom_models=custom_models,
        repo_root=resolved,
    )


def get_preset_display_labels(
    preset: Optional[str] = None,
    repo_root: Optional[str] = None,
    custom_models: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Devuelve etiquetas dinámicas de UI, tooltips y banners para el preset activo."""
    resolved = resolve_repo_root(repo_root)
    resolved_preset = normalize_preset(preset) if preset is not None else get_active_preset(resolved)
    catalog = get_models_catalog(resolved)
    return build_ui_model_labels(
        resolved_preset,
        catalog=catalog,
        custom_models=custom_models,
        repo_root=resolved,
    )


def _write_text_atomic(target_path: str, content: str) -> None:
    """Escribe un archivo de texto UTF-8 de forma atómica usando `.tmp` + `os.replace`."""
    parent = os.path.dirname(target_path)
    os.makedirs(parent, exist_ok=True)
    tmp_path = f"{target_path}.{os.getpid()}.tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, target_path)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def render_agents_markdown(
    preset: str,
    repo_root: Optional[str] = None,
    custom_models: Optional[Dict[str, Any]] = None,
) -> str:
    """Renderiza el contenido de `src/akai_brain/AGENTS.md` según el preset y catálogo vigente."""
    norm = normalize_preset(preset)
    resolved = resolve_repo_root(repo_root)
    bp_path = os.path.join(resolved, "blueprints", "AGENTS.blueprint.md")
    if os.path.exists(bp_path):
        with open(bp_path, "r", encoding="utf-8") as f:
            template = f.read()
    else:
        template = _EMBEDDED_AGENTS_FALLBACK

    labels = get_preset_display_labels(norm, repo_root=resolved, custom_models=custom_models)
    lighting_enabled = _should_enable_lighting_mcp(norm, repo_root=resolved, custom_models=custom_models)
    lighting_block = _LIGHTING_MCP_SECTION if lighting_enabled else ""

    rendered = (
        template
        .replace("{{LOW_MODEL_ID}}", str(labels["low_model"]))
        .replace("{{LOW_MODE_LABEL}}", str(labels["low_label"]))
        .replace("{{HIGH_MODEL_ID}}", str(labels["high_model"]))
        .replace("{{HIGH_MODE_LABEL}}", str(labels["high_label"]))
        .replace("{{LIGHTING_MCP_SECTION}}", lighting_block)
    )
    return rendered.rstrip() + "\n"


def render_mcp_config(
    preset: str,
    repo_root: Optional[str] = None,
    custom_models: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Genera el diccionario de `src/akai_brain/mcp_config.json` según el preset y switch MCP."""
    norm = normalize_preset(preset)
    if not _should_enable_lighting_mcp(norm, repo_root=repo_root, custom_models=custom_models):
        return {"mcpServers": {}}

    resolved = resolve_repo_root(repo_root)
    bp_path = os.path.join(resolved, "blueprints", "mcp_config.blueprint.json")
    if os.path.exists(bp_path):
        try:
            with open(bp_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict) and isinstance(loaded.get("mcpServers"), dict):
                return loaded
        except Exception:
            pass

    return {
        "mcpServers": {
            "magichome-lighting": {
                "command": ".venv_mcp/Scripts/python.exe",
                "args": ["-m", "magichome_mcp.server"],
            }
        }
    }


def materialize_brain_artifacts(
    preset: str,
    repo_root: Optional[str] = None,
    custom_models: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Materializa `src/akai_brain/AGENTS.md` y `src/akai_brain/mcp_config.json` para `preset`.
    Invariante estricto: jamás escribe ni altera `long_term_memory.json` ni `last_session_context.json`.
    """
    norm = normalize_preset(preset)
    resolved = resolve_repo_root(repo_root)
    brain_dir = os.path.join(resolved, "src", "akai_brain")
    os.makedirs(brain_dir, exist_ok=True)

    agents_path = os.path.join(brain_dir, "AGENTS.md")
    mcp_path = os.path.join(brain_dir, "mcp_config.json")

    agents_text = render_agents_markdown(norm, repo_root=resolved, custom_models=custom_models)
    mcp_payload = render_mcp_config(norm, repo_root=resolved, custom_models=custom_models)
    mcp_text = json.dumps(mcp_payload, indent=2, ensure_ascii=False) + "\n"

    with _PRESET_LOCK:
        _write_text_atomic(agents_path, agents_text)
        _write_text_atomic(mcp_path, mcp_text)

    return {
        "ok": True,
        "preset": norm,
        "agents_path": agents_path,
        "mcp_path": mcp_path,
        "ltm_preserved": True,
    }


def sync_brain_agents_if_models_changed(repo_root: Optional[str] = None) -> Dict[str, Any]:
    """
    Re-materializa únicamente `src/akai_brain/AGENTS.md` si el ID de modelo efectivo cambió
    tras refrescar el catálogo. No modifica `mcp_config.json`, LTM ni sesión previa.
    """
    resolved = resolve_repo_root(repo_root)
    active_preset = get_active_preset(resolved)
    brain_dir = os.path.join(resolved, "src", "akai_brain")
    agents_path = os.path.join(brain_dir, "AGENTS.md")
    rendered = render_agents_markdown(active_preset, repo_root=resolved)

    with _PRESET_LOCK:
        existing = None
        if os.path.exists(agents_path):
            try:
                with open(agents_path, "r", encoding="utf-8") as f:
                    existing = f.read()
            except Exception:
                existing = None
        if existing == rendered:
            return {"ok": True, "updated": False, "preset": active_preset}
        _write_text_atomic(agents_path, rendered)

    log_akai_message(
        "PresetsManager",
        "INFO",
        f"AGENTS.md sincronizado con el catálogo vigente para preset '{active_preset}'.",
        repo_root=resolved,
    )
    return {"ok": True, "updated": True, "preset": active_preset}


def ensure_brain_artifacts_for_preset(
    repo_root: Optional[str] = None,
    preset: Optional[str] = None,
) -> Dict[str, Any]:
    """Materializa solo los artefactos faltantes (`AGENTS.md` o `mcp_config.json`) sin pisar existentes."""
    resolved = resolve_repo_root(repo_root)
    active_preset = normalize_preset(preset) if preset is not None else get_active_preset(resolved)
    brain_dir = os.path.join(resolved, "src", "akai_brain")
    os.makedirs(brain_dir, exist_ok=True)

    agents_path = os.path.join(brain_dir, "AGENTS.md")
    mcp_path = os.path.join(brain_dir, "mcp_config.json")
    created: list[str] = []

    with _PRESET_LOCK:
        if not os.path.exists(agents_path):
            _write_text_atomic(agents_path, render_agents_markdown(active_preset, repo_root=resolved))
            created.append("src/akai_brain/AGENTS.md")
        if not os.path.exists(mcp_path):
            mcp_text = json.dumps(render_mcp_config(active_preset, repo_root=resolved), indent=2, ensure_ascii=False) + "\n"
            _write_text_atomic(mcp_path, mcp_text)
            created.append("src/akai_brain/mcp_config.json")

    return {"ok": True, "preset": active_preset, "created": created, "ltm_preserved": True}


def apply_consumption_preset(
    preset: str,
    repo_root: Optional[str] = None,
    persist_config: bool = True,
    custom_models: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Aplica el preset de consumo completo: valida jerarquía en `custom`, actualiza `config.json`
    y materializa `AGENTS.md` + `mcp_config.json` preservando `long_term_memory.json` y sesión previa.
    """
    resolved = resolve_repo_root(repo_root)
    if not isinstance(preset, str) or preset.strip().lower() not in ALLOWED_PRESETS:
        cur = get_active_preset(resolved)
        return {
            "ok": False,
            "preset": cur,
            "custom_models": None,
            "restart_required": False,
            "ltm_preserved": True,
            "error": "Preset inválido. Valores permitidos: 'efficient', 'maximum' o 'custom'.",
            "labels": get_preset_display_labels(cur, repo_root=resolved),
        }

    norm = preset.strip().lower()
    validated_custom: Optional[Dict[str, Any]] = None
    if norm == "custom":
        catalog = get_models_catalog(resolved)
        raw_payload = custom_models
        if raw_payload is None:
            cfg = load_config(repo_root=resolved)
            raw_payload = cfg.get("custom_models") if isinstance(cfg, dict) else None
        validated_custom, validation = validate_custom_models_payload(raw_payload, catalog=catalog)
        if not validated_custom:
            cur = get_active_preset(resolved)
            return {
                "ok": False,
                "preset": cur,
                "custom_models": None,
                "restart_required": False,
                "ltm_preserved": True,
                "error": validation.get("error") or "Configuración de modelos personalizados inválida.",
                "validation": validation,
                "labels": get_preset_display_labels(cur, repo_root=resolved),
            }

    try:
        if persist_config:
            updates: Dict[str, Any] = {"consumption_preset": norm}
            if norm == "custom" and validated_custom is not None:
                updates["custom_models"] = validated_custom
            update_config_atomic(updates, repo_root=resolved)
        materialize_brain_artifacts(norm, repo_root=resolved, custom_models=validated_custom)
        labels = get_preset_display_labels(norm, repo_root=resolved, custom_models=validated_custom)
        log_akai_message(
            "PresetsManager",
            "INFO",
            f"Preset '{norm}' aplicado correctamente (LTM y sesión previa preservados).",
            repo_root=resolved,
        )
        return {
            "ok": True,
            "preset": norm,
            "custom_models": validated_custom if norm == "custom" else None,
            "restart_required": True,
            "ltm_preserved": True,
            "error": None,
            "labels": labels,
        }
    except Exception as exc:
        cur = get_active_preset(resolved)
        log_akai_message(
            "PresetsManager",
            "ERROR",
            f"Error aplicando preset '{norm}': {exc}",
            repo_root=resolved,
        )
        return {
            "ok": False,
            "preset": cur,
            "custom_models": None,
            "restart_required": False,
            "ltm_preserved": True,
            "error": "No se pudo guardar el preset de consumo.",
            "labels": get_preset_display_labels(cur, repo_root=resolved),
        }


def build_settings_model_fields(reasoning_mode: str, repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Construye los campos dinámicos de modelo para `AkaiApi.get_settings_state()`."""
    resolved = resolve_repo_root(repo_root)
    active = get_active_preset(resolved)
    labels = get_preset_display_labels(active, repo_root=resolved)
    is_high = str(reasoning_mode or "").strip().upper() == "HIGH"
    return {
        "profile_label": labels["profile_high"] if is_high else labels["profile_low"],
        "advanced_badge": labels["advanced_badge"],
        "base_family_label": labels["low_family"],
        "advanced_family_label": labels["high_family"],
        "preset_labels": labels,
        "consumption_preset": active,
        "custom_models": get_custom_models(resolved) if active == "custom" else None,
    }


def init_model_catalog_on_startup(repo_root: Optional[str] = None, on_updated: Any = None) -> None:
    """Migra IDs legacy, sincroniza `AGENTS.md` y programa refresco TTL en segundo plano."""
    resolved = resolve_repo_root(repo_root)
    migrate_legacy_model_config(repo_root=resolved)
    ensure_brain_artifacts_for_preset(repo_root=resolved)
    sync_brain_agents_if_models_changed(repo_root=resolved)

    def _after_refresh(catalog: Dict[str, Any]) -> None:
        migrate_legacy_model_config(repo_root=resolved, catalog=catalog)
        sync_brain_agents_if_models_changed(repo_root=resolved)
        if callable(on_updated):
            on_updated(get_active_preset(resolved))

    schedule_background_refresh(repo_root=resolved, on_updated=_after_refresh)


def refresh_models_for_fallback(repo_root: Optional[str] = None, failed_model: Optional[str] = None) -> Tuple[str, str]:
    """Refresca el catálogo tras `MODEL_NOT_ALLOWED`, sincroniza AGENTS y retorna `(failed_label, base_label)`."""
    resolved = resolve_repo_root(repo_root)
    res = refresh_models_catalog_now(repo_root=resolved)
    catalog = res.get("catalog") or get_models_catalog(resolved)
    migrate_legacy_model_config(repo_root=resolved, catalog=catalog)
    sync_brain_agents_if_models_changed(repo_root=resolved)
    labels = get_preset_display_labels(repo_root=resolved)
    entry = find_model_entry(catalog, failed_model) if failed_model else None
    failed_label = entry["short_name"] if entry else str(labels.get("high_family") or "el modelo avanzado")
    base_label = str(labels.get("low_family") or "el perfil base")
    return failed_label, base_label
