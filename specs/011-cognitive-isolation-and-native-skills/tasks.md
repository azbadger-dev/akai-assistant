# Tareas de Implementación — Spec 011: Aislamiento de Entorno Cognitivo (src/akai_brain/), Puente de Sesión en Frío y Skills Nativas con Progressive Disclosure

## Fase 1: Preparación del Entorno Aislado, Marcador de Frontera y Limpieza de Legados

- [x] **T1: Migración de `long_term_memory.json` a `src/akai_brain/`**  
  Crear el directorio `src/akai_brain/` si no existe. Trasladar el archivo `long_term_memory.json` existente en la raíz hacia `src/akai_brain/long_term_memory.json`, validando que todos los recuerdos previos de Fabricio Moreno se conserven íntegros (`id: 1` y `id: 2`). Eliminar el archivo duplicado de la raíz.  
  *Archivos:* `src/akai_brain/long_term_memory.json`, `long_term_memory.json`  
  *Trazabilidad:* RF-1, RF-13

- [x] **T2: Configuración del Marcador de Frontera en `.gitignore`**  
  Actualizar el archivo `.gitignore` del proyecto para incluir `src/akai_brain/.git` y `src/akai_brain/*.bak`. Asegurar que Git continúe rastreando todos los archivos convencionales dentro de `src/akai_brain/` (`AGENTS.md`, `long_term_memory.json`, `last_session_context.json`, `.agents/skills/...`) como archivos normales y nunca como submódulo.  
  *Archivos:* `.gitignore`  
  *Trazabilidad:* RF-3, RF-4

- [x] **T3: Purga Definitiva de Componentes Legados**  
  Eliminar físicamente los archivos obsoletos `chat_history.json` en la raíz y `src/backend/memory_manager.py`.  
  *Archivos:* `chat_history.json`, `src/backend/memory_manager.py`  
  *Trazabilidad:* RF-13, RF-14

- [x] **T4: Desvinculación de Referencias Legadas y Actualización de `LtmManager`**  
  Actualizar `src/backend/ltm_manager.py` para que su ruta por defecto apunte a `src/akai_brain/long_term_memory.json`. Verificar en `src/backend/core.py` y demás módulos del backend que no existan imports ni referencias residuales a `MemoryManager` o `chat_history.json`.  
  *Archivos:* `src/backend/ltm_manager.py`, `src/backend/core.py`  
  *Trazabilidad:* RF-13, RF-14

---

## Fase 2: Identidad y Contrato en `src/akai_brain/AGENTS.md`

- [x] **T5: Redacción de `src/akai_brain/AGENTS.md` de Producción (~300 tokens)**  
  Crear el archivo `src/akai_brain/AGENTS.md` definiendo de forma concisa y estricta:  
  1. Identidad estrictamente femenina de Akai (pronombres y adjetivos femeninos) y trato cercano, técnico y con pronombres masculinos hacia Fabricio.  
  2. Rol de asistente de sistema operativo para búsqueda de archivos, control de aplicaciones, métricas y gestión de recuerdos.  
  3. Contrato Estricto Innegociable de 4 Campos JSON (`voz`, `texto_orbe` ≤ 60 chars, `modulo_izquierdo`, `espera_respuesta`).  
  4. Directivas de Progressive Disclosure para delegar en las skills nativas y responder de inmediato sin invocar scripts en conversaciones casuales.  
  *Archivos:* `src/akai_brain/AGENTS.md`  
  *Trazabilidad:* RF-6, RF-7, RNF-3

---

## Fase 3: Puente de Sesión en Frío y Refactorización de `AntigravityDaemon`

- [x] **T6: Aislamiento Cognitivo en `AntigravityDaemon` y Reactivación de Skills**  
  Modificar `src/backend/antigravity_daemon.py` para:  
  1. Fijar `self.brain_dir` en la ruta absoluta de `src/akai_brain/`.  
  2. Implementar `_ensure_brain_environment()` para verificar y crear el marcador de frontera `src/akai_brain/.git` si no existe antes de lanzar el subproceso.  
  3. Iniciar `agy.exe` con `cwd = self.brain_dir`.  
  4. Eliminar la bandera `--disable-slash-commands` de la lista de argumentos `cmd`.  
  *Archivos:* `src/backend/antigravity_daemon.py`  
  *Trazabilidad:* RF-1, RF-2, RF-3, RF-5

