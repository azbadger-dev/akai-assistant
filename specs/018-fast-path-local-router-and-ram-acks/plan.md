# Plan de Arquitectura Técnica — Spec 018: Fast-Path Router Local Determinista (< 150 ms), Banco de Acuses en RAM y Candado de Wake Word

**Estado:** Aprobado para Implementación  
**Área:** Backend Local / Latencia Ultra-Baja / Enrutamiento Léxico / Síntesis en Memoria / Dominio Acústico  
**Fecha:** Noviembre 2026  
**Autor:** SDD Software Architect  

---

## 1. Visión General y Objetivos Técnicos

La **Spec 018** resuelve de raíz las tres fricciones críticas de latencia y fragilidad identificadas en la experiencia de usuario de Akai OS Assistant:
1. **El "Viaje Completo a la Nube" para Órdenes Mecánicas:** Eliminar la penalización de latencia de 2.2 a 4.5 segundos para tareas deterministas (abrir programas cotidianos, encender/apagar luces Magic Home, consultar hora/clima/recursos), resolviéndolas localmente en Python en **menos de 150 ms** percibidos sin invocar a `agy.exe` ni al LLM en la nube.
2. **Latencia y Fragilidad de los Acuses Acústicos Dinámicos (Track A):** Reemplazar la síntesis en vivo por red vía Groq + Edge-TTS (800 - 1,400 ms) por un **Banco de 15 Acuses Pre-cacheados en RAM (< 20 ms)** con la voz neuronal oficial de Vivienne (`fr-FR-VivienneMultilingualNeural`, `xml:lang='es-ES'`), complementado con **Audio Ducking de 120 ms** en [src/frontend/visualizer.js](../../src/frontend/visualizer.js) para transiciones acústicas ultrasuaves sin colisiones sonoras.
3. **Ruptura de Tareas por Disparo Accidental del Wake Word:** Implementar un **Candado de Inmunidad de Wake Word (`is_processing_locked`)** en [src/backend/audio_engine.py](../../src/backend/audio_engine.py) y [src/backend/core.py](../../src/backend/core.py) que inhiba la reactivación del motor mientras Akai se encuentre en estado `THINKING`, ejecutando scripts, esperando al LLM o corriendo herramientas.

### Principios Arquitectónicos Innegociables
- **Zero-Bloatware & Consumo Mínimo:** Consumo de CPU de **0.00% en reposo**, **0 MB de VRAM dedicada** en NVIDIA GeForce RTX 2060 y huella neta en memoria RAM inferior a **2.5 MB** para todo el sistema (con el banco de audio ocupando < 1.0 MB / ~600 KB reales).
- **Determinismo y Tolerancia Silenciosa a Fallos:** Toda falla de conexión local (ej. socket de bombilla inalcanzable, red caída en Open-Meteo) se captura en Python, emite un mensaje vocal natural breve en el contrato JSON, registra el incidente en [logs/akai.log](../../logs/akai.log) y retorna a reposo sin popups del sistema operativo.
- **Identidad Vocal Única y Coherente:** Todo audio emitido (acuses en RAM y respuestas locales de Fast-Path) utiliza exclusivamente la voz oficial `fr-FR-VivienneMultilingualNeural` forzada a `xml:lang='es-ES'`.

---

## 2. Diagrama de Arquitectura y Flujos de Datos

