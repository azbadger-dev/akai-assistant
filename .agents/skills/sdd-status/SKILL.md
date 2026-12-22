---
name: sdd-status
description: "[SOLO COMANDO MANUAL] No invocar de forma autónoma. SDD · Dónde estamos - fase actual y siguiente paso de una spec"
---
Lee `specs/$1/` (`spec.md`, `plan.md`, `tasks.md` y `testing-checklist.md`, los que existan) y `MEMORY.md`.

Dime en pocas líneas:
1. En qué fase del flujo SDD (`/sdd-lite` o `/sdd-team`) está esta spec y su estado.
2. Tareas hechas y pendientes en `tasks.md` (`x` de `y`) y avance en `testing-checklist.md`.
3. El siguiente paso exacto para continuar el ciclo SDD.

No modifiques ningún archivo.
