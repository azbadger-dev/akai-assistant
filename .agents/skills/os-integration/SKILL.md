---
name: os-integration
description: "[ESPECIALISTA] Reglas para soluciones que interactúan con el sistema operativo."
---

# OS Integration Specialist
Al diseñar soluciones que interactúen con el sistema operativo (micrófono, Win32/COM Core Audio, búsqueda nativa PowerShell, telemetría) en el proyecto Akai:
- Prioriza librerías nativas de Python, `ctypes` y APIs de bajo nivel (0 dependencias pesadas, 0 ventanas CMD usando `CREATE_NO_WINDOW = 0x08000000`).
- Usa programación asíncrona (`asyncio`) o serialización por hilo único para no bloquear ni colisionar con la escucha del wake word (**OpenWakeWord**, `models/oye_akai.onnx`).
- Todo monitoreo de procesos (para el candado de seguridad Zero-Bloatware) debe ejecutarse con una prioridad de sistema baja y sin usar `tasklist` en diagnósticos internos.
- El consumo de CPU en reposo debe mantenerse en ~0%.