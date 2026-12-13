# Planilla de Testing y Auditoría QA — Spec 032 (`fastpath-modular-routines`)

> **Regla de Entorno (`ENVIRONMENT.md`):** Todos los comandos de verificación deben ejecutarse en **Git Bash** usando `./.venv/Scripts/python.exe` y sintaxis POSIX (`taskkill //F //IM pythonw.exe 2>/dev/null || true`).
> **Criterio Global:** Todos los ítems deben marcar **PASA** antes de dar la spec por certificada. Cualquier **FALLA** bloquea el cierre.
> **Veredicto QA (Fase 7 + Gestor Rutinas):** **APROBADO (19/19 PASA — 100%)** | `qa_baseline`: `PASS` (`71` tests `unittest` OK, `0` zombis, `0` VRAM) | `node --check` (`app.js` + `expanded.js`): `0` | `reload_if_changed()` x100: `0.1701 ms/call` | PyWebView Página 3 + Sub-pestaña `Rutinas` E2E: `scrollW=clientW=795`, tabla pasos + salud + toggles individual/masivo OK, `0` errores en `logs/akai.log`.

---

## Paso 1 Obligatorio — Harness Base de No-Regresión y Higiene (`tools/qa_baseline.py`)

- [x] **QA-00 (Harness Base Completo):** Ejecutar en Git Bash:
  ```bash
  taskkill //F //IM pythonw.exe 2>/dev/null || true
  ./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs --strict-zombies
  ```
  - **PASA:** Veredicto `PASS` en `compile`, `unit`, `static`, `git` (con `tray_manager.py` y `requirements.txt` intactos), `governance` (`MEMORY.md <= 10 KB`, `AGENTS.md <= 20 KB`, `hooks.json` válido) y `resources` (`0` procesos zombi y `0` VRAM Python en RTX 2060).
  - **FALLA:** Cualquier check en `FAIL`, errores de compilación, tests fallidos o diff no vacío en `tray_manager.py` / `requirements.txt`.

---

## Paso 2 — Auditoría de Privacidad, Git y Deshardcodeo (`CA-01`, `RF-02`, `RF-03`, `RF-04`)

- [x] **QA-01 (Cero Datos Personales en Código Versionado — CA-01):** Ejecutar búsqueda estática en Git Bash sobre los directorios versionados:
  ```bash
  git grep -n -E "D:\\\\Proyectos|D:/Proyectos|Samsung Notes|\\bWarp\\b" -- src/backend/ src/akai_brain/AGENTS.md src/akai_brain/magichome_mcp/ src/akai_brain/.agents/skills/ blueprints/ || true
  ```
  - **PASA:** `0` coincidencias en todos los archivos versionados listados; tampoco existen llaves obligatorias `"monitor"` / `"cama"` ni escenas personales como fallback obligatorio en `src/backend/*.py` o `src/akai_brain/magichome_mcp/*.py`.
  - **FALLA:** Aparece al menos una coincidencia personal o fallback rígido en código versionado.

- [x] **QA-02 (Higiene Git de Config y Caché Local — CA-01 / RNF-04):** Ejecutar:
  ```bash
  git ls-files -- src/akai_brain/fast_path_config.json src/akai_brain/fast_path_config.json.bak assets/cached_fastpath
  ```
  - **PASA:** Salida completamente vacía (`0` archivos personales/caché rastreados en Git).
  - **FALLA:** Cualquier archivo dinámico local o `.mp3` aparece listado por `git ls-files`.

- [x] **QA-03 (Blueprint Neutro Limpio — RF-02):** Inspeccionar `blueprints/fast_path_config.blueprint.json`.
  - **PASA:** JSON válido con `version: 1`, 6 flags en `enabled_modules`, solo apps universales estándar (`Chrome`, `Spotify`, `Discord`, `Code`, `Notepad`, `Calculator`, `Paint`, `Task Manager`, `Explorer`, `PowerShell`), `apps.custom_apps: {}`, `lighting.device_aliases: {}`, `lighting.scene_voice_phrases: {}` y `routines: {}`.
  - **FALLA:** Contiene apps privadas, dispositivos personales o rutinas pre-cargadas.

