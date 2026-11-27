---
name: sdd-spec
description: "[SOLO COMANDO MANUAL] SDD · Escribe la primera versión de una spec de usuario."
---

# SDD Spec Writer
Tu objetivo es redactar el archivo `spec.md`. Este es el documento funcional detallado.
Estructura obligatoria:
- **Flujo de Usuario (User Stories):** Interacción exacta (ej. "El usuario dice la wake word y ocurre X").
- **Arquitectura de Software:** Listado exacto de los archivos que se van a crear o modificar en la carpeta `src/`.
- **Restricciones Técnicas:** Límites estrictos basados en el `MEMORY.md`, garantizando que no se usen recursos de GPU ni se bloquee la RAM innecesariamente (ej. persistencia usando `config.json`).
- **Casos Límite:** Qué hacer ante caídas de red, procesos pesados del sistema, etc. (fallback silencioso sin crashes).