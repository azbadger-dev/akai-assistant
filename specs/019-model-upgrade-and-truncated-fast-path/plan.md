# Plan de Arquitectura Técnica — Spec 019: Actualización de Modelos del Cerebro (`gemini-4-hydrogen-high` / `gemini-4-neon-high`) y Recuperación Mecánica Local ante Comandos Truncados

**Estado:** Aprobado para Implementación  
**Área:** Deep Brain (`AntigravityDaemon`) / Fast-Path Router Local / Máquina de Estados Conversacional (`core.py`) / Resiliencia STT (`audio_engine.py`)  
**Alcance Unificado del Roadmap:** Nivel 1 — `HF-015` + `HF-016`  
**Especificación:** [specs/019-model-upgrade-and-truncated-fast-path/spec.md](spec.md)  
**Fecha:** Noviembre 2026  
**Autor:** SDD Software Architect  

---

## 1. Visión General y Objetivos Técnicos

La **Spec 019** unifica dos mejoras estructurales de Nivel 1 sin incrementar la huella de memoria ni añadir dependencias externas:

1. **Bloque A (`HF-015`) — Actualización Cognitiva del Cerebro y Desacoplamiento de `--effort`:**
   - Elevar el Perfil Base (`LOW`) de `gemini-3.8-flash-low` (`--effort low`) a **`gemini-4-hydrogen-high`** con **`--effort high`**.
   - Elevar el Perfil Razonamiento Avanzado (`HIGH`) de `gemini-3.8-flash-high` (`--effort high`) a **`gemini-4-neon-high`** con **`--effort high`**.
   - Erradicar la heurística defectuosa en [src/backend/antigravity_daemon.py](../../src/backend/antigravity_daemon.py) (`"HIGH" if effort.lower() == "high" else "LOW"`), la cual invertiría por completo los estados lógicos del sistema al usar `effort="high"` tanto en el perfil base como en el avanzado.
   - Ampliar el watchdog de conmutación en caliente (`--continue`) de `5.0s` a **`8.0s`** (`SWITCH_WATCHDOG_TIMEOUT = 8.0`) preservando la recuperación resiliente silenciosa hacia `LOW` y el ciclo íntegro de retorno automático.
   - Actualizar la referencia descriptiva en [src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md#L84) sin añadir disparadores en `REASONING_PATTERNS`.

2. **Bloque B (`HF-016`) — Recuperación Mecánica Local ante Comandos Truncados (`< 150 ms`):**
   - Evitar viajes innecesarios al subproceso `agy.exe` cuando el usuario o el motor STT corta una orden mecánica (*"abre"*, *"abre el"*, *"pon el modo"*, *"cambia las luces a"*, *"enciende"*, *"apaga la luz del"*, *"pon"*).
   - Incorporar detección léxica determinista (`< 5 ms` CPU) en [src/backend/fast_path_router.py](../../src/backend/fast_path_router.py) blindada contra falsos positivos en `difflib`, preposiciones colgantes de luz y oraciones conversacionales completas.
   - Gestionar una máquina de estados efímera de **un único reintento** (`pending_fast_path_intent`) en [src/backend/core.py](../../src/backend/core.py) que resuelva el objetivo faltante en `< 150 ms`, active la doble confirmación de apagado si aplica (`"apaga"` + `"la computadora"`), cancele cálidamente antes de colapsar el dock (`"cancela"` / `"nada"`), acepte cambios de tema o Standby real, escale con frase reconstruida a `gemini-4-hydrogen-high` ante objetivos no indexados y limpie el estado ante silencios, errores STT (`audio_engine.py`), `✕` o `Escape`.

### Principios Arquitectónicos Innegociables
- **Zero-Bloatware & Cero Dependencias Nuevas:** `0.00%` CPU en reposo (`STANDBY`), `0 MB` VRAM en RTX 2060, incremento neto de RAM `< 1.0 MB`, **0** librerías externas nuevas y **0** frameworks de UI/tests añadidos.
- **Hilo UI PyWebView No Bloqueante:** Toda operación de subprocesos (`agy.exe`), red (`Edge-TTS`) y sockets (`TCP 5577`) se ejecuta de forma asíncrona (`asyncio` en `BackendAsyncLoop`) o en hilos demonio ligeros.
- **Tolerancia a Fallos Silenciosa:** Ningún timeout de watchdog, error de captura STT o fallo en la resolución de `pending_fast_path_intent` emite diálogos del sistema operativo; todo incidente se registra en [logs/akai.log](../../logs/akai.log) y retorna al estado base seguro.
- **Contrato Estricto de 4 Campos JSON & Voz Vivienne:** Todas las respuestas locales preservan `{voz, texto_orbe (<= 60 chars), modulo_izquierdo, espera_respuesta}` con `fr-FR-VivienneMultilingualNeural` (`xml:lang='es-ES'`).

---

## 2. Diagrama de Arquitectura y Flujos de Datos

### 2.1. Arquitectura de Perfiles Cognitivos y Watchdog (Bloque A)

```mermaid
stateDiagram-v2
    [*] --> LOW: "Arranque en frio (gemini-4-hydrogen-high, effort=high)"
    LOW --> HIGH: "switch_reasoning_mode HIGH (--continue, watchdog 8.0s)"
    HIGH --> LOW: "espera_respuesta=false / rechazo / timeout 10s / Standby / X"
    HIGH --> LOW_RECOVERY: "Timeout > 8.0s o fallo en agy.exe (taskkill /F /T + log)"
    LOW_RECOVERY --> LOW: "Reinicio resiliente con --continue (gemini-4-hydrogen-high)"
    LOW --> LOW: "abort_in_flight o CancelledError (purga y reinicio --continue)"
    HIGH --> LOW: "abort_in_flight o CancelledError (purga y reinicio a LOW)"
```

### 2.2. Flujo de Recuperación Mecánica Local y Estado Pendiente Efímero (Bloque B)

```mermaid
flowchart TD
    UserVoice["Locucion STT -> on_command_detected(texto)"] --> CheckPending{"¿pending_fast_path_intent activo?"}

    CheckPending -- "SÍ" --> CheckCancel{"¿Cancelacion verbal explicita? (nada/cancela/no/olvidalo)"}
    CheckCancel -- "SÍ" --> ClearCancel["Limpia pending -> 'De acuerdo, cancelado.' (< 150 ms, espera=false)"]
    CheckCancel -- "NO" --> CheckStandby1{"¿Standby real? (descansa/cierrate/duermete)"}
    CheckStandby1 -- "SÍ" --> DoStandby1["Limpia pending -> Colapsar a STANDBY"]
    CheckStandby1 -- "NO" --> ResolveClar["Consume y limpia pending = None (1 solo reintento)"]

    ResolveClar --> CheckAutoCmd{"¿Orden autonoma o cambio de tema?"}
    CheckAutoCmd -- "Fast-Path completo" --> ExecLocal["Ejecucion local (< 150 ms)"]
    CheckAutoCmd -- "Tema nuevo / charla" --> EscalateRaw["Deep Brain: texto original (gemini-4-hydrogen-high)"]
    CheckAutoCmd -- "NO" --> CheckRepeatTrunc{"¿Otro prefijo truncado o invalido?"}
    CheckRepeatTrunc -- "SÍ" --> AbortTurn["Cierre local limpio sin re-preguntar (espera=false)"]
    CheckRepeatTrunc -- "NO" --> DomainEval["Evaluacion acotada al dominio de pending_intent"]

    DomainEval -- "Match local (App / Escena / Luz / Todas)" --> ExecLocal
    DomainEval -- "apaga + computadora/pc" --> PromptShutdown["awaiting_shutdown_confirmation = True"]
    DomainEval -- "No indexado (ej. Blender / fiesta)" --> EscalateCombined["Deep Brain: frase reconstruida (gemini-4-hydrogen-high)"]

    CheckPending -- "NO" --> CheckStandby2{"¿is_standby_command?"}
    CheckStandby2 -- "SÍ" --> DoStandby2["Colapsar a STANDBY"]
    CheckStandby2 -- "NO" --> CheckShutdown{"¿awaiting_shutdown_confirmation?"}
    CheckShutdown -- "SÍ" --> HandleShutdown["Ejecutar o cancelar shutdown"]
    CheckShutdown -- "NO" --> CheckReason{"¿awaiting_reasoning_confirmation?"}
    CheckReason -- "SÍ" --> HandleReason["Continuar HIGH o revertir a LOW"]
    CheckReason -- "NO" --> FPEval["FastPathRouter.evaluate_and_execute(texto, allow_truncated=True)"]

    FPEval -- "None" --> DeepBrain["RAM ACK (< 20 ms) + Deep Brain"]
    FPEval -- "action = clarify_*" --> SetPending["pending_fast_path_intent = action -> Vivienne + trigger_auto_mic()"]
    FPEval -- "Otro match" --> ExecLocal
```

---

## 3. Especificación Técnica de Componentes

### 3.1. Bloque A: `src/backend/antigravity_daemon.py` y `src/akai_brain/AGENTS.md`

#### 3.1.1. Constantes Inmutables de Perfiles Cognitivos y Watchdog
Al nivel de módulo en [src/backend/antigravity_daemon.py](../../src/backend/antigravity_daemon.py):

```python
REASONING_PROFILES: Dict[str, Tuple[str, str]] = {
    "LOW": ("gemini-4-hydrogen-high", "high"),
    "HIGH": ("gemini-4-neon-high", "high"),
}
BASE_REASONING_MODE: str = "LOW"
DEFAULT_BASE_MODEL, DEFAULT_BASE_EFFORT = REASONING_PROFILES[BASE_REASONING_MODE]
HIGH_REASONING_MODEL, HIGH_REASONING_EFFORT = REASONING_PROFILES["HIGH"]
SWITCH_WATCHDOG_TIMEOUT: float = 8.0
```

#### 3.1.2. Desacoplamiento Explícito de `current_reasoning_mode` respecto a `--effort`
Se incorpora el helper interno estático `_resolve_reasoning_mode(model: str, reasoning_mode: Optional[str] = None) -> str`:
1. Si `reasoning_mode` se especifica explícitamente y `reasoning_mode.strip().upper() in REASONING_PROFILES`, retorna dicho valor (`"LOW"` o `"HIGH"`).
2. De lo contrario, evalúa el identificador del modelo (`model.strip().lower()`):
   - Si coincide con `HIGH_REASONING_MODEL.lower()` o contiene `"neon"` $\rightarrow$ retorna `"HIGH"`.
   - Si coincide con `DEFAULT_BASE_MODEL.lower()` o contiene `"hydrogen"` $\rightarrow$ retorna `"LOW"`.
   - Valor por defecto ante cualquier otro modelo: `BASE_REASONING_MODE` (`"LOW"`).
3. **Prohibición:** Bajo ninguna circunstancia se consultará `effort` para inferir `current_reasoning_mode`.

#### 3.1.3. Refactorización Completa de Puntos de Arranque y Recuperación
Se reemplazan el **100%** de referencias hardcodeadas a `gemini-3.8-flash-low` y `gemini-3.8-flash-high` en todos los métodos de `AntigravityDaemon`:

| Método / Bloque | Comportamiento Actual (Obsoleto) | Diseño Objetivo (Spec 019) |
|---|---|---|
| `__init__` | `current_model = "gemini-3.8-flash-low"`, `current_effort = "low"` | `current_reasoning_mode = BASE_REASONING_MODE`, `current_model = DEFAULT_BASE_MODEL`, `current_effort = DEFAULT_BASE_EFFORT` |
| `_start_unlocked` | Defaults `"gemini-3.8-flash-low"`, `"low"`; inferencia por `effort == "high"` | Firma `(self, model: str = DEFAULT_BASE_MODEL, effort: str = DEFAULT_BASE_EFFORT, use_continue: bool = False, reasoning_mode: Optional[str] = None)`; asigna `self.current_reasoning_mode = self._resolve_reasoning_mode(model, reasoning_mode)` |
| `_restart_unlocked` | Usa `self.current_model` / `self.current_effort` | Mantiene el modelo/esfuerzo vigentes (o los pasados) propagando `reasoning_mode=self._resolve_reasoning_mode(target_model)` para preservar coherencia tras caídas en `HIGH` o `LOW` |
| `switch_reasoning_mode` | Hardcoded `3.8-flash-*`; watchdog `5.0s`; fallback `3.8-flash-low` | Resuelve `(target_model, target_effort) = REASONING_PROFILES[target_upper]`; ejecuta `asyncio.wait_for(..., timeout=SWITCH_WATCHDOG_TIMEOUT)` (`8.0s`); ante timeout o excepción detiene con `_stop_unlocked()`, registra en `logs/akai.log` y recupera con `_start_unlocked(DEFAULT_BASE_MODEL, DEFAULT_BASE_EFFORT, use_continue=True, reasoning_mode=BASE_REASONING_MODE)` bajo `SWITCH_WATCHDOG_TIMEOUT`. Si la recuperación fallara, fuerza en memoria los atributos al perfil base (`LOW`, `gemini-4-hydrogen-high`, `high`) para evitar estado `HIGH` huérfano |
| `abort_in_flight` | Hardcoded `3.8-flash-high` / `3.8-flash-low` | Resuelve `(target_model, target_effort)` desde `REASONING_PROFILES[target_upper]` y reinicia con `--continue` pasando `reasoning_mode=target_upper` |
| `send_instruction` (`except asyncio.CancelledError`) | Hardcoded `gemini-3.8-flash-low`, `effort="low"` | Purga subproceso con `_stop_unlocked()` y reinicia con `_start_unlocked(DEFAULT_BASE_MODEL, DEFAULT_BASE_EFFORT, use_continue=True, reasoning_mode=BASE_REASONING_MODE)` antes de relanzar `CancelledError` |

#### 3.1.4. Sincronización en `core.py` ante Fallo de Watchdog y Actualización de `AGENTS.md`
- En [src/backend/core.py](../../src/backend/core.py) dentro de `execute_action()`: si `is_reasoning_run` es `True` y `await daemon.switch_reasoning_mode("HIGH")` retorna `False` (watchdog vencido y recuperación automática a `LOW`), `core.py` sincronizará `current_reasoning_mode = "LOW"`, `is_reasoning_run = False` y `set_deep_focus_ui(False)` para mantener consistencia exacta entre UI y demonio mientras la consulta procede en `gemini-4-hydrogen-high`.
- Se mantienen intactos todos los flujos de retorno automático a `LOW` (RF-7: fin de locución con `espera_respuesta=False`, rechazo/timeout en `awaiting_reasoning_confirmation`, `request_standby()`, comando verbal de Standby y `on_timeout()`).
- En [src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md#L84), la línea 84 se actualiza textualmente a:
  `Cuando te encuentres operando bajo modo de razonamiento avanzado / extendido (\`gemini-4-neon-high\` con \`--effort high\`):`
- `REASONING_PATTERNS` en `src/backend/core.py` **no se modifica** (alcance aprobado en Fase 3).

---

### 3.2. Bloque B: `src/backend/fast_path_router.py`

#### 3.2.1. Normalización de Borde y Estructuras de Contrato
1. **Constantes y contrato en `fast_path_router.py`:**
   - `TRUNCATED_CLARIFY_ACTIONS: Set[str] = {"clarify_app", "clarify_scene", "clarify_power_on", "clarify_power_off", "clarify_ambiguous_pon"}`
   - `INVALID_APP_QUERIES: Set[str] = {"el", "la", "los", "las", "mi", "un", "una", "unos", "unas", "modo", "por favor", "porfa", "akai", "oye", "oye akai"}`
   - `CLARIFICATION_CANCEL_PHRASES: Set[str]` con las expresiones explícitas de cancelación: `{"nada", "nada mas", "ya nada", "cancela", "cancelar", "cancelalo", "cancelala", "olvidalo", "olvidala", "olvidate", "no importa", "dejalo", "dejala", "dejalo asi", "dejalo ahi", "ya no", "no", "ninguna", "ninguno", "ni uno", "ni una", "no nada", "no cancela", "no dejalo", "no olvidalo", "no quiero", "no quiero nada", "no quiero abrir nada"}`
   - Helper `_strip_edge_fillers(clean: str) -> str`: remueve iterativamente en los extremos (inicio y fin) las partículas opcionales `"oye akai"`, `"akai"`, `"por favor"`, `"porfa"` (con bordes de palabra `\b`) sin alterar el contenido central.
   - Helper `_strip_courtesies_only(clean: str) -> str`: remueve únicamente `"por favor"`, `"porfa"`, `"gracias"`, `"muchas gracias"` y el vocativo inicial `"oye akai"` (o `"akai "` cuando le siguen más palabras), **preservando `"akai"` cuando es el núcleo de una respuesta** (p. ej. `"modo akai"` o `"akai"` al responder qué escena activar en `clarify_scene` / `clarify_ambiguous_pon`).

#### 3.2.2. Corrección de Preposiciones Colgantes y Precedencia en `_evaluate_lighting()`
En `_evaluate_lighting(self, clean: str)`:
1. **Escenas (`2.1`):** Se mantiene la evaluación inicial de `self.scene_manager.get_scenes()` (si hay escena completa, p. ej. `"pon el modo akai"`, se aplica de inmediato).
2. **Guarda de Preposición Colgante (`2.1b`):**
   - Regex compilada: `DANGLING_LIGHT_PREP_RE = re.compile(r"\b(?:luz|luces)\s+(?:de|del|de\s+la|de\s+los|de\s+las)\s*$")`
   - Se evalúa sobre `stripped = _strip_edge_fillers(clean)`.
   - Si `DANGLING_LIGHT_PREP_RE.search(stripped)` coincide (p. ej. `"apaga la luz del"`, `"apaga la luz de"`, `"enciende las luces de la"`), `_evaluate_lighting` retorna `None` inmediatamente para que el comando caiga limpiamente en `_evaluate_truncated_command()` (`clarify_power_off` / `clarify_power_on`).
   - Frases sin preposición colgante (`"apaga la luz"`, `"enciende las luces"`, `"apaga las luces por favor"`) **no** coinciden con `DANGLING_LIGHT_PREP_RE` y siguen ejecutándose como órdenes colectivas completas.
3. **Guarda Conversacional (`2.1c`):** Si `clean` inicia con estructura interrogativa/explicativa (`explicame`, `por que`, `como se`, `que es`, `cuando `), retorna `None` para evitar falsos positivos en preguntas sobre hardware/luces.
4. **Prioridad de Dispositivos Individuales sobre Colectivos (`2.2` antes que `2.3`):**
   - Evaluar primero **Monitor** (`\b(?:monitor|barra)\b`) y **Cama** (`\b(?:cama|cabecera)\b`) siempre que no aparezca el otro dispositivo en la misma frase, y **luego** órdenes colectivas (`\b(?:luces|luz|todo)\b` o locución exacta `"apagalas"` / `"apagarlas"` / `"enciendelas"` / `"encenderlas"` / `"prendelas"`).
   - Esto corrige el sombreado previo donde `"apaga la luz del monitor"` disparaba las dos luces al contener `"luz"`, garantizando que `"apaga la luz del monitor"` apague solo el monitor mientras `"apaga la luz"` y `"apaga la luz del"` sigan sus rutas respectivas.

#### 3.2.3. Blindaje Anti-Falsos Positivos en `_evaluate_app_launch()` (RF-12)
Se actualiza `_evaluate_app_launch(self, clean: str, require_verb: bool = False) -> Optional[FastPathResult]`:
1. Antes de evaluar la capa 1/2, se aplica `stripped = _strip_edge_fillers(clean)`. Si queda vacío, retorna `None`.
2. Si `not require_verb`: mantiene el acceso directo `if stripped in HOMOPHONES_DICT:` (permite decir solo `"Spotify"` en modo normal, pero en resolución acotada fuera de dominio `require_verb=True` lo bloquea).
3. En la expresión regular de verbos de lanzamiento (`abre|abrir|abreme|pon|poner|inicia|iniciar|lanza|lanzar|ejecuta|ejecutar|a ver|muestrame|muestra|quiero ver`), se captura `app_query = m.group(1).strip()`.
4. **Guarda Estricta (RF-12):**
   - Se limpian bordes de cortesía en `app_query` (`app_query = _strip_edge_fillers(app_query)`).
   - Si `not app_query` o `app_query in INVALID_APP_QUERIES` (`{"el", "la", "los", "las", "mi", "un", "una", "unos", "unas", "modo", "por favor", "porfa", "akai", "oye", "oye akai"}`), retorna `None` **antes** de consultar `HOMOPHONES_DICT` o `difflib.SequenceMatcher`.
   - Asimismo, si `clean` inicia con verbo `pon`/`poner`/`ponme` y `app_query.startswith("modo ")` (p. ej. `"pon el modo fiesta"`), retorna `None` para impedir que una escena no registrada intente compararse por `difflib` contra accesos directos del Menú Inicio.

#### 3.2.4. Detector Determinista de Comandos Truncados (`_evaluate_truncated_command`)
Se ejecuta **únicamente** al final de `evaluate_and_execute(text, allow_truncated=True)` (cuando ninguna regla completa de apagado, consultas rápidas, domótica/escenas o apps coincidió):

1. Calcula `core_phrase = _strip_edge_fillers(clean)`. Si está vacío o `"silencio" in clean`, retorna `None`.
2. Evalúa en orden estricto las 4 familias mediante expresiones regulares compiladas y ancladas (`^...$`):

| Orden | Familia (`action`) | Patrón Regex Compilado (sobre `core_phrase`) | `voz` | `texto_orbe` ($\le 60$) | `espera_respuesta` |
|---|---|---|---|---|---|
| 1 | `clarify_app` | `^(?:abre\|abrir\|abreme\|inicia\|iniciar\|lanza\|lanzar\|ejecuta\|ejecutar)(?:\s+(?:el\|la\|los\|las\|mi))?$` | *"¿Qué aplicación quieres que abra, Fabricio?"* | *"¿Qué app abro?"* (14) | `True` |
| 2 | `clarify_scene` | `^(?:(?:pon\|poner\|ponme\|activa\|activar\|activame)\s+(?:el\s+)?modo\|(?:cambia\|cambiar)\s+(?:a\|al)\s+modo\|(?:pon\|poner\|ponme\|cambia\|cambiar)\s+(?:las\s+luces\|la\s+luz)\s+(?:en\|a\|al)(?:\s+(?:el\s+)?modo)?)$` | *"¿Qué modo de luz quieres poner, Fabricio?"* | *"¿Qué modo pongo?"* (16) | `True` |
| 3a | `clarify_power_on` | `^(?:enciende\|encender\|enciendeme\|prende\|prender)(?:\s+(?:el\|la\|las\|los)\|\s+(?:la\s+luz\|las\s+luces)\s+(?:de\|del\|de\s+la\|de\s+los\|de\s+las))?$` | *"¿Qué luz quieres que encienda, Fabricio?"* | *"¿Qué enciendo?"* (14) | `True` |
| 3b | `clarify_power_off` | `^(?:apaga\|apagar\|apagame)(?:\s+(?:el\|la\|las\|los)\|\s+(?:la\s+luz\|las\s+luces)\s+(?:de\|del\|de\s+la\|de\s+los\|de\s+las))?$` | *"¿Qué quieres que apague, Fabricio?"* | *"¿Qué apago?"* (11) | `True` |
| 4 | `clarify_ambiguous_pon` | `^(?:pon\|poner\|ponme)(?:\s+(?:el\|la\|los\|las))?$` | *"¿Qué modo o aplicación quieres que ponga, Fabricio?"* | *"¿Qué modo o app?"* (16) | `True` |

3. **Complejidad Temporal:** Todas las expresiones regulares se compilan una única vez a nivel de módulo (`re.compile(...)`); la evaluación completa consume `< 0.5 ms` de CPU (`<< 5 ms` RNF-1).

#### 3.2.5. Firma de `evaluate_and_execute` y Métodos Públicos de Resolución en `FastPathRouter`

```python
def evaluate_and_execute(self, text: str, allow_truncated: bool = True) -> Optional[FastPathResult]:
    ...
    # 0. Shutdown -> 1. Consultas rápidas -> 2. Domótica/Escenas -> 3. Apps
    # 4. Solo si allow_truncated is True:
    if allow_truncated:
        truncated_result = self._evaluate_truncated_command(clean)
        if truncated_result:
            return truncated_result
    return None
```

Para la resolución del segundo turno (`pending_fast_path_intent`), se agregan los siguientes métodos públicos en `FastPathRouter`:

1. **`is_clarification_cancellation(self, reply_text: str) -> bool`:**
   - Normaliza `reply_text`, remueve marcadores conversacionales de cortesía/vocativo en extremos (`por favor`, `porfa`, `gracias`, `muchas gracias`, `oye akai`, `akai`) y opcionalmente el prefijo `"mejor "`.
   - Retorna `True` únicamente si la frase exacta resultante pertenece a `CLARIFICATION_CANCEL_PHRASES`.
   - **Nota:** Garantiza que `"cancela"`, `"cancelar"`, `"nada"`, `"olvídalo"`, `"no importa por favor"`, `"déjalo así"`, `"ya no"`, `"no"` sean interceptados sin falsos positivos sobre órdenes reales como `"no, abre Chrome"` o `"apaga todo"`.

2. **`build_cancellation_result(self) -> FastPathResult`:**
   - Retorna `FastPathResult(voz="De acuerdo, cancelado.", texto_orbe="Cancelado", modulo_izquierdo=None, espera_respuesta=False, action="clarification_cancelled")`.

3. **`resolve_clarification(self, pending_intent: str, reply_text: str) -> Tuple[Optional[FastPathResult], Optional[str]]`:**
   Retorna `(fast_path_result, escalated_text)` aplicando estrictamente esta jerarquía determinista:
   - **Paso 1 — Cancelación Verbal Explícita:** Si `self.is_clarification_cancellation(reply_text)` es `True`, retorna `(self.build_cancellation_result(), None)`.
   - **Paso 2 — Cambio de Tema u Orden Autónoma Completa:**
     - **2a (Fast-Path autónomo con verbo o consulta):** Se extrae `candidate = _strip_leading_discourse_prefix(clean_reply)` (removiendo `"no "`, `"mejor "`, `"bueno "`, `"oye akai "` si existen al principio). Se evalúa en este orden estricto **con `require_verb=True` en apps** (impidiendo que un sustantivo suelto como `"notas"` o `"código"` abra una app fuera de `clarify_app`):
       1. `_evaluate_shutdown(candidate)` (p. ej. `"apaga la computadora"`)
       2. `_evaluate_quick_queries(candidate)` (p. ej. `"que hora es"`, `"dime el clima"`, `"estado del pc"`)
       3. `_evaluate_lighting(candidate)` solo cuando `candidate` contiene un verbo de acción domótica (`apaga|apagar|apagalas|enciende|encender|enciendelas|prende|prender|pon|poner|ponme|activa|activar|cambia|cambiar`) o una referencia explícita a escena/dispositivo (`modo ...`, `las luces`, `la luz`, `monitor`, `cama`) — p. ej. `"apaga las luces"` o `"pon el modo cine"`.
       4. `_evaluate_app_launch(candidate, require_verb=True)` (p. ej. `"abre Chrome"`, `"inicia Spotify"`).
       - Si alguno retorna un `FastPathResult`, se devuelve `(result, None)` sin anteponer el prefijo anterior.
     - **2b (Cambio de tema conversacional hacia Deep Brain):** Se evalúa `_is_independent_topic_change(candidate, reply_text)`:
       - Verdadero si `reply_text` incluye `"?"`, o si `candidate` inicia con interrogativo (`que`, `como`, `cual`, `quien`, `donde`, `cuando`, `por que`, `cuanto*`), o inicia con verbo de petición independiente (`explica`, `explicame`, `dime`, `cuentame`, `ayudame`, `busca`, `buscame`, `investiga`, `analiza`, `crea`, `haz`, `escribe`, `resume`, `traduce`, `calcula`, `recuerda`, `guarda`, `elimina`, `borra`, `ensename`, `quiero`, `necesito`, `puedes`, `podrias`, `sabes`), o contiene cláusula verbal explicativa (`es un/una/el/la`, `que es`, `son los/las`, `funciona`, `significa`, `sirve para`, `se hace`).
       - Si es `True`, retorna `(None, reply_text.strip())` (sin anteponer el prefijo viejo).
   - **Paso 3 — Guarda Anti-Bucle (1 solo reintento):**
     - Si `self._evaluate_truncated_command(clean_reply)` no es `None` (ej. el usuario repitió `"abre"`, `"pon"`, `"enciende"`) o si `_strip_edge_fillers(clean_reply) in INVALID_APP_QUERIES`:
       - Nunca emite `clarify_*`. Retorna `(FastPathResult(voz="No alcancé a identificar el objetivo, Fabricio. Dime de nuevo cuando quieras.", texto_orbe="Orden incompleta", modulo_izquierdo=None, espera_respuesta=False, action="clarification_aborted"), None)`.
   - **Paso 4 — Evaluación Acotada al Dominio de `pending_intent` y Reconstrucción:**
     Se limpian cortesías preservando `"akai"` como posible nombre de escena (`target_clean = _strip_courtesies_only(clean_reply)`, `raw_target = _strip_courtesies_preserve_case(reply_text)`):
     - **`clarify_app`:**
       - Prueba `_evaluate_app_launch(f"abre {target_clean}", require_verb=False)`.
       - Si coincide $\rightarrow$ `(res, None)`.
       - Si no $\rightarrow$ `(None, f"abre {raw_target}")` (ej. `"abre Blender"` $\rightarrow$ `gemini-4-hydrogen-high`).
     - **`clarify_scene`:**
       - **Prohibido evaluar apps.** Construye `scene_probe`: si `target_clean` empieza por `"modo "` o `"el modo "`, `f"pon {target_clean}"`; si empieza por `"el "`/`"la "` (ej. `"el calido"`), prueba también sin artículo para coincidir con `lighting_scenes.json`.
       - Evalúa únicamente `_evaluate_lighting_scenes(scene_probe)` (y sobre `target_clean` por coincidencia exacta de escena, ej. `"cine"`, `"akai"`, `"modo cine"`).
       - Si coincide $\rightarrow$ `(res, None)`.
       - Si no $\rightarrow$ reconstruye `"pon el modo {raw_target}"` (evitando `"modo modo"` si `raw_target` ya comienza con `"modo "`) $\rightarrow$ `(None, reconstructed)`.
     - **`clarify_power_on`:**
       - **Prohibido evaluar apps.**
       - Si `target_clean in {"todas", "todo", "ambas", "las dos", "todas las luces", "ambas luces", "las luces", "la luz"}` $\rightarrow$ dispara `send_magic_home_async(["monitor", "cama"], CMD_POWER_ON)` y retorna `(FastPathResult(voz="Listo, encendiendo las luces de la habitación.", texto_orbe="Luces encendidas"), None)`.
       - Prueba `_evaluate_lighting_power(f"enciende {target_clean}")` (soporta `"el monitor"`, `"monitor"`, `"la cama"`, `"la luz del monitor"`, etc.).
       - Si coincide $\rightarrow$ `(res, None)`.
       - Si no (ej. `"el ventilador"`) $\rightarrow$ `(None, f"enciende {raw_target}")`.
     - **`clarify_power_off`:**
       - **Prohibido evaluar apps** (garantiza que `"notas"` o `"codigo"` jamás abran Notepad ni VS Code).
       - Mapeo explícito de apagado seguro de PC: si `target_clean` es `"computadora"`, `"computador"`, `"pc"`, `"equipo"`, `"sistema"` (con o sin artículo `"la"`/`"el"`), normaliza a `"apaga la computadora"` y llama a `_evaluate_shutdown(...)`, retornando `(FastPathResult(..., action="prompt_shutdown", espera_respuesta=True), None)`.
       - Si `target_clean in {"todas", "todo", "ambas", "las dos", "todas las luces", "ambas luces", "las luces", "la luz"}` $\rightarrow$ dispara `send_magic_home_async(["monitor", "cama"], CMD_POWER_OFF)` y retorna `(FastPathResult(voz="Listo, apagando todas las luces de la habitación.", texto_orbe="Luces apagadas"), None)`.
       - Prueba `_evaluate_lighting_power(f"apaga {target_clean}")` (ej. `"el monitor"`, `"la cama"`).
       - Si no (ej. `"notas"`, `"el televisor"`) $\rightarrow$ `(None, f"apaga {raw_target}")`.
     - **`clarify_ambiguous_pon`:**
       - Prueba primero escenas (`_evaluate_lighting_scenes(target_clean)` / `f"pon el modo {target_clean}"`). Si coincide $\rightarrow$ `(res, None)`.
       - Si `target_clean` no inicia con `"modo "`, prueba apps (`_evaluate_app_launch(f"abre {target_clean}")`). Si coincide $\rightarrow$ `(res, None)`.
       - Si ninguno coincide (ej. `"música lo-fi"`) $\rightarrow$ `(None, f"pon {raw_target}")`.

---

### 3.3. Bloque B: Ciclo de Vida en `src/backend/core.py` y `src/backend/audio_engine.py`

#### 3.3.1. Variable de Estado y Helper de Despacho en `core.py`
1. Declarar en el bloque de estados globales de [src/backend/core.py](../../src/backend/core.py) (junto a `awaiting_shutdown_confirmation`):
   ```python
   pending_fast_path_intent: Optional[str] = None
   ```
   E importar `TRUNCATED_CLARIFY_ACTIONS` desde `fast_path_router`.
2. Extraer un helper interno `_dispatch_fast_path_result(fp_result: FastPathResult, display_text: str, current_id: int, audio: AudioEngine)` para unificar el despacho TTS in-memory (`synthesize_speech_bytes` con Vivienne), actualización de estado `SPEAKING` en Tray/Dock, asignación de `last_espera_respuesta = fp_result.espera_respuesta` y liberación de `audio.is_processing_locked = False`.
   - Si dentro de `execute_fast_path` ocurre una excepción antes de invocar `playAkaiVoice` o se invalida `global_interaction_id != current_id`, se limpia `pending_fast_path_intent = None` defensivamente.

#### 3.3.2. Orden Exacto de Evaluación en `on_command_detected`
1. **Cancelación de Aclaración Pendiente (antes de `is_standby_command`):**
   Si `pending_fast_path_intent` está activo y `fast_path_router.is_clarification_cancellation(texto)` es `True`:
   - `pending_fast_path_intent = None`
   - `_dispatch_fast_path_result(fast_path_router.build_cancellation_result(), texto, current_id, audio)` y `return`.
   *(Resuelve la colisión de `"cancela"` / `"cancelar"` con `is_standby_command` descrita en Spec 019 §7.3).*
2. **Standby Real (`is_standby_command(texto)`):**
   - Limpia `pending_fast_path_intent = None` junto con `awaiting_reasoning_confirmation = False` y `awaiting_shutdown_confirmation = False`, y colapsa a `STANDBY`.
3. **Confirmaciones Previas (`awaiting_shutdown_confirmation`, `awaiting_reasoning_confirmation`):**
   - Mantienen su comportamiento; además garantizan `pending_fast_path_intent = None`.
4. **Resolución de `pending_fast_path_intent` o Evaluación Normal de Fast-Path:**
   - Si `pending_fast_path_intent` está activo:
     - Captura `active_pending = pending_fast_path_intent` e inmediatamente limpia **`pending_fast_path_intent = None`** (garantía estricta de 1 solo reintento).
     - Llama a `fp_result, escalated_text = fast_path_router.resolve_clarification(active_pending, texto)`.
     - Si `fp_result is not None`:
       - Si `fp_result.action == "prompt_shutdown"`: `awaiting_shutdown_confirmation = True`.
       - `_dispatch_fast_path_result(fp_result, texto, current_id, audio)` y `return`.
     - Si `fp_result is None`: asigna `texto = escalated_text or texto` y continúa hacia Caso B (`detect_reasoning_intent(texto)` + Track A/B hacia `gemini-4-hydrogen-high`).
   - Si `pending_fast_path_intent` es `None`:
     - Llama a `fp_result = fast_path_router.evaluate_and_execute(texto, allow_truncated=True)`.
     - Si `fp_result is not None`:
       - Si `fp_result.action in TRUNCATED_CLARIFY_ACTIONS`: `pending_fast_path_intent = fp_result.action`.
       - Elif `fp_result.action == "prompt_shutdown"`: `awaiting_shutdown_confirmation = True`.
       - `_dispatch_fast_path_result(fp_result, texto, current_id, audio)` y `return`.

#### 3.3.3. Preservación en `trigger_auto_mic()` y Limpieza Exhaustiva (RF-15, RF-18)
- **Preservación en escucha automática (`trigger_auto_mic()` / `on_wake_word_detected()`):**
  - En `audio_engine.py`, `trigger_auto_mic()` dispara `_trigger_mic_event` el cual llama a `on_wake_word_detected()` en `core.py`.
  - `on_wake_word_detected()` **NO** borra `pending_fast_path_intent`, permitiendo que el ciclo `on_tts_finished('final')` $\rightarrow$ `last_espera_respuesta == True` $\rightarrow$ `trigger_auto_mic()` $\rightarrow$ `on_wake_word_detected()` $\rightarrow$ `_execute_recording_cycle()` conserve intacta la intención pendiente hasta recibir la respuesta verbal del usuario.
- **Limpieza Inmediata en Todos los Puntos de Abandono (RF-18):**
  - `on_timeout()` en `core.py`: asigna `pending_fast_path_intent = None` (y `awaiting_shutdown_confirmation = False`).
  - `request_standby()` (botón `✕` en UI) y `standby_completed()` en `core.py`: asignan `pending_fast_path_intent = None`.
  - `close_all()` (tecla `Escape` en `app.js` / `expanded.js`): asigna `pending_fast_path_intent = None` antes de detener servicios y salir (`os._exit(0)`).
  - **Resiliencia STT en `src/backend/audio_engine.py`:** En `_record_and_transcribe()`, los bloques `except Exception as e:` (p. ej. `sr.RequestError` por caída de red durante reconocimiento de Google STT) y `except Exception as ex:` (fallo de micrófono) actualmente solo imprimen por consola y retornan `None` sin invocar `self.on_timeout()`, lo que dejaría `pending_fast_path_intent` colgado y la UI atascada en `"PROCESANDO AUDIO..."`. Se añade `if self.on_timeout: self.on_timeout()` cuando `not self._abort_listen.is_set()`, garantizando la limpieza inmediata de `pending_fast_path_intent` y el restablecimiento silencioso de la UI ante cualquier fallo STT.

---

## 4. Riesgos Técnicos y Mitigaciones

| Riesgo Técnico | Impacto | Estrategia de Mitigación |
|---|---|---|
| **Inversión lógica de `current_reasoning_mode` por `effort="high"` en `gemini-4-hydrogen-high`** | El modo base se marcaría como `"HIGH"`, dispararía Deep Focus visual en la UI y rompería el retorno automático. | Desacoplamiento total en `_resolve_reasoning_mode()` evaluando exclusivamente el parámetro explícito `reasoning_mode` o el nombre del modelo (`neon` $\rightarrow$ `"HIGH"`, `hydrogen` $\rightarrow$ `"LOW"`). |
| **Colisión de `"cancela"` / `"cancelar"` con `is_standby_command()`** | Decir `"cancela"` tras una re-pregunta colapsaría el dock a Standby en lugar de responder *"De acuerdo, cancelado."* | Evaluar `fast_path_router.is_clarification_cancellation(texto)` **antes** de `is_standby_command(texto)` cuando `pending_fast_path_intent` esté activo. |
| **Falso disparo de luces colectivas con `"apaga la luz del"` o `"apaga la luz del monitor"`** | Apagaría todas las luces ante una frase truncada o una orden individual. | Guarda `DANGLING_LIGHT_PREP_RE` antes de evaluar luces colectivas y evaluación prioritaria de dispositivos individuales (`monitor`/`cama`) antes de los colectivos. |
| **Sustantivo de app (`"notas"`, `"código"`) disparado en dominio ajeno (`clarify_power_off` / `clarify_scene`)** | Responder `"notas"` a *"¿Qué quieres que apague?"* abriría Notepad por error. | En `resolve_clarification()`, el Paso 2 exige `require_verb=True` para apps autónomas y el Paso 4 restringe la evaluación al dominio exacto de `pending_intent`. |
| **Corrupción de escena `"modo akai"` / `"akai"` por limpieza de vocativo** | Stripping de `"akai"` dejaría vacío el nombre de la escena al responder *"¿Qué modo pongo?"* | `_strip_courtesies_only()` usado en el Paso 4 preserva `"akai"` dentro del contenido objetivo; solo `_strip_edge_fillers()` remueve `"akai"` al validar prefijos truncados y cortesías. |
| **Fuga de `pending_fast_path_intent` ante `sr.RequestError` o excepción de micrófono** | Si falla Google STT, la próxima invocación de Wake Word interpretaría la nueva orden como respuesta a la aclaración vieja. | Invocar `self.on_timeout()` también en los bloques `except Exception` de `_record_and_transcribe()` en `audio_engine.py`, limpiando `pending_fast_path_intent` dentro de `on_timeout()` en `core.py`. |
| **Timeout de `agy.exe` (> 8.0s) durante conmutación a `gemini-4-neon-high`** | Bloqueo del bucle asíncrono o procesos `agy.exe` zombi. | `asyncio.wait_for(..., timeout=SWITCH_WATCHDOG_TIMEOUT)` (`8.0s`) + `_stop_unlocked()` (`taskkill /F /T`) + recuperación automática a `DEFAULT_BASE_MODEL` (`LOW`) con `--continue`. |

---

## 5. Estrategia de Validación y Certificación

Cumpliendo la política **Zero-Bloatware** (`docs/constitution.md` §3.5 y `AGENTS.md` §7), no se integrarán `pytest` ni librerías externas de testing al repositorio:

1. **Verificación Estática y de Contrato (`< 5 ms` CPU, 0 refs obsoletas):**
   - Inspección directa de ausencia total de `gemini-3.8-flash-*` en `src/backend/antigravity_daemon.py` y `src/akai_brain/AGENTS.md`.
   - Verificación temporal (en `scratch/` con purga obligatoria al cierre) de latencia determinista (`< 5 ms`) y de todos los patrones positivos/negativos en `FastPathRouter`.
2. **Pruebas Interactivas en Vivo en PyWebView (`Git Bash`):**
   - Siguiendo las directivas de `ENVIRONMENT.md`, ejecutar en **Git Bash** (`./.venv/Scripts/python.exe src/backend/core.py --wake` previa limpieza `taskkill //F //IM pythonw.exe 2>/dev/null || true`) y validar E2E los **18 Criterios de Aceptación (`CA-01` a `CA-18`)** y los **8 Casos Límite y de Estrés (`EC-01` a `EC-08`)** descritos en [specs/019-model-upgrade-and-truncated-fast-path/testing-checklist.md](testing-checklist.md).
3. **Auditoría Zero-Bloatware y Cierre de Roadmap:**
   - Confirmar `0.00%` CPU en reposo, `0 MB` VRAM dedicada en RTX 2060, `0` procesos `agy.exe` zombi, `< 1.0 MB` de delta en RAM y `logs/akai.log` limpio de excepciones no manejadas.
   - Al certificarse el 100% en QA, marcar `[x]` en `HF-015` y `HF-016` dentro de [docs/roadmap.md](../../docs/roadmap.md), actualizar [MEMORY.md](../../MEMORY.md) y purgar cualquier archivo temporal sin ejecutar `git commit` autónomo.
