# Tasks 016 — Pure PowerShell Native Search & Everything Daemon Purge (Checklist de Implementación)

**Rama/Spec:** `specs/016-pure-powershell-native-search-and-everything-purge/`  
**Estado:** Pendiente de Ejecución  
**Metodología:** Spec-Driven Development (SDD)  

---

## Fase 1: Purga Física y Terminación de Everything en el Sistema y Repositorio

- [x] **T1: Finalizar proceso activo `Everything.exe` en Windows y eliminar binario del repositorio**
  - **Archivos:** `tools/es.exe`, procesos de Windows
  - **Acción:**
    * Ejecutar terminación forzada del proceso `Everything.exe` si está en ejecución (`taskkill //F //IM Everything.exe 2>/dev/null || true`).
    * Eliminar físicamente el archivo ejecutable `tools/es.exe` y cualquier copia residual de `es.exe` en la raíz del proyecto.
    * Verificar que no queden handles abiertos sobre estos ejecutables.

- [x] **T2: Purgar directorios y datos residuales de Voidtools en el perfil del usuario**
  - **Archivos:** `%APPDATA%\voidtools`, `%LOCALAPPDATA%\voidtools`
  - **Acción:**
    * Localizar y eliminar recursivamente el directorio de datos y configuración en `%USERPROFILE%\AppData\Roaming\voidtools`.
    * Localizar y eliminar recursivamente el directorio de cachés en `%USERPROFILE%\AppData\Local\voidtools`.
    * Garantizar que la operación sea idempotente y silenciosa en caso de que las carpetas no existan.

- [x] **T3: Crear script de purga automatizada e idempotente `tools/purge_everything.py`**
  - **Archivos:** `tools/purge_everything.py`
  - **Acción:**
    * Crear script en Python ejecutable desde Git Bash (`./.venv/Scripts/python.exe tools/purge_everything.py`) que automatice la terminación de procesos, la eliminación de binarios y la limpieza de `%APPDATA%\voidtools` y `%LOCALAPPDATA%\voidtools`.
    * Implementar manejo defensivo de excepciones y reporte claro de bytes/elementos purgados.

---

## Fase 2: Desacoplamiento de Backend en Python y Soporte PowerShell Nativo

- [x] **T4: Refactorizar `src/backend/search_engine.py` para búsqueda nativa con PowerShell**
  - **Archivos:** `src/backend/search_engine.py`
  - **Acción:**
    * Eliminar la estructura Win32 `PROCESSENTRY32W`, constantes Win32 huérfanas y llamadas a `user32.FindWindowW("EVERYTHING_TASKBAR_NOTIFICATION", None)`.
    * Retirar por completo los métodos `is_everything_running()`, `start_everything_daemon()` y `stop_everything_daemon()`.
    * Reescribir `search(filename, path, ext, limit)` para ejecutar directamente subprocesos asíncronos de PowerShell con `CREATE_NO_WINDOW = 0x08000000`.
    * Implementar barrido multiruta por defecto sobre rutas prioritarias del usuario (`$HOME\Workspace`, `$HOME\Desktop`, `$HOME\Documents`, `$HOME\Downloads`) si `path` está vacío.
    * Asegurar el uso de `-ErrorAction SilentlyContinue`, límite de resultados con `Select-Object -First {limit} -ExpandProperty FullName` y timeout defensivo de 3.0 segundos.

- [x] **T5: Desacoplar el ciclo de vida de Everything en `src/backend/core.py`**
  - **Archivos:** `src/backend/core.py`
  - **Acción:**
    * En `main()`, retirar la llamada `se.start_everything_daemon()`.
    * En `restart_akai()`, retirar el bloque de parada `search_engine_instance.stop_everything_daemon()`.
    * En `exit_akai()`, retirar el bloque de parada `search_engine_instance.stop_everything_daemon()`.
    * En el bloque de cierre de `main()`, retirar la llamada `se.stop_everything_daemon()`.
    * Preservar `search_engine_instance` como motor utilitario ligero de PowerShell sin alterar otros flujos.

- [x] **T6: Actualizar streaming de herramientas en `src/backend/antigravity_daemon.py`**
  - **Archivos:** `src/backend/antigravity_daemon.py`
  - **Acción:**
    * En el clasificador de eventos `step_update` (dentro de `send_instruction`), eliminar la detección y asignación de `status_label = "[Consultando Everything...]"`.
    * Incorporar la detección de comandos de inspección y búsqueda de archivos (`get-childitem`, `gci`, `dir `, `search`, `childitem`) asignando `status_label = "[Buscando archivos...]"`.
    * Mantener `[Ejecutando PowerShell...]` para otros comandos generales y `[Pensando...]` como estado base.