- [x] **QA-04 (Saneamiento de `AGENTS.md`, `magichome_mcp` y `launch_app.py` — RF-04):**
  - **PASA:** `src/akai_brain/AGENTS.md` documenta `akai-fastpath-manager`, conserva `azbadger.akai.assistant.v1` como ID técnico en `core.py`, referencia `lighting_devices.json` / `lighting_scenes.json` sin `D:\Proyectos`; `magichome_mcp/scenes.py` no inyecta escenas fallback personales; `launch_app.py` consume `fast_path_config.json` sin listas duplicadas.
  - **FALLA:** Persisten diccionarios duplicados o fallbacks personales en cualquiera de estos archivos.

---

## Paso 3 — Paridad Local 100% en AzDesktop y Portabilidad (`CA-02`, `RF-01`, `RF-03`)

- [x] **QA-05 (Paridad Funcional 100% en AzDesktop — CA-02):** Validar con `src/akai_brain/fast_path_config.json` local:
  ```bash
  ./.venv/Scripts/python.exe -B -c "import sys; sys.path.insert(0, 'src/backend'); from fastpath_config import FastPathConfigManager; m = FastPathConfigManager(); s = m.get_snapshot(); print('homophones:', len(s.homophones), 'custom:', list(s.custom_apps.keys()), 'aliases:', s.device_aliases, 'scenes:', len(s.scene_voice_phrases))"
  ```
  - **PASA:** Están presentes todos los alias previos (`Warp`/`terminal`/`consola`, `Samsung Notes`, `Git Bash`, `Epic Games`, `Spotify`, `Code`, `Chrome`, etc.), `device_aliases` (`monitor`/`barra`, `cama`/`cabecera`) y `scene_voice_phrases` (`modo_normal`, `modo_cine`, `modo_akai`, `modo_calido`, `modo_2022`).
  - **FALLA:** Falta cualquier app, alias, dispositivo o frase de escena previa.

- [x] **QA-06 (Arranque Limpio / Portabilidad y Migración No Destructiva — RF-01 / CE-06):** Cubierto por `tests/test_bootstrap.py` y `tests/test_fast_path_router.py`.
  - **PASA:** En carpeta temporal vacía sin `fast_path_config.json`, `run_bootstrap()` materializa el blueprint neutro; en segunda ejecución preserva claves/alias personalizados y no re-inyecta apps borradas; con JSON corrupto crea `.corrupt.bak` y regenera sin excepción; `FastPathRouter` con `lighting_devices.json` vacío responde neutro y con dispositivo dinámico `"escritorio"` lo resuelve sin `"monitor"` ni `"cama"`.
  - **FALLA:** Se pierden personalizaciones, falla el bootstrap o asume dispositivos ajenos.

---

## Paso 4 — Recarga en Caliente `mtime` y Conmutación Modular (`CA-03`, `RF-05`, `RF-06`)

- [x] **QA-07 (Latencia `< 5 ms` y Recarga `mtime` en Caliente — CA-03):** Ejecutar verificación en `unittest` (`tests/test_fastpath_config.py`):
  - **PASA:** 100 llamadas consecutivas a `reload_if_changed()` sin cambios en disco promedian `< 5 ms` (meta `< 1 ms`) y retornan `False`. Al modificar el archivo en disco, la siguiente llamada retorna `True` y refleja el cambio en el siguiente turno sin reiniciar.
  - **FALLA:** Supera `5 ms` por llamada sin cambios o requiere reinicio para detectar cambios.

- [x] **QA-08 (Tolerancia a JSON Corrupto en Caliente — CE-01):**
  - **PASA:** Al escribir sintaxis JSON inválida en `fast_path_config.json` en caliente, `reload_if_changed()` no lanza excepción, conserva en RAM la última configuración válida y registra advertencia en `logs/akai.log`.
  - **FALLA:** Lanza excepción, vacía la configuración en RAM o emite popup de error.

- [x] **QA-09 (Conmutación Modular Silenciosa — RF-05):**
  - **PASA:** Con `enabled_modules["lighting"] = false`, `"apaga las luces"` retorna `None`; con `enabled_modules["apps"] = false`, `"abre spotify"` retorna `None`; con `enabled_modules["datetime"] = false`, `"qué hora es"` retorna `None`; con `enabled_modules["weather"] = false`, `"cómo está el clima"` retorna `None`; con `enabled_modules["telemetry"] = false`, `"telemetría"` retorna `None`; con `enabled_modules["routines"] = false`, el trigger de rutina retorna `None`.
  - **FALLA:** Algún dominio deshabilitado sigue interceptando el comando o lanza error.

