# Hotfix HF-005: Cadena de Contingencia Vocal Resiliente (Vivienne -> Seraphina -> Catalina -> Dalia)

- **Estado:** VERIFICADO
- **Fecha:** 2026-10-24
- **Archivos Afectados:** `src/backend/core.py`, `src/backend/instant_ack.py`
- **Área:** Backend / TTS / Voice Resilience & Logging

## 1. Síntoma o Requisito Express
1. **Acento Inadecuado en Fallback:** En respuestas extensas, ante micro-cortes o demoras de WebSocket en Microsoft Edge-TTS con la voz principal `fr-FR-VivienneMultilingualNeural`, el sistema conmutaba hacia `es-ES-ElviraNeural`, provocando que Akai hablara repentinamente con acento peninsular de España en lugar de mantener una dicción sofisticada o neutra.
2. **Ausencia de Registro en Log:** En `core.py`, la captura de excepciones durante `generate_tts()` utilizaba `print()` en vez de `logging.warning()`. Al ejecutarse Akai en modo nativo silencioso con `pythonw.exe`, el fallo no se guardaba en `logs/akai.log`.
3. **Requisito del Usuario:** Establecer una jerarquía estricta de 4 voces:
   - **Voz Principal:** `fr-FR-VivienneMultilingualNeural`
   - **Cadena de Contingencia Escalada:**
     1. `de-DE-SeraphinaMultilingualNeural` (Respaldo 1: Multilingüe sofisticada)
     2. `es-CL-CatalinaNeural` (Respaldo 2: Chilena neutralizada y técnica)
     3. `es-MX-DaliaNeural` (Respaldo 3: Mexicana cálida y neutra)

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:**
  1. Configuración fija de una única voz de fallback (`es-ES-ElviraNeural`) en `core.py` e `instant_ack.py`.
  2. Manejo de excepciones en `generate_tts` sin persistencia en el subsistema de logging estándar de Python.
- **Intervención Quirúrgica:**
  1. En `src/backend/instant_ack.py`:
     - Reemplazar el fallback unitario de `synthesize_ack_audio` por una iteración en cascada sobre `VOICE_CASCADE` (`rate="+10%"`).
     - Añadir trazabilidad con `logger.warning` en cada salto de contingencia y registrar la voz que finalmente emitió el audio.
  2. En `src/backend/core.py`:
     - Unificar la síntesis en `synthesize_speech_bytes` implementando la cascada de 4 niveles (`Vivienne -> Seraphina -> Catalina -> Dalia`).
     - Delegar `generate_tts` hacia `synthesize_speech_bytes` garantizando que todo fallo en conversación activa quede debidamente asentado en `logs/akai.log`.
     - Actualizar `announce_fallback_voice()` para utilizar la misma cascada resiliente.

## 3. Tareas Atómicas
- [x] T1: Implementar `VOICE_CASCADE` en `src/backend/instant_ack.py` con logging detallado.
- [x] T2: Unificar y actualizar `synthesize_speech_bytes`, `generate_tts` y `announce_fallback_voice` en `src/backend/core.py` con la cascada de 4 voces y logging persistente.
- [x] T3: Ejecutar suite de pruebas unitarias locales verificando síntesis con Vivienne y conmutación automática forzada hacia Seraphina, Catalina y Dalia.
- [x] T4: Actualizar `MEMORY.md` y sincronizar la numeración en `docs/roadmap.md`.

## 4. Harness de Auditoría (QA Checklist)
- [x] Síntesis normal con `fr-FR-VivienneMultilingualNeural` (genera audio Base64 sin saltar a contingencia).
- [x] Simulación de caída en voz principal: conmuta de inmediato a `de-DE-SeraphinaMultilingualNeural` y registra advertencia en `logs/akai.log`.
- [x] Simulación de caída de nivel 2 y 3: conmuta hacia `es-CL-CatalinaNeural` y `es-MX-DaliaNeural`.
- [x] Cero presencia de voces peninsulares con 'c/z' (Elvira erradicada de la cadena de producción).
- [x] Cero excepciones o bloqueos en el loop asíncrono de PyWebView.
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (~0% CPU en reposo).
