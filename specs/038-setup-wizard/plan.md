# Plan de Arquitectura — Spec 038: Instalador Portable / Setup Wizard Guiado de Despliegue

> **Spec de referencia:** [spec.md](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/specs/038-setup-wizard/spec.md)  
> **Nivel SDD:** `/sdd-team` (multi-subsistema: build/empaquetado Inno Setup 6, provisión silenciosa PowerShell/Python, integración SO, desinstalador y tests `unittest`)  
> **Cumplimiento constitucional:** Zero-Bloatware (sin Electron/Tauri, sin PyInstaller), código fuente editable (`ReadOnly=0`), cero ventanas negras (`CREATE_NO_WINDOW`), sin `tasklist`, cero cambios en archivos legacy (`core.py`, `app.js`, `styles.css`, `expanded.*`).

---

## 1. Arquitectura General y Diseño Modular

Toda la solución vive aislada bajo `installer/` + `tests/test_spec038_setup_wizard.py` + actualización mínima de `.gitignore`, sin añadir dependencias externas a `requirements.txt` ni modificar código legacy de runtime.

### 1.1. Árbol de Archivos a Crear / Modificar

| Archivo | Rol | Límite Modular / Restricción |
| :--- | :--- | :--- |
| `.gitignore` *(modificar)* | Ignorar artefactos pesados de build (`installer/dist/`, `installer/cache/`, `installer/build/`, `*.exe`). | Solo anexar bloque Spec 038. |
| `installer/payload_manifest.py` *(nuevo)* | Lógica pura Python (stdlib): lista blanca/negra determinista del payload, patrones de datos personales compartidos, auditoría anti-secretos/anti-`ReadOnly`, copia a *staging*, creación de `src/akai_brain/.git` (`0` bytes) y emisión de `manifest.json` con SHA-256. | `<= 320` líneas, funciones `<= 80` líneas, `0` deps externas. |
| `installer/build_installer.py` *(nuevo)* | Orquestador de build reproducible (stdlib): detecta/instala Inno Setup 6 (`ISCC.exe`), descarga/cachea los 3 binarios embebidos en `installer/cache/`, genera *staging* limpio en `installer/build/staging/`, invoca `ISCC.exe` y valida `installer/dist/Akai-Setup.exe` + limpieza. | `<= 380` líneas, funciones `<= 80` líneas, `0` deps externas. |
| `installer/scripts/provision_helper.py` *(nuevo)* | Helper Python ejecutable con `.venv\Scripts\python.exe` (stdlib + `requests` ya incluido en `requirements.txt`): descarga atómica de modelos base de OpenWakeWord (`melspectrogram.onnx`, `embedding_model.onnx`), verificación de paquetes críticos post-`pip` y sonda estricta de Python 3.11 real (anti-stub). | `<= 280` líneas, funciones `<= 80` líneas. |
| `installer/scripts/provision_akai.ps1` *(nuevo)* | Ejecutor oculto PowerShell 5.1+ de los pasos `1..4`, chequeos de permisos/prerrequisitos, cierre ordenado de instancias activas vía CIM (**sin `tasklist`**), elevación UAC puntual (`runas`) y vinculación Git opcional HTTPS (`main`). Emite `progress.json` atómico e `install.log`. | Sin ventanas visibles, rutas UTF-8 entrecomilladas, idempotente por paso. |
| `installer/scripts/uninstall_akai.ps1` *(nuevo)* | Helper de desinstalación (`keep` vs `purge`): cierre ordenado de procesos estrictamente anclados a `{app}` vía `Get-CimInstance Win32_Process` (sin `tasklist`), eliminación de `Akai.lnk` en Menú Inicio y Startup (`SHChangeNotify`), preservación exacta de datos personales en modo `keep` o borrado 100% en `purge`. | Se instala en `{app}\uninstall\uninstall_akai.ps1`. |
| `installer/akai_setup.iss` *(nuevo)* | Script nativo Inno Setup 6 (`Akai-Setup.exe`, UI 100% español, `PrivilegesRequired=lowest`, `DefaultDirName={localappdata}\Akai`). Incluye páginas personalizadas (opciones Git, progreso real 4 pasos con **`Reintentar paso`**), ejecución oculta vía WinAPI `CreateProcessW` (`CREATE_NO_WINDOW = $08000000`), arranque encadenado post-Finalizar y diálogo dual del desinstalador. | Cero `.bat` en Escritorio; `flags: dontcopy` para runtimes/helpers temporales. |
| `tests/test_spec038_setup_wizard.py` *(nuevo)* | Suite `unittest` (stdlib, `0` deps externas) cubriendo lógica pura de `payload_manifest.py`, `build_installer.py` (mocks de red/ISCC), `provision_helper.py` y contratos estáticos de `.iss` / `.ps1` / `.gitignore`. | `<= 420` líneas, funciones `<= 80` líneas. |

