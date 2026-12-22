"""
Definición de tipos y estructuras de datos para Magic Home MCP.
"""
from typing import Dict, Any, List, Optional, TypedDict


class DeviceConfig(TypedDict, total=False):
    name: str
    ip: str
    port: int
    model: str
    mac: str


class DevicesDatabase(TypedDict, total=False):
    devices: Dict[str, DeviceConfig]


class SceneAction(TypedDict, total=False):
    power: bool
    mode: str  # "colour", "white", "custom"
    brightness: int  # 0 a 100
    temperature: int  # 0 a 1000 (o escala nativa)
    rgb: List[int]  # [r, g, b]
    color_hex: str  # "#RRGGBB"


class SceneConfig(TypedDict):
    name: str
    description: str
    actions: Dict[str, SceneAction]


class ScenesDatabase(TypedDict):
    default_scene: str
    scenes: Dict[str, SceneConfig]


class DeviceRuntimeStatus(TypedDict, total=False):
    device: str
    name: str
    ip: str
    online: bool
    is_on: bool
    rgb: List[int]
    warm_white: int
    color_mode: str
    error: Optional[str]
