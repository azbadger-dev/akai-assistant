# Tareas de Implementación — Spec 010: Custom Wake Word "Oye Akai / Akai" (.onnx)

**Versión:** 1.0.0  
**Fecha:** 2026-10-18  
**Estado:** Completado  
**Trazabilidad:** [spec.md](spec.md) | [plan.md](plan.md)

---

## Fase 1: Entorno de Generación Sintética y Pipeline Offline (Scratch)

- [x] **T1: Inicializar espacio de trabajo scratch y dependencias**
  - Crear el directorio `%USERPROFILE%\.gemini\antigravity-cli\brain\078884d6-040e-42b6-a4e6-8610c30f745a\scratch\wakeword_trainer`.
  - Verificar presencia de librerías en el entorno virtual (`edge-tts`, `openwakeword`, `torch`, `onnx`, `onnxruntime`, `numpy`, `scipy`).
  - Configurar script maestro `run_pipeline.py` para ejecución secuencial autónoma.

- [x] **T2: Implementar generador de dataset sintético con Edge-TTS (`generate_dataset.py`)**
  - Configurar catálogo de 14 locutores neuronales (español ES, MX, AR, CO, US e inglés US, GB).
  - Implementar variaciones de tasa de habla (-15% a +15%, paso 5%) y afinación tonal (-10 Hz a +10 Hz, paso 5 Hz).
  - Sintetizar muestras positivas: 50% "Oye Akai" y 50% "Akai" (~980 archivos WAV).
  - Sintetizar muestras adversariales: "Akira", "Aquí", "Caí", "Kai", "Oye Alexa", "Oye Siri", "Oye", "Ay" (~784 archivos WAV).
  - Normalizar todos los audios generados a formato estándar: 16.000 Hz, mono, 16-bit PCM.

- [x] **T3: Implementar ingestión del dataset negativo oficial (`download_negatives.py`)**
  - Descargar de forma segura `validation_set_features.npy` (~176 MB) desde el repositorio oficial de Hugging Face (`davidscripka/openwakeword_features`).
  - Validar tamaño de archivo, ausencia de corrupción e integridad dimensional de la matriz NumPy (11+ horas de habla y ruido ambiental).

- [x] **T4: Implementar extractor acústico de embeddings (`extract_features.py`)**
  - Inicializar `openwakeword.utils.AudioFeatures` para procesar los WAV generados a través de `melspectrogram.onnx` y `embedding_model.onnx`.
  - Transformar los clips positivos a matriz de tramas temporales `positive_features.npy` con forma `(N, 16, 96)` y etiqueta `1.0`.
  - Transformar los clips adversariales a `adversarial_features.npy` con forma `(M, 16, 96)` y etiqueta `0.0`.
  - Concatenar `validation_set_features.npy` y `adversarial_features.npy` en la matriz unificada de entrenamiento negativo.

- [x] **T5: Implementar red neuronal `AkaiWakeNet` y exportación a ONNX (`train_wakeword.py`)**
  - Definir la arquitectura PyTorch: `Flatten -> Linear(1536, 128) -> LayerNorm -> ReLU -> Linear(128, 128) -> LayerNorm -> ReLU -> Linear(128, 1) -> Sigmoid`.
  - Configurar ciclo de entrenamiento en CPU con `AdamW` y `BCEWithLogitsLoss` ponderada (`pos_weight`).
  - Entrenar durante 2.500 pasos con batch size 256 hasta converger a pérdida estable.
  - Exportar el grafo a `models/oye_akai.onnx` con firmas de entrada compatibles (`(1, 16, 96)` y `(1, 1536)`).
  - Verificar que el archivo generado pese menos de 5 MB (meta < 1 MB) y cargue limpiamente con `openwakeword.model.Model`.