> **Higiene de `{app}`:** `provision_akai.ps1` y `provision_helper.py` se empaquetan en `Akai-Setup.exe` con `Flags: dontcopy` y se extraen solo en `{tmp}\akai_helpers\` durante la instalación. En `{app}` únicamente queda el árbol editable del proyecto + `src/akai_brain/.git` (`0` bytes) + `uninstall\` (`unins000.*`, `uninstall_akai.ps1`).

### 1.2. Flujo de Datos y Arquitectura Asíncrona en el Wizard

```mermaid
flowchart TD
    A["build_installer.py"] --> B["ISCC.exe (auto-install si falta)"]
    A --> C["installer/cache/ (Python 3.11.9, VC++ x64, WebView2)"]
    A --> D["payload_manifest.py -> installer/build/staging/"]
    B & C & D --> E["installer/dist/Akai-Setup.exe"]

    E --> F["Wizard UI (Inno Setup 6, PrivilegesRequired=lowest)"]
    F --> G["Validacion ruta escribible / UAC puntual si protegida"]
    G --> H["Paso 1: Payload limpio + ReadOnly=0 + src/akai_brain/.git (0 B)"]
    H --> I["Paso 2: VC++ x64 + WebView2 (runas puntual, tolera 0x80040902) + Python 3.11.9 anti-stub"]
    I --> J["Paso 3: .venv (reuso/recreacion) + pip -r requirements.txt + OpenWakeWord ONNX atomico"]
    J --> K["Paso 4: setup_system_integration.py (StartMenu/Startup) + Git HTTPS main opcional"]
    H & I & J & K -. "progress.json atomico + CreateProcessW(CREATE_NO_WINDOW)" .-> F
    I & J & K -. "Fallo -> UI diagnostico + Reintentar paso" .-> F
    K --> L["Finalizar: Iniciar A.K.A.I. (.venv/Scripts/pythonw.exe src/backend/core.py)"]
```

### 1.3. Decisiones Técnicas Clave

1. **Cero consolas negras garantizado por WinAPI (`CreateProcessW`):**
   * `akai_setup.iss` importa `CreateProcessW`, `WaitForSingleObject`, `GetExitCodeProcess`, `TerminateProcess`, `CloseHandle` y `ShellExecuteExW` desde `kernel32.dll`/`shell32.dll`.
   * Todo subproceso no elevado usa `dwCreationFlags = $08000000` (`CREATE_NO_WINDOW`) con `STARTUPINFOW.dwFlags = STARTF_USESHOWWINDOW` y `wShowWindow = SW_HIDE`.
   * El bucle de espera en Pascal Script espera en tramos de `100 ms` llamando a la bomba de mensajes de la UI Inno Setup (evitando congelamiento *"No responde"*) y leyendo `progress.json` para actualizar barra de progreso, estado del paso y últimos logs.
2. **Instalación limpia de Inno Setup 6 y binarios embebidos (`build_installer.py`):**
   * Búsqueda de `ISCC.exe` en: `PATH`, `C:\Program Files (x86)\Inno Setup 6\ISCC.exe`, `C:\Program Files\Inno Setup 6\ISCC.exe`, `%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe`.
   * Si falta: intenta `winget install --id JRSoftware.InnoSetup -e --silent --accept-package-agreements --accept-source-agreements`; como fallback descarga el instalador oficial de Inno Setup 6 y lo instala silenciosamente (`/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER`).
   * Los 3 binarios embebidos se descargan a `installer/cache/` (verificando tamaño mínimo y firma PE `MZ` + SHA-256 cacheado en `installer/cache/checksums.json`):
     * `python-3.11.9-amd64.exe` (`https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe`, ~25.4 MB).
     * `vc_redist.x64.exe` (`https://aka.ms/vs/17/release/vc_redist.x64.exe`, ~24.2 MB).
     * `MicrosoftEdgeWebview2Setup.exe` (`https://go.microsoft.com/fwlink/p/?LinkId=2124703`, ~1.7 MB, Evergreen Bootstrapper).
   * Los binarios se incluyen con `Flags: dontcopy` y se extraen con `ExtractTemporaryFile()` **solo** si el Paso 2 detecta que faltan.
