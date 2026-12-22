#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
display_control.py — Control nativo de brillo (DDC/CI + fallback WMI) y apagado
de pantallas en Windows 11 mediante ctypes Win32 y subprocesos desacoplados.
Pertenece a la Skill 'akai-os-control' (Spec 033).
"""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import json
import subprocess
import sys
import time
from typing import Any, Callable, Optional

CREATE_NO_WINDOW = 0x08000000
HWND_BROADCAST = 0xFFFF
WM_SYSCOMMAND = 0x0112
SC_MONITORPOWER = 0xF170
MONITOR_POWER_OFF = 2
SMTO_ABORTIFHUNG = 0x0002
MONITORINFOF_PRIMARY = 1
WMI_TIMEOUT_SECONDS = 4
MIN_DELAY_SECONDS = 0.0
MAX_DELAY_SECONDS = 10.0
DEFAULT_POWER_OFF_DELAY = 0.5


class RECT(ctypes.Structure):
    _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                ("right", wintypes.LONG), ("bottom", wintypes.LONG)]


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", RECT), ("rcWork", RECT),
                ("dwFlags", wintypes.DWORD), ("szDevice", ctypes.c_wchar * 32)]


class PHYSICAL_MONITOR(ctypes.Structure):
    _fields_ = [("hPhysicalMonitor", wintypes.HANDLE),
                ("szPhysicalMonitorDescription", ctypes.c_wchar * 128)]


class JsonArgumentParser(argparse.ArgumentParser):
    """ArgumentParser que lanza ValueError en lugar de imprimir a stderr y salir."""

    def error(self, message: str) -> None:  # type: ignore[override]
        raise ValueError(message)


def clamp_percentage(value: int) -> int:
    """Acota un valor de brillo al rango porcentual [0, 100]."""
    return max(0, min(100, int(value)))


def clamp_delay(delay: float) -> float:
    """Acota el retardo de apagado al rango [0.0, 10.0] segundos."""
    return round(max(MIN_DELAY_SECONDS, min(MAX_DELAY_SECONDS, float(delay))), 3)


def raw_to_percent(raw_current: int, raw_min: int, raw_max: int) -> int:
    """Convierte un valor hardware [raw_min, raw_max] a porcentaje [0, 100]."""
    if raw_max <= raw_min:
        return 0
    pct = round(((raw_current - raw_min) / (raw_max - raw_min)) * 100.0)
    return clamp_percentage(int(pct))


def percent_to_raw(percent: int, raw_min: int, raw_max: int) -> int:
    """Escala un porcentaje [0, 100] al rango físico [raw_min, raw_max]."""
    pct = clamp_percentage(percent)
    if raw_max <= raw_min:
        return int(raw_min)
    return int(round(raw_min + (pct / 100.0) * (raw_max - raw_min)))


def sort_monitors_primary_first(monitors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ordena monitores: primario = 1, secundarios por (left, top)."""
    ordered = sorted(
        monitors,
        key=lambda m: (
            0 if m.get("primary") else 1,
            int(m.get("bounds", {}).get("left", 0)),
            int(m.get("bounds", {}).get("top", 0)),
        ),
    )
    return [{**mon, "index": idx} for idx, mon in enumerate(ordered, start=1)]


def _invalid_monitor_error(target: str, available: list[int]) -> dict[str, Any]:
    return {
        "status": "error", "available_monitors": available,
        "message": f"Selector de monitor inválido '{target}'. Monitores disponibles: {available or 'ninguno'}.",
    }


def select_target_monitors(
    monitors: list[dict[str, Any]], target: str
) -> tuple[list[dict[str, Any]], Optional[dict[str, Any]]]:
    """Resuelve --monitor ('all', 'primary', o '1'..'N') sobre la lista ordenada."""
    normalized = str(target or "all").strip().lower()
    available = [int(m["index"]) for m in monitors]
    if normalized == "all":
        return list(monitors), None
    if normalized == "primary":
        prim = [m for m in monitors if m.get("primary")]
        return (prim, None) if prim else ((monitors[:1], None) if monitors else ([], None))
    try:
        idx = int(normalized)
    except ValueError:
        return [], _invalid_monitor_error(target, available)
    if idx < 1 or idx > len(monitors):
        return [], _invalid_monitor_error(target, available)
    matched = [m for m in monitors if int(m.get("index", 0)) == idx]
    return (matched, None) if matched else ([], _invalid_monitor_error(target, available))


