# Plan Técnico 016 — Pure PowerShell Native Search & Everything Daemon Purge (Erradicación Total y Playbook de Comandos Blindados)

**Rama/Spec:** `specs/016-pure-powershell-native-search-and-everything-purge/`  
**Estado:** Borrador de Arquitectura Técnica para Implementación  
**Arquitecto:** SDD Architect (Antigravity)  

---

## 1. Contexto y Motivación Arquitectónica

El asistente virtual **Akai OS Assistant** fue concebido bajo el principio innegociable **Zero-Bloatware**: consumo de CPU en reposo de ~0.00%, 0 MB de VRAM dedicada en la GPU NVIDIA RTX 2060, huella mínima de memoria RAM y cero procesos huérfanos o innecesarios en segundo plano.

### 1.1. Diagnóstico de Telemetría en Producción
A lo largo de las primeras iteraciones de Akai, se delegó la búsqueda y exploración de archivos locales en disco al motor de terceros Voidtools "Everything" (a través de su demonio `Everything.exe` y la interfaz CLI `tools/es.exe`). Sin embargo, una auditoría técnica sobre **88 sesiones de usuario reales** y **1,365 tool calls** en producción reveló deficiencias estructurales:
1. **Desuso Sistémico de la Interfaz CLI:** Akai prefirió ejecutar comandos de PowerShell nativo y scripts inline de Python más de 4 veces más que las llamadas a Everything CLI (429 ejecuciones de scripts directos frente a solo 78 invocaciones de Everything).
2. **Fragilidad Cognitiva (Alucinación de Banderas CLI):** El modelo cognitivo (Gemini en `agy.exe`) alucina periódicamente parámetros de línea de comandos para `es.exe` que no existen o son exclusivos de la interfaz gráfica (ej. `-d`, `-m`, `-l`), generando fallos sistemáticos con código de salida 1 (`exit code 1`) y forzando costosos reintentos de inferencia.
3. **Consumo Parasitario de RAM (Violación Zero-Bloatware):** Para que `es.exe` pudiera operar sin arrojar el infame "Error 8" de IPC, Akai mantenía en ejecución permanente el demonio `Everything.exe -startup`, consumiendo de forma ininterrumpida entre **20 y 40 MB de memoria RAM**, incluso durante días completos en los que el usuario no realizaba búsquedas de archivos.
4. **Acoplamiento IPC Frágil:** El soporte de Everything requería puentes Win32 (`SetThreadDesktop`, `WinSta0\Default`, detección de ventana `EVERYTHING_TASKBAR_NOTIFICATION`), agregando complejidad innecesaria al ciclo de vida del backend (`core.py`).

### 1.2. Decisión de Diseño Innegociable
Tras clarificación estratégica con el usuario (Fabricio Moreno / Azbadger):
- Se erradica completamente cualquier dependencia de Everything en Akai y en el sistema de Windows.
- Se elimina físicamente la skill `akai-search-mft` del cerebro de Akai.
- Akai migra a **PowerShell 100% nativo** para todas las tareas de búsqueda, inspección y apertura de archivos, respaldado por un **Golden Commands Playbook (Catálogo de Comandos Blindados)** y una **Lista Negra de Anti-Patrones Prohibidos** directamente inyectados en [src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md).

---

## 2. Enfoque Técnico y Arquitectura de la Solución

### 2.1. Arquitectura General y Flujo de Interacción

