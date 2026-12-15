# Akai — Ideas y Propuestas Futuras (`akai_ideas.md`)

> **Autoría y propósito:** Este archivo es redactado directamente por **Akai** (la asistente) durante sus conversaciones con Fabricio para registrar ideas, mejoras y propuestas a futuro apenas surjan.  
> **Nota para el agente de desarrollo:** Las entradas aquí registradas son borradores conceptuales escritos por Akai, no especificaciones definitivas. Cuando Fabricio te pida procesarlas, tradúcelas al formato técnico oficial del proyecto, intégralas en `docs/roadmap.md` (respetando el orden ascendente de complejidad/impacto definido en `AGENTS.md`) o en una Spec/Hotfix, y actualiza su estado aquí.

---

## Formato de Registro
Cada nueva idea agregada por Akai seguirá esta estructura ligera:

- **Fecha:** `YYYY-MM-DD`
- **Estado:** `Pendiente de revisión` | `Migrada a Roadmap` | `Descartada`
- **Resumen / Idea:** Descripción clara de lo conversado con Fabricio.
- **Valor / Objetivo:** Qué problema resuelve o qué capacidad aporta a Akai.
- **Notas técnicas iniciales (opcional):** Pistas de arquitectura, restricciones de `constitution.md` o posibles puntos de integración.

---

## Ideas Pendientes

*(Sin ideas pendientes por ahora).*


## Instalador Portable / Setup con Ventana de Progreso (2026-12-14)
- **Estado:** `Migrada a Roadmap` (**Sección 14** de `docs/roadmap.md`)
- **Contexto:** Al probar Akai en un entorno limpio (Windows Sandbox), el proceso de instalación inicial (Python, dependencias, `.venv`) corre en segundo plano o en consola sin retroalimentación visual clara.
- **Propuesta:** Empaquetar el despliegue de Akai en un instalador tipo Setup (`.exe`) portable para otras computadoras que:
  1. Despliegue el proyecto raíz de Akai.
  2. Instale Python y todas las dependencias necesarias.
  3. Muestre una ventana de carga/progreso visible en tiempo real para que el usuario sepa exactamente qué se está instalando y en qué paso va, yendo de la mano con el flujo de onboarding.
