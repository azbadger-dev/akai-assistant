"""
Controlador de hardware Magic Home / Zengge (FluxLED) sobre TCP 5577.
Utiliza AIOWifiLedBulb para manejo asíncrono robusto de sockets, tiempos de transición y sincronización de estado.
"""
import asyncio
import concurrent.futures
import json
import logging
import os
import threading
from typing import Any, Dict, List, Optional, Tuple

from flux_led.aio import AIOWifiLedBulb
from flux_led import utils

from .types import DeviceConfig, DeviceRuntimeStatus

logger = logging.getLogger("magichome_mcp.controller")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")


def hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    clean = hex_str.strip().lstrip("#")
    if len(clean) == 3:
        clean = "".join([c * 2 for c in clean])
    if len(clean) != 6:
        raise ValueError(f"Formato hexadecimal de color inválido: '{hex_str}'")
    r = int(clean[0:2], 16)
    g = int(clean[2:4], 16)
    b = int(clean[4:6], 16)
    return (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))


def clamp(val: float, min_val: float, max_val: float) -> float:
    return max(min_val, min(max_val, val))


class MagicHomeController:
    """
    Controlador de alta fidelidad para bombillas Magic Home / Zengge locales.
    """

    def __init__(self, config_path: Optional[str] = None):
        if config_path:
            self.config_path = config_path
        else:
            self.config_path = os.environ.get(
                "LIGHTING_DEVICES_CONFIG",
                os.path.join(os.path.dirname(os.path.dirname(__file__)), "lighting_devices.json"),
            )
        self.devices: Dict[str, DeviceConfig] = {}
        self._locks: Dict[str, threading.Lock] = {}
        self.reload_config()

    def reload_config(self) -> bool:
        resolved = os.path.abspath(self.config_path)
        if not os.path.exists(resolved):
            logger.warning("Archivo de dispositivos no encontrado en %s, usando configuración predeterminada", resolved)
            self._load_default_devices()
            return False

        try:
            with open(resolved, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.devices = data.get("devices", {})
            for dev_key in self.devices:
                if dev_key not in self._locks:
                    self._locks[dev_key] = threading.Lock()
            logger.info("Cargados %d dispositivos Magic Home desde %s", len(self.devices), resolved)
            return True
        except Exception as e:
            logger.error("Error al cargar dispositivos desde %s: %s", resolved, e)
            self._load_default_devices()
            return False

    def _load_default_devices(self) -> None:
        self.devices = {}

    def _no_devices_guard(self) -> Optional[Dict[str, Any]]:
        if not self.devices:
            return {
                "success": False,
                "error": "No hay dispositivos de iluminación configurados en lighting_devices.json.",
                "available": [],
            }
        return None

    def _get_target_keys(self, device: str) -> List[str]:
        dev_clean = device.strip().lower()
        if dev_clean in ["all", "todas", "luces", "todas las luces", "ambas"]:
            return list(self.devices.keys())
        if dev_clean in self.devices:
            return [dev_clean]
        for key, conf in self.devices.items():
            name = conf.get("name", "").lower()
            if dev_clean in key or dev_clean in name or key in dev_clean:
                return [key]
        return []

    async def _async_bulb_op(self, ip: str, op_name: str, **kwargs) -> Dict[str, Any]:
        bulb = AIOWifiLedBulb(ip, timeout=3.0)
        try:
            await bulb.async_setup(lambda: None)
            await bulb.async_update()

            if op_name == "power":
                power = kwargs.get("power", True)
                if power:
                    await bulb.async_turn_on()
                else:
                    await bulb.async_turn_off()
                await bulb.async_update()
                return {"success": True, "power": bulb.is_on}

            elif op_name == "color":
                r = kwargs.get("r", 255)
                g = kwargs.get("g", 255)
                b = kwargs.get("b", 255)
                await bulb.async_turn_on()
                await bulb.async_set_levels(r, g, b, persist=True)
                await bulb.async_update()
                return {"success": True, "rgb": list(bulb.getRgb()), "power": bulb.is_on}

            elif op_name == "warm_white":
                level = kwargs.get("level", 100)
                byte_val = utils.percentToByte(level)
                await bulb.async_turn_on()
                await bulb.async_set_levels(w=byte_val, persist=True)
                await bulb.async_update()
                return {"success": True, "warm_white": level, "power": bulb.is_on}

            elif op_name == "brightness":
                brightness = kwargs.get("brightness", 100)
                if brightness == 0:
                    await bulb.async_turn_off()
                else:
                    curr_rgb = bulb.getRgb()
                    if bulb.color_mode == "CCT" or (bulb.white_active and not bulb.color_active):
                        byte_val = utils.percentToByte(brightness)
                        await bulb.async_set_levels(w=byte_val, persist=True)
                    else:
                        max_c = max(curr_rgb) if max(curr_rgb) > 0 else 255
                        factor = (brightness / 100.0) * (255.0 / max_c)
                        nr = int(clamp(curr_rgb[0] * factor, 0, 255))
                        ng = int(clamp(curr_rgb[1] * factor, 0, 255))
                        nb = int(clamp(curr_rgb[2] * factor, 0, 255))
                        if nr == 0 and ng == 0 and nb == 0:
                            nr = int(255 * (brightness / 100.0))
                        await bulb.async_set_levels(nr, ng, nb, persist=True)
                    await bulb.async_turn_on()
                await bulb.async_update()
                return {"success": True, "brightness": brightness, "power": bulb.is_on}

            elif op_name == "status":
                await bulb.async_update()
                return {
                    "online": True,
                    "is_on": bulb.is_on,
                    "rgb": list(bulb.getRgb()),
                    "warm_white": bulb.getWarmWhite255(),
                    "color_mode": str(bulb.color_mode),
                }

            return {"success": False, "error": f"Operación desconocida: {op_name}"}
        except Exception as e:
            logger.error("Error en socket con %s (%s): %s", ip, op_name, e)
            return {"success": False, "error": str(e), "online": False}
        finally:
            try:
                await bulb.async_stop()
            except Exception:
                pass

    def _run_sync(self, coroutine):
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        if loop.is_running():
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(asyncio.run, coroutine).result()
        else:
            return loop.run_until_complete(coroutine)

    def set_power(self, device: str, power: bool) -> Dict[str, Any]:
        guard = self._no_devices_guard()
        if guard is not None:
            return guard
        targets = self._get_target_keys(device)
        if not targets:
            return {"success": False, "error": f"Dispositivo '{device}' no reconocido.", "available": list(self.devices.keys())}

        async def _all_power():
            tasks = []
            for t in targets:
                ip = self.devices[t]["ip"]
                tasks.append(self._async_bulb_op(ip, "power", power=power))
            return await asyncio.gather(*tasks)

        res_list = self._run_sync(_all_power())
        results = {}
        all_ok = True
        for t, res in zip(targets, res_list):
            results[t] = res
            if not res.get("success", False):
                all_ok = False

        if len(targets) == 1:
            return results[targets[0]]
        return {"success": all_ok, "device": "all", "power": power, "results": results}

    def set_brightness(self, device: str, brightness: int) -> Dict[str, Any]:
        guard = self._no_devices_guard()
        if guard is not None:
            return guard
        brightness = int(clamp(brightness, 0, 100))
        targets = self._get_target_keys(device)
        if not targets:
            return {"success": False, "error": f"Dispositivo '{device}' no reconocido.", "available": list(self.devices.keys())}

        async def _all_bright():
            tasks = []
            for t in targets:
                ip = self.devices[t]["ip"]
                tasks.append(self._async_bulb_op(ip, "brightness", brightness=brightness))
            return await asyncio.gather(*tasks)

        res_list = self._run_sync(_all_bright())
        results = {}
        all_ok = True
        for t, res in zip(targets, res_list):
            results[t] = res
            if not res.get("success", False):
                all_ok = False

        if len(targets) == 1:
            return results[targets[0]]
        return {"success": all_ok, "device": "all", "brightness": brightness, "results": results}

    def set_color(
        self,
        device: str,
        color_hex: Optional[str] = None,
        rgb: Optional[List[int]] = None,
        brightness: Optional[int] = None,
    ) -> Dict[str, Any]:
        guard = self._no_devices_guard()
        if guard is not None:
            return guard
        if color_hex:
            r, g, b = hex_to_rgb(color_hex)
        elif rgb and len(rgb) >= 3:
            r = int(clamp(rgb[0], 0, 255))
            g = int(clamp(rgb[1], 0, 255))
            b = int(clamp(rgb[2], 0, 255))
        else:
            return {"success": False, "error": "Debe especificarse 'color_hex' o 'rgb'."}

        if brightness is not None:
            factor = clamp(brightness, 0, 100) / 100.0
            r = int(r * factor)
            g = int(g * factor)
            b = int(b * factor)

        targets = self._get_target_keys(device)
        if not targets:
            return {"success": False, "error": f"Dispositivo '{device}' no reconocido.", "available": list(self.devices.keys())}

        async def _all_color():
            tasks = []
            for t in targets:
                ip = self.devices[t]["ip"]
                tasks.append(self._async_bulb_op(ip, "color", r=r, g=g, b=b))
            return await asyncio.gather(*tasks)

        res_list = self._run_sync(_all_color())
        results = {}
        all_ok = True
        for t, res in zip(targets, res_list):
            results[t] = res
            if not res.get("success", False):
                all_ok = False

        if len(targets) == 1:
            return results[targets[0]]
        return {"success": all_ok, "device": "all", "rgb": [r, g, b], "results": results}

    def set_warm_white(self, device: str, brightness: int = 100) -> Dict[str, Any]:
        guard = self._no_devices_guard()
        if guard is not None:
            return guard
        brightness = int(clamp(brightness, 0, 100))
        targets = self._get_target_keys(device)
        if not targets:
            return {"success": False, "error": f"Dispositivo '{device}' no reconocido.", "available": list(self.devices.keys())}

        async def _all_warm():
            tasks = []
            for t in targets:
                ip = self.devices[t]["ip"]
                tasks.append(self._async_bulb_op(ip, "warm_white", level=brightness))
            return await asyncio.gather(*tasks)

        res_list = self._run_sync(_all_warm())
        results = {}
        all_ok = True
        for t, res in zip(targets, res_list):
            results[t] = res
            if not res.get("success", False):
                all_ok = False

        if len(targets) == 1:
            return results[targets[0]]
        return {"success": all_ok, "device": "all", "warm_white": brightness, "results": results}

    def get_status(self, device: str = "all") -> Dict[str, Any]:
        guard = self._no_devices_guard()
        if guard is not None:
            return guard
        targets = self._get_target_keys(device)
        if not targets:
            return {"success": False, "error": f"Dispositivo '{device}' no reconocido.", "available": list(self.devices.keys())}

        async def _all_status():
            tasks = []
            for t in targets:
                ip = self.devices[t]["ip"]
                tasks.append(self._async_bulb_op(ip, "status"))
            return await asyncio.gather(*tasks)

        res_list = self._run_sync(_all_status())
        statuses = {}
        all_online = True
        for t, res in zip(targets, res_list):
            conf = self.devices[t]
            res["device"] = t
            res["name"] = conf.get("name", t)
            res["ip"] = conf.get("ip")
            statuses[t] = res
            if not res.get("online", False):
                all_online = False

        if len(targets) == 1:
            first = list(statuses.values())[0]
            return {"success": first.get("online", False), "status": first}
        return {"success": all_online, "statuses": statuses}

    def apply_raw_action(self, device: str, action: Dict[str, Any]) -> Dict[str, Any]:
        power = action.get("power", True)
        if not power:
            return self.set_power(device, False)

        mode = action.get("mode", "colour")
        brightness = action.get("brightness", 100)

        if mode == "white" or "warm" in mode:
            return self.set_warm_white(device, brightness=brightness)

        color_hex = action.get("color_hex")
        rgb = action.get("rgb")
        if color_hex or rgb:
            return self.set_color(device, color_hex=color_hex, rgb=rgb, brightness=brightness)

        return self.set_power(device, True)
