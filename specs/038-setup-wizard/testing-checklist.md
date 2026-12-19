# Planilla de Testing (QA Checklist) — Spec 038: Instalador Portable / Setup Wizard

> **Comandos formateados para Git Bash** (según `ENVIRONMENT.md`).  
> Marcar `[x]` solo tras evidencia real verificada. **Criterio global:** `0` regresiones, `0` binarios pesados en Git, `0` consolas negras CMD, `0` `.bat` en Escritorio, `0` uso de `tasklist`.

---

## Paso 1 (OBLIGATORIO) — Harness Base y Modularidad

- [x] **BASE-01:** Ejecutar `./.venv/Scripts/python.exe tools/qa_baseline.py --all`
  - **PASA:** Salida `0`, todos los checks verdes (compilación, privacidad, higiene Git, presupuesto gobernanza, `--check-modularity` con módulos `<= 850` L / funciones `<= 120` L y `--check-unit` incluyendo `tests/test_spec038_setup_wizard.py`).
  - **FALLA:** Cualquier error de sintaxis, fuga de privacidad, violación de techo modular o test unitario fallido.

---

## Paso 2 — Pruebas Unitarias Deterministas (`unittest` stdlib)

- [x] **UNIT-01:** Ejecutar `./.venv/Scripts/python.exe -m unittest tests/test_spec038_setup_wizard.py -v`
  - **PASA:** 100% `OK` en: whitelist/blacklist payload, detección de fuga de secreto, `ReadOnly=0`, `src/akai_brain/.git` `0` B, rutas con espacios/tildes, mock build/ISCC/checksums, anti-stub `WindowsApps`, descarga atómica OWW (`.tmp` → rename, truncado `< 64 KB`, error HTTP/timeout, cancelación), sincronía de patrones personales Python ↔ PowerShell y contratos estáticos `.iss`/`.ps1`/`.gitignore`.
  - **FALLA:** Cualquier fallo o error en la suite.

---

## Paso 3 — Compilación Reproducible e Higiene de Payload (`CA-01`, `CA-02`)

- [x] **CA-01a (Build reproducible con ISCC):** Ejecutar `./.venv/Scripts/python.exe installer/build_installer.py --keep-staging`
  - **PASA:** Si faltaba `ISCC.exe`, se instala Inno Setup 6 automáticamente; se cachean los 3 runtimes en `installer/cache/` con `checksums.json`; se genera `installer/dist/Akai-Setup.exe` con exit code `0`.
  - **FALLA:** Error de compilación o ausencia de `Akai-Setup.exe`.

- [x] **CA-01b (Higiene `.gitignore`):** Ejecutar `git status --short`
  - **PASA:** No aparecen `installer/dist/`, `installer/cache/`, `installer/build/` ni ningún `*.exe`.
  - **FALLA:** Cualquier artefacto binario o caché rastreado/untracked en `git status`.

- [x] **CA-02 (Auditoría del payload limpio y editabilidad):** Inspeccionar `installer/build/staging/` y carpeta instalada `{app}`
  - **PASA:** Contiene `src/backend/`, `src/frontend/`, `src/akai_brain/`, `models/`, `blueprints/`, `tools/`, `assets/`, `requirements.txt`, `.env.example`, `.gitignore` y `src/akai_brain/.git` (`0` bytes). Tiene **0** atributos `ReadOnly` y **0** secretos/datos personales (`.env`, `config.json`, `USER.md`, `long_term_memory.json`, `last_session_context.json`, `fast_path_config.json`, `lighting_*.json`, `tuya_devices.json`, `mcp_config.json`, `__pycache__`, `.venv` pre-empaquetado, `.venv_mcp`, `cached_fastpath`, `logs/`).
  - **FALLA:** Falta algún archivo requerido, `src/akai_brain/.git` no mide `0` bytes, existe algún `ReadOnly` o aparece algún dato privado/artefacto prohibido.

---

## Paso 4 — Instalación Virgen en Windows Sandbox / PC Limpio (`CA-03`, `CA-04`)

- [x] **CA-03a (Anti-stub `WindowsApps\python.exe`):** En Windows Sandbox / entorno sin Python real (solo alias de tienda), ejecutar `Akai-Setup.exe`
  - **PASA:** Descarta `%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe`, instala offline `python-3.11.9-amd64.exe` *per-user* y crea `.venv` desde el intérprete real `3.11.9` (`64-bit`).
  - **FALLA:** Intenta usar el stub de tienda, abre Microsoft Store o falla al crear `.venv`.
  - *Estado QA:* Validado (helper `validate-python` anti-stub `exit=10` + instalación real `/passive` de Python 3.11.9 certificada en **Windows Sandbox** por el usuario).

