# Plan de Arquitectura Técnica — Spec 010: Custom Wake Word "Oye Akai / Akai" (.onnx)

**Versión:** 1.0.0  
**Fecha:** 2026-10-18  
**Estado:** Aprobado para Implementación  
**Autor:** SDD Software Architect  

---

## 1. Visión General del Sistema y Objetivos Técnicos

El objetivo de la especificación [spec.md](spec.md) es dotar a Akai de su modelo clasificador acústico personalizado (`models/oye_akai.onnx`), sustituyendo el modelo provisional `'alexa'`. El diseño garantiza una activación dual fluida ("Oye Akai" y "Akai") con un umbral de confianza estricto de **0.60**, generación 100% sintética y desatendida mediante Edge-TTS, resistencia adversarial frente a fonemas conflictivos ("Akira", "Aquí", "Caí", etc.), tolerancia a fallos silenciosa con fallback transparente al modelo base `'alexa'` y señalización sutil en la interfaz de usuario en tono carmesí (`#D60B0B`), preservando la regla innegociable de **Zero-Bloatware** (~0% CPU en reposo, 0 MB VRAM en GPU).

---

## 2. Diagramas de Arquitectura y Flujos del Sistema

### 2.1. Pipeline Offline de Generación Sintética y Entrenamiento (Scratch)

Todo el proceso de generación de datos, extracción de características y entrenamiento se aísla en el directorio scratch persistente:  
`%USERPROFILE%\.gemini\antigravity-cli\brain\078884d6-040e-42b6-a4e6-8610c30f745a\scratch\wakeword_trainer`

```mermaid
flowchart TD
    subgraph SINTESIS ["1. Generación de Audio Sintético (Edge-TTS)"]
        TTS["Edge-TTS Engine<br/>14 Voces ES/EN"] --> POS_WAV["Dataset Positivo WAV (16kHz PCM)<br/>- 'Oye Akai' (50%)<br/>- 'Akai' (50%)<br/>Variaciones: Pitch (-10Hz..+10Hz) & Rate (-15%..+15%)"]
        TTS --> ADV_WAV["Dataset Adversarial WAV (16kHz PCM)<br/>- 'Akira', 'Aquí', 'Caí', 'Kai'<br/>- 'Oye Alexa', 'Oye Siri', 'Oye', 'Ay'"]
    end

    subgraph INGESTION ["2. Ingestión de Negativos Oficiales"]
        HF["Hugging Face Hub<br/>davidscripka/openwakeword_features"] --> NPY_VAL["validation_set_features.npy<br/>(~176 MB - 11 Horas TV/Ruido/Conversación)"]
    end

    subgraph EXTRACCION ["3. Extracción Acústica (OpenWakeWord Features)"]
        POS_WAV --> EXT_P["AudioFeatures Extractor<br/>(MelSpec + Google Embedding ONNX)"]
        ADV_WAV --> EXT_A["AudioFeatures Extractor<br/>(MelSpec + Google Embedding ONNX)"]
        EXT_P --> FEAT_POS["positive_features.npy<br/>(N, 16, 96) -> Label 1.0"]
        EXT_A --> FEAT_ADV["adversarial_features.npy<br/>(M, 16, 96) -> Label 0.0"]
        NPY_VAL --> FEAT_NEG["Matriz Negativa Combinada<br/>(NPY_VAL + FEAT_ADV) -> Label 0.0"]
    end

    subgraph ENTRENAMIENTO ["4. Entrenamiento PyTorch CPU & Exportación"]
        FEAT_POS --> TRAINER["PyTorch FCN Trainer (CPU)<br/>AkaiWakeNet (1536 -> 128 -> 128 -> 1)<br/>Optimizer: AdamW | Loss: BCEWithLogitsLoss"]
        FEAT_NEG --> TRAINER
        TRAINER --> EXP_ONNX["torch.onnx.export()<br/>models/oye_akai.onnx (< 5 MB)"]
    end

    subgraph HIGIENE ["5. Purga Total de Temporales"]
        EXP_ONNX --> PURGE["Purga Automática de Scratch<br/>Eliminar WAVs y NPYs intermedios<br/>Zero-Bloatware en Workspace"]
    end
```

---

### 2.2. Runtime de Inferencia, Fallback Defensivo y Puente UI

