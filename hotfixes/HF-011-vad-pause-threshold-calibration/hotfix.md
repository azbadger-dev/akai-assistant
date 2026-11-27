# Hotfix HF-011: Calibración de Pausa Reflexiva VAD a 4 Segundos

- **Estado:** VERIFICADO
- **Fecha:** 2026-10-30
- **Archivos Afectados:** `src/backend/audio_engine.py`
- **Área:** Audio / VAD / Reconocimiento de Voz

## 1. Síntoma o Requisito Express
El usuario requiere mayor holgura entre pausas al formular sus órdenes o consultas complejas antes de que el asistente concluya la captura de voz y pase a procesar el audio. El tiempo de guarda de silencio post-locución (`pause_threshold`) de 2 segundos resultaba breve en momentos de reflexión o lectura pausada, solicitándose su elevación a 4 segundos.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:** En `src/backend/audio_engine.py`, la instancia `speech_recognition.Recognizer` tenía fijado `r.pause_threshold = 2.0` (calibrado en HF-008), determinando que 2.0s de silencio continuo tras detectar voz concluían la frase.
- **Intervención:** Se ajustó `r.pause_threshold = 4.0` en `_record_and_transcribe()`, otorgando al usuario 4 segundos continuos de silencio reflexivo antes de enviar el buffer de audio a transcripción y procesamiento.

## 3. Tareas Atómicas
- [x] T1: Calibrar `r.pause_threshold = 4.0` en `src/backend/audio_engine.py`.
- [x] T2: Verificación de compilación, no-regresión y actualización de `MEMORY.md`.

## 4. Harness de Auditoría (QA Checklist)
- [x] `r.pause_threshold` calibrado a 4.0 segundos en `audio_engine.py`.
- [x] Cero excepciones o fallos de compilación en el módulo de audio.
- [x] Preservación de 10s para timeout inicial sin habla y 45s de `phrase_time_limit`.
- [x] Cero dependencias nuevas y directiva Zero-Bloatware preservada (0% CPU en reposo).
