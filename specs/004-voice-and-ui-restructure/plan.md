# Plan de Implementación: Reestructuración de Voz e Interfaz (Spec 004)

Este plan aborda la actualización del flujo de respuesta de Akai para separar la síntesis de voz del contenido visual, implementar síntesis de voz con `edge-tts`, permitir interrupción (barge-in) y añadir un efecto de escritura a la interfaz en Vanilla JS.

## 1. Actualización del Modelo de Datos (LLM)
*   **Archivo a modificar:** `src/backend/llm_client.py`
*   **Cambios:**
    *   Modificar el prompt del sistema y las reglas de inyección final en `generate_chat_response` para requerir estrictamente la estructura: `voz`, `texto_orbe`, `modulo_izquierdo`, y `espera_respuesta`.
    *   Eliminar las referencias al campo anterior `habla`.

## 2. Integración de Motor TTS (Edge-TTS) y Reproducción (Pygame)
*   **Archivos a modificar:** `src/backend/core.py`, `requirements.txt`
*   **Tecnologías:** `edge-tts` (generación de voz en la nube) y `pygame` (reproducción local ligera con capacidad de cancelación).
*   **Flujo asíncrono:**
    1. En `core.py`, cuando el LLM devuelva el JSON, el backend procesará el Markdown y lo enviará al frontend (`setSplitView`).
    2. El backend enviará `texto_orbe` al frontend para actualizar el estado (`akai-result`).
    3. Se creará una función asíncrona `play_tts(text)` que ejecutará `edge-tts` como un subproceso para generar un archivo temporal `temp_response.mp3`.
    4. Se cargará y reproducirá con `pygame.mixer.music`.
    5. Un bucle asíncrono (`asyncio.sleep`) esperará a que `pygame.mixer.music.get_busy()` sea falso (el audio termina).
    6. Tras terminar el audio, si `espera_respuesta` es `true`, se disparará `audio.trigger_auto_mic()`. Si es `false`, se pondrá en modo reposo.

## 3. Interrupción de Audio (Barge-in)
*   **Archivo a modificar:** `src/backend/core.py`
*   **Mecanismo:**
    *   En la inicialización, iniciar `pygame.mixer.init()`.
    *   Modificar la función de callback `on_wake_word_detected` para que incluya una llamada a `pygame.mixer.music.stop()`.
    *   Esto detendrá instantáneamente cualquier respuesta en curso. Como el bucle de espera de TTS detectará que `get_busy()` es falso, el flujo saldrá limpiamente y se pasará al estado de escucha de la Wake Word.

## 4. Efecto de Máquina de Escribir (Typewriter Effect)
*   **Archivo a modificar:** `src/frontend/app.js`
*   **Lógica:**
    *   Reescribir `window.setSplitView(htmlContent)`.
    *   Para evitar romper etiquetas HTML (ej. un `<b>` a medio cerrar), no iteraremos sobre el string crudo inyectándolo en `innerHTML`.
    *   En su lugar, crearemos un `div` temporal en memoria y volcaremos el `htmlContent`.
    *   Usaremos una función recursiva asíncrona (DOM Walker) que clonará elemento a elemento al DOM real.
    *   Al encontrar un nodo de texto (`Node.TEXT_NODE`), lo añadirá letra por letra usando promesas y `setTimeout`, logrando el efecto visual sin dependencias externas.

## 5. Ajustes de Estado y Limpieza
*   **Archivo a modificar:** `src/backend/core.py`
*   **Limpieza:** Asegurar que los archivos `.mp3` temporales se sobreescriban para no llenar el disco, y que al cerrar Akai se limpie el mixer de pygame.
*   Asegurar que las variables pasadas a la interfaz usen los nuevos campos de manera segura (escape de comillas simples).
