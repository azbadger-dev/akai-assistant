---
name: sdd-validate
description: "[SOLO COMANDO MANUAL] No invocar de forma autónoma. SDD · Valida la spec RF por RF de forma manual en PyWebView"
---
Recorre specs/$1/spec.md requisito por requisito. Para cada RF indica cómo fue cubierto en el código (Python o JS).

Los RF de interfaz deben ser verificados abriendo la aplicación PyWebView y validando que el motor gráfico y la UI respondan sin errores de consola o bloqueos del sistema.
Revisa que el consumo de recursos (zero-bloatware) y las reglas de diseño (glassmorphism) se cumplan.

Si algún RF no está cubierto o falla, dilo claramente. NO arregles nada todavía.
Después comprueba los criterios de finalización, genera o actualiza el artifact temporal `walkthrough.md` (con Resumen Ejecutivo, Diagrama `mermaid`, componentes con enlaces clicables y Tabla de Certificación QA), limpia cualquier artifact antiguo acumulado y dame un veredicto:
¿la spec está cumplida?
