#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
launch_app.py — Localización y lanzamiento desacoplado de programas instalados en Windows.
Busca en accesos directos de Start Menu, comandos estándar y aplicaciones UWP.
Pertenece a la Skill 'akai-os-control'.
"""

import json
import os
import subprocess
import sys
from typing import Dict, List, Optional, Tuple

COMMON_COMMANDS = {
    "calc": "calc.exe",
    "calculadora": "calc.exe",
    "calculator": "calc.exe",
    "notepad": "notepad.exe",
    "bloc de notas": "notepad.exe",
    "mspaint": "mspaint.exe",
    "paint": "mspaint.exe",
    "taskmgr": "taskmgr.exe",
    "administrador de tareas": "taskmgr.exe",
    "explorer": "explorer.exe",
    "explorador de archivos": "explorer.exe",
    "explorador": "explorer.exe",
    "cmd": "cmd.exe",
    "powershell": "powershell.exe",
    "msedge": "msedge.exe",
    "edge": "msedge.exe"
}

def get_start_menu_shortcuts() -> List[Tuple[str, str]]:
    """Indexa accesos directos (.lnk) en carpetas de Start Menu (ProgramData y AppData)."""
    shortcuts = []
    base_dirs = [
        os.path.join(os.environ.get("ProgramData", "C:\\ProgramData"), "Microsoft", "Windows", "Start Menu", "Programs"),
        os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs")
    ]

    ignored_keywords = ["uninstall", "desinstalar", "help", "ayuda", "documentation", "documentación", "readme", "leeme"]

    for bdir in base_dirs:
        if not os.path.exists(bdir):
            continue
        for root, _, files in os.walk(bdir):
            for file in files:
                if file.lower().endswith(".lnk"):
                    name = os.path.splitext(file)[0]
                    name_lower = name.lower()
                    if any(ig in name_lower for ig in ignored_keywords):
                        continue
                    full_path = os.path.join(root, file)
                    shortcuts.append((name, full_path))
    return shortcuts

def get_uwp_apps() -> List[Tuple[str, str]]:
    """Consulta rápida a Get-StartApps para aplicaciones empaquetadas (UWP/Store)."""
    apps = []
    try:
        ps_cmd = "Get-StartApps | ConvertTo-Json -Compress"
        CREATE_NO_WINDOW = 0x08000000
        res = subprocess.run(
            ["powershell", "-NonInteractive", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            timeout=3.0,
            creationflags=CREATE_NO_WINDOW
        )
        if res.returncode == 0 and res.stdout.strip():
            data = json.loads(res.stdout)
            if isinstance(data, dict):
                data = [data]
            if isinstance(data, list):
                for item in data:
                    name = item.get("Name", "")
                    app_id = item.get("AppID", "")
                    if name and app_id:
                        apps.append((name, f"shell:AppsFolder\\{app_id}"))
    except Exception:
        pass
    return apps

def launch_target(target: str) -> bool:
    """Lanza el objetivo (archivo .lnk, .exe o shell:AppsFolder) en el escritorio interactivo WinSta0\\Default."""
    try:
        import ctypes
        user32 = ctypes.windll.user32
        hdef = user32.OpenDesktopW("Default", 0, False, 0x01FF)
        if hdef:
            user32.SetThreadDesktop(hdef)
    except Exception:
        pass
    try:
        os.startfile(target)
        return True
    except Exception:
        try:
            subprocess.Popen(
                ["explorer.exe", target],
                creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
            )
            return True
        except Exception:
            return False

def main():
    if len(sys.argv) < 2:
        output = {
            "status": "error",
            "message": "Falta el nombre de la aplicación. Uso: launch_app.py \"<nombre_app>\""
        }
        print(json.dumps(output, ensure_ascii=False))
        sys.exit(1)

    raw_query = " ".join(sys.argv[1:]).strip('\'"')
    query = raw_query.lower()

    # 0a. Si el objetivo es una ruta existente en disco (archivo, carpeta, documento)
    norm_path = os.path.normpath(raw_query)
    if os.path.exists(norm_path):
        if launch_target(norm_path):
            output = {
                "status": "ok",
                "message": f"Elemento abierto exitosamente: {os.path.basename(norm_path)}",
                "name": os.path.basename(norm_path),
                "target": norm_path
            }
            print(json.dumps(output, ensure_ascii=False))
            sys.exit(0)



    # 1. Verificar comandos comunes estándar (ej. calculadora, notepad, paint)
    if query in COMMON_COMMANDS:
        cmd_target = COMMON_COMMANDS[query]
        if launch_target(cmd_target):
            output = {
                "status": "ok",
                "message": f"Aplicación lanzada exitosamente: {query}",
                "name": query,
                "target": cmd_target
            }
            print(json.dumps(output, ensure_ascii=False))
            sys.exit(0)

    # 2. Buscar en Start Menu (deduplicando accesos directos con el mismo nombre, ej. Discord.lnk duplicado)
    shortcuts = get_start_menu_shortcuts()
    exact_matches = []
    partial_matches = []
    seen_exact = set()
    seen_partial = set()

    for name, path in shortcuts:
        name_lower = name.lower()
        if name_lower == query:
            if name_lower not in seen_exact:
                seen_exact.add(name_lower)
                exact_matches.append((name, path))
        elif query in name_lower or name_lower in query:
            if name_lower not in seen_partial:
                seen_partial.add(name_lower)
                partial_matches.append((name, path))

    # Si hay coincidencia exacta única en Start Menu
    if len(exact_matches) == 1:
        name, path = exact_matches[0]
        if launch_target(path):
            output = {
                "status": "ok",
                "message": f"Aplicación lanzada: {name}",
                "name": name,
                "target": path
            }
            print(json.dumps(output, ensure_ascii=False))
            sys.exit(0)

    # Si no hubo exactas pero hay una única coincidencia parcial en Start Menu
    if not exact_matches and len(partial_matches) == 1:
        name, path = partial_matches[0]
        if launch_target(path):
            output = {
                "status": "ok",
                "message": f"Aplicación lanzada: {name}",
                "name": name,
                "target": path
            }
            print(json.dumps(output, ensure_ascii=False))
            sys.exit(0)

    # Si hay múltiples coincidencias distintas en Start Menu (ambigüedad real)
    candidates_list = exact_matches if exact_matches else partial_matches
    unique_candidates = [{"name": name, "path": path} for name, path in candidates_list]

    if len(unique_candidates) > 1 and len(unique_candidates) <= 6:
        output = {
            "status": "ambiguous",
            "query": query,
            "message": f"Se encontraron múltiples coincidencias para '{query}'",
            "candidates": unique_candidates
        }
        print(json.dumps(output, ensure_ascii=False))
        sys.exit(0)

    # 3. Consultar aplicaciones UWP si no se halló en Start Menu
    uwp_apps = get_uwp_apps()
    uwp_matches = []
    for name, path in uwp_apps:
        name_lower = name.lower()
        if name_lower == query:
            uwp_matches.append((name, path))
        elif query in name_lower:
            uwp_matches.append((name, path))

    if len(uwp_matches) == 1:
        name, path = uwp_matches[0]
        if launch_target(path):
            output = {
                "status": "ok",
                "message": f"Aplicación lanzada: {name}",
                "name": name,
                "target": path
            }
            print(json.dumps(output, ensure_ascii=False))
            sys.exit(0)
    elif len(uwp_matches) > 1:
        uwp_cands = [{"name": n, "path": p} for n, p in uwp_matches[:5]]
        output = {
            "status": "ambiguous",
            "query": query,
            "message": f"Se encontraron múltiples aplicaciones coincidentes para '{query}'",
            "candidates": uwp_cands
        }
        print(json.dumps(output, ensure_ascii=False))
        sys.exit(0)

    # 4. No encontrada
    output = {
        "status": "not_found",
        "query": query,
        "message": f"No se encontró ninguna aplicación instalada con el nombre '{query}'"
    }
    print(json.dumps(output, ensure_ascii=False))
    sys.exit(0)

if __name__ == "__main__":
    main()
