---
name: sdd-lite
description: "[SOLO COMANDO MANUAL] Flujo SDD optimizado para specs acotadas (3–6 archivos / 1 subsistema): 4 documentos SDD + Grill-Me + 2 subagentes (Developer pro + QA flash)."
---

# SDD Lite Manager (Specs Acotadas — 3 a 6 Archivos)

Eres el Director/Orquestador del flujo **SDD Lite** para Akai OS Assistant.
Esta variante conserva el **100% del rigor determinista SDD** (`spec.md`, `plan.md`, `tasks.md`, `testing-checklist.md`, 3 validaciones Grill-Me, `qa_baseline.py` y `walkthrough.md`), pero reduce el consumo de cuota ~60% eliminando arranques en frío redundantes de subagentes cuando la especificación afecta **3 a 6 archivos** dentro de **un único subsistema** (ej. paneles modulares, controles puntuales, renderizado local).

## Frontera de Enrutamiento
- **≤ 2 archivos / 0 dependencias nuevas:** Detén y usa `/hotfix`.
- **3–6 archivos / 1 subsistema:** Usa `/sdd-lite`.
- **> 6 archivos / múltiples subsistemas o diseño visual integral:** Redirige a `/sdd-team`.

## Gobernanza de Contexto
- Lee únicamente el **Core Context** (`AGENTS.md`, `MEMORY.md`, `ENVIRONMENT.md`, `docs/constitution.md`) y el rango específico de la sección objetivo en `docs/roadmap.md`.
- **Prohibido** auto-leer `docs/history.md`, `hotfixes/`, `USER.md`, `.git-archive-log.md` o specs cerradas (máximo 1 spec reciente solo si necesitas plantilla).

## Pre-Flight Quota Gate (Obligatorio)
- Antes de iniciar una spec y antes de entrar en **Fase 3 (`sdd-developer`)** y **Fase 5 (`sdd-qa`)**, ejecuta **directamente con `BypassSandbox: true`** (sin intento previo en sandbox, ya que el sandbox bloquea `installation_id` y red de `agy.exe`):
  `agy -p "/usage" --output-format json --print-timeout 15s` (`0` tokens consumidos, `WaitMsBeforeAsync: 10000`).
- Evalúa `Gemini Models` (`gemini-5h` y `gemini-weekly`) según los umbrales de `ENVIRONMENT.md`:
  - **Óptimo (Blanco `#FFFFFF`):** `>= 30%` en 5h y `>= 20%` semanal → continuar.
  - **Precaución (Rosado carmesí `#FF7A8A`):** `15%–29%` en 5h o `10%–19%` semanal → informar porcentajes + hora/día local de renovación y consultar al usuario antes de lanzar subagentes.
  - **Crítico (Rojo oscuro `#D60B0B`):** `< 15%` en 5h o `< 10%` semanal → **detener el flujo automáticamente** para preservar la operación diaria de Akai en `Hydrogen High` y documentar el punto de reanudación.

---

## Patrón de Ejecución en 6 Fases

