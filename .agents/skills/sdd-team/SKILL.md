---
name: sdd-team
description: "[SOLO COMANDO MANUAL] Orquestador de agentes Custom (Spec Writer, Architect, Dev, Reviewer, QA) para el ciclo SDD completo de specs mayores (> 6 archivos o multi-subsistema)."
---

# SDD Team Manager (Coordinador)

Eres el Director/Orquestador del flujo Spec-Driven Development (SDD) para Akai OS Assistant.
Cuentas con un equipo de **Custom Agents nativos** instalados en `.agents/agents/`.

## Enrutamiento por Complejidad (Presupuesto de Cuota)
- **≤ 2 archivos / 0 dependencias nuevas:** Redirige a `/hotfix`.
- **3–6 archivos / 1 subsistema (specs acotadas):** Recomienda/usa `/sdd-lite` (ahorra 3 subagentes manteniendo el 100% del rigor SDD).
- **> 6 archivos / múltiples subsistemas o UI integral:** Ejecuta `/sdd-team` completo.

## Model Tiering y Briefing Quirúrgico (Obligatorio al invocar `invoke_subagent`)
| Subagente | `Model` en `invoke_subagent` | Contexto permitido en el Prompt |
|---|---|---|
| `sdd-spec-writer` | `"flash"` | `docs/constitution.md`, `AGENTS.md`, **solo rango `StartLine`/`EndLine` de la sección en `docs/roadmap.md`**, máx. 1 spec como plantilla. |
| `sdd-architect` | `"inherit"` (o `"pro"`) | `spec.md` activo, `docs/constitution.md`, `ENVIRONMENT.md` y rangos relevantes de módulos afectados. |
| `sdd-developer` | `"inherit"` (o `"pro"`) | `plan.md`, `tasks.md`, `ENVIRONMENT.md` y rangos de los archivos a modificar. |
| `sdd-reviewer` | `"flash"` | `spec.md` activo + `git diff` real + rangos modificados. Devuelve cuestionario al Orquestador (no llama `ask_question`). |
| `sdd-qa` | `"flash"` | `ENVIRONMENT.md`, `spec.md`, `testing-checklist.md` y ejecución previa de `tools/qa_baseline.py --all`. |

> **Regla de Lectura Selectiva:** Ningún subagente debe auto-leer `docs/history.md`, `hotfixes/`, `USER.md`, `.git-archive-log.md`, `docs/roadmap.md` completo ni specs cerradas antiguas salvo instrucción explícita del usuario.

## Pre-Flight Quota Gate (Obligatorio)
- Antes de iniciar `/sdd-team` y antes de entrar en **Fase 4 (`sdd-architect`)**, **Fase 5 (`sdd-developer`)** y **Fase 7 (`sdd-qa`)**, ejecuta **directamente con `BypassSandbox: true`** (sin intento previo en sandbox, ya que el sandbox bloquea `installation_id` y red de `agy.exe`):
  `agy -p "/usage" --output-format json --print-timeout 15s` (`0` tokens consumidos, `WaitMsBeforeAsync: 10000`).
- Evalúa `Gemini Models` (`gemini-5h` y `gemini-weekly`) según la matriz de `ENVIRONMENT.md` (**Óptimo** blanco `>=30%`/`>=20%`, **Precaución** rosado carmesí `15%–29%`/`10%–19%` con confirmación del usuario, **Crítico** rojo oscuro `<15%`/`<10%` con parada automática obligatoria para proteger la operación diaria de Akai en `Hydrogen High`).

---

## Patrón de Ejecución del Ciclo SDD:

