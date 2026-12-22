# Tasks — Spec 019: Actualización de Modelos del Cerebro (`gemini-4-hydrogen-high` / `gemini-4-neon-high`) y Recuperación Mecánica Local ante Comandos Truncados

**Estado:** Implementada, Certificada por QA (26/26 PASA) y Cierre Documental Completado — Pendiente Validación Manual en Vivo del Usuario  
**Especificación:** [specs/019-model-upgrade-and-truncated-fast-path/spec.md](spec.md)  
**Plan Técnico:** [specs/019-model-upgrade-and-truncated-fast-path/plan.md](plan.md)  
**Planilla de Testing:** [specs/019-model-upgrade-and-truncated-fast-path/testing-checklist.md](testing-checklist.md)  

---

## Fase 1: Bloque A (`HF-015`) — Perfiles Cognitivos, Watchdog `8.0s` y Desacoplamiento de `--effort`

- [x] **T1.1: Centralizar constantes de perfiles cognitivos y watchdog en `src/backend/antigravity_daemon.py`**
  - Definir constantes explícitas a nivel de módulo: `REASONING_PROFILES = {"LOW": ("gemini-4-hydrogen-high", "high"), "HIGH": ("gemini-4-neon-high", "high")}`, `BASE_REASONING_MODE = "LOW"`, `DEFAULT_BASE_MODEL`, `DEFAULT_BASE_EFFORT`, `HIGH_REASONING_MODEL`, `HIGH_REASONING_EFFORT` y `SWITCH_WATCHDOG_TIMEOUT = 8.0`.
  - Implementar el método auxiliar `_resolve_reasoning_mode(model: str, reasoning_mode: Optional[str] = None) -> str` que derive `"HIGH"` exclusivamente para `reasoning_mode="HIGH"` o modelo `gemini-4-neon-high` (`"neon"`) y `"LOW"` para `gemini-4-hydrogen-high` (`"hydrogen"`), prohibiendo cualquier inferencia basada en `--effort`.

- [x] **T1.2: Refactorizar `__init__`, `_start_unlocked` y `_restart_unlocked` en `src/backend/antigravity_daemon.py`**
  - Actualizar `__init__` para inicializar `current_reasoning_mode = BASE_REASONING_MODE`, `current_model = DEFAULT_BASE_MODEL` y `current_effort = DEFAULT_BASE_EFFORT`.
  - Actualizar la firma de `_start_unlocked` usando `DEFAULT_BASE_MODEL`, `DEFAULT_BASE_EFFORT` y `reasoning_mode: Optional[str] = None`, asignando `self.current_reasoning_mode = self._resolve_reasoning_mode(model, reasoning_mode)` en reemplazo de `"HIGH" if effort.lower() == "high" else "LOW"`.
  - Actualizar `_restart_unlocked` para propagar `reasoning_mode=self._resolve_reasoning_mode(target_model)` y mantener coherencia de estado tras recuperaciones en caliente.

- [x] **T1.3: Actualizar `switch_reasoning_mode`, `abort_in_flight` y `CancelledError` en `src/backend/antigravity_daemon.py`**
  - En `switch_reasoning_mode(target_mode)`, consultar `REASONING_PROFILES` y ampliar el timeout de `asyncio.wait_for` de `5.0` a `SWITCH_WATCHDOG_TIMEOUT` (`8.0s`), asegurando en el bloque `except (asyncio.TimeoutError, Exception)` la detención limpia (`_stop_unlocked`), registro en `logs/akai.log` y recuperación resiliente a `(DEFAULT_BASE_MODEL, DEFAULT_BASE_EFFORT)` con `--continue` y fallback seguro de atributos en memoria.
  - En `abort_in_flight(target_mode)`, reemplazar los literales `gemini-3.8-flash-*` por `REASONING_PROFILES[target_upper]`.
  - En `send_instruction` (`except asyncio.CancelledError`), reemplazar `gemini-3.8-flash-low` / `"low"` por `DEFAULT_BASE_MODEL` / `DEFAULT_BASE_EFFORT` y `reasoning_mode=BASE_REASONING_MODE`.
  - Verificar mediante búsqueda que existan **0** referencias residuales a `gemini-3.8-flash-low` y `gemini-3.8-flash-high` en `src/backend/antigravity_daemon.py`.

