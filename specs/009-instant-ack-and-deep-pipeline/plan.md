# Plan Técnico — Spec 009: Instant Acoustic Acknowledgment and Deep Brain Pipeline

**Estado:** Aprobado para implementación  
**Fecha:** Octubre 2026  
**Arquitectura:** Híbrida Asíncrona (Python `asyncio` + PyWebView + Edge-TTS + Win32 nativo)  
**Filosofía:** Zero-Bloatware (~0% CPU en reposo, 0 MB VRAM GPU, degradación silenciosa)

---

## 1. Contexto y Justificación Arquitectónica

La experiencia de interacción por voz con Akai presentaba tres cuellos de botella identificados en pruebas de campo:
1. **Latencia Perceptual (2 a 5 segundos de silencio):** Aunque la interfaz visual señalaba `[Pensando...]`, el usuario experimentaba incertidumbre cognitiva al no recibir confirmación acústica instantánea mientras Gemini (vía `agy.exe`) razonaba y ejecutaba herramientas del sistema.
2. **Corte prematuro de voz a los 15s:** Órdenes largas o contextualizadas se truncaban a la mitad.
3. **Fallo esporádico de IPC en Everything (`Error 8`):** Si `Everything.exe` no estaba activo previamente en la sesión de Windows, `es.exe` fallaba forzando fallbacks lentos a PowerShell.

Este plan técnico resuelve integralmente estos problemas mediante una **Arquitectura de Pipeline Paralelo de Doble Vía** acoplada a un **Secuenciador Anti-Colisión de Audio**, autoarranque invisible de Everything MFT y extensión de captura a 45 segundos, sin añadir dependencias pesadas ni violar la directiva Zero-Bloatware.

---

## 2. Componentes del Sistema y Matriz de Responsabilidades

| Componente | Archivo | Responsabilidad Principal | Requisitos Cubiertos |
| :--- | :--- | :--- | :--- |
| **Instant Ack Speaker** | `src/backend/instant_ack.py` (Nuevo) | Cliente asíncrono ultra-ligero para Groq (`llama-3.1-8b-instant`). Genera una única frase de confirmación contextual (10 a 14 palabras) en ≤ 400 ms. Timeout defensivo estricto de 1.2s con descarte silencioso ante fallos. | RF-2, RF-4, RF-10, RF-11, RF-12, RF-13, RNF-1, RNF-3 |
| **Deep Brain Pipeline** | `src/backend/antigravity_daemon.py` | Núcleo cognitivo central en Gemini (`agy.exe`). Ejecución de herramientas (`es.exe`, PowerShell), razonamiento complejo, LTM y generación del contrato canónico de 4 campos. Inalterado en soberanía. | RF-6, RF-8, RF-14 |
| **Orquestador y Secuenciador Anti-Colisión** | `src/backend/core.py` | Despacho concurrente de ambas vías al concluir STT. Gestión de estados de audio (`ack_playing`), encolamiento sin colisión para la respuesta final de Gemini, truncamiento defensivo a ≤60 chars en `texto_orbe`. | RF-1, RF-3, RF-5, RF-7, RF-9, RNF-4, RNF-5 |
| **Resiliencia de Everything MFT** | `src/backend/search_engine.py` | Verificación de proceso activo en Windows vía Win32 snapshot/API. Autoarranque transparente con `CREATE_NO_WINDOW` (`SW_HIDE`) si no está abierto. Fallback silencioso a PowerShell si el binario no existe. | RF-15, RF-16, RF-17, RF-18, RF-19, RNF-2 |
| **Motor de Audio (STT)** | `src/backend/audio_engine.py` | Ampliación de `phrase_time_limit` a 45s. Calibración de `non_speaking_duration=1.0s` y `pause_threshold=2.0s` para permitir pausas naturales de pensamiento sin cortes prematuros. | RF-20, RF-21, RF-22 |
| **Puente Frontend (UI/PyWebView)** | `src/frontend/app.js` & `visualizer.js` | Recepción y reproducción de audio con discriminación de tipo (`ack` vs `final`). Notificación `on_tts_finished(type)` a Python. Deformación procedural del orbe 3D reactiva a ambas locuciones. | RF-5, RF-7, RF-8, RNF-4, RNF-5 |

---

## 3. Diagrama de Flujo Asíncrono: Dual-Track Pipeline

