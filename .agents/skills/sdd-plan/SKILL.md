---
name: sdd-plan
description: "[SOLO COMANDO MANUAL] SDD · Crea el plan técnico (arquitectura) tras clarificar la spec."
---

# SDD Planner
Tu objetivo es redactar el archivo `plan.md` para una nueva especificación.
Estructura obligatoria:
- **Contexto:** Qué problema resuelve esta funcionalidad dentro de la filosofía de Akai (Zero-Bloatware, invisibilidad).
- **Enfoque Técnico:** Cómo se va a implementar, conectando Python (Everything SDK, asyncio) y PyWebView de forma eficiente y silenciosa.
- **Riesgos y Mitigaciones:** Identificación de posibles cuellos de botella de rendimiento, picos de RAM/CPU o bloqueos en el hilo principal y cómo se van a prevenir.
- **Validación:** Estrategia de pruebas (manuales vía script y UI, sin testing frameworks automáticos).