- [x] **T6: Implementar rutina de purga y limpieza integral (`cleanup_scratch.py`)**
  - Implementar borrado seguro de todos los archivos de audio `.wav` transitorios en scratch.
  - Eliminar matrices intermedias generadas, reteniendo únicamente el archivo final `models/oye_akai.onnx`.
  - Comprobar que el árbol principal del repositorio permanece 100% libre de artefactos temporales.

---

## Fase 2: Integración en Backend y Tolerancia a Fallos Silenciosa

- [x] **T7: Refactorizar `AudioEngine` para carga dual y fallback defensivo (`src/backend/audio_engine.py`)**
  - Añadir soporte para el modelo personalizado `models/oye_akai.onnx` con umbral calibrado en `0.60`.
  - Implementar detección silenciosa de archivo faltante o corrupto con fallback automático al modelo `'alexa'` (umbral `0.82`).
  - Implementar callback de notificación `on_fallback_status(is_fallback: bool, reason: str)`.
  - Actualizar `_listen_loop()` para evaluar dinámicamente las predicciones de la clave activa (`'oye_akai'` o `'alexa'`).
  - Asegurar liberación inmediata del micrófono con `stream.stop_stream()` ante cualquier detección.

- [x] **T8: Enlazar evento de contingencia e IPC en `core.py` (`src/backend/core.py`)**
  - Registrar el callback de fallback al instanciar `AudioEngine`.
  - Almacenar el estado de contingencia en la sesión de backend.
  - Notificar a `dock_window` a través de `evaluate_js` invocando `window.setFallbackStatus(is_fallback, reason)`.
  - Asegurar la sincronización en el evento `on_dock_loaded` para que la UI refleje el estado incluso si el dock inicia en Standby.

---

## Fase 3: Señalización Visual en la UI (PyWebView Dock)

- [x] **T9: Implementar soporte de fallback en controlador JS (`src/frontend/app.js`)**
  - Crear la función `window.setFallbackStatus(isFallback, message)` expuesta en el ámbito global.
  - Manejar la adición y remoción de la clase CSS `.fallback-active` en el contenedor del dock y en `#status-module`.
  - Actualizar `#status-title` y tooltip DOM cuando el asistente se encuentre en modo de contingencia sin interferir con las transiciones a `LISTENING` y `THINKING`.

- [x] **T10: Diseñar estilos de acento carmesí `#D60B0B` en CSS (`src/frontend/styles.css`)**
  - Incorporar la clase `#status-module.fallback-active` con borde sutil carmesí `rgba(214, 11, 11, 0.65)` y resplandor atenuado.
  - Definir la clase `#status-title.fallback-warning` con tono `#D60B0B` para texto descriptivo cuando esté en reposo.
  - Asegurar que la señalización no altere las dimensiones fijas del dock (210x85 px) ni genere desbordamientos visuales.

---

## Fase 4: Validación, Verificación de Rendimiento y Cierre

- [x] **T11: Ejecutar planilla de testing exhaustiva (`testing-checklist.md`)**
  - Verificar activación dual mediante "Oye Akai" y "Akai" con dicción normal (< 250 ms de latencia).
  - Probar rechazo acústico frente a palabras adversariales ("Akira", "Aquí", "Caí", "Kai", "Oye Siri", "Oye Alexa").
  - Simular contingencia renombrando temporalmente `models/oye_akai.onnx` a `.bak` y constatar carga de `'alexa'` con indicador `#D60B0B` en la UI sin ventanas modales de Windows.
  - Medir consumo de CPU pasiva (< 1.0% en reposo) y verificar 0 MB de VRAM asignados en GPU (NVIDIA RTX 2060).
  - Verificar que no queden archivos `.wav` ni temporales en el sistema de archivos.

- [x] **T12: Actualizar bitácora de memoria (`MEMORY.md`) y cierre de especificación**
  - Registrar hito de integración del modelo personalizado `oye_akai.onnx` en `MEMORY.md`.
  - Documentar la resolución de la spec 010 y mantener intactas las reglas base del proyecto.