```mermaid
sequenceDiagram
    autonumber
    participant UI as PyWebView UI (app.js / Dock)
    participant Core as Core Backend (core.py)
    participant Audio as AudioEngine (audio_engine.py)
    participant Model as OpenWakeWord Model (ONNX Runtime CPU)
    participant Mic as PyAudio 16kHz Stream

    Note over Audio: Inicio de Akai
    Audio->>Audio: Evaluar presencia e integridad de 'models/oye_akai.onnx'
    
    alt Modelo Personalizado Válido
        Audio->>Model: Cargar Model(wakeword_models=['models/oye_akai.onnx'])
        Audio->>Core: notificar_estado(is_fallback=False, msg="Modelo oye_akai activo")
        Core->>UI: setFallbackStatus(false, "")
    else Modelo Faltante o Corrupto (Tolerancia a Fallos Silenciosa)
        Audio->>Audio: Capturar FileNotFoundError / ONNXRuntimeError
        Audio->>Audio: Log de advertencia silencioso (sin diálogo de Windows)
        Audio->>Model: Cargar Model(wakeword_models=['alexa']) [Fallback]
        Audio->>Core: notificar_estado(is_fallback=True, msg="Modo Fallback [Alexa] - models/oye_akai.onnx ausente")
        Core->>UI: setFallbackStatus(true, "Modo Fallback [Alexa] - models/oye_akai.onnx ausente")
        UI->>UI: Renderizar acento carmesí #D60B0B en Dock
    end

    Note over Mic,Audio: Bucle de Streaming Pasivo (~0% CPU)
    loop Cada ventana de 1280 samples (80 ms)
        Mic->>Audio: audio_data (16kHz int16)
        Audio->>Model: predict(audio_data)
        Model-->>Audio: prediction { 'oye_akai' o 'alexa': score }
        alt score >= 0.60 (o umbral calibrado)
            Audio->>Core: on_wake_word_detected()
            Core->>UI: emergeFromTaskbar() + setListening()
            Note over Audio: Pausar stream, capturar comando y transcribir
        else score < 0.60
            Note over Audio: Reposo continuo (Standby / 0 FPS)
        end
    end
```

---

## 3. Topología de la Red Neuronal (`AkaiWakeNet`)

La arquitectura del clasificador personalizado se diseña para ser 100% compatible con el extractor acústico de OpenWakeWord (`embedding_model.onnx`), que genera embeddings de 96 dimensiones para tramas temporales de audio:

### 3.1. Estructura de Capas
1. **Entrada:** Tensor tridimensional de forma `(Batch_Size, 16, 96)` o bidimensional `(Batch_Size, 1536)`.
   - 16 tramas temporales consecutivas de embeddings de 96 características generadas por el modelo Audio Spectrogram Transformer.
2. **Capa Flatten:** Aplanamiento a vector unidimensional de $16 \times 96 = 1536$ neuronas.
3. **Bloque Oculto 1:**
   - `Linear(in_features=1536, out_features=128)`
   - `LayerNorm(128)`
   - `ReLU()`
4. **Bloque Oculto 2:**
   - `Linear(in_features=128, out_features=128)`
   - `LayerNorm(128)`
   - `ReLU()`
5. **Capa de Salida:**
   - `Linear(in_features=128, out_features=1)`
   - `Sigmoid()` (embebida en el grafo ONNX para que la salida directa represente la probabilidad escalar $P \in [0.0, 1.0]$).

### 3.2. Parámetros y Tamaño
- **Cálculo de pesos:**
  - Capa 1: $(1536 \times 128) + 128 = 196.736$
  - LayerNorm 1: $128 \times 2 = 256$
  - Capa 2: $(128 \times 128) + 128 = 16.512$
  - LayerNorm 2: $128 \times 2 = 256$
  - Capa 3: $(128 \times 1) + 1 = 129$
  - **Total de Parámetros:** ~213.889 floats de 32 bits $\approx 855$ KB.
- **Tamaño del archivo ONNX exportado:** $< 1.0$ MB (ampliamente dentro del límite estricto de $< 5.0$ MB estipulado en RNF-4).
- **Tiempo de carga en memoria:** $< 50$ ms en CPU.

---

## 4. Estrategia de Datos y Entrenamiento Sintético Autónomo

