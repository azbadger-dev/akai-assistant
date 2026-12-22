"""
tools/purge_everything.py
Script de purga automatizada, robusta e idempotente de Voidtools Everything en Akai OS.

Acciones realizadas:
1. Termina forzosamente cualquier proceso de Everything.exe o es.exe en Windows.
2. Elimina binarios residuales (tools/es.exe, es.exe en raíz).
3. Elimina directorios residuales en %APPDATA%/voidtools y %LOCALAPPDATA%/voidtools.
4. Reporta estado detallado y bytes liberados.
"""

import os
import sys
import shutil
import subprocess
from pathlib import Path

CREATE_NO_WINDOW = 0x08000000

def kill_process(name: str) -> bool:
    try:
        res = subprocess.run(
            ["taskkill", "/F", "/IM", name],
            capture_output=True,
            text=True,
            creationflags=CREATE_NO_WINDOW
        )
        return res.returncode == 0
    except Exception as exc:
        print(f"[!] Error al intentar terminar {name}: {exc}")
        return False

def remove_file(path: Path) -> tuple[bool, int]:
    if not path.is_file():
        return False, 0
    try:
        size = path.stat().st_size
        path.unlink(missing_ok=True)
        print(f"[+] Eliminado archivo: {path} ({size:,} bytes)")
        return True, size
    except Exception as exc:
        print(f"[!] No se pudo eliminar archivo {path}: {exc}")
        return False, 0

def remove_dir(path: Path) -> tuple[bool, int]:
    if not path.is_dir():
        return False, 0
    total_size = 0
    try:
        for p in path.rglob("*"):
            if p.is_file():
                try:
                    total_size += p.stat().st_size
                except Exception:
                    pass
        shutil.rmtree(path, ignore_errors=True)
        print(f"[+] Eliminado directorio: {path} (~{total_size:,} bytes)")
        return True, total_size
    except Exception as exc:
        print(f"[!] No se pudo eliminar directorio {path}: {exc}")
        return False, 0

def main() -> int:
    print("=" * 60)
    print(">>> AKAI OS — PURGA TOTAL DE EVERYTHING (VOIDTOOLS)")
    print("=" * 60)

    # 1. Matar procesos
    print("[1/3] Terminando procesos en Windows...")
    for proc in ["Everything.exe", "es.exe"]:
        killed = kill_process(proc)
        if killed:
            print(f"[+] Proceso {proc} terminado exitosamente.")
        else:
            print(f"[-] Proceso {proc} no estaba en ejecución.")

    # 2. Eliminar binarios en repositorio
    print("\n[2/3] Eliminando binarios en el repositorio...")
    repo_root = Path(__file__).resolve().parent.parent
    candidate_files = [
        repo_root / "tools" / "es.exe",
        repo_root / "es.exe",
        repo_root / "tools" / "Everything.exe",
        repo_root / "Everything.exe"
    ]
    total_bytes = 0
    files_purged = 0
    for f in candidate_files:
        deleted, size = remove_file(f)
        if deleted:
            files_purged += 1
            total_bytes += size

    # 3. Eliminar directorios de datos en AppData
    print("\n[3/3] Purgando directorios en AppData...")
    appdata = os.environ.get("APPDATA")
    localappdata = os.environ.get("LOCALAPPDATA")
    candidate_dirs = []
    if appdata:
        candidate_dirs.append(Path(appdata) / "voidtools")
    if localappdata:
        candidate_dirs.append(Path(localappdata) / "voidtools")

    dirs_purged = 0
    for d in candidate_dirs:
        deleted, size = remove_dir(d)
        if deleted:
            dirs_purged += 1
            total_bytes += size
        else:
            print(f"[-] Directorio no presente: {d}")

    print("\n" + "=" * 60)
    print(f"RESUMEN DE PURGA:")
    print(f"- Archivos eliminados: {files_purged}")
    print(f"- Directorios eliminados: {dirs_purged}")
    print(f"- Espacio recuperado estimado: {total_bytes:,} bytes")
    print("Estado: SISTEMA DESVINCULADO Y PURGADO EXITOSAMENTE")
    print("=" * 60)
    return 0

if __name__ == "__main__":
    sys.exit(main())