_WIN32_LOCK_CACHE: dict[str, Any] = {}


def _get_user32() -> Any:
    """Retorna una instancia privada de `user32` aislada de `ctypes.windll.user32` (core.py)."""
    cached = _WIN32_LOCK_CACHE.get("user32")
    if cached is not None:
        return cached
    dll = ctypes.WinDLL("user32", use_last_error=True)
    dll.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.POINTER(RECT), ctypes.c_void_p, wintypes.LPARAM]
    dll.EnumDisplayMonitors.restype = wintypes.BOOL
    dll.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFOEXW)]
    dll.GetMonitorInfoW.restype = wintypes.BOOL
    _WIN32_LOCK_CACHE["user32"] = dll
    return dll


def _get_dxva2() -> Any:
    """Retorna una instancia privada de `dxva2` con firmas 64-bit explícitas."""
    cached = _WIN32_LOCK_CACHE.get("dxva2")
    if cached is not None:
        return cached
    dll = ctypes.WinDLL("dxva2", use_last_error=True)
    dll.GetNumberOfPhysicalMonitorsFromHMONITOR.argtypes = [wintypes.HMONITOR, ctypes.POINTER(wintypes.DWORD)]
    dll.GetNumberOfPhysicalMonitorsFromHMONITOR.restype = wintypes.BOOL
    dll.GetPhysicalMonitorsFromHMONITOR.argtypes = [
        wintypes.HMONITOR, wintypes.DWORD, ctypes.POINTER(PHYSICAL_MONITOR),
    ]
    dll.GetPhysicalMonitorsFromHMONITOR.restype = wintypes.BOOL
    dll.GetMonitorBrightness.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD),
    ]
    dll.GetMonitorBrightness.restype = wintypes.BOOL
    dll.SetMonitorBrightness.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    dll.SetMonitorBrightness.restype = wintypes.BOOL
    dll.DestroyPhysicalMonitors.argtypes = [wintypes.DWORD, ctypes.POINTER(PHYSICAL_MONITOR)]
    dll.DestroyPhysicalMonitors.restype = wintypes.BOOL
    _WIN32_LOCK_CACHE["dxva2"] = dll
    return dll


def _with_physical_monitor(
    h_monitor: int, callback: Callable[[Any, wintypes.HANDLE, str], Any]
) -> Any:
    """Abre handles físicos DDC/CI, ejecuta callback y destruye handles en finally."""
    dxva2 = _get_dxva2()
    count = wintypes.DWORD(0)
    if not dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(h_monitor, ctypes.byref(count)) or count.value == 0:
        return None
    phys_arr = (PHYSICAL_MONITOR * count.value)()
    if not dxva2.GetPhysicalMonitorsFromHMONITOR(h_monitor, count, phys_arr):
        return None
    try:
        desc = phys_arr[0].szPhysicalMonitorDescription.strip()
        return callback(dxva2, phys_arr[0].hPhysicalMonitor, desc)
    finally:
        dxva2.DestroyPhysicalMonitors(count, phys_arr)


def _read_ddc_monitor_entry(h_monitor: int, info: MONITORINFOEXW) -> dict[str, Any]:
    """Consulta brillo DDC/CI de un HMONITOR liberando handles en finally."""
    entry: dict[str, Any] = {
        "name": info.szDevice.replace("\\\\.\\", "") or "Monitor",
        "device": info.szDevice,
        "primary": bool(info.dwFlags & MONITORINFOF_PRIMARY),
        "bounds": {
            "left": int(info.rcMonitor.left), "top": int(info.rcMonitor.top),
            "right": int(info.rcMonitor.right), "bottom": int(info.rcMonitor.bottom),
        },
        "supported": False, "backend": "ddc_ci", "reason": "ddc_ci_unsupported",
    }

    def _query(dxva2: Any, h_phys: wintypes.HANDLE, desc: str) -> None:
        if desc:
            entry["name"] = desc
        min_b, cur_b, max_b = wintypes.DWORD(0), wintypes.DWORD(0), wintypes.DWORD(0)
        if dxva2.GetMonitorBrightness(h_phys, ctypes.byref(min_b), ctypes.byref(cur_b), ctypes.byref(max_b)) and max_b.value > min_b.value:
            entry["supported"] = True
            entry.pop("reason", None)
            entry.update({
                "raw_min": int(min_b.value), "raw_current": int(cur_b.value),
                "raw_max": int(max_b.value),
                "brightness": raw_to_percent(cur_b.value, min_b.value, max_b.value),
            })

    _with_physical_monitor(h_monitor, _query)
    return entry