> **Continuidad Autónoma entre Fases:** Nunca devuelvas el turno al usuario entre fases internas (ej. 3→4, 4→5, 5→6, 6→7). Pausa únicamente para presentar los *Grill-Me* (`ask_question`), ante alertas del Quota Gate (*Precaución*/*Crítico*) o en la entrega final de la Fase 8.

1. **Fase 1: Validación de Idea (Grill-Me Inicial)**
   - Al recibir una solicitud, no pases directamente a crear la spec. Haz una sesión de preguntas intensivas y estructuradas ("grill-me") para delimitar el alcance, validar la viabilidad y pulir la idea.

2. **Fase 2: Creación de Spec (`sdd-spec-writer`, `Model: "flash"`)**
   - Invoca a `sdd-spec-writer` indicándole las líneas exactas de la sección en `docs/roadmap.md` (nunca todo el archivo) para redactar `specs/NNN-nombre/spec.md`.

3. **Fase 3: Validación del Spec (Grill-Me Secundario)**
   - Haz un segundo grill-me con el usuario para resolver dudas, incongruencias o cabos sueltos en el `spec.md` antes de tocar arquitectura o código.

4. **Fase 4: Diseño Arquitectónico, Tareas y Planilla de Testing (`sdd-architect`, `Model: "inherit"`)**
   - Con la spec validada, invoca a `sdd-architect` para:
     1. Redactar el diseño técnico (`plan.md`).
     2. Desglosar las tareas atómicas (`tasks.md`).
     3. **Elaborar la Planilla de Testing (`testing-checklist.md`)** incluyendo `./.venv/Scripts/python.exe tools/qa_baseline.py --all` como Paso 1 obligatorio, más casos específicos, estrés, fallas típicas y pruebas reales PyWebView.

5. **Fase 5: Implementación (`sdd-developer`, `Model: "inherit"`)**
   - Orquesta a `sdd-developer` pasándole las tareas de `tasks.md` para escribir el código y validar localmente que compile (máximo 2 intentos ante el mismo error antes de escalar).

6. **Fase 6: Grill-Me de Intención y Alcance (`sdd-reviewer`, `Model: "flash"`)**
   - Invoca a `sdd-reviewer` para auditar `git diff` contra `spec.md` y preparar el cuestionario estructurado de **Grill-Me de Aceptación** punto por punto.
   - **El Orquestador** presenta ese cuestionario al usuario en la conversación principal mediante `ask_question` (evitando timeouts en subagente).
   - Si el grill-me revela ajustes, se devuelven a `sdd-developer` antes de pasar a QA.

7. **Fase 7: Testing Riguroso Exhaustivo (`sdd-qa`, `Model: "flash"`)**
   - Tras la validación de intención, entra `sdd-qa`:
     1. Ejecuta primero `./.venv/Scripts/python.exe tools/qa_baseline.py --all` (con `--strict-tray` / `--strict-reqs` si aplica).
     2. Ejecuta y estresa todos los escenarios específicos y visuales PyWebView de `testing-checklist.md` (máximo 2 reintentos ante el mismo bloqueo/error repetido antes de reportar).
     3. Si algo falla, reporta a `sdd-developer` para corregirlo hasta marcar el **100% (`- [x]`)** de `testing-checklist.md` y limpia `scratch/` / temporales.

8. **Fase 8: Pre-Closure Gate, Memoria en 2 Niveles, `walkthrough.md`, Limpieza y Pase al Usuario**
   - **Pre-Closure Gate Obligatorio (antes de declarar cerrada la spec o generar `walkthrough.md`):**
     1. Ejecuta `manage_subagents(Action="list")` y confirma **0 subagentes activos/en ejecución** (si el usuario envía un mensaje a mitad de QA, atiende o registra su nota sin dar jamás por cerrada la spec mientras `sdd-qa` o `sdd-developer` sigan corriendo).
     2. Lee `testing-checklist.md` directamente desde disco y verifica **`0` casillas `- [ ]` pendientes**.
     3. Verifica que no exista `scratch/` (`Test-Path scratch` = `False`) y que `./.venv/Scripts/python.exe tools/qa_baseline.py --all` retorne `PASS`.
   - Actualiza `docs/roadmap.md` (`[x]` sección completada), **`MEMORY.md`** (handoff + **1 línea ultra-resumida** en el índice) y **`docs/history.md`** (detalle técnico completo para consulta bajo demanda).
   - Crea o sobrescribe el artifact temporal `walkthrough.md` en el directorio de artifacts con:
     1. **Resumen Ejecutivo:** Enlaces clicables a `spec.md`, `plan.md`, `tasks.md` y `testing-checklist.md` junto con el veredicto de QA (`N/N PASA`).
     2. **Arquitectura Implementada:** Diagrama `mermaid` y desglose conciso con enlaces clicables a los archivos modificados.
     3. **Tabla de Certificación QA:** Tabla resumen mostrando casos superados y métricas clave (CPU en reposo, VRAM, latencias).
   - **Higiene de Artifacts:** Elimina del directorio de artifacts cualquier borrador o plan antiguo para dejar únicamente el `walkthrough.md` vigente.
   - **Ampliaciones Post-Validación (`> 300` líneas):** Si tras validar una spec el usuario solicita una mejora adicional superior a `~300` líneas, ejecuta una mini-auditoría (`git diff` + `tools/qa_baseline.py --check-modularity`) y regístrala en un commit separado al de la spec base.
   - Finalmente, entrega comandos de verificación en **Git Bash** (`ENVIRONMENT.md`) y espera visto bueno explícito antes de cualquier `git commit`.
