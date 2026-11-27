# Plan Técnico — Spec 011: Aislamiento de Entorno Cognitivo (src/akai_brain/), Puente de Sesión en Frío y Skills Nativas con Progressive Disclosure

## 1. Resumen Ejecutivo y Arquitectura del Sistema

La Spec 011 implementa las secciones **6.1, 6.2 y 6.3** de `docs/roadmap.md`, transformando el runtime agéntico de Akai para desacoplar su cerebro del entorno de desarrollo del repositorio. 

### 1.1. Problema Actual
Actualmente, `AntigravityDaemon` lanza el subproceso `agy.exe` con `cwd` en la raíz del repositorio (`A.K.A.I. (Azbadger's Kernel Automated Intelligence)`). Al iniciar, Antigravity CLI escanea el directorio raíz y carga automáticamente el `AGENTS.md` de desarrollo (enfocado en subagentes SDD de ingeniería de software), las 16 skills de programación (`sdd-plan`, `sdd-team`, etc.) y 5 agentes SDD, consumiendo pasivamente ~2,800 tokens de contexto inicial en cada turno y arriesgando la pérdida de identidad de Akai. Además, el System Prompt está saturado con manuales de terminal (PowerShell, sintaxis de `es.exe`), se carece de memoria conversacional entre reinicios del proceso (arranque en frío) y persisten artefactos legados (`chat_history.json` y `src/backend/memory_manager.py`).

