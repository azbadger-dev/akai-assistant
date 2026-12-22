# Plan Arquitectónico Determinista — Spec 031 (`unittest` Baseline Suite)

## 1. Arquitectura de Cambios y Mapa de Archivos (6 archivos)

| Archivo | Acción | Responsabilidad |
| :--- | :--- | :--- |
| `src/backend/intent_filters.py` | Crear | Módulo puro de filtrado verbal (`is_standby_command(texto: str) -> bool`), cero dependencias externas y cero efectos secundarios al importar. |
| `src/backend/core.py` | Modificar mínimo | Importar/re-exportar `is_standby_command` desde `intent_filters` y retirar la definición duplicada en `L2981–L3048`. |
| `tools/qa_baseline.py` | Modificar | Agregar `check_unit()`, flag `--check-unit`, integración automática en `--all` con ejecución `-B` sin `__pycache__` y salida homogénea texto/JSON. |
| `tests/test_fast_path_router.py` | Crear | Suite `unittest` offline para `src/backend/fast_path_router.py`. |
| `tests/test_bootstrap.py` | Crear | Suite `unittest` aislada en `TemporaryDirectory` para `src/backend/bootstrap.py`. |
| `tests/test_quota_monitor.py` | Crear | Suite `unittest` determinista para `src/backend/quota_monitor.py`. |
| `tests/test_intent_and_tts.py` | Crear | Suite `unittest` para `is_standby_command()` y `detect_speech_language()`. |

> Nota de trazabilidad: `tests/test_markdown_parser.py` (17 tests, Spec 030 / HF-024) ya existe en `tests/` y queda automáticamente descubierto por `--check-unit` sin modificaciones. `src/backend/tray_manager.py` y `requirements.txt` permanecen **intactos**.

---

## 2. Bloques Deterministas Obligatorios (`AGENTS.md` §2)

### Bloque 1 — Contrato Exacto de Entrada/Salida de Datos

1. **`src/backend/intent_filters.py`**
   - Firma pública: `def is_standby_command(texto: str) -> bool`
   - Entrada: cadena `texto` (puede venir vacía o `None` en runtime; si falsy -> `False`).
   - Salida: `bool` (`True` si limpia cortesías/negaciones de HF-010, conserva <= 7 palabras brutas / <= 5 palabras núcleo y coincide exactamente o con prefijo/sufijo `akai` con `EXACT_STANDBY_PHRASES`; `False` en caso contrario).
   - Re-export en `src/backend/core.py`: `from intent_filters import is_standby_command` (junto al bloque de imports de backend en `L60–L85`).

2. **`tools/qa_baseline.py` — `check_unit(timeout_s: float = 15.0) -> Dict[str, Any]`**
   - Entrada CLI: `--check-unit` (ejecutable de forma aislada o automáticamente cuando `args.all` está activo o no se especifica ningún `--check-*`).
   - Ejecución interna: subproceso `sys.executable` con `-B` ejecutando descubrimiento estándar `unittest.TestLoader().discover(start_dir="tests", pattern="test_*.py")` (vía módulo/inline runner corto usando `TextTestRunner` / salida estructurada legible por el padre) con `env["PYTHONDONTWRITEBYTECODE"] = "1"` y `creationflags=CREATE_NO_WINDOW`.
   - Salida `Dict[str, Any]` de `check_unit()` (homogénea con el resto de checks en `qa_baseline.py`):
     ```python
     {
         "name": "unit",
         "passed": bool,           # True solo si returncode == 0 and tests_run > 0 and not timed_out
         "elapsed_ms": float,
         "tests_run": int,
         "failures": int,
         "errors": int,
         "skipped": int,
         "slow_warning": Optional[str],  # Aviso no bloqueante si elapsed_ms > 1000.0 y passed == True
         "issues": List[str],            # Detalle de tests fallidos / 0 tests / timeout / stderr
     }
     ```
   - Salida CLI en modo texto:
     - `[PASS] unit       (XXX.XX ms) — NN tests OK` (si `slow_warning`, línea `       - WARN: ...`).
     - `[FAIL] unit       (XXX.XX ms)` seguido de líneas `       - <issue>`.
   - Salida `--json`: incluida dentro de `payload["checks"]` y contemplada en `payload["passed"]`.

