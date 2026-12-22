---
name: next-steps
description: >-
  Consulta el roadmap oficial de A.K.A.I. (`docs/roadmap.md`) y `MEMORY.md` para listar los próximos pasos pendientes en orden ascendente de complejidad/impacto, clasificar cada uno en `/hotfix`, `/sdd-lite` o `/sdd-team` y recomendar con cuál continuar. Usar cuando el usuario ejecute `/next-steps` o pregunte de forma natural qué sigue, cuáles son las próximas specs/tareas o cuál es el siguiente paso del proyecto.
---

# Next Steps (Consulta Estandarizada del Roadmap)

## Propósito
Leer el backlog pendiente de A.K.A.I. con mínimo consumo de tokens y entregar una recomendación accionable, ordenada y uniforme sobre los próximos pasos a seguir, sin modificar ningún archivo ni iniciar flujos de implementación sin confirmación.

---

## Procedimiento Obligatorio (Lectura Quirúrgica)

1. **Confirmar estado base (`MEMORY.md`):**
   - Leer `MEMORY.md` (Core Context) para identificar el último hito / Spec / Hotfix cerrado y la prioridad de continuidad vigente.

2. **Escanear encabezados del roadmap (sin leer el archivo completo):**
   - Ejecutar una búsqueda de encabezados en `docs/roadmap.md` (`Select-String -Path 'docs/roadmap.md' -Pattern '^#{2,4}\s'`) para localizar todas las secciones y subsecciones pendientes:
     - Todo ítem marcado explícitamente con `[ ]`.
     - Cualquier ítem en la **Sección 1 (Hotfix Backlog)** que no tenga `[x]`.
     - Cualquier sección principal o subsección pendiente que carezca de `[x]` (por ejemplo, evoluciones mayores a largo plazo como secciones sin checkbox y subtítulos sin cerrar).
   - Descartar automáticamente cualquier bloque ya marcado `[x]`.

3. **Lectura selectiva por rangos:**
   - Usar `read_file` con `StartLine`/`EndLine` **únicamente** sobre los rangos de líneas de las secciones pendientes encontradas (nunca leer secciones `[x]` ni el archivo completo).

4. **Ordenar en complejidad/impacto ascendente (`AGENTS.md` §2):**
   - **Primero:** hotfixes quirúrgicos pendientes (Sección 1, si existen).
   - **Segundo:** siguientes secciones inmediatas y prioritarias del roadmap en orden creciente de complejidad/alcance.
   - **Tercero:** integraciones de alcance medio.
   - **Al final:** evoluciones arquitectónicas de alto impacto o ideas exploratorias a muy largo plazo (ej. Full-Duplex, AKAI Swarm, post-v1.0).

5. **Clasificar el nivel SDD de cada paso (`AGENTS.md` §2):**
   - **`/hotfix` (Nivel 1):** ≤ 2 archivos afectados, 0 dependencias nuevas, bugfix post-spec o micro-ajuste puntual (0 subagentes).
   - **`/sdd-lite` (Nivel 2):** 3–6 archivos, 1 único subsistema (4 documentos SDD + Grill-Me + QA 100%, 2 subagentes: Developer + QA).
   - **`/sdd-team` (Nivel 3):** > 6 archivos, múltiples subsistemas, nueva arquitectura/adaptadores o rediseño visual/UX integral (ciclo completo de 5 subagentes).

6. **Generar la respuesta estructurada:**
   Responder en español de forma clara y directa usando siempre estas 3 secciones:

   - **1. Estado actual:** 1–2 líneas con el último hito completado (`MEMORY.md`) y el siguiente identificador correlativo estimado (`Spec NNN` / `HF-NNN`).
   - **2. Próximos pasos pendientes (de menor a mayor complejidad/impacto):** Tabla Markdown con columnas `Orden / Sección`, `Objetivo`, `Nivel SDD` (`/hotfix`, `/sdd-lite`, `/sdd-team`) y `Justificación breve` (archivos/subsistemas estimados y si es prioridad inmediata o largo plazo). Separar o etiquetar claramente los ítems de muy largo plazo / post-v1.0.
   - **3. Recomendación para continuar ahora:** Indicar explícitamente con cuál sección/ítem conviene seguir a continuación, por qué (dependencias cubiertas, prioridad estratégica del proyecto, impacto), el **comando exacto** sugerido para iniciarlo (ej. `/sdd-team`, `/sdd-lite` o `/hotfix`) y, si corresponde, una nota breve sobre modularidad (`AGENTS.md` §3) o el Pre-Flight Quota Gate.

---

## Restricciones Estrictas

- **Modo solo lectura:** Prohibido editar archivos, crear directorios en `specs/`, lanzar subagentes o iniciar código al ejecutar esta skill. Esperar siempre confirmación del usuario.
- **Eficiencia de contexto (`AGENTS.md` §2.5):** Prohibido leer `docs/history.md`, `specs/` cerradas, `hotfixes/`, `USER.md` o `.git-archive-log.md`.
- **Consola del usuario:** Si se incluye cualquier comando de verificación para el usuario, usar estrictamente sintaxis **Git Bash** (`ENVIRONMENT.md`).