- [x] **T7: Desacoplar resolución secundaria con `es.exe` en `launch_app.py`**
  - **Archivos:** `src/akai_brain/.agents/skills/akai-os-control/scripts/launch_app.py`
  - **Acción:**
    * Eliminar el bloque de resolución secundaria de archivos con extensión mediante `es.exe` (líneas ~133-159).
    * Mantener la apertura directa mediante `os.path.exists(norm_path)` y `launch_target(norm_path)`.
    * Asegurar que cualquier archivo válido existente se abra de inmediato en el escritorio interactivo sin dependencias externas.

---

## Fase 3: Remoción de Skill Obsoleta y Blindaje de Directivas Cognitivas

- [x] **T8: Eliminar físicamente el directorio de la skill `akai-search-mft`**
  - **Archivos:** `src/akai_brain/.agents/skills/akai-search-mft/`
  - **Acción:**
    * Eliminar por completo la carpeta `src/akai_brain/.agents/skills/akai-search-mft/` junto con todos sus archivos internos (`SKILL.md`, `scripts/search_mft.py`, `scripts/open_item.py`).
    * Confirmar que en `src/akai_brain/.agents/skills/` únicamente existan las 3 skills oficiales autorizadas: `akai-safe-recycle`, `akai-os-control` y `akai-ltm-memory`.

- [x] **T9: Actualizar `src/akai_brain/AGENTS.md` con el Golden Commands Playbook y Lista Negra**
  - **Archivos:** `src/akai_brain/AGENTS.md`
  - **Acción:**
    * Eliminar toda mención a `akai-search-mft`, `search_mft.py`, `open_item.py` o Everything CLI.
    * Actualizar la lista de skills maestras de 4 a 3 skills nativas oficiales.
    * Incorporar la sección oficial **Golden Commands Playbook (Búsqueda y Exploración con PowerShell Nativo)** con sintaxis verificada de una sola línea para búsquedas en rutas prioritarias, extensiones, carpetas y apertura directa.
    * Incorporar la sección oficial **Lista Negra de Anti-Patrones Prohibidos en el Shell** (prohibición de comillas anidadas `python -c` con `powershell`, dependencias no instaladas, scripts kilométricos con `;` y búsquedas ciegas sin `-ErrorAction SilentlyContinue`).
    * Actualizar las directivas de apertura física exigiendo la ejecución real de `Start-Process "<ruta>"` o `launch_app.py "<ruta>"` antes de confirmar en voz.

---

## Fase 4: Auditoría, Verificación y Pruebas de Desempeño Zero-Bloatware

- [x] **T10: Validar ausencia total de procesos y binarios de Everything en el sistema**
  - **Herramientas:** Git Bash / Administrador de Tareas
  - **Acción:**
    * Verificar con `tasklist | grep -i everything` que no existe ningún proceso de Voidtools en memoria.
    * Verificar que `tools/es.exe` no existe en disco.
    * Verificar que las carpetas `%APPDATA%\voidtools` y `%LOCALAPPDATA%\voidtools` fueron eliminadas con éxito.

- [x] **T11: Validar búsqueda asíncrona nativa con PowerShell y apertura directa de archivos**
  - **Herramientas:** PyWebView / Git Bash
  - **Acción:**
    * Probar comando de búsqueda: *"Oye Akai, busca el archivo lighting_scenes en mi proyecto"*.
    * Confirmar que PowerShell localiza el archivo en las rutas prioritarias en < 1.5s sin arrojar errores de consola.
    * Probar comando de apertura: *"Abre el archivo"* o clic en enlace `file:///...`, verificando que el archivo se abre inmediatamente en el escritorio.

- [x] **T12: Validar visualmente la etiqueta `[Buscando archivos...]` en el orbe de PyWebView**
  - **Herramientas:** PyWebView UI
  - **Acción:**
    * Confirmar que durante la ejecución de la consulta de búsqueda, el orbe muestra transitoriamente `[Buscando archivos...]`.
    * Confirmar que la etiqueta `[Consultando Everything...]` nunca aparece en la pantalla.

- [x] **T13: Validar métricas de rendimiento y principios Zero-Bloatware**
  - **Herramientas:** Administrador de Tareas de Windows / GPU Performance
  - **Acción:**
    * Confirmar una reducción neta de 20 a 40 MB de memoria RAM del sistema tras erradicar `Everything.exe`.
    * En estado `STANDBY`, comprobar que Akai mantiene el uso de CPU en ~0.00% y 0 MB de VRAM en la RTX 2060.
    * Verificar que `logs/akai.log` no registra advertencias ni excepciones no controladas.
