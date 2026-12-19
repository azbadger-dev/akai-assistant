# Tareas Atómicas — Spec 038: Instalador Portable / Setup Wizard Guiado de Despliegue

> **Referencia de diseño:** [plan.md](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/specs/038-setup-wizard/plan.md)  
> **Checklist de QA:** [testing-checklist.md](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger’s%20Kernel%20Automated%20Intelligence)/specs/038-setup-wizard/testing-checklist.md)  
> **Restricción global:** todos los módulos Python `<= 850` líneas y funciones `<= 120` líneas; `0` dependencias nuevas en `requirements.txt`; `0` ediciones en archivos legacy (`core.py`, `app.js`, `styles.css`, `expanded.*`); `0` uso de `tasklist`.

---

## Fase 1 — Higiene de Repositorio y Motor de Payload Limpio

- [x] **T-01: Actualizar `.gitignore` para artefactos de empaquetado**
  - **Archivos:** `.gitignore`
  - **Criterio de fin:** Anexar bloque Spec 038 ignorando `installer/dist/`, `installer/cache/`, `installer/build/` y `*.exe` sin alterar reglas existentes. `git status` no mostrará ejecutables ni cachés compilados.

- [x] **T-02: Implementar `installer/payload_manifest.py` (whitelist/blacklist y auditoría)**
  - **Archivos:** `installer/payload_manifest.py` *(nuevo)*
  - **Criterio de fin:** Define constantes únicas `PAYLOAD_INCLUDE`, `PAYLOAD_EXCLUDE_PATTERNS`, `PERSONAL_DATA_PATTERNS`; funciones para copiar árbol a *staging*, limpiar `FILE_ATTRIBUTE_READONLY`, crear marcador `src/akai_brain/.git` de `0` bytes, auditar `0` secretos/datos personales/`__pycache__`/`.venv` y generar `manifest.json` con SHA-256. Cumple `<= 320` líneas y stdlib pura.

---

## Fase 2 — Compilador Reproducible y Caché de Runtimes Embebidos

- [x] **T-03: Implementar `installer/build_installer.py` (ISCC auto-install + caché + compilación)**
  - **Archivos:** `installer/build_installer.py` *(nuevo)*
  - **Criterio de fin:** Detecta `ISCC.exe` (con auto-instalación limpia de Inno Setup 6 vía `winget` o instalador oficial si falta), descarga/cachea los 3 binarios embebidos (`python-3.11.9-amd64.exe`, `vc_redist.x64.exe`, `MicrosoftEdgeWebview2Setup.exe`) en `installer/cache/` verificando cabecera `MZ` + SHA-256 (`checksums.json`), invoca `payload_manifest.py`, ejecuta `ISCC.exe` produciendo `installer/dist/Akai-Setup.exe`, limpia `installer/build/staging/` salvo `--keep-staging` y devuelve códigos de salida `0/2/3/4/5/6`.

---

## Fase 3 — Helpers de Provisión, Anti-Stub, OpenWakeWord y Desinstalación

- [x] **T-04: Implementar `installer/scripts/provision_helper.py`**
  - **Archivos:** `installer/scripts/provision_helper.py` *(nuevo)*
  - **Criterio de fin:** Soporta subcomandos `validate-python` (rechaza `WindowsApps\python.exe`, *reparse points*, `0` bytes y versiones distintas a `3.11 x64`), `download-oww` (descarga atómica `.tmp` → `os.replace` de `melspectrogram.onnx` y `embedding_model.onnx` desde `openwakeword.FEATURE_MODELS` con `timeout=(10, 60)`, `raise_for_status()`, limpieza de truncados `< 64 KB`, soporte `cancel.flag` y `progress.json`), y `verify-deps` (`pystray`, `PIL`, `psutil`, `openwakeword`, `webview`, `edge_tts`, `requests`).

- [x] **T-05: Implementar `installer/scripts/provision_akai.ps1` (Pasos 1–4 + UAC puntual + Git `main`)**
  - **Archivos:** `installer/scripts/provision_akai.ps1` *(nuevo)*
  - **Criterio de fin:** Implementa `-Step check-dir|stop-processes|step1|step2|step3|step4`, escritura atómica de `progress.json` + `install.log` en UTF-8, soporte de `cancel.flag` (exit `130`), detección de VC++ x64 (`msvcp140.dll` + Registro; tolera `0`/`3010`/`1638`) y WebView2 (`HKLM`/`HKCU`/ruta nativa; tolera `0`/`3010`/`-2147219198` `0x80040902`), elevación puntual `-ElevatedOnly`, instalación silenciosa *per-user* de `python-3.11.9-amd64.exe` (`Include_launcher=0`), reutilización/recreación inteligente de `.venv`, `pip install` evaluado solo por exit code + `verify-deps`, ejecución de `tools/setup_system_integration.py` (cero `.bat` en Escritorio), cierre ordenado de procesos en `{app}` vía `Get-CimInstance Win32_Process` (sin `tasklist`), vinculación Git HTTPS `https://github.com/azbadger-dev/akai-assistant.git` rama `main` (`reset --mixed`, `check-ignore -q src/akai_brain/.git`, warning no bloqueante si falta `git`).

