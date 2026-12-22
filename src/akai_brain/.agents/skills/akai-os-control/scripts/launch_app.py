#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
launch_app.py — Localización y lanzamiento desacoplado de programas instalados en Windows.
Consume `src/akai_brain/fast_path_config.json` (con fallback a `blueprints/fast_path_config.blueprint.json`)
como única fuente de verdad de alias, apps nativas y apps personalizadas, además de Start Menu y UWP.
Pertenece a la Skill 'akai-os-control'.
"""

import json
import os
import re
import subprocess
import sys
import unicodedata
from typing import Any, Dict, List, Optional, Tuple


def _resolve_repo_root() -> str:
    # scripts -> akai-os-control -> skills -> .agents -> akai_brain -> src -> repo_root
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "..", ".."))


def _normalize_text(text: str) -> str:
    if not text:
        return ""
    cleaned = text.strip().lower()
    norm = unicodedata.normalize("NFKD", cleaned).encode("ASCII", "ignore").decode("utf-8")
    return " ".join(re.sub(r"[^\w\s]", "", norm).split())


def _load_fastpath_apps_config(repo_root: Optional[str] = None) -> Dict[str, Any]:
    root = repo_root or _resolve_repo_root()
    candidates = [
        os.path.join(root, "src", "akai_brain", "fast_path_config.json"),
        os.path.join(root, "blueprints", "fast_path_config.blueprint.json"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                apps = data.get("apps", {}) if isinstance(data, dict) else {}
                if isinstance(apps, dict):
                    return apps
            except Exception:
                continue
    return {}


def get_start_menu_shortcuts() -> List[Tuple[str, str]]:
    """Indexa accesos directos (.lnk) en carpetas de Start Menu (ProgramData y AppData)."""
    shortcuts = []
    base_dirs = [
        os.path.join(os.environ.get("ProgramData", "C:\\ProgramData"), "Microsoft", "Windows", "Start Menu", "Programs"),
        os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs"),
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
            creationflags=CREATE_NO_WINDOW,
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
        if target.startswith("shell:AppsFolder"):
            subprocess.Popen(
                ["explorer.exe", target],
                creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
            )
            return True
        os.startfile(target)
        return True
    except Exception:
        try:
            subprocess.Popen(
                ["explorer.exe", target],
                creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
            )
            return True
        except Exception:
            return False


def main() -> None:
    if len(sys.argv) < 2:
        output = {
            "status": "error",
            "message": "Falta el nombre de la aplicación. Uso: launch_app.py \"<nombre_app>\"",
        }
        print(json.dumps(output, ensure_ascii=False))
        sys.exit(1)

    raw_query = " ".join(sys.argv[1:]).strip('\'"')
    query = raw_query.lower()
    norm_query = _normalize_text(raw_query)

    # 0a. Si el objetivo es una ruta existente en disco (archivo, carpeta, documento)
    norm_path = os.path.normpath(raw_query)
    if os.path.exists(norm_path):
        if launch_target(norm_path):
            output = {
                "status": "ok",
                "message": f"Elemento abierto exitosamente: {os.path.basename(norm_path)}",
                "name": os.path.basename(norm_path),
                "target": norm_path,
            }
            print(json.dumps(output, ensure_ascii=False))
            sys.exit(0)

    # 1. Consultar fuente única de verdad en fast_path_config.json (o blueprint neutro)
    apps_cfg = _load_fastpath_apps_config()
    homophones = apps_cfg.get("homophones", {})
    native_apps = apps_cfg.get("native_system_apps", {})
    custom_apps = apps_cfg.get("custom_apps", {})

    canonical = homophones.get(norm_query, raw_query)
    search_query = canonical.lower() if canonical != raw_query else query

    if canonical in native_apps:
        cmd_target = str(native_apps[canonical])
        if launch_target(cmd_target):
            output = {
                "status": "ok",
                "message": f"Aplicación lanzada exitosamente: {canonical}",
                "name": canonical,
                "target": cmd_target,
            }
            print(json.dumps(output, ensure_ascii=False))
            sys.exit(0)

    if canonical in custom_apps and isinstance(custom_apps[canonical], dict):
        c_def = custom_apps[canonical]
        raw_t = str(c_def.get("target", "") or "").strip()
        ltype = str(c_def.get("launch_type", "path") or "path").strip()
        expanded = os.path.expandvars(raw_t)
        if expanded and (ltype in ("uwp", "uri") or os.path.exists(expanded)):
            if launch_target(expanded):
                output = {
                    "status": "ok",
                    "message": f"Aplicación lanzada exitosamente: {canonical}",
                    "name": canonical,
                    "target": expanded,
                }
                print(json.dumps(output, ensure_ascii=False))
                sys.exit(0)

    if canonical == "PowerShell":
        if launch_target("powershell.exe"):
            output = {
                "status": "ok",
                "message": "Aplicación lanzada exitosamente: PowerShell",
                "name": "PowerShell",
                "target": "powershell.exe",
            }
            print(json.dumps(output, ensure_ascii=False))
            sys.exit(0)

    # 2. Buscar en Start Menu (deduplicando accesos directos con el mismo nombre)
    shortcuts = get_start_menu_shortcuts()
    exact_matches = []
    partial_matches = []
    seen_exact = set()
    seen_partial = set()

    for name, path in shortcuts:
        name_lower = name.lower()
        if name_lower == search_query or name_lower == query:
            if name_lower not in seen_exact:
                seen_exact.add(name_lower)
                exact_matches.append((name, path))
        elif search_query in name_lower or name_lower in search_query or query in name_lower:
            if name_lower not in seen_partial:
                seen_partial.add(name_lower)
                partial_matches.append((name, path))

    if len(exact_matches) == 1:
        name, path = exact_matches[0]
        if launch_target(path):
            output = {
                "status": "ok",
                "message": f"Aplicación lanzada: {name}",
                "name": name,
                "target": path,
            }
            print(json.dumps(output, ensure_ascii=False))
            sys.exit(0)

    if not exact_matches and len(partial_matches) == 1:
        name, path = partial_matches[0]
        if launch_target(path):
            output = {
                "status": "ok",
                "message": f"Aplicación lanzada: {name}",
                "name": name,
                "target": path,
            }
            print(json.dumps(output, ensure_ascii=False))
            sys.exit(0)

    candidates_list = exact_matches if exact_matches else partial_matches
    unique_candidates = [{"name": name, "path": path} for name, path in candidates_list]

    if 1 < len(unique_candidates) <= 6:
        output = {
            "status": "ambiguous",
            "query": raw_query,
            "message": f"Se encontraron múltiples coincidencias para '{raw_query}'",
            "candidates": unique_candidates,
        }
        print(json.dumps(output, ensure_ascii=False))
        sys.exit(0)

    # 3. Consultar aplicaciones UWP si no se halló en Start Menu
    uwp_apps = get_uwp_apps()
    uwp_matches = []
    for name, path in uwp_apps:
        name_lower = name.lower()
        if name_lower == search_query or name_lower == query or search_query in name_lower or query in name_lower:
            uwp_matches.append((name, path))

    if len(uwp_matches) == 1:
        name, path = uwp_matches[0]
        if launch_target(path):
            output = {
                "status": "ok",
                "message": f"Aplicación lanzada: {name}",
                "name": name,
                "target": path,
            }
            print(json.dumps(output, ensure_ascii=False))
            sys.exit(0)
    elif len(uwp_matches) > 1:
        uwp_cands = [{"name": n, "path": p} for n, p in uwp_matches[:5]]
        output = {
            "status": "ambiguous",
            "query": raw_query,
            "message": f"Se encontraron múltiples aplicaciones coincidentes para '{raw_query}'",
            "candidates": uwp_cands,
        }
        print(json.dumps(output, ensure_ascii=False))
        sys.exit(0)

    # 4. No encontrada
    output = {
        "status": "not_found",
        "query": raw_query,
        "message": f"No se encontró ninguna aplicación instalada con el nombre '{raw_query}'",
    }
    print(json.dumps(output, ensure_ascii=False))
    sys.exit(0)


if __name__ == "__main__":
    main()