### 4.1. Dataset Positivo Sintético (Activación Dual)
- **Generador:** `edge-tts` (Python asíncrono).
- **Locutores (mínimo 14 voces diversas):**
  - Español de España: `es-ES-ElviraNeural`, `es-ES-AlvaroNeural`
  - Español de México: `es-MX-DaliaNeural`, `es-MX-JorgeNeural`
  - Español de Argentina: `es-AR-ElenaNeural`, `es-AR-TomasNeural`
  - Español de Colombia: `es-CO-SalomeNeural`, `es-CO-GonzaloNeural`
  - Español de Estados Unidos: `es-US-PalomaNeural`, `es-US-AlonsoNeural`
  - Inglés de EE.UU.: `en-US-JennyNeural`, `en-US-GuyNeural`
  - Inglés Británico: `en-GB-SoniaNeural`, `en-GB-RyanNeural`
- **Frases objetivo:**
  - *"Oye Akai"* (50% de las muestras)
  - *"Akai"* (50% de las muestras)
- **Combinatoria acústica (Data Augmentation sintética):**
  - Tasas de velocidad (Rate): `-15%`, `-10%`, `-5%`, `+0%`, `+5%`, `+10%`, `+15%` (7 variaciones).
  - Afinación tonal (Pitch): `-10Hz`, `-5Hz`, `+0Hz`, `+5Hz`, `+10Hz` (5 variaciones).
  - Total por locutor y frase: $7 \times 5 = 35$ variantes.
  - Total de muestras positivas generadas: $14 \times 2 \times 35 = 980$ clips WAV limpios.
- **Normalización:** 16.000 Hz, mono-canal, 16-bit PCM.

### 4.2. Dataset Negativo y Muestras Adversariales
- **Negativos de Fondo Oficiales:**
  - Descarga directa de `validation_set_features.npy` (~176 MB) desde el repositorio Hugging Face de OpenWakeWord (`davidscripka/openwakeword_features`).
  - Provee más de 11 horas de audio real que incluye emisiones de televisión, música con voces, podcasts, ruidos domésticos y conversación continua no dirigida.
- **Muestras Adversariales Sintéticas (Inmunidad a Falsos Positivos):**
  - Generación de clips con fonemas homófonos y asistentes competidores empleando las mismas 14 voces neuronales con combinaciones de pitch/rate:
    - *"Akira"*
    - *"Aquí"*
    - *"Caí"*
    - *"Kai"*
    - *"Oye Alexa"*
    - *"Oye Siri"*
    - *"Oye"*
    - *"Ay"*
  - Muestras adversariales: $14 \text{ voces} \times 8 \text{ frases} \times 7 \text{ variaciones} \approx 784$ clips adversariales.
- **Concatenación:**
  - Se extraen los embeddings de los clips adversariales y se concatenan con `validation_set_features.npy` asignándoles la etiqueta de clase `0.0`.

### 4.3. Parámetros de Entrenamiento
- **Optimizador:** `AdamW(lr=0.001, weight_decay=1e-4)`.
- **Función de Pérdida:** `BCEWithLogitsLoss` con `pos_weight` calibrado para balancear la asimetría entre positivos (~1.000) y negativos (~40.000 tramas).
- **Épocas / Pasos:** 2.500 pasos por lotes (Batch Size = 256).
- **Ejecución:** Exclusiva en CPU con PyTorch para garantizar reproducibilidad en cualquier máquina sin depender de CUDA.

---

## 5. Diseño de Software y Modificaciones en el Código

### 5.1. Módulo de Audio (`src/backend/audio_engine.py`)
1. **Configuración de Modelos y Rutas:**
   - Ruta objetivo: `os.path.join(models_dir, 'oye_akai.onnx')`.
   - Umbral por defecto: `0.60` para `oye_akai.onnx` (y `0.82` si cae en fallback `alexa`).