```mermaid
flowchart TD
    subgraph AudioCapture ["Captura Acústica & Wake Word"]
        Mic["Micrófono (VAD / RMS 600+)"]
        AudioEng["AudioEngine (OpenWakeWord)"]
        WakeLock{"¿is_processing_locked?"}
        STT["Google STT (es-ES)"]
    end

    subgraph CoreOrchestrator ["Orquestador Central (core.py)"]
        OnCmd["on_command_detected(texto)"]
        StandbyCheck{"¿is_standby_command?"}
        FastPathRouter["FastPathRouter.evaluate_and_execute(texto)"]
        Decision{"¿Fast-Path Matched?"}
    end

    subgraph FastPath ["Vía Rápida Local Determinista (< 150 ms)"]
        Normalize["Normalización NFKD & Regex (< 5 ms)"]
        Layer1["Capa 1: Homófonos STT"]
        Layer2["Capa 2: difflib SequenceMatcher (>= 0.82)"]
        AppLauncher["Lanzador de Apps Win32 (os.startfile)"]
        MagicHome["Sockets TCP 5577 Directos (Monitor/Cama)"]
        QuickQueries["Consultas (Hora, Fecha, Clima, psutil)"]
        FPContract["Contrato JSON (voz, texto_orbe, null, false)"]
        LocalTTS["Síntesis Local In-Memory (Edge-TTS Vivienne)"]
    end

    subgraph DeepBrainTrack ["Vía Analítica Deep Brain & Acuses en RAM"]
        RamAckSelector["CachedAcksManager.select_ack(texto)"]
        RamAckDispatch["Despacho Audio Base64 a UI (< 20 ms)"]
        AntigravityDaemon["AntigravityDaemon (Gemini Flash en agy.exe)"]
        GeminiResponse["Respuesta JSON Gemini"]
        FinalTTS["Síntesis Local Respuesta Final (Vivienne)"]
    end

    subgraph FrontendUI ["PyWebView Frontend (app.js / visualizer.js)"]
        UI_Dock["Dock Glassmorphism (index.html)"]
        UI_Three["Visualizador 3D Three.js"]
        AudioDucking["Web Audio API: GainNode (120 ms Ducking)"]
        AudioOutput["Altavoces / Audio Destination"]
    end

    %% Flujos de interacción
    Mic --> AudioEng
    AudioEng --> WakeLock
    WakeLock -- "Sí (Bloqueado)" --> Discard["Descartar Wake Word (Log Silencioso)"]
    WakeLock -- "No (Libre)" --> STT
    STT --> OnCmd
    OnCmd --> StandbyCheck
    StandbyCheck -- "Sí" --> StandbyAction["Colapsar Dock a Standby"]
    StandbyCheck -- "No" --> FastPathRouter

    FastPathRouter --> Normalize
    Normalize --> Decision

    Decision -- "SÍ (Match Determinista)" --> FPContract
    FPContract --> MagicHome
    FPContract --> AppLauncher
    FPContract --> QuickQueries
    FPContract --> LocalTTS
    LocalTTS --> UI_Dock

    Decision -- "NO (Fallback < 2 ms)" --> RamAckSelector
    RamAckSelector --> RamAckDispatch
    RamAckDispatch --> UI_Dock
    UI_Dock --> AudioDucking

    Decision -- "NO" --> AntigravityDaemon
    AntigravityDaemon --> GeminiResponse
    GeminiResponse --> FinalTTS
    FinalTTS --> UI_Dock
    UI_Dock -->|Llegada Audio Final| AudioDucking
    AudioDucking --> AudioOutput
```

---

## 3. Especificación Técnica de Componentes

### 3.1. Fast-Path Router Local Determinista (`src/backend/fast_path_router.py`)

El módulo `fast_path_router.py` provee evaluación léxica síncrona en menos de 5 ms de CPU, ejecuta la acción física en segundo plano o directamente, y genera el contrato JSON estricto.

#### 3.1.1. Estructura de Datos del Contrato
```python
from dataclasses import dataclass
from typing import Optional

@dataclass
class FastPathResult:
    voz: str
    texto_orbe: str
    modulo_izquierdo: Optional[str] = None
    espera_respuesta: bool = False
```

#### 3.1.2. Normalización Léxica de Alta Velocidad (< 0.1 ms)
- Normalización Unicode NFKD forzando minúsculas y eliminación de tildes y signos diacríticos:
  ```python
  def normalize_text(text: str) -> str:
      text = text.strip().lower()
      norm = unicodedata.normalize('NFKD', text).encode('ASCII', 'ignore').decode('utf-8')
      return re.sub(r'[^\w\s]', '', norm).strip()
  ```
- Exclusión explícita del vocablo `"silencio"`:
  ```python
  if "silencio" in clean_text:
      return None  # Ceder al pipeline base
  ```

#### 3.1.3. Dominio 1: Motor de Apertura de Aplicaciones en 3 Capas
1. **Capa 1: Diccionario Fonético Canónico y Homófonos STT:**
   Mapeo precompilado que normaliza errores fonéticos típicos del motor Google Web Speech:
   - `{"espotifai", "spotifai", "espotifay", "musica"} -> "Spotify"`
   - `{"discor", "diskor", "discordia"} -> "Discord"`
   - `{"visual studio code", "visual code", "vs code", "codigo"} -> "Code"`
   - `{"blog de notas", "bloc de notas", "block de notas", "notas"} -> "Notepad"`
   - `{"crom", "gugul crom", "google crom", "navegador"} -> "Chrome"`
   - `{"consola", "terminal", "simbolo del sistema"} -> "PowerShell"`
   - `{"calculadora", "cuenta", "calc"} -> "Calculator"`
   - `{"paint", "dibujo", "mspaint"} -> "Paint"`
   - `{"administrador de tareas", "procesos", "taskmgr"} -> "Task Manager"`
   - `{"explorador", "explorador de archivos", "archivos"} -> "Explorer"`

2. **Capa 2: Búsqueda Difusa Ligera (`difflib.SequenceMatcher` $\ge 0.82$):**
   - Comparación de la subcadena de aplicación contra los nombres de la caché de accesos directos.
   - Si `ratio >= 0.82`, se acepta la coincidencia y se ejecuta la ruta correspondiente.