3. **Detección exacta de prerrequisitos (Paso 2):**
   * **VC++ x64:** verifica `%SystemRoot%\System32\msvcp140.dll` (`FileVersion.FileMajorPart >= 14`), `vcruntime140.dll`, `vcruntime140_1.dll` **y** registro `HKLM\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\X64` (`Installed == 1`) / `WOW6432Node`.
     * Ejecución elevada puntual (`runas`): `vc_redist.x64.exe /install /quiet /norestart`.
     * Códigos de éxito: `0`, `3010` (reinicio recomendado; continuar con aviso en log), `1638` (versión más nueva ya instalada).
   * **WebView2 Runtime:** GUID `{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}` comprobado en `HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\...`, `HKLM\SOFTWARE\Microsoft\EdgeUpdate\Clients\...`, `HKCU\Software\Microsoft\EdgeUpdate\Clients\...` (`pv` no vacío y `!= 0.0.0.0`) y ruta nativa `EdgeWebView\Application\*\msedgewebview2.exe` en `Program Files (x86)`, `Program Files` y `%LOCALAPPDATA%`.
     * Ejecución: `MicrosoftEdgeWebview2Setup.exe /silent /install` (elevada vía `runas` si se requiere a nivel sistema).
     * Códigos de éxito: `0`, `3010`, `-2147219198` (`0x80040902`, versión igual o superior ya instalada).
   * **Python 3.11 real (anti-stub):** consulta claves de registro `HKCU`/`HKLM`/`WOW6432Node` `Python\PythonCore\3.11\InstallPath`, rutas estándar (`%LOCALAPPDATA%\Programs\Python\Python311\python.exe`, `C:\Program Files\Python311\python.exe`) y `Get-Command python,python3.11 -All`. Descarta cualquier ruta bajo `\Microsoft\WindowsApps\` o *reparse point* / `0` bytes; valida cada candidato con `timeout=5s`:
     `python.exe -c "import sys,struct,venv; print(f'{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}|{struct.calcsize(\"P\")*8}|{sys.executable}')"`
     aceptando solo salida `^3\.11\.\d+\|64\|.+$` y sin `WindowsApps`.
     * Si falta: instala `python-3.11.9-amd64.exe` *per-user* (sin UAC):
       `/quiet InstallAllUsers=0 TargetDir="<LocalAppData>\Programs\Python\Python311" PrependPath=1 Include_test=0 Include_doc=0 Include_launcher=0 Include_pip=1 SimpleInstall=1`
       (`Include_launcher=0` evita requerir elevación UAC para `py.exe`).
4. **Descarga atómica de modelos base OpenWakeWord (hallazgo verificado en `.venv`):**
   * `openwakeword.utils.download_models(model_names=[])` descarga modelos wake word no deseados (`alexa`, `hey_jarvis`, etc.), usa `requests.get()` sin `timeout` y no borra archivos truncados en caso de corte de red (causando falsos *skips* en reintentos).
   * Por ello, `provision_helper.py` lee `openwakeword.FEATURE_MODELS` (`melspectrogram`, `embedding`), deriva las URLs `.onnx` (`.replace(".tflite", ".onnx")`), y las descarga en `Path(openwakeword.__file__).parent / "resources" / "models"` usando:
     * `requests.get(url, stream=True, timeout=(10, 60))` + `raise_for_status()`.
     * Escritura a `<archivo>.tmp` y reemplazo atómico con `os.replace()`.
     * Validación mínima de tamaño (`>= 65536` bytes) y borrado previo de cualquier `.onnx` corrupto/truncado para garantizar reintentos limpios.
5. **Reutilización inteligente de `.venv` y tolerancia a `stderr` de `pip`:**
   * En reinstalación, prueba `{app}\.venv\Scripts\python.exe -c "import sys,struct,pip; assert sys.version_info[:2]==(3,11) and struct.calcsize('P')*8==64"`. Si pasa, reutiliza `.venv`; si falta, falla o cambió versión base, elimina `.venv` y lo recrea con el Python 3.11 real validado.
   * Ejecuta `.venv\Scripts\python.exe -m pip install --disable-pip-version-check --no-input --timeout 60 --retries 2 -r "{app}\requirements.txt"`.
   * Juzga éxito únicamente por `returncode == 0` y verificación de importación de `pystray`, `PIL`, `psutil`, `openwakeword`, `webview`, `edge_tts`, `requests` (ignorando avisos informativos en `stderr`).
6. **Integración nativa (Paso 4) y vinculación Git HTTPS `main`:**
   * Invoca `{app}\.venv\Scripts\python.exe "{app}\tools\setup_system_integration.py"` con `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8` y `cwd={app}` (crea `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Akai.lnk` y `Startup\Akai.lnk` vía `pythonw.exe`, refresca `SHChangeNotify`, `0` archivos `.bat` en Escritorio).
   * Si la casilla Git está activa:
     * Comprueba `git --version`. Si falta `git`, registra `state="warning"` con mensaje claro en español y **no falla** el Paso 4.
     * Si `git` existe y `{app}\.git` aún no existe:
       1. `git -C "{app}" init -b main` (fallback `init` + `checkout -B main`).
       2. `git -C "{app}" config --local core.longpaths true`.
       3. `git -C "{app}" remote add origin https://github.com/azbadger-dev/akai-assistant.git`.
       4. `git -C "{app}" fetch --depth 1 origin main`.
       5. `git -C "{app}" reset --mixed origin/main` (**nunca** `--hard` ni `clean`, preservando datos locales y archivos modificados).
       6. `git -C "{app}" branch --set-upstream-to=origin/main main`.
       7. Aserción `git -C "{app}" check-ignore -q src/akai_brain/.git` (exit `0`), garantizando compatibilidad total de `git pull` con el marcador `0` bytes de `agy.exe`.
