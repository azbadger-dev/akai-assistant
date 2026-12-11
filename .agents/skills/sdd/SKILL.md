---
name: sdd
description: >-
  Úsala siempre que trabajes con Spec-Driven Development en este proyecto
  (docs/constitution.md o cualquier archivo dentro de specs/) - redactar, revisar o cambiar
  specs, planes y tareas, o implementar y validar tareas de una spec.
---

# Spec-Driven Development (SDD)

## Flujo
Constitución → Spec → Clarificación → Plan → Tareas → Implementación → Validación →
Cambio.

- Nunca pases a la siguiente fase sin la aprobación explícita del usuario.
- La spec manda: si algo no está en la spec, no se implementa. Si falta una decisión,
para y pregunta.
- Un cambio de requisitos se hace primero en la spec, luego en el plan y las tareas, y
por último en el código.
- Cada spec vive en su carpeta: `specs/NNN-nombre/` con `spec.md`, `plan.md` y
`tasks.md`.
- Al terminar cada fase, actualiza `MEMORY.md`.

## Plantilla de spec (spec.md)
```
# Spec NNN — <Nombre>

Estado: borrador | aprobada | implementada

## Contexto y objetivo
## Usuarios
## Historias de usuario
- HU-1. Como <rol>, quiero <acción> para <beneficio>.
## Definiciones (solo si hay términos que puedan interpretarse de varias formas)
## Requisitos funcionales
## Requisitos no funcionales
## Casos límite
## Fuera de alcance
## Criterios de finalización
## Dudas abiertas
- [NECESITA ACLARACIÓN] <duda>
```
La spec describe el QUÉ y el POR QUÉ. Nada de stack, arquitectura ni nombres de archivos.

## Requisitos en EARS (en español)
- RF-x: CUANDO <evento>, EL SISTEMA <respuesta>.
- RF-x: SI <condición no deseada>, ENTONCES EL SISTEMA <respuesta>.
- RF-x: MIENTRAS <estado>, EL SISTEMA <respuesta>.
- RF-x: EL SISTEMA <comportamiento permanente>.

Cada RF debe ser verificable: nada de "rápido", "intenso" o "bonito" sin un criterio
medible.

## Plan (plan.md)
Archivos y responsabilidades · Conexión Python-PyWebView · Manejo de procesos asíncronos y
limites de consumo (0% CPU en reposo) · Decisiones justificadas con su alternativa descartada ·
Tres bloques obligatorios antes de aprobar implementación: **(1) Contrato exacto de entrada/salida de datos**,
**(2) Modos de fallo y fallbacks cubiertos**, y **(3) Pruebas deterministas reproducibles** (`unittest` estándar para lógica pura + validación manual en PyWebView, Zero-Bloatware). Indica qué RF cubre cada parte.

## Tareas (tasks.md)
```
- [ ] **Tn. <Descripción>.** RF-x, RF-y
 - Hecho cuando: <comprobación verificable manualmente>.
```
Máximo 20-30 min por tarea, en orden de dependencia. Si salen más de 10, propón dividir
la spec.

## Implementación
Una sola tarea cada vez: escribir código, validación manual con la UI / script de Python, marcar la tarea y parar.

## Validación Final y Artifact `walkthrough.md`
- Al concluir el testing de `sdd-qa` (`testing-checklist.md` al 100%), genera o sobrescribe el artifact temporal `walkthrough.md` (con Resumen Ejecutivo, Diagrama `mermaid` de arquitectura, componentes con enlaces clicables y Tabla de Certificación QA).
- Limpia cualquier artifact antiguo acumulado en el directorio de artifacts para dejar únicamente el `walkthrough.md` activo antes de pasar el turno de prueba manual al usuario.