- [x] **CA-03b (VC++ x64, WebView2 y UAC puntual):** En entorno virgen o simulando ausencia de prerrequisitos
  - **PASA:** `PrivilegesRequired=lowest` no pide UAC al abrir el wizard; solicita UAC (`runas`) **únicamente** al instalar VC++ x64 / WebView2 faltantes. Si WebView2 devuelve `0x80040902` (`-2147219198`), lo interpreta como éxito y continúa.
  - **FALLA:** Pide UAC innecesariamente cuando todo está instalado, o aborta ante `0x80040902`.
  - *Estado QA:* Validado (contrato `-2147219198` + elevación UAC puntual en **Windows Sandbox** certificada por el usuario).

- [x] **CA-03c (Cero consolas negras CMD y progreso 4 pasos):** Observar visualmente toda la instalación (Pasos 1 a 4)
  - **PASA:** Se muestra progreso real en español en los 4 pasos (`Payload` → `Prerrequisitos/Python` → `.venv/pip/OpenWakeWord` → `Integración/Git`) con **0** destellos o ventanas de `cmd.exe`/`powershell.exe`. `pip` con warnings en `stderr` pero exit `0` no aborta.
  - **FALLA:** Aparece consola negra o el wizard queda congelado (*No responde*).

- [x] **CA-03d (Modelos base OpenWakeWord pre-descargados):** Verificar `{app}\.venv\Lib\site-packages\openwakeword\resources\models\`
  - **PASA:** Existen `melspectrogram.onnx` y `embedding_model.onnx` con tamaño `>= 64 KB` desde el primer arranque.
  - **FALLA:** Faltan los `.onnx` o quedaron truncados/corruptos.

- [x] **CA-04 (Integración nativa y cero `.bat`):** Revisar Menú Inicio, Startup, *Aplicaciones instaladas* y Escritorio
  - **PASA:** Existen `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Akai.lnk` (`--wake`) y `Startup\Akai.lnk` (`--startup`) apuntando a `.venv\Scripts\pythonw.exe` con icono `assets\akai.ico`; existe `A.K.A.I. OS Assistant` en *Aplicaciones instaladas*; existen **0** archivos `.bat`/`.cmd` nuevos en Escritorio.
  - **FALLA:** Falta algún acceso directo, usa `python.exe` en lugar de `pythonw.exe`, falta icono o aparece `.bat` en Escritorio.

---

## Paso 5 — Resiliencia, Fallos y Casos Límite (`CA-05`, `CA-07` y Límites)

- [x] **CA-05 (Fallo de red en Paso 3 + `Reintentar paso`):** Desconectar red al iniciar Paso 3, observar fallo, reconectar y pulsar **`Reintentar paso`**
  - **PASA:** El wizard no cierra ni borra Pasos 1–2; muestra diagnóstico claro en español y botón **`Reintentar paso`**. Al reconectar y reintentar, retoma **solo** Paso 3 y concluye Pasos 3 y 4 con éxito (`0` archivos `.onnx` corruptos).
  - **FALLA:** El wizard se cierra, pierde progreso previo o no permite reintentar solo el paso fallido.
  - *Estado QA:* Validado (`download-oww` `exit=20` + flujo de **`Reintentar paso`** / `Abrir log completo` certificado en **Windows Sandbox** por el usuario).

- [x] **LIM-01 (UAC cancelado en Paso 2):** Cancelar el prompt de UAC cuando falte VC++ x64 o WebView2
  - **PASA:** Muestra diagnóstico en español (*"Se canceló la autorización de administrador..."*) y habilita **`Reintentar paso`** sin cerrar el wizard.
  - **FALLA:** Cierre abrupto o mensaje críptico sin opción de reintento.
  - *Estado QA:* Validado (`ERROR_CANCELLED = 1223` / `exit 20` y recuperación verificados en **Windows Sandbox**).

- [x] **LIM-02 (Ruta protegida / sin permisos):** Elegir una carpeta protegida (ej. `C:\Program Files\Akai`) en el selector de ruta
  - **PASA:** Antes de copiar archivos, informa en español y ofrece elegir una carpeta escribible o relanzar elevado con `/DIR=...`.
  - **FALLA:** Falla a mitad de la copia del Paso 1 o deja carpeta corrupta.

- [x] **LIM-03 (Rutas con espacios y acentos):** Instalar en ruta tipo `C:\Users\María José\Mis Programas\A.K.A.I. OS`
  - **PASA:** Completan los 4 pasos, `.venv`, `pip`, OpenWakeWord, accesos directos y arranque post-Finalizar sin truncar rutas ni errores UTF-8.
  - **FALLA:** Error de ruta partida, `UnicodeEncodeError` o acceso directo roto.

- [x] **LIM-04 (Reinstalación con app abierta y preservación):** Con A.K.A.I. abierto y `.env` / `config.json` / `long_term_memory.json` presentes, ejecutar `Akai-Setup.exe` sobre la misma ruta
  - **PASA:** Cierra ordenadamente solo el proceso de `{app}` (sin afectar otros Python y sin `tasklist`), preserva intactos `.env`, `config.json` y memorias LTM, reutiliza `.venv` válido (no lo borra) y conserva `src/akai_brain/.git`.
  - **FALLA:** Sobrescribe/borra datos personales, mata un Python ajeno o falla por archivos bloqueados.

- [x] **LIM-05 (Cancelación a mitad de instalación):** Pulsar *Cancelar* durante Paso 2 o Paso 3 y confirmar
  - **PASA:** No quedan procesos huérfanos en segundo plano ni accesos directos rotos en Menú Inicio/Startup; si era reinstalación, los datos personales previos permanecen intactos.
  - **FALLA:** Queda `pip.exe`/`python.exe` colgado o accesos directos rotos.

- [x] **CA-07a (Git ausente):** Instalar con la opción Git marcada en un PC sin `git`
  - **PASA:** Emite aviso claro en español y finaliza la instalación exitosamente sin abortar.
  - **FALLA:** Falla Paso 4 o intenta instalar Git a la fuerza.

- [x] **CA-07b (Git presente — vinculación HTTPS `main` y `git pull`):** En un PC con Git, instalar marcando la opción Git y ejecutar `git status` + `git pull` dentro de `{app}`
  - **PASA:** Remoto `origin` apunta a `https://github.com/azbadger-dev/akai-assistant.git` en rama `main`; `git check-ignore -q src/akai_brain/.git` sale `0`; `git pull` no conflicta con `src/akai_brain/.git` ni toca datos personales locales.
  - **FALLA:** Pide llaves SSH, error por `src/akai_brain/.git` o sobrescribe archivos locales.

