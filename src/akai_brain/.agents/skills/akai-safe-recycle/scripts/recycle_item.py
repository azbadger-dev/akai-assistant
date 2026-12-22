#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
recycle_item.py — Envío seguro de archivos y carpetas a la Papelera de Reciclaje de Windows.
Utiliza Win32 SHFileOperationW con FOF_ALLOWUNDO y fallback a VisualBasic FileIO.
Pertenece a la Skill 'akai-safe-recycle'.
"""

import ctypes
from ctypes import wintypes
import json
import os
import subprocess
import sys

FO_DELETE = 0x0003
FOF_SILENT = 0x0004
FOF_NOCONFIRMATION = 0x0010
FOF_ALLOWUNDO = 0x0040

class SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("wFunc", wintypes.UINT),
        ("pFrom", wintypes.LPCWSTR),
        ("pTo", wintypes.LPCWSTR),
        ("fFlags", wintypes.WORD),
        ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", wintypes.LPVOID),
        ("lpszProgressTitle", wintypes.LPCWSTR),
    ]

def recycle_with_shfileop(target_path: str) -> bool:
    """Envía a la papelera vía Win32 SHFileOperationW."""
    # SHFileOperationW requiere buffer terminado en doble nulo (\0\0)
    p_from = target_path + "\0\0"
    fileop = SHFILEOPSTRUCTW()
    fileop.hwnd = None
    fileop.wFunc = FO_DELETE
    fileop.pFrom = p_from
    fileop.pTo = None
    fileop.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT
    fileop.fAnyOperationsAborted = False
    fileop.hNameMappings = None
    fileop.lpszProgressTitle = None

    result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(fileop))
    if result == 0 and not fileop.fAnyOperationsAborted:
        return True
    return False

def recycle_with_powershell_fallback(target_path: str) -> bool:
    """Fallback secundario mediante Microsoft.VisualBasic.FileIO.FileSystem."""
    ps_cmd = (
        f"Add-Type -AssemblyName Microsoft.VisualBasic; "
        f"$p = @'{target_path}'@; "
        f"if (Test-Path -LiteralPath $p -PathType Container) {{ "
        f"[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory($p, 'OnlyErrorDialogs', 'SendToRecycleBin') "
        f"}} else {{ "
        f"[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($p, 'OnlyErrorDialogs', 'SendToRecycleBin') "
        f"}}"
    )
    CREATE_NO_WINDOW = 0x08000000
    res = subprocess.run(
        ["powershell", "-NonInteractive", "-NoProfile", "-Command", ps_cmd],
        capture_output=True,
        text=True,
        creationflags=CREATE_NO_WINDOW
    )
    return res.returncode == 0

def main():
    if len(sys.argv) < 2:
        output = {
            "status": "error",
            "message": "Falta el argumento de ruta. Uso: recycle_item.py \"<ruta>\""
        }
        print(json.dumps(output, ensure_ascii=False))
        sys.exit(1)

    raw_path = " ".join(sys.argv[1:]).strip('\'"')
    target_path = os.path.abspath(os.path.expanduser(raw_path))

    if not os.path.exists(target_path):
        output = {
            "status": "error",
            "message": f"El archivo o carpeta no existe: {target_path}",
            "path": target_path
        }
        print(json.dumps(output, ensure_ascii=False))
        sys.exit(1)

    # Intentar primero SHFileOperationW
    success = False
    error_detail = ""
    try:
        success = recycle_with_shfileop(target_path)
    except Exception as e:
        error_detail = str(e)

    # Si no tuvo éxito, ejecutar fallback
    if not success or os.path.exists(target_path):
        try:
            success = recycle_with_powershell_fallback(target_path)
        except Exception as e:
            error_detail = f"{error_detail}; fallback: {str(e)}"

    # Verificar que ya no exista en la ubicación original
    if not os.path.exists(target_path):
        output = {
            "status": "ok",
            "message": "Elemento enviado a la papelera de reciclaje",
            "path": target_path
        }
        print(json.dumps(output, ensure_ascii=False))
        sys.exit(0)
    else:
        output = {
            "status": "error",
            "message": f"No se pudo reciclar el elemento: {error_detail or 'Operación abortada por el sistema'}",
            "path": target_path
        }
        print(json.dumps(output, ensure_ascii=False))
        sys.exit(1)

if __name__ == "__main__":
    main()