```mermaid
sequenceDiagram
    autonumber
    actor Usuario
    participant Audio as AudioEngine (STT 45s)
    participant Core as Core Backend (Orquestador)
    participant Groq as InstantAck (Groq API)
    participant Daemon as DeepBrain (agy.exe / Gemini)
    participant EdgeTTS as Edge-TTS (Memory Synth)
    participant UI as PyWebView UI (Dock 3D)

    Usuario->>Audio: Dicta orden (hasta 45s)
    Audio->>Core: on_command_detected(texto)
    Note over Core,UI: Estado [PENSANDO...] (Esfera roja rotando rápido)
    
    par Vía Rápida: Acuse Inmediato (Track A)
        Core->>Groq: generate_ack(texto) [timeout: 1.2s]
        Groq-->>Core: Frase breve (10-14 palabras, ~300ms)
        Core->>EdgeTTS: generate_tts(ack_text)
        EdgeTTS-->>Core: b64_audio_ack
        Core->>UI: playAkaiVoice(b64_audio_ack, ack_text, null, false, "ack")
        Note over UI: Esfera 3D deforma con voz del acuse (<800ms latencia total)
        UI->>Core: on_tts_finished("ack")
        opt Si DeepBrain aún procesa
            Core->>UI: setStreamingStatus("[PENSANDO...]")
        end
    and Vía Analítica: Deep Brain (Track B)
        Core->>Daemon: send_instruction(texto, stream_callback)
        opt Streaming de Tools
            Daemon-->>UI: stream_callback("[Buscando archivos...]")
        end
        Daemon-->>Core: Contrato 4 campos (voz, texto_orbe, modulo_izquierdo, espera)
        Core->>EdgeTTS: generate_tts(voz)
        EdgeTTS-->>Core: b64_audio_final
    end

    Note over Core: Secuenciador Anti-Colisión: Espera a que termine audio del acuse
    Core->>UI: playAkaiVoice(b64_audio_final, texto_orbe, modulo_izquierdo, espera, "final")
    Note over UI: Renderiza tarjetas en modulo_izquierdo y reproduce voz final
    UI->>Core: on_tts_finished("final")
    opt Si espera_respuesta == true
        Core->>Audio: trigger_auto_mic()
    end
```

---

## 4. Diseño Detallado de Módulos

### 4.1. Módulo Instant Ack (`src/backend/instant_ack.py`)
Módulo independiente y ultraligero que implementa la llamada a Groq:
- **Cliente:** Uso de `groq.AsyncGroq` con `api_key` extraída de `.env` (`GROQ_API_KEY`).
- **Modelo:** `llama-3.1-8b-instant` (tiempo de respuesta típico: 180 - 320 ms).
- **Parámetros de inferencia:** `max_tokens=35`, `temperature=0.4`, `top_p=0.9`.
- **System Prompt Estricto (Reglas de Contención):**
  ```text
  Eres Akai, la asistente virtual inteligente de Fabricio para Windows.
  Acabas de escuchar una orden de Fabricio. Tu ÚNICO rol es emitir una SOLA frase breve de confirmación de recibo (estrictamente entre 10 y 14 palabras máximo) indicando de forma natural, cómplice y resolutiva que comienzas a procesar o ejecutar la tarea de inmediato.
  PROHIBICIONES:
  - NO ejecutes herramientas ni menciones código.
  - NO saludes con fórmulas redundantes ("Hola Fabricio").
  - NO respondas con la solución final, solo acusa recibo de la acción.
  - NO uses comillas, asteriscos, markdown ni listas.
  - Genera únicamente texto plano en una sola línea.
  ```
- **Control de Timeout y Fallo Silencioso:**
  ```python
  try:
      ack_text = await asyncio.wait_for(self._fetch_groq_ack(prompt), timeout=1.2)
  except (asyncio.TimeoutError, Exception) as e:
      self.logger.warning(f"[InstantAck] Fallo o timeout (>1.2s) en Groq: {e}. Descartando acuse.")
      return None
  ```

### 4.2. Secuenciador Asíncrono Anti-Colisión de Audio (`src/backend/core.py`)
El orquestador en `core.py` coordina las dos vías concurrentes mediante primitivas asíncronas (`asyncio.Event`, identificador de interacción `global_interaction_id` y estado de reproducción):

