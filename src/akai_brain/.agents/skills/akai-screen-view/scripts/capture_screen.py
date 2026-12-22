import os
import sys
import json
import tempfile
import ctypes
from ctypes import wintypes
from PIL import Image

def capture_screen(output_path=None, active_window_only=False):
    """
    Captura de pantalla nativa Win32/GDI con soporte multi-monitor y ventana activa.
    Garantiza liberación estricta de GDI handles y pre-limpieza de temporales.
    """
    if not output_path:
        temp_dir = tempfile.gettempdir()
        output_path = os.path.join(temp_dir, "akai_screen_capture.png")

    # Limpieza defensiva previa si el archivo ya existía de una ejecución anterior
    try:
        if os.path.exists(output_path):
            os.remove(output_path)
    except Exception:
        pass

    u32 = ctypes.windll.user32
    g32 = ctypes.windll.gdi32

    # Vincular al Desktop interactivo del usuario
    # GENERIC_ALL / DESKTOP_ALL_ACCESS = 0x01FF
    hdesk = u32.OpenInputDesktop(0, False, 0x01FF)
    if hdesk:
        u32.SetThreadDesktop(hdesk)

    # Intentar DPI awareness de alta precisión (Per-Monitor V2)
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass

    vx, vy, vw, vh = 0, 0, 0, 0

    if active_window_only:
        hwnd = u32.GetForegroundWindow()
        if hwnd:
            rect = wintypes.RECT()
            if u32.GetWindowRect(hwnd, ctypes.byref(rect)):
                vx = rect.left
                vy = rect.top
                vw = rect.right - rect.left
                vh = rect.bottom - rect.top

    # Si no es ventana activa o falló la captura de la ventana, capturar el escritorio virtual completo
    if vw <= 0 or vh <= 0:
        # SM_XVIRTUALSCREEN = 76, SM_YVIRTUALSCREEN = 77, SM_CXVIRTUALSCREEN = 78, SM_CYVIRTUALSCREEN = 79
        vx = u32.GetSystemMetrics(76)
        vy = u32.GetSystemMetrics(77)
        vw = u32.GetSystemMetrics(78)
        vh = u32.GetSystemMetrics(79)

        if vw == 0 or vh == 0:
            vx = 0
            vy = 0
            vw = u32.GetSystemMetrics(0)
            vh = u32.GetSystemMetrics(1)

    hdc_screen = u32.GetDC(0)
    hdc_mem = g32.CreateCompatibleDC(hdc_screen)
    hbmp = g32.CreateCompatibleBitmap(hdc_screen, vw, vh)
    old_bmp = g32.SelectObject(hdc_mem, hbmp)

    try:
        # 0x00CC0020 = SRCCOPY, 0x40000000 = CAPTUREBLT (captura capas transparentes y cursores)
        raster_op = 0x00CC0020 | 0x40000000
        success = g32.BitBlt(hdc_mem, 0, 0, vw, vh, hdc_screen, vx, vy, raster_op)
        if not success:
            # Fallback a SRCCOPY simple
            success = g32.BitBlt(hdc_mem, 0, 0, vw, vh, hdc_screen, vx, vy, 0x00CC0020)

        if not success:
            last_err = ctypes.GetLastError()
            return {"status": "error", "message": f"BitBlt falló con código de error {last_err}"}

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ('biSize', wintypes.DWORD),
                ('biWidth', wintypes.LONG),
                ('biHeight', wintypes.LONG),
                ('biPlanes', wintypes.WORD),
                ('biBitCount', wintypes.WORD),
                ('biCompression', wintypes.DWORD),
                ('biSizeImage', wintypes.DWORD),
                ('biXPelsPerMeter', wintypes.LONG),
                ('biYPelsPerMeter', wintypes.LONG),
                ('biClrUsed', wintypes.DWORD),
                ('biClrImportant', wintypes.DWORD)
            ]

        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth = vw
        bmi.biHeight = -vh  # Orientación top-down
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0

        buf = ctypes.create_string_buffer(vw * vh * 4)
        g32.GetDIBits(hdc_mem, hbmp, 0, vh, buf, ctypes.byref(bmi), 0)

        img = Image.frombuffer('RGBA', (vw, vh), buf, 'raw', 'BGRA', 0, 1)
        img = img.convert('RGB')
        img.save(output_path, format="PNG", optimize=True)

        return {
            "status": "ok",
            "path": output_path,
            "width": vw,
            "height": vh,
            "mode": "active_window" if active_window_only else "virtual_screen"
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        # Liberación estricta y garantizada de recursos GDI y Win32
        g32.SelectObject(hdc_mem, old_bmp)
        g32.DeleteObject(hbmp)
        g32.DeleteDC(hdc_mem)
        u32.ReleaseDC(0, hdc_screen)
        if hdesk:
            u32.CloseDesktop(hdesk)

if __name__ == "__main__":
    out_file = None
    active_win = False
    for arg in sys.argv[1:]:
        if arg in ["--active-window", "-w", "--active"]:
            active_win = True
        elif not out_file and not arg.startswith("-"):
            out_file = arg
    res = capture_screen(out_file, active_window_only=active_win)
    print(json.dumps(res, ensure_ascii=False))