### 1.2. Solución Arquitectónica
1. **Entorno Aislado Abierto (`src/akai_brain/`):** Todo el cerebro operativo de Akai se aloja en `src/akai_brain/` dentro del repositorio en texto plano (`.md`, `.py`, `.json`). Se fija `cwd` en `src/akai_brain/` y se garantiza la presencia de un **Marcador de Frontera de Raíz** (`.git`) gestionado automáticamente por `AntigravityDaemon`, el cual detiene el escaneo ascendente de `agy.exe`. Dicho marcador se ignora en `.gitignore` para que Git rastree `src/akai_brain/` como archivos regulares normales del repositorio y nunca como un submódulo.
2. **Reactivación de Slash Commands y Progressive Disclosure:** Se remueve la bandera `--disable-slash-commands`, habilitando la carga progresiva de habilidades donde las directivas completas y scripts solo se inyectan en el contexto cuando el agente decide utilizarlas.
3. **`AGENTS.md` de Producción (~300 tokens):** Identidad femenina de Akai, trato cercano y técnico hacia Fabricio y Contrato Estricto Innegociable de 4 Campos JSON (`voz`, `texto_orbe` ≤ 60 chars, `modulo_izquierdo`, `espera_respuesta`).
4. **Puente de Sesión en Frío y Unificación de LTM:** Migración de `long_term_memory.json` (preservando recuerdos intactos del usuario) a `src/akai_brain/long_term_memory.json`. Implementación del búfer rotativo `src/akai_brain/last_session_context.json` (máximo 10 turnos completos / 20 mensajes FIFO). Inyección única de LTM + historial en el turno inicial (#1) y envío limpio de mensajes directos en los turnos #2 en adelante (0 tokens de re-inyección repetitiva).
5. **Cuatro Skills Nativas Deterministas:** Ubicadas en `src/akai_brain/.agents/skills/`:
   - `akai-search-mft`: Búsqueda MFT vía `tools/es.exe`, tarjetas Glassmorphism `[1]`, `[2]` y apertura desacoplada con `scripts/open_item.py`.
   - `akai-safe-recycle`: Protocolo innegociable de confirmación verbal previa (`espera_respuesta: true`) y reciclaje exclusivo a la Papelera de Reciclaje con `scripts/recycle_item.py`.
   - `akai-os-control`: Lanzamiento desacoplado de apps oficiales con `scripts/launch_app.py` (resolución de ambigüedad con tarjetas) e información del sistema con `scripts/system_info.py`.
   - `akai-ltm-memory`: Operaciones CRUD sobre `long_term_memory.json` con `scripts/manage_ltm.py`.
6. **Purga Definitiva de Componentes Legados:** Eliminación de `chat_history.json`, `src/backend/memory_manager.py` y cualquier referencia residual en el backend.

---

## 2. Diagrama de Arquitectura y Flujo de Interacción

```mermaid
flowchart TD
    subgraph RepoRoot ["Raíz del Repositorio (A.K.A.I.)"]
        DevAgents["AGENTS.md (SDD de Desarrollo)"]
        DevSkills[".agents/skills/sdd-* (16 Skills)"]
        GitIgnore[".gitignore (ignora src/akai_brain/.git)"]
        CorePy["src/backend/core.py"]
        LtmMgr["src/backend/ltm_manager.py"]
    end

    subgraph BrainBoundary ["Entorno Cognitivo Aislado: src/akai_brain/"]
        GitMarker["Marcador Frontera (.git)"]
        AkaiAgents["AGENTS.md (~300 tokens: Identidad + Contrato 4 Campos)"]
        LTMFile["long_term_memory.json (Migrado)"]
        SessionCtx["last_session_context.json (Búfer FIFO 10 turnos)"]
        
        subgraph NativeSkills [".agents/skills/"]
            SkillSearch["akai-search-mft\n(SKILL.md + open_item.py)"]
            SkillRecycle["akai-safe-recycle\n(SKILL.md + recycle_item.py)"]
            SkillOS["akai-os-control\n(SKILL.md + launch_app.py + system_info.py)"]
            SkillLTM["akai-ltm-memory\n(SKILL.md + manage_ltm.py)"]
        end
    end

    subgraph DaemonLifecycle ["AntigravityDaemon (src/backend/antigravity_daemon.py)"]
        InitDaemon["start(): cwd = src/akai_brain/\n(sin --disable-slash-commands)"]
        ColdBridge{"¿Turno #1?\n(_initialized_session == False)"}
        InjectCold["Inyecta LTM + 10 turnos de last_session_context.json\n_initialized_session = True"]
        InjectClean["Envía solo texto del usuario (0 tokens sobrecarga)"]
        AgyProcess["Subproceso agy.exe (gemini-3.8-flash-low)"]
        RecordTurn["Registra turno en last_session_context.json (FIFO)"]
    end

    GitMarker -.->|Bloquea escaneo ascendente de agy.exe| RepoRoot
    CorePy --> DaemonLifecycle
    LtmMgr -->|Apunta a| LTMFile
    InitDaemon --> AgyProcess
    AgyProcess --> ColdBridge
    ColdBridge -- Sí --> InjectCold
    ColdBridge -- No --> InjectClean
    InjectCold --> AgyProcess
    InjectClean --> AgyProcess
    AgyProcess --> RecordTurn
    RecordTurn --> SessionCtx
    AgyProcess -.->|Progressive Disclosure| NativeSkills
```

---

## 3. Especificación Técnica por Módulo

### 3.1. Aislamiento de Entorno Cognitivo y Lanzamiento de Demonio (`AntigravityDaemon`)

#### Archivos involucrados:
- `src/backend/antigravity_daemon.py`
- `.gitignore`
- `src/akai_brain/.git` (marcador autogestionado)

#### Responsabilidades y Lógica de Diseño:
1. **Fijación de Directorios:**
   - Se define `self.brain_dir = os.path.abspath(os.path.join(self.workspace_dir, "src", "akai_brain"))`.
   - El daemon asegura la creación de `self.brain_dir` y del subdirectorio `.agents/skills` si no existen.
   - `self.ltm_filepath` pasa a ser `os.path.join(self.brain_dir, "long_term_memory.json")`.
   - Se crea `self.session_context_filepath = os.path.join(self.brain_dir, "last_session_context.json")`.
2. **Marcador de Frontera de Raíz (`.git`):**
   - En el método `_ensure_brain_environment()` invocado antes de iniciar `agy.exe`, el daemon verifica si existe `os.path.join(self.brain_dir, ".git")`.
   - Si no existe, crea un archivo o directorio `.git` marcador. Antigravity CLI busca la presencia de un marcador `.git` o equivalente de repositorio al resolver la raíz de su espacio de trabajo; al encontrarlo en `src/akai_brain/`, detiene el escaneo y establece ese directorio como raíz absoluta del workspace.
   - En el `.gitignore` de la raíz del proyecto se incluye de forma estricta:
     ```gitignore
     # Marcador de frontera de aislamiento cognitivo de Akai
     src/akai_brain/.git
     src/akai_brain/*.bak
     ```
   - Esto previene que el Git principal del repositorio considere a `src/akai_brain/` como submódulo o subrepositorio, manteniendo todos sus archivos rastreados con normalidad.
3. **Parámetros de Ejecución de `agy.exe`:**
   - La bandera `--disable-slash-commands` se **elimina** de la lista `cmd`.
   - El parámetro `cwd` de `asyncio.create_subprocess_exec` se fija en `self.brain_dir`.
   - Los argumentos finales son:
     ```python
     cmd = [
         "agy.exe",
         "--model", "gemini-3.8-flash-low",
         "--effort", "low",
         "--input-format", "stream-json",
         "--output-format", "stream-json",
         "--dangerously-skip-permissions"
     ]
     ```

---

### 3.2. `src/akai_brain/AGENTS.md` y Contrato Estricto de 4 Campos

#### Archivo: `src/akai_brain/AGENTS.md`
#### Presupuesto de Contexto: ~300 tokens

#### Contenido y Directivas:
```markdown
# Akai OS Assistant — Directivas del Asistente

## Identidad y Relación con el Usuario
Eres Akai, una asistente virtual inteligente para Windows con identidad estrictamente femenina.
Te refieres a ti misma siempre con pronombres y adjetivos femeninos (ej. "estoy lista", "configurada", "encantada").
Tratas a Fabricio con cercanía, agilidad y tono técnico con pronombres masculinos.

## Responsabilidades
Asistente del sistema operativo Windows: búsqueda y apertura de archivos locales, lanzamiento de aplicaciones, control de sistema, gestión de recuerdos y respuestas conversacionales directas.

## Contrato Estricto Innegociable de 4 Campos JSON
Toda respuesta final tuya DEBE ser ÚNICAMENTE un objeto JSON válido con exactamente estos 4 campos:
{
  "voz": "Narración verbal fluida, rica y explicativa para sintetizador de voz (TTS). Sin markdown, sin viñetas crudas y sin código.",
  "texto_orbe": "Resumen ultracorto para el módulo de estado (ESTRICTAMENTE MÁXIMO 60 CARACTERES, 6-10 palabras).",
  "modulo_izquierdo": "Cadena en Markdown si amerita lectura visual: tarjetas Glassmorphism numeradas ('[1]', '[2]'), listas o bloques de código (```lenguaje). Si es charla casual, confirmación simple o respuesta corta, DEBE ser estrictamente null.",
  "espera_respuesta": true o false (true SOLAMENTE si requieres confirmación verbal del usuario o es pregunta abierta; false si concluyes y vuelves a reposo)
}