- [x] **T1.4: Actualizar `src/akai_brain/AGENTS.md` (línea 84) y sincronizar fallo de watchdog en `src/backend/core.py`**
  - Actualizar la línea 84 de `src/akai_brain/AGENTS.md` de `gemini-3.8-flash-high` con `--effort high` a `gemini-4-neon-high` con `--effort high` (sin alterar `REASONING_PATTERNS` en `core.py`).
  - En `execute_action()` dentro de `src/backend/core.py`, capturar el booleano retornado por `await daemon.switch_reasoning_mode("HIGH")`: si retorna `False` (expiró el watchdog de `8.0s` y recuperó a `LOW`), sincronizar `current_reasoning_mode = "LOW"`, `is_reasoning_run = False` y `set_deep_focus_ui(False)`.

---

## Fase 2: Bloque B (`HF-016`) — Detección Determinista y Blindaje en `src/backend/fast_path_router.py`

- [x] **T2.1: Definir constantes léxicas, helpers de limpieza de bordes y contratos de aclaración en `fast_path_router.py`**
  - Definir `TRUNCATED_CLARIFY_ACTIONS`, `INVALID_APP_QUERIES` (`{"el", "la", "los", "las", "mi", "un", "una", "unos", "unas", "modo", "por favor", "porfa", "akai", "oye", "oye akai"}`), `CLARIFICATION_CANCEL_PHRASES` y las regex compiladas de las 4 familias truncadas + `DANGLING_LIGHT_PREP_RE`.
  - Implementar `_strip_edge_fillers(clean: str) -> str` (remueve `"oye akai"`, `"akai"`, `"por favor"`, `"porfa"` en extremos) y `_strip_courtesies_only(clean: str) -> str` (remueve cortesías y vocativo inicial conservando `"akai"` cuando forme parte del nombre de escena).

- [x] **T2.2: Proteger `_evaluate_lighting()` contra preposiciones colgantes de luz y sombreado de dispositivos**
  - Desacoplar `_evaluate_lighting_scenes(clean)` y `_evaluate_lighting_power(clean)` para permitir invocación acotada por dominio desde `resolve_clarification()`.
  - Incorporar guarda explícita `DANGLING_LIGHT_PREP_RE` (`\b(?:luz|luces)\s+(?:de|del|de\s+la|de\s+los|de\s+las)\s*$`) sobre `_strip_edge_fillers(clean)` para que `"apaga la luz del"` o `"enciende la luz de"` retornen `None` hacia `clarify_power_off` / `clarify_power_on`, preservando `"apaga la luz"` y `"enciende las luces"` como órdenes colectivas completas.
  - Evaluar dispositivos individuales (`monitor`/`barra`, `cama`/`cabecera` con bordes de palabra `\b`) antes que las órdenes colectivas (`luces`/`luz`/`todo`), añadiendo soporte limpio para locuciones exactas `"apagalas"` / `"enciendelas"` y guarda ante preguntas conversacionales (`explicame`, `por que`, `como se`).

- [x] **T2.3: Blindar `_evaluate_app_launch()` contra falsos positivos en `difflib` (RF-12)**
  - Añadir parámetro `require_verb: bool = False` en `_evaluate_app_launch(self, clean: str, require_verb: bool = False)` para evitar que sustantivos sueltos (`"notas"`, `"codigo"`) disparen apps cuando se evalúan fuera de dominio.
  - Limpiar `app_query` con `_strip_edge_fillers` y bloquear explícitamente cualquier `app_query` vacío o perteneciente a `INVALID_APP_QUERIES` (`el`, `la`, `los`, `las`, `mi`, `modo`, `por favor`, `porfa`, `akai`) antes de consultar `HOMOPHONES_DICT` o `difflib.SequenceMatcher`.
  - Bloquear también el patrón `pon/poner/ponme` + `modo ...` (ej. `"pon el modo fiesta"`) para garantizar escalado limpio a `gemini-4-hydrogen-high`.

