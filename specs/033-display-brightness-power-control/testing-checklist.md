# Testing Checklist — Spec 033: Control Nativo de Brillo y Apagado de Pantallas

- **Veredicto QA:** **PASS (100% — 7/7 ítems verificados)** · Baseline `VEREDICTO: PASS` (`compile`, `unit` 86/86 OK, `static`, `git`, `governance`, `modularity` 0 warns nuevos, `resources`), `tests.test_display_control` 11/11 OK, hardware real AzDesktop 3 monitores (`B0=81` → `76` → `81` restaurado, `power-off --dry-run` `executed: false`, `--monitor 99` error limpio, `--monitor all --delta 0` `status: "partial"`).
- **Objetivo QA:** Verificar al 100% (`- [x]`) el comportamiento unitario, contractual, modular y real en hardware multi-monitor de AzDesktop.
- **Restricción:** No usar mocks ciegos en las pruebas de hardware reales; para apagar pantalla (`power-off`) validar mediante `--dry-run` (sin apagar el monitor durante la sesión automatizada) y verificar la llamada síncrona 64-bit `SendMessageTimeoutW` + fallback `PostMessageW` en la suite unitaria.

## Paso 1 Obligatorio — Harness QA Baseline
- [x] **QA-01:** Ejecutar `./.venv/Scripts/python.exe -B tools/qa_baseline.py --all --strict-tray --strict-reqs` confirmando **`VEREDICTO: PASS`** (nota: omitir `--strict-zombies` solo si el usuario tiene su sesión viva de Akai abierta) y confirmar **`0` nuevas advertencias** en `modularity` para `display_control.py` y `test_display_control.py`.

## Paso 2 — Verificación Unitaria Determinista (`tests/test_display_control.py`)
- [x] **QA-02:** Confirmar ejecución de la suite `tests.test_display_control` con todos los casos en verde (`clamp`, escalado `0..100` y `0..255`, orden primario=1 + `(left, top)`, `all`/`primary`/`1..N`/error índice inválido, éxito parcial multi-monitor, fallback WMI, `unsupported`, `power-off --dry-run`, `power-off` síncrono + 64-bit `SendMessageTimeoutW` / fallback `PostMessageW`, y `main()` JSON).

## Paso 3 — Pruebas Reales en Hardware AzDesktop (`BypassSandbox: true`)
- [x] **QA-03 (`--action get`):** Ejecutar `display_control.py --action get` en hardware real y verificar JSON válido con los 3 monitores detectados, `Monitor 1` (`primary: true`, `G27q-20`) con `supported: true` y lectura real de brillo.
- [x] **QA-04 (`--action set` / `--action adjust` + Restauración Exacta):** Guardar brillo inicial `B0` del Monitor 1 (`G27q-20`), ejecutar `--action adjust --monitor 1 --delta -5`, verificar con `--action get --monitor 1` que el brillo bajó a `B0 - 5`, y restaurar inmediatamente con `--action set --monitor 1 --value B0` verificando retorno exacto a `B0`.
- [x] **QA-05 (`--action set --monitor all` manejo parcial / validación `--dry-run`):** Ejecutar `--action power-off --dry-run --delay 0.5` verificando `status: "ok"`, `dry_run: true`, `executed: false`; y ejecutar `--action set --monitor 99 --value 50` verificando salida limpia `status: "error"` (exit sin traceback crudo).

## Paso 4 — Auditoría de Integración Skill, Cerebro e Higiene
- [x] **QA-06:** Verificar que `src/akai_brain/.agents/skills/akai-os-control/SKILL.md` documenta todos los flags y el contrato JSON de 4 campos de Akai (`voz`, `texto_orbe`, `modulo_izquierdo`, `espera_respuesta`), y que `src/akai_brain/AGENTS.md` menciona brillo y apagado de pantallas en `akai-os-control`.
- [x] **QA-07:** Confirmar que `src/backend/core.py`, `src/backend/tray_manager.py` y `requirements.txt` no fueron modificados, y que no quedan archivos temporales ni carpeta `scratch/` al finalizar QA.