7. **Cierre ordenado de instancias (sin `tasklist`) y desinstalación dual:**
   * `src/backend/single_instance.py` utiliza `Global\Akai_OS_Assistant_SingleInstance_Mutex` (fallback `Local\...`) y no expone comando `SHUTDOWN` IPC.
   * Sin tocar `single_instance.py` ni usar `tasklist`, `provision_akai.ps1` / `uninstall_akai.ps1` localizan procesos estrictamente anclados a `{app}` mediante `Get-CimInstance Win32_Process`:
     * Normaliza `$prefix = [IO.Path]::GetFullPath($AppDir).TrimEnd('\') + '\'`.
     * Selecciona únicamente procesos cuyo `ExecutablePath` inicie con `$prefix` (ej. `{app}\.venv\Scripts\pythonw.exe`) o procesos `python*.exe` cuyo `CommandLine` contenga `$prefix` junto con `core.py` (incluidos procesos hijos cuyo `ParentProcessId` pertenezca al conjunto).
     * Intenta cierre ordenado (`CloseMainWindow()` + espera hasta `5 s`) y, solo si persiste activo, ejecuta `Stop-Process -Id $pid -Force` (WinAPI `TerminateProcess`). Verifica `0` procesos restantes vinculados a `{app}` (nunca toca Python ajenos).
   * En desinstalación, Inno Setup `[Code]` muestra un diálogo nativo en español con 3 botones claros:
     1. **`Conservar datos personales`** (`-Mode keep`)
     2. **`Borrado 100% completo`** (`-Mode purge`)
     3. **`Cancelar`**

### 1.4. Fuente Única de Verdad: Whitelist / Blacklist del Payload y Datos Personales

* **Incluido en payload (whitelist):** `src/backend/`, `src/frontend/`, `src/akai_brain/`, `models/`, `blueprints/`, `tools/`, `assets/`, `requirements.txt`, `.env.example`, `.gitignore`, `README.md` *(si existe)*, `docs/constitution.md` *(si existe)*.
* **Excluido del payload (blacklist estricta):** `.env`, `config.json`, `USER.md`, `.git-archive-log.md`, `src/akai_brain/long_term_memory.json`, `src/akai_brain/last_session_context.json`, `src/akai_brain/fast_path_config.json`, `src/akai_brain/lighting_*.json`, `src/akai_brain/tuya_devices.json`, `src/akai_brain/tinytuya.json`, `src/akai_brain/devices.json`, `src/akai_brain/mcp_config.json`, `src/akai_brain/.git`, `src/akai_brain/.venv_mcp/`, `assets/cached_fastpath/`, `.venv/`, `.vscode/`, `.git/`, `logs/`, `scratch/`, `__pycache__/`, `*.pyc`, `*.bak`, `*.log`, `*.tmp`, `*.corrupt.bak`, `*.exe`.
* **Datos personales preservados** (en reinstalación y en desinstalación `keep`): `.env`, `config.json`, `USER.md`, `src/akai_brain/long_term_memory.json(.bak)`, `src/akai_brain/last_session_context.json`, `src/akai_brain/fast_path_config.json(.bak)`, `src/akai_brain/lighting_*.json`, `src/akai_brain/tuya_devices.json(.bak)`, `src/akai_brain/tinytuya.json`, `src/akai_brain/devices.json`, `src/akai_brain/mcp_config.json`.
* **Nota `ReadOnly`:** tanto en *staging* (`payload_manifest.py`) como tras el despliegue en `{app}` (`provision_akai.ps1`), se limpia `FILE_ATTRIBUTE_READONLY` en todos los archivos y carpetas del payload, y se asegura que `src/akai_brain/.git` sea un archivo regular vacío (`0` bytes).

