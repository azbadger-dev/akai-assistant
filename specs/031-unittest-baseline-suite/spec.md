# Spec 031 — Suite Base de Pruebas Unitarias Estándar (`unittest`) Integrada en `qa_baseline.py`

Estado: validada en Grill-Me Secundario (lista para Implementación Fase 3)

## 1. Resumen Ejecutivo, Motivación y Contexto
Tras consolidar el enrutador local **Fast-Path (Spec 018–019)**, el sistema de **auto-bootstrap por blueprints (Spec 020)**, el monitor de **cuota oficial `/usage` (Spec 023)**, las guardas verbales/lingüísticas (**HF-006 / HF-013**) y el **parser Markdown/GFM (Spec 030 / HF-024)**, el núcleo de lógica pura de **Akai OS Assistant** creció en complejidad y está próximo a recibir la etapa prioritaria de **portabilidad y saneamiento multi-usuario (Secciones 12–14)**.

Actualmente, `tools/qa_baseline.py --all` valida compilación, privacidad estática, higiene Git, gobernanza y recursos, pero no ejecuta de forma automática una suite unitaria de regresión sobre los módulos puros del backend, y `tests/` solo cubre `markdown_parser.py` (`tests/test_markdown_parser.py`). Además, `is_standby_command()` reside directamente dentro de `src/backend/core.py`, cuyo import ejecuta el candado Win32 `SingleInstanceManager` y carga PyWebView, impidiendo probarla de forma aislada si Akai ya está abierto.

El objetivo de la **Spec 031** es materializar la **Sección 11 del Roadmap** creando una suite unitaria base de **cero dependencias externas** (librería estándar `unittest` únicamente, respetando *Zero-Bloatware* en `docs/constitution.md` §3.5 y `AGENTS.md` §7) e integrándola automáticamente dentro de `tools/qa_baseline.py --all` como escudo anti-regresión antes de iniciar las specs de portabilidad.

---

## 2. Alcance, Exclusiones y Elementos Preservados

### 2.1. En Alcance (Spec 031)
- **Desacoplamiento Puro de `is_standby_command()` (`src/backend/intent_filters.py` + `src/backend/core.py`):**
  - Extraer la lógica pura de `is_standby_command()` fuera de `src/backend/core.py` hacia el módulo puro `src/backend/intent_filters.py` sin efectos secundarios de arranque (ni Win32 Mutex, ni PyWebView, ni logs), re-exportándola en `src/backend/core.py` para conservar 100% de compatibilidad con cualquier llamador existente.
- **Cobertura Unitaria Estándar (`tests/test_*.py`, `0` dependencias nuevas):**
  - Preservar `tests/test_markdown_parser.py` existente y añadir 4 suites nuevas con `unittest`:
    1. `tests/test_fast_path_router.py`: Lógica determinista de `src/backend/fast_path_router.py` (normalización, limpieza de cortesías/discurso, `number_to_spanish_words`, construcción de paquetes Magic Home, detección de horarios/ubicaciones foráneas, rutas de hora/fecha/aclaraciones truncadas y cancelación), sin red ni sockets reales ni lanzamiento de aplicaciones.
    2. `tests/test_bootstrap.py`: Auto-bootstrap por `blueprints/`, migración no destructiva, recuperación `.corrupt.bak` y escritura atómica (`load_config`, `update_config_atomic`, `mark_onboarding_completed`) en `src/backend/bootstrap.py`, operando exclusivamente sobre `tempfile.TemporaryDirectory`.
    3. `tests/test_quota_monitor.py`: Detección `429`/`RESOURCE_EXHAUSTED`, severidades por ventana (`gemini-5h` y `gemini-weekly`), formato horario en español, parseo `Resets in ...`, parseo de JSON `/usage`, gestión de cooldown y payload de fallo en `src/backend/quota_monitor.py`, sin invocar `agy.exe`.
    4. `tests/test_intent_and_tts.py`: Filtro `is_standby_command()` en `src/backend/intent_filters.py` (frases válidas, cortesías `HF-010`, falsos positivos > 7 palabras y prefijos/sufijos `akai`) y detector `detect_speech_language()` en `src/backend/instant_ack.py` (`es-ES` por defecto, Spanglish técnico, diacríticos e inglés predominante).
- **Integración en `tools/qa_baseline.py` (`--check-unit` y `--all`):**
  - Incorporar la bandera `--check-unit` y ejecutarla por defecto dentro de `--all` usando `unittest discover -s tests -p "test_*.py"` en un subproceso Python aislado sin bytecode (`-B` / `PYTHONDONTWRITEBYTECODE=1`) para no dejar residuos `__pycache__`.
  - Reportar métricas claras en texto y en `--json` (tests ejecutados, fallos/errores, duración y detalles de error si falla).

### 2.2. Fuera de Alcance
- Uso de `pytest`, `coverage`, librerías de mocking externas o cualquier adición a `requirements.txt`.
- Pruebas unitarias de integración viva contra hardware (micrófono real, GPU, Magic Home TCP 5577), APIs de red (Groq, Open-Meteo, Edge-TTS, Google STT) o ventanas GUI PyWebView dentro de `tests/test_*.py` (la verificación visual PyWebView permanece en `testing-checklist.md` de cada spec).
- Refactorización mayor o extracción de datos personales de `fast_path_router.py` (reservado para Sección 12).

