"""
Servidor MCP para Iluminación Local Magic Home / FluxLED (Zengge TCP 5577).
Compatible con la especificación Model Context Protocol (MCP) sobre transporte stdio.
"""
import logging
import sys
from typing import Any, Dict, List, Optional

try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:
    from mcp.server.fastmcp import FastMCP

from .controller import MagicHomeController
from .scenes import ScenesManager

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("magichome_mcp.server")

mcp = FastMCP("magichome-lighting")

controller = MagicHomeController()
scenes_manager = ScenesManager()


# ============================================================================
# HERRAMIENTAS PRINCIPALES (light_...)
# ============================================================================

@mcp.tool()
def light_set_power(device: str, power: bool) -> Dict[str, Any]:
    """
    Enciende o apaga uno o todos los dispositivos de iluminación física.

    Args:
        device: Clave exacta del dispositivo registrado en lighting_devices.json o 'all' (para todas las luces a la vez).
        power: True para encender, False para apagar.
    """
    logger.info("light_set_power invocado: device=%s, power=%s", device, power)
    return controller.set_power(device, power)


@mcp.tool()
def light_set_brightness(device: str, brightness: int) -> Dict[str, Any]:
    """
    Ajusta el nivel de brillo de una luz individual o de todas colectivamente.

    Args:
        device: Clave exacta del dispositivo registrado en lighting_devices.json o 'all'.
        brightness: Porcentaje entero de 0 a 100.
    """
    logger.info("light_set_brightness invocado: device=%s, brightness=%d", device, brightness)
    return controller.set_brightness(device, brightness)


@mcp.tool()
def light_set_color(
    device: str,
    color_hex: Optional[str] = None,
    rgb: Optional[List[int]] = None,
    brightness: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Ajusta el color cromático de uno o todos los focos mediante código hexadecimal o tupla RGB.

    Args:
        device: Clave exacta del dispositivo registrado en lighting_devices.json o 'all'.
        color_hex: Color en formato '#RRGGBB' o 'RRGGBB' (ej. '#FF0000' para rojo).
        rgb: Lista de tres enteros [R, G, B] con valores de 0 a 255.
        brightness: Nivel de brillo porcentual opcional (0 a 100).
    """
    logger.info("light_set_color invocado: device=%s, hex=%s, rgb=%s, bright=%s", device, color_hex, rgb, brightness)
    return controller.set_color(device, color_hex=color_hex, rgb=rgb, brightness=brightness)


@mcp.tool()
def light_set_warm_white(device: str, brightness: int = 100) -> Dict[str, Any]:
    """
    Activa exclusivamente los diodos nativos de luz blanca cálida de los dispositivos,
    apagando los emisores de color RGB para un descanso visual puro.

    Args:
        device: Clave exacta del dispositivo registrado en lighting_devices.json o 'all'.
        brightness: Porcentaje de brillo de blanco cálido (0 a 100).
    """
    logger.info("light_set_warm_white invocado: device=%s, brightness=%d", device, brightness)
    return controller.set_warm_white(device, brightness=brightness)


@mcp.tool()
def light_apply_scene(scene_key: str) -> Dict[str, Any]:
    """
    Aplica una escena o preset ambiental simultáneamente sobre todas las luces.

    Args:
        scene_key: Clave o nombre de la escena (ej. 'modo_normal', 'modo_akai', 'modo_calido', 'modo_2022').
    """
    logger.info("light_apply_scene invocado: scene_key=%s", scene_key)
    return scenes_manager.apply_scene(scene_key, controller)


@mcp.tool()
def light_save_scene(
    scene_key: str,
    name: str,
    description: str,
    actions: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Crea o memoriza permanentemente una nueva escena en lighting_scenes.json.
    Las 4 escenas base (modo_normal, modo_akai, modo_calido, modo_2022) están protegidas.

    Args:
        scene_key: Identificador único de la escena (ej. 'modo_lectura').
        name: Nombre legible de la escena (ej. 'Modo lectura').
        description: Breve explicación del ambiente.
        actions: Diccionario mapeando claves de lighting_devices.json a estados {'<device_key>': {...}}.
    """
    logger.info("light_save_scene invocado: key=%s, name=%s", scene_key, name)
    return scenes_manager.save_scene(scene_key, name, description, actions)


@mcp.tool()
def light_list_scenes() -> Dict[str, Any]:
    """
    Devuelve el catálogo completo de escenas de iluminación disponibles.
    """
    scenes = scenes_manager.list_scenes()
    return {"success": True, "count": len(scenes), "scenes": scenes}


@mcp.tool()
def light_get_status(device: str = "all") -> Dict[str, Any]:
    """
    Consulta el estado de conexión, encendido, color y brillo actual de los dispositivos físicos.

    Args:
        device: Clave exacta del dispositivo registrado en lighting_devices.json o 'all'.
    """
    return controller.get_status(device)


# ============================================================================
# ALIASES COMPATIBLES (tuya_...)
# ============================================================================

@mcp.tool()
def tuya_set_power(device: str, power: bool) -> Dict[str, Any]:
    """Alias compatible: Enciende o apaga uno o todos los dispositivos."""
    return light_set_power(device, power)


@mcp.tool()
def tuya_set_brightness(device: str, brightness: int) -> Dict[str, Any]:
    """Alias compatible: Ajusta el nivel de brillo de 0 a 100."""
    return light_set_brightness(device, brightness)


@mcp.tool()
def tuya_set_color(
    device: str,
    color_hex: Optional[str] = None,
    rgb: Optional[List[int]] = None,
    brightness: Optional[int] = None,
) -> Dict[str, Any]:
    """Alias compatible: Ajusta el color cromático."""
    return light_set_color(device, color_hex=color_hex, rgb=rgb, brightness=brightness)


@mcp.tool()
def tuya_set_white_temperature(
    device: str,
    temperature: int = 0,
    brightness: Optional[int] = None,
) -> Dict[str, Any]:
    """Alias compatible: Activa luz blanca cálida nativa."""
    bright = brightness if brightness is not None else 100
    return light_set_warm_white(device, brightness=bright)


@mcp.tool()
def tuya_apply_scene(scene_key: str) -> Dict[str, Any]:
    """Alias compatible: Aplica una escena predefinida."""
    return light_apply_scene(scene_key)


@mcp.tool()
def tuya_save_scene(
    scene_key: str,
    name: str,
    description: str,
    actions: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """Alias compatible: Memoriza una nueva escena."""
    return light_save_scene(scene_key, name, description, actions)


@mcp.tool()
def tuya_list_scenes() -> Dict[str, Any]:
    """Alias compatible: Lista las escenas disponibles."""
    return light_list_scenes()


@mcp.tool()
def tuya_get_status(device: str = "all") -> Dict[str, Any]:
    """Alias compatible: Consulta el estado en tiempo real."""
    return light_get_status(device)


if __name__ == "__main__":
    mcp.run()