---

## 2. Contrato Exacto de Entrada / Salida de Datos (Bloque Obligatorio)

### 2.1. `installer/build_installer.py` (CLI de Compilación)

| Aspecto | Especificación |
| :--- | :--- |
| **Comando** | `./.venv/Scripts/python.exe installer/build_installer.py [--skip-cache-download] [--skip-iscc-install] [--output installer/dist/Akai-Setup.exe] [--dry-run] [--version 1.0.0]` |
| **Entradas** | Árbol del repositorio (`--repo-root`, default raíz), `installer/cache/` (o red para poblarlo), `ISCC.exe` (o instalación automática de Inno Setup 6). |
| **Salidas en disco** | `installer/cache/{python-3.11.9-amd64.exe,vc_redist.x64.exe,MicrosoftEdgeWebview2Setup.exe,checksums.json}`, `installer/build/staging/` + `manifest.json` *(limpiado al finalizar salvo `--keep-staging`)*, `installer/dist/Akai-Setup.exe`. |
| **Códigos de salida** | `0`: build y auditoría OK. `2`: argumento inválido. `3`: fallo auditoría de privacidad/payload (fuga detectada o `ReadOnly` persistente). `4`: fallo descarga/hash de binarios en `cache/`. `5`: no se pudo obtener/instalar `ISCC.exe`. `6`: fallo de compilación `ISCC.exe`. |

### 2.2. `installer/scripts/provision_helper.py` (CLI Interno)

| Subcomando | Entrada | Salida JSON (`stdout` última línea y/o `--status-file`) | Exit Codes |
| :--- | :--- | :--- | :--- |
| `validate-python` | `--python <ruta>` | `{"valid": bool, "version": "3.11.9", "bits": 64, "executable": "...", "reason": ""}` | `0` válido, `10` inválido/stub `WindowsApps`. |
| `download-oww` | `--status-file <path> [--cancel-file <path>] [--timeout 60]` | Actualiza `progress.json` + línea final `{"ok": bool, "models": ["melspectrogram.onnx", "embedding_model.onnx"], "error_code": "", "error_detail": ""}` | `0` OK, `20` fallo red/HTTP, `21` validación tamaño/corrupto, `130` cancelado. |
| `verify-deps` | `--packages pystray,PIL,psutil,openwakeword,webview,edge_tts,requests` | `{"ok": bool, "missing": []}` | `0` todos importables, `22` faltan paquetes. |

### 2.3. `installer/scripts/provision_akai.ps1` (Contrato Inno Setup ↔ PowerShell)

| Parámetro | Tipo / Valores | Descripción |
| :--- | :--- | :--- |
| `-Step` | `check-dir \| stop-processes \| step1 \| step2 \| step3 \| step4` | Unidad atómica ejecutable e idempotente. |
| `-AppDir` | `string` (ruta absoluta UTF-8) | Carpeta destino elegida por el usuario (soporta espacios y acentos). |
| `-CacheDir` | `string` (`{tmp}\akai_prereqs`) | Carpeta temporal con instaladores embebidos extraídos bajo demanda. |
| `-HelperDir` | `string` (`{tmp}\akai_helpers`) | Carpeta temporal con `provision_helper.py`. |
| `-StatusFile` | `string` (`%TEMP%\akai_setup_<id>\progress.json`) | Archivo JSON de estado actualizado atómicamente (`*.tmp` → `Move-Item -Force`). |
| `-LogFile` | `string` (`%TEMP%\akai_setup_<id>\install.log`) | Log UTF-8 persistente de diagnóstico técnico. |
| `-CancelFile` | `string` (`%TEMP%\akai_setup_<id>\cancel.flag`) | Bandera de cancelación cooperativa creada por Inno Setup. |
| `-LinkGit` | `switch` | Activa vinculación Git HTTPS `origin` (`main`) en `step4`. |
| `-ElevatedOnly` | `switch` | Flag interno para la invocación puntual UAC (`runas`) de VC++ x64 / WebView2 en `step2`. |
| `-SessionId` | `string` | Identificador único de sesión de instalación. |

#### Esquema de `progress.json` (`schema_version: 1`)

