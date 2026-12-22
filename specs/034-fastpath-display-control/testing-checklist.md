# Planilla de Pruebas QA — Spec 034: Fast-Path de Control de Pantallas, Brillo y Paso de Rutina `display`

**Veredicto QA:** PASS (7/7 ítems verificados al 100%)  
**Métricas clave:** `qa_baseline.py --all --strict-tray --strict-reqs` = PASS (94/94 unit tests OK, 0 leaks estáticos, 0 advertencias nuevas de modularidad); `tests.test_fastpath_display` = 7/7 OK (`0.080s`); Sonda enrutamiento en memoria `< 1.5 ms`; PyWebView Pág. 3 `#settings-module` = `210×212 px`, `#fastpath-domains-row-2` `scrollWidth=184 == clientWidth=184`, `#btn-fp-display` `19×19 px` con persistencia IPC `false -> true`; AzDesktop Monitor 1 reversible `100% -> 95% -> 100%` (`parse=0.463 ms`, `total=147.930 ms`).

## 1. Gate Obligatorio Base (QA Harness)
- [x] **QA-01 — Baseline Completo:** Ejecutar `./.venv/Scripts/python.exe -B tools/qa_baseline.py --all --strict-tray --strict-reqs` y confirmar `VEREDICTO: PASS`, `0` advertencias nuevas en `--check-modularity`, `0` leaks estáticos y `100%` de la suite `unittest` aprobada.

## 2. Suite Determinista de Unidad (`unittest`)
- [x] **QA-02 — Parsing, Escala, Presets y Monitores:** Ejecutar `./.venv/Scripts/python.exe -B -m unittest tests.test_fastpath_display -v` y confirmar `100%` de tests aprobados (`set`, `adjust` default `±20%` y explícito, `get`, `power-off`, palabras en español, presets `mínimo`/`mitad`/`máximo`, selectores `all`/`1..N`/`principal`/`secundario`).
- [x] **QA-03 — Guardas Anti-Colisión y Desambiguación:** Verificar que órdenes de luces (`"baja el brillo de la lámpara"` + alias custom), shutdown (`"apaga la computadora"`), volumen, negaciones, temporizadores y preguntas abiertas devuelven `None` sin colisión.
- [x] **QA-04 — Router, Aclaración y Tolerancia a Fallos:** Verificar que `display=False` omite el router, `clarify_power_off` + `"las pantallas"` resuelve a `display:power-off`, y `partial` / `unsupported` / `error` / ausencia de backend generan `FastPathResult` cortés sin excepciones.
- [x] **QA-05 — Retrocompatibilidad v1 y Rutinas `display`:** Verificar carga de JSON v1 sin clave `"display"`, `toggle_module("display", False/True)`, validación de pasos `set`/`adjust`/`power-off` válidos/inválidos, catálogo y ejecución en `RoutineExecutor`.

## 3. Verificación Viva en Hardware AzDesktop y PyWebView
- [x] **QA-06 — Panel Modular Pág. 3 y Toggle IPC Real en PyWebView:** Lanzar instancia real controlada de Akai (`BypassSandbox: true`, cierre limpio en `try/finally`), confirmar que `#btn-fp-display` renderiza alineado junto a los otros 3 botones de `#fastpath-domains-row-2` dentro de `210×212 px` sin desbordamiento horizontal, conmutar `"display"` a `false` y restaurar a `true` verificando persistencia real en `src/akai_brain/fast_path_config.json`.
- [x] **QA-07 — Enrutamiento Vivo Reversible en AzDesktop & Limpieza:** Probar `FastPathRouter.evaluate_and_execute` en vivo con `"qué brillo tiene el monitor 1"` (`< 150 ms` parsing), ajuste reversible sobre Monitor 1 restaurando su brillo inicial, confirmación de que no existen archivos en `scratch/` ni procesos zombi `python`/`pythonw`.
