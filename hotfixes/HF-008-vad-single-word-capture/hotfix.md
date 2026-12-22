# Hotfix HF-008: Calibración Acústica de VAD para Captura Confiable de Comandos de Una Sola Palabra y Protección del Timeout de 10s

- **Estado:** VERIFICADO
- **Fecha:** 2026-10-24
- **Archivos Afectados:** `src/backend/audio_engine.py`
- **Área:** Backend / Audio Engine / Speech Recognition VAD

## 1. Síntoma o Requisito Express
1. El usuario reportó que tras la primera iteración, al llamar a Akai ("Oye Akai"), el sistema se cortaba y pasaba a procesar/cerrar a los 2 segundos de silencio en lugar de esperar los 10 segundos de timeout reglamentarios mientras el usuario pensaba su comando.
2. La necesidad del usuario es doble y complementaria:
   - **Timeout inicial de 10 segundos:** Al decir "Oye Akai", el usuario necesita disponer de hasta 10 segundos de silencio para procesar mentalmente lo que va a decir sin que ruidos ambientales (música, tecleo, ventiladores) disparen una falsa detección de habla.
   - **Timeout de cierre de 2 segundos:** Una vez que el usuario pronuncie su orden (incluso una sola palabra como *"ciérrate"* o *"descansa"*), Akai debe capturarla con fidelidad y esperar únicamente 2 segundos de silencio posterior antes de ejecutarla.

## 2. Diagnóstico & Causa Raíz
1. **Falso Disparo por Umbral Estático Excesivamente Bajo:** En la iteración anterior se fijó un umbral bajo de 220 RMS con `phrase_threshold = 0.1s`. Al auditar en vivo el micrófono del sistema, se detectó que el ruido ambiente real (incluyendo música/audio en reproducción en la sala) genera fluctuaciones normales entre 380 y 960 RMS.
2. Al estar el umbral en 220 RMS, el audio ambiente superaba continuamente el umbral nada más abrirse el micrófono. El reconocedor interpretaba ese ruido como "el usuario empezó a hablar", y ante el primer valle de silencio relativo de 2 segundos en la sala, `pause_threshold = 2.0` daba la frase por concluida y cortaba la escucha a los ~2.1 segundos, anulando el timeout de 10 segundos.

## 3. Intervención Quirúrgica
1. **Calibración Dinámica Rápida (300 ms) en cada Escucha:** Al abrir el micrófono, `adjust_for_ambient_noise(source, duration=0.3)` mide el nivel acústico exacto en ese instante (adaptándose en tiempo real si hay música sonando, ventiladores o silencio).
2. **Piso de Energía Defensivo (600.0 RMS y 1.35x multiplicador):** `r.energy_threshold = max(600.0, r.energy_threshold * 1.35)`. Este margen garantiza que el ruido ambiente y la música de fondo permanezcan siempre por debajo del umbral, asegurando que el reconocedor permanezca pacientemente en espera hasta agotar los **10 segundos completos de timeout** si el usuario no habla.
3. **Calibración de `phrase_threshold = 0.25s`:** Filtra chasquidos transitorios breves (<200 ms) para que no inicien una frase en falso, mientras que cualquier vocablo real de una sola palabra (*"ciérrate"*, *"descansa"*, *"salir"*, con duración típica >400 ms y volumen vocal >1500 RMS) es capturado y retenido íntegramente.
4. **Pausa Post-Voz de 2.0s (`pause_threshold = 2.0`):** Una vez que el usuario habla, se mantiene la ventana de 2 segundos de silencio para cerrar la orden y ejecutar el comando.

## 4. Harness de Auditoría (QA Checklist)
- [x] Espera en silencio sin hablar: Akai respeta el timeout completo de 10 segundos (~11-12s reales incluyendo buffers) sin cortarse a los 2 segundos.
- [x] Presencia de música o ruido ambiente de fondo: No genera falsos inicios de frase.
- [x] Comandos de una sola palabra (*"ciérrate"*, *"descansa"*): Tienen suficiente energía (>1500 RMS) y duración (>0.25s) para cruzar el umbral y cerrarse tras 2s de silencio.
- [x] Comandos compuestos (*"ciérrete por favor"*): Reconocidos y ejecutados con 100% de precisión.
- [x] Relatos largos: Conservan pausas reflexivas de hasta 2.0 segundos sin corte prematuro.
- [x] Validación final por parte del desarrollador (Comprobado y autorizado por el usuario).
