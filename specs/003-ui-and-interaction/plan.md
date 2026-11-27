# Plan Técnico - Spec 003: Reestructuración de la UI y Modo de Interacción

## 1. Modificaciones en el Frontend (Zero-Bloatware)
*   **`src/frontend/index.html`**: 
    *   Se introducirá una nueva estructura para dividir la pantalla cuando haya contenido complejo.
    *   Se agregará un `<div id="left-module" class="glass-panel">` oculto por defecto, mientras el orbe se mantiene en su propio contenedor.
*   **`src/frontend/styles.css`**: 
    *   Se añadirán reglas para el estado `state-split`. En este estado, el orbe usará `transform: translateX(200px)` (o un valor adecuado) para moverse suavemente a la derecha por aceleración de hardware.
    *   El `left-module` transicionará su `opacity` y `transform` para aparecer en el lado izquierdo.
*   **`src/frontend/app.js`**: 
    *   Se agregarán funciones `window.hideWindow()` y `window.showWindow()` que interactúen con `pywebview.api`.
    *   Se añadirá `window.setSplitView(htmlContent)` para inyectar el HTML pre-renderizado desde Python y activar el estado `state-split`.
    *   Se añadirá `window.setTimeoutFeedback()` para cambiar el estado visual cuando el micrófono no detecta audio ("Esperando llamado...").

## 2. Modificaciones en el Backend (Python)

### 2.1. Configuración de Ventana y Ocultamiento (`core.py`)
*   Modificar `webview.start(debug=False)` para deshabilitar las DevTools en producción (**RF-003.1**).
*   En la clase `Api`, añadir `hide_window()` (llama a `webview.windows[0].hide()`) y `show_window()` (llama a `webview.windows[0].show()`).
*   Modificar la lógica de `on_command_detected`: Si la intención es "cerrar" o "stand by", invocar `hide_window()`. Al activar `on_wake_word_detected`, asegurar llamar a `show_window()`.

### 2.2. Motor de Audio y Timeouts Dinámicos (`audio_engine.py`)
*   Se añadirá un `on_timeout_callback` en el constructor.
*   En `_record_and_transcribe`, si ocurre `sr.WaitTimeoutError`, invocar el callback de timeout para que la UI muestre "Esperando llamado..." y el orbe cambie de estado.
*   La propiedad `pause_threshold` ya está en 4.0 (VAD post-habla).
*   Añadir un método `auto_mic()` o bandera que permita saltar el bucle de "Wake Word" y vaya directo a `_record_and_transcribe` cuando Akai espere una respuesta del usuario (follow-up).

### 2.3. Cliente LLM: Respuestas Estrictas JSON (`llm_client.py`)
*   Modificar `generate_chat_response` para que devuelva un objeto JSON mediante `response_format={"type": "json_object"}`.
*   Actualizar el *system prompt* para exigir la siguiente estructura:
    ```json
    {
      "habla": "Texto a decir...",
      "espera_respuesta": true/false,
      "modulo_izquierdo": "Contenido Markdown o vacío"
    }
    ```
*   Añadir manejo de excepciones en caso de que el LLM devuelva un JSON malformado (Fallback silencioso).
*   El prompt obligará a que cualquier lista sugerida en `modulo_izquierdo` inicie en 1 (1-based index) para facilitar la selección verbal.

### 2.4. Renderizado Markdown y Flujo Principal (`core.py`)
*   Se agregará una función ligera de parseo (por ejemplo usando la librería nativa `markdown` o un conversor básico propio) para transformar el valor `modulo_izquierdo` (Markdown) a HTML.
*   El flujo en `execute_action()` procesará el JSON del LLM:
    1. Mostrar en UI el texto de `habla` (o enviarlo a TTS si existiera).
    2. Si hay `modulo_izquierdo`, convertir a HTML y enviarlo vía `window.setSplitView(html)`.
    3. Si `espera_respuesta` es `True`, invocar `audio_engine.auto_mic()` para volver a escuchar inmediatamente.

## 3. Manejo de Fallos (Tolerancia)
*   Si falla la comunicación de red o el VAD no responde, la UI volverá silenciosamente al estado de "reposo" sin ventanas emergentes de error de SO. El registro del error se hará únicamente por consola o log de texto plano interno.
