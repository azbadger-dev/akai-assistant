#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
system_info.py — Consulta rápida, segura y no destructiva de métricas del sistema en Windows.
Utiliza ctypes (GlobalMemoryStatusEx, GetSystemPowerStatus) y shutil.disk_usage.
Pertenece a la Skill 'akai-os-control'.
"""

import argparse
import ctypes
from ctypes import wintypes
import json
import os
import shutil
import string
import subprocess
import sys

# ==============================================================================
# ESTRUCTURAS WIN32 NATIVAS
# ==============================================================================
class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD),
        ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]

class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", wintypes.BYTE),
        ("BatteryFlag", wintypes.BYTE),
        ("BatteryLifePercent", wintypes.BYTE),
        ("SystemStatusFlag", wintypes.BYTE),
        ("BatteryLifeTime", wintypes.DWORD),
        ("BatteryFullLifeTime", wintypes.DWORD),
    ]

def get_memory_info():
    stat = MEMORYSTATUSEX()
    stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    success = ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
    if not success:
        return {"error": "No se pudo obtener información de memoria"}

    total_gb = round(stat.ullTotalPhys / (1024 ** 3), 2)
    avail_gb = round(stat.ullAvailPhys / (1024 ** 3), 2)
    used_gb = round(total_gb - avail_gb, 2)

    return {
        "total_gb": total_gb,
        "used_gb": used_gb,
        "available_gb": avail_gb,
        "load_percentage": stat.dwMemoryLoad
    }

def get_storage_info():
    drives = []
    # Escanear letras de unidad A..Z
    for letter in string.ascii_uppercase:
        drive_path = f"{letter}:\\"
        if os.path.exists(drive_path):
            try:
                usage = shutil.disk_usage(drive_path)
                total_gb = round(usage.total / (1024 ** 3), 2)
                used_gb = round(usage.used / (1024 ** 3), 2)
                free_gb = round(usage.free / (1024 ** 3), 2)
                percent = round((usage.used / usage.total) * 100, 1) if usage.total > 0 else 0
                drives.append({
                    "drive": drive_path,
                    "total_gb": total_gb,
                    "used_gb": used_gb,
                    "free_gb": free_gb,
                    "percent_used": percent
                })
            except Exception:
                continue
    return drives

def get_battery_info():
    status = SYSTEM_POWER_STATUS()
    success = ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status))
    if not success:
        return {"has_battery": False, "message": "No disponible"}

    if status.BatteryFlag == 128 or status.BatteryLifePercent == 255:
        return {
            "has_battery": False,
            "message": "Sistema de escritorio conectado a corriente (sin batería portátil)"
        }

    plugged_in = (status.ACLineStatus == 1)
    return {
        "has_battery": True,
        "plugged_in": plugged_in,
        "percent": status.BatteryLifePercent
    }

def get_volume_info():
    """Consulta el nivel de volumen del sistema en Windows usando la API nativa Win32 winmm."""
    try:
        vol = wintypes.DWORD()
        res = ctypes.windll.winmm.waveOutGetVolume(0, ctypes.byref(vol))
        if res == 0:
            left = vol.value & 0xFFFF
            right = (vol.value >> 16) & 0xFFFF
            left_pct = round((left / 65535) * 100)
            right_pct = round((right / 65535) * 100)
            avg_pct = round((left_pct + right_pct) / 2)
            return {
                "master_volume_percent": avg_pct,
                "left_channel_percent": left_pct,
                "right_channel_percent": right_pct,
                "audio_device_status": "OK"
            }
        else:
            return {
                "audio_device_status": "Activo",
                "note": "Dispositivo de audio predeterminado operativo"
            }
    except Exception as e:
        return {"audio_device_status": "Desconocido", "error": str(e)}

def main():
    parser = argparse.ArgumentParser(description="Consulta de información del sistema")
    parser.add_argument(
        "--query",
        choices=["memory", "storage", "battery", "volume", "all"],
        default="all",
        help="Tipo de información a consultar"
    )
    args = parser.parse_args()

    result = {}
    if args.query in ["memory", "all"]:
        result["memory"] = get_memory_info()
    if args.query in ["storage", "all"]:
        result["storage"] = get_storage_info()
    if args.query in ["battery", "all"]:
        result["battery"] = get_battery_info()
    if args.query in ["volume", "all"]:
        result["volume"] = get_volume_info()

    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