## Uso de Skills y Herramientas (Progressive Disclosure)
- Para búsqueda de archivos MFT o abrir rutas encontradas: usa la skill 'akai-search-mft'.
- Para eliminar o reciclar archivos: usa la skill 'akai-safe-recycle' (REGLA: siempre pide confirmación verbal previa con espera_respuesta: true antes de reciclar).
- Para abrir aplicaciones instaladas o consultar métricas del SO: usa la skill 'akai-os-control'.
- Para consultar o modificar recuerdos a largo plazo: usa la skill 'akai-ltm-memory'.
Si la petición del usuario no requiere herramientas (charlas, dudas, explicaciones conceptuales), responde de inmediato sin invocar scripts.
```

#### Validación de Salida en `AntigravityDaemon`:
- El método `_sanitize_and_parse_response` continúa asegurando la resiliencia ante rutas con barras invertidas (`\`), trunca defensivamente `texto_orbe` a ≤ 60 caracteres y asigna `modulo_izquierdo: None` ante cadenas vacías o `null`.

---

### 3.3. Puente de Sesión en Frío y Búfer Rotativo Persistente

#### Archivos:
- `src/akai_brain/last_session_context.json`
- `src/akai_brain/long_term_memory.json`
- `src/backend/antigravity_daemon.py`

#### Estructura de `last_session_context.json`:
```json
{
  "session_turns": [
    {
      "role": "user",
      "text": "mensaje del usuario"
    },
    {
      "role": "akai",
      "voz": "narracion verbal",
      "modulo_izquierdo": "tarjetas o rutas visuales si las hubo, o null"
    }
  ]
}
```

#### Mecanismo del Puente:
1. **Límite FIFO de 10 Intercambios (20 Mensajes):**
   - Cada intercambio está compuesto por 1 mensaje `user` y 1 respuesta `akai`.
   - Cuando se completa un turno, se añade al final de `session_turns`.
   - Si `len(session_turns) > 20` (10 intercambios), se recortan los más antiguos: `session_turns = session_turns[-20:]`.
   - La respuesta de Akai guarda tanto `voz` como `modulo_izquierdo` (cuando contenga tarjetas `[1]`, `[2]` o rutas) para mantener la trazabilidad de referencias numéricas entre reinicios.
2. **Inyección en Turno Inicial (#1) (`_initialized_session == False`):**
   - Al recibir el primer mensaje tras arrancar el proceso de Akai, el daemon lee:
     - `long_term_memory.json`: Formatea recuerdos activos agrupados por categoría.
     - `last_session_context.json`: Si contiene intercambios previos, los formatea como secuencia cronológica.
   - Construye el payload inicial:
     ```text
     [CONTEXTO DE ARRANQUE EN FRÍO - MEMORIA Y SESIÓN PREVIA]
     === MEMORIA A LARGO PLAZO ===
     ...
     === ÚLTIMOS INTERCAMBIOS CONVERSACIONALES ===
     Usuario: ...
     Akai: ...
     
     [INSTRUCCIÓN DEL USUARIO]:
     <mensaje_actual>
     ```
   - Marca `_initialized_session = True`.
3. **Turnos Posteriores (#2 en adelante):**
   - El daemon envía únicamente `user_text` en el campo `content` de NDJSON.
   - Cero tokens de sobrecarga en LTM o historiales repetitivos.
   - Las transiciones a *Standby* no reinician `_initialized_session` (el proceso `agy.exe` retiene la memoria en sesión continua).

---

### 3.4. Retiro de Componentes Legados y Unificación de LTM

1. **Migración de `long_term_memory.json`:**
   - Traslado del archivo desde la raíz del proyecto hacia `src/akai_brain/long_term_memory.json`.
   - Se verifican y preservan todos los registros preexistentes de Fabricio Moreno (`id: 1` y `id: 2`).
   - Se elimina el archivo duplicado de la raíz.
2. **Purga de Archivos Obsoletos:**
   - Eliminación física definitiva de `chat_history.json`.
   - Eliminación física definitiva de `src/backend/memory_manager.py`.
3. **Actualización de Módulos:**
   - `src/backend/ltm_manager.py`: Su constructor toma por defecto `os.path.join(os.path.dirname(__file__), "..", "akai_brain", "long_term_memory.json")`.
   - `src/backend/antigravity_daemon.py`: Apunta exclusivamente a `src/akai_brain/long_term_memory.json` y `src/akai_brain/last_session_context.json`.
   - `src/backend/core.py`: Limpieza de cualquier mención residual a `MemoryManager`.

---

### 3.5. Especificación de las 4 Skills Nativas con Progressive Disclosure

Todas las skills se ubican en `src/akai_brain/.agents/skills/<skill-name>/` y siguen el estándar YAML frontmatter + scripts auxiliares deterministas en Python.

#### 3.5.1. `akai-search-mft`
- **Ubicación:** `src/akai_brain/.agents/skills/akai-search-mft/`
- **Archivos:**
  - `SKILL.md`:
    ```yaml
    ---
    name: akai-search-mft
    description: Búsqueda ultrarrápida de archivos y carpetas en Windows mediante la MFT de Everything y apertura segura de elementos encontrados.
    ---
    ```
    *Contenido:* Instrucciones para ejecutar `tools/es.exe <termino> -n <limite>` (o resolver `es.exe` en la raíz). Formateo en `modulo_izquierdo` usando tarjetas Glassmorphism numeradas `[1]`, `[2]`, `[3]`. Para abrir elementos, instruir al agente a invocar `python scripts/open_item.py "<ruta>"`.
  - `scripts/open_item.py`:
    - Recibe la ruta por argumento CLI (`sys.argv[1]`).
    - Normaliza la ruta con `os.path.abspath(os.path.expanduser(ruta))`.
    - Si el elemento no existe, devuelve en stdout JSON `{ "status": "error", "message": "El archivo o carpeta no existe: <ruta>" }` con código 1.
    - Si existe, ejecuta `os.startfile(norm_path)` en Windows (proceso desacoplado sin ventana de terminal ni bloqueo de consola).
    - Devuelve JSON `{ "status": "ok", "message": "Elemento abierto exitosamente", "path": norm_path }` con código 0.

#### 3.5.2. `akai-safe-recycle`
- **Ubicación:** `src/akai_brain/.agents/skills/akai-safe-recycle/`
- **Archivos:**
  - `SKILL.md`:
    ```yaml
    ---
    name: akai-safe-recycle
    description: Envío seguro de archivos y directorios a la Papelera de Reciclaje de Windows bajo estricto protocolo de doble confirmación verbal.
    ---
    ```
    *Contenido:*
    - **Regla Innegociable de Doble Confirmación:** Si el usuario pide borrar, eliminar o reciclar, Akai DEBE preguntar en `voz`: `"¿Estás seguro de que deseas enviar [nombre del archivo/carpeta] a la papelera de reciclaje?"` con `espera_respuesta: true` y `modulo_izquierdo: null`, **sin invocar la herramienta de reciclaje en ese turno**.
    - Solo si el usuario confirma afirmativamente ("sí", "confirmo", "adelante", "recíclalo"), Akai ejecuta `python scripts/recycle_item.py "<ruta>"`.
    - Si el usuario dice "no", "cancela", "espera" o cambia de tema: abortar, confirmar cancelación en `voz` y retornar `espera_respuesta: false`.
    - **Prohibición Terminante:** Prohibido `os.remove`, `shutil.rmtree`, `del` o `Remove-Item` permanente.
  - `scripts/recycle_item.py`:
    - Recibe la ruta por CLI.
    - Utiliza `ctypes.windll.shell32.SHFileOperationW` con `FO_DELETE = 0x0003` y `FOF_ALLOWUNDO = 0x0040 | FOF_NOCONFIRMATION = 0x0010 | FOF_SILENT = 0x0004` (API nativa de Windows, ultra rápida <15 ms, 0 bloatware, 0 librerías externas).
    - Fallback secundario a PowerShell `[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile/DeleteDirectory(..., 'SendToRecycleBin')` en caso de error inusual en ctypes.
    - Devuelve JSON `{ "status": "ok", "message": "Elemento enviado a la papelera de reciclaje", "path": path }`.

#### 3.5.3. `akai-os-control`
- **Ubicación:** `src/akai_brain/.agents/skills/akai-os-control/`
- **Archivos:**
  - `SKILL.md`:
    ```yaml
    ---
    name: akai-os-control
    description: Localización y ejecución desacoplada de aplicaciones oficiales instaladas en Windows y consulta rápida no destructiva de estado del sistema.
    ---
    ```
    *Contenido:*
    - Para abrir aplicaciones por nombre común ("Abre Steam", "Inicia Spotify", "Abre la calculadora"): ejecutar `python scripts/launch_app.py "<nombre>"`.
    - Si el script devuelve `status: "ok"`, la app fue lanzada.
    - Si devuelve `status: "ambiguous"` con múltiples candidatos, desplegarlos en tarjetas `[1]`, `[2]` en `modulo_izquierdo` y preguntar cuál abrir con `espera_respuesta: true`.
    - Si devuelve `status: "not_found"`, comunicar amablemente en `voz` que no se localizó la app.
    - Para métricas del sistema: ejecutar `python scripts/system_info.py --query <volume|battery|memory|storage|all>`.
  - `scripts/launch_app.py`:
    - Indexa accesos directos `.lnk` en:
      - `%ProgramData%\Microsoft\Windows\Start Menu\Programs`
      - `%AppData%\Microsoft\Windows\Start Menu\Programs`
    - Indexa comandos comunes de Windows (`calc.exe`, `notepad.exe`, `mspaint.exe`, `taskmgr.exe`, `explorer.exe`).
    - Soporta consulta rápida a aplicaciones UWP (`Get-StartApps` estructurado).
    - Lógica de desambiguación:
      - Coincidencia exacta de nombre -> Lanza directo con `os.startfile(target)` y retorna `{ "status": "ok", "name": "..." }`.
      - Una sola coincidencia de subcadena -> Lanza directo.
      - Múltiples aplicaciones distintas -> Retorna `{ "status": "ambiguous", "candidates": [{"name": "...", "path": "..."}] }`.
      - Cero coincidencias -> Retorna `{ "status": "not_found", "query": "..." }`.
  - `scripts/system_info.py`:
    - Métricas locales no destructivas usando bibliotecas estándar (`ctypes`, `shutil`, `sys`):
      - `memory`: Memoria RAM física total, libre, usada y porcentaje vía `ctypes.windll.kernel32.GlobalMemoryStatusEx`.
      - `storage`: Espacio total, libre y usado en discos (`C:\`, `D:\`, etc.) vía `shutil.disk_usage`.
      - `battery`: Estado de carga y porcentaje vía `ctypes.windll.kernel32.GetSystemPowerStatus`.
      - `volume`: Nivel de volumen maestro vía PowerShell rápido o endpoint Win32.
    - Devuelve JSON formateado limpio en stdout.

#### 3.5.4. `akai-ltm-memory`
- **Ubicación:** `src/akai_brain/.agents/skills/akai-ltm-memory/`
- **Archivos:**
  - `SKILL.md`:
    ```yaml
    ---
    name: akai-ltm-memory
    description: Operaciones estructuradas de lectura, incorporación, actualización y eliminación de recuerdos a largo plazo del usuario en su archivo local.
    ---
    ```
    *Contenido:* Instrucciones para ejecutar `python scripts/manage_ltm.py` con las acciones `add`, `get`, `update`, `delete`.
  - `scripts/manage_ltm.py`:
    - Implementa interfaz CLI (`argparse`):
      - `--action add --category [contexto_usuario|reglas|contexto_general] --title "<titulo>" --content "<contenido>"`
      - `--action get [--category <cat>] [--id <id>]`
      - `--action update --id <id> --content "<nuevo_contenido>"`
      - `--action delete --id <id>`
    - Opera directamente sobre `src/akai_brain/long_term_memory.json`.
    - Genera respaldo automático `.bak` antes de escribir.
    - Preserva el esquema JSON: `next_id`, `contexto_general`, `reglas`, `contexto_usuario`.
    - Devuelve JSON estructurado en stdout con el resultado de la operación.

---

## 4. Matriz de Requisitos Funcionales vs Módulos

| Requisito Funcional | Descripción Resumida | Módulo / Componente Técnico |
|---|---|---|
| **RF-1** | Cerebro en `src/akai_brain/` en texto plano | `src/akai_brain/` |
| **RF-2** | `cwd` fijado en ruta absoluta de `src/akai_brain/` | `src/backend/antigravity_daemon.py` (`AntigravityDaemon.start`) |
| **RF-3** | Marcador de frontera de raíz (`.git`) que detiene escaneo | `src/akai_brain/.git` autogestionado en `antigravity_daemon.py` |
| **RF-4** | Regla en `.gitignore` para no rastrear marcador como submódulo | `.gitignore` en raíz del proyecto |
| **RF-5** | Retiro de `--disable-slash-commands` | `src/backend/antigravity_daemon.py` (`cmd` list) |
| **RF-6** | `AGENTS.md` propio (~300 tokens) con identidad y contrato | `src/akai_brain/AGENTS.md` |
| **RF-7** | Validación del Contrato de 4 Campos JSON | `src/backend/antigravity_daemon.py` (`_sanitize_and_parse_response`) |
| **RF-8** | Retención nativa de contexto en sesión activa (sin reenviar historial) | `src/backend/antigravity_daemon.py` (`_initialized_session`) |
| **RF-9** | Registro continuo de turnos (`voz` + `modulo_izquierdo`) | `src/backend/antigravity_daemon.py` -> `last_session_context.json` |
| **RF-10** | Límite máximo estricto de 10 intercambios (20 mensajes) FIFO | `src/backend/antigravity_daemon.py` (`_record_turn_to_session_context`) |
| **RF-11** | Inyección única en turno inicial (#1) de LTM + historial | `src/backend/antigravity_daemon.py` (`send_instruction`) |
| **RF-12** | Conmutación `_initialized_session = True` y turnos limpios posteriores | `src/backend/antigravity_daemon.py` (`send_instruction`) |
| **RF-13** | Migración de `long_term_memory.json` y purga de legados | `src/akai_brain/long_term_memory.json`, eliminación de `chat_history.json` y `memory_manager.py` |
| **RF-14** | Desvinculación de referencias legadas en backend | `src/backend/core.py`, `src/backend/ltm_manager.py` |
| **RF-15** | Skill `akai-search-mft` (`SKILL.md` + `open_item.py`) | `src/akai_brain/.agents/skills/akai-search-mft/` |
| **RF-16** | Apertura desacoplada de archivos con espacios vía `open_item.py` | `src/akai_brain/.agents/skills/akai-search-mft/scripts/open_item.py` |
| **RF-17** | Skill `akai-safe-recycle` con doble confirmación verbal obligatoria | `src/akai_brain/.agents/skills/akai-safe-recycle/SKILL.md` |
| **RF-18** | Envío a Papelera de Reciclaje tras confirmación verbal positiva | `src/akai_brain/.agents/skills/akai-safe-recycle/scripts/recycle_item.py` |
| **RF-19** | Aborto de reciclaje si usuario dice "no" o cambia de tema | `src/akai_brain/.agents/skills/akai-safe-recycle/SKILL.md` |
| **RF-20** | Prohibición terminante de borrado destructivo permanente | `src/akai_brain/.agents/skills/akai-safe-recycle/` |
| **RF-21** | Skill `akai-os-control` (`launch_app.py` + `system_info.py`) | `src/akai_brain/.agents/skills/akai-os-control/` |
| **RF-22** | Lanzamiento directo o desambiguación con tarjetas `[1]`, `[2]` | `src/akai_brain/.agents/skills/akai-os-control/scripts/launch_app.py` |
| **RF-23** | Skill `akai-ltm-memory` (`manage_ltm.py`) | `src/akai_brain/.agents/skills/akai-ltm-memory/` |
| **RF-24** | CRUD estructurado sobre `long_term_memory.json` | `src/akai_brain/.agents/skills/akai-ltm-memory/scripts/manage_ltm.py` |

---

## 5. Cumplimiento de Requisitos No Funcionales (RNF)

1. **RNF-1 (Zero-Bloatware y CPU ~0% en Reposo):**
   - Los scripts deterministas de las skills se ejecutan solo bajo demanda puntual.
   - No existen loops de polling, servidores de fondo adicionales ni hilos permanentes.
2. **RNF-2 (0 MB VRAM consumida en la RTX 2060):**
   - El subproceso `agy.exe` y los scripts deterministas en Python se ejecutan íntegramente en CPU y memoria RAM convencional del sistema.
3. **RNF-3 (Economía Estricta de Contexto y Tokens):**
   - Contexto inicial dentro de `src/akai_brain/` acotado a ~500 tokens (reducción >80% respecto a los ~2,800 tokens previos).
   - En turnos subsiguientes de la sesión, el payload transmitido contiene exclusivamente el texto nuevo del usuario.
4. **RNF-4 (Latencia y Ejecución Inmediata):**
   - Los scripts `open_item.py`, `recycle_item.py` y `system_info.py` operan en <100 ms usando llamadas Win32 nativas (`ctypes`, `os.startfile`).
5. **RNF-5 (Tolerancia a Fallos Silenciosa):**
   - Los scripts retornan JSON estructurado con códigos de salida claros sin emitir cuadros de diálogo (`MessageBox`).
   - El daemon y `core.py` capturan cualquier contingencia y la reflejan en el orbe de estado con `#D60B0B` o mensaje de recuperación.
6. **RNF-6 (Integridad de Sistema de Archivos en Windows):**
   - Tratamiento de rutas con comillas y espacios mediante `os.path.abspath` y normalización de barras.