- [x] **T-06: Implementar `installer/scripts/uninstall_akai.ps1` (cierre seguro + modo dual)**
  - **Archivos:** `installer/scripts/uninstall_akai.ps1` *(nuevo)*
  - **Criterio de fin:** Soporta `-Mode stop-only|keep|purge`. Cierra ordenadamente procesos estrictamente anclados a `{app}` vía `Get-CimInstance Win32_Process` (`CloseMainWindow` 5s → `Stop-Process -Force`, sin `tasklist`), elimina `Akai.lnk` de Menú Inicio y Startup con `SHChangeNotify`, preserva exactamente `PERSONAL_DATA_PATTERNS` en modo `keep` y borra el 100% de `{app}` (sin residuos ni carpetas vacías) en modo `purge`.

---

## Fase 4 — Wizard Nativo Inno Setup 6 (`Akai-Setup.exe`)

- [x] **T-07: Implementar `installer/akai_setup.iss` (UI español + `CREATE_NO_WINDOW` + `Reintentar paso` + desinstalador dual)**
  - **Archivos:** `installer/akai_setup.iss` *(nuevo)*
  - **Criterio de fin:**
    - `AppName=A.K.A.I. OS Assistant`, `PrivilegesRequired=lowest`, `DefaultDirName={localappdata}\Akai`, `ArchitecturesAllowed=x64`, UI 100% en español, `Flags: dontcopy` para runtimes embebidos y helpers temporales; instala únicamente `uninstall_akai.ps1` en `{app}\uninstall\`.
    - Página de opciones con checkbox de vinculación Git HTTPS `main` (mostrando aviso si `git` no está presente).
    - Verificación de permisos de escritura en `NextButtonClick(wpSelectDir)` ofreciendo relanzar con `runas` o elegir otra ruta.
    - Ejecución oculta real mediante WinAPI `CreateProcessW` (`CREATE_NO_WINDOW = $08000000`, `SW_HIDE`) + `ShellExecuteExW` (`runas`) puntual para prerrequisitos faltantes (capturando `ERROR_CANCELLED = 1223`).
    - Página de progreso real en 4 pasos leyendo `progress.json` cada `100 ms` sin congelar UI, botón **`Reintentar paso`** que re-ejecuta únicamente el paso fallido, y cancelación limpia con `cancel.flag`.
    - Página final con checkbox marcado por defecto **"Iniciar A.K.A.I. al finalizar"** lanzando `{app}\.venv\Scripts\pythonw.exe` `"{app}\src\backend\core.py"` con `WorkingDir={app}`.
    - Desinstalador oficial con diálogo nativo en español: **Conservar datos personales** vs **Borrado 100% completo** vs **Cancelar**.

---

## Fase 5 — Suite de Pruebas Deterministas, Build y Verificación QA

- [x] **T-08: Crear `tests/test_spec038_setup_wizard.py` (`unittest` stdlib)**
  - **Archivos:** `tests/test_spec038_setup_wizard.py` *(nuevo)*
  - **Criterio de fin:** Verifica lógica pura de `payload_manifest.py` (whitelist/blacklist, `ReadOnly`, `src/akai_brain/.git` `0` B, auditoría de fuga, rutas Unicode/espacios), `build_installer.py` (detección ISCC, hash/PE mock, exit codes), `provision_helper.py` (anti-stub `WindowsApps`, descarga atómica OWW con HTTP mock, timeout/retry/cancel), sincronía de `PERSONAL_DATA_PATTERNS` entre Python y `uninstall_akai.ps1`, y aserciones estáticas sobre `.iss`/`.ps1`/`.gitignore` (`0` `tasklist`, `0` `.bat` Escritorio, `0x80040902`/`-2147219198`, URL HTTPS + `main`, `CREATE_NO_WINDOW`, `PrivilegesRequired=lowest`).

- [x] **T-09: Ejecutar `qa_baseline.py --all`, build real `Akai-Setup.exe` y completar `testing-checklist.md`**
  - **Archivos:** `specs/038-setup-wizard/testing-checklist.md` *(actualización de checkboxes `[x]` tras verificación)*
  - **Criterio de fin:** `tools/qa_baseline.py --all` en verde (incluyendo `--check-modularity` y `--check-unit`), `build_installer.py` genera `installer/dist/Akai-Setup.exe` limpio con `git status` sin binarios rastreados, auditoría de payload real verificada y pruebas E2E en entorno Windows ejecutadas o documentadas para aprobación manual en *Windows Sandbox*.

- [x] **T-10: Limpieza final de temporales post-QA**
  - **Archivos:** Área de trabajo del repositorio
  - **Criterio de fin:** Cero archivos scratch/temporales (`installer/build/` eliminado si se usó `--keep-staging`, `0` procesos zombi), listo para revisión del `git diff` por el desarrollador antes de autorizar `/commit`.