```mermaid
flowchart TD
    subgraph UI ["Frontend PyWebView (HTML / CSS / JS)"]
        Dock["Dock Compacto (Three.js Orbe)"]
        LeftPanel["Panel Izquierdo (Tarjetas Glassmorphism)"]
    end

    subgraph Backend ["Backend Python (src/backend/)"]
        Core["core.py (Ciclo de Vida Limpio)"]
        DaemonBridge["antigravity_daemon.py"]
        SearchEng["search_engine.py (PowerShell Nativo)"]
    end

    subgraph Brain ["Entorno Cognitivo (src/akai_brain/)"]
        AGENTS["AGENTS.md (Golden Playbook & Blacklist)"]
        Skills["Skills Oficiales (3):<br>1. akai-safe-recycle<br>2. akai-os-control<br>3. akai-ltm-memory"]
        Agy["agy.exe (Gemini Flash)"]
    end

    subgraph OS ["Sistema Operativo Windows 11"]
        PS["powershell.exe -NoProfile -NonInteractive"]
        Explorer["Windows Shell / Start-Process"]
        UserFS["Rutas Prioritarias:<br>Workspace | Desktop | Documents | Downloads"]
    end

    Dock -- "Voz / Wake Word" --> Core
    Core -- "Texto de Usuario" --> DaemonBridge
    DaemonBridge -- "Stream NDJSON" --> Agy
    Agy -.-> AGENTS
    Agy -- "run_command (PS Playbook)" --> PS
    PS -- "Get-ChildItem -ErrorAction SilentlyContinue" --> UserFS
    PS -- "Rutas encontradas" --> Agy
    Agy -- "JSON (voz, orbe, modulo_izquierdo)" --> DaemonBridge
    DaemonBridge -- "stream_callback('[Buscando archivos...]')" --> Dock
    DaemonBridge -- "Respuesta Final" --> Core
    Core -- "Renderizar Resultados" --> LeftPanel
    Core -- "Síntesis TTS" --> Dock
    LeftPanel -. "Clic del usuario o voz 'Abre [N]'" .-> Explorer
```

### 2.2. Estrategia de Búsqueda por Capas de Prioridad

Para garantizar tiempos de respuesta ultra veloces (< 1.5s) sin un índice residente en RAM:
1. **Capa 1: Rutas Prioritarias de Usuario ($HOME):**
   El 95% de los archivos y proyectos de Fabricio residen en 4 ubicaciones clave:
   - `$HOME\Workspace` (`%USERPROFILE%\Workspace`)
   - `$HOME\Desktop` (`%USERPROFILE%\Desktop`)
   - `$HOME\Documents` (`%USERPROFILE%\Documents`)
   - `$HOME\Downloads` (`%USERPROFILE%\Downloads`)
   PowerShell ejecuta un barrido multiruta en un solo comando:
   ```powershell
   Get-ChildItem -Path "$HOME\Workspace", "$HOME\Desktop", "$HOME\Documents", "$HOME\Downloads" -Filter "*<termino>*" -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 10 -ExpandProperty FullName
   ```