2. **Método de Carga Defensiva:**
   ```python
   def _load_wakeword_model(self):
       custom_model = os.path.join(self.models_dir, 'oye_akai.onnx')
       if os.path.exists(custom_model) and os.path.getsize(custom_model) > 1024:
           try:
               print(f"[AudioEngine] Cargando modelo personalizado: {custom_model}")
               model = Model(wakeword_models=[custom_model], inference_framework='onnx')
               self.is_fallback_mode = False
               self.fallback_reason = ""
               self.active_model_name = "oye_akai"
               self.threshold = 0.60
               if self.on_fallback_status:
                   self.on_fallback_status(False, "")
               return model
           except Exception as e:
               print(f"[AudioEngine] Advertencia: Error inicializando oye_akai.onnx ({e}). Activando fallback.")
       
       # Fallback defensivo transparente
       print("[AudioEngine] Modo Fallback: Cargando modelo base 'alexa'...")
       from openwakeword.utils import download_models
       download_models()
       model = Model(wakeword_models=['alexa'], inference_framework='onnx')
       self.is_fallback_mode = True
       self.fallback_reason = "Modo Fallback [Alexa] - models/oye_akai.onnx ausente"
       self.active_model_name = "alexa"
       self.threshold = 0.82
       if self.on_fallback_status:
           self.on_fallback_status(True, self.fallback_reason)
       return model
   ```
3. **Bucle de Inferencia en Streaming:**
   - La predicción se evalúa comparando `score >= self.threshold` tanto para `'oye_akai'` como para `'alexa'`.

### 5.2. Módulo de Orquestación (`src/backend/core.py`)
1. **Paso de Callback a `AudioEngine`:**
   - Se provee `on_fallback_status=lambda is_fb, reason: on_audio_fallback(is_fb, reason)`.
2. **Función `on_audio_fallback`:**
   - Almacena el estado en la sesión.
   - Si `dock_window` está instanciado, despacha vía `evaluate_js`:
     `dock_window.evaluate_js(f"if(typeof window.setFallbackStatus === 'function') window.setFallbackStatus({json.dumps(is_fb)}, {json.dumps(reason)});")`.
3. **Sincronización en Carga del Dock (`on_dock_loaded`):**
   - Asegurar que al cargarse el DOM del dock, si el backend está en fallback, se emita de inmediato el estado hacia el frontend para que la señalización visual persista.

### 5.3. Interfaz de Usuario PyWebView (`src/frontend/`)
1. **Controlador JavaScript (`src/frontend/app.js`):**
   - Declarar `window.setFallbackStatus(isFallback, message)`:
     - Si `isFallback === true`:
       - Añadir clase `fallback-active` al contenedor `#dock-container` y al `#status-module`.
       - Si no hay interacción activa, exhibir en `#status-title` o subtexto un indicativo sutil carmesí: `[FALLBACK: ALEXA]`.
       - Configurar el `title` (tooltip nativo del DOM) con el texto explicativo: `"Modo Fallback [Alexa] - models/oye_akai.onnx ausente"`.
     - Si `isFallback === false`:
       - Remover clase `fallback-active`.
2. **Hojas de Estilo CSS (`src/frontend/styles.css`):**
   - Definir acento carmesí `#D60B0B` sutil en `#status-module`:
     ```css
     #status-module.fallback-active {
       border: 1px solid rgba(214, 11, 11, 0.65) !important;
       box-shadow: 0 0 10px rgba(214, 11, 11, 0.25);
     }
     #status-title.fallback-warning {
       color: #D60B0B !important;
       letter-spacing: 1px;
     }
     ```
   - Cumple estrictamente con la directriz de tolerancia a fallos silenciosa (RF-16, RF-17), sin emitir diálogos modales de Windows.

---

## 6. Procedimiento de Purga y Cero-Bloatware

1. **Ubicación Aislada:**
   - Los scripts `generate_dataset.py`, `download_negatives.py`, `train_wakeword.py` y el orquestador `build_model.py` se colocarán en:  
     `%USERPROFILE%\.gemini\antigravity-cli\brain\078884d6-040e-42b6-a4e6-8610c30f745a\scratch\wakeword_trainer`
2. **Archivos Destino:**
   - Únicamente el binario optimizado `models/oye_akai.onnx` se copia al árbol del proyecto.
3. **Limpieza Automatizada (`cleanup_scratch.py`):**
   - El orquestador ejecuta una función de cierre que elimina todos los `.wav` temporales generados y matrices intermedias `.npy`, evitando cualquier consumo de espacio innecesario en disco.
4. **Verificación de Inferencia:**
   - Consumo de CPU pasivo: < 1.0% en CPU Ryzen 5 5500.
   - Consumo de VRAM en RTX 2060: 0 MB (100% CPU onnxruntime).