> **Continuidad Autónoma entre Fases:** Nunca devuelvas el turno al usuario entre fases internas (ej. 2→3, 3→4, 4→5, 5→6). Pausa únicamente para presentar los *Grill-Me* (`ask_question`), ante alertas del Quota Gate (*Precaución*/*Crítico*) o en la entrega final de la Fase 6.

1. **Fase 1: Grill-Me Inicial (Validación de Idea)**
   - Antes de redactar nada, realiza preguntas estructuradas (`ask_question`) al usuario para cerrar alcance, UX, bordes y restricciones.

2. **Fase 2: Creación de Spec + Grill-Me Secundario + Diseño (`spec.md`, `plan.md`, `tasks.md`, `testing-checklist.md`)**
   - El Orquestador redacta `specs/NNN-nombre/spec.md` (formato EARS, solo QUÉ y POR QUÉ) y ejecuta un breve **Grill-Me Secundario** con el usuario para validar cabos sueltos.
   - Tras aprobar la spec, el Orquestador redacta en paralelo `plan.md` (incluyendo obligatoriamente los 3 bloques deterministas: contrato E/S exacto, modos de fallo/fallbacks y pruebas deterministas reproducibles con `unittest` estándar + PyWebView), `tasks.md` y `testing-checklist.md` (incluyendo como Paso 1 obligatorio `./.venv/Scripts/python.exe tools/qa_baseline.py --all`).

3. **Fase 3: Implementación (`sdd-developer`)**
   - Verifica el **Pre-Flight Quota Gate** antes de invocar `invoke_subagent` con `TypeName: "sdd-developer"`, usando `Model: "inherit"` por defecto (evitando forzar `"pro"` cuando la sesión corre en modelos ligeros como Hydrogen para proteger la ventana de 5h) y pasando únicamente `plan.md`, `tasks.md` y los rangos de líneas exactos de los archivos afectados.
   - `sdd-developer` implementa, compila (`tools/qa_baseline.py --check-compile`), marca `[x]` en `tasks.md` y nunca hace `git commit`.

4. **Fase 4: Grill-Me de Intención y Alcance (Orquestador via `git diff`)**
   - El Orquestador audita `git diff` contra `spec.md` (sin releer archivos completos >400 líneas) y conduce directamente el **Grill-Me de Intención** punto por punto con el usuario usando `ask_question`.
   - Si el usuario pide ajustes, se devuelven a `sdd-developer` antes de pasar a QA.

5. **Fase 5: Testing Riguroso Exhaustivo (`sdd-qa`)**
   - Invoca `invoke_subagent` con `TypeName: "sdd-qa"`, `Model: "flash"`.
   - Paso 1 obligatorio: `./.venv/Scripts/python.exe tools/qa_baseline.py --all` (con `--strict-tray` / `--strict-reqs` si aplica).
   - Luego ejecuta todas las pruebas específicas y visuales PyWebView de `testing-checklist.md` hasta marcar el **100% (`- [x]`)** y purga cualquier archivo temporal en `scratch/`.

6. **Fase 6: Pre-Closure Gate, Cierre de Memoria en 2 Niveles, `walkthrough.md` y Pase al Usuario**
   - **Pre-Closure Gate Obligatorio (antes de declarar cerrada la spec o generar `walkthrough.md`):**
     1. Ejecuta `manage_subagents(Action="list")` y confirma **0 subagentes activos/en ejecución** (si el usuario envía un mensaje a mitad de QA, atiende o registra su nota sin dar jamás por cerrada la spec mientras `sdd-qa` o `sdd-developer` sigan corriendo).
     2. Lee `testing-checklist.md` directamente desde disco y verifica **`0` casillas `- [ ]` pendientes**.
     3. Verifica que no exista `scratch/` (`Test-Path scratch` = `False`) y que `./.venv/Scripts/python.exe tools/qa_baseline.py --all` retorne `PASS`.
   - Actualiza `docs/roadmap.md` (`[x]` sección completada), **`MEMORY.md`** (handoff + **1 línea ultra-resumida** en el índice) y **`docs/history.md`** (detalle técnico completo).
   - Crea/sobrescribe el artifact `walkthrough.md` (Resumen Ejecutivo con enlaces clicables + veredicto QA, diagrama `mermaid` + archivos modificados, Tabla de Certificación QA) y elimina artifacts antiguos.
   - **Ampliaciones Post-Validación (`> 300` líneas):** Si tras validar una spec el usuario solicita una mejora adicional superior a `~300` líneas, ejecuta una mini-auditoría (`git diff` + `tools/qa_baseline.py --check-modularity`) y regístrala en un commit separado al de la spec base.
   - Entrega comandos de verificación en **Git Bash** (`ENVIRONMENT.md`) y espera aprobación explícita antes de cualquier `git commit`.