3. **Suites `tests/test_*.py`**
   - Cada archivo resuelve `src/backend` en `sys.path` relativo a `_REPO_ROOT` (igual que `tests/test_markdown_parser.py`).
   - Cero dependencias externas; solo `unittest`, `unittest.mock`, `tempfile`, `json`, `os`, `sys`, `datetime`.

### Bloque 2 — Modos de Fallo y Fallbacks Cubiertos

1. **Carpeta `tests/` inexistente o `0` pruebas descubiertas (`tests_run == 0`):**
   - `check_unit()` nunca reporta falso positivo: devuelve `passed=False`, agrega `"No se descubrieron pruebas unitarias en tests/test_*.py"` en `issues` y `main()` retorna `1`.
2. **Error de importación o fallo/excepción en cualquier `TestCase`:**
   - Capturado desde la salida estructurada / stderr del runner; `passed=False`, registra en `issues` el resumen del traceback/fallo y `main()` retorna `1`.
3. **Cuelgue / Timeout del subproceso de pruebas (`> 15.0s`):**
   - `subprocess.run(..., timeout=15.0)` captura `subprocess.TimeoutExpired`, aborta limpiamente sin colgar el harness, `passed=False`, `issues=["Timeout (> 15.0s) ejecutando unittest discover"]`.
4. **Latencia puntual > `1000 ms` por carga del SO o antivirus:**
   - No rompe el build ni falla la puerta QA (`passed=True`); rellena `slow_warning` para visibilidad en consola/JSON sin falsos negativos.
5. **Residuos `__pycache__` en `tests/` o `src/backend/`:**
   - Ejecución con `sys.executable -B` y `PYTHONDONTWRITEBYTECODE=1` impide escribir `.pyc`/`__pycache__` durante `--check-unit` (y `check_compile` ya usa `tempfile.TemporaryDirectory`).
6. **Aislamiento de entorno vivo en tests:**
   - `test_bootstrap.py` copia únicamente los JSON mínimos necesarios de `blueprints/` (o construye árbol temporal válido bajo `tempfile.TemporaryDirectory`) y pasa `repo_root=tmp_dir` en cada llamada (`run_bootstrap`, `load_config`, `update_config_atomic`, `mark_onboarding_completed`). Nunca lee ni escribe la raíz del proyecto.
   - `test_fast_path_router.py` parchea I/O externa (`send_raw_magic_home_packet`, `StartMenuAppIndexer.launch_app`, `fetch_local_weather`, `psutil`) con `unittest.mock.patch` cuando prueba métodos de ejecución y usa archivos temporales para `DeviceManager`/`SceneManager` si aplica.
   - `test_quota_monitor.py` inyecta `now_local` explícito (timezone-aware UTC-5 / fijo) para evitar flakiness por reloj o medianoche, y nunca invoca `agy.exe`.

### Bloque 3 — Pruebas Deterministas Reproducibles

1. **Suite unitaria directa sin residuos:**
   - `.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py" -v`
2. **Check unitario aislado del harness (texto y JSON):**
   - `.\.venv\Scripts\python.exe tools/qa_baseline.py --check-unit`
   - `.\.venv\Scripts\python.exe tools/qa_baseline.py --check-unit --json`
3. **Harness integral oficial (`--all --strict-tray --strict-reqs`):**
   - `.\.venv\Scripts\python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs`
4. **Prueba de integridad de `is_standby_command` en `intent_filters.py` y `core.py`:**
   - Importar `intent_filters.is_standby_command` desde un proceso Python independiente sin provocar salida/bloqueo de Mutex.
   - Verificar que `src/backend/core.py` compila y su re-export existe (`ast`/inspección), y validar arranque real E2E en ventana PyWebView de Akai para confirmar cero regresiones de arranque/Standby.