3. **Capa 3: Fallback Transparente a Deep Brain:**
   - Si `ratio < 0.82` o no hay coincidencia, retorna inmediatamente `None` en < 2 ms.

4. **Caché en RAM de Accesos Directos del Menú Inicio:**
   - Indexa al arranque las rutas:
     - `%APPDATA%\Microsoft\Windows\Start Menu\Programs`
     - `%ALLUSERSPROFILE%\Microsoft\Windows\Start Menu\Programs`
   - Almacena un diccionario `{app_name_lower: target_path}` en RAM (< 150 KB).
   - Timestamp de refresco: se invalida tras 24 horas o bajo demanda. Cero accesos a disco por comando ordinario.
   - Lanzamiento: `os.startfile(target_path)` desacoplado en el escritorio interactivo `WinSta0\Default`.

#### 3.1.4. Dominio 2: Domótica Local Directa Magic Home (TCP 5577)
- **Protocolo de Socket Binario Zengge / Magic Home:**
  Comunicación por socket TCP crudo (`socket.create_connection((ip, 5577), timeout=0.35)`):
  - **Encender:** `bytes([0x71, 0x23, 0x0F, 0xA3])`
  - **Apagar:** `bytes([0x71, 0x24, 0x0F, 0xA4])`
  - **Ajustar Color RGB:** `bytes([0x31, r, g, b, 0x00, 0xF0, 0x0F, checksum])` con `checksum = sum(...) & 0xFF`.
  - **Ajustar Blanco Cálido:** `bytes([0x31, 0x00, 0x00, 0x00, w, 0x0F, 0x0F, checksum])` con `w = int(round(brightness * 2.55))`.
- **Direcciones IP fijas en LAN:**
  - Monitor: `192.168.x.2:5577`
  - Cama: `192.168.x.6:5577`
- **Recarga en Caliente de Escenas (`lighting_scenes.json`):**
  - Chequeo de `os.path.getmtime()` (< 0.05 ms).
  - Si el timestamp cambió, se recarga el catálogo en memoria en < 2 ms.
  - Soporta escenas base (`modo_normal`, `modo_akai`, `modo_calido`, `modo_2022`) y cualquier escena creada por el usuario (ej. `modo_lectura`, `modo_cine`).
- **Despacho no bloqueante:**
  El envío de sockets se despacha en un hilo demoníaco o tarea asíncrona de fondo, liberando al hilo principal para emitir la síntesis de voz en < 150 ms totales.

#### 3.1.5. Dominio 3: Consultas Rápidas de Sistema y Contexto
- **Hora:** Formateador natural en español (ej. 15:40 -> *"Son las tres y cuarenta de la tarde"* / 01:15 -> *"Es la una y quince de la madrugada"*). Texto orbe: `HH:MM AM/PM`.
- **Fecha:** Formateador natural (ej. *"Hoy es domingo, quince de noviembre"*). Texto orbe: `Domingo, 15 de noviembre`.
- **Clima de Panamá:** Reutilización de `_fetch_panama_weather()` (Open-Meteo). Texto orbe: `28°C • Cielo despejado`.
- **Telemetría PC:** Lectura de `psutil.cpu_percent(interval=None)` y `psutil.virtual_memory()`. Texto orbe: `CPU: 18% • RAM: 6.8 GB`.

---

### 3.2. Banco Pre-Cacheado de Instant ACKs en RAM & Audio Ducking

#### 3.2.1. Módulo `src/backend/cached_acks.py`
- Almacena un diccionario precargado en RAM con 15 muestras codificadas en Base64:
  ```python
  CACHED_ACKS: dict[str, list[tuple[str, str]]] = {
      "general": [ ... 5 tuplas (texto, base64_mp3) ... ],
      "search": [ ... 5 tuplas (texto, base64_mp3) ... ],
      "reasoning": [ ... 5 tuplas (texto, base64_mp3) ... ]
  }
  ```
- **Persistencia en Disco y Carga en Arranque:**
  - Los 15 archivos MP3 se almacenan en `assets/cached_acks/*.mp3`.
  - Si faltan al iniciar, una función de arranque los sintetiza automáticamente mediante `synthesize_speech_bytes` con `fr-FR-VivienneMultilingualNeural` y cabecera `xml:lang='es-ES'`.
  - En arranques subsiguientes, se cargan directamente desde disco a RAM en < 5 ms.
  - Huella total en RAM: **~600 Kilobytes** (< 1.0 MB RNF-5).

#### 3.2.2. Clasificador de Categorías de Acuse (< 0.1 ms)
- Si `is_reasoning_high` o `detect_reasoning_intent(texto)` -> Categoría `"reasoning"`.
- Si contiene palabras clave de búsqueda (*"busca"*, *"encuentra"*, *"donde esta"*, *"archivo"*, *"carpeta"*, *"documento"*, *"pdf"*, *"txt"*) -> Categoría `"search"`.
- En cualquier otro caso -> Categoría `"general"`.
- Selección: `random.choice(CACHED_ACKS[categoria])` despachado en < 20 ms.

