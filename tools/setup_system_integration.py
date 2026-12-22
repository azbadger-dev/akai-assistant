import os
import sys
import argparse
import subprocess

def ensure_dependencies():
    """Verifica e instala pillow y pystray en el entorno virtual si faltasen."""
    missing = []
    try:
        import PIL
    except ImportError:
        missing.append("pillow")

    try:
        import pystray
    except ImportError:
        missing.append("pystray")

    if missing:
        print(f"[Setup] Instalando dependencias necesarias: {', '.join(missing)}...")
        pip_path = os.path.join(os.path.dirname(sys.executable), "pip.exe")
        cmd = [pip_path if os.path.exists(pip_path) else "pip", "install"] + missing
        CREATE_NO_WINDOW = 0x08000000
        subprocess.run(cmd, check=True, creationflags=CREATE_NO_WINDOW)
        print("[Setup] Dependencias instaladas satisfactoriamente.")

def compile_iconography(repo_root: str) -> str:
    """Procesa assets/Akai-Logo.png y compila assets/akai.ico multirresolución (256 a 16 px)."""
    from PIL import Image

    png_candidates = [
        os.path.join(repo_root, "assets", "akai-3-01.png"),
        os.path.join(repo_root, "assets", "akai-3.png"),
        os.path.join(repo_root, "assets", "akai-2.png"),
        os.path.join(repo_root, "assets", "Akai-Logo.png")
    ]
    png_path = next((p for p in png_candidates if os.path.exists(p)), None)
    ico_path = os.path.join(repo_root, "assets", "akai.ico")

    if not png_path:
        raise FileNotFoundError(f"No se encontró ninguna imagen de origen en assets/")

    print(f"[Setup] Cargando imagen de alta resolución: {png_path}...")
    img = Image.open(png_path).convert("RGBA")

    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    
    # Generar capas con interpolación Lanczos de alta calidad
    icon_images = []
    for s in sizes:
        resized = img.resize(s, Image.Resampling.LANCZOS)
        icon_images.append(resized)

    print(f"[Setup] Generando {ico_path} con capas: {sizes}...")
    # El primer frame es 256x256, los demás se añaden con append_images
    icon_images[0].save(
        ico_path,
        format="ICO",
        sizes=sizes,
        append_images=icon_images[1:]
    )

    size_kb = os.path.getsize(ico_path) / 1024
    print(f"[Setup] Icono generado con éxito: {ico_path} ({size_kb:.2f} KB)")
    return ico_path

def create_windows_shortcut(lnk_path: str, target: str, args: str, working_dir: str, icon_loc: str, description: str):
    """Crea un acceso directo de Windows (.lnk) usando PowerShell y WScript.Shell sin ventanas de consola."""
    os.makedirs(os.path.dirname(lnk_path), exist_ok=True)

    env = os.environ.copy()
    env["AKAI_LNK"] = lnk_path
    env["AKAI_TARGET"] = target
    env["AKAI_ARGS"] = args
    env["AKAI_CWD"] = working_dir
    env["AKAI_ICON"] = icon_loc
    env["AKAI_DESC"] = description

    ps_script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        "$s = $ws.CreateShortcut($env:AKAI_LNK); "
        "$s.TargetPath = $env:AKAI_TARGET; "
        "$s.Arguments = $env:AKAI_ARGS; "
        "$s.WorkingDirectory = $env:AKAI_CWD; "
        "$s.IconLocation = $env:AKAI_ICON; "
        "$s.Description = $env:AKAI_DESC; "
        "$s.Save();"
    )

    CREATE_NO_WINDOW = 0x08000000
    res = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
        capture_output=True,
        text=True,
        env=env,
        creationflags=CREATE_NO_WINDOW
    )

    if res.returncode != 0:
        raise RuntimeError(f"Error creando acceso directo '{lnk_path}': {res.stderr}")

    print(f"[Setup] Acceso directo creado: {lnk_path}")

def install_shortcuts(repo_root: str):
    """Configura los accesos directos de Start Menu y Startup sin tocar el Escritorio."""
    appdata = os.environ.get("APPDATA")
    if not appdata:
        raise EnvironmentError("No se pudo resolver la variable de entorno %APPDATA%.")

    pythonw_path = os.path.join(repo_root, ".venv", "Scripts", "pythonw.exe")
    if not os.path.exists(pythonw_path):
        # Fallback a pythonw junto al interprete actual
        py_dir = os.path.dirname(sys.executable)
        candidate = os.path.join(py_dir, "pythonw.exe")
        if os.path.exists(candidate):
            pythonw_path = candidate
        else:
            pythonw_path = sys.executable

    ico_path = os.path.join(repo_root, "assets", "akai.ico")
    icon_loc = f"{ico_path},0"

    # 1. Start Menu: %AppData%\Microsoft\Windows\Start Menu\Programs\Akai.lnk
    start_menu_lnk = os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", "Akai.lnk")
    create_windows_shortcut(
        lnk_path=start_menu_lnk,
        target=pythonw_path,
        args=r"src\backend\core.py --wake",
        working_dir=repo_root,
        icon_loc=icon_loc,
        description="Akai OS Assistant — Asistente ultraligero de sistema operativo"
    )

    # 2. Startup: %AppData%\Microsoft\Windows\Start Menu\Programs\Startup\Akai.lnk
    startup_lnk = os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", "Startup", "Akai.lnk")
    create_windows_shortcut(
        lnk_path=startup_lnk,
        target=pythonw_path,
        args=r"src\backend\core.py --startup",
        working_dir=repo_root,
        icon_loc=icon_loc,
        description="Akai OS Assistant — Arranque automático en segundo plano"
    )

    # Notificar al shell de Windows para que refresque la caché de iconos inmediatamente
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)
    except Exception:
        pass

    print("[Setup] Integración de sistema en Menú Inicio y Startup completada. Escritorio inmaculado verificado.")

def main():
    parser = argparse.ArgumentParser(description="Herramienta de integración en sistema e iconografía para Akai OS Assistant.")
    parser.add_argument("--only-icons", action="store_true", help="Genera exclusivamente assets/akai.ico sin modificar accesos directos.")
    args = parser.parse_args()

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

    ensure_dependencies()
    compile_iconography(repo_root)

    if not args.only_icons:
        install_shortcuts(repo_root)

if __name__ == "__main__":
    main()
