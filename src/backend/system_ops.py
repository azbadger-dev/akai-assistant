import os
from pathlib import Path
from datetime import datetime
try:
    from send2trash import send2trash
except ImportError:
    send2trash = None

def get_metadata(filepath: str) -> str:
    if not filepath:
        return "Error: No se proporcionó ruta de archivo."
    try:
        path = Path(filepath)
        if not path.exists():
            return "Error: El archivo o directorio no existe."
        
        stat = path.stat()
        size_bytes = stat.st_size
        size_kb = size_bytes / 1024
        size_mb = size_kb / 1024
        
        if size_mb >= 1:
            size_str = f"{size_mb:.2f} MB"
        else:
            size_str = f"{size_kb:.2f} KB"
            
        created = datetime.fromtimestamp(stat.st_ctime).strftime('%Y-%m-%d %H:%M:%S')
        modified = datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S')
        ext = path.suffix if path.suffix else "Ninguna (Directorio o sin extensión)"
        
        return (f"Metadata de '{filepath}':\n"
                f"- Tamaño: {size_str}\n"
                f"- Creado: {created}\n"
                f"- Modificado: {modified}\n"
                f"- Extensión: {ext}")
    except Exception as e:
        return f"Error leyendo metadata: {e}"

def list_directory(path: str) -> tuple[str, list]:
    try:
        p = Path(path)
        if not p.exists():
            return f"Error: La ruta '{path}' no existe.", []
        if not p.is_dir():
            return f"Error: La ruta '{path}' no es un directorio.", []
            
        items = list(p.iterdir())
        dirs = [item for item in items if item.is_dir()]
        files = [item for item in items if item.is_file()]
        
        combined = dirs[:10] + files[:10]
        
        result = [f"Contenido de '{path}':"]
        for i, item in enumerate(combined):
            name = item.name + "/" if item.is_dir() else item.name
            result.append(f"{i+1}. {name}")
            
        if len(dirs) > 10 or len(files) > 10:
            result.append("... (Se omitieron algunos resultados)")
            
        # Guardar las rutas absolutas en el orden exacto para el current_results
        absolute_paths = [str(item.resolve()) for item in combined]
        
        return "\n".join(result), absolute_paths
    except PermissionError:
        return "Error: Permiso denegado para acceder a este directorio.", []
    except Exception as e:
        return f"Error listando directorio: {e}", []

def delete_to_trash(filepath: str) -> str:
    if not filepath:
        return "Error: No se proporcionó ruta de archivo."
    if send2trash is None:
        return "Error: La librería 'send2trash' no está instalada."
    
    try:
        path = Path(filepath)
        if not path.exists():
            return f"Error: El archivo '{filepath}' no existe."
            
        send2trash(str(path.resolve()))
        return f"Éxito: '{filepath}' movido a la papelera."
    except PermissionError:
        return "Error: Permiso denegado para eliminar este archivo/directorio."
    except Exception as e:
        return f"Error eliminando a la papelera: {e}"

async def search_start_menu(query: str, search_engine) -> str:
    """
    Usa el SearchEngine para buscar un programa (acceso directo o ejecutable)
    en el Start Menu.
    """
    # Start menu locations in Windows:
    # C:\ProgramData\Microsoft\Windows\Start Menu\Programs
    # %APPDATA%\Microsoft\Windows\Start Menu\Programs
    try:
        appdata = os.environ.get("APPDATA", "")
        paths = [
            r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs",
            os.path.join(appdata, r"Microsoft\Windows\Start Menu\Programs")
        ]
        
        results = []
        for p in paths:
            if not os.path.exists(p):
                continue
            
            # Buscamos archivos .lnk y .exe en esas rutas
            res_lnk = await search_engine.search(filename=query, path=p, ext=".lnk", limit=3)
            if res_lnk:
                results.extend(res_lnk)
                
            res_exe = await search_engine.search(filename=query, path=p, ext=".exe", limit=3)
            if res_exe:
                results.extend(res_exe)
                
        if not results:
            return f"No se encontraron resultados para '{query}' en el Menú de Inicio."
            
        unique_results = list(dict.fromkeys(results)) # remove duplicates
        out = f"Resultados en Menú de Inicio para '{query}':\n"
        out += "\n".join(f"- {r}" for r in unique_results)
        return out
    except Exception as e:
        return f"Error buscando en Menú de Inicio: {e}"