1. **Variables de Estado en `core.py`:**
   - `ack_audio_playing: bool`: `True` mientras el frontend está emitiendo el clip de audio del acuse.
   - `ack_finished_event: asyncio.Event`: Se dispara cuando el acuse termina de reproducirse o cuando se descarta/cancela.
   - `deep_brain_ready_event: asyncio.Event`: Indica que la respuesta final está lista.
   - `current_interaction_id: int`: Bloquea y descarta cualquier tarea en segundo plano si el usuario interrumpe o emite una nueva orden (Barge-in / Cancelación).

2. **Lógica de Concurrencia y Priorización (Matriz de Decisiones):**
   - **Caso A (Happy Path — Acuse suena primero, Deep Brain tarda más):**
     1. Acuse se genera y reproduce en ~600 ms. `ack_audio_playing = True`.
     2. Acuse concluye. Frontend notifica `on_tts_finished("ack")`.
     3. Backend recibe fin de acuse, pone `ack_audio_playing = False`, activa `ack_finished_event.set()`, y si Deep Brain no ha terminado, restablece la UI a `setStreamingStatus("[PENSANDO...]")` (esfera roja activa).
     4. Deep Brain concluye, sintetiza TTS final, verifica `not ack_audio_playing` y reproduce de inmediato la locución final con `modulo_izquierdo`.
   - **Caso B (Respuesta Rápida — Deep Brain concluye antes o mientras suena el Acuse):**
     1. Si Deep Brain concluye *antes de que el acuse comience a reproducirse*: Se cancela/descarta la síntesis del acuse para evitar retrasar la respuesta definitiva.
     2. Si Deep Brain concluye *mientras el acuse ya está sonando en los altavoces*: Deep Brain sintetiza su TTS y ejecuta `await ack_finished_event.wait()` (con timeout de seguridad de 3.0s). En cuanto el acuse expira en el frontend, la locución final se dispara fluidamente sin cortes ni silencios residuales.
   - **Caso C (Fallo de Groq / Timeout > 1.2s):**
     El acuse se descarta silenciosamente. `ack_finished_event.set()` se activa de inmediato. La UI sigue en `[PENSANDO...]` hasta que Gemini entregue su respuesta.

3. **Truncamiento Defensivo:**
   Tanto en el acuse como en la respuesta final de Gemini, el backend aplica:
   ```python
   def sanitize_orb_text(text: str, max_chars: int = 60) -> str:
       clean = (text or "").strip()
       if len(clean) > max_chars:
           return clean[:max_chars - 3].rstrip() + "..."
       return clean
   ```

### 4.3. Resiliencia de Everything MFT (`src/backend/search_engine.py`)
Para garantizar que `es.exe` siempre responda en <10 ms sin `Error 8: Everything IPC window not found`:

1. **Chequeo Win32 de Proceso en Ejecución (Zero-Bloatware):**
   Implementación directa con `ctypes` de `CreateToolhelp32Snapshot` / `Process32FirstW` / `Process32NextW` para buscar `"Everything.exe"`. Tiempo de ejecución: <1 ms, 0 procesos hijo adicionales.
2. **Autoarranque Silencioso:**
   Si el proceso no está en la tabla de Windows:
   ```python
   # CREATE_NO_WINDOW = 0x08000000 para evitar cualquier consola o parpadeo
   subprocess.Popen(
       [self.everything_path, "-startup"],
       creationflags=subprocess.CREATE_NO_WINDOW
   )
   ```
   Se registra una bandera `self.started_by_akai = True`.
3. **Preservación en Cierre:**
   En `stop_everything_daemon()`, únicamente se envía `-quit` si `self.started_by_akai == True`. Si Everything ya estaba abierto por el usuario antes de iniciar Akai, se deja intacto en segundo plano.
4. **Fallback Transparente:**
   Si `es.exe` reporta un fallo de IPC imprevisto, se conmuta silenciosamente a búsqueda nativa en PowerShell (`Get-ChildItem`) sin alertas modales del sistema operativo.

### 4.4. Captura Extendida de Voz (`src/backend/audio_engine.py`)
- Modificación en `_record_and_transcribe()`:
  - `phrase_time_limit = 45` (anteriormente 15).
  - `non_speaking_duration = 1.0` (tiempo mínimo de silencio para dar por concluida la frase).
  - `pause_threshold = 2.0` (permite respirar y pensar sin cortar el dictado).
- Preservación de OpenWakeWord en reposo con ~0% de CPU.