- [x] **T7: Implementación del Búfer Rotativo `last_session_context.json` (FIFO 10 turnos)**  
  Implementar en `AntigravityDaemon` el método `_record_turn_to_session_context(user_text, parsed_response)`:  
  1. Almacenar secuencialmente cada intercambio completado (objeto usuario + objeto Akai con `voz` y `modulo_izquierdo` si contiene tarjetas `[1]`, `[2]` o rutas).  
  2. Aplicar política FIFO estricta manteniendo un máximo de 10 intercambios (20 mensajes).  
  3. Manejar fallos silenciosos de E/S o JSON corrupto sin interrumpir el flujo.  
  *Archivos:* `src/backend/antigravity_daemon.py`, `src/akai_brain/last_session_context.json`  
  *Trazabilidad:* RF-9, RF-10, RNF-5

- [x] **T8: Mecanismo de Inyección en Frío (Turno #1) y Turnos Limpios (#2+)**  
  Refactorizar `send_instruction` en `AntigravityDaemon`:  
  1. Si `_initialized_session == False` (turno #1): leer `long_term_memory.json` y los turnos de `last_session_context.json`, inyectándolos por única vez junto con la primera instrucción del usuario, y conmutar `_initialized_session = True`.  
  2. Si `_initialized_session == True` (turnos #2 en adelante y tras salidas de Standby): transmitir únicamente `user_text` directamente a `agy.exe` con 0 tokens de sobrecarga repetitiva.  
  *Archivos:* `src/backend/antigravity_daemon.py`  
  *Trazabilidad:* RF-8, RF-11, RF-12, RNF-3

---

## Fase 4: Implementación de las 4 Skills Nativas y Scripts Deterministas

- [x] **T9: Implementación de Skill `akai-search-mft`**  
  Crear `src/akai_brain/.agents/skills/akai-search-mft/`:  
  1. `SKILL.md` con frontmatter YAML (`name: akai-search-mft`, descripción corta), directivas para invocar `tools/es.exe <termino> -n <limite>`, estructurar resultados en tarjetas Glassmorphism `[1]`, `[2]` en `modulo_izquierdo` y delegar apertura a `scripts/open_item.py`.  
  2. `scripts/open_item.py`: Script determinista en Python que recibe la ruta, la valida y ejecuta `os.startfile` desacoplado, soportando espacios y comillas en Windows, retornando JSON estructurado en stdout.  
  *Archivos:* `src/akai_brain/.agents/skills/akai-search-mft/SKILL.md`, `src/akai_brain/.agents/skills/akai-search-mft/scripts/open_item.py`  
  *Trazabilidad:* RF-15, RF-16, RNF-4, RNF-6

- [x] **T10: Implementación de Skill `akai-safe-recycle`**  
  Crear `src/akai_brain/.agents/skills/akai-safe-recycle/`:  
  1. `SKILL.md` con frontmatter YAML (`name: akai-safe-recycle`), regla innegociable de doble confirmación verbal obligatoria (`espera_respuesta: true` y sin ejecutar borrado en el turno de solicitud) y delegación a `scripts/recycle_item.py` únicamente ante confirmación afirmativa del usuario.  
  2. `scripts/recycle_item.py`: Script determinista en Python que recibe la ruta y la envía exclusivamente a la Papelera de Reciclaje de Windows utilizando `ctypes.windll.shell32.SHFileOperationW` (con fallback secundario a PowerShell `Microsoft.VisualBasic.FileIO.FileSystem`), garantizando cero borrado destructivo permanente.  
  *Archivos:* `src/akai_brain/.agents/skills/akai-safe-recycle/SKILL.md`, `src/akai_brain/.agents/skills/akai-safe-recycle/scripts/recycle_item.py`  
  *Trazabilidad:* RF-17, RF-18, RF-19, RF-20, RNF-4, RNF-6

- [x] **T11: Implementación de Skill `akai-os-control`**  
  Crear `src/akai_brain/.agents/skills/akai-os-control/`:  
  1. `SKILL.md` con frontmatter YAML (`name: akai-os-control`), instrucciones para invocar `scripts/launch_app.py` y `scripts/system_info.py`.  
  2. `scripts/launch_app.py`: Script determinista que busca programas en Start Menu (`%ProgramData%` y `%AppData%`), comandos estándar y `Get-StartApps`. Si hay coincidencia única/clara, lanza desacoplado con `os.startfile`; si hay ambigüedad entre 2 o más aplicaciones distintas, devuelve candidatos para que Akai pregunte con tarjetas `[1]`, `[2]`; si no existe, reporta no encontrado.  
  3. `scripts/system_info.py`: Script determinista para consultar información de RAM (`GlobalMemoryStatusEx`), almacenamiento (`shutil.disk_usage`), batería (`GetSystemPowerStatus`) y volumen maestro sin improvisar comandos arbitrarios.  
  *Archivos:* `src/akai_brain/.agents/skills/akai-os-control/SKILL.md`, `src/akai_brain/.agents/skills/akai-os-control/scripts/launch_app.py`, `src/akai_brain/.agents/skills/akai-os-control/scripts/system_info.py`  
  *Trazabilidad:* RF-21, RF-22, RNF-4

- [x] **T12: Implementación de Skill `akai-ltm-memory`**  
  Crear `src/akai_brain/.agents/skills/akai-ltm-memory/`:  
  1. `SKILL.md` con frontmatter YAML (`name: akai-ltm-memory`), directivas para interactuar con recuerdos del usuario vía `scripts/manage_ltm.py`.  
  2. `scripts/manage_ltm.py`: Script determinista CLI (`--action add|get|update|delete`) que opera sobre `src/akai_brain/long_term_memory.json`, creando backup previo `.bak`, preservando las claves (`next_id`, `contexto_general`, `reglas`, `contexto_usuario`) y retornando JSON en stdout.  
  *Archivos:* `src/akai_brain/.agents/skills/akai-ltm-memory/SKILL.md`, `src/akai_brain/.agents/skills/akai-ltm-memory/scripts/manage_ltm.py`  
  *Trazabilidad:* RF-23, RF-24, RNF-4

---

## Fase 5: Verificación de Integración, Rendimiento y Validación E2E

- [x] **T13: Verificación de Aislamiento y Reducción de Tokens (~500 tokens)**  
  Comprobar mediante ejecución real de `AntigravityDaemon` que `agy.exe` arranca en `src/akai_brain/`, no carga el `AGENTS.md` de la raíz ni las 16 skills SDD, y su consumo de contexto inicial se mantiene por debajo de ~500 tokens.  
  *Trazabilidad:* RF-1, RF-2, RF-3, RF-5, RNF-3

- [x] **T14: Verificación del Puente de Sesión en Frío**  
  Validar el ciclo de vida: arranque desde cero, inyección de LTM e historial previo en turno #1, envío directo sin inyecciones en turno #2, y persistencia secuencial en `last_session_context.json` con rotación FIFO al superar los 10 intercambios.  
  *Trazabilidad:* RF-8, RF-9, RF-10, RF-11, RF-12

- [x] **T15: Verificación E2E de las 4 Skills Nativas**  
  Ejecutar y validar cada script de las skills con casos representativos:  
  1. `open_item.py` abriendo un archivo con espacios en su ruta.  
  2. `recycle_item.py` enviando un archivo de prueba a la Papelera de Reciclaje de Windows sin borrado permanente.  
  3. `launch_app.py` lanzando una app directa (ej. "calculadora") y resolviendo una consulta ambigua.  
  4. `system_info.py` devolviendo métricas de memoria y almacenamiento en JSON.  
  5. `manage_ltm.py` añadiendo, listando y eliminando un recuerdo de prueba sin corromper el esquema.  
  *Trazabilidad:* RF-15 a RF-24

- [x] **T16: Verificación de Requisitos No Funcionales (Zero-Bloatware, 0 MB VRAM y Tolerancia a Fallos)**  
  Validar en Administrador de Tareas / HWMonitor que la CPU en reposo permanece en ~0% (<1.0%), 0 MB de VRAM consumidos en la RTX 2060 y ausencia total de ventanas de error nativas del sistema operativo ante fallos simulados.  
  *Trazabilidad:* RNF-1, RNF-2, RNF-5
