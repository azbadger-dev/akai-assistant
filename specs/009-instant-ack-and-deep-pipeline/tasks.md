# Tareas de Implementación — Spec 009: Instant Acoustic Acknowledgment and Deep Brain Pipeline

Este documento desglosa el plan técnico en tareas atómicas y secuenciales para el desarrollador.  
Cada tarea debe marcarse con `[x]` al ser completada y verificada.

---

## Fase 1: Motor de Audio y Captura Extensa (STT 45s)

- [x] **T1: Extender ventana de dictado a 45 segundos y calibrar pausas en `audio_engine.py`**  
  Modificar `src/backend/audio_engine.py`:
  - Cambiar `phrase_time_limit` de 15 a 45 segundos en `_record_and_transcribe()`.
  - Configurar `pause_threshold = 2.0` y `non_speaking_duration = 1.0` en `sr.Recognizer` para permitir pausas naturales de pensamiento sin cortes prematuros de grabación.  
  *Cubre: RF-20, RF-21, RF-22.*

- [x] **T2: Validación manual de captura de voz extendida**  
  Ejecutar prueba de audio dictando una instrucción continua durante 30 a 35 segundos con pausas breves; verificar en los logs de consola que la grabación no se corta a los 15 segundos y que el texto completo es transcrito intacto.  
  *Cubre: RF-21, RF-22.*

---

## Fase 2: Resiliencia de Everything MFT en Backend

- [x] **T3: Implementar chequeo Win32 de proceso activo para `Everything.exe`**  
  En `src/backend/search_engine.py`:
  - Implementar método `is_everything_running() -> bool` utilizando la API nativa de Windows con `ctypes` (`CreateToolhelp32Snapshot`, `Process32FirstW`, `Process32NextW`) para detectar el proceso `"Everything.exe"` en <1 ms sin lanzar subprocesos adicionales.  
  *Cubre: RF-15, RF-17, RNF-2.*

- [x] **T4: Implementar autoarranque transparente y tracking de proceso**  
  En `src/backend/search_engine.py`:
  - En `start_everything_daemon()`: si `is_everything_running()` es `False`, ejecutar `Everything.exe -startup` usando `subprocess.Popen` con bandera `creationflags=subprocess.CREATE_NO_WINDOW` (0x08000000).
  - Marcar bandera interna `self.started_by_akai = True` para trazabilidad de ciclo de vida.
  - Si ya estaba en ejecución, registrar en log y omitir arranque (`self.started_by_akai = False`).  
  *Cubre: RF-16, RF-17, RF-18.*

- [x] **T5: Implementar preservación en cierre y fallback silencioso a PowerShell**  
  En `src/backend/search_engine.py`:
  - En `stop_everything_daemon()`: enviar `-quit` únicamente si `self.started_by_akai == True`, preservando el proceso si el usuario ya lo tenía abierto previamente.
  - En `search()`: capturar errores de IPC (`Error 8`) o ausencia de `es.exe` y aplicar fallback silencioso a comando nativo de PowerShell (`Get-ChildItem`), registrando advertencia en log de texto sin mostrar diálogos de Windows.  
  *Cubre: RF-17, RF-19, RNF-3.*

- [x] **T6: Validación manual de ciclo de vida y búsqueda MFT de Everything**  
  Cerrar `Everything.exe` en el Administrador de Tareas. Iniciar el backend y constatar que:
  1. `Everything.exe` arranca de forma 100% invisible en segundo plano.
  2. La búsqueda con `es.exe` responde en <10 ms sin `Error 8`.  
  *Cubre: RF-15, RF-16, RF-18.*

---

## Fase 3: Módulo de Acuse Inmediato Ultrarrápido (`instant_ack.py`)

- [x] **T7: Crear módulo `src/backend/instant_ack.py` con cliente Groq**  
  Crear el archivo `src/backend/instant_ack.py` con la clase `InstantAckSpeaker`:
  - Cargar `GROQ_API_KEY` desde `.env` usando `groq.AsyncGroq`.
  - Definir método asíncrono `generate_ack_text(user_text: str) -> Optional[str]` utilizando el modelo `llama-3.1-8b-instant`.
  - Aplicar directivas estrictas de prompt de confirmación breve (10 a 14 palabras máximo, tono formal-ligero/cómplice, cero herramientas, sin markdown ni comillas).
  - Configurar timeout estricto de 1.2 segundos con `asyncio.wait_for`. Ante cualquier fallo o timeout, registrar en `logs/akai.log` y devolver `None` silenciosamente.  
  *Cubre: RF-2, RF-10, RF-11, RF-12, RF-13, RNF-1, RNF-3.*

- [x] **T8: Implementar síntesis TTS en memoria y sanitización de texto para el acuse**  
  En `src/backend/instant_ack.py`:
  - Integrar método `synthesize_ack_audio(ack_text: str) -> Optional[str]` usando `edge_tts.Communicate` (voz `es-US-PalomaNeural`, `-3Hz`, `+0%`, `-10%`) devolviendo el audio codificado en Base64 directamente desde memoria RAM (Zero-Bloatware).
  - Implementar método de truncamiento defensivo a ≤60 caracteres (`sanitize_ack_orb_text`) con elipsis si la respuesta superase el límite.  
  *Cubre: RF-4, RF-5, RNF-1, RNF-5.*

- [x] **T9: Validación manual aislada de `InstantAckSpeaker`**  
  Ejecutar prueba rápida del módulo `instant_ack.py` comprobando que genera la frase y el audio en <800 ms totales, y que ante desconexión o timeout se descarta sin excepciones no controladas.  
  *Cubre: RNF-1, RNF-3.*