- [x] **T2.4: Implementar `_evaluate_truncated_command()` y parámetro `allow_truncated: bool = True` en `evaluate_and_execute()`**
  - Implementar `_evaluate_truncated_command(self, clean: str) -> Optional[FastPathResult]` cubriendo en `< 5 ms` CPU las 4 familias: `clarify_app`, `clarify_scene`, `clarify_power_on`, `clarify_power_off` y `clarify_ambiguous_pon` con sus textos exactos (`voz`, `texto_orbe <= 60`, `modulo_izquierdo=None`, `espera_respuesta=True`).
  - Actualizar `evaluate_and_execute(self, text: str, allow_truncated: bool = True)` para ejecutar `_evaluate_truncated_command(clean)` únicamente al final y solo cuando `allow_truncated` sea `True`.

- [x] **T2.5: Implementar `is_clarification_cancellation()`, `build_cancellation_result()` y `resolve_clarification()`**
  - Implementar `is_clarification_cancellation(reply_text)` y `build_cancellation_result()` devolviendo `"De acuerdo, cancelado."` (`texto_orbe="Cancelado"`, `espera_respuesta=False`, `action="clarification_cancelled"`).
  - Implementar `resolve_clarification(pending_intent, reply_text) -> Tuple[Optional[FastPathResult], Optional[str]]` respetando estrictamente la jerarquía:
    1. Cancelación verbal explícita (`nada`, `cancela`, `cancelar`, `olvidalo`, `no importa`, `dejalo`, `ya no`, `no`, etc.).
    2. Orden autónoma completa (`_evaluate_shutdown`, `_evaluate_quick_queries`, `_evaluate_lighting` con verbo/escena, `_evaluate_app_launch(..., require_verb=True)`) o cambio de tema conversacional (`_is_independent_topic_change`).
    3. Guarda anti-bucle ante otro prefijo truncado repetido o palabra inválida (`clarification_aborted`, `espera_respuesta=False`, 0 `clarify_*`).
    4. Evaluación acotada al dominio de `pending_intent` (`clarify_app`, `clarify_scene`, `clarify_power_on`, `clarify_power_off` incluyendo `"la computadora"`/`"computadora"` $\rightarrow$ `prompt_shutdown` y `"todas"` $\rightarrow$ luces, `clarify_ambiguous_pon` probando escena y luego app) sin cruzar sustantivos como `"notas"` hacia apps cuando el dominio es apagar o escena.
    5. Reconstrucción de frase completa para escalado a `gemini-4-hydrogen-high` cuando el objetivo breve no exista en Fast-Path (ej. `"abre Blender"`, `"pon el modo fiesta"`, `"enciende el ventilador"`, `"pon música lo-fi"`).

---

## Fase 3: Bloque B (`HF-016`) — Máquina de Estados Efímera en `src/backend/core.py` y Resiliencia en `src/backend/audio_engine.py`

- [x] **T3.1: Incorporar `pending_fast_path_intent` y helper `_dispatch_fast_path_result()` en `src/backend/core.py`**
  - Declarar `pending_fast_path_intent: Optional[str] = None` en el estado global de `core.py` e importar `TRUNCATED_CLARIFY_ACTIONS` desde `fast_path_router`.
  - Extraer el helper `_dispatch_fast_path_result(fp_result, user_display_text, current_id, audio)` reutilizado por cancelación local, `clarify_*` y comandos Fast-Path resueltos, asegurando limpieza defensiva de `pending_fast_path_intent` si ocurre excepción o invalidación antes de `playAkaiVoice`.

- [x] **T3.2: Orquestar `on_command_detected()` con prioridad de cancelación, 1 solo reintento y escalado contextual**
  - Priorizar `pending_fast_path_intent` + `fast_path_router.is_clarification_cancellation(texto)` **antes** de `is_standby_command(texto)` para que `"cancela"` / `"cancelar"` responda cálidamente en local sin colapsar el dock.
  - En `is_standby_command(texto)`: limpiar `pending_fast_path_intent = None` y ejecutar la transición estándar a `STANDBY`.
  - Cuando `pending_fast_path_intent` esté activo al llegar a la etapa Fast-Path: capturar `active_pending`, limpiar `pending_fast_path_intent = None` de inmediato (garantía de 1 reintento), invocar `fast_path_router.resolve_clarification(active_pending, texto)`, activar `awaiting_shutdown_confirmation = True` si `action == "prompt_shutdown"`, o propagar `escalated_text` hacia Caso B (`detect_reasoning_intent` + `gemini-4-hydrogen-high`).
  - Cuando `pending_fast_path_intent` sea `None`: invocar `evaluate_and_execute(texto, allow_truncated=True)` y guardar `pending_fast_path_intent = fp_result.action` si pertenece a `TRUNCATED_CLARIFY_ACTIONS`.

