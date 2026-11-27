"""
src/backend/search_engine.py
Motor de búsqueda asíncrono y nativo para Akai OS Assistant basado en Windows PowerShell.
Principio Zero-Bloatware: Sin servicios residentes en segundo plano ni dependencias externas.
"""

import asyncio
import os
import logging
from pathlib import Path

CREATE_NO_WINDOW = 0x08000000

class SearchEngine:
    def __init__(self, es_path: str = ""):
        self.logger = logging.getLogger("SearchEngine")
        # El parámetro es_path se mantiene opcional por retrocompatibilidad de firma,
        # pero ya no se utiliza ningún binario externo.

    async def search(self, filename: str = "", path: str = "", ext: str = "", limit: int = 10, timeout: float = 6.0) -> list[str]:
        """
        Ejecuta una búsqueda de archivos asíncrona mediante subproceso de PowerShell nativo.
        Prioriza las carpetas del perfil de usuario si no se especifica una ruta específica.
        """
        filename_clean = (filename or "").strip()
        ext_clean = (ext or "").strip().lstrip(".")

        if not filename_clean and not ext_clean:
            return []

        # Construir filtro de búsqueda
        if filename_clean and ext_clean:
            filter_pattern = f"*{filename_clean}*.{ext_clean}"
        elif filename_clean:
            filter_pattern = f"*{filename_clean}*"
        else:
            filter_pattern = f"*.{ext_clean}"

        filter_pattern_escaped = filter_pattern.replace("'", "''")
        target_limit = max(1, limit)

        # Construcción del comando PowerShell
        if path and path.strip():
            target_path = path.strip().replace("'", "''")
            ps_command = (
                f"Get-ChildItem -Path '{target_path}' -Filter '{filter_pattern_escaped}' "
                f"-Recurse -File -ErrorAction SilentlyContinue | "
                f"Select-Object -First {target_limit} -ExpandProperty FullName"
            )
        else:
            # Barrido secuencial con early break en rutas prioritarias ($HOME)
            ps_command = (
                f"$paths = @(\"$HOME\\Workspace\", \"$HOME\\Desktop\", \"$HOME\\Documents\", \"$HOME\\Downloads\"); "
                f"foreach ($p in $paths) {{ "
                f"  if (Test-Path $p) {{ "
                f"    $res = Get-ChildItem -Path $p -Filter '{filter_pattern_escaped}' -Recurse -File -ErrorAction SilentlyContinue | "
                f"      Select-Object -First {target_limit} -ExpandProperty FullName; "
                f"    if ($res) {{ $res; break }} "
                f"  }} "
                f"}}"
            )

        process = None
        try:
            process = await asyncio.create_subprocess_exec(
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                ps_command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                creationflags=CREATE_NO_WINDOW
            )

            stdout, _ = await asyncio.wait_for(process.communicate(), timeout=timeout)

            try:
                output = stdout.decode("utf-8").strip()
            except UnicodeDecodeError:
                output = stdout.decode("cp1252", errors="replace").strip()

            if output:
                return [line.strip() for line in output.splitlines() if line.strip()]
            return []
        except asyncio.TimeoutError:
            self.logger.warning(f"[SearchEngine] Timeout ({timeout}s) buscando '{filename_clean}'")
            if process:
                try:
                    process.kill()
                    await process.wait()
                except Exception:
                    pass
            return []
        except Exception as e:
            self.logger.warning(f"[SearchEngine] Error en búsqueda de PowerShell: {e}")
            return []