### 4.5. Puente Visual y de Audio en Frontend (`src/frontend/app.js` & `visualizer.js`)
- Parámetro adicional en `playAkaiVoice(b64Audio, textoOrbe, moduloIzquierdo, esperaRespuesta, audioType = "final")`:
  - Si `audioType === "ack"`:
    - Actualiza `status-orb-text` con el acuse rápido (≤ 60 chars).
    - Mantiene el título en `AKAI` o `PENSANDO...`.
    - No despliega `moduloIzquierdo`.
    - Al terminar el audio: emite `window.pywebview.api.on_tts_finished("ack")`. Si no hay nuevo audio inmediatamente, vuelve suavemente a `THINKING`.
  - Si `audioType === "final"`:
    - Actualiza `status-orb-text` con la síntesis final de Gemini.
    - Renderiza `moduloIzquierdo` (Split View en el dock o contenido en ventana grande).
    - Al terminar el audio: emite `window.pywebview.api.on_tts_finished("final")`. Si `esperaRespuesta` es `true`, reactiva el micrófono.

---

## 5. Riesgos Técnicos y Mitigaciones

| Riesgo | Probabilidad | Impacto | Estrategia de Mitigación |
| :--- | :--- | :--- | :--- |
| **Colisión Acústica de Voces:** Groq y Gemini sintetizan audio casi al mismo tiempo y se solapan. | Media | Alto | `ack_finished_event` y bandera `ack_audio_playing`. Track B espera asíncronamente con timeout a que el clip de acuse concluya antes de emitir la respuesta final. |
| **Latencia Alta o Caída de Groq API (>1.2s o HTTP 5xx):** Silencio o retraso en acuse. | Baja | Bajo | `asyncio.wait_for(..., timeout=1.2)`. Descarte silencioso automático; Akai se degrada al comportamiento previo (espera visual con esfera carmesí) sin lanzar errores. |
| **Desborde de Texto en el Dock:** Groq genera frase de >60 caracteres para `texto_orbe`. | Media | Medio | Truncamiento defensivo con elipsis en Python (`sanitize_orb_text`) y en JavaScript (`truncateOrbText`), protegiendo la cuadrícula CSS 2x2. |
| **Everything.exe requiere permisos de Administrador:** UAC bloquea `-startup`. | Baja | Medio | Captura de excepción en `Popen`. Registro en `logs/akai.log` y fallback automático a PowerShell sin ventana de error Win32. |
| **Sobrecarga de CPU por dictado de 45 segundos:** Acumulación excesiva de buffers de audio. | Baja | Bajo | `SpeechRecognition` procesa audio en memoria temporal (RAM < 20 MB). Al finalizar, el GC de Python libera el buffer inmediatamente. |

---

## 6. Estrategia de Validación y Pruebas Manuales (Zero-Bloatware)

De acuerdo a la Sección 6 de `AGENTS.md`, la verificación se realiza mediante pruebas operativas manuales y E2E sin testing frameworks automáticos pesados:

1. **Prueba de Latencia Perceptual (Acuse Inmediato):**
   - Ejecutar `python src/backend/core.py`.
   - Dictar: *"Oye Akai, busca mis reportes en el disco C"*.
   - Cronometrar con log de timestamp: la primera muestra sonora del acuse debe reproducirse en < 800 ms tras el cierre de STT.
2. **Prueba de Dictado Extenso (STT 45s):**
   - Invocar *"Oye Akai"* y hablar de forma continua durante 30 a 35 segundos con pausas naturales.
   - Verificar que no ocurra corte prematuro a los 15s y que la transcripción completa llegue intacta.
3. **Prueba de No-Colisión:**
   - Probar comando complejo (búsqueda MFT + resumen). Verificar que el acuse termine de sonar de forma íntegra antes de que comience a hablar la voz final de Gemini.
4. **Prueba de Resiliencia Everything:**
   - Cerrar completamente `Everything.exe` desde el Administrador de Tareas.
   - Iniciar Akai. Constatar en el log que `Everything.exe -startup` fue disparado sin ventana gráfica visible.
   - Preguntar por un archivo del disco. Verificar que `es.exe` responda en <10 ms sin `Error 8`.
5. **Prueba de Tolerancia a Fallos de Red:**
   - Desconectar temporalmente la conexión o configurar una API key inválida de Groq.
   - Formular una orden. Comprobar que Akai mantiene la esfera en modo pensando y responde con Gemini normalmente sin emitir ventanas de error.
6. **Verificación de Consumo:**
   - Monitorear Administrador de Tareas en Standby: Consumo de CPU < 1%, 0 MB de VRAM en RTX 2060.