#### 3.2.3. Audio Ducking / Cross-Fade Suave en Frontend (`visualizer.js`)
- En [src/frontend/visualizer.js](../../src/frontend/visualizer.js), se implementa una arquitectura dual de Web Audio:
  - `this.ackAudio` conectado a `this.ackGainNode`.
  - `this.finalAudio` conectado a `this.finalGainNode`.
  - Ambos GainNodes confluyen en `this.analyser` y `this.audioCtx.destination`.
- **Lógica de Ducking (120 ms):**
  - Si arriba una locución de tipo `final` mientras `this.isAckPlaying === true`:
    ```javascript
    const now = this.audioCtx.currentTime;
    this.ackGainNode.gain.setValueAtTime(this.ackGainNode.gain.value, now);
    this.ackGainNode.gain.linearRampToValueAtTime(0.001, now + 0.120);
    setTimeout(() => {
        this.ackAudio.pause();
        this.ackAudio.currentTime = 0;
        this.isAckPlaying = false;
        this.startFinalAudio(b64FinalAudio);
    }, 120);
    ```
  - Esto garantiza cero saltos abruptos, cero clics sonoros y una transición natural imperceptible.

---

### 3.3. Candado de Inmunidad de Wake Word (`is_processing_locked`)

#### 3.3.1. Estado Atómico en `AudioEngine`
- En [src/backend/audio_engine.py](../../src/backend/audio_engine.py):
  ```python
  self.is_processing_locked: bool = False
  ```
- En `_listen_loop()`:
  ```python
  for mdl, score in prediction.items():
      if score >= self.threshold:
          if self.is_processing_locked:
              # Descartar detección incidental durante procesamiento
              model.reset()
              break
          self.on_wake_word()
          self._execute_recording_cycle(stream, model)
          break
  ```

#### 3.3.2. Ciclo de Vida Centralizado en `core.py`
- Al recibir comando (`on_command_detected`): `audio.is_processing_locked = True`.
- Durante ejecución de Fast-Path o Deep Brain (`THINKING`, llamadas a herramientas, inferencia LLM): se mantiene `True`.
- Al finalizar el procesamiento cognitivo y comenzar la locución final (`SPEAKING`) o al pasar a `STANDBY` / cancelar con `✕`: `audio.is_processing_locked = False`.
- Permite barge-in vocal únicamente una vez que Akai ya tiene su respuesta final en reproducción o ha regresado a reposo.

---

## 4. Riesgos Técnicos y Mitigaciones

| Riesgo Técnico | Impacto | Estrategia de Mitigación |
|---|---|---|
| **Dispositivo Magic Home apagado de la pared** | Timeout de red de 2s bloquearía el hilo UI | Timeout ultracorto en socket (0.35s) + despacho asíncrono no bloqueante en hilo de fondo. El dock reporta *"No pude conectar con las luces"* y continúa. |
| **Pérdida de conexión a Internet en Clima** | Bloqueo o crash en `urllib` | `_fetch_panama_weather` posee timeout de 3s y bloque `try/except` que devuelve valores seguros de contingencia (*"clima agradable"*). |
| **STT transcribe fonemas impredecibles** | Falsos positivos en apertura de apps | Umbral estricto $\ge 0.82$ en `difflib.SequenceMatcher`. Si la certeza es menor, pasa limpiamente a Deep Brain sin emitir errores. |
| **Colisión de audio en Ducking** | Clics o cortes bruscos al sobreponer audios | `linearRampToValueAtTime` sobre `GainNode` en Web Audio API amortigua el volumen a 0 en exactamente 120 ms antes de pausar el elemento. |
| **Retención indebida del Wake Word Lockout** | Akai quedaría sordo permanentemente si una excepción ocurre | Bloque `try/finally` incondicional en `execute_action()` y en `request_standby()` que asegura `is_processing_locked = False`. |

---

## 5. Estrategia de Validación y Certificación

1. **Pruebas Unitarias de Evaluación Léxica:**
   Verificar que `fast_path_router.py` clasifique las 10 apps canónicas, los 10 comandos de luces y las 4 consultas rápidas en < 5 ms sin fallos ni excepciones.
2. **Pruebas de Conmutación de Hardware:**
   Validar la transmisión de bytes a los sockets de `192.168.x.2` y `192.168.x.6`.
3. **Pruebas de Memoria RAM:**
   Verificar que el módulo `cached_acks.py` con 15 audios cargados incremente la memoria en menos de 1 MB.
4. **Pruebas E2E de Interfaz y Audio Ducking:**
   Ejecución manual de los 20 criterios de aceptación (CA-01 a CA-20) detallados en `testing-checklist.md`.