- [x] **T3.3: Blindar preservación en `trigger_auto_mic()` / `on_wake_word_detected()` y limpieza en abandono / error STT**
  - Verificar que `on_wake_word_detected()` (invocada por `AudioEngine.trigger_auto_mic()`) **preserve** `pending_fast_path_intent` para recibir la respuesta automática del usuario.
  - Limpiar `pending_fast_path_intent = None` (y `awaiting_shutdown_confirmation = False`) en `on_timeout()`, `request_standby()` (`✕`), `standby_completed()` y `close_all()` (`Escape`).
  - En `src/backend/audio_engine.py` (`_record_and_transcribe`), asegurar que los bloques `except Exception` (p. ej. `sr.RequestError` o fallo de micrófono cuando `not self._abort_listen.is_set()`) invoquen `if self.on_timeout: self.on_timeout()` para limpiar `pending_fast_path_intent` y restaurar el estado del dock sin bloqueos.

---

## Fase 4: Verificación E2E, Estrés y Auditoría Zero-Bloatware (`sdd-reviewer` & `sdd-qa`)

- [x] **T4.1: Verificar ejecución estática y de latencia en frío (< 5 ms CPU, 0 refs obsoletas)**
  - Confirmar en Git Bash mediante Python en `.venv` (usando scripts temporales en `scratch/` purgados al concluir) que `AntigravityDaemon` inicia con `(gemini-4-hydrogen-high, high, LOW)`, conmuta a `(gemini-4-neon-high, high, HIGH)` con watchdog `8.0s` y que `FastPathRouter` clasifica las 4 familias truncadas y `resolve_clarification` en `< 5 ms`.

- [x] **T4.2: Ejecutar íntegramente `testing-checklist.md` en PyWebView en vivo (`CA-01` a `CA-18` y `EC-01` a `EC-08`)**
  - Limpiar instancias previas (`taskkill //F //IM pythonw.exe 2>/dev/null || true`) y arrancar con `./.venv/Scripts/python.exe src/backend/core.py --wake` desde Git Bash.
  - Validar visual, acústica y funcionalmente los **26 casos de prueba** de [specs/019-model-upgrade-and-truncated-fast-path/testing-checklist.md](testing-checklist.md), verificando `< 150 ms` percibidos, ausencia de bucles, `logs/akai.log` limpio y `0` procesos `agy.exe` zombi.

- [x] **T4.3: Auditoría de Rendimiento Zero-Bloatware y Grill-Me de Alineación**
  - Confirmar `0.00%` CPU en reposo (`STANDBY`), `0 MB` VRAM dedicada en RTX 2060 e incremento neto de RAM `< 1.0 MB` sin nuevas dependencias.
  - Realizar el Grill-Me de intención con el desarrollador y esperar su validación en vivo.

---

## Fase 5: Cierre Documental del Roadmap y Memoria (Sin `git commit`)

- [x] **T5.1: Marcar `[x]` en `HF-015` y `HF-016` dentro de `docs/roadmap.md`**
  - Actualizar las líneas de estado de `HF-015` y `HF-016` a `[x]` (Completado — Spec 019) en [docs/roadmap.md](../../docs/roadmap.md) tras la certificación QA y validación del usuario.

- [x] **T5.2: Actualizar `MEMORY.md` y limpiar archivos temporales del repositorio**
  - Registrar el hito de cierre de la **Spec 019** en formato conciso de viñetas dentro de [MEMORY.md](../../MEMORY.md) preservando intacto el historial previo.
  - Eliminar cualquier script o archivo temporal en `scratch/` y verificar `git status` limpio de residuos. *(Prohibido generar `git commit` sin autorización explícita del desarrollador).*
