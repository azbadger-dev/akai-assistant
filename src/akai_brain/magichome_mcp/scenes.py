"""
Motor Declarativo de Escenas y Persistencia Atómica para Magic Home MCP.
"""
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

from .controller import MagicHomeController
from .types import SceneConfig, ScenesDatabase

logger = logging.getLogger("magichome_mcp.scenes")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

PROTECTED_BASE_SCENES = {"modo_normal", "modo_akai", "modo_calido", "modo_2022"}


class ScenesManager:
    """
    Gestiona la carga, ejecución concurrente y persistencia atómica de escenas de iluminación.
    """

    def __init__(self, scenes_file_path: Optional[str] = None):
        if scenes_file_path:
            self.file_path = scenes_file_path
        else:
            self.file_path = os.environ.get(
                "LIGHTING_SCENES_CONFIG",
                os.path.join(os.path.dirname(os.path.dirname(__file__)), "lighting_scenes.json"),
            )
        self.default_scene: str = "modo_normal"
        self.scenes: Dict[str, SceneConfig] = {}
        self.reload_scenes()

    def reload_scenes(self) -> bool:
        """Carga las escenas desde el archivo JSON con respaldo seguro."""
        resolved = os.path.abspath(self.file_path)
        if not os.path.exists(resolved):
            logger.warning("Archivo de escenas no encontrado en %s, usando escenas predeterminadas", resolved)
            self._load_fallback_scenes()
            return False

        try:
            with open(resolved, "r", encoding="utf-8") as f:
                data: ScenesDatabase = json.load(f)

            self.default_scene = data.get("default_scene", "modo_normal")
            self.scenes = data.get("scenes", {})
            logger.info("Cargadas %d escenas desde %s", len(self.scenes), resolved)
            return True
        except Exception as e:
            logger.error("Error al cargar escenas desde %s: %s", resolved, e)
            self._load_fallback_scenes()
            return False

    def _load_fallback_scenes(self) -> None:
        self.default_scene = "modo_normal"
        self.scenes = {
            "modo_normal": {
                "name": "Modo normal",
                "description": "Modo predeterminado: Monitor en rojo y cama en salmón suave",
                "actions": {
                    "cama": {"power": True, "mode": "colour", "brightness": 100, "rgb": [255, 150, 150], "color_hex": "#FF9696"},
                    "monitor": {"power": True, "mode": "colour", "brightness": 100, "rgb": [255, 0, 0], "color_hex": "#FF0000"},
                },
            },
            "modo_akai": {
                "name": "Modo Akai",
                "description": "Ambiente inmersivo con ambas luces en rojo carmesí distintivo de Akai (#D60B0B)",
                "actions": {
                    "monitor": {"power": True, "mode": "colour", "brightness": 100, "rgb": [214, 11, 11], "color_hex": "#D60B0B"},
                    "cama": {"power": True, "mode": "colour", "brightness": 100, "rgb": [214, 11, 11], "color_hex": "#D60B0B"},
                },
            },
            "modo_calido": {
                "name": "Modo cálido",
                "description": "Luz cálida relajante activando diodos de blanco nativos (Monitor 15%, Cama 30%)",
                "actions": {
                    "monitor": {"power": True, "mode": "white", "brightness": 15, "temperature": 0},
                    "cama": {"power": True, "mode": "white", "brightness": 30, "temperature": 0},
                },
            },
            "modo_2022": {
                "name": "Modo 2022",
                "description": "Contraste temático con monitor en azul puro y cama en rojo vibrante",
                "actions": {
                    "monitor": {"power": True, "mode": "colour", "brightness": 100, "rgb": [0, 0, 255], "color_hex": "#0000FF"},
                    "cama": {"power": True, "mode": "colour", "brightness": 100, "rgb": [255, 0, 0], "color_hex": "#FF0000"},
                },
            },
        }

    def find_scene_key(self, query: str) -> Optional[str]:
        """Localiza la clave de una escena por coincidencia exacta o normalizada."""
        clean = query.strip().lower()
        if clean in self.scenes:
            return clean

        normalized = clean.replace(" ", "_")
        if normalized in self.scenes:
            return normalized

        if not normalized.startswith("modo_"):
            with_prefix = f"modo_{normalized}"
            if with_prefix in self.scenes:
                return with_prefix

        # Búsqueda por campo 'name'
        for k, sc in self.scenes.items():
            name = sc.get("name", "").lower()
            if clean in name or name in clean:
                return k

        return None

    def apply_scene(self, scene_key_or_name: str, controller: MagicHomeController) -> Dict[str, Any]:
        """Aplica concurrentemente todas las acciones de la escena."""
        self.reload_scenes()
        key = self.find_scene_key(scene_key_or_name)
        if not key or key not in self.scenes:
            if not scene_key_or_name or "normal" in scene_key_or_name.lower():
                key = self.default_scene
            else:
                return {
                    "success": False,
                    "error": f"Escena '{scene_key_or_name}' no encontrada.",
                    "available_scenes": list(self.scenes.keys()),
                }

        scene = self.scenes[key]
        actions = scene.get("actions", {})
        results: Dict[str, Any] = {}
        all_ok = True

        for target_dev, action in actions.items():
            res = controller.apply_raw_action(target_dev, action)
            results[target_dev] = res
            if not res.get("success", False):
                all_ok = False

        return {
            "success": all_ok,
            "scene_key": key,
            "scene_name": scene.get("name", key),
            "description": scene.get("description", ""),
            "results": results,
        }

    def save_scene(
        self,
        scene_key: str,
        name: str,
        description: str,
        actions: Dict[str, Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Guarda o actualiza una escena de forma atómica en lighting_scenes.json."""
        clean_key = scene_key.strip().lower().replace(" ", "_")
        if not clean_key.startswith("modo_") and clean_key not in ["lectura", "noche", "cine", "fiesta", "estudio"]:
            clean_key = f"modo_{clean_key}"

        # Protección estricta de escenas base del sistema
        if clean_key in PROTECTED_BASE_SCENES:
            logger.warning("Intento de sobrescritura de escena base protegida: %s", clean_key)
            return {
                "success": False,
                "error": f"La escena base '{clean_key}' está protegida por el sistema y no puede ser modificada ni sobrescrita.",
                "protected_scenes": sorted(list(PROTECTED_BASE_SCENES)),
            }

        new_scene: SceneConfig = {
            "name": name.strip() or clean_key.replace("_", " ").title(),
            "description": description.strip() or f"Escena personalizada {clean_key}",
            "actions": actions,
        }

        self.scenes[clean_key] = new_scene

        target_path = self.file_path
        tmp_path = f"{target_path}.tmp"
        payload: ScenesDatabase = {
            "default_scene": self.default_scene,
            "scenes": self.scenes,
        }

        try:
            parent_dir = os.path.dirname(target_path)
            if parent_dir and not os.path.exists(parent_dir):
                os.makedirs(parent_dir, exist_ok=True)

            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())

            os.replace(tmp_path, target_path)
            logger.info("Escena '%s' guardada atómicamente en %s", clean_key, target_path)
            return {
                "success": True,
                "scene_key": clean_key,
                "scene_name": new_scene["name"],
                "description": new_scene["description"],
                "message": f"Escena '{new_scene['name']}' guardada permanentemente.",
            }
        except Exception as e:
            logger.error("Error al persistir escena en %s: %s", target_path, e)
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
            return {"success": False, "error": f"Error de persistencia atómica: {e}"}

    def list_scenes(self) -> List[Dict[str, Any]]:
        """Devuelve el inventario ordenado de escenas disponibles."""
        self.reload_scenes()
        output = []
        for key, sc in self.scenes.items():
            actions_summary = {}
            for dev, act in sc.get("actions", {}).items():
                if not act.get("power", True):
                    actions_summary[dev] = "OFF"
                elif act.get("mode") == "white":
                    actions_summary[dev] = f"Blanco cálido {act.get('brightness', 100)}%"
                else:
                    color = act.get("color_hex") or f"RGB{act.get('rgb', [255, 255, 255])}"
                    actions_summary[dev] = f"Color {color} ({act.get('brightness', 100)}%)"

            output.append({
                "key": key,
                "name": sc.get("name", key),
                "description": sc.get("description", ""),
                "is_default": (key == self.default_scene),
                "is_protected": (key in PROTECTED_BASE_SCENES),
                "summary": actions_summary,
            })
        return output
