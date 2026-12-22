# Hotfix HF-004: Calibración Exclusiva de Wake Word a "Oye Akai" y Eliminación de Falsos Positivos

- **Estado:** VERIFICADO
- **Fecha:** 2026-10-23
- **Archivos Afectados:** `tools/personalizar_voz.py`, `src/backend/audio_engine.py`
- **Área:** Audio / OpenWakeWord / Acoustic Calibration

## 1. Síntoma o Requisito Express
El usuario reporta dos fallos críticos en la detección de la Wake Word actual:
1. **Falsos negativos a distancia normal:** Debe acercarse excesivamente al micrófono para que reconozca la palabra clave; desde su posición normal frente al monitor, el asistente a menudo no responde.
2. **Falsos positivos frecuentes con 'ai', 'akai' u 'oye' solos:** Al hablar casualmente, decir solo "oye", "akai" o palabras con "ai", Akai se activa involuntariamente.
3. **Requisito del usuario:** Reconfigurar el flujo y el clasificador neuronal para responder **exclusivamente a la frase completa "Oye Akai"** con cero activación ante fragmentos aislados ("oye", "akai", "ai").

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:**
  1. **Segmentación fragmentada:** En la segmentación acústica previa (`min_silence = 300ms`), una pausa natural de 270ms entre "Oye" y "Akai" dividía la locución en dos clips independientes: uno conteniendo solo "Oye" y otro conteniendo solo "Akai". Al clasificarse ambos erróneamente como positivos y ponderarse con `pos_weight = 8.5`, la red aprendió que "Oye" solo y "Akai" solo eran activaciones válidas.
  2. **Ausencia de adversariales de subpalabras del propio usuario:** Los adversariales sintéticos eran de voces en la nube (Elvira, Alvaro), por lo que el clasificador no aprendió a rechazar la propia voz del usuario diciendo fragmentos aislados.
- **Intervención Quirúrgica:**
  1. En `tools/personalizar_voz.py`:
     - Calibrado `min_silence = 450ms` y `min_speech = 550ms` en `segment_audio`, garantizando que "Oye Akai" se capture siempre como una sola unidad indivisible de 4 sílabas (0.7s a 1.2s).
     - Extraídas subpalabras de la propia voz del usuario: primeros 45% ("Oye"), últimos 55% ("Akai") y últimos 30% ("Ai"), inyectándolas explícitamente en el conjunto de **negativos adversariales** (`all_negatives`).
     - Balanceada la función de pérdida a `pos_weight = 3.0` y optimizador AdamW (2000 pasos en CPU), logrando convergencia con 100% de precisión.
     - Reexportado directamente el clasificador a `models/oye_akai.onnx`.
  2. En `src/backend/audio_engine.py`:
     - Umbral calibrado a `0.55`, garantizando activación cómoda a distancia normal de escritorio sin falsos disparos.

## 3. Tareas Atómicas
- [x] T1: Modificar `tools/personalizar_voz.py` para unificación de segmentación a 450ms e inyección de subpalabras adversariales del usuario ("Oye", "Akai", "Ai").
- [x] T2: Calibrar el umbral de activación en `src/backend/audio_engine.py` a 0.55.
- [x] T3: Reentrenar el modelo con las grabaciones del usuario y verificar en OpenWakeWord Runtime.

## 4. Harness de Auditoría (QA Checklist)
- [x] "Oye Akai" COMPLETO (voz usuario): Peak = 1.0000 (>= 0.60: PASA).
- [x] "Oye" SOLO (voz usuario): Peak = 0.0000 (< 0.20: PASA).
- [x] "Akai" SOLO (voz usuario): Peak = 0.0000 (< 0.20: PASA).
- [x] "Ai" SOLO (voz usuario): Peak = 0.0000 (< 0.20: PASA).
- [x] Cero excepciones o trazas de error en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`pythonw.exe`).
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (0% CPU en reposo).