def enumerate_ddc_monitors() -> list[dict[str, Any]]:
    """Enumera todos los monitores vía Win32 y consulta su soporte DDC/CI."""
    user32 = _get_user32()
    raw_entries: list[dict[str, Any]] = []
    enum_proc_type = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(RECT), wintypes.LPARAM
    )

    def _callback(h_mon: int, _hdc: int, _rect: Any, _data: int) -> bool:
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)
        if user32.GetMonitorInfoW(h_mon, ctypes.byref(info)):
            entry = _read_ddc_monitor_entry(h_mon, info)
            entry["_hmonitor"] = int(h_mon)
            raw_entries.append(entry)
        return True

    enum_proc = enum_proc_type(_callback)
    user32.EnumDisplayMonitors(0, None, enum_proc, 0)
    return sort_monitors_primary_first(raw_entries)


def set_ddc_brightness(monitor: dict[str, Any], target_percent: int) -> bool:
    """Aplica brillo DDC/CI a un monitor por su HMONITOR liberando en finally."""
    h_mon = monitor.get("_hmonitor")
    if not h_mon:
        return False
    raw_val = percent_to_raw(
        target_percent, int(monitor.get("raw_min", 0)), int(monitor.get("raw_max", 100))
    )
    res = _with_physical_monitor(
        int(h_mon),
        lambda dxva2, h_phys, _desc: bool(dxva2.SetMonitorBrightness(h_phys, raw_val)),
    )
    return bool(res)


def _run_hidden_powershell(ps_cmd: str) -> Optional[str]:
    """Ejecuta PowerShell oculto sin ventanas CMD ni bloqueo en stdin."""
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True, text=True, stdin=subprocess.DEVNULL,
            timeout=WMI_TIMEOUT_SECONDS, creationflags=CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout.strip() if proc.returncode == 0 else None


def query_wmi_monitors() -> list[dict[str, Any]]:
    """Consulta brillo WMI en subproceso oculto (CREATE_NO_WINDOW, timeout=4s)."""
    ps_cmd = (
        "Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness "
        "| Select-Object InstanceName,CurrentBrightness | ConvertTo-Json -Compress"
    )
    out = _run_hidden_powershell(ps_cmd)
    if not out:
        return []
    try:
        parsed = json.loads(out)
    except json.JSONDecodeError:
        return []
    items = [parsed] if isinstance(parsed, dict) else parsed
    if not isinstance(items, list):
        return []
    result: list[dict[str, Any]] = []
    for idx, item in enumerate(items, start=1):
        if isinstance(item, dict) and "CurrentBrightness" in item:
            cur = clamp_percentage(int(item["CurrentBrightness"]))
            result.append({
                "index": idx, "name": str(item.get("InstanceName") or "Internal WMI Display"),
                "primary": idx == 1, "bounds": {"left": 0, "top": 0, "right": 0, "bottom": 0},
                "supported": True, "backend": "wmi", "brightness": cur,
                "raw_min": 0, "raw_current": cur, "raw_max": 100,
            })
    return result


def set_wmi_brightness(_monitor: dict[str, Any], target_percent: int) -> bool:
    """Ajusta brillo vía WmiMonitorBrightnessMethods en subproceso oculto."""
    val = clamp_percentage(target_percent)
    ps_cmd = (
        "$m = Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods; "
        f"if ($m) {{ $m | Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{{Timeout=1; Brightness={val}}} | Out-Null; 'OK' }}"
    )
    out = _run_hidden_powershell(ps_cmd)
    return bool(out and "OK" in out)