### 2.3. Intacto y Preservado (No Regresión)
- `src/backend/tray_manager.py` y `requirements.txt` intactos (`0` líneas cambiadas).
- Comportamiento funcional de `core.py`, `fast_path_router.py`, `bootstrap.py`, `quota_monitor.py`, `instant_ack.py` y `markdown_parser.py` 100% preservado en producción.
- Todos los flags y contratos JSON/texto existentes de `tools/qa_baseline.py` (`--check-compile`, `--check-static`, `--check-git`, `--check-governance`, `--check-resources`, `--strict-tray`, `--strict-reqs`, `--strict-zombies`, `--json`).

---

## 3. Requisitos Funcionales (Formato EARS)

1. **REQ-01 (Desacoplamiento Sin Efectos Secundarios de `is_standby_command`):**
   - `WHEN` un script de prueba importe `is_standby_command` desde `src/backend/intent_filters.py`, `THE SYSTEM SHALL` permitir dicha importación sin adquirir el Mutex Win32 de `SingleInstanceManager`, sin inicializar PyWebView y sin terminar el proceso con `sys.exit(0)` aunque exista otra instancia activa de Akai.
   - `WHILE` `src/backend/core.py` mantenga su interfaz pública, `THE SYSTEM SHALL` re-exportar `is_standby_command` desde `intent_filters` con comportamiento idéntico al previo a la extracción.

2. **REQ-02 (Suite `FastPathRouter` Determinista Offline):**
   - `WHEN` se ejecute `tests/test_fast_path_router.py`, `THE SYSTEM SHALL` verificar la normalización léxica, limpieza de cortesías/prefijos discursivos, conversión `number_to_spanish_words`, construcción de tramas binarias RGB/Blanco Cálido para Magic Home, heurísticas de exclusión (`is_scheduling_query`, `has_foreign_location_or_target`) y resolución/aclaración de comandos en `FastPathRouter` sin realizar llamadas HTTP reales, sin abrir sockets de red ni lanzar ejecutables externos.

3. **REQ-03 (Suite `Bootstrap` Aislada en Directorio Temporal):**
   - `WHEN` se ejecute `tests/test_bootstrap.py`, `THE SYSTEM SHALL` crear un workspace aislado con `tempfile.TemporaryDirectory` y verificar la detección de primer inicio (`is_first_run`), materialización de blueprints mínimos, preservación no destructiva de claves modificadas por el usuario durante migraciones, recuperación automática `.corrupt.bak` ante JSON corruptos y atomicidad de `update_config_atomic` / `mark_onboarding_completed`, sin leer ni modificar archivos vivos de la raíz del repositorio.

4. **REQ-04 (Suite `QuotaMonitor` Determinista):**
   - `WHEN` se ejecute `tests/test_quota_monitor.py`, `THE SYSTEM SHALL` verificar la detección de textos `429`/`RESOURCE_EXHAUSTED`/`Resets in ...`, los umbrales de severidad oficiales (`optimal`/`warning`/`critical` para `gemini-5h` y `gemini-weekly`), la conversión `format_reset_datetime_es` con reloj simulado inyectado (`now_local`), el parser `parse_resets_in_duration`, `_parse_usage_json`, el ciclo `activate_cooldown`/`get_active_cooldown`/`clear_cooldown_if_recovered` y la estructura de `build_quota_exhausted_payload`, sin invocar subprocesos de `agy.exe`.

5. **REQ-05 (Suite de Intención Verbal y Detección de Idioma TTS):**
   - `WHEN` se ejecute `tests/test_intent_and_tts.py`, `THE SYSTEM SHALL` verificar casos positivos, muletillas (`HF-010`), combinaciones `akai` y rechazo de falsos positivos (> 7 palabras o frases casuales con *"salir"*, *"cerrar"*, *"dormir"*) en `is_standby_command()`, así como la regla *Español Primero*, tolerancia a Spanglish técnico y conmutación a `en-US` en `detect_speech_language()`.

6. **REQ-06 (Integración Automática en `tools/qa_baseline.py`):**
   - `WHEN` el usuario o un agente ejecute `tools/qa_baseline.py --all` o `tools/qa_baseline.py --check-unit`, `THE SYSTEM SHALL` descubrir y ejecutar todas las suites `tests/test_*.py` mediante `unittest` en un subproceso Python aislado con escritura de bytecode deshabilitada (`-B` / `PYTHONDONTWRITEBYTECODE=1`).
   - `IF` alguna prueba unitaria falla, arroja error o no se descubre ninguna prueba (`tests_run == 0`), `THE SYSTEM SHALL` reportar el check `unit` como `FAIL`, incluir el detalle en consola/JSON y finalizar con código de salida `1`.
   - `IF` el subproceso unitario supera el umbral defensivo de tiempo o produce error de ejecución, `THE SYSTEM SHALL` abortar limpiamente el subproceso sin colgar el harness y devolver `FAIL`.

7. **REQ-07 (Cero Residuos y Presupuesto de Latencia):**
   - `WHEN` `tools/qa_baseline.py --all` finalice su ejecución tras un pase completo, `THE SYSTEM SHALL` operar con un timeout defensivo de `15s` para la ejecución unitaria (emitiendo únicamente una advertencia informativa no bloqueante si supera `1000 ms` por carga puntual del SO) y mantener el árbol de trabajo libre de carpetas `__pycache__` generadas por las pruebas o archivos temporales residuales.