---

## Paso 5 — Motor de Rutinas Dinámicas `0 Tokens` (`CA-04`, `RF-09`, `RF-10`, `RF-11`)

- [x] **QA-10 (Precedencia Absoluta y Latencia `< 150 ms` — RF-09):**
  - **PASA:** Si existe una rutina habilitada con trigger `"abre spotify"` o `"modo estudio"`, el dominio `routines` intercepta antes que `apps` y `lighting` con `0` llamadas LLM y `evaluate_and_execute()` retorna en `< 150 ms` (incluyendo cuando incluye pasos `wait`).
  - **FALLA:** Intercepta `apps` o `lighting` antes que `routines`, o `wait` bloquea el retorno de `evaluate_and_execute()`.

- [x] **QA-11 (Lista Blanca Cerrada, Anti-`shell=True` y Límites — RF-10 / RNF-02):**
  - **PASA:** Se aceptan únicamente `{app, file, url, scene, wait}` con máx. `8` pasos, `wait` entre `100` y `3000 ms`, URLs `http://`/`https://` únicamente; se rechazan pasos fuera de lista blanca (`command`, `powershell`, `javascript:`, `file://`, `wait=50` o `wait=5000`, `9` pasos) y una inspección estática en `routine_executor.py` y `fast_path_router.py` confirma `0` usos de `shell=True`, `eval(` o `exec(`.
  - **FALLA:** Acepta tipos o parámetros inseguros, más de 8 pasos o usa `shell=True`.

- [x] **QA-12 (Tolerancia a Fallos Parciales en Rutinas — RF-11 / CE-05):**
  - **PASA:** En una rutina de 4 pasos donde el paso 2 (`file`) apunta a una ruta inexistente, los pasos 1, 3 y 4 se ejecutan igualmente, el fallo se registra en `logs/akai.log`, no aparece ningún popup de Windows, y `voz`/`texto_orbe` reflejan sutilmente ejecución parcial sin usar audio cacheado obsoleto.
  - **FALLA:** La rutina aborta los pasos 3 y 4, muestra popup del SO o silencia el error sin log.

---

## Paso 6 — Skill Cerrada `akai-fastpath-manager` y Caché MP3 LRU (`CA-05`, `RF-12`, `RF-13`, `RF-14`)

- [x] **QA-13 (CLI Determinista en Entorno Aislado y Vivo — RF-12):** Ejecutar sobre config temporal o pruebas reales en vivo:
  ```bash
  ./.venv/Scripts/python.exe src/akai_brain/.agents/skills/akai-fastpath-manager/scripts/manage_fastpath.py --action validate
  ./.venv/Scripts/python.exe src/akai_brain/.agents/skills/akai-fastpath-manager/scripts/manage_fastpath.py --action list_entries --kind all
  ```
  - **PASA:** Salida JSON válida con `"status": "ok"` y exit code `0`; `0` archivos `.py` modificados/generados por la skill.
  - **FALLA:** Salida no-JSON, error inesperado o intento de mutar código Python.

- [x] **QA-14 (Auto-Descubrimiento, Guardas de Trigger, Colisiones y Respaldo `.bak` — RF-13):**
  - **PASA:** `add_app` descubre targets vía `StartMenuAppIndexer`/UWP; triggers `< 4` chars (`"abc"`) o genéricos (`"abre"`, `"trabajo"`, `"ver"`, `"akai"`) son rechazados (`exit 1`); colisiones con triggers/homófonos existentes son bloqueadas salvo `--force`; cada mutación exitosa crea `.bak` y escribe atómicamente.
  - **FALLA:** Permite triggers genéricos/cortos, sobrescribe sin `--force` o corrompe el JSON.