```json
{
  "schema_version": 1,
  "session_id": "20261219T183000Z_a1b2c3",
  "step": 3,
  "step_name": "Entorno virtual y dependencias",
  "substep": "pip_install",
  "percent": 62,
  "state": "running",
  "message": "Instalando dependencias de Python...",
  "error_code": "",
  "error_detail": "",
  "log_tail": "Downloading onnxruntime...",
  "timestamp": "2026-12-19T18:31:12Z"
}
```

* **Valores de `state`:** `"running" | "succeeded" | "warning" | "failed" | "cancelled"`.
* **Códigos de salida de `provision_akai.ps1`:**
  * `0`: Éxito (`succeeded` o `warning` no bloqueante como Git ausente o `3010`).
  * `10`: Ruta no escribible / requiere elevación (`DIR_NOT_WRITABLE`).
  * `11`: Fallo cierre de instancia activa (`PROCESS_STOP_FAILED`).
  * `20`: UAC cancelado por el usuario (`UAC_CANCELLED`).
  * `21`: Fallo instalando VC++ x64 (`VCREDIST_FAILED`).
  * `22`: Fallo instalando WebView2 (`WEBVIEW2_FAILED` / `WEBVIEW2_NETWORK_ERROR`; **nota:** `-2147219198` / `0x80040902`, `3010` y `0` retornan exit `0`).
  * `23`: Fallo instalando/validando Python 3.11.9 real (`PYTHON_INSTALL_FAILED`).
  * `30`: Fallo creando `.venv` (`VENV_CREATE_FAILED`).
  * `31`: Fallo en `pip install -r requirements.txt` (`PIP_INSTALL_FAILED`).
  * `32`: Fallo descargando modelos OpenWakeWord (`OWW_DOWNLOAD_FAILED`).
  * `33`: Verificación de paquetes críticos fallida (`DEPS_VERIFY_FAILED`).
  * `40`: Fallo en `tools/setup_system_integration.py` o ausencia de `Akai.lnk` (`INTEGRATION_FAILED`).
  * `41`: Fallo de red/comando al vincular Git (`GIT_LINK_FAILED`).
  * `130`: Cancelado limpiamente por usuario (`USER_CANCELLED`).

### 2.4. `installer/scripts/uninstall_akai.ps1`

| Parámetro | Tipo / Valores | Salida / Exit Codes |
| :--- | :--- | :--- |
| `-AppDir` | `string` (ruta `{app}`) | `0`: éxito completo. |
| `-Mode` | `stop-only \| keep \| purge` | `11`: no se pudo cerrar proceso activo en `{app}`. |
| `-LogFile` | `string` *(opcional)* | `12`: error parcial removiendo archivos bloqueados (detalle en log). |

### 2.5. Arranque Encadenado Post-Finalizar (`akai_setup.iss`)

* Checkbox en `wpFinished`, marcado por defecto: **"Iniciar A.K.A.I. al finalizar"**.
* Comando desacoplado (`ewNoWait`, `SW_HIDE`, sin esperar cierre):
  * Ejecutable: `{app}\.venv\Scripts\pythonw.exe`
  * Argumentos: `"{app}\src\backend\core.py"` *(sin `--startup` ni `--wake`, para disparar el flujo estándar de 1.ª presentación → Onboarding → reinicio `--post-onboarding` → 2.ª presentación → System Tray).*
  * `WorkingDir`: `{app}`
* Accesos directos generados por `tools/setup_system_integration.py` (verificados en `step4`):
  * `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Akai.lnk` → `pythonw.exe src\backend\core.py --wake`
  * `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Akai.lnk` → `pythonw.exe src\backend\core.py --startup`

---

## 3. Modos de Fallo y Fallbacks Cubiertos (Bloque Obligatorio)