2. **Capa 2: Búsqueda Abierta en Toda la Unidad (Bajo Demanda):**
   Si el término no se encuentra en las rutas prioritarias o el usuario solicita explícitamente buscar en una unidad (`C:\`, `D:\`), Akai expande la búsqueda al volumen completo, siempre con `-ErrorAction SilentlyContinue` y `Select-Object -First 10` para evitar bloqueos por carpetas restringidas de sistema (`System Volume Information`, `$Recycle.Bin`).
3. **Capa 3: Apertura Directa en Windows:**
   Una vez identificada la ruta, Akai invoca la apertura mediante `Start-Process "<ruta>"` o a través de `launch_app.py "<ruta>"`. Se erradica por completo la necesidad de scripts intermediarios como `open_item.py`.

---

## 3. Detalle de Cambios por Componente y Archivo

### 3.1. `src/backend/core.py` (Desacoplamiento de Ciclo de Vida)
- **Eliminación de Arranque de Everything:**
  - En la función `main()` (líneas ~2128-2129), eliminar la invocación `se.start_everything_daemon()`.
- **Eliminación de Cierre de Everything:**
  - En `restart_akai()` (líneas ~1996-1999), retirar el bloque `search_engine_instance.stop_everything_daemon()`.
  - En `exit_akai()` (líneas ~2046-2049), retirar el bloque `search_engine_instance.stop_everything_daemon()`.
  - En el bloque de finalización de `main()` (líneas ~2295-2298), retirar la llamada `se.stop_everything_daemon()`.
- **Mantenimiento Limpio:**
  - `SearchEngine` se mantiene como servicio backend utilitario si otros módulos requieren búsqueda asíncrona interna, pero pasa a ser 100% nativo de PowerShell.

### 3.2. `src/backend/search_engine.py` (Refactorización a Motor Nativo)
- **Eliminación de Componentes de Everything:**
  - Retirar la estructura ctypes `PROCESSENTRY32W`, constantes Win32 huérfanas y dependencias asociadas a la detección de la ventana `EVERYTHING_TASKBAR_NOTIFICATION`.
  - Retirar los métodos `is_everything_running()`, `start_everything_daemon()` y `stop_everything_daemon()`.
  - Retirar la lógica de detección de rutas de `es.exe` y `Everything.exe` en `__init__`.
- **Implementación de Búsqueda Asíncrona Pura:**
  - Reescribir el método `async def search(self, filename: str = "", path: str = "", ext: str = "", limit: int = 10) -> list[str]`:
    * Si no se provee `path`, utilizar por defecto las rutas prioritarias del usuario (`$HOME\Workspace`, `$HOME\Desktop`, `$HOME\Documents`, `$HOME\Downloads`).
    * Construir el filtro seguro (`*{filename}*.{ext}` o `*{filename}*`).
    * Ejecutar `powershell.exe -NoProfile -NonInteractive -Command "..."` mediante `asyncio.create_subprocess_exec` con `creationflags=0x08000000` (`CREATE_NO_WINDOW`).
    * Aplicar `-ErrorAction SilentlyContinue` y `Select-Object -First {limit} -ExpandProperty FullName`.
    * Timeout asíncrono defensivo de 3.0s (`asyncio.wait_for`) con decodificación tolerante `utf-8` / `cp1252`.

### 3.3. `src/backend/antigravity_daemon.py` (Actualización de Estado Visual)
- En el método `send_instruction`, dentro del procesamiento de eventos de streaming `step_update`:
  - Retirar la condición:
    ```python
    if "es.exe" in tool_info or "everything" in tool_info.lower():
        status_label = "[Consultando Everything...]"
    ```
  - Reemplazarla por la detección de operaciones de búsqueda de archivos:
    ```python
    tool_info_lower = tool_info.lower()
    if any(k in tool_info_lower for k in ["get-childitem", "gci ", "dir ", "search", "find-item"]) or ("powershell" in tool_info_lower and "childitem" in tool_info_lower):
        status_label = "[Buscando archivos...]"
    elif "powershell" in tool_info_lower or tool_name in ["run_command", "command"] or "commandline" in tool_info_lower:
        status_label = "[Ejecutando PowerShell...]"
    ```
  - Garantizar que la etiqueta `[Consultando Everything...]` nunca más sea enviada a la UI.

### 3.4. `src/akai_brain/.agents/skills/akai-os-control/scripts/launch_app.py` (Limpieza de Fallback)
- Eliminar el bloque de resolución secundaria con `es.exe` (líneas ~133 a 159).
- La resolución de rutas directas existentes se mantiene inmediata con `os.path.exists(norm_path)` y `launch_target(norm_path)`.
- Si el argumento contiene una extensión y no es ruta absoluta, se verifica si existe en las carpetas base del usuario o se deja resolver por el flujo normal de aplicaciones de Windows, sin depender de binarios de Everything.

### 3.5. Eliminación de la Skill `akai-search-mft`
- Eliminar físicamente el directorio:
  `src/akai_brain/.agents/skills/akai-search-mft/`
  incluyendo `SKILL.md`, `scripts/search_mft.py` y `scripts/open_item.py`.
- Esto reduce el consumo de tokens en la inyección de skills de `agy.exe` y evita contradicciones con el nuevo Playbook.

### 3.6. Purga del Sistema de Windows y Repositorio
- Finalización de procesos: `taskkill //F //IM Everything.exe 2>/dev/null || true`.
- Eliminación del binario: `tools/es.exe` (y `es.exe` si existiera en la raíz).
- Limpieza de datos de usuario en Windows:
  * `%APPDATA%\voidtools` (`%USERPROFILE%\AppData\Roaming\voidtools`)
  * `%LOCALAPPDATA%\voidtools` (`%USERPROFILE%\AppData\Local\voidtools`)
- Implementar un script de purga automatizada e idempotente en `tools/purge_everything.py` ejecutable desde Git Bash con `./.venv/Scripts/python.exe tools/purge_everything.py`.

### 3.7. Actualización de `src/akai_brain/AGENTS.md`
- **Erradicación de Menciones Obsoletas:**
  - Eliminar toda referencia a `akai-search-mft`, `search_mft.py` y `open_item.py`.
  - Actualizar la regla de 4 skills a **3 skills nativas oficiales**:
    1. `akai-safe-recycle`
    2. `akai-os-control`
    3. `akai-ltm-memory`
- **Inyección del Golden Commands Playbook:**
  - Proveer fórmulas exactas de una sola línea para:
    1. Búsqueda rápida en rutas clave de usuario (`$HOME\Workspace`, `$HOME\Desktop`, `$HOME\Documents`, `$HOME\Downloads`).
    2. Búsqueda por extensión (`*.pdf`, `*.py`, etc.).
    3. Búsqueda de directorios/proyectos (`-Directory`).
    4. Exploración no recursiva de una carpeta (`Select-Object -First 15 Name, Length, LastWriteTime`).
    5. Búsqueda abierta en toda la unidad (`C:\`, `D:\`).
    6. Apertura nativa en el escritorio (`Start-Process "<ruta>"`, `Invoke-Item "<ruta>"` o `launch_app.py`).
- **Inyección de la Lista Negra de Anti-Patrones:**
  - ❌ Anti-Patrón 1: Anidación de comillas múltiples (`powershell -Command "..."` dentro de `python -c "..."`).
  - ❌ Anti-Patrón 2: Importación de dependencias fantasma no instaladas (`win32com`, `docx`, `requests`, `openpyxl`, `cv2`).
  - ❌ Anti-Patrón 3: Scripts kilométricos encadenados con `;`.
  - ❌ Anti-Patrón 4: Búsqueda ciega en raíz sin `-ErrorAction SilentlyContinue` ni `Select-Object -First <N>`.

---

## 4. Riesgos Técnicos, Cuellos de Botella y Mitigaciones

| Riesgo Técnico | Impacto | Estrategia de Mitigación |
| :--- | :--- | :--- |
| **Latencia de `Get-ChildItem -Recurse` en árboles profundos** | Retardo en responder al usuario si se busca desde `C:\`. | Priorizar siempre las rutas del usuario (`$HOME\Workspace`, etc.), donde el barrido toma < 600 ms en SSD NVMe. Forzar `Select-Object -First 10` para abortar el pipeline en cuanto se obtengan resultados suficientes. |
| **Excepciones de Acceso Denegado (UAC / Carpetas de Sistema)** | Traza de error de PowerShell visible en el stream o salida fallida. | Parámetro obligatorio `-ErrorAction SilentlyContinue` en todos los comandos del Playbook y en `search_engine.py`. |
| **Rutas con Espacios o Caracteres Especiales (tildes, corchetes)** | Error de parsing en PowerShell al ejecutar `Start-Process`. | Entrecomillado estricto con comillas dobles en las directivas del Playbook: `Start-Process "<ruta_completa>"`. |
| **Procesos Colgados o Comandos Lentos** | Bloqueo temporal del hilo asíncrono. | Uso de `asyncio.wait_for(timeout=3.0)` en `search_engine.py` y `CREATE_NO_WINDOW` para ejecución limpia en segundo plano. |
| **Eliminación Idempotente de Voidtools** | Fallo si las carpetas de AppData no existen o ya fueron borradas. | Verificación defensiva previa con `os.path.exists()` y captura silenciosa de excepciones. |

---

## 5. Verificación y Estrategia Zero-Bloatware

1. **Pruebas de Proceso y Memoria:**
   - Comprobación mediante `tasklist` y PowerShell de que **cero** instancias de `Everything.exe` o `es.exe` corren en Windows tras iniciar Akai.
   - Verificación de liberación neta de 20 a 40 MB de memoria RAM del sistema.
   - Verificación de uso de CPU en reposo de ~0.00% y 0 MB de VRAM en RTX 2060.
2. **Pruebas de Búsqueda y Apertura:**
   - Búsqueda en rutas prioritarias completada en < 1.5 segundos.
   - Apertura exitosa de un archivo localizado mediante `Start-Process` al recibir la instrucción por voz o clic.
3. **Pruebas de UI:**
   - Verificación visual en el orbe de PyWebView del estado `[Buscando archivos...]`.
   - Ausencia total de la cadena `[Consultando Everything...]`.
