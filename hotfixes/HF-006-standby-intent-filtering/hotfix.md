# Hotfix HF-006: Filtrado Estricto de Intención para Comandos Verbales de Standby

- **Estado:** VERIFICADO
- **Fecha:** 2026-10-24
- **Archivos Afectados:** `src/backend/core.py`
- **Área:** Backend / Voice Commands / State Machine

## 1. Síntoma o Requisito Express
1. Durante una interacción casual prolongada donde el usuario le relataba a Akai su jornada laboral de 4 horas, al pronunciar la frase común *"...para poder salir de eso más rápido hoy..."*, Akai interrumpió la escucha de forma abrupta, descartó la orden y se contrajo a la barra de tareas en modo Standby.
2. Al ordenar *"ciérrete por favor"*, el asistente no ejecutó el reposo y delegó la frase a Antigravity en la nube debido a que la comparación exacta previa no contemplaba muletillas de cortesía (*"por favor"*) ni variantes fonéticas/subjuntivas (*"ciérrete"*).

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:**
  En `src/backend/core.py` (líneas 1240–1250), la detección previa evaluaba subcadenas ciegas sin filtrar la longitud del mensaje. Posteriormente, la primera iteración requería igualdad estricta de la frase completa sin filtrar muletillas ni variantes fonéticas comunes de despedida.
- **Intervención Quirúrgica:**
  Se reforzó la función `is_standby_command(text: str) -> bool` en `src/backend/core.py`:
  1. **Filtro de Muletillas de Cortesía:** Se limpian expresiones naturales como *"por favor"*, *"porfa"*, *"gracias"*, *"ya"*, *"bueno"*, *"puedes"*, *"podrías"* antes de evaluar el núcleo de la orden.
  2. **Inclusión de Variantes:** Se agregaron variaciones de conjugación e imperativo (*"ciérrete"*, *"ciérrate"*, *"cerrarte"*, *"descansar"*, *"ve a dormir"*, *"entra en modo de espera"*).
  3. **Guarda de Longitud:** Se descarta de inmediato cualquier mensaje con más de 7 palabras en bruto o más de 5 palabras núcleo, blindando relatos o preguntas extensas.

## 3. Tareas Atómicas
- [x] T1: Implementar `is_standby_command` con límite de palabras y coincidencia estricta en `src/backend/core.py`.
- [x] T2: Sustituir la búsqueda de subcadena ciega en `on_command_detected` por `is_standby_command`.
- [x] T3: Ejecutar harness de pruebas unitarias sobre casos límite (narraciones largas con "salir", "cancelar", "cerrar" vs comandos directos como "descansa", "akai modo de espera").
- [x] T4: Actualizar `MEMORY.md` y sincronizar backlog en `docs/roadmap.md`.

## 4. Harness de Auditoría (QA Checklist)
- [x] Frase del usuario con "salir" en narración extensa NO dispara Standby (Pasa a procesamiento).
- [x] Frases conversacionales con "cancelar", "cerrar", "reposo", "dormir" en oraciones >4 palabras NO disparan Standby.
- [x] Comandos directos legítimos ("descansa", "standby", "modo de espera", "hasta luego", "akai descansa", "salir") disparan Standby de inmediato.
- [x] Cero excepciones o trazas de error en `logs/akai.log`.
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (~0% CPU en reposo).
