"""
Gestor de Presets de Consumo y Materialización de Blueprints Cognitivos (Spec 035).

Administra `consumption_preset` ('efficient' | 'maximum') en `config.json`, resuelve
dinámicamente `REASONING_PROFILES` y materializa `src/akai_brain/AGENTS.md` y
`src/akai_brain/mcp_config.json` desde `blueprints/` mediante escritura atómica,
preservando estrictamente `long_term_memory.json` y `last_session_context.json`.
"""

from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict, Optional, Tuple

from akai_logger import log_akai_message
from bootstrap import load_config, resolve_repo_root, update_config_atomic


DEFAULT_PRESET: str = "efficient"
ALLOWED_PRESETS: Tuple[str, ...] = ("efficient", "maximum")

PRESET_REASONING_PROFILES: Dict[str, Dict[str, Tuple[str, str]]] = {
    "efficient": {
        "LOW": ("gemini-4-hydrogen-low", "low"),
        "HIGH": ("gemini-4-hydrogen-high", "high"),
    },
    "maximum": {
        "LOW": ("gemini-4-hydrogen-high", "high"),
        "HIGH": ("gemini-4-neon-high", "high"),
    },
}

PRESET_DISPLAY_LABELS: Dict[str, Dict[str, str]] = {
    "efficient": {
        "title": "Eficiente",
        "low_label": "Hydrogen Low",
        "high_label": "Hydrogen High",
        "low_model": "gemini-4-hydrogen-low",
        "high_model": "gemini-4-hydrogen-high",
    },
    "maximum": {
        "title": "Máximo",
        "low_label": "Hydrogen High",
        "high_label": "Neon High",
        "low_model": "gemini-4-hydrogen-high",
        "high_model": "gemini-4-neon-high",
    },
}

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
    """Normaliza cualquier entrada al preset válido ('efficient' o 'maximum')."""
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


def get_reasoning_profiles(
    preset: Optional[str] = None,
    repo_root: Optional[str] = None,
) -> Dict[str, Tuple[str, str]]:
    """Devuelve una copia del mapa `REASONING_PROFILES` (`LOW`/`HIGH`) para el preset activo."""
    resolved_preset = normalize_preset(preset) if preset is not None else get_active_preset(repo_root)
    source = PRESET_REASONING_PROFILES[resolved_preset]
    return {k: (v[0], v[1]) for k, v in source.items()}


def get_preset_display_labels(
    preset: Optional[str] = None,
    repo_root: Optional[str] = None,
) -> Dict[str, str]:
    """Devuelve etiquetas descriptivas de UI y banners para el preset activo."""
    resolved_preset = normalize_preset(preset) if preset is not None else get_active_preset(repo_root)
    return dict(PRESET_DISPLAY_LABELS[resolved_preset])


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


def render_agents_markdown(preset: str, repo_root: Optional[str] = None) -> str:
    """Renderiza el contenido de `src/akai_brain/AGENTS.md` según el preset elegido."""
    norm = normalize_preset(preset)
    resolved = resolve_repo_root(repo_root)
    bp_path = os.path.join(resolved, "blueprints", "AGENTS.blueprint.md")
    if os.path.exists(bp_path):
        with open(bp_path, "r", encoding="utf-8") as f:
            template = f.read()
    else:
        template = _EMBEDDED_AGENTS_FALLBACK

    labels = PRESET_DISPLAY_LABELS[norm]
    lighting_block = _LIGHTING_MCP_SECTION if norm == "maximum" else ""

    rendered = (
        template
        .replace("{{LOW_MODEL_ID}}", labels["low_model"])
        .replace("{{LOW_MODE_LABEL}}", labels["low_label"])
        .replace("{{HIGH_MODEL_ID}}", labels["high_model"])
        .replace("{{HIGH_MODE_LABEL}}", labels["high_label"])
        .replace("{{LIGHTING_MCP_SECTION}}", lighting_block)
    )
    return rendered.rstrip() + "\n"


def render_mcp_config(preset: str, repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Genera el diccionario de `src/akai_brain/mcp_config.json` según el preset elegido."""
    norm = normalize_preset(preset)
    if norm == "efficient":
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


def materialize_brain_artifacts(preset: str, repo_root: Optional[str] = None) -> Dict[str, Any]:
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

    agents_text = render_agents_markdown(norm, repo_root=resolved)
    mcp_payload = render_mcp_config(norm, repo_root=resolved)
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
) -> Dict[str, Any]:
    """
    Aplica el preset de consumo completo: valida, actualiza `config.json` y materializa
    `AGENTS.md` + `mcp_config.json` preservando `long_term_memory.json` y `last_session_context.json`.
    """
    if not isinstance(preset, str) or preset.strip().lower() not in ALLOWED_PRESETS:
        return {
            "ok": False,
            "preset": get_active_preset(repo_root),
            "restart_required": False,
            "ltm_preserved": True,
            "error": "Preset inválido. Valores permitidos: 'efficient' o 'maximum'.",
        }

    norm = preset.strip().lower()
    resolved = resolve_repo_root(repo_root)
    try:
        if persist_config:
            update_config_atomic({"consumption_preset": norm}, repo_root=resolved)
        materialize_brain_artifacts(norm, repo_root=resolved)
        log_akai_message(
            "PresetsManager",
            "INFO",
            f"Preset '{norm}' aplicado correctamente (LTM y sesión previa preservados).",
            repo_root=resolved,
        )
        return {
            "ok": True,
            "preset": norm,
            "restart_required": True,
            "ltm_preserved": True,
            "error": None,
        }
    except Exception as exc:
        log_akai_message(
            "PresetsManager",
            "ERROR",
            f"Error aplicando preset '{norm}': {exc}",
            repo_root=resolved,
        )
        return {
            "ok": False,
            "preset": get_active_preset(resolved),
            "restart_required": False,
            "ltm_preserved": True,
            "error": "No se pudo guardar el preset de consumo.",
        }