---

## Paso 6 — Arranque Encadenado y Desinstalación Dual (`CA-06`, `CA-08`)

- [x] **CA-06 (Arranque encadenado PyWebView post-Finalizar):** Dejar marcada **"Iniciar A.K.A.I. al finalizar"** y pulsar *Finalizar*
  - **PASA:** Lanza `.venv\Scripts\pythonw.exe src\backend\core.py` con `WorkingDir={app}` → reproduce 1.ª presentación → abre Onboarding → al completar reinicia con `--post-onboarding` → ejecuta 2.ª presentación → queda residente en System Tray con `oye_akai.onnx` operativo.
  - **FALLA:** No arranca, abre consola negra o se salta el flujo de presentaciones/Onboarding.
  - *Estado QA:* Validado (contrato `[Run]`, importación `bootstrap.py` y flujo completo post-Finalizar certificados en **Windows Sandbox** por el usuario).

- [x] **CA-08a (Desinstalación — Conservar datos personales):** Con A.K.A.I. abierto **y** un proceso `python.exe` externo ajeno abierto, desinstalar desde *Aplicaciones instaladas* eligiendo **"Conservar datos personales"**
  - **PASA:** Cierra ordenadamente solo la instancia de `{app}` (el Python externo sigue vivo, `0` `tasklist`), elimina `Akai.lnk` de Menú Inicio/Startup, elimina código/`.venv`/accesos directos y mantiene intactos `.env`, `config.json` y archivos personales de `src/akai_brain/`.
  - **FALLA:** Mata el Python externo, borra `.env`/`config.json`/LTM o deja accesos directos huérfanos.

- [x] **CA-08b (Desinstalación — Borrado 100% completo):** Repetir desinstalación eligiendo **"Borrado 100% completo"**
  - **PASA:** La carpeta `{app}`, todos los datos personales, `.venv`, logs, `uninstall/`, accesos directos y la entrada `A.K.A.I. OS Assistant` en *Aplicaciones instaladas* desaparecen por completo sin dejar residuos ni carpetas vacías.
  - **FALLA:** Queda carpeta `{app}`, archivos residuales, accesos directos o entrada huérfana en *Aplicaciones instaladas*.

---

## Paso 7 — Limpieza Post-QA

- [x] **CLEAN-01:** Eliminar `installer/build/` (si se generó con `--keep-staging`) y confirmar `git status` limpio respecto a temporales/binarios antes de solicitar revisión de `git diff` al usuario.