| Modo de fallo | Detección | Comportamiento / Fallback (`Fail Gracefully`) |
| :--- | :--- | :--- |
| **Sin internet durante Paso 3 (`pip` / OpenWakeWord)** | Exit code `31`/`32` o timeout `requests`/`pip` (`timeout=60s`). | Pasos 1 y 2 quedan preservados. Wizard **no cierra**, muestra diagnóstico claro en español y habilita **`Reintentar paso`** retomando solo Paso 3. Archivos `.tmp`/`.onnx` truncados se eliminan antes de reintentar. |
| **Sin internet durante WebView2 bootstrapper (Paso 2)** | Exit code no tolerado de `MicrosoftEdgeWebview2Setup.exe`. | Muestra error claro en español (`WEBVIEW2_NETWORK_ERROR`) y habilita **`Reintentar paso`**. |
| **WebView2 ya instalado (versión igual o superior)** | Exit code `-2147219198` (`0x80040902`) o `3010`. | Se trata como **éxito**, se registra en `install.log` y el flujo continúa sin alerta ni aborto. |
| **Stub de Microsoft Store (`WindowsApps\python.exe`)** | Filtro de ruta `\Microsoft\WindowsApps\`, *reparse point*, `0` bytes o salida inválida de sonda Python. | Se descarta y se instala offline `python-3.11.9-amd64.exe` embebido *per-user* (`Include_launcher=0`), re-validando la ruta real resultante antes de Paso 3. |
| **Cancelación de UAC (`runas`)** | `ShellExecuteExW` retorna error `1223` (`ERROR_CANCELLED`). | No aborta ni cierra el wizard; muestra *"Se canceló la autorización de administrador requerida para \<componente\>."* y habilita **`Reintentar paso`** (o cancelar). |
| **Ruta protegida o sin permisos de escritura** | Sonda de escritura temporal en `NextButtonClick(wpSelectDir)` falla (`UnauthorizedAccessException`). | Antes de copiar un solo archivo, informa en español y ofrece: (a) relanzar Setup elevado con `/DIR="<ruta>"` o (b) elegir otra carpeta escribible (ej. `%LOCALAPPDATA%\Akai`). |
| **Rutas con espacios y caracteres Unicode / tildes** | Todas las llamadas usan arrays de args / comillas dobles, `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8` y variables de entorno en `WScript.Shell`. | Probado determinísticamente con ruta simulada `C:\Users\María José\Mis Programas\A.K.A.I. OS`. |
| **Reinstalación con app abierta y datos personales** | Detección CIM estrictamente acotada a `{app}` en `stop-processes` + whitelist de preservación. | Cierra solo los procesos de `{app}` (`CloseMainWindow` 5s → `Stop-Process -Force`, `0` `tasklist`). Preserva `.env`, `config.json`, memorias LTM y reutiliza `.venv` válido (solo lo recrea si está dañado o cambió versión). |
| **Cancelación a mitad de instalación** | Confirmación en español → crea `cancel.flag` → termina árbol de procesos hijos de la sesión (`130`). | Limpia artefactos parciales temporales y accesos directos rotos de esa sesión nueva, **sin borrar** datos personales previos si era una reinstalación. |
| **Git no instalado al marcar opción Git** | `Get-Command git` retorna vacío en Paso 4. | Emite `state="warning"` con explicación amable en español y completa la instalación exitosamente sin forzar descarga de Git. |
| **Conflicto entre `src/akai_brain/.git` y raíz Git** | `git init -b main` + `fetch --depth 1` + `reset --mixed origin/main` + `check-ignore -q src/akai_brain/.git`. | `src/akai_brain/.git` (`0` bytes) permanece ignorado y sin tratarse como submódulo; datos locales intactos y `git pull` operativo. |
| **Warnings de `pip` en `stderr`** | `pip` escribe avisos (`NOTICE`/`WARNING`) en `stderr` pero sale con `0`. | Se evalúa estrictamente `returncode == 0` + `verify-deps`, evitando falsos fallos. |
| **Error descargando/instalando ISCC o binarios en build** | `build_installer.py` captura excepción de red/checksum/subproceso. | Sale con código específico (`4`/`5`/`6`), elimina `.tmp` parciales y nunca emite un `Akai-Setup.exe` corrupto o con payload inseguro. |

---

## 4. Estrategia de Pruebas Deterministas Reproducibles (Bloque Obligatorio)

### 4.1. Pruebas Unitarias Stdlib (`unittest`, `0` Dependencias Externas)

Ejecución en Git Bash:
```bash
./.venv/Scripts/python.exe -m unittest tests/test_spec038_setup_wizard.py -v
```

Casos cubiertos determinísticamente (sin red real ni instalaciones del sistema):
1. **`payload_manifest.py`:** whitelist exacta, rechazo/exclusión garantizada de todos los secretos y datos personales (`.env`, `config.json`, `USER.md`, `long_term_memory.json`, `fast_path_config.json`, `lighting_*.json`, `tuya_devices.json`, `mcp_config.json`, `.venv/`, `.venv_mcp/`, `cached_fastpath/`, `__pycache__/`, `*.pyc`, `*.bak`, `logs/`), auditoría que **falla** si se inyecta un secreto prohibido, limpieza de `ReadOnly`, creación de `src/akai_brain/.git` (`0` bytes) y tolerancia a rutas con espacios y acentos.
2. **`build_installer.py`:** detección de `ISCC.exe` con mock de rutas, fallback de instalación automática simulado, verificación de caché/hash PE `MZ` + SHA-256 (detectando descarga corrupta), y códigos de salida `3`/`4`/`5`/`6`.
3. **`provision_helper.py`:** rechazo estricto de `WindowsApps\python.exe`, aceptación de `3.11.9|64`, rechazo de `3.12`/`3.10`/`32-bit`, descarga atómica OpenWakeWord con servidor mock (`.tmp` → rename, borrado de truncado `< 64 KB`, manejo de timeout/HTTP 500, respeto de `cancel.flag`).
4. **Contratos estáticos e higiene:**
   * `installer/akai_setup.iss` contiene `PrivilegesRequired=lowest`, `DefaultDirName={localappdata}\Akai`, `A.K.A.I. OS Assistant`, `CREATE_NO_WINDOW` (`$08000000`), `Reintentar paso`, `Iniciar A.K.A.I. al finalizar` marcado por defecto, y tolera `-2147219198` (`0x80040902`).
   * `installer/scripts/provision_akai.ps1` y `uninstall_akai.ps1` tienen **0** referencias ejecutables a `tasklist`, **0** creación de `.bat` en Escritorio, contienen URL HTTPS `https://github.com/azbadger-dev/akai-assistant.git` + rama `main`, usan `Get-CimInstance Win32_Process` y comparten exactamente la misma lista de preservación de datos personales que `payload_manifest.py`.
   * `.gitignore` ignora `installer/dist/`, `installer/cache/`, `installer/build/`, `*.exe`.

