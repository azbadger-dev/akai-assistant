# Testing Checklist — Spec 031 (`unittest` Baseline Suite)

> **Veredicto QA:** `PASS (6/6 — 100%)` | **Suite `unittest`:** `48 tests OK` (`failures=0`, `errors=0`, `skipped=0`, `suite_ms=257.93–266.59 ms`, `slow_warning=null`) | **Residuos:** `0` (`__pycache__=0`, `zombies=0`).

- [x] **1. Baseline QA Integral (`--all` + preservación de archivos protegidos)**
  - Comando: `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs`
  - Criterio: `VEREDICTO: PASS`, incluyendo el nuevo check `[PASS] unit` con todas las suites (`test_markdown_parser.py`, `test_fast_path_router.py`, `test_bootstrap.py`, `test_quota_monitor.py`, `test_intent_and_tts.py`), `MEMORY.md <= 10 KB`, `AGENTS.md <= 20 KB`, `0` fugas estáticas, `0` errores de compilación y `0` cambios en `tray_manager.py` / `requirements.txt`.

- [x] **2. Ejecución Directa e Independiente de `--check-unit` (Texto y JSON) + Presupuesto de Tiempo**
  - Comando: `./.venv/Scripts/python.exe tools/qa_baseline.py --check-unit` y `--check-unit --json`.
  - Criterio: `passed: true`, `tests_run >= 40` (cubriendo los 5 módulos objetivo), `failures: 0`, `errors: 0`, latencia típica `< 1000 ms`.

- [x] **3. Verificación Negativa del Runner (Fail-Closed si Falla un Test o hay 0 Tests)**
  - Criterio: Simular de forma aislada/temporal (sin ensuciar definitivamente el repo) o probar unitariamente la lógica de `check_unit` ante `returncode != 0`, `tests_run == 0` y `TimeoutExpired`, verificando que retorna `passed: False` y código de salida `1`.

- [x] **4. Cero Residuos `__pycache__` y Git Limpio de Temporales**
  - Criterio: Tras ejecutar `tools/qa_baseline.py --all`, confirmar que no se generaron carpetas `__pycache__` nuevas en `tests/` ni `src/`, ni quedó ninguna carpeta `scratch/` ni archivos `.corrupt.bak` en el repositorio.

- [x] **5. Import Puro de `intent_filters` vs. Compatibilidad de `core.py`**
  - Criterio: Confirmar que `from intent_filters import is_standby_command` se ejecuta en `< 50 ms` sin tocar `SingleInstanceManager` ni PyWebView, y que `core.py` importa/re-exporta `is_standby_command` y compila limpio.

- [x] **6. Smoke E2E Real en Akai (`--startup` / PyWebView)**
  - Criterio: Lanzar Akai real (`pythonw` / `python src/backend/core.py` o probe controlado con `--startup`/`--wake`) y verificar en `logs/akai.log` que inicia en `STANDBY`, responde/despierta sin `ImportError`/`NameError` respecto a `is_standby_command` y termina limpiamente sin procesos zombi residuales.