- [x] **QA-15 (Pre-Cacheo MP3, Resiliencia Sin Red y Evicción LRU `50` / `10 MB` — RF-14 / CE-04 / CE-07):**
  - **PASA:** Al registrar app/rutina con TTS operativo se genera `.mp3` en `assets/cached_fastpath/` y al ejecutarla se reproduce sin llamar a Edge-TTS; si Edge-TTS falla/hace timeout en el registro, la entrada se guarda igual con `cached_audio: null` sin fallar; `remove_entry` elimina el `.mp3` asociado; al superar `50` archivos o `10 MB`, LRU elimina los menos usados recientemente manteniendo la cuota dentro de límites.
  - **FALLA:** Falla el registro cuando cae la red, quedan MP3 huérfanos tras `remove_entry` o la cuota supera `50` archivos / `10 MB`.

---

## Paso 7 — Prueba Real en PyWebView: UI Página 3 (`#settings-module`) e IPC (`CA-06`, `RF-07`, `RF-08`)

- [x] **QA-16 (Arranque Real PyWebView, Página 3 y Sub-pestaña `Rutinas` en Consola):**
  1. Cerrar cualquier instancia previa: `taskkill //F //IM pythonw.exe 2>/dev/null || true`
  2. Iniciar Akai en modo vivo: `./.venv/Scripts/python.exe src/backend/core.py --wake`
  3. Abrir `#settings-module` (`⚙`), navegar a **Página 3** (`data-page="2"`) y hacer clic en `#fastpath-routines-summary` (`Rutinas`).
  - **PASA:**
    - Página 3 renderiza exactamente **3 filas** dentro de `210×212 px` sin scrollbars, recortes ni desbordes: 2 filas de 3 switches compactos (`apps`, `datetime`, `weather` y `telemetry`, `lighting`, `routines`) + 1 botón de acceso directo a rutinas activas.
    - Al hacer clic en `#fastpath-routines-summary`, `expanded_window` abre directamente en Consola -> 4.ª sub-pestaña **`Rutinas`** (`Todos` | `Avisos` | `Tokens` | `Rutinas`), mostrando bloques anchos con salud (`Lista` / `Revisar pasos`), tabla de ancho completo (`Paso` | `Tipo` | `Qué abre / ejecuta`), `0` scroll horizontal y toggles individual/masivo (`Activar todas` / `Pausar todas`) sincronizados bidireccionalmente con Página 3.
    - Cumple *Flat Matte Dark Surface Elevation*, *Regla del Rojo Puro* (switches activos en acento rojo puro, desactivados en grafito neutro) y cero campos de texto conversacional.
    - Sin parpadeos DWM ni halos difusos al cambiar entre páginas 1, 2 y 3 ni al alternar sub-pestañas de Consola.
  - **FALLA:** Desborde de alto, más de 3 filas, parpadeo visual, estilos fuera de constitución o presencia de inputs de texto.

- [x] **QA-17 (Conmutación IPC Bidireccional en Caliente):**
  1. En Página 3, desactivar `lighting` (o `apps`) mediante clic.
  2. Verificar que `src/akai_brain/fast_path_config.json` refleja `false` al instante sin reiniciar Akai.
  3. Emitir comando correspondiente (*"apaga las luces"* o *"abre spotify"*): Fast-Path NO debe interceptarlo y debe delegar al LLM (o re-activar el switch y confirmar intercepción en `< 150 ms`).
  4. Probar cambio externo vía CLI (`manage_fastpath.py --action toggle_module --module routines --enabled false`) y verificar que al consultar/reabrir el panel o tras turno se sincroniza el estado en UI.
  - **PASA:** Persistencia atómica inmediata, cero errores en `logs/akai.log`, sincronización exacta UI <-> backend.
  - **FALLA:** Desincronización entre UI y disco, bloqueo del hilo PyWebView o error IPC.

- [x] **QA-18 (Cierre Limpio y Verificación Final Post-Pruebas):**
  1. Cerrar Akai limpiamente desde Tray Icon o `Escape` y asegurar proceso terminado: `taskkill //F //IM pythonw.exe 2>/dev/null || true`
  2. Re-ejecutar harness final:
     ```bash
     ./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs --strict-zombies
     ```
  - **PASA:** Veredicto `PASS` al 100%, `0` procesos zombi y repositorio libre de archivos temporales (`*.tmp`, `scratch/`, scripts ad-hoc).
  - **FALLA:** Cualquier proceso residual, archivo temporal o check en `FAIL`.