---

## Fase 4: Puente PyWebView y Frontend para Audio Dual

- [x] **T10: Adaptar `playAkaiVoice` y `on_tts_finished` en `src/frontend/app.js`**  
  Modificar `src/frontend/app.js`:
  - Agregar parámetro opcional `audioType = 'final'` a `window.playAkaiVoice(b64Audio, textoOrbe, moduloIzquierdo, esperaRespuesta, audioType)`.
  - Si `audioType === 'ack'`:
    - Actualizar `status-orb-text` con el texto del acuse (respetando truncamiento de 60 caracteres).
    - No modificar ni limpiar el contenedor de `preview-module` (`modulo_izquierdo`).
    - Al finalizar la reproducción del audio en `visualizer`, emitir a Python: `window.pywebview.api.on_tts_finished('ack')`.
  - Si `audioType === 'final'`:
    - Comportamiento estándar previo: renderizar `modulo_izquierdo` si existe, actualizar `status-orb-text` y al concluir emitir `window.pywebview.api.on_tts_finished('final')`.  
  *Cubre: RF-5, RF-8, RNF-4, RNF-5.*

- [x] **T11: Sincronización visual y retorno a estado Thinking tras el acuse en `app.js`**  
  En `src/frontend/app.js`:
  - Si concluye el audio con `audioType === 'ack'` y no ha llegado la orden final, retornar visualmente a estado `THINKING` (esfera roja activa rotando rápido, título en `PENSANDO...` o estado de herramienta).  
  *Cubre: RF-7, RNF-5.*

---

## Fase 5: Secuenciador Asíncrono Anti-Colisión y Despacho Dual en `core.py`

- [x] **T12: Adaptar API PyWebView para discriminación de eventos de fin de audio**  
  En `src/backend/core.py`:
  - Modificar `AkaiApi.on_tts_finished(self, audio_type: str = "final")`:
    - Si `audio_type == "ack"`: marcar `ack_audio_playing = False` y disparar `ack_finished_event.set()`.
    - Si `audio_type == "final"`: ejecutar comportamiento previo (reapertura de micrófono si `last_espera_respuesta` es `True`).  
  *Cubre: RF-9, RNF-4.*

- [x] **T13: Implementar despacho paralelo de doble vía en `on_command_detected`**  
  En `src/backend/core.py`:
  - Inicializar instancia global de `InstantAckSpeaker`.
  - Al recibir comando del usuario, disparar concurrentemente dos corutinas asíncronas en `backend_async_loop`:
    1. Vía Rápida (Acuse Inmediato): generación de frase y síntesis de audio de acuse.
    2. Vía Analítica (Deep Brain): envío a `daemon.send_instruction()` con callbacks de streaming.  
  *Cubre: RF-1, RF-2, RF-3, RF-6.*

- [x] **T14: Implementar Secuenciador Anti-Colisión de Audio y entrega ordenada**  
  En `src/backend/core.py`:
  - Gestionar variables de sincronización por interacción (`interaction_id`, `ack_audio_playing`, `ack_finished_event`, `deep_brain_ready_event`).
  - **Regla 1 (Deep Brain antes de que suene acuse):** Si Gemini termina antes de que el acuse empiece a reproducirse, cancelar/descartar el acuse y emitir la respuesta final directamente.
  - **Regla 2 (Deep Brain mientras acuse suena):** Si Gemini termina mientras `ack_audio_playing` es `True`, pausar con `await ack_finished_event.wait(timeout=3.0)` y reproducir la voz final inmediatamente al cesar el acuse.
  - **Regla 3 (Groq falla o tarda >1.2s):** Descartar acuse silenciosamente y continuar la espera de Gemini sin alterar la UI.
  - Truncar defensivamente `texto_orbe` a ≤ 60 caracteres en ambas vías.  
  *Cubre: RF-4, RF-7, RF-8, RF-9, RF-10, RNF-4, RNF-5.*

---

## Fase 6: Pruebas E2E, Resiliencia y Validación Zero-Bloatware

- [x] **T15: Validación E2E del flujo Dual-Track (Happy Path)**  
  Ejecutar Akai de punta a punta. Emitir orden: *"Oye Akai, busca los presupuestos de mayo en mi disco D"*. Verificar:
  1. Acuse auditivo inmediato en < 800 ms totales con texto en el dock (≤ 60 chars) y orbe 3D deformándose.
  2. Gemini procesa en paralelo usando `es.exe` sin colisión de audio.
  3. Locución final de Gemini se reproduce sin interrupciones con tarjetas en `modulo_izquierdo`.  
  *Cubre: RF-1 a RF-9, Criterio de Aceptación 1 y 2.*

- [x] **T16: Validación de resiliencia ante fallos de red y timeout de Groq**  
  Simular desconexión de red o configurar una key inválida de Groq. Emitir orden. Constatar que el acuse se descarta en silencio, no aparecen alertas de Windows y Gemini completa la respuesta normalmente.  
  *Cubre: RF-10, RNF-3, Criterio de Aceptación 5.*

- [x] **T17: Verificación final de recursos Zero-Bloatware**  
  Verificar con el Administrador de Tareas:
  - Akai en reposo: CPU < 1%.
  - Uso de VRAM en GPU NVIDIA RTX 2060: 0 MB.
  - `Everything.exe` en reposo: < 15 MB de RAM.
  - Ausencia de procesos zombi o fugas de descriptores Win32 al salir con Escape.  
  *Cubre: RNF-2, Criterio de Aceptación 6.*