### 4.2. Harness Base Obligatorio y Modularidad

```bash
./.venv/Scripts/python.exe tools/qa_baseline.py --all
```
Valida compilación, higiene Git, privacidad, recursos, presupuesto de gobernanza, suite `unittest` y techos de modularidad (`<= 850` líneas por módulo Python, `<= 120` por función).

### 4.3. Validación de Build y Auditoría Real de Payload

```bash
./.venv/Scripts/python.exe installer/build_installer.py --keep-staging
```
Inspección del directorio `installer/build/staging/` y `manifest.json` confirmando `0` secretos, `0` atributos `ReadOnly`, `src/akai_brain/.git` de `0` bytes y emisión de `installer/dist/Akai-Setup.exe` con `git status` limpio (sin binarios rastreados).

### 4.4. Pruebas Reales E2E en Entorno Windows (PyWebView / Windows Sandbox)

Detalladas paso a paso en [testing-checklist.md](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/specs/038-setup-wizard/testing-checklist.md), cubriendo:
* Instalación limpia en *Windows Sandbox* (sin VC++, sin WebView2, solo stub `WindowsApps\python.exe`).
* Desconexión/reconexión de red en Paso 3 + botón **`Reintentar paso`**.
* Ruta con espacios y acentos.
* Reinstalación sobre instancia abierta preservando datos personales y reutilizando `.venv`.
* Vinculación Git HTTPS `main` + `git pull` real sin conflicto con `src/akai_brain/.git`.
* Arranque encadenado real hacia PyWebView (1.ª presentación → Onboarding → `--post-onboarding` → 2.ª presentación → System Tray).
* Desinstalación oficial en ambos modos (**Conservar datos personales** y **Borrado 100% completo**).

---

## 5. Riesgos y Mitigaciones Conocidas

1. **Inno Setup 6.0–6.2 vs 6.3+ (`ArchitecturesAllowed`):** usar `ArchitecturesAllowed=x64` y `ArchitecturesInstallIn64BitMode=x64` (compatibles con toda la serie Inno Setup 6.x) en lugar de `x64compatible` exclusivo de 6.3+.
2. **WebView2 Evergreen Bootstrapper offline:** el instalador embebido (~1.7 MB) requiere red únicamente si WebView2 falta en el PC destino. Mitigación: error explícito en español + **`Reintentar paso`** (manteniendo el peso del `.exe` acotado según RF-04).
3. **SmartScreen / Antivirus (binario sin firma EV/OV):** fuera de alcance comercial. Mitigación: metadatos completos (`AppPublisher`, `VersionInfoDescription`), scripts `.ps1` claros sin ofuscación y checksum SHA-256 emitido por `build_installer.py`.
4. **Archivos del desinstalador vs `git pull`:** `{app}\uninstall\` queda sin seguimiento en Git; `git pull` funciona sin conflictos mientras el repositorio remoto no cree archivos con esos nombres exactos.
5. **Requerimiento de red en *Windows Sandbox*:** al probar `CA-03`, asegurarse de que el archivo `.wsb` mantenga `<Networking>Enable</Networking>` para Paso 3 (y alternar desconexión para probar `CA-05`).
