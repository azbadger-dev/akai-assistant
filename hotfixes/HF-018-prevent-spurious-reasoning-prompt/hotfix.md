# Hotfix HF-018: Supresión de Oferta Espuria de Razonamiento Avanzado en Modo Base

- **Estado:** VERIFICADO
- **Fecha:** 2026-12-06
- **Archivos Afectados:** `src/akai_brain/AGENTS.md`, `src/backend/antigravity_daemon.py`
- **Área:** Backend / Brain Directives

## 1. Síntoma o Requisito Express
Al enviar instrucciones largas o consultas complejas operando en el modelo base (`LOW` — `gemini-4-hydrogen-high`, sin haber pedido ni activado razonamiento avanzado / `Neon`), Akai concluye frecuentemente su respuesta de voz preguntando *"¿Deseas que continúe el siguiente paso con razonamiento avanzado?"* (o variantes equivalentes). Este comportamiento ocurre de forma espuria en sesiones donde `AntigravityDaemon` permaneció estrictamente en modo `LOW` en todo momento.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:**
  1. `src/akai_brain/AGENTS.md` (sección `## Modo de Razonamiento Extendido (High Effort)`) indica aplicar la pregunta obligatoria de cierre al operar con `gemini-4-neon-high` con `--effort high`, pero ambos perfiles en `REASONING_PROFILES` (`LOW` con `gemini-4-hydrogen-high` y `HIGH` con `gemini-4-neon-high`) ejecutan `agy.exe` con `--effort high`.
  2. `src/backend/antigravity_daemon.py` no informa explícitamente al modelo si el turno actual corre en modo `LOW` (Base · Hydrogen) o `HIGH` (Avanzado · Neon), ni en `build_initial_context_prompt()` ni en los turnos sucesivos de `send_instruction()` (incluidas conmutaciones con `--continue`). Ante textos largos con `espera_respuesta: true`, el modelo asume estar en modo `HIGH` y dispara la pregunta obligatoria.
  3. Al persistirse en `src/akai_brain/last_session_context.json`, esos cierres espurios se reinyectan en arranques posteriores dentro de `=== ÚLTIMOS INTERCAMBIOS CONVERSACIONALES ===`, reforzando el patrón por imitación.
- **Intervención:**
  1. Actualizar `src/akai_brain/AGENTS.md` diferenciando explícitamente **Modo Base (`LOW` — `gemini-4-hydrogen-high`)** vs. **Modo Avanzado (`HIGH` — `gemini-4-neon-high`)**, prohibiendo terminantemente la pregunta de cierre sobre razonamiento avanzado en modo `LOW` y condicionando la regla `HIGH` únicamente a la presencia explícita del encabezado `[MODO DE RAZONAMIENTO ACTIVO: HIGH ...]`.
  2. Actualizar `src/backend/antigravity_daemon.py` para:
     - Inyectar el encabezado explícito del modo activo (`LOW` vs `HIGH`) tanto en `build_initial_context_prompt()` como en cada turno de `send_instruction()`.
     - Implementar `_strip_spurious_reasoning_offer()` como salvaguarda determinista cuando `current_reasoning_mode != "HIGH"` (saneando tanto la respuesta viva en modo `LOW` como los turnos históricos de `last_session_context.json` al cargar el arranque en frío, sin alterar las respuestas legítimas en modo `HIGH`).

## 3. Tareas Atómicas
- [x] T1: Actualizar directiva de modos de razonamiento en `src/akai_brain/AGENTS.md`.
- [x] T2: Inyectar encabezado explícito de modo activo y salvaguarda `_strip_spurious_reasoning_offer()` en `src/backend/antigravity_daemon.py`.
- [x] T3: Ejecutar harness de auditoría QA y regresión `tools/qa_baseline.py --all --strict-tray`.

## 4. Harness de Auditoría (QA Checklist)
- [x] Comprobación unitaria/funcional de inyección de encabezado `LOW` vs `HIGH` en arranque en frío, turnos sucesivos y post-conmutación `--continue`.
- [x] Comprobación de `_strip_spurious_reasoning_offer()` sobre cierres independientes, cierres encadenados con `y` y preservación intacta de modo `HIGH` o menciones no terminales.
- [x] Cero excepciones o trazas de error en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`pythonw.exe` / `agy.exe`).
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (`tools/qa_baseline.py --all --strict-tray` = `PASS`).
- [x] Verificación de comando ejecutable en Git Bash.