def _merge_wmi_with_win32(
    ddc_monitors: list[dict[str, Any]], wmi_monitors: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    if not ddc_monitors:
        return wmi_monitors
    merged = [dict(m) for m in ddc_monitors]
    wmi_primary = wmi_monitors[0]
    idx = next((i for i, m in enumerate(merged) if m.get("primary")), 0)
    merged[idx].update({
        "supported": True, "backend": "wmi", "brightness": wmi_primary["brightness"],
        "raw_min": 0, "raw_current": wmi_primary["raw_current"], "raw_max": 100,
    })
    merged[idx].pop("reason", None)
    return merged


def discover_monitors(
    ddc_fn: Callable[[], list[dict[str, Any]]] = enumerate_ddc_monitors,
    wmi_fn: Callable[[], list[dict[str, Any]]] = query_wmi_monitors,
) -> tuple[list[dict[str, Any]], str]:
    """Descubre monitores por DDC/CI y activa respaldo WMI si 0 son compatibles."""
    ddc_monitors = sort_monitors_primary_first(ddc_fn())
    if any(m.get("supported") for m in ddc_monitors):
        return ddc_monitors, "ddc_ci"
    wmi_monitors = wmi_fn()
    if wmi_monitors:
        return sort_monitors_primary_first(_merge_wmi_with_win32(ddc_monitors, wmi_monitors)), "wmi"
    return ddc_monitors, "none"


def _public_monitor_view(mon: dict[str, Any]) -> dict[str, Any]:
    """Elimina claves internas (_hmonitor, device) antes de serializar a JSON."""
    keys = ("index", "name", "primary", "bounds", "supported", "backend",
            "brightness", "raw_min", "raw_current", "raw_max", "reason")
    return {k: mon[k] for k in keys if k in mon}


def handle_list_or_get(
    action: str,
    target: str,
    ddc_fn: Callable[[], list[dict[str, Any]]] = enumerate_ddc_monitors,
    wmi_fn: Callable[[], list[dict[str, Any]]] = query_wmi_monitors,
) -> dict[str, Any]:
    """Ejecuta --action list o --action get y construye la respuesta JSON."""
    monitors, backend = discover_monitors(ddc_fn=ddc_fn, wmi_fn=wmi_fn)
    selected, err = select_target_monitors(monitors, target)
    if err is not None:
        err["action"] = action
        return err
    supported_count = sum(1 for m in selected if m.get("supported"))
    status = "ok" if supported_count > 0 else "unsupported"
    msg = (
        f"Se detectaron {len(selected)} monitores ({supported_count} compatibles con control de brillo)."
        if status == "ok"
        else "Ningún monitor seleccionado es compatible con control de brillo por hardware ni WMI."
    )
    return {
        "status": status, "action": action, "backend": backend,
        "monitor_count": len(selected),
        "monitors": [_public_monitor_view(m) for m in selected],
        "message": msg,
    }


def _apply_brightness_batch(
    selected: list[dict[str, Any]], action: str, value: Optional[int], delta: Optional[int],
    set_ddc_fn: Callable[[dict[str, Any], int], bool],
    set_wmi_fn: Callable[[dict[str, Any], int], bool],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    updated, unsupported, failed = [], [], []
    for mon in selected:
        base = {"index": mon["index"], "name": mon["name"], "primary": mon["primary"]}
        if not mon.get("supported"):
            unsupported.append({**base, "reason": mon.get("reason", "ddc_ci_unsupported")})
            continue
        prev = int(mon.get("brightness", 0))
        target_pct = clamp_percentage(value if action == "set" else prev + int(delta or 0))
        setter = set_wmi_fn if mon.get("backend") == "wmi" else set_ddc_fn
        if setter(mon, target_pct):
            updated.append({**base, "previous": prev, "brightness": target_pct, "backend": mon.get("backend", "ddc_ci")})
        else:
            failed.append({**base, "reason": "set_brightness_failed"})
    return updated, unsupported, failed


def _build_change_response(
    action: str, target: str, value: Optional[int], delta: Optional[int],
    updated: list[dict[str, Any]], unsupported: list[dict[str, Any]], failed: list[dict[str, Any]],
) -> dict[str, Any]:
    if updated and not unsupported and not failed:
        status, msg = "ok", f"Brillo ajustado en {len(updated)} monitor(es)."
    elif updated:
        status = "partial"
        msg = f"Brillo ajustado en {len(updated)} monitor(es) ({len(unsupported) + len(failed)} sin aplicar)."
    elif failed:
        status, msg = "error", "Falló la escritura de brillo en los monitores compatibles."
    else:
        status, msg = "unsupported", "Ningún monitor seleccionado soporta control de brillo por hardware ni WMI."
    payload: dict[str, Any] = {
        "status": status, "action": action, "target": target,
        "updated": updated, "unsupported": unsupported, "failed": failed, "message": msg,
    }
    if action == "set" and value is not None:
        payload["requested_value"] = clamp_percentage(value)
    if action == "adjust" and delta is not None:
        payload["requested_delta"] = int(delta)
    return payload


def handle_set_or_adjust(
    action: str, target: str, value: Optional[int], delta: Optional[int],
    ddc_fn: Callable[[], list[dict[str, Any]]] = enumerate_ddc_monitors,
    wmi_fn: Callable[[], list[dict[str, Any]]] = query_wmi_monitors,
    set_ddc_fn: Callable[[dict[str, Any], int], bool] = set_ddc_brightness,
    set_wmi_fn: Callable[[dict[str, Any], int], bool] = set_wmi_brightness,
) -> dict[str, Any]:
    """Ejecuta --action set o --action adjust sobre los monitores seleccionados."""
    if action == "set" and value is None:
        return {"status": "error", "action": action, "message": "Falta --value para --action set."}
    if action == "adjust" and delta is None:
        return {"status": "error", "action": action, "message": "Falta --delta para --action adjust."}
    monitors, _ = discover_monitors(ddc_fn=ddc_fn, wmi_fn=wmi_fn)
    selected, err = select_target_monitors(monitors, target)
    if err is not None:
        err["action"] = action
        return err
    updated, unsupported, failed = _apply_brightness_batch(selected, action, value, delta, set_ddc_fn, set_wmi_fn)
    return _build_change_response(action, target, value, delta, updated, unsupported, failed)


def _send_monitor_power_off() -> bool:
    """Envía SC_MONITORPOWER=2 seguro para 64-bit con fallback PostMessageW."""
    user32 = ctypes.windll.user32
    user32.SendMessageTimeoutW.argtypes = [
        wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
        wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t),
    ]
    user32.SendMessageTimeoutW.restype = ctypes.c_ssize_t
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    res = ctypes.c_size_t(0)
    ok = user32.SendMessageTimeoutW(
        HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER, MONITOR_POWER_OFF,
        SMTO_ABORTIFHUNG, 2000, ctypes.byref(res),
    )
    if not ok:
        ok = user32.PostMessageW(HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER, MONITOR_POWER_OFF)
    return bool(ok)


def handle_power_off(
    delay: float = DEFAULT_POWER_OFF_DELAY,
    dry_run: bool = False,
    sleep_fn: Callable[[float], None] = time.sleep,
    power_off_fn: Callable[[], bool] = _send_monitor_power_off,
) -> dict[str, Any]:
    """Apaga pantallas de forma síncrona en proceso tras un retardo acotado."""
    clamped = clamp_delay(delay)
    if dry_run:
        return {
            "status": "ok", "action": "power-off", "delay_seconds": clamped,
            "dry_run": True, "executed": False,
            "message": f"Simulación (dry-run): se apagarían las pantallas tras {clamped} segundos.",
        }
    if clamped > 0.0:
        sleep_fn(clamped)
    ok = bool(power_off_fn())
    return {
        "status": "ok" if ok else "error",
        "action": "power-off",
        "delay_seconds": clamped,
        "dry_run": False,
        "executed": ok,
        "message": (
            f"Pantallas apagadas tras {clamped} segundos."
            if ok
            else "No se pudo enviar la señal Win32 para apagar las pantallas."
        ),
    }


def build_parser() -> JsonArgumentParser:
    """Construye el parser CLI de display_control.py."""
    parser = JsonArgumentParser(description="Control nativo de brillo y pantallas Win32.")
    parser.add_argument("--action", required=True, choices=["list", "get", "set", "adjust", "power-off"])
    parser.add_argument("--monitor", default="all", help="all, primary, o 1..N.")
    parser.add_argument("--value", type=int, default=None, help="Brillo objetivo 0..100.")
    parser.add_argument("--delta", type=int, default=None, help="Delta relativo -100..100.")
    parser.add_argument("--delay", type=float, default=DEFAULT_POWER_OFF_DELAY, help="Retardo en segundos [0.0..10.0].")
    parser.add_argument("--dry-run", action="store_true", help="Simula power-off sin apagar.")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    """Punto de entrada CLI con salida JSON garantizada ante cualquier error."""
    try:
        args = build_parser().parse_args(argv)
        if args.action in ("list", "get"):
            result = handle_list_or_get(args.action, args.monitor)
        elif args.action in ("set", "adjust"):
            result = handle_set_or_adjust(args.action, args.monitor, args.value, args.delta)
        else:
            result = handle_power_off(delay=args.delay, dry_run=args.dry_run)
    except (ValueError, OSError) as exc:
        result = {"status": "error", "message": str(exc)}
    except Exception as exc:
        result = {"status": "error", "message": f"Error inesperado: {exc}"}
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
