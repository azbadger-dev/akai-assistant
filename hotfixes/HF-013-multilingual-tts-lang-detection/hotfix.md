# Hotfix HF-013: Detección Automática de Idioma y Forzado de `xml:lang='es-ES'` en Síntesis Vocal Multilingüe

- **Estado:** VERIFICADO
- **Fecha:** 2026-11-15
- **Archivos Afectados:** `src/backend/instant_ack.py`, `src/backend/core.py`
- **Área:** Backend / Audio / TTS

## 1. Síntoma o Requisito Express
La voz oficial `fr-FR-VivienneMultilingualNeural` empaqueta por defecto todas las solicitudes de síntesis de voz a través de la librería `edge-tts` con la cabecera fija `<speak ... xml:lang='en-US'>`.
Al recibir respuestas o saludos en español que inician con nombres o términos con fonética ambigua (ej. *"Listo, Fabricio"* o vocabulario técnico de programación), el motor de Microsoft aplica fonología anglosajona durante las primeras sílabas antes de estabilizar el resto de la frase en español, produciendo un acento artificial e inadecuado en el asistente.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:** En la función interna `edge_tts.communicate.mkssml`, la etiqueta raíz de SSML está hardcodeada a `xml:lang='en-US'`, independientemente del idioma real del texto o de la configuración del modelo multilingüe.
- **Intervención:**
  1. Implementar la función ultraligera `detect_speech_language(text: str) -> str` en `src/backend/instant_ack.py` (< 0.01 ms, 0 dependencias externas, regla innegociable *Español Primero* / tolerancia total a Spanglish).
  2. Implementar `patch_edge_tts_ssml()` que intercepta de forma segura e idempotente `edge_tts.communicate.mkssml`, inyectando dinámicamente `xml:lang='es-ES'` (por defecto en el 100% de locuciones en español o Spanglish técnico) o `xml:lang='en-US'` (únicamente cuando la locución es predominantemente en inglés).
  3. Asegurar la invocación automática de `patch_edge_tts_ssml()` tanto en `instant_ack.py` (acuses rápidos en caliente) como en `core.py` (`synthesize_speech_bytes` para respuestas de Gemini/LLM).

## 3. Tareas Atómicas
- [x] T1: Diseñar y validar heurística de detección léxica bilingüe con regla "Español Primero" y tolerancia a Spanglish técnico.
- [x] T2: Integrar `detect_speech_language` y `patch_edge_tts_ssml()` en `src/backend/instant_ack.py` y `src/backend/core.py`.
- [x] T3: Auditoría técnica y verificación del harness de no-regresión (0% CPU en reposo, 0 MB VRAM, logs limpios).

## 4. Harness de Auditoría (QA Checklist)
- [x] Comprobación del síntoma resuelto: `mkssml` genera `xml:lang='es-ES'` para frases en español y Spanglish técnico, y `xml:lang='en-US'` para inglés.
- [x] Síntesis de prueba en vivo con Vivienne generando bytes de audio válidos sin errores ni excepciones.
- [x] Cero excepciones o trazas de error en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`pythonw.exe`).
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (~0.0% CPU en reposo, 0 MB VRAM).
- [x] Verificación de comandos ejecutables en Git Bash.
