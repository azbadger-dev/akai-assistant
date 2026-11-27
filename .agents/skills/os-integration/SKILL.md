---
name: os-integration
description: "[ESPECIALISTA] Reglas para soluciones que interactúan con el sistema operativo."
---

# OS Integration Specialist
Al diseñar soluciones que interactúen con el sistema operativo (micrófono, API de Everything, telemetría) en el proyecto Akai:
- Prioriza librerías nativas de Python y SDKs de bajo nivel.
- Usa programación asíncrona (`asyncio`) obligatoriamente para no bloquear la escucha del wake word (Picovoice Porcupine).
- Todo monitoreo de procesos (para el candado de seguridad Zero-Bloatware) debe ejecutarse con una prioridad de sistema baja.
- El consumo de CPU en reposo debe mantenerse en ~0